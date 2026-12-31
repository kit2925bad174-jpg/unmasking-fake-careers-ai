"""Automated API tests for Unmasking Fake Careers AI using pytest and FastAPI TestClient."""

from __future__ import annotations

import io
from collections.abc import Generator
from pathlib import Path
from unittest.mock import patch

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models.entities import User
from app.security.hashing import hash_contact, hash_password


@pytest.fixture()
def test_db_session_factory(tmp_path: Path):
    """Create an isolated SQLite database per test module/case."""
    db_file = tmp_path / "test_unmasking.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=engine)
    try:
        yield TestingSessionLocal
    finally:
        engine.dispose()


@pytest.fixture()
def client(test_db_session_factory) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test database."""

    def override_get_db() -> Generator[Session, None, None]:
        db = test_db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with patch("app.main.init_db", return_value=None):
        with TestClient(app) as test_client:
            yield test_client
    app.dependency_overrides.clear()


def _register_user(
    client: TestClient,
    email: str = "student@example.com",
    full_name: str = "Student Tester",
    password: str = "StrongPassword123!",
) -> dict:
    res = client.post(
        "/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _seed_admin(session_factory, email: str = "admin@example.com") -> None:
    db = session_factory()
    try:
        admin = User(
            email=email,
            email_hash=hash_contact(email),
            full_name="Admin Tester",
            password_hash=hash_password("AdminPassword123!"),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
    finally:
        db.close()


def _make_sample_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "Offer Letter from Acme Corp. Standard interview completed. No fees required.",
    )
    doc.set_metadata({"title": "Offer Letter", "author": "HR Team", "creator": "Python"})
    data = doc.tobytes()
    doc.close()
    return data


# ---------------------------------------------------------------------------
# 1. Registration & Login
# ---------------------------------------------------------------------------
def test_register_login_and_me(client: TestClient) -> None:
    reg = _register_user(client)
    assert "access_token" in reg
    assert reg["user"]["email"] == "student@example.com"
    assert reg["user"]["role"] == "user"

    # Duplicate email returns 409
    dup = client.post(
        "/auth/register",
        json={
            "email": "student@example.com",
            "full_name": "Duplicate",
            "password": "StrongPassword123!",
        },
    )
    assert dup.status_code == 409

    # Wrong password returns 401
    bad_login = client.post(
        "/auth/login",
        json={"email": "student@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login + /auth/me
    login = client.post(
        "/auth/login",
        json={"email": "student@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "student@example.com"


# ---------------------------------------------------------------------------
# 2. Job Analysis
# ---------------------------------------------------------------------------
def test_analyze_job_genuine_vs_scam(client: TestClient) -> None:
    genuine = client.post(
        "/api/analyze-job",
        json={
            "job_title": "Backend Engineer",
            "company_name": "Meridian Cloud",
            "job_description": (
                "We are hiring a Python FastAPI developer. Standard 30-minute video "
                "interview and technical assessment."
            ),
            "job_url": "https://careers.meridiancloud.com/jobs/1",
            "company_website": "https://meridiancloud.com",
            "recruiter_email": "careers@meridiancloud.com",
        },
    )
    assert genuine.status_code == 200
    assert genuine.json()["risk_score"] < 30
    assert genuine.json()["risk_level"] == "Low"

    scam = client.post(
        "/api/analyze-job",
        json={
            "job_title": "Work From Home Data Entry",
            "company_name": "QuickHire",
            "job_description": (
                "URGENT HIRING! Guaranteed job with immediate joining. "
                "Pay registration fee of Rs 1500 and share your OTP and bank details!"
            ),
            "job_url": "http://bit.ly/quickhire-offer",
            "recruiter_email": "quickhire.hr@gmail.com",
        },
    )
    assert scam.status_code == 200
    assert scam.json()["risk_score"] >= 80
    assert scam.json()["risk_level"] == "Very High"
    assert "disclaimer" in scam.json()


# ---------------------------------------------------------------------------
# 3. URL Checks (SSRF-safe)
# ---------------------------------------------------------------------------
def test_url_checks_and_ssrf_protection(client: TestClient) -> None:
    clean = client.post(
        "/api/analyze-url",
        json={"url": "https://careers.acmecorp.com/apply", "company_name": "Acme Corp"},
    )
    assert clean.status_code == 200
    assert clean.json()["url_analysis"]["ssrf_blocked"] is False
    assert clean.json()["risk_level"] == "Low"

    ssrf = client.post(
        "/api/analyze-url",
        json={"url": "http://169.254.169.254/latest/meta-data/"},
    )
    assert ssrf.status_code == 200
    assert ssrf.json()["url_analysis"]["ssrf_blocked"] is True
    assert ssrf.json()["risk_score"] >= 60

    shortened = client.post(
        "/api/analyze-url",
        json={"url": "http://bit.ly/free-job-offer"},
    )
    assert shortened.status_code == 200
    assert shortened.json()["url_analysis"]["is_shortened"] is True


# ---------------------------------------------------------------------------
# 4. PDF Offer Letter Inspection & Validation
# ---------------------------------------------------------------------------
def test_pdf_inspection_and_invalid_rejections(client: TestClient) -> None:
    # Invalid header (not a PDF) -> 400
    bad_header = client.post(
        "/api/analyze-document",
        files={"file": ("fake.pdf", io.BytesIO(b"not-a-pdf-header"), "application/pdf")},
    )
    assert bad_header.status_code == 400

    # Unsupported MIME type -> 400
    bad_mime = client.post(
        "/api/analyze-document",
        files={"file": ("image.png", io.BytesIO(b"%PDF-1.4\n"), "image/png")},
    )
    assert bad_mime.status_code == 400

    # Oversized (> 5 MB) -> 413
    oversized = client.post(
        "/api/analyze-document",
        files={
            "file": (
                "huge.pdf",
                io.BytesIO(b"%PDF-1.4\n" + b"0" * (5 * 1024 * 1024 + 64)),
                "application/pdf",
            )
        },
    )
    assert oversized.status_code == 413

    # Valid PDF -> 200
    valid_pdf = client.post(
        "/api/analyze-document",
        files={"file": ("offer.pdf", io.BytesIO(_make_sample_pdf_bytes()), "application/pdf")},
    )
    assert valid_pdf.status_code == 200
    payload = valid_pdf.json()
    assert payload["document_inspection"]["page_count"] == 1
    assert "do not prove forgery" in payload["disclaimer"].lower()


# ---------------------------------------------------------------------------
# 5. Scam Reporting & Admin Verification Authorization
# ---------------------------------------------------------------------------
def test_scam_report_and_admin_verification_authorization(
    client: TestClient, test_db_session_factory
) -> None:
    student_reg = _register_user(client, email="reporter@example.com")
    student_token = student_reg["access_token"]

    _seed_admin(test_db_session_factory, email="admin@example.com")
    admin_login = client.post(
        "/auth/login",
        json={"email": "admin@example.com", "password": "AdminPassword123!"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]

    # Student submits a scam report -> starts as pending
    report_payload = {
        "company_name": "FakeRecruit Co",
        "job_title": "Remote Assistant",
        "job_url": "https://fakerecruit.example/apply",
        "contact_value": "scam.contact@gmail.com",
        "contact_type": "email",
        "scam_category": "advance_fee",
        "description": "Demanded Rs 2500 registration fee before sending interview link.",
    }
    rep_res = client.post(
        "/api/scam-reports",
        json=report_payload,
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]
    assert rep_res.json()["status"] == "pending"

    # Public listing must NOT expose raw contact_value
    public_reports = client.get("/api/scam-reports")
    assert public_reports.status_code == 200
    assert "scam.contact@gmail.com" not in public_reports.text

    # Standard student MUST be forbidden (403) from admin endpoints
    forb_queue = client.get(
        "/api/admin/pending-reports",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert forb_queue.status_code == 403

    forb_verify = client.post(
        f"/api/admin/verify-report/{report_id}",
        json={"alert_title": "Unauthorized", "risk_level": "high"},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert forb_verify.status_code == 403

    # Admin can view queue and verify report -> publishes CommunityAlert + notifications + Telegram hook
    queue_res = client.get(
        "/api/admin/pending-reports",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert queue_res.status_code == 200
    assert queue_res.json()["total"] == 1

    with patch(
        "app.api.admin.notify_subscribers_on_verified_alert",
        return_value={"configured": False, "eligible_subscribers": 0, "sent": 0, "failed": 0},
    ) as mock_tg:
        verify_res = client.post(
            f"/api/admin/verify-report/{report_id}",
            json={
                "alert_title": "Verified Alert: FakeRecruit Fee Scam",
                "risk_level": "high",
                "admin_notes": "Confirmed advance fee request.",
                "notify_users": True,
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert verify_res.status_code == 200
        mock_tg.assert_called_once()

    vdata = verify_res.json()
    assert vdata["report"]["status"] == "verified"
    assert vdata["alert"]["title"] == "Verified Alert: FakeRecruit Fee Scam"
    assert vdata["users_notified"] >= 1

    # Community alerts endpoint now lists the published alert
    alerts_res = client.get("/api/community-alerts")
    assert alerts_res.status_code == 200
    assert alerts_res.json()["total"] == 1
