"""CLI helper script to seed or promote a local admin account safely."""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

# Ensure `app` package is importable when invoked from repo root or backend/
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal, init_db
from app.models.entities import User
from app.security.hashing import hash_contact, hash_password, normalize_contact


def seed_admin() -> int:
    """Prompt for admin details from CLI and create/promote the admin user."""
    init_db()

    print("=== Create / Promote Local Admin Account ===")
    email_raw = input("Admin email: ").strip()
    if "@" not in email_raw or "." not in email_raw.split("@")[-1]:
        print("Error: Please enter a valid email address.")
        return 1

    normalized_email = normalize_contact(email_raw)
    email_digest = hash_contact(normalized_email)

    full_name = input("Full name: ").strip()
    if len(full_name) < 2:
        print("Error: Full name must be at least 2 characters.")
        return 1

    password = getpass.getpass("Password (min 8 chars, max 72 bytes): ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        print("Error: Passwords do not match.")
        return 1
    if len(password) < 8:
        print("Error: Password must be at least 8 characters long.")
        return 1
    if len(password.encode("utf-8")) > 72:
        print("Error: Password must not exceed 72 UTF-8 bytes.")
        return 1

    db = SessionLocal()
    try:
        existing = (
            db.query(User)
            .filter((User.email == normalized_email) | (User.email_hash == email_digest))
            .first()
        )
        if existing is not None:
            existing.full_name = full_name
            existing.password_hash = hash_password(password)
            existing.role = "admin"
            existing.is_active = True
            db.commit()
            print(f"Updated existing user '{normalized_email}' to role='admin' (id={existing.id}).")
        else:
            admin_user = User(
                email=normalized_email,
                email_hash=email_digest,
                full_name=full_name,
                password_hash=hash_password(password),
                role="admin",
                is_active=True,
            )
            db.add(admin_user)
            db.commit()
            db.refresh(admin_user)
            print(f"Created admin account '{normalized_email}' (id={admin_user.id}).")
    finally:
        db.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(seed_admin())
