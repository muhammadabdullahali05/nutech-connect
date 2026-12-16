"""Transparent rule engine.

The machine-learning model gives accuracy; these rules give *reasons*. Each
rule inspects the extracted features and, when it fires, contributes a weight
and a sentence a non-technical user can read. The weights are summed and
squashed to 0-100 so the rule engine can also act as a standalone fallback
when no trained model file is present.

Severity levels: "critical" > "high" > "medium" > "low" > "info".
A rule with a negative weight is a *trust* signal (pushes the score down).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List

from .features import extract_features

Features = Dict[str, float]


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    weight: float
    test: Callable[[Features], bool]
    explain: Callable[[Features], str]


def _n(features: Features, key: str) -> float:
    return float(features.get(key, 0.0))


# --------------------------------------------------------------------------
# Rule table
# --------------------------------------------------------------------------

RULES: List[Rule] = [
    Rule(
        id="ip_host",
        title="IP address used instead of a domain name",
        severity="critical",
        weight=28,
        test=lambda f: _n(f, "host_is_ip") == 1 or _n(f, "has_hex_host") == 1,
        explain=lambda f: "Real services publish a domain name. A bare IP address "
                          "in the link is a classic sign of a throw-away host.",
    ),
    Rule(
        id="at_trick",
        title="'@' used to hide the real destination",
        severity="critical",
        weight=30,
        test=lambda f: _n(f, "at_symbol_trick") == 1,
        explain=lambda f: "Everything before '@' is ignored by the browser, so the "
                          "visible brand name is decoration - the host after '@' is "
                          "where you actually land.",
    ),
    Rule(
        id="punycode",
        title="Punycode / non-Latin lookalike characters",
        severity="critical",
        weight=26,
        test=lambda f: _n(f, "has_punycode") == 1,
        explain=lambda f: "An 'xn--' host can render as Cyrillic or Greek letters that "
                          "look identical to Latin ones (a homograph attack).",
    ),
    Rule(
        id="brand_subdomain",
        title="Brand name sits in the subdomain, not the real domain",
        severity="critical",
        weight=27,
        test=lambda f: _n(f, "brand_in_subdomain") == 1,
        explain=lambda f: "A well-known brand appears to the left of the real domain, "
                          "e.g. 'apple.com.verify-login.xyz' - the owner here is "
                          "'verify-login.xyz', not Apple.",
    ),
    Rule(
        id="typosquat",
        title="Domain is a near-miss of a known brand",
        severity="critical",
        weight=25,
        test=lambda f: _n(f, "is_typosquat") == 1,
        explain=lambda f: "The domain is only one or two character edits away from a "
                          "major brand (e.g. 'paypa1', 'micros0ft') - typosquatting.",
    ),
    Rule(
        id="brand_hyphen",
        title="Brand name glued to extra words with hyphens",
        severity="high",
        weight=18,
        test=lambda f: _n(f, "brand_with_hyphen") == 1,
        explain=lambda f: "Patterns like 'paypal-secure-login.com' are registered by "
                          "attackers; the brand itself does not own them.",
    ),
    Rule(
        id="suspicious_tld",
        title="High-abuse top-level domain",
        severity="high",
        weight=17,
        test=lambda f: _n(f, "suspicious_tld") == 1,
        explain=lambda f: "The extension (.tk, .ml, .xyz, .top, .zip ...) is free or "
                          "near-free to register and is over-represented in phishing.",
    ),
    Rule(
        id="shortener",
        title="URL shortener hides the destination",
        severity="high",
        weight=15,
        test=lambda f: _n(f, "is_shortener") == 1,
        explain=lambda f: "Shortened links cannot be judged from the text alone - "
                          "expand the link before trusting it.",
    ),
    Rule(
        id="credential_keywords",
        title="Credential-harvesting keywords in the link",
        severity="high",
        weight=16,
        test=lambda f: _n(f, "sensitive_word_count") >= 3,
        explain=lambda f: f"{int(_n(f, 'sensitive_word_count'))} urgency / login words "
                          "('verify', 'suspended', 'confirm', 'password'...) appear in "
                          "one URL - legitimate links rarely stack these.",
    ),
    Rule(
        id="keywords_in_host",
        title="Security wording inside the hostname",
        severity="high",
        weight=14,
        test=lambda f: _n(f, "sensitive_in_host") >= 2,
        explain=lambda f: "Words like 'secure', 'verify' or 'account' were put into the "
                          "hostname to look trustworthy at a glance.",
    ),
    Rule(
        id="no_https",
        title="No HTTPS",
        severity="medium",
        weight=10,
        test=lambda f: _n(f, "is_https") == 0,
        explain=lambda f: "Traffic is unencrypted. Any site asking for a password over "
                          "plain HTTP should be treated as unsafe.",
    ),
    Rule(
        id="deep_subdomains",
        title="Unusually deep subdomain chain",
        severity="medium",
        weight=12,
        test=lambda f: _n(f, "subdomain_count") >= 3,
        explain=lambda f: f"{int(_n(f, 'subdomain_count'))} subdomain levels are stacked "
                          "to push the real domain out of view on mobile screens.",
    ),
    Rule(
        id="long_url",
        title="Very long URL",
        severity="medium",
        weight=9,
        test=lambda f: _n(f, "url_length") >= 90,
        explain=lambda f: f"{int(_n(f, 'url_length'))} characters - length is used to "
                          "bury the real host behind padding.",
    ),
    Rule(
        id="embedded_url",
        title="Another URL embedded inside this one",
        severity="high",
        weight=15,
        test=lambda f: _n(f, "embedded_url") == 1 or _n(f, "redirect_param") == 1,
        explain=lambda f: "The link carries a redirect target, so a trusted-looking "
                          "domain can bounce the victim to an attacker's page.",
    ),
    Rule(
        id="random_host",
        title="Random-looking hostname",
        severity="medium",
        weight=13,
        test=lambda f: _n(f, "random_looking_host") == 1,
        explain=lambda f: "The domain reads like machine-generated noise, typical of "
                          "bulk-registered or fast-flux phishing infrastructure.",
    ),
    Rule(
        id="hyphen_stuffing",
        title="Hyphen stuffing in the hostname",
        severity="medium",
        weight=11,
        test=lambda f: _n(f, "host_hyphen_count") >= 3,
        explain=lambda f: f"{int(_n(f, 'host_hyphen_count'))} hyphens in the host - "
                          "attackers chain keywords this way.",
    ),
    Rule(
        id="digits_in_host",
        title="Digits padding the hostname",
        severity="low",
        weight=8,
        test=lambda f: _n(f, "host_digit_ratio") > 0.25 and _n(f, "host_is_ip") == 0,
        explain=lambda f: "A high share of digits in the hostname is common in "
                          "auto-generated phishing domains.",
    ),
    Rule(
        id="nonstandard_port",
        title="Non-standard port",
        severity="medium",
        weight=12,
        test=lambda f: _n(f, "nonstandard_port") == 1 and _n(f, "has_port") == 1,
        explain=lambda f: "Public websites serve on 80/443. A custom port usually means "
                          "a hastily configured host.",
    ),
    Rule(
        id="risky_hosting",
        title="Free hosting or tunnelling service",
        severity="medium",
        weight=13,
        test=lambda f: _n(f, "risky_hosting") == 1,
        explain=lambda f: "The page lives on free hosting / a tunnel (ngrok, duckdns, "
                          "000webhost ...) rather than the brand's own infrastructure.",
    ),
    Rule(
        id="risky_extension",
        title="Link points at an executable or archive",
        severity="critical",
        weight=24,
        test=lambda f: _n(f, "risky_extension") == 1,
        explain=lambda f: "The URL ends in a downloadable program or archive "
                          "(.exe, .apk, .zip, .scr) - a common malware delivery route.",
    ),
    Rule(
        id="double_slash",
        title="Double slash inside the path",
        severity="low",
        weight=7,
        test=lambda f: _n(f, "double_slash_in_path") == 1,
        explain=lambda f: "'//' inside the path is often left over from a redirect "
                          "injection.",
    ),
    Rule(
        id="hex_encoding",
        title="Percent-encoded characters hiding the text",
        severity="medium",
        weight=10,
        test=lambda f: _n(f, "hex_encoded_count") >= 4,
        explain=lambda f: "Heavy %-encoding is used to stop filters (and people) from "
                          "reading what the link says.",
    ),
    Rule(
        id="tld_in_path",
        title="A second domain name appears in the path",
        severity="medium",
        weight=11,
        test=lambda f: _n(f, "tld_in_path") == 1 or _n(f, "tld_in_subdomain") == 1,
        explain=lambda f: "A '.com'-style name sits in the path or subdomain to mimic "
                          "the real site inside someone else's URL.",
    ),
    # ---- trust signals (negative weight) ----------------------------------
    Rule(
        id="clean_https_short",
        title="Short, clean HTTPS link",
        severity="info",
        weight=-14,
        test=lambda f: (
            _n(f, "is_https") == 1
            and _n(f, "url_length") <= 60
            and _n(f, "subdomain_count") <= 1
            and _n(f, "sensitive_word_count") == 0
            and _n(f, "suspicious_tld") == 0
            and _n(f, "host_is_ip") == 0
        ),
        explain=lambda f: "Encrypted, compact, no keyword stuffing and a normal domain "
                          "shape - consistent with a genuine site.",
    ),
    Rule(
        id="plain_domain",
        title="Plain pronounceable domain on a mainstream TLD",
        severity="info",
        weight=-10,
        test=lambda f: (
            _n(f, "random_looking_host") == 0
            and _n(f, "host_hyphen_count") == 0
            and _n(f, "host_digit_ratio") == 0
            and _n(f, "suspicious_tld") == 0
            and _n(f, "brand_in_subdomain") == 0
            and _n(f, "is_typosquat") == 0
        ),
        explain=lambda f: "The domain is readable, hyphen-free and on a normal TLD.",
    ),
]

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def evaluate_rules(url: str, features: Features | None = None) -> Dict[str, object]:
    """Run every rule and return score + the findings that fired."""
    features = features if features is not None else extract_features(url)

    fired: List[Dict[str, object]] = []
    risk_points = 0.0
    trust_points = 0.0

    for rule in RULES:
        try:
            hit = bool(rule.test(features))
        except Exception:  # a broken rule must never break a scan
            hit = False
        if not hit:
            continue
        fired.append(
            {
                "id": rule.id,
                "title": rule.title,
                "severity": rule.severity,
                "weight": rule.weight,
                "detail": rule.explain(features),
            }
        )
        if rule.weight >= 0:
            risk_points += rule.weight
        else:
            trust_points += -rule.weight

    # Squash to 0-100: risk saturates, trust can subtract up to 24 points.
    raw = risk_points - trust_points
    score = 100.0 * (1.0 - 2.718281828 ** (-max(raw, 0.0) / 45.0))
    if raw < 0:
        score = max(0.0, 6.0 + raw * 0.25)

    fired.sort(key=lambda item: (SEVERITY_ORDER[str(item["severity"])], -float(item["weight"])))

    return {
        "score": round(min(score, 99.0), 1),
        "risk_points": risk_points,
        "trust_points": trust_points,
        "findings": fired,
        "critical_count": sum(1 for f in fired if f["severity"] == "critical"),
    }
