"""Core SQLAlchemy ORM entities for Unmasking Fake Careers AI."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(Base):
    """Registered platform user."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    email_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    # Relationships
    job_scans: Mapped[list["JobScan"]] = relationship(back_populates="user")
    company_checks: Mapped[list["CompanyCheck"]] = relationship(back_populates="user")
    recruiter_checks: Mapped[list["RecruiterCheck"]] = relationship(back_populates="user")
    scam_reports: Mapped[list["ScamReport"]] = relationship(back_populates="reporter")
    created_alerts: Mapped[list["CommunityAlert"]] = relationship(back_populates="created_by")
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    telegram_subscriptions: Mapped[list["TelegramSubscription"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class JobScan(Base):
    """Analyzed job posting scan record with hashed contact/URL indicators."""

    __tablename__ = "job_scans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    job_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    job_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    job_url_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    job_description: Mapped[str] = mapped_column(Text, nullable=False)
    contact_email_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    contact_phone_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), default="unknown", nullable=False, index=True)
    verdict: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)
    red_flags: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    analysis_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    user: Mapped["User | None"] = relationship(back_populates="job_scans")


class CompanyCheck(Base):
    """Domain and legitimacy verification check for an employer."""

    __tablename__ = "company_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    domain_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    website_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    domain_age_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ssl_valid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    has_whois_privacy: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    reputation_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), default="unknown", nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(
        String(30), default="unverified", nullable=False
    )
    evidence: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    user: Mapped["User | None"] = relationship(back_populates="company_checks")


class RecruiterCheck(Base):
    """Verification check for a recruiter identity and contact footprint."""

    __tablename__ = "recruiter_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    recruiter_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    company_claimed: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    email_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    email_domain: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    phone_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    linkedin_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    linkedin_url_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    is_free_email_provider: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    domain_matches_company: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), default="unknown", nullable=False, index=True)
    findings: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    user: Mapped["User | None"] = relationship(back_populates="recruiter_checks")


class ScamReport(Base):
    """User-submitted scam report with HMAC-SHA-256 deduplication fingerprints."""

    __tablename__ = "scam_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reporter_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    job_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    job_url_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    contact_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    contact_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    scam_category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_urls: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    dedup_hash: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)
    report_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    reporter: Mapped["User | None"] = relationship(back_populates="scam_reports")
    alerts: Mapped[list["CommunityAlert"]] = relationship(back_populates="source_report")


class CommunityAlert(Base):
    """Published community-wide warning about verified fake career campaigns."""

    __tablename__ = "community_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    created_by_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_report_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("scam_reports.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="medium", nullable=False, index=True)
    scam_category: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    indicator_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    affected_company: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_by: Mapped["User | None"] = relationship(back_populates="created_alerts")
    source_report: Mapped["ScamReport | None"] = relationship(back_populates="alerts")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="alert")


class Notification(Base):
    """Per-user notification for alerts, scan completions, and report updates."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alert_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("community_alerts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[str] = mapped_column(String(30), default="alert", nullable=False)
    channel: Mapped[str] = mapped_column(String(20), default="in_app", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="notifications")
    alert: Mapped["CommunityAlert | None"] = relationship(back_populates="notifications")


class TelegramSubscription(Base):
    """Telegram alert subscription using hashed chat/username identifiers."""

    __tablename__ = "telegram_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    chat_id_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    chat_id_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    username_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    min_severity: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    keywords: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped["User | None"] = relationship(back_populates="telegram_subscriptions")
