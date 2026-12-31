"""Admin moderation and system management endpoints (protected by require_admin)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    CommunityAlert,
    CompanyCheck,
    JobScan,
    Notification,
    RecruiterCheck,
    ScamReport,
    TelegramSubscription,
    User,
)
from app.notifications.telegram_service import notify_subscribers_on_verified_alert
from app.security.auth import require_admin
from app.security.hashing import hash_contact

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"],
    dependencies=[Depends(require_admin)],
)


class UpdateReportStatusRequest(BaseModel):
    status: str = Field(pattern="^(pending|verified|rejected)$")


class CreateAlertRequest(BaseModel):
    title: str = Field(min_length=5, max_length=255)
    summary: str = Field(min_length=10, max_length=5000)
    severity: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    scam_category: str | None = Field(default=None, max_length=50)
    affected_company: str | None = Field(default=None, max_length=255)
    indicator_value: str | None = Field(default=None, max_length=255)
    source_report_id: int | None = None
    notify_users: bool = True


class UpdateAlertRequest(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=255)
    summary: str | None = Field(default=None, min_length=10, max_length=5000)
    severity: str | None = Field(default=None, pattern="^(low|medium|high|critical)$")
    is_active: bool | None = None


class VerifyReportRequest(BaseModel):
    alert_title: str | None = Field(default=None, min_length=5, max_length=255)
    risk_level: str = Field(default="high", pattern="^(low|medium|moderate|high|very high|critical)$", alias="risk_level")
    admin_notes: str | None = Field(default=None, max_length=2000)
    notify_users: bool = True


class RejectReportRequest(BaseModel):
    admin_notes: str | None = Field(default=None, max_length=2000)


def _normalize_alert_severity(raw_level: str) -> str:
    val = (raw_level or "high").strip().lower()
    if val in ("very high", "critical"):
        return "critical"
    if val == "high":
        return "high"
    if val in ("moderate", "medium"):
        return "medium"
    return "low"


@router.get("/overview", summary="Admin system statistics overview")
def admin_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return real database counts across platform tables."""
    return {
        "users": db.query(User).count(),
        "job_scans": db.query(JobScan).count(),
        "company_checks": db.query(CompanyCheck).count(),
        "recruiter_checks": db.query(RecruiterCheck).count(),
        "scam_reports": {
            "total": db.query(ScamReport).count(),
            "pending": db.query(ScamReport).filter(ScamReport.status == "pending").count(),
            "verified": db.query(ScamReport).filter(ScamReport.status == "verified").count(),
            "rejected": db.query(ScamReport).filter(ScamReport.status == "rejected").count(),
        },
        "community_alerts": {
            "total": db.query(CommunityAlert).count(),
            "active": db.query(CommunityAlert).filter(CommunityAlert.is_active.is_(True)).count(),
        },
        "notifications": db.query(Notification).count(),
        "telegram_subscriptions": db.query(TelegramSubscription).count(),
    }


@router.get("/scam-reports", summary="List all scam reports for admin moderation")
def admin_list_scam_reports(
    report_status: str | None = Query(default=None, alias="status", pattern="^(pending|verified|rejected)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """List scam reports across all moderation states."""
    query = db.query(ScamReport)
    if report_status:
        query = query.filter(ScamReport.status == report_status)

    total = query.count()
    items = (
        query.order_by(ScamReport.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "items": [
            {
                "id": r.id,
                "reporter_id": r.reporter_id,
                "company_name": r.company_name,
                "job_title": r.job_title,
                "contact_type": r.contact_type,
                "scam_category": r.scam_category,
                "description": r.description,
                "status": r.status,
                "report_count": r.report_count,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
            }
            for r in items
        ],
    }


@router.patch(
    "/scam-reports/{report_id}/status",
    summary="Verify, reject, or reopen a scam report",
)
def admin_update_report_status(
    report_id: int,
    payload: UpdateReportStatusRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Update moderation status of a scam report and notify the reporter if registered."""
    report = db.query(ScamReport).filter(ScamReport.id == report_id).first()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scam report not found.")

    report.status = payload.status
    if report.reporter_id is not None:
        db.add(
            Notification(
                user_id=report.reporter_id,
                title=f"Scam report #{report.id} updated: {payload.status}",
                message=(
                    f"Your scam report regarding '{report.company_name or 'a job posting'}' "
                    f"has been marked as '{payload.status}'."
                ),
                notification_type="report_update",
                channel="in_app",
            )
        )
    db.commit()
    db.refresh(report)

    return {
        "id": report.id,
        "status": report.status,
        "updated_at": report.updated_at,
    }


@router.post(
    "/community-alerts",
    status_code=status.HTTP_201_CREATED,
    summary="Publish a new community scam alert",
)
def admin_create_alert(
    payload: CreateAlertRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> dict[str, Any]:
    """Publish a community alert and optionally create in-app notifications for active users."""
    indicator_hash = (
        hash_contact(payload.indicator_value)
        if payload.indicator_value and payload.indicator_value.strip()
        else None
    )

    alert = CommunityAlert(
        created_by_id=admin_user.id,
        source_report_id=payload.source_report_id,
        title=payload.title,
        summary=payload.summary,
        severity=payload.severity,
        scam_category=payload.scam_category,
        indicator_hash=indicator_hash,
        affected_company=payload.affected_company,
        is_active=True,
    )
    db.add(alert)
    db.flush()

    notified_count = 0
    if payload.notify_users:
        active_users = db.query(User.id).filter(User.is_active.is_(True)).all()
        for (uid,) in active_users:
            db.add(
                Notification(
                    user_id=uid,
                    alert_id=alert.id,
                    title=f"[{alert.severity.upper()}] {alert.title}",
                    message=alert.summary,
                    notification_type="alert",
                    channel="in_app",
                )
            )
            notified_count += 1

    db.commit()
    db.refresh(alert)

    return {
        "id": alert.id,
        "title": alert.title,
        "severity": alert.severity,
        "is_active": alert.is_active,
        "published_at": alert.published_at,
        "users_notified": notified_count,
    }


@router.patch(
    "/community-alerts/{alert_id}",
    summary="Update or deactivate a community alert",
)
def admin_update_alert(
    alert_id: int,
    payload: UpdateAlertRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Modify fields or toggle active state of an existing alert."""
    alert = db.query(CommunityAlert).filter(CommunityAlert.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Community alert not found.")

    if payload.title is not None:
        alert.title = payload.title
    if payload.summary is not None:
        alert.summary = payload.summary
    if payload.severity is not None:
        alert.severity = payload.severity
    if payload.is_active is not None:
        alert.is_active = payload.is_active

    db.commit()
    db.refresh(alert)

    return {
        "id": alert.id,
        "title": alert.title,
        "summary": alert.summary,
        "severity": alert.severity,
        "is_active": alert.is_active,
    }


@router.get("/users", summary="List registered users (without sensitive hashes)")
def admin_list_users(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return user accounts excluding password hashes."""
    total = db.query(User).count()
    users = db.query(User).order_by(User.created_at.desc()).offset(offset).limit(limit).all()

    return {
        "total": total,
        "items": [
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at,
            }
            for u in users
        ],
    }


@router.get("/analytics", summary="System analytics for Admin Overview charts")
def admin_analytics(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return real aggregated analytics from the database."""
    scans = db.query(JobScan).all()
    reports = db.query(ScamReport).all()
    alerts = db.query(CommunityAlert).all()

    # Risk level distribution
    risk_counts = {"Low": 0, "Moderate": 0, "High": 0, "Very High": 0}
    for s in scans:
        score = float(s.risk_score or 0.0)
        if score >= 80:
            risk_counts["Very High"] += 1
        elif score >= 60:
            risk_counts["High"] += 1
        elif score >= 30:
            risk_counts["Moderate"] += 1
        else:
            risk_counts["Low"] += 1

    # Weekly scan activity (last 7 UTC days)
    today = datetime.now(timezone.utc).date()
    day_buckets: dict[str, dict[str, Any]] = {}
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        key = d.isoformat()
        day_buckets[key] = {
            "date": key,
            "day": d.strftime("%a"),
            "total": 0,
            "suspicious": 0,
        }

    for s in scans:
        if s.created_at:
            key = s.created_at.date().isoformat()
            if key in day_buckets:
                day_buckets[key]["total"] += 1
                if float(s.risk_score or 0.0) >= 60:
                    day_buckets[key]["suspicious"] += 1

    # Report status and category counts
    report_status_counts = {"pending": 0, "verified": 0, "rejected": 0}
    report_category_counts: dict[str, int] = {}
    for r in reports:
        if r.status in report_status_counts:
            report_status_counts[r.status] += 1
        report_category_counts[r.scam_category] = report_category_counts.get(r.scam_category, 0) + 1

    # Alert severity counts
    alert_severity_counts = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for a in alerts:
        if a.severity in alert_severity_counts:
            alert_severity_counts[a.severity] += 1

    return {
        "totals": {
            "users": db.query(User).count(),
            "job_scans": len(scans),
            "suspicious_scans": risk_counts["High"] + risk_counts["Very High"],
            "company_checks": db.query(CompanyCheck).count(),
            "recruiter_checks": db.query(RecruiterCheck).count(),
            "scam_reports": len(reports),
            "pending_reports": report_status_counts["pending"],
            "verified_reports": report_status_counts["verified"],
            "active_alerts": sum(1 for a in alerts if a.is_active),
            "telegram_subscriptions": db.query(TelegramSubscription).filter(
                TelegramSubscription.is_active.is_(True)
            ).count(),
        },
        "risk_distribution": [
            {"level": level, "count": count} for level, count in risk_counts.items()
        ],
        "weekly_scans": list(day_buckets.values()),
        "report_status_breakdown": [
            {"status": st, "count": cnt} for st, cnt in report_status_counts.items()
        ],
        "report_categories": [
            {"category": cat, "count": cnt} for cat, cnt in sorted(report_category_counts.items())
        ],
        "alert_severity_breakdown": [
            {"severity": sev, "count": cnt} for sev, cnt in alert_severity_counts.items()
        ],
    }


@router.get("/pending-reports", summary="Pending scam reports moderation queue")
def admin_pending_reports(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """List pending scam reports with evidence summary and duplicate indicators."""
    query = db.query(ScamReport).filter(ScamReport.status == "pending")
    total = query.count()
    reports = (
        query.order_by(ScamReport.report_count.desc(), ScamReport.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    enriched: list[dict[str, Any]] = []
    for r in reports:
        scan_filters = []
        if r.job_url_hash:
            scan_filters.append(JobScan.job_url_hash == r.job_url_hash)
        if r.contact_hash:
            scan_filters.append(JobScan.contact_email_hash == r.contact_hash)
            scan_filters.append(JobScan.contact_phone_hash == r.contact_hash)
        matching_scans = db.query(JobScan).filter(or_(*scan_filters)).count() if scan_filters else 0

        related_filters = []
        if r.job_url_hash:
            related_filters.append(ScamReport.job_url_hash == r.job_url_hash)
        if r.contact_hash:
            related_filters.append(ScamReport.contact_hash == r.contact_hash)
        related_reports = (
            db.query(ScamReport)
            .filter(ScamReport.id != r.id, or_(*related_filters))
            .count()
            if related_filters
            else 0
        )

        enriched.append(
            {
                "id": r.id,
                "reporter_id": r.reporter_id,
                "company_name": r.company_name,
                "job_title": r.job_title,
                "contact_type": r.contact_type,
                "scam_category": r.scam_category,
                "description": r.description,
                "evidence_urls": r.evidence_urls or [],
                "status": r.status,
                "report_count": r.report_count,
                "duplicate_indicators": {
                    "confirmations": r.report_count,
                    "dedup_hash_prefix": f"{r.dedup_hash[:12]}…" if r.dedup_hash else None,
                    "has_hashed_url": bool(r.job_url_hash),
                    "has_hashed_contact": bool(r.contact_hash),
                    "matching_job_scans": matching_scans,
                    "related_reports": related_reports,
                },
                "created_at": r.created_at,
                "updated_at": r.updated_at,
            }
        )

    return {"total": total, "items": enriched}


@router.post(
    "/verify-report/{report_id}",
    summary="Verify a pending scam report, publish a CommunityAlert, and notify users",
)
def admin_verify_report(
    report_id: int,
    payload: VerifyReportRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> dict[str, Any]:
    """Verify report, create a CommunityAlert, and emit in-app notifications."""
    report = db.query(ScamReport).filter(ScamReport.id == report_id).first()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scam report not found.")

    report.status = "verified"
    severity = _normalize_alert_severity(payload.risk_level)
    alert_title = (
        payload.alert_title.strip()
        if payload.alert_title and payload.alert_title.strip()
        else f"Verified Scam Alert: {report.company_name or report.job_title or 'Suspicious Job Posting'}"
    )
    summary_parts = [report.description.strip()]
    if payload.admin_notes and payload.admin_notes.strip():
        summary_parts.append(f"Admin note: {payload.admin_notes.strip()}")
    alert_summary = " ".join(summary_parts)

    alert = CommunityAlert(
        created_by_id=admin_user.id,
        source_report_id=report.id,
        title=alert_title[:255],
        summary=alert_summary[:5000],
        severity=severity,
        scam_category=report.scam_category,
        indicator_hash=report.contact_hash or report.job_url_hash,
        affected_company=report.company_name,
        is_active=True,
    )
    db.add(alert)
    db.flush()

    notified_users = 0
    notified_ids: set[int] = set()
    if payload.notify_users:
        active_users = db.query(User.id).filter(User.is_active.is_(True)).all()
        for (uid,) in active_users:
            db.add(
                Notification(
                    user_id=uid,
                    alert_id=alert.id,
                    title=f"[{severity.upper()}] {alert.title}",
                    message=alert.summary,
                    notification_type="alert",
                    channel="in_app",
                )
            )
            notified_users += 1
            notified_ids.add(uid)

    if report.reporter_id is not None and report.reporter_id not in notified_ids:
        db.add(
            Notification(
                user_id=report.reporter_id,
                alert_id=alert.id,
                title=f"Your scam report #{report.id} was verified",
                message=(
                    f"Thank you for reporting '{report.company_name or 'this posting'}'. "
                    f"A community alert ('{alert.title}') has been published."
                ),
                notification_type="report_update",
                channel="in_app",
            )
        )
        notified_users += 1

    db.commit()
    db.refresh(report)
    db.refresh(alert)

    # Trigger Telegram alerts ONLY when an admin verifies a scam report
    telegram_result = notify_subscribers_on_verified_alert(db, alert)

    return {
        "report": {
            "id": report.id,
            "status": report.status,
            "updated_at": report.updated_at,
        },
        "alert": {
            "id": alert.id,
            "title": alert.title,
            "severity": alert.severity,
            "is_active": alert.is_active,
            "published_at": alert.published_at,
        },
        "users_notified": notified_users,
        "telegram_delivery": telegram_result,
    }


@router.post(
    "/reject-report/{report_id}",
    summary="Reject a pending scam report with optional admin notes",
)
def admin_reject_report(
    report_id: int,
    payload: RejectReportRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Mark a scam report as rejected and notify the reporter if registered."""
    report = db.query(ScamReport).filter(ScamReport.id == report_id).first()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scam report not found.")

    report.status = "rejected"
    if report.reporter_id is not None:
        note_suffix = (
            f" Reason: {payload.admin_notes.strip()}"
            if payload.admin_notes and payload.admin_notes.strip()
            else ""
        )
        db.add(
            Notification(
                user_id=report.reporter_id,
                title=f"Scam report #{report.id} reviewed: rejected",
                message=(
                    f"Your report regarding '{report.company_name or 'a job posting'}' "
                    f"was not published as a community alert.{note_suffix}"
                ),
                notification_type="report_update",
                channel="in_app",
            )
        )

    db.commit()
    db.refresh(report)

    return {
        "id": report.id,
        "status": report.status,
        "updated_at": report.updated_at,
    }


@router.get("/community-alerts", summary="List all community alerts (active and inactive)")
def admin_list_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return all community alerts for admin management."""
    query = db.query(CommunityAlert)
    total = query.count()
    items = (
        query.order_by(CommunityAlert.published_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "total": total,
        "items": [
            {
                "id": a.id,
                "source_report_id": a.source_report_id,
                "title": a.title,
                "summary": a.summary,
                "severity": a.severity,
                "scam_category": a.scam_category,
                "affected_company": a.affected_company,
                "is_active": a.is_active,
                "published_at": a.published_at,
                "expires_at": a.expires_at,
            }
            for a in items
        ],
    }
