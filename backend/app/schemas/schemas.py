"""Pydantic v2 request and response schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ORMBaseSchema(BaseModel):
    """Base schema configured for SQLAlchemy ORM serialization."""

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# General / Health
# ---------------------------------------------------------------------------
class HealthResponse(BaseModel):
    status: str
    app_name: str
    environment: str
    version: str
    database: str


# ---------------------------------------------------------------------------
# Authentication & Users
# ---------------------------------------------------------------------------
class UserRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters long.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes.")
        return value


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class UserResponse(ORMBaseSchema):
    id: int
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


# ---------------------------------------------------------------------------
# Domain Entity Response Schemas (Foundation)
# ---------------------------------------------------------------------------
class JobScanResponse(ORMBaseSchema):
    id: int
    user_id: int | None = None
    job_title: str | None = None
    company_name: str | None = None
    job_url: str | None = None
    job_url_hash: str | None = None
    risk_score: float
    risk_level: str
    verdict: str
    red_flags: list[Any] | None = None
    analysis_summary: str | None = None
    created_at: datetime


class CompanyCheckResponse(ORMBaseSchema):
    id: int
    user_id: int | None = None
    company_name: str
    domain: str | None = None
    domain_hash: str | None = None
    website_url: str | None = None
    domain_age_days: int | None = None
    ssl_valid: bool | None = None
    has_whois_privacy: bool | None = None
    reputation_score: float
    risk_level: str
    verification_status: str
    evidence: dict[str, Any] | None = None
    created_at: datetime


class RecruiterCheckResponse(ORMBaseSchema):
    id: int
    user_id: int | None = None
    recruiter_name: str | None = None
    company_claimed: str | None = None
    email_hash: str | None = None
    email_domain: str | None = None
    is_free_email_provider: bool
    domain_matches_company: bool | None = None
    risk_score: float
    risk_level: str
    findings: list[Any] | None = None
    created_at: datetime


class ScamReportResponse(ORMBaseSchema):
    id: int
    reporter_id: int | None = None
    company_name: str | None = None
    job_title: str | None = None
    contact_type: str | None = None
    scam_category: str
    description: str
    evidence_urls: list[str] | None = None
    status: str
    report_count: int
    created_at: datetime
    updated_at: datetime


class CommunityAlertResponse(ORMBaseSchema):
    id: int
    title: str
    summary: str
    severity: str
    scam_category: str | None = None
    affected_company: str | None = None
    is_active: bool
    published_at: datetime
    expires_at: datetime | None = None


class NotificationResponse(ORMBaseSchema):
    id: int
    user_id: int
    alert_id: int | None = None
    title: str
    message: str
    notification_type: str
    channel: str
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class TelegramSubscriptionResponse(ORMBaseSchema):
    id: int
    user_id: int | None = None
    chat_id_hash: str
    is_active: bool
    min_severity: str
    keywords: list[str] | None = None
    created_at: datetime
    updated_at: datetime
