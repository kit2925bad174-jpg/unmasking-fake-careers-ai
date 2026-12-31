"""Company verification, recruiter verification, and user scan history endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import CompanyCheck, JobScan, RecruiterCheck, User
from app.security.auth import get_current_user, get_optional_current_user
from app.services.company_verifier import verify_company, verify_recruiter

router = APIRouter(prefix="/api", tags=["Verification & History"])


class VerifyCompanyRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=255)
    website_url: str | None = Field(default=None, max_length=2048)
    domain: str | None = Field(default=None, max_length=255)
    registration_number: str | None = Field(default=None, max_length=100)


class VerifyRecruiterRequest(BaseModel):
    recruiter_name: str | None = Field(default=None, max_length=255)
    company_claimed: str | None = Field(default=None, max_length=255)
    company_domain: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    linkedin_url: str | None = Field(default=None, max_length=2048)


@router.post("/verify-company", summary="Verify company website and domain consistency")
def verify_company_endpoint(
    payload: VerifyCompanyRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> dict[str, Any]:
    """Return Verified, Partially Verified, Unverified, or Suspicious status."""
    result = verify_company(
        payload.company_name,
        website_url=payload.website_url,
        domain=payload.domain,
        registration_number=payload.registration_number,
    )

    record = CompanyCheck(
        user_id=current_user.id if current_user else None,
        company_name=result["company_name"],
        domain=result["domain"],
        domain_hash=result["domain_hash"],
        website_url=payload.website_url,
        registration_number=payload.registration_number,
        ssl_valid=result["uses_https"],
        reputation_score=result["reputation_score"],
        risk_level=result["risk_level"],
        verification_status=result["verification_status"],
        evidence={"items": result["evidence"], "domain_matches_company": result["domain_matches_company"]},
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "check_id": record.id,
        **result,
        "created_at": record.created_at,
    }


@router.post("/verify-recruiter", summary="Verify recruiter email domain and profile consistency")
def verify_recruiter_endpoint(
    payload: VerifyRecruiterRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> dict[str, Any]:
    """Check recruiter email/domain alignment and store HMAC-hashed contact identifiers."""
    result = verify_recruiter(
        recruiter_name=payload.recruiter_name,
        company_claimed=payload.company_claimed,
        company_domain=payload.company_domain,
        email=payload.email,
        phone=payload.phone,
        linkedin_url=payload.linkedin_url,
    )

    record = RecruiterCheck(
        user_id=current_user.id if current_user else None,
        recruiter_name=payload.recruiter_name,
        company_claimed=payload.company_claimed,
        email_hash=result["email_hash"],
        email_domain=result["email_domain"],
        phone_hash=result["phone_hash"],
        linkedin_url=payload.linkedin_url,
        linkedin_url_hash=result["linkedin_url_hash"],
        is_free_email_provider=result["is_free_email_provider"],
        domain_matches_company=result["domain_matches_company"],
        risk_score=float(result["risk_score"]),
        risk_level=result["risk_level"],
        findings=result["findings"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "check_id": record.id,
        **result,
        "created_at": record.created_at,
    }


@router.get("/scan-history", summary="Retrieve authenticated user's scan and verification history")
def get_scan_history(
    scan_type: str = Query(
        default="all",
        pattern="^(all|jobs|companies|recruiters)$",
        description="Filter history by type: all, jobs, companies, recruiters",
    ),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Return the authenticated user's saved job scans, company checks, and recruiter checks."""
    response: dict[str, Any] = {"user_id": current_user.id}

    if scan_type in ("all", "jobs"):
        jobs = (
            db.query(JobScan)
            .filter(JobScan.user_id == current_user.id)
            .order_by(JobScan.created_at.desc())
            .limit(limit)
            .all()
        )
        response["job_scans"] = [
            {
                "id": j.id,
                "job_title": j.job_title,
                "company_name": j.company_name,
                "job_url": j.job_url,
                "risk_score": j.risk_score,
                "risk_level": j.risk_level,
                "verdict": j.verdict,
                "red_flags": j.red_flags,
                "created_at": j.created_at,
            }
            for j in jobs
        ]

    if scan_type in ("all", "companies"):
        companies = (
            db.query(CompanyCheck)
            .filter(CompanyCheck.user_id == current_user.id)
            .order_by(CompanyCheck.created_at.desc())
            .limit(limit)
            .all()
        )
        response["company_checks"] = [
            {
                "id": c.id,
                "company_name": c.company_name,
                "domain": c.domain,
                "verification_status": c.verification_status,
                "reputation_score": c.reputation_score,
                "risk_level": c.risk_level,
                "created_at": c.created_at,
            }
            for c in companies
        ]

    if scan_type in ("all", "recruiters"):
        recruiters = (
            db.query(RecruiterCheck)
            .filter(RecruiterCheck.user_id == current_user.id)
            .order_by(RecruiterCheck.created_at.desc())
            .limit(limit)
            .all()
        )
        response["recruiter_checks"] = [
            {
                "id": r.id,
                "recruiter_name": r.recruiter_name,
                "company_claimed": r.company_claimed,
                "email_domain": r.email_domain,
                "is_free_email_provider": r.is_free_email_provider,
                "domain_matches_company": r.domain_matches_company,
                "risk_score": r.risk_score,
                "risk_level": r.risk_level,
                "created_at": r.created_at,
            }
            for r in recruiters
        ]

    return response
