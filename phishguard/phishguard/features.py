"""Lexical + structural feature extraction for URLs.

Everything here is computed *offline* from the URL string alone: no DNS,
no WHOIS, no HTTP fetch. That keeps scanning fast (microseconds), private,
and safe - we never visit a potentially malicious page.

Add a new feature in three steps:
    1. compute it inside `extract_features`
    2. add its key to FEATURE_NAMES (order matters - it is the vector order)
    3. retrain:  python -m phishguard.train
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Dict, List
from urllib.parse import parse_qs, urlparse, unquote

# --------------------------------------------------------------------------
# Reference data
# --------------------------------------------------------------------------

#: TLDs that are cheap/free to register and are heavily abused by phishing kits.
SUSPICIOUS_TLDS = {
    "tk", "ml", "ga", "cf", "gq", "xyz", "top", "work", "click", "link",
    "country", "stream", "download", "racing", "win", "bid", "loan", "men",
    "date", "faith", "review", "party", "science", "cricket", "accountant",
    "kim", "zip", "mov", "rest", "cam", "buzz", "cyou", "sbs", "icu", "quest",
    "monster", "fit", "surf", "autos", "beauty", "hair", "mom", "lol",
}

#: Legitimate-but-generic hosting / tunnelling services often used to host kits.
RISKY_HOSTING = {
    "000webhostapp.com", "weebly.com", "wixsite.com", "blogspot.com",
    "github.io", "firebaseapp.com", "web.app", "repl.co", "glitch.me",
    "herokuapp.com", "netlify.app", "vercel.app", "pages.dev", "r2.dev",
    "ngrok.io", "ngrok-free.app", "trycloudflare.com", "serveo.net",
    "duckdns.org", "no-ip.org", "freedynamicdns.net", "sharepoint.com",
    "myftp.org", "hopto.org", "zapto.org", "mypi.co", "temp-site.link",
}

#: URL shorteners - they hide the real destination.
SHORTENERS = {
    "bit.ly", "tinyurl.com", "goo.gl", "t.co", "ow.ly", "is.gd", "buff.ly",
    "adf.ly", "bit.do", "cutt.ly", "rb.gy", "shorturl.at", "rebrand.ly",
    "tiny.cc", "lnkd.in", "db.tt", "qr.ae", "clck.ru", "soo.gd", "s2r.co",
    "clicky.me", "bc.vc", "urlz.fr", "v.gd", "x.co", "short.io", "t.ly",
}

#: Words that show up in credential-harvesting URLs far more than in real ones.
SENSITIVE_WORDS = [
    "login", "signin", "sign-in", "logon", "verify", "verification", "secure",
    "security", "account", "accounts", "update", "confirm", "confirmation",
    "password", "passwd", "credential", "authenticate", "auth", "validate",
    "unlock", "suspended", "limited", "restricted", "recover", "recovery",
    "billing", "invoice", "payment", "pay", "wallet", "refund", "bonus",
    "prize", "winner", "claim", "gift", "free", "offer", "alert", "warning",
    "urgent", "expire", "expired", "support", "helpdesk", "service", "webscr",
    "bank", "banking", "transfer", "transaction", "otp", "2fa", "token",
    "ebayisapi", "cmd", "dispatch", "resolution", "appeal",
]

#: Brands most commonly impersonated (used for typosquat + subdomain checks).
TARGET_BRANDS = [
    "paypal", "apple", "icloud", "microsoft", "office365", "outlook", "live",
    "google", "gmail", "youtube", "facebook", "instagram", "whatsapp", "meta",
    "amazon", "netflix", "spotify", "linkedin", "twitter", "dropbox", "adobe",
    "steam", "roblox", "discord", "telegram", "tiktok", "snapchat", "binance",
    "coinbase", "blockchain", "metamask", "chase", "wellsfargo", "citibank",
    "hsbc", "barclays", "santander", "dhl", "fedex", "ups", "usps", "royalmail",
    "irs", "hmrc", "nadra", "jazzcash", "easypaisa", "hbl", "ubldigital",
    "meezanbank", "alliedbank", "mcb", "bankalfalah", "nayapay", "sadapay",
    "zong", "ufone", "telenor", "daraz", "olx", "alibaba", "aliexpress",
    "walmart", "ebay", "booking", "airbnb", "uber", "careem",
    # Multi-word brands matter: "steamcommunlty" is 1 edit from
    # "steamcommunity" but 9 from "steam", so without the full token the
    # typosquat check cannot see it.
    "steamcommunity", "steampowered", "microsoftonline", "appleid",
    "googledrive", "onedrive", "sharepoint", "bankofamerica",
    "americanexpress", "westernunion", "moneygram", "trustwallet",
    "ledgerwallet", "kraken", "revolut", "monzo", "natwest", "lloydsbank",
    "nationwide", "standardchartered", "faysalbank", "soneribank",
]

#: Executable / archive extensions that are suspicious as a URL endpoint.
RISKY_EXTENSIONS = {
    "exe", "scr", "bat", "cmd", "com", "pif", "vbs", "js", "jar", "apk",
    "msi", "dll", "zip", "rar", "7z", "iso", "img", "hta", "ps1", "lnk",
}

#: Query keys used to bounce a victim onward to the real phishing page.
REDIRECT_KEYS = {
    "url", "redirect", "redirect_uri", "redirect_url", "next", "continue",
    "return", "returnurl", "return_to", "goto", "dest", "destination",
    "target", "r", "u", "link", "out", "forward",
}

#: Two-level public suffixes so "example.co.uk" is read as one registrable domain.
MULTI_PART_SUFFIXES = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "me.uk", "net.uk", "sch.uk",
    "com.au", "net.au", "org.au", "edu.au", "gov.au",
    "co.nz", "com.br", "com.cn", "com.hk", "com.sg", "com.tw", "com.tr",
    "co.in", "net.in", "org.in", "ac.in", "gov.in", "edu.in",
    "com.pk", "net.pk", "org.pk", "edu.pk", "gov.pk", "gob.mx", "com.mx",
    "co.za", "co.jp", "or.jp", "ne.jp", "co.kr", "or.kr", "com.ar",
    "co.id", "or.id", "ac.id", "com.my", "com.ph", "com.vn", "com.sa",
    "com.eg", "com.ng", "co.ke", "com.bd", "com.lk", "com.np",
}

_IPV4_RE = re.compile(r"^(\d{1,3}\.){3}\d{1,3}$")
_HEX_IP_RE = re.compile(r"^0x[0-9a-f]+$", re.I)
_WORD_RE = re.compile(r"[a-z0-9]+", re.I)
_HEX_RE = re.compile(r"%[0-9a-fA-F]{2}")
_TLD_IN_TEXT_RE = re.compile(
    r"\.(com|net|org|info|biz|co|io|gov|edu|ru|cn|uk|de|br|pk)\b", re.I
)


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _shannon_entropy(text: str) -> float:
    """Randomness of a string in bits/char. 'google' ~2.2, 'x7fj29qp' ~3.0."""
    if not text:
        return 0.0
    counts = Counter(text)
    total = len(text)
    return -sum((c / total) * math.log2(c / total) for c in counts.values())


def _levenshtein(a: str, b: str, cap: int = 3) -> int:
    """Edit distance, short-circuited once it is provably greater than `cap`."""
    if a == b:
        return 0
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(
                min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb))
            )
        if min(current) > cap:
            return cap + 1
        previous = current
    return previous[-1]


def normalise_url(url: str) -> str:
    """Trim whitespace and add a scheme so urlparse sees a host, not a path."""
    url = (url or "").strip().strip('"').strip("'")
    if not url:
        return ""
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://", url):
        url = "http://" + url
    return url


def split_host(hostname: str) -> Dict[str, str]:
    """Split a hostname into subdomain / registrable domain / public suffix."""
    host = (hostname or "").lower().rstrip(".")
    parts = [p for p in host.split(".") if p]
    if len(parts) < 2:
        return {"subdomain": "", "domain": host, "suffix": "", "registrable": host}

    two = ".".join(parts[-2:])
    if two in MULTI_PART_SUFFIXES and len(parts) >= 3:
        suffix, core, subdomain = two, parts[-3], ".".join(parts[:-3])
    else:
        suffix, core, subdomain = parts[-1], parts[-2], ".".join(parts[:-2])

    return {
        "subdomain": subdomain,
        "domain": core,
        "suffix": suffix,
        "registrable": f"{core}.{suffix}" if suffix else core,
    }


def _closest_brand(domain_core: str) -> Dict[str, object]:
    """Nearest impersonated brand to a registrable domain's core label."""
    best_brand, best_distance = "", 99
    for brand in TARGET_BRANDS:
        if len(brand) < 4:
            continue
        distance = _levenshtein(domain_core, brand, cap=2)
        if distance < best_distance:
            best_brand, best_distance = brand, distance
            if distance == 0:
                break
    return {"brand": best_brand, "distance": best_distance}


# --------------------------------------------------------------------------
# Feature vector definition - ORDER IS PART OF THE MODEL CONTRACT
# --------------------------------------------------------------------------

FEATURE_NAMES: List[str] = [
    # raw size
    "url_length", "hostname_length", "domain_length", "path_length",
    "query_length", "fragment_length",
    # character counts
    "count_dots", "count_hyphens", "count_at", "count_question",
    "count_equals", "count_underscore", "count_ampersand", "count_percent",
    "count_slash", "count_digits", "count_letters", "count_specials",
    "count_tilde", "count_plus", "count_comma", "count_semicolon",
    # ratios
    "digit_ratio", "letter_ratio", "special_ratio", "vowel_ratio",
    # structure
    "subdomain_count", "path_depth", "query_param_count",
    "longest_token_length", "avg_token_length", "token_count",
    # host nature
    "is_https", "host_is_ip", "has_port", "nonstandard_port", "has_punycode",
    "host_entropy", "domain_entropy", "host_digit_ratio", "host_hyphen_count",
    "has_www", "tld_length", "suspicious_tld", "risky_hosting",
    "is_shortener",
    # impersonation
    "brand_in_subdomain", "brand_in_path", "brand_distance",
    "is_typosquat", "brand_with_hyphen",
    # payload / trickery
    "sensitive_word_count", "sensitive_in_host", "sensitive_in_path",
    "double_slash_in_path", "at_symbol_trick", "hex_encoded_count",
    "tld_in_subdomain", "tld_in_path", "risky_extension",
    "redirect_param", "embedded_url", "digit_letter_switches",
    "repeated_char_run", "has_hex_host", "random_looking_host",
]


def extract_features(url: str) -> Dict[str, float]:
    """Return the full named feature dict for one URL. Never raises."""
    raw = normalise_url(url)
    if not raw:
        return {name: 0.0 for name in FEATURE_NAMES}

    try:
        parsed = urlparse(raw)
    except ValueError:
        return {name: 0.0 for name in FEATURE_NAMES}

    scheme = (parsed.scheme or "").lower()
    hostname = (parsed.hostname or "").lower()
    path = parsed.path or ""
    query = parsed.query or ""
    fragment = parsed.fragment or ""
    userinfo = raw.split("://", 1)[-1].split("/", 1)[0]

    host_parts = split_host(hostname)
    subdomain = host_parts["subdomain"]
    domain_core = host_parts["domain"]
    suffix = host_parts["suffix"]

    body = raw[len(scheme) + 3:] if raw.startswith(scheme + "://") else raw
    decoded = unquote(raw)
    lower_url = raw.lower()
    lower_path = (path + "?" + query).lower()

    # -- character statistics ------------------------------------------------
    digits = sum(ch.isdigit() for ch in body)
    letters = sum(ch.isalpha() for ch in body)
    specials = sum((not ch.isalnum()) and (not ch.isspace()) for ch in body)
    vowels = sum(ch in "aeiou" for ch in body.lower())
    total = max(len(body), 1)

    tokens = _WORD_RE.findall(body)
    token_lengths = [len(t) for t in tokens] or [0]

    # -- port ----------------------------------------------------------------
    try:
        port = parsed.port
    except ValueError:
        port = None
    standard_ports = {80, 443, None}

    # -- brand impersonation -------------------------------------------------
    brand_match = _closest_brand(domain_core)
    brand_distance = int(brand_match["distance"])
    nearest_brand = str(brand_match["brand"])

    registrable = host_parts["registrable"]
    # A brand name living in the subdomain while the real domain is something
    # else: "paypal.com.secure-verify.tk" -> registrable is secure-verify.tk.
    brand_in_subdomain = any(
        brand in subdomain for brand in TARGET_BRANDS if len(brand) >= 5
    ) and not any(
        registrable == f"{brand}.com" or domain_core == brand for brand in TARGET_BRANDS
    )
    brand_in_path = any(
        brand in lower_path for brand in TARGET_BRANDS if len(brand) >= 5
    )
    # "paypal-secure.com" / "apple-id-verify.net"
    brand_with_hyphen = bool(
        "-" in domain_core
        and any(brand in domain_core for brand in TARGET_BRANDS if len(brand) >= 5)
        and domain_core not in TARGET_BRANDS
    )
    is_typosquat = bool(
        0 < brand_distance <= 2
        and nearest_brand
        and domain_core not in TARGET_BRANDS
        and len(domain_core) >= 4
    )

    # -- keyword signals -----------------------------------------------------
    sensitive_hits = sum(1 for w in SENSITIVE_WORDS if w in lower_url)
    sensitive_in_host = sum(1 for w in SENSITIVE_WORDS if w in hostname)
    sensitive_in_path = sum(1 for w in SENSITIVE_WORDS if w in lower_path)

    # -- redirect / embedded URL --------------------------------------------
    try:
        params = parse_qs(query, keep_blank_values=True)
    except ValueError:
        params = {}
    redirect_param = any(k.lower() in REDIRECT_KEYS for k in params)
    embedded_url = bool(
        re.search(r"https?(:|%3a)//", decoded[8:], re.I)
        or re.search(r"https?(:|%3a)//", query, re.I)
    )

    # -- randomness ----------------------------------------------------------
    host_entropy = _shannon_entropy(hostname.replace(".", ""))
    domain_entropy = _shannon_entropy(domain_core)
    host_digits = sum(ch.isdigit() for ch in hostname)
    host_vowels = sum(ch in "aeiou" for ch in domain_core)
    random_looking = bool(
        len(domain_core) >= 8
        and (
            domain_entropy > 3.3
            or (host_vowels / max(len(domain_core), 1)) < 0.18
            or bool(re.search(r"[bcdfghjklmnpqrstvwxz]{5,}", domain_core))
        )
    )

    # -- misc trickery -------------------------------------------------------
    extension = path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else ""
    digit_letter_switches = sum(
        1
        for a, b in zip(body, body[1:])
        if (a.isdigit() != b.isdigit()) and a.isalnum() and b.isalnum()
    )
    repeated_run = max(
        (len(m) for m in re.findall(r"(.)\1{2,}", body + " ")), default=0
    )
    longest_repeat = 0
    for match in re.finditer(r"(.)\1+", body):
        longest_repeat = max(longest_repeat, len(match.group(0)))

    values: Dict[str, float] = {
        "url_length": len(raw),
        "hostname_length": len(hostname),
        "domain_length": len(domain_core),
        "path_length": len(path),
        "query_length": len(query),
        "fragment_length": len(fragment),

        "count_dots": raw.count("."),
        "count_hyphens": raw.count("-"),
        "count_at": raw.count("@"),
        "count_question": raw.count("?"),
        "count_equals": raw.count("="),
        "count_underscore": raw.count("_"),
        "count_ampersand": raw.count("&"),
        "count_percent": raw.count("%"),
        "count_slash": body.count("/"),
        "count_digits": digits,
        "count_letters": letters,
        "count_specials": specials,
        "count_tilde": raw.count("~"),
        "count_plus": raw.count("+"),
        "count_comma": raw.count(","),
        "count_semicolon": raw.count(";"),

        "digit_ratio": digits / total,
        "letter_ratio": letters / total,
        "special_ratio": specials / total,
        "vowel_ratio": vowels / total,

        "subdomain_count": len([p for p in subdomain.split(".") if p]),
        "path_depth": len([p for p in path.split("/") if p]),
        "query_param_count": len(params),
        "longest_token_length": max(token_lengths),
        "avg_token_length": sum(token_lengths) / len(token_lengths),
        "token_count": len(tokens),

        "is_https": 1.0 if scheme == "https" else 0.0,
        "host_is_ip": 1.0 if _IPV4_RE.match(hostname) or ":" in hostname else 0.0,
        "has_port": 1.0 if port is not None else 0.0,
        "nonstandard_port": 0.0 if port in standard_ports else 1.0,
        "has_punycode": 1.0 if "xn--" in hostname else 0.0,
        "host_entropy": host_entropy,
        "domain_entropy": domain_entropy,
        "host_digit_ratio": host_digits / max(len(hostname), 1),
        "host_hyphen_count": hostname.count("-"),
        "has_www": 1.0 if hostname.startswith("www.") else 0.0,
        "tld_length": len(suffix.split(".")[-1]) if suffix else 0,
        "suspicious_tld": 1.0 if suffix.split(".")[-1] in SUSPICIOUS_TLDS else 0.0,
        "risky_hosting": 1.0 if any(
            hostname == h or hostname.endswith("." + h) for h in RISKY_HOSTING
        ) else 0.0,
        "is_shortener": 1.0 if registrable in SHORTENERS else 0.0,

        "brand_in_subdomain": 1.0 if brand_in_subdomain else 0.0,
        "brand_in_path": 1.0 if brand_in_path else 0.0,
        "brand_distance": float(min(brand_distance, 3)),
        "is_typosquat": 1.0 if is_typosquat else 0.0,
        "brand_with_hyphen": 1.0 if brand_with_hyphen else 0.0,

        "sensitive_word_count": float(sensitive_hits),
        "sensitive_in_host": float(sensitive_in_host),
        "sensitive_in_path": float(sensitive_in_path),
        "double_slash_in_path": 1.0 if "//" in path else 0.0,
        "at_symbol_trick": 1.0 if "@" in userinfo else 0.0,
        "hex_encoded_count": float(len(_HEX_RE.findall(raw))),
        "tld_in_subdomain": 1.0 if _TLD_IN_TEXT_RE.search(subdomain) else 0.0,
        "tld_in_path": 1.0 if _TLD_IN_TEXT_RE.search(path) else 0.0,
        "risky_extension": 1.0 if extension in RISKY_EXTENSIONS else 0.0,
        "redirect_param": 1.0 if redirect_param else 0.0,
        "embedded_url": 1.0 if embedded_url else 0.0,
        "digit_letter_switches": float(digit_letter_switches),
        "repeated_char_run": float(longest_repeat),
        "has_hex_host": 1.0 if _HEX_IP_RE.match(hostname or "") else 0.0,
        "random_looking_host": 1.0 if random_looking else 0.0,
    }

    return {name: float(values.get(name, 0.0)) for name in FEATURE_NAMES}


def feature_vector(url: str) -> List[float]:
    """Feature dict flattened into the fixed model input order."""
    features = extract_features(url)
    return [features[name] for name in FEATURE_NAMES]


def describe_url(url: str) -> Dict[str, object]:
    """Human-readable breakdown of a URL, used by the API for the UI panel."""
    raw = normalise_url(url)
    parsed = urlparse(raw)
    host_parts = split_host(parsed.hostname or "")
    return {
        "normalised": raw,
        "scheme": parsed.scheme,
        "hostname": parsed.hostname or "",
        "subdomain": host_parts["subdomain"],
        "registrable_domain": host_parts["registrable"],
        "tld": host_parts["suffix"],
        "path": parsed.path or "/",
        "query": parsed.query,
        "port": parsed.port if parsed.port else ("443" if parsed.scheme == "https" else "80"),
    }
