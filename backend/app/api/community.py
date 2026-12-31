"""Community scam reports, alerts, notifications, and ML model metadata endpoints."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.ml.predictor import (
    DEFAULT_MODEL_DIR,
    METRICS_FILENAME,
    MODEL_FILENAME,
    VECTORIZER_FILENAME,
    is_model_loaded,
)
from app.notifications.telegram_service import encrypt_chat_id
from app.models.entities import (
    CommunityAlert,
    Notification,
    ScamReport,
    TelegramSubscription,
    User,
)
from app.security.auth import get_current_user, get_optional_current_user
from app.security.hashing import hash_contact, hash_url, hmac_sha256

router = APIRouter(prefix="/api", tags=["Community & Model"])


class CreateScamReportRequest(BaseModel):
    company_name: str | None = Field(default=None, max_length=255)
    job_title: str | None = Field(default=None, max_length=255)
    job_url: str | None = Field(default=None, max_length=2048)
    contact_value: str | None = Field(
        default=None,
        max_length=255,
        description="Email, phone, Telegram/WhatsApp handle (stored ONLY as HMAC-SHA-256 hash).",
    )
    contact_type: str | None = Field(
        default=None,
        pattern="^(email|phone|telegram|whatsapp|url)$",
    )
    scam_category: str = Field(
        pattern="^(advance_fee|phishing|fake_check|impersonation|identity_theft|other)$"
    )
    description: str = Field(min_length=10, max_length=5000)
    evidence_urls: list[str] | None = Field(default=None, max_length=10)


@router.post(
    "/scam-reports",
    status_code=status.HTTP_201_CREATED,
    summary="Submit a scam report with HMAC-SHA-256 deduplication",
)
def submit_scam_report(
    payload: CreateScamReportRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> dict[str, Any]:
    """Store a privacy-conscious scam report, incrementing count if a duplicate already exists."""
    job_url_hash = hash_url(payload.job_url) if payload.job_url and payload.job_url.strip() else None
    contact_hash = (
        hash_contact(payload.contact_value)
        if payload.contact_value and payload.contact_value.strip()
        else None
    )

    fingerprint_source = "|".join(
        [
            (payload.company_name or "").strip().lower(),
            job_url_hash or "",
            contact_hash or "",
            payload.scam_category,
            " ".join(payload.description.strip().lower().split())[:200],
        ]
    )
    dedup_hash = hmac_sha256(fingerprint_source)

    existing = db.query(ScamReport).filter(ScamReport.dedup_hash == dedup_hash).first()
    if existing is not None:
        existing.report_count += 1
        db.commit()
        db.refresh(existing)
        return {
            "id": existing.id,
            "status": existing.status,
            "deduplicated": True,
            "report_count": existing.report_count,
            "message": "Matching report already exists; incremented report confirmation count.",
        }

    report = ScamReport(
        reporter_id=current_user.id if current_user else None,
        company_name=payload.company_name,
        job_title=payload.job_title,
        job_url_hash=job_url_hash,
        contact_hash=contact_hash,
        contact_type=payload.contact_type,
        scam_category=payload.scam_category,
        description=payload.description,
        evidence_urls=payload.evidence_urls,
        dedup_hash=dedup_hash,
        status="pending",
        report_count=1,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return {
        "id": report.id,
        "status": report.status,
        "deduplicated": False,
        "report_count": report.report_count,
        "company_name": report.company_name,
        "scam_category": report.scam_category,
        "created_at": report.created_at,
        "message": "Scam report submitted for review. Contacts and URLs were stored only as HMAC-SHA-256 hashes.",
    }


@router.get("/scam-reports", summary="List community scam reports (privacy-safe)")
def list_scam_reports(
    report_status: str | None = Query(default=None, alias="status", pattern="^(pending|verified|rejected)$"),
    scam_category: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """List submitted scam reports without exposing reporter identities or raw contacts."""
    query = db.query(ScamReport)
    if report_status:
        query = query.filter(ScamReport.status == report_status)
    else:
        # Public listing omits rejected reports by default
        query = query.filter(ScamReport.status != "rejected")
    if scam_category:
        query = query.filter(ScamReport.scam_category == scam_category)

    total = query.count()
    items = (
        query.order_by(ScamReport.report_count.desc(), ScamReport.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "id": r.id,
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


@router.get("/community-alerts", summary="List active community scam alerts")
def list_community_alerts(
    severity: str | None = Query(default=None, pattern="^(low|medium|high|critical)$"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return active published community alerts."""
    query = db.query(CommunityAlert).filter(CommunityAlert.is_active.is_(True))
    if severity:
        query = query.filter(CommunityAlert.severity == severity)

    total = query.count()
    alerts = (
        query.order_by(CommunityAlert.published_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "id": a.id,
                "title": a.title,
                "summary": a.summary,
                "severity": a.severity,
                "scam_category": a.scam_category,
                "affected_company": a.affected_company,
                "published_at": a.published_at,
                "expires_at": a.expires_at,
            }
            for a in alerts
        ],
    }


@router.get("/notifications", summary="List authenticated user's notifications")
def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Return in-app notifications for the current user."""
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))

    items = query.order_by(Notification.created_at.desc()).limit(limit).all()
    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .count()
    )

    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": n.id,
                "alert_id": n.alert_id,
                "title": n.title,
                "message": n.message,
                "notification_type": n.notification_type,
                "channel": n.channel,
                "is_read": n.is_read,
                "read_at": n.read_at,
                "created_at": n.created_at,
            }
            for n in items
        ],
    }


@router.patch(
    "/notifications/{notification_id}/read",
    summary="Mark a notification as read",
)
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Mark one of the current user's notifications as read."""
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")

    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notif)

    return {"id": notif.id, "is_read": notif.is_read, "read_at": notif.read_at}


@router.get("/model/status", summary="Check ML fraud model availability")
def get_model_status() -> dict[str, Any]:
    """Report whether the trained LightGBM + TF-IDF model artifacts are available."""
    model_path = DEFAULT_MODEL_DIR / MODEL_FILENAME
    vectorizer_path = DEFAULT_MODEL_DIR / VECTORIZER_FILENAME
    metrics_path = DEFAULT_MODEL_DIR / METRICS_FILENAME

    available = is_model_loaded()
    return {
        "model_ready": available,
        "status": "ready" if available else "model_not_trained",
        "model_dir": str(DEFAULT_MODEL_DIR),
        "artifacts": {
            MODEL_FILENAME: model_path.is_file(),
            VECTORIZER_FILENAME: vectorizer_path.is_file(),
            METRICS_FILENAME: metrics_path.is_file(),
        },
        "message": (
            "LightGBM fraud detection model is loaded and ready for inference."
            if available
            else (
                "ML model has not been trained yet. Place 'fake_job_postings.csv' in "
                "'dataset/raw/' and run 'python -m training.train_model'. "
                "Detection endpoints remain active using heuristic, URL, verification, "
                "and community report signals."
            )
        ),
    }


@router.get("/model/metrics", summary="Retrieve real evaluation metrics from training")
def get_model_metrics() -> dict[str, Any]:
    """Return real metrics from backend/trained_models/model_metrics.json (never fabricated)."""
    metrics_path = DEFAULT_MODEL_DIR / METRICS_FILENAME
    if not metrics_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "No trained model metrics found yet. Download the EMSCAD dataset to "
                "'dataset/raw/fake_job_postings.csv' and run 'python -m training.train_model' "
                "to generate real evaluation metrics."
            ),
        )

    try:
        data = json.loads(metrics_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read model metrics file: {exc}",
        ) from exc

    return data


# ---------------------------------------------------------------------------
# Telegram Subscription Status (for Profile / Settings)
# ---------------------------------------------------------------------------
class TelegramSubscriptionRequest(BaseModel):
    chat_id: str = Field(min_length=3, max_length=64)
    username: str | None = Field(default=None, max_length=100)
    min_severity: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    keywords: list[str] | None = Field(default=None, max_length=20)


@router.get("/telegram/subscription", summary="Get current user's Telegram alert subscription status")
def get_telegram_subscription(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Return the authenticated user's Telegram subscription state (no raw chat_id exposed)."""
    sub = (
        db.query(TelegramSubscription)
        .filter(TelegramSubscription.user_id == current_user.id)
        .order_by(TelegramSubscription.updated_at.desc())
        .first()
    )
    if sub is None:
        return {
            "subscribed": False,
            "is_active": False,
            "min_severity": "medium",
            "keywords": [],
            "updated_at": None,
        }
    return {
        "subscribed": True,
        "id": sub.id,
        "is_active": sub.is_active,
        "min_severity": sub.min_severity,
        "keywords": sub.keywords or [],
        "chat_id_hash_preview": f"{sub.chat_id_hash[:10]}…",
        "created_at": sub.created_at,
        "updated_at": sub.updated_at,
    }


@router.post("/telegram/subscription", summary="Create or update Telegram alert subscription")
def upsert_telegram_subscription(
    payload: TelegramSubscriptionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Link or update a hashed Telegram chat subscription for the current user."""
    chat_id_hash = hash_contact(payload.chat_id)
    username_hash = hash_contact(payload.username) if payload.username and payload.username.strip() else None

    sub = (
        db.query(TelegramSubscription)
        .filter(
            (TelegramSubscription.user_id == current_user.id)
            | (TelegramSubscription.chat_id_hash == chat_id_hash)
        )
        .first()
    )
    if sub is None:
        sub = TelegramSubscription(
            user_id=current_user.id,
            chat_id_hash=chat_id_hash,
            chat_id_encrypted=encrypt_chat_id(payload.chat_id),
            username_hash=username_hash,
            is_active=True,
            min_severity=payload.min_severity,
            keywords=payload.keywords or [],
        )
        db.add(sub)
    else:
        sub.user_id = current_user.id
        sub.chat_id_hash = chat_id_hash
        sub.chat_id_encrypted = encrypt_chat_id(payload.chat_id)
        sub.username_hash = username_hash
        sub.is_active = True
        sub.min_severity = payload.min_severity
        sub.keywords = payload.keywords or []

    db.commit()
    db.refresh(sub)

    return {
        "subscribed": True,
        "id": sub.id,
        "is_active": sub.is_active,
        "min_severity": sub.min_severity,
        "keywords": sub.keywords or [],
        "chat_id_hash_preview": f"{sub.chat_id_hash[:10]}…",
        "updated_at": sub.updated_at,
    }


@router.delete("/telegram/subscription", summary="Deactivate Telegram alert subscription")
def deactivate_telegram_subscription(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Disable Telegram alerts for the current user."""
    sub = (
        db.query(TelegramSubscription)
        .filter(TelegramSubscription.user_id == current_user.id)
        .first()
    )
    if sub is not None:
        sub.is_active = False
        db.commit()
    return {"subscribed": bool(sub), "is_active": False}
