"""Telegram Bot for Unmasking Fake Careers AI verified scam alerts.

Commands:
- /start       : Welcome message and available commands
- /subscribe   : Subscribe this chat to verified scam alerts
- /unsubscribe : Pause alerts for this chat
- /alerts      : Fetch the latest verified community alerts
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BOT_DIR.parent
BACKEND_DIR = PROJECT_ROOT / "backend"

# Load telegram-bot/.env first, then backend/.env as fallback
load_dotenv(BOT_DIR / ".env")
load_dotenv(BACKEND_DIR / ".env")

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal, init_db
from app.models.entities import CommunityAlert, TelegramSubscription
from app.notifications.telegram_service import encrypt_chat_id
from app.security.hashing import hash_contact

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


async def start_command(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send welcome message and command overview."""
    if not update.message:
        return
    await update.message.reply_text(
        "Welcome to Unmasking Fake Careers AI Alerts!\n\n"
        "Available commands:\n"
        "• /subscribe — Receive alerts when admins verify new job scams\n"
        "• /unsubscribe — Pause Telegram scam alerts\n"
        "• /alerts — View the latest verified community scam alerts"
    )


async def subscribe_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Subscribe the current Telegram chat to verified community alerts."""
    if not update.message or not update.effective_chat:
        return

    chat_id = str(update.effective_chat.id)
    username = update.effective_user.username if update.effective_user else None

    min_severity = "medium"
    if context.args:
        candidate = context.args[0].strip().lower()
        if candidate in ("low", "medium", "high", "critical"):
            min_severity = candidate

    init_db()
    chat_hash = hash_contact(chat_id)
    user_hash = hash_contact(username) if username else None

    db = SessionLocal()
    try:
        sub = (
            db.query(TelegramSubscription)
            .filter(TelegramSubscription.chat_id_hash == chat_hash)
            .first()
        )
        if sub is None:
            sub = TelegramSubscription(
                chat_id_hash=chat_hash,
                chat_id_encrypted=encrypt_chat_id(chat_id),
                username_hash=user_hash,
                is_active=True,
                min_severity=min_severity,
                keywords=[],
            )
            db.add(sub)
        else:
            sub.chat_id_encrypted = encrypt_chat_id(chat_id)
            sub.username_hash = user_hash
            sub.is_active = True
            sub.min_severity = min_severity
        db.commit()
    finally:
        db.close()

    await update.message.reply_text(
        f"Subscribed to verified scam alerts (minimum severity: {min_severity}).\n"
        "Your chat ID is stored encrypted/hashed for privacy. Send /unsubscribe anytime to pause."
    )


async def unsubscribe_command(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    """Deactivate Telegram alerts for the current chat."""
    if not update.message or not update.effective_chat:
        return

    init_db()
    chat_hash = hash_contact(str(update.effective_chat.id))

    db = SessionLocal()
    try:
        sub = (
            db.query(TelegramSubscription)
            .filter(TelegramSubscription.chat_id_hash == chat_hash)
            .first()
        )
        if sub is not None and sub.is_active:
            sub.is_active = False
            db.commit()
            msg = "You have been unsubscribed from Unmasking Fake Careers AI alerts."
        else:
            msg = "This chat does not have an active alert subscription."
    finally:
        db.close()

    await update.message.reply_text(msg)


async def alerts_command(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
    """Fetch and display the latest verified community scam alerts."""
    if not update.message:
        return

    alerts: list[dict] = []
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{API_BASE_URL}/api/community-alerts", params={"limit": 5})
            if resp.status_code == 200:
                alerts = resp.json().get("items", [])
    except Exception:
        # Fallback to reading directly from the local database if API server isn't running
        init_db()
        db = SessionLocal()
        try:
            rows = (
                db.query(CommunityAlert)
                .filter(CommunityAlert.is_active.is_(True))
                .order_by(CommunityAlert.published_at.desc())
                .limit(5)
                .all()
            )
            alerts = [
                {
                    "title": a.title,
                    "severity": a.severity,
                    "summary": a.summary,
                    "affected_company": a.affected_company,
                }
                for a in rows
            ]
        finally:
            db.close()

    if not alerts:
        await update.message.reply_text("No active verified community alerts right now.")
        return

    lines = ["Latest Verified Community Scam Alerts:\n"]
    for idx, item in enumerate(alerts, start=1):
        sev = str(item.get("severity", "medium")).upper()
        title = item.get("title", "Alert")
        company = f" ({item['affected_company']})" if item.get("affected_company") else ""
        summary = str(item.get("summary", ""))[:180]
        lines.append(f"{idx}. [{sev}] {title}{company}\n   {summary}")

    await update.message.reply_text("\n\n".join(lines))


def main() -> int:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token or token == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        print(
            "Error: TELEGRAM_BOT_TOKEN is not set.\n"
            "Create telegram-bot/.env (see telegram-bot/.env.example) and set TELEGRAM_BOT_TOKEN."
        )
        return 1

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("subscribe", subscribe_command))
    app.add_handler(CommandHandler("unsubscribe", unsubscribe_command))
    app.add_handler(CommandHandler("alerts", alerts_command))

    logger.info("Starting Unmasking Fake Careers AI Telegram Bot...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
