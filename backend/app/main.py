"""FastAPI application entry point for Unmasking Fake Careers AI."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.admin import router as admin_router
from app.api.analysis import router as analysis_router
from app.api.auth import router as auth_router
from app.api.community import router as community_router
from app.api.verification import router as verification_router
from app.config import settings
from app.database import get_db, init_db
from app.models.entities import User
from app.schemas.schemas import HealthResponse
from app.security.hashing import hash_contact, hash_password, normalize_contact


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize database tables and ensure default admin account exists."""
    init_db()

    admin_email = normalize_contact(os.getenv("ADMIN_EMAIL", "admin@fakecareers.com"))
    admin_password = os.getenv("ADMIN_PASSWORD", "Admin@12345")
    admin_email_hash = hash_contact(admin_email)

    db = next(get_db())
    try:
        existing_admin = (
            db.query(User)
            .filter((User.email == admin_email) | (User.email_hash == admin_email_hash))
            .first()
        )
        if existing_admin is None:
            db.add(
                User(
                    email=admin_email,
                    email_hash=admin_email_hash,
                    full_name="System Admin",
                    password_hash=hash_password(admin_password),
                    role="admin",
                    is_active=True,
                )
            )
            db.commit()
            print(f"ADMIN CREATED: {admin_email}", flush=True)
        else:
            existing_admin.role = "admin"
            existing_admin.password_hash = hash_password(admin_password)
            existing_admin.is_active = True
            db.commit()
            print(f"ADMIN UPDATED: {admin_email}", flush=True)
    except Exception as exc:
        db.rollback()
        print(f"ADMIN SEED ERROR: {exc}", flush=True)
    finally:
        db.close()

    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Backend API for Unmasking Fake Careers AI — detecting fake job postings, "
        "verifying employers and recruiters, and issuing privacy-conscious scam alerts."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://unmasking-fake-careers-ai.vercel.app",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(analysis_router)
app.include_router(verification_router)
app.include_router(community_router)
app.include_router(admin_router)


@app.get("/", tags=["System"], summary="Service root status")
def root() -> dict[str, str]:
    """Return basic API metadata and operational status."""
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "docs": "/docs",
    }


@app.get("/health", response_model=HealthResponse, tags=["System"], summary="Health check")
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify application and database connectivity."""
    db.execute(text("SELECT 1"))
    return HealthResponse(
        status="ok",
        app_name=settings.APP_NAME,
        environment=settings.ENVIRONMENT,
        version=settings.APP_VERSION,
        database="sqlite" if settings.is_sqlite else "postgresql",
    )