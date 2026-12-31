"""Telegram alert delivery service triggered ONLY when an admin verifies a scam report."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import urllib.error
import urllib.request
from typing import Any

from sqlalchemy.orm import Session

from app.config import settings
from app.models.entities import CommunityAlert, TelegramSubscription

logger = logging.getLogger(__name__)

SEVERITY_RANK: dict[str, int] = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def _derive_key(purpose: bytes) -> bytes:
    secret = settings.HMAC_SECRET_KEY.encode("utf-8")
    return hmac.new(secret, purpose, hashlib.sha256).digest()


def encrypt_chat_id(chat_id: str) -> str:
    """Encrypt a Telegram chat_id using HMAC-SHA-256 keystream + MAC (stdlib-only)."""
    raw = str(chat_id).strip().encode("utf-8")
    nonce = secrets.token_bytes(16)
    enc_key = _derive_key(b"telegram-chat-id-enc")
    mac_key = _derive_key(b"telegram-chat-id-mac")

    keystream = bytearray()
    counter = 0
    while len(keystream) < len(raw):
        block = hmac.new(
            enc_key, nonce + counter.to_bytes(4, "big"), hashlib.sha256
        ).digest()
        keystream.extend(block)
        counter += 1

    ciphertext = bytes(a ^ b for a, b in zip(raw, keystream[: len(raw)]))
    tag = hmac.new(mac_key, nonce + ciphertext, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + ciphertext).decode("ascii")


def decrypt_chat_id(token: str | None) -> str | None:
    """Decrypt and authenticate a stored Telegram chat_id."""
    if not token:
        return None
    try:
        blob = base64.urlsafe_b64decode(token.encode("ascii"))
        if len(blob) < 48:
            return None
        nonce = blob[:16]
        tag = blob[16:48]
        ciphertext = blob[48:]

        mac_key = _derive_key(b"telegram-chat-id-mac")
        expected_tag = hmac.new(mac_key, nonce + ciphertext, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected_tag):
            return None

        enc_key = _derive_key(b"telegram-chat-id-enc")
        keystream = bytearray()
        counter = 0
        while len(keystream) < len(ciphertext):
            block = hmac.new(
                enc_key, nonce + counter.to_bytes(4, "big"), hashlib.sha256
            ).digest()
            keystream.extend(block)
            counter += 1

        plaintext = bytes(a ^ b for a, b in zip(ciphertext, keystream[: len(ciphertext)]))
        return plaintext.decode("utf-8")
    except Exception:
        return None


def _send_telegram_message(bot_token: str, chat_id: str, text: str) -> bool:
    """Send a single message via the Telegram Bot HTTP API."""
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps(
        {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": True,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return 200 <= resp.status < 300
    except urllib.error.URLError as exc:
        logger.warning("Failed to send Telegram alert to subscriber: %s", exc)
        return False


def format_verified_alert_message(alert: CommunityAlert) -> str:
    """Format a verified CommunityAlert into a concise Telegram warning message."""
    lines = [
        f"[{alert.severity.upper()} SCAM ALERT] {alert.title}",
        "",
        alert.summary,
    ]
    if alert.affected_company:
        lines.append(f"\nCompany: {alert.affected_company}")
    if alert.scam_category:
        lines.append(f"Category: {alert.scam_category}")
    lines.append("\nStay safe — never pay upfront fees or share OTPs/bank details.")
    return "\n".join(lines)


def notify_subscribers_on_verified_alert(
    db: Session,
    alert: CommunityAlert,
) -> dict[str, Any]:
    """Broadcast a verified CommunityAlert to eligible active Telegram subscribers."""
    bot_token = (settings.TELEGRAM_BOT_TOKEN or os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
    active_subs = (
        db.query(TelegramSubscription)
        .filter(TelegramSubscription.is_active.is_(True))
        .all()
    )

    alert_rank = SEVERITY_RANK.get((alert.severity or "medium").lower(), 2)
    eligible = [
        sub
        for sub in active_subs
        if alert_rank >= SEVERITY_RANK.get((sub.min_severity or "medium").lower(), 2)
    ]

    if not bot_token:
        return {
            "configured": False,
            "eligible_subscribers": len(eligible),
            "sent": 0,
            "failed": 0,
            "note": "TELEGRAM_BOT_TOKEN is not set; skipped outbound Telegram delivery.",
        }

    text = format_verified_alert_message(alert)
    sent = 0
    failed = 0

    for sub in eligible:
        chat_id = decrypt_chat_id(sub.chat_id_encrypted)
        if not chat_id:
            failed += 1
            continue
        if _send_telegram_message(bot_token, chat_id, text):
            sent += 1
        else:
            failed += 1

    return {
        "configured": True,
        "eligible_subscribers": len(eligible),
        "sent": sent,
        "failed": failed,
    }
