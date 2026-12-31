"""FastAPI application entry point for Unmasking Fake Careers AI."""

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
from app.schemas.schemas import HealthResponse


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize database tables on application startup."""
    init_db()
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
