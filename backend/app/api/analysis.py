"""Detection API endpoints: analyze jobs, messages, URLs, and PDF offer letters."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.document_analysis.pdf_inspector import MAX_PDF_BYTES, inspect_pdf_offer_letter
from app.ml.predictor import predict_job_fraud
from app.models.entities import JobScan, User
from app.security.auth import get_optional_current_user
from app.security.hashing import hash_contact, hash_url
from app.services.company_verifier import verify_company, verify_recruiter
from app.services.message_analyzer import analyze_message
from app.services.risk_engine import (
    calculate_risk_score,
    lookup_community_report_matches,
)
from app.services.url_analyzer import analyze_url

router = APIRouter(prefix="/api", tags=["Fraud Analysis"])


class AnalyzeJobRequest(BaseModel):
    job_title: str | None = Field(default=None, max_length=255)
    company_name: str | None = Field(default=None, max_length=255)
    job_description: str = Field(min_length=5, max_length=50000)
    job_url: str | None = Field(default=None, max_length=2048)
    company_website: str | None = Field(default=None, max_length=2048)
    recruiter_email: str | None = Field(default=None, max_length=255)
    recruiter_phone: str | None = Field(default=None, max_length=64)
    recruiter_linkedin: str | None = Field(default=None, max_length=2048)


class AnalyzeMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    company_name: str | None = Field(default=None, max_length=255)
    sender_contact: str | None = Field(default=None, max_length=255)


class AnalyzeURLRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)
    company_name: str | None = Field(default=None, max_length=255)


@router.post("/analyze-job", summary="Analyze a job posting for scam risk")
def analyze_job_endpoint(
    payload: AnalyzeJobRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> dict[str, Any]:
    """Combine ML prediction, text heuristics, URL checks, verification, and community reports."""
    combined_text = " ".join(
        part for part in (payload.job_title, payload.company_name, payload.job_description) if part
    )

    ml_result = predict_job_fraud(combined_text)
    msg_result = analyze_message(payload.job_description, company_name=payload.company_name)

    url_result = (
        analyze_url(payload.job_url, company_name=payload.company_name)
        if payload.job_url and payload.job_url.strip()
        else None
    )

    company_result = (
        verify_company(
            payload.company_name,
            website_url=payload.company_website,
        )
        if payload.company_name and payload.company_name.strip()
        else None
    )

    recruiter_result = (
        verify_recruiter(
            company_claimed=payload.company_name,
            email=payload.recruiter_email,
            phone=payload.recruiter_phone,
            linkedin_url=payload.recruiter_linkedin,
            company_domain=(company_result or {}).get("domain"),
        )
        if any(
            v and v.strip()
            for v in (payload.recruiter_email, payload.recruiter_phone, payload.recruiter_linkedin)
        )
        else None
    )

    job_url_hash = hash_url(payload.job_url) if payload.job_url and payload.job_url.strip() else None
    contact_email_hash = (
        hash_contact(payload.recruiter_email)
        if payload.recruiter_email and payload.recruiter_email.strip()
        else None
    )
    contact_phone_hash = (
        hash_contact(payload.recruiter_phone)
        if payload.recruiter_phone and payload.recruiter_phone.strip()
        else None
    )

    community_matches = lookup_community_report_matches(
        db,
        job_url_hash=job_url_hash,
        contact_hashes=[h for h in (contact_email_hash, contact_phone_hash) if h],
    )

    risk = calculate_risk_score(
        ml_result=ml_result,
        message_result=msg_result,
        url_result=url_result,
        company_result=company_result,
        recruiter_result=recruiter_result,
        community_matches=community_matches,
    )

    scan = JobScan(
        user_id=current_user.id if current_user else None,
        job_title=payload.job_title,
        company_name=payload.company_name,
        job_url=payload.job_url,
        job_url_hash=job_url_hash,
        job_description=payload.job_description,
        contact_email_hash=contact_email_hash,
        contact_phone_hash=contact_phone_hash,
        risk_score=float(risk["risk_score"]),
        risk_level=risk["risk_level"],
        verdict=(
            "high_risk"
            if risk["risk_score"] >= 60
            else "moderate_risk"
            if risk["risk_score"] >= 30
            else "low_risk"
        ),
        red_flags=risk["reasons"],
        analysis_summary=msg_result["summary"],
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)

    return {
        "scan_id": scan.id,
        "risk_score": risk["risk_score"],
        "risk_level": risk["risk_level"],
        "reasons": risk["reasons"],
        "component_scores": risk["component_scores"],
        "weights_used": risk["weights_used"],
        "ml_analysis": ml_result,
        "text_analysis": msg_result,
        "url_analysis": url_result,
        "company_verification": company_result,
        "recruiter_verification": recruiter_result,
        "community_matches": risk["community_matches"],
        "disclaimer": risk["disclaimer"],
        "created_at": scan.created_at,
    }


@router.post("/analyze-message", summary="Analyze a pasted WhatsApp/SMS recruitment message")
def analyze_message_endpoint(
    payload: AnalyzeMessageRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Check pasted recruitment messages for fees, OTP/bank requests, urgency, and URLs."""
    msg_result = analyze_message(payload.message, company_name=payload.company_name)
    ml_result = predict_job_fraud(payload.message)

    contact_hash = (
        hash_contact(payload.sender_contact)
        if payload.sender_contact and payload.sender_contact.strip()
        else None
    )
    first_url_hash = (
        hash_url(msg_result["embedded_urls"][0]["url"])
        if msg_result["embedded_urls"]
        else None
    )
    community_matches = lookup_community_report_matches(
        db,
        job_url_hash=first_url_hash,
        contact_hashes=[contact_hash] if contact_hash else [],
    )

    risk = calculate_risk_score(
        ml_result=ml_result,
        message_result=msg_result,
        community_matches=community_matches,
    )

    return {
        "risk_score": risk["risk_score"],
        "risk_level": risk["risk_level"],
        "reasons": risk["reasons"],
        "component_scores": risk["component_scores"],
        "message_analysis": msg_result,
        "ml_analysis": ml_result,
        "community_matches": risk["community_matches"],
        "disclaimer": risk["disclaimer"],
    }


@router.post("/analyze-url", summary="Statically analyze a URL (SSRF-safe, no outbound fetch)")
def analyze_url_endpoint(
    payload: AnalyzeURLRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Validate URL syntax and inspect lexical phishing/SSRF risk indicators."""
    url_result = analyze_url(payload.url, company_name=payload.company_name)
    url_hash = hash_url(payload.url) if url_result.get("is_valid") else None
    community_matches = lookup_community_report_matches(db, job_url_hash=url_hash)
    risk = calculate_risk_score(url_result=url_result, community_matches=community_matches)

    return {
        "url_analysis": url_result,
        "url_hash": url_hash,
        "risk_score": risk["risk_score"],
        "risk_level": risk["risk_level"],
        "reasons": risk["reasons"],
        "community_matches": risk["community_matches"],
        "disclaimer": risk["disclaimer"],
    }


@router.post("/analyze-document", summary="Inspect an uploaded PDF offer letter (max 5 MB)")
async def analyze_document_endpoint(
    file: UploadFile = File(...),
    company_name: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Validate MIME/size/header and inspect PDF metadata, embedded images, and text."""
    content = await file.read(MAX_PDF_BYTES + 1)
    if len(content) > MAX_PDF_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the maximum allowed size of {MAX_PDF_BYTES // (1024 * 1024)} MB.",
        )

    try:
        pdf_report = inspect_pdf_offer_letter(
            content,
            content_type=file.content_type,
            filename=file.filename,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    extracted_text = pdf_report.pop("extracted_text", "")
    text_analysis = (
        analyze_message(extracted_text, company_name=company_name)
        if extracted_text
        else None
    )
    ml_analysis = predict_job_fraud(extracted_text) if extracted_text else None

    first_url_hash = (
        hash_url(text_analysis["embedded_urls"][0]["url"])
        if text_analysis and text_analysis.get("embedded_urls")
        else None
    )
    community_matches = lookup_community_report_matches(db, job_url_hash=first_url_hash)

    risk = calculate_risk_score(
        ml_result=ml_analysis,
        message_result=text_analysis,
        community_matches=community_matches,
    )

    return {
        "document_inspection": pdf_report,
        "text_analysis": text_analysis,
        "ml_analysis": ml_analysis,
        "combined_risk": risk,
        "disclaimer": pdf_report["disclaimer"],
    }
