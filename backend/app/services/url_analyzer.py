"""Static, SSRF-safe URL analysis for job links and employer websites.

This module intentionally performs NO outbound HTTP requests or DNS lookups on
user-supplied URLs to protect against Server-Side Request Forgery (SSRF) and
malicious link exposure.
"""

from __future__ import annotations

import ipaddress
import re
from typing import Any
from urllib.parse import urlsplit

SHORTENER_DOMAINS: frozenset[str] = frozenset(
    {
        "bit.ly",
        "bitly.com",
        "tinyurl.com",
        "t.co",
        "goo.gl",
        "ow.ly",
        "is.gd",
        "buff.ly",
        "rebrand.ly",
        "cutt.ly",
        "shorturl.at",
        "rb.gy",
        "tiny.cc",
        "lnkd.in",
        "t.ly",
        "s.id",
        "v.gd",
        "bl.ink",
        "shorte.st",
        "adf.ly",
        "clk.sh",
    }
)

SUSPICIOUS_TLDS: frozenset[str] = frozenset(
    {
        "xyz",
        "top",
        "click",
        "loan",
        "work",
        "zip",
        "mov",
        "tk",
        "ml",
        "ga",
        "cf",
        "gq",
        "buzz",
        "rest",
        "fit",
        "surf",
        "quest",
    }
)

TWO_LEVEL_PUBLIC_SUFFIXES: frozenset[str] = frozenset(
    {
        "co.uk",
        "org.uk",
        "ac.uk",
        "gov.uk",
        "co.in",
        "org.in",
        "net.in",
        "gov.in",
        "ac.in",
        "com.au",
        "org.au",
        "net.au",
        "co.nz",
        "co.za",
        "com.br",
        "com.sg",
        "co.jp",
    }
)

INTERNAL_HOST_SUFFIXES: tuple[str, ...] = (
    ".local",
    ".localhost",
    ".internal",
    ".corp",
    ".home",
    ".lan",
)

STOP_COMPANY_WORDS: frozenset[str] = frozenset(
    {
        "inc",
        "ltd",
        "llc",
        "pvt",
        "private",
        "limited",
        "corp",
        "corporation",
        "company",
        "co",
        "group",
        "technologies",
        "technology",
        "tech",
        "solutions",
        "services",
        "systems",
        "global",
        "international",
        "india",
        "usa",
        "the",
        "and",
    }
)

_INTEGER_OR_HEX_IP_RE = re.compile(r"^(0x[0-9a-f]+|\d+)$", re.IGNORECASE)
_ENCODED_CHAR_RE = re.compile(r"%[0-9a-fA-F]{2}")
_HOSTNAME_LABEL_RE = re.compile(r"^[a-z0-9-]{1,63}$", re.IGNORECASE)


def extract_registrable_domain(hostname: str) -> str:
    """Heuristically extract the registrable root domain (e.g., sub.example.co.in -> example.co.in)."""
    host = hostname.strip().lower().rstrip(".")
    if not host:
        return ""
    if _is_ip_literal(host):
        return host
    parts = host.split(".")
    if len(parts) <= 2:
        return host
    last_two = ".".join(parts[-2:])
    if last_two in TWO_LEVEL_PUBLIC_SUFFIXES and len(parts) >= 3:
        return ".".join(parts[-3:])
    return last_two


def _is_ip_literal(host: str) -> bool:
    clean = host.strip("[]")
    try:
        ipaddress.ip_address(clean)
        return True
    except ValueError:
        pass
    if _INTEGER_OR_HEX_IP_RE.match(clean):
        return True
    # Octal / shorthand dotted IPv4 like 0177.0.0.1 or 127.1
    if re.fullmatch(r"[0-9xXa-fA-F]+(\.[0-9xXa-fA-F]+){1,3}", clean):
        try:
            parts = [int(p, 0) for p in clean.split(".")]
            if all(0 <= p <= 0xFFFFFFFF for p in parts):
                return True
        except ValueError:
            return False
    return False


def _is_ssrf_sensitive_host(host: str) -> bool:
    """Return True for localhost, internal suffixes, or private/reserved/metadata IPs."""
    clean = host.strip().lower().strip("[]").rstrip(".")
    if not clean:
        return True
    if clean == "localhost" or clean.endswith(INTERNAL_HOST_SUFFIXES):
        return True
    try:
        ip_obj = ipaddress.ip_address(clean)
    except ValueError:
        if _INTEGER_OR_HEX_IP_RE.match(clean):
            return True
        return False

    return bool(
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def _normalize_company_tokens(company_name: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", company_name.lower())
    filtered = [w for w in words if len(w) >= 2 and w not in STOP_COMPANY_WORDS]
    return filtered or [w for w in words if len(w) >= 2]


def check_domain_matches_company(domain: str, company_name: str) -> tuple[bool | None, str]:
    """Check whether a domain plausibly aligns with a claimed company name."""
    if not domain or not company_name or not company_name.strip():
        return None, "Insufficient data to compare company name and domain."

    registrable = extract_registrable_domain(domain)
    if _is_ip_literal(registrable):
        return False, "Domain is an IP address rather than a registered company domain."

    domain_core = registrable.split(".")[0]
    compact_domain = re.sub(r"[^a-z0-9]", "", domain_core.lower())
    tokens = _normalize_company_tokens(company_name)
    compact_company = "".join(tokens)

    if not tokens:
        return None, "Company name contains insufficient alphanumeric tokens for comparison."

    # Strong match: full compact name or primary brand token appears in domain core
    if compact_company and (
        compact_company in compact_domain or compact_domain in compact_company
    ):
        return True, f"Domain '{registrable}' aligns with company name '{company_name}'."

    if any(len(tok) >= 3 and tok in compact_domain for tok in tokens):
        return True, f"Domain '{registrable}' contains a primary keyword from '{company_name}'."

    # Acronym match (e.g., International Business Machines -> ibm.com)
    acronym = "".join(tok[0] for tok in tokens if tok)
    if len(acronym) >= 2 and compact_domain == acronym:
        return True, f"Domain '{registrable}' matches the acronym of '{company_name}'."

    return (
        False,
        f"Domain '{registrable}' does not clearly match company name '{company_name}'. "
        "This may indicate a third-party portal, parent company, or impersonation — verify manually.",
    )


def _score_to_risk_level(score: int) -> str:
    if score >= 80:
        return "Very High"
    if score >= 60:
        return "High"
    if score >= 30:
        return "Moderate"
    return "Low"


def analyze_url(url: str, company_name: str | None = None) -> dict[str, Any]:
    """Perform static, SSRF-safe lexical risk analysis on a URL."""
    raw = (url or "").strip()
    flags: list[dict[str, Any]] = []
    score = 0

    def add_flag(code: str, severity: str, points: int, detail: str) -> None:
        nonlocal score
        flags.append({"code": code, "severity": severity, "points": points, "detail": detail})
        score += points

    if not raw:
        return {
            "url": raw,
            "is_valid": False,
            "normalized_url": None,
            "scheme": None,
            "hostname": None,
            "registrable_domain": None,
            "uses_https": False,
            "is_ip_url": False,
            "is_shortened": False,
            "ssrf_blocked": True,
            "ssrf_safe_to_fetch": False,
            "domain_matches_company": None,
            "risk_score": 0,
            "risk_level": "Low",
            "flags": [{"code": "empty_url", "severity": "info", "points": 0, "detail": "No URL provided."}],
            "ssrf_note": "Static analysis only — no outbound HTTP fetch was performed.",
        }

    # Check whitespace/control characters early
    if any(ch.isspace() or ord(ch) < 32 for ch in raw):
        add_flag(
            "invalid_characters",
            "high",
            30,
            "URL contains whitespace or control characters.",
        )

    parts = urlsplit(raw)
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        return {
            "url": raw,
            "is_valid": False,
            "normalized_url": None,
            "scheme": scheme or None,
            "hostname": None,
            "registrable_domain": None,
            "uses_https": False,
            "is_ip_url": False,
            "is_shortened": False,
            "ssrf_blocked": True,
            "ssrf_safe_to_fetch": False,
            "domain_matches_company": None,
            "risk_score": min(100, max(score, 40)),
            "risk_level": _score_to_risk_level(min(100, max(score, 40))),
            "flags": flags
            + [
                {
                    "code": "invalid_scheme_or_syntax",
                    "severity": "high",
                    "points": 40,
                    "detail": (
                        f"Unsupported or missing URL scheme '{scheme or 'none'}'. "
                        "Only http:// and https:// URLs are allowed."
                    ),
                }
            ],
            "ssrf_note": "Blocked: invalid or non-HTTP(S) scheme. No outbound request performed.",
        }

    if not parts.netloc:
        return {
            "url": raw,
            "is_valid": False,
            "normalized_url": None,
            "scheme": scheme,
            "hostname": None,
            "registrable_domain": None,
            "uses_https": scheme == "https",
            "is_ip_url": False,
            "is_shortened": False,
            "ssrf_blocked": True,
            "ssrf_safe_to_fetch": False,
            "domain_matches_company": None,
            "risk_score": 45,
            "risk_level": "Moderate",
            "flags": flags
            + [
                {
                    "code": "missing_host",
                    "severity": "high",
                    "points": 45,
                    "detail": "URL is missing a valid hostname.",
                }
            ],
            "ssrf_note": "Blocked: missing hostname. No outbound request performed.",
        }

    hostname = (parts.hostname or "").lower().rstrip(".")
    is_valid_syntax = bool(hostname)
    registrable = extract_registrable_domain(hostname)
    uses_https = scheme == "https"
    is_ip_url = _is_ip_literal(hostname)
    ssrf_blocked = _is_ssrf_sensitive_host(hostname)
    is_shortened = registrable in SHORTENER_DOMAINS or hostname in SHORTENER_DOMAINS

    # Validate non-IP hostname syntax
    if not is_ip_url:
        labels = hostname.split(".")
        if len(labels) < 2 or not all(_HOSTNAME_LABEL_RE.match(lbl) for lbl in labels if lbl):
            is_valid_syntax = False
            add_flag(
                "invalid_hostname_syntax",
                "high",
                30,
                f"Hostname '{hostname}' has invalid syntax or unexpected characters.",
            )

    # 1. SSRF / internal network target
    if ssrf_blocked:
        add_flag(
            "ssrf_internal_target",
            "critical",
            60,
            f"URL targets a private, loopback, metadata, or internal host ('{hostname}'). "
            "Fetching is strictly blocked.",
        )

    # 2. IP-based URL check
    if is_ip_url:
        add_flag(
            "ip_based_url",
            "high",
            35,
            f"URL uses a raw IP address ('{hostname}') instead of a company domain name.",
        )

    # 3. HTTPS check
    if not uses_https:
        add_flag(
            "insecure_http",
            "medium",
            15,
            "URL uses unencrypted HTTP instead of HTTPS.",
        )

    # 4. Shortened URL check
    if is_shortened:
        add_flag(
            "shortened_url",
            "medium",
            22,
            f"URL uses a link shortener ('{registrable}'), which hides the true destination.",
        )

    # 5. Suspicious characters / spoofing tricks
    if "@" in parts.netloc:
        add_flag(
            "at_symbol_spoofing",
            "critical",
            45,
            "URL contains '@' in the authority section, a common phishing trick to mask the real host.",
        )
    if "xn--" in hostname:
        add_flag(
            "punycode_domain",
            "high",
            30,
            "Hostname uses punycode ('xn--'), which can be used for lookalike homograph domains.",
        )
    if any(ord(ch) > 127 for ch in hostname):
        add_flag(
            "non_ascii_hostname",
            "high",
            30,
            "Hostname contains non-ASCII characters (potential homograph attack).",
        )
    if "//" in parts.path:
        add_flag(
            "double_slash_path",
            "low",
            10,
            "URL path contains repeated '//', which may indicate an open-redirect pattern.",
        )
    encoded_count = len(_ENCODED_CHAR_RE.findall(raw))
    if encoded_count >= 4:
        add_flag(
            "excessive_percent_encoding",
            "medium",
            15,
            f"URL contains {encoded_count} percent-encoded sequences, which may obscure the destination.",
        )
    if hostname.count("-") >= 3:
        add_flag(
            "excessive_hyphens",
            "medium",
            15,
            f"Hostname '{hostname}' contains many hyphens, a pattern common in lookalike domains.",
        )
    if parts.port is not None and parts.port not in (80, 443):
        add_flag(
            "non_standard_port",
            "medium",
            15,
            f"URL specifies a non-standard port ({parts.port}).",
        )

    # 6. Excessive subdomains
    if not is_ip_url:
        reg_parts = registrable.split(".")
        host_parts = hostname.split(".")
        subdomain_count = max(0, len(host_parts) - len(reg_parts))
        if subdomain_count >= 3:
            add_flag(
                "excessive_subdomains",
                "high",
                25,
                f"URL has {subdomain_count} subdomain levels, which is often used to impersonate brands.",
            )
        elif subdomain_count == 2 and host_parts[0] != "www":
            add_flag(
                "nested_subdomains",
                "low",
                8,
                f"URL uses multiple subdomain levels ({subdomain_count}).",
            )

        # 7. Suspicious TLD
        tld = host_parts[-1]
        if tld in SUSPICIOUS_TLDS:
            add_flag(
                "suspicious_tld",
                "low",
                12,
                f"Domain uses a low-reputation TLD ('.{tld}'), commonly seen in disposable scam sites.",
            )

    # 8. Company-domain mismatch
    domain_matches_company: bool | None = None
    if company_name and company_name.strip():
        matches, match_reason = check_domain_matches_company(registrable, company_name)
        domain_matches_company = matches
        if matches is False and not is_ip_url and not is_shortened:
            add_flag(
                "company_domain_mismatch",
                "medium",
                22,
                match_reason,
            )

    capped_score = max(0, min(100, score))
    normalized_url = f"{scheme}://{parts.netloc.lower()}{parts.path}" + (
        f"?{parts.query}" if parts.query else ""
    )

    return {
        "url": raw,
        "is_valid": is_valid_syntax,
        "normalized_url": normalized_url,
        "scheme": scheme,
        "hostname": hostname,
        "registrable_domain": registrable,
        "uses_https": uses_https,
        "is_ip_url": is_ip_url,
        "is_shortened": is_shortened,
        "ssrf_blocked": ssrf_blocked,
        "ssrf_safe_to_fetch": False,
        "domain_matches_company": domain_matches_company,
        "risk_score": capped_score,
        "risk_level": _score_to_risk_level(capped_score),
        "flags": flags,
        "ssrf_note": (
            "Static lexical inspection only — no outbound HTTP fetch or blind DNS lookup "
            "was performed to protect against SSRF and malicious hosts."
        ),
    }
