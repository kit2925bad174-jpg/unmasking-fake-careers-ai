"""Explainable 0–100 risk scoring engine combining ML, heuristics, and community signals."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import ScamReport

DISCLAIMER_TEXT = (
    "Advisory Notice: This risk assessment combines automated indicators and available "
    "community reports to help you make informed decisions. It is not legal proof of fraud "
    "or authenticity. Always verify job offers through the employer's official careers site "
    "and never share OTPs, bank details, or upfront payments."
)


def classify_risk_band(score: int) -> str:
    """Map a 0–100 integer score to the requested risk level band."""
    if score >= 80:
        return "Very High"
    if score >= 60:
        return "High"
    if score >= 30:
        return "Moderate"
    return "Low"


def lookup_community_report_matches(
    db: Session,
    *,
    job_url_hash: str | None = None,
    contact_hashes: list[str] | None = None,
) -> dict[str, Any]:
    """Match HMAC-SHA-256 hashed indicators against submitted scam reports."""
    filters = []
    if job_url_hash:
        filters.append(ScamReport.job_url_hash == job_url_hash)
    clean_contacts = [h for h in (contact_hashes or []) if h]
    if clean_contacts:
        filters.append(ScamReport.contact_hash.in_(clean_contacts))

    if not filters:
        return {
            "total_reports": 0,
            "verified_reports": 0,
            "pending_reports": 0,
            "community_risk_score": 0,
            "matched_categories": [],
        }

    from sqlalchemy import or_

    matches = db.query(ScamReport).filter(or_(*filters)).all()
    if not matches:
        return {
            "total_reports": 0,
            "verified_reports": 0,
            "pending_reports": 0,
            "community_risk_score": 0,
            "matched_categories": [],
        }

    verified_count = sum(r.report_count for r in matches if r.status == "verified")
    pending_count = sum(r.report_count for r in matches if r.status == "pending")
    categories = sorted({r.scam_category for r in matches if r.status != "rejected"})

    if verified_count >= 2:
        comm_score = 100
    elif verified_count == 1:
        comm_score = 85
    elif pending_count >= 2:
        comm_score = 65
    elif pending_count == 1:
        comm_score = 45
    else:
        comm_score = 0

    return {
        "total_reports": verified_count + pending_count,
        "verified_reports": verified_count,
        "pending_reports": pending_count,
        "community_risk_score": comm_score,
        "matched_categories": categories,
    }


def calculate_risk_score(
    *,
    ml_result: dict[str, Any] | None = None,
    message_result: dict[str, Any] | None = None,
    url_result: dict[str, Any] | None = None,
    company_result: dict[str, Any] | None = None,
    recruiter_result: dict[str, Any] | None = None,
    community_matches: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine available signal sources into an explainable 0–100 risk score."""
    reasons: list[str] = []
    component_scores: dict[str, int] = {}
    base_weights: dict[str, float] = {}

    # 1. ML Fraud Probability (only included when trained model returned a real probability)
    ml_active = False
    if ml_result and ml_result.get("status") == "ok" and ml_result.get("fraud_probability") is not None:
        ml_active = True
        ml_score = int(round(float(ml_result["fraud_probability"]) * 100))
        component_scores["ml_model"] = max(0, min(100, ml_score))
        base_weights["ml_model"] = 0.35
        if ml_score >= 60:
            reasons.append(
                f"Trained ML model flagged high fraud probability ({ml_score}%)."
            )
        elif ml_score >= 30:
            reasons.append(
                f"Trained ML model indicated moderate fraud probability ({ml_score}%)."
            )
    elif ml_result and ml_result.get("status") == "model_not_trained":
        reasons.append(
            "ML classifier is not trained yet; score is computed from heuristic, URL, "
            "verification, and community checks."
        )

    # 2. Text / message fraud indicators
    if message_result is not None:
        msg_score = int(message_result.get("message_risk_score", 0))
        component_scores["text_indicators"] = max(0, min(100, msg_score))
        base_weights["text_indicators"] = 0.25 if ml_active else 0.40
        for finding in message_result.get("findings", []):
            matches_preview = ", ".join(finding.get("matches", [])[:4])
            reasons.append(
                f"{finding['label']}" + (f" (matched: {matches_preview})." if matches_preview else ".")
            )

    # 3. URL risk (take max of explicit URL analysis and any embedded URLs)
    url_score: int | None = None
    if url_result is not None:
        url_score = int(url_result.get("risk_score", 0))
        for flag in url_result.get("flags", []):
            if flag.get("points", 0) > 0:
                reasons.append(flag["detail"])
    if message_result is not None and message_result.get("highest_url_risk_score", 0) > 0:
        embedded_max = int(message_result["highest_url_risk_score"])
        url_score = max(url_score or 0, embedded_max)

    if url_score is not None:
        component_scores["url_risk"] = max(0, min(100, url_score))
        base_weights["url_risk"] = 0.15 if ml_active else 0.20

    # 4. Company / recruiter verification checks
    verif_scores: list[int] = []
    if company_result is not None:
        verif_scores.append(int(company_result.get("risk_score", 0)))
        if company_result.get("verification_status") == "Suspicious":
            reasons.append(
                f"Company check marked '{company_result.get('company_name')}' as Suspicious."
            )
        elif company_result.get("verification_status") == "Unverified":
            reasons.append(
                f"Company '{company_result.get('company_name')}' is Unverified "
                "(not automatically classified as fake)."
            )
    if recruiter_result is not None:
        verif_scores.append(int(recruiter_result.get("risk_score", 0)))
        if recruiter_result.get("is_free_email_provider"):
            reasons.append(
                f"Recruiter uses a free email provider ('{recruiter_result.get('email_domain')}')."
            )
        if recruiter_result.get("domain_matches_company") is False:
            reasons.append(
                "Recruiter email domain does not match the claimed company."
            )
    if verif_scores:
        component_scores["verification"] = max(0, min(100, max(verif_scores)))
        base_weights["verification"] = 0.15 if ml_active else 0.20

    # 5. Community report matches (HMAC-hashed)
    if community_matches is not None:
        comm_score = int(community_matches.get("community_risk_score", 0))
        if comm_score > 0:
            component_scores["community_reports"] = max(0, min(100, comm_score))
            base_weights["community_reports"] = 0.10 if ml_active else 0.20
            verified = community_matches.get("verified_reports", 0)
            pending = community_matches.get("pending_reports", 0)
            if verified > 0:
                reasons.append(
                    f"Matched {verified} verified community scam report(s) via HMAC-SHA-256 hash."
                )
            if pending > 0:
                reasons.append(
                    f"Matched {pending} pending community report(s) awaiting admin review."
                )
        else:
            component_scores["community_reports"] = 0
            base_weights["community_reports"] = 0.0

    total_weight = sum(base_weights.values())
    if total_weight <= 0:
        final_score = 0
        normalized_weights: dict[str, float] = {}
    else:
        normalized_weights = {
            key: round(weight / total_weight, 4) for key, weight in base_weights.items() if weight > 0
        }
        weighted_sum = sum(
            component_scores[key] * (base_weights[key] / total_weight)
            for key in base_weights
            if base_weights[key] > 0
        )
        final_score = int(round(weighted_sum))

    # Critical safety floors so extreme verified signals aren't diluted away
    if community_matches and community_matches.get("verified_reports", 0) >= 1:
        final_score = max(final_score, 80)
    if message_result and (
        "upfront_fee" in message_result.get("categories_triggered", [])
        and "otp_or_bank_request" in message_result.get("categories_triggered", [])
    ):
        final_score = max(final_score, 85)
    elif message_result and (
        "otp_or_bank_request" in message_result.get("categories_triggered", [])
        or "upfront_fee" in message_result.get("categories_triggered", [])
    ):
        # Single strong scam ask should never appear merely Low if weighted down by empty checks
        final_score = max(final_score, 45)
    if url_result and url_result.get("ssrf_blocked"):
        final_score = max(final_score, 65)

    final_score = max(0, min(100, final_score))
    risk_level = classify_risk_band(final_score)

    if not reasons:
        reasons.append("No significant scam indicators were detected across the evaluated signals.")

    return {
        "risk_score": final_score,
        "risk_level": risk_level,
        "ml_active": ml_active,
        "component_scores": component_scores,
        "weights_used": normalized_weights,
        "community_matches": community_matches
        or {
            "total_reports": 0,
            "verified_reports": 0,
            "pending_reports": 0,
            "community_risk_score": 0,
            "matched_categories": [],
        },
        "reasons": list(dict.fromkeys(reasons)),
        "disclaimer": DISCLAIMER_TEXT,
    }
