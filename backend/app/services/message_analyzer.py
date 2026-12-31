"""Analyzer for pasted WhatsApp, SMS, email, and Telegram recruitment messages."""

from __future__ import annotations

import re
from typing import Any

from app.services.url_analyzer import analyze_url

_URL_EXTRACT_RE = re.compile(r"https?://[^\s<>'\"()]+", flags=re.IGNORECASE)

INDICATOR_RULES: dict[str, dict[str, Any]] = {
    "upfront_fee": {
        "label": "Upfront fee / payment request",
        "points": 35,
        "patterns": [
            r"\bregistration fee\b",
            r"\bprocessing fee\b",
            r"\bapplication fee\b",
            r"\btraining fee\b",
            r"\bsecurity deposit\b",
            r"\brefundable deposit\b",
            r"\bupfront (?:payment|fee|charge)\b",
            r"\bpay (?:to apply|now|first|deposit|fee|via upi|via gpay|via phonepe|via paytm)\b",
            r"\b(?:western union|moneygram|wire transfer|gift card|crypto(?:currency)?|bitcoin|usdt)\b",
            r"\b(?:fake|cashier'?s?) check\b",
            r"\bbuy (?:equipment|laptop|software) from\b",
        ],
    },
    "otp_or_bank_request": {
        "label": "OTP, banking, or sensitive ID request",
        "points": 40,
        "patterns": [
            r"\botp\b",
            r"\bone[- ]time password\b",
            r"\bverification code\b",
            r"\bshare (?:the )?code\b",
            r"\bbank details\b",
            r"\bbank account\b",
            r"\baccount number\b",
            r"\brouting number\b",
            r"\bifsc(?: code)?\b",
            r"\b(?:credit|debit) card\b",
            r"\bcvv\b",
            r"\batm pin\b",
            r"\bupi pin\b",
            r"\b(?:aadhaar|aadhar|pan card|ssn|social security number|passport copy)\b",
        ],
    },
    "urgency_pressure": {
        "label": "Urgency or high-pressure language",
        "points": 18,
        "patterns": [
            r"\burgent(?:ly)?(?: hiring| requirement| opening)?\b",
            r"\bimmediate joining\b",
            r"\bimmediate start\b",
            r"\bact now\b",
            r"\bapply now\b",
            r"\btoday only\b",
            r"\blast chance\b",
            r"\blimited (?:slots|seats|vacancies|positions)\b",
            r"\bexpires? (?:today|soon|in \d+ (?:hour|hr|minute|min)s?)\b",
            r"\breply asap\b",
            r"\bdon'?t miss\b",
            r"\bwithin \d+ (?:hour|hr|minute|min)s?\b",
        ],
    },
    "unrealistic_or_off_platform": {
        "label": "Unrealistic guarantees or off-platform hiring cues",
        "points": 20,
        "patterns": [
            r"\bguaranteed (?:job|placement|income|salary|selection)\b",
            r"\bno interview\b",
            r"\bno experience required\b",
            r"\beasy money\b",
            r"\bearn (?:₹|\$|rs\.?)\s*\d[\d,]*\s*(?:per day|daily|a day|/day)\b",
            r"\bwork from home\b",
            r"\b(?:contact|message|dm|chat|ping)(?: us| me)? on (?:whatsapp|telegram)\b",
            r"\bpart[- ]time (?:online )?(?:like|review|rating|task) job\b",
        ],
    },
}


def _score_to_risk_level(score: int) -> str:
    if score >= 80:
        return "Very High"
    if score >= 60:
        return "High"
    if score >= 30:
        return "Moderate"
    return "Low"


def analyze_message(message: str, company_name: str | None = None) -> dict[str, Any]:
    """Inspect a pasted recruitment message for scam tactics and embedded URLs."""
    text = (message or "").strip()
    if not text:
        return {
            "message_risk_score": 0,
            "risk_level": "Low",
            "categories_triggered": [],
            "matched_phrases": [],
            "findings": [],
            "embedded_urls": [],
            "highest_url_risk_score": 0,
            "summary": "No message content provided for analysis.",
        }

    lower_text = text.lower()
    total_score = 0
    categories_triggered: list[str] = []
    matched_phrases: list[str] = []
    findings: list[dict[str, Any]] = []

    for category, rule in INDICATOR_RULES.items():
        hits: list[str] = []
        for pattern in rule["patterns"]:
            for match in re.finditer(pattern, lower_text, flags=re.IGNORECASE):
                phrase = match.group(0).strip()
                if phrase not in hits:
                    hits.append(phrase)
        if hits:
            categories_triggered.append(category)
            # Base category weight plus small increment for multiple distinct hits in category
            cat_points = min(rule["points"] + 5 * (len(hits) - 1), rule["points"] + 15)
            total_score += cat_points
            matched_phrases.extend(hits)
            findings.append(
                {
                    "category": category,
                    "label": rule["label"],
                    "points": cat_points,
                    "matches": hits,
                }
            )

    # Extract and statically analyze embedded URLs (SSRF-safe, no HTTP fetch)
    raw_urls = list(dict.fromkeys(u.rstrip(".,;:!?]") for u in _URL_EXTRACT_RE.findall(text)))
    embedded_urls = [analyze_url(url, company_name=company_name) for url in raw_urls]
    highest_url_risk = max((u["risk_score"] for u in embedded_urls), default=0)

    if embedded_urls:
        url_contribution = int(highest_url_risk * 0.45)
        if url_contribution > 0:
            total_score += url_contribution
            findings.append(
                {
                    "category": "embedded_url_risk",
                    "label": "Suspicious embedded URL(s)",
                    "points": url_contribution,
                    "matches": [u["url"] for u in embedded_urls if u["risk_score"] > 0],
                }
            )

    # Compounding risk bonus when payment/OTP requests combine with urgency
    if (
        ("upfront_fee" in categories_triggered or "otp_or_bank_request" in categories_triggered)
        and "urgency_pressure" in categories_triggered
    ):
        total_score += 12
        findings.append(
            {
                "category": "pressure_plus_sensitive_ask",
                "label": "High-risk combination: urgency paired with fee/sensitive data request",
                "points": 12,
                "matches": ["urgency + fee/OTP/bank request"],
            }
        )

    score = max(0, min(100, total_score))
    risk_level = _score_to_risk_level(score)

    if not findings:
        summary = (
            "No common scam patterns (fees, OTP/bank asks, urgency, or suspicious URLs) "
            "were detected in this message. Still verify the sender independently."
        )
    else:
        labels = ", ".join(f["label"].lower() for f in findings)
        summary = f"Detected potential recruitment scam signals: {labels}."

    return {
        "message_risk_score": score,
        "risk_level": risk_level,
        "categories_triggered": categories_triggered,
        "matched_phrases": list(dict.fromkeys(matched_phrases)),
        "findings": findings,
        "embedded_urls": embedded_urls,
        "highest_url_risk_score": highest_url_risk,
        "summary": summary,
    }
