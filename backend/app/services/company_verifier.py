"""Company website/domain consistency and recruiter email verification services."""

from __future__ import annotations

import re
from typing import Any

from app.security.hashing import hash_contact, hash_url
from app.services.url_analyzer import (
    SHORTENER_DOMAINS,
    analyze_url,
    check_domain_matches_company,
    extract_registrable_domain,
)

FREE_EMAIL_PROVIDERS: frozenset[str] = frozenset(
    {
        "gmail.com",
        "googlemail.com",
        "yahoo.com",
        "yahoo.co.in",
        "yahoo.co.uk",
        "ymail.com",
        "hotmail.com",
        "outlook.com",
        "live.com",
        "msn.com",
        "icloud.com",
        "me.com",
        "mac.com",
        "proton.me",
        "protonmail.com",
        "aol.com",
        "mail.com",
        "yandex.com",
        "rediffmail.com",
        "zoho.com",
        "gmx.com",
        "tutanota.com",
        "tutamail.com",
    }
)

_REGISTRATION_NUM_RE = re.compile(r"^[A-Za-z0-9\-/]{5,40}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@([^@\s]+\.[^@\s]+)$")


def _extract_domain_from_input(website_url: str | None, domain: str | None) -> str | None:
    if domain and domain.strip():
        cleaned = domain.strip().lower().removeprefix("http://").removeprefix("https://")
        cleaned = cleaned.split("/")[0].split(":")[0].rstrip(".")
        return extract_registrable_domain(cleaned)
    if website_url and website_url.strip():
        analysis = analyze_url(website_url)
        return analysis.get("registrable_domain")
    return None


def verify_company(
    company_name: str,
    *,
    website_url: str | None = None,
    domain: str | None = None,
    registration_number: str | None = None,
) -> dict[str, Any]:
    """Check employer website/domain consistency without falsely marking unverified as fake.

    Returned verification_status is always one of:
    - 'Verified'
    - 'Partially Verified'
    - 'Unverified'
    - 'Suspicious'
    """
    name = (company_name or "").strip()
    evidence: list[str] = []
    risk_score = 0
    url_report: dict[str, Any] | None = None

    if website_url and website_url.strip():
        url_report = analyze_url(website_url, company_name=name)
        evidence.extend(flag["detail"] for flag in url_report["flags"])
        risk_score += int(url_report["risk_score"] * 0.7)

    effective_domain = _extract_domain_from_input(website_url, domain)
    domain_hash = hash_contact(effective_domain) if effective_domain else None

    domain_matches_company: bool | None = None
    if effective_domain:
        domain_matches_company, match_detail = check_domain_matches_company(effective_domain, name)
        evidence.append(match_detail)
        if effective_domain in SHORTENER_DOMAINS:
            risk_score += 35
            evidence.append(
                f"Company domain '{effective_domain}' is a URL shortener, not an official corporate domain."
            )
        elif effective_domain in FREE_EMAIL_PROVIDERS:
            risk_score += 35
            evidence.append(
                f"Domain '{effective_domain}' belongs to a free public email provider."
            )
        elif domain_matches_company is False:
            risk_score += 20

    has_valid_reg = bool(
        registration_number and _REGISTRATION_NUM_RE.match(registration_number.strip())
    )
    if registration_number and registration_number.strip():
        if has_valid_reg:
            evidence.append(
                "Corporate registration number format appears valid "
                "(live government registry lookup not performed offline)."
            )
        else:
            risk_score += 10
            evidence.append("Provided corporate registration number has an unusual format.")

    # Decide verification status conservatively (never auto-label Unverified as fake)
    high_url_risk = bool(
        url_report
        and (
            url_report["ssrf_blocked"]
            or url_report["is_ip_url"]
            or url_report["is_shortened"]
            or url_report["risk_score"] >= 50
            or not url_report["is_valid"]
        )
    )
    suspicious_domain = bool(
        effective_domain
        and (effective_domain in SHORTENER_DOMAINS or effective_domain in FREE_EMAIL_PROVIDERS)
    )

    if high_url_risk or suspicious_domain or risk_score >= 55:
        status = "Suspicious"
    elif effective_domain and domain_matches_company is True and (
        not url_report or url_report["uses_https"]
    ):
        if has_valid_reg:
            status = "Verified"
        else:
            status = "Partially Verified"
    else:
        status = "Unverified"
        if not effective_domain:
            evidence.append(
                "No official website or domain was supplied. "
                "Unverified does NOT mean the company is fake — ask for an official domain and verify independently."
            )
        elif domain_matches_company is False:
            evidence.append(
                "Unverified: domain mismatch alone does NOT prove fraud. "
                "Confirm whether this company operates under a parent or alternate domain."
            )

    risk_score = max(0, min(100, risk_score))
    reputation_score = max(0.0, round(100.0 - risk_score, 2))

    if risk_score >= 80:
        risk_level = "Very High"
    elif risk_score >= 60:
        risk_level = "High"
    elif risk_score >= 30:
        risk_level = "Moderate"
    else:
        risk_level = "Low"

    return {
        "company_name": name,
        "domain": effective_domain,
        "domain_hash": domain_hash,
        "website_url": website_url,
        "domain_matches_company": domain_matches_company,
        "uses_https": url_report["uses_https"] if url_report else None,
        "registration_format_valid": has_valid_reg if registration_number else None,
        "verification_status": status,
        "reputation_score": reputation_score,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "evidence": evidence,
        "url_analysis": url_report,
        "note": (
            "Company verification evaluates static domain/URL consistency only. "
            "An 'Unverified' status does NOT automatically mean a company is fake."
        ),
    }


def verify_recruiter(
    *,
    recruiter_name: str | None = None,
    company_claimed: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    linkedin_url: str | None = None,
    company_domain: str | None = None,
) -> dict[str, Any]:
    """Verify recruiter email/domain consistency and return privacy-hashed indicators."""
    findings: list[str] = []
    risk_score = 0

    email_clean = (email or "").strip().lower()
    email_domain: str | None = None
    is_free_email = False
    domain_matches: bool | None = None
    email_hash: str | None = None
    phone_hash = hash_contact(phone) if phone and phone.strip() else None
    linkedin_hash: str | None = None
    linkedin_report: dict[str, Any] | None = None

    if email_clean:
        email_hash = hash_contact(email_clean)
        match = _EMAIL_RE.match(email_clean)
        if not match:
            risk_score += 35
            findings.append("Recruiter email address has an invalid format.")
        else:
            raw_email_domain = match.group(1).lower().rstrip(".")
            email_domain = extract_registrable_domain(raw_email_domain)
            if email_domain in FREE_EMAIL_PROVIDERS or raw_email_domain in FREE_EMAIL_PROVIDERS:
                is_free_email = True
                risk_score += 30
                findings.append(
                    f"Recruiter uses a free personal email provider ('{email_domain}') "
                    "instead of an official corporate domain."
                )
            elif company_domain and company_domain.strip():
                expected_domain = _extract_domain_from_input(None, company_domain)
                if expected_domain:
                    domain_matches = email_domain == expected_domain
                    if domain_matches:
                        findings.append(
                            f"Recruiter email domain ('{email_domain}') matches official company domain ('{expected_domain}')."
                        )
                    else:
                        risk_score += 35
                        findings.append(
                            f"Recruiter email domain ('{email_domain}') does NOT match claimed company domain ('{expected_domain}')."
                        )
            elif company_claimed and company_claimed.strip():
                domain_matches, reason = check_domain_matches_company(email_domain, company_claimed)
                findings.append(reason)
                if domain_matches is False:
                    risk_score += 25

    if phone_hash:
        findings.append("Phone indicator hashed with HMAC-SHA-256 for privacy-safe deduplication.")

    if linkedin_url and linkedin_url.strip():
        linkedin_hash = hash_url(linkedin_url)
        linkedin_report = analyze_url(linkedin_url)
        host = linkedin_report.get("registrable_domain") or ""
        if not linkedin_report["is_valid"] or linkedin_report["ssrf_blocked"]:
            risk_score += 35
            findings.append("Provided LinkedIn URL is invalid or unsafe.")
        elif host != "linkedin.com":
            risk_score += 25
            findings.append(
                f"Provided profile URL domain ('{host}') is not linkedin.com."
            )
        elif not linkedin_report["uses_https"]:
            risk_score += 10
            findings.append("LinkedIn URL uses insecure HTTP instead of HTTPS.")
        else:
            findings.append("LinkedIn URL syntax and domain ('linkedin.com') look valid.")

    # Verification status mapping (conservative, never auto-labeling Unverified as fake)
    if risk_score >= 55:
        status = "Suspicious"
    elif email_domain and not is_free_email and domain_matches is True:
        if linkedin_url and linkedin_report and linkedin_report.get("registrable_domain") == "linkedin.com":
            status = "Verified"
        else:
            status = "Partially Verified"
    elif email_domain and not is_free_email and domain_matches is None:
        status = "Partially Verified"
        findings.append(
            "Corporate email domain detected, but no official company domain was supplied for exact matching."
        )
    else:
        status = "Unverified"
        if not email_clean and not linkedin_url:
            findings.append(
                "Insufficient recruiter details provided. Unverified does NOT automatically mean fake."
            )
        elif is_free_email:
            findings.append(
                "Using a free email is a caution signal — especially if claiming to hire for a large enterprise — "
                "but verify via the company's official careers portal."
            )

    risk_score = max(0, min(100, risk_score))
    if risk_score >= 80:
        risk_level = "Very High"
    elif risk_score >= 60:
        risk_level = "High"
    elif risk_score >= 30:
        risk_level = "Moderate"
    else:
        risk_level = "Low"

    return {
        "recruiter_name": recruiter_name,
        "company_claimed": company_claimed,
        "email_hash": email_hash,
        "email_domain": email_domain,
        "phone_hash": phone_hash,
        "linkedin_url_hash": linkedin_hash,
        "is_free_email_provider": is_free_email,
        "domain_matches_company": domain_matches,
        "verification_status": status,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "findings": findings,
        "note": (
            "Recruiter verification uses domain consistency checks and HMAC-SHA-256 hashing. "
            "An 'Unverified' result does NOT automatically mean a recruiter is fraudulent."
        ),
    }
