"""Password hashing (bcrypt) and privacy-conscious HMAC-SHA-256 helpers."""

import hashlib
import hmac
from urllib.parse import urlsplit, urlunsplit

import bcrypt

from app.config import settings

MAX_BCRYPT_BYTES = 72


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt with a fresh random salt."""
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > MAX_BCRYPT_BYTES:
        raise ValueError(f"Password must not exceed {MAX_BCRYPT_BYTES} UTF-8 bytes.")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not plain_password or not hashed_password:
        return False
    password_bytes = plain_password.encode("utf-8")
    if len(password_bytes) > MAX_BCRYPT_BYTES:
        return False
    try:
        return bcrypt.checkpw(password_bytes, hashed_password.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def normalize_contact(value: str) -> str:
    """Normalize emails, domains, phone strings, or handles before hashing."""
    return " ".join(value.strip().lower().split())


def normalize_url(url: str) -> str:
    """Canonicalize a URL (lowercase scheme/host, drop fragment and trailing slash)."""
    raw = url.strip()
    parts = urlsplit(raw)
    if not parts.scheme and not parts.netloc:
        return raw.lower().rstrip("/")
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    path = parts.path.rstrip("/") if parts.path != "/" else ""
    return urlunsplit((scheme, netloc, path, parts.query, ""))


def hmac_sha256(value: str, secret: str | None = None) -> str:
    """Compute a hex-encoded HMAC-SHA-256 digest for the given value."""
    key = (secret if secret is not None else settings.HMAC_SECRET_KEY).encode("utf-8")
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_hmac(value: str, expected_digest: str, secret: str | None = None) -> bool:
    """Compare a value's HMAC-SHA-256 digest in constant time."""
    if not expected_digest:
        return False
    computed = hmac_sha256(value, secret=secret)
    return hmac.compare_digest(computed, expected_digest.strip().lower())


def hash_contact(value: str, secret: str | None = None) -> str:
    """Normalize and HMAC-SHA-256 hash a contact identifier (email, phone, handle)."""
    return hmac_sha256(normalize_contact(value), secret=secret)


def verify_contact_hash(value: str, expected_digest: str, secret: str | None = None) -> bool:
    """Verify a contact identifier against its stored HMAC-SHA-256 digest."""
    return verify_hmac(normalize_contact(value), expected_digest, secret=secret)


def hash_url(url: str, secret: str | None = None) -> str:
    """Normalize and HMAC-SHA-256 hash a job or evidence URL for deduplication."""
    return hmac_sha256(normalize_url(url), secret=secret)


def verify_url_hash(url: str, expected_digest: str, secret: str | None = None) -> bool:
    """Verify a URL against its stored HMAC-SHA-256 digest."""
    return verify_hmac(normalize_url(url), expected_digest, secret=secret)
