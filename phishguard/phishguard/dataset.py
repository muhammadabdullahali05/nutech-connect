"""Dataset builder.

The prototype ships with a *generator* rather than a scraped dump, because
public phishing feeds (PhishTank, OpenPhish) expire quickly and cannot be
redistributed. The generator composes URLs from the structural grammars that
real benign and real phishing URLs follow, so the model learns genuine
structural signals.

    IMPORTANT FOR YOUR REPORT
    Metrics measured on generated data are an upper bound. Before you quote
    numbers in a paper, retrain on a real feed:

        python -m phishguard.train --csv data/real_urls.csv

    where real_urls.csv has columns: url,label   (label: 0 = benign, 1 = phish)
    Benign source : Tranco / Majestic top-sites list
    Phishing source: PhishTank, OpenPhish, APWG
"""

from __future__ import annotations

import csv
import random
from pathlib import Path
from typing import Iterable, List, Tuple

from .features import SHORTENERS, SUSPICIOUS_TLDS, TARGET_BRANDS

# --------------------------------------------------------------------------
# Benign building blocks
# --------------------------------------------------------------------------

BENIGN_DOMAINS = [
    "google.com", "youtube.com", "facebook.com", "wikipedia.org", "amazon.com",
    "reddit.com", "instagram.com", "linkedin.com", "twitter.com", "netflix.com",
    "microsoft.com", "office.com", "apple.com", "icloud.com", "live.com",
    "github.com", "gitlab.com", "stackoverflow.com", "medium.com", "quora.com",
    "nytimes.com", "bbc.co.uk", "theguardian.com", "cnn.com", "aljazeera.com",
    "dawn.com", "tribune.com.pk", "geo.tv", "arynews.tv", "thenews.com.pk",
    "nutech.edu.pk", "nust.edu.pk", "comsats.edu.pk", "lums.edu.pk",
    "uet.edu.pk", "pieas.edu.pk", "qau.edu.pk", "hec.gov.pk", "fbr.gov.pk",
    "mit.edu", "stanford.edu", "harvard.edu", "ox.ac.uk", "cam.ac.uk",
    "coursera.org", "edx.org", "khanacademy.org", "udemy.com", "w3schools.com",
    "python.org", "pypi.org", "npmjs.com", "nodejs.org", "docker.com",
    "kubernetes.io", "mozilla.org", "cloudflare.com", "digitalocean.com",
    "aws.amazon.com", "azure.microsoft.com", "cloud.google.com", "oracle.com",
    "ibm.com", "intel.com", "nvidia.com", "amd.com", "samsung.com", "sony.com",
    "dell.com", "hp.com", "lenovo.com", "asus.com", "xiaomi.com", "huawei.com",
    "paypal.com", "stripe.com", "visa.com", "mastercard.com", "hbl.com",
    "ubldigital.com", "meezanbank.com", "bankalfalah.com", "jazzcash.com.pk",
    "easypaisa.com.pk", "sadapay.pk", "nayapay.com", "statebank.org.pk",
    "daraz.pk", "olx.com.pk", "foodpanda.pk", "careem.com", "uber.com",
    "booking.com", "airbnb.com", "tripadvisor.com", "expedia.com",
    "spotify.com", "soundcloud.com", "twitch.tv", "steampowered.com",
    "epicgames.com", "roblox.com", "discord.com", "telegram.org",
    "whatsapp.com", "signal.org", "zoom.us", "slack.com", "notion.so",
    "dropbox.com", "drive.google.com", "onedrive.live.com", "box.com",
    "adobe.com", "canva.com", "figma.com", "behance.net", "dribbble.com",
    "imdb.com", "rottentomatoes.com", "goodreads.com", "espn.com",
    "cricbuzz.com", "espncricinfo.com", "fifa.com", "olympics.com",
    "who.int", "un.org", "worldbank.org", "nasa.gov", "noaa.gov", "cdc.gov",
    "nih.gov", "nature.com", "sciencedirect.com", "springer.com", "ieee.org",
    "acm.org", "arxiv.org", "researchgate.net", "scholar.google.com",
    "mayoclinic.org", "webmd.com", "healthline.com", "britannica.com",
    "weather.com", "accuweather.com", "timeanddate.com", "wise.com",
    "indeed.com", "glassdoor.com", "rozee.pk", "upwork.com", "fiverr.com",
    "shopify.com", "etsy.com", "ebay.com", "walmart.com", "target.com",
    "ikea.com", "zara.com", "hm.com", "nike.com", "adidas.com", "puma.com",
    "toyota.com", "honda.com", "bmw.com", "mercedes-benz.com", "tesla.com",
    "pakwheels.com", "zameen.com", "graana.com", "bykea.com", "airlift.pk",
    "wordpress.org", "wix.com", "squarespace.com", "godaddy.com",
    "namecheap.com", "letsencrypt.org", "openssl.org", "apache.org",
    "postgresql.org", "mysql.com", "mongodb.com", "redis.io", "elastic.co",
    "jetbrains.com", "visualstudio.com", "eclipse.org", "atlassian.com",
    "bitbucket.org", "sourceforge.net", "kaggle.com", "huggingface.co",
    "tensorflow.org", "pytorch.org", "scikit-learn.org", "numpy.org",
    "pandas.pydata.org", "matplotlib.org", "anthropic.com", "openai.com",
]

BENIGN_SUBDOMAINS = ["", "", "", "", "www", "www", "www", "blog", "docs", "support",
                     "help", "shop", "news", "mail", "api", "m", "store", "account",
                     "portal", "learn", "careers", "developer", "status", "cdn"]

BENIGN_PATH_WORDS = [
    "about", "contact", "products", "services", "pricing", "features", "blog",
    "news", "articles", "docs", "guide", "tutorial", "faq", "help", "support",
    "careers", "jobs", "team", "privacy", "terms", "search", "category",
    "collections", "downloads", "releases", "community", "events", "gallery",
    "research", "library", "courses", "admissions", "departments", "faculty",
    "students", "alumni", "notices", "results", "timetable", "prospectus",
    "2024", "2025", "2026", "en", "en-us", "index", "home", "p", "post",
    "watch", "topics", "sports", "business", "technology", "science", "health",
]

BENIGN_QUERIES = [
    "", "", "", "", "", "q=search+term", "page=2", "id=1042", "lang=en",
    "ref=nav", "utm_source=newsletter&utm_medium=email", "sort=latest",
    "category=technology", "v=dQw4w9WgXcQ", "tab=overview", "p=14",
    "session=2025", "dept=cs", "semester=fall", "view=grid",
]

#: Real benign URLs are full of opaque identifiers too - video ids, document
#: keys, analytics click-ids, signed CDN tokens. Without these in the benign
#: half, "random-looking token" degenerates into a shortcut that separates the
#: classes perfectly and inflates every metric.
BENIGN_TOKEN_KEYS = ["v", "id", "sid", "fbclid", "gclid", "msclkid", "rlkey",
                     "share", "token", "key", "hash", "sig", "ref", "si",
                     "pp", "ab", "variant", "doc", "file", "asset", "build"]

BENIGN_FILES = ["", "", "", "", "index.html", "about.html", "report.pdf",
                "prospectus.pdf", "brochure.pdf", "style.css", "main.js",
                "logo.png", "banner.jpg", "data.json", "feed.xml"]

# --------------------------------------------------------------------------
# Phishing building blocks
# --------------------------------------------------------------------------

PHISH_ACTION_WORDS = [
    "login", "signin", "verify", "verification", "secure", "security",
    "account", "update", "confirm", "validate", "authenticate", "unlock",
    "recovery", "restore", "suspended", "limited", "billing", "payment",
    "invoice", "refund", "wallet", "support", "helpdesk", "alert", "webscr",
    "session", "token", "otp", "2fa", "password-reset", "myaccount",
]

PHISH_LURE_WORDS = [
    "bonus", "prize", "winner", "claim", "gift", "free", "reward", "voucher",
    "cashback", "lottery", "giveaway", "promo", "discount", "offer",
]

PHISH_FILES = ["login.php", "signin.php", "verify.php", "index.php", "webscr.php",
               "account.php", "update.html", "confirm.html", "secure.htm",
               "auth.aspx", "login.aspx", "step2.php", "submit.php",
               "invoice.pdf.exe", "document.zip", "update.apk", "setup.scr"]

PHISH_QUERY_KEYS = ["email", "user", "id", "session", "token", "ref", "cmd",
                    "dispatch", "country", "locale", "redirect", "url", "next",
                    "continue", "return", "account", "customer"]

HEX = "0123456789abcdef"
CONSONANTS = "bcdfghjklmnpqrstvwxyz"


def _rnd_string(rng: random.Random, length: int, alphabet: str = HEX) -> str:
    return "".join(rng.choice(alphabet) for _ in range(length))


def _rnd_email(rng: random.Random) -> str:
    names = ["ali", "ahmed", "fatima", "john", "sara", "mike", "customer",
             "user", "admin", "info", "hamza", "ayesha", "bilal", "zainab"]
    return f"{rng.choice(names)}{rng.randint(1, 999)}%40{rng.choice(['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com'])}"


# --------------------------------------------------------------------------
# Generators
# --------------------------------------------------------------------------

def generate_benign(rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.045:
        # Legitimate project pages on free hosting - a real source of false
        # positives that the model has to learn to tolerate.
        host = (
            f"{rng.choice(['docs', 'app', 'demo', 'blog', 'portfolio', 'team', 'api'])}"
            f"-{_rnd_string(rng, rng.randint(4, 8), CONSONANTS + 'aeiou')}"
            f".{rng.choice(['github.io', 'netlify.app', 'vercel.app', 'pages.dev', 'web.app'])}"
        )
        path = "/" + "/".join(rng.choice(BENIGN_PATH_WORDS) for _ in range(rng.randint(0, 2)))
        return f"https://{host}{path}"
    if roll < 0.06:
        # Shortened links posted by real companies.
        host = rng.choice(sorted(SHORTENERS))
        return f"https://{host}/{_rnd_string(rng, rng.randint(6, 8), HEX + 'ABCDEFGHJKLMNPQRSTUVWXYZ')}"

    domain = rng.choice(BENIGN_DOMAINS)
    sub = rng.choice(BENIGN_SUBDOMAINS)
    host = f"{sub}.{domain}" if sub else domain
    scheme = "https" if rng.random() < 0.93 else "http"

    depth = rng.choices([0, 1, 2, 3, 4], weights=[18, 34, 28, 14, 6])[0]
    segments = [rng.choice(BENIGN_PATH_WORDS) for _ in range(depth)]

    if rng.random() < 0.18:
        slug_words = rng.sample(BENIGN_PATH_WORDS, k=min(3, len(BENIGN_PATH_WORDS)))
        segments.append("-".join(slug_words))

    tail = rng.choice(BENIGN_FILES)
    if tail:
        segments.append(tail)

    path = "/" + "/".join(s for s in segments if s)
    query = rng.choice(BENIGN_QUERIES)

    # opaque identifiers, exactly as real sites emit them
    extra: List[str] = []
    if rng.random() < 0.34:
        key = rng.choice(BENIGN_TOKEN_KEYS)
        alphabet = rng.choice([
            HEX,
            "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
            "abcdefghijklmnopqrstuvwxyz0123456789-_",
        ])
        extra.append(f"{key}={_rnd_string(rng, rng.randint(10, 44), alphabet)}")
    if rng.random() < 0.12:
        extra.append("utm_campaign=" + _rnd_string(rng, rng.randint(8, 16), HEX))
    if rng.random() < 0.10:  # UUID-style path segment (Notion, Figma, Drive...)
        uuid_like = "-".join(_rnd_string(rng, n) for n in (8, 4, 4, 4, 12))
        path = path.rstrip("/") + "/" + uuid_like

    parts = [p for p in ([query] + extra) if p]
    url = f"{scheme}://{host}{path}"
    if parts:
        url += "?" + "&".join(parts)
    if rng.random() < 0.05:
        url += "#section-" + str(rng.randint(1, 9))
    return url


def generate_phish(rng: random.Random) -> str:
    """Pick one of the attack grammars observed in real phishing feeds."""
    brand = rng.choice(TARGET_BRANDS)
    action = rng.choice(PHISH_ACTION_WORDS)
    bad_tld = rng.choice(sorted(SUSPICIOUS_TLDS))
    scheme = "http" if rng.random() < 0.62 else "https"
    kind = rng.choices(
        [
            "brand_subdomain", "typosquat", "ip_host", "hyphen_brand",
            "random_host", "shortener", "free_hosting", "at_trick",
            "open_redirect", "punycode", "port_host", "deep_path",
            "payload_file", "keyword_salad",
        ],
        weights=[16, 13, 11, 12, 9, 4, 8, 4, 5, 3, 3, 6, 4, 6],
    )[0]

    def q() -> str:
        keys = rng.sample(PHISH_QUERY_KEYS, k=rng.randint(1, 3))
        parts = []
        for key in keys:
            if key in ("email", "user"):
                parts.append(f"{key}={_rnd_email(rng)}")
            elif key in ("session", "token"):
                parts.append(f"{key}={_rnd_string(rng, rng.randint(16, 42))}")
            elif key in ("redirect", "url", "next", "continue", "return"):
                parts.append(f"{key}=https%3A%2F%2F{brand}.com%2Flogin")
            else:
                parts.append(f"{key}={_rnd_string(rng, 8)}")
        return "&".join(parts)

    if kind == "brand_subdomain":
        chain = rng.choice([
            f"{brand}.com", f"{brand}.com.{action}", f"{action}.{brand}",
            f"{brand}-{action}", f"{brand}.{action}.secure",
        ])
        host = f"{chain}.{_rnd_string(rng, rng.randint(5, 11), CONSONANTS + 'aeiou')}.{bad_tld}"
        url = f"{scheme}://{host}/{action}/{rng.choice(PHISH_FILES)}?{q()}"

    elif kind == "typosquat":
        core = list(brand)
        trick = rng.choice(["swap", "double", "drop", "homoglyph", "insert"])
        i = rng.randrange(1, max(len(core) - 1, 2))
        if trick == "swap" and i + 1 < len(core):
            core[i], core[i + 1] = core[i + 1], core[i]
        elif trick == "double":
            core.insert(i, core[i])
        elif trick == "drop":
            core.pop(i)
        elif trick == "insert":
            core.insert(i, rng.choice("aeiou"))
        else:
            mapping = {"o": "0", "l": "1", "i": "1", "e": "3", "a": "4", "s": "5"}
            for idx, ch in enumerate(core):
                if ch in mapping:
                    core[idx] = mapping[ch]
                    break
        tld = rng.choice(["com", "net", "org", bad_tld, "co", "info"])
        host = f"{'www.' if rng.random() < 0.4 else ''}{''.join(core)}.{tld}"
        url = f"{scheme}://{host}/{action}/{rng.choice(PHISH_FILES)}?{q()}"

    elif kind == "ip_host":
        ip = ".".join(str(rng.randint(1, 254)) for _ in range(4))
        port = rng.choice(["", "", f":{rng.choice([8080, 8000, 8888, 3000, 4433, 81])}"])
        url = f"{scheme}://{ip}{port}/{brand}/{action}/{rng.choice(PHISH_FILES)}?{q()}"

    elif kind == "hyphen_brand":
        bits = [brand, action] + rng.sample(PHISH_ACTION_WORDS, k=rng.randint(1, 2))
        host = "-".join(bits) + "." + rng.choice(["com", "net", bad_tld, "online", "site"])
        url = f"{scheme}://{host}/{rng.choice(PHISH_FILES)}?{q()}"

    elif kind == "random_host":
        host = _rnd_string(rng, rng.randint(10, 22), HEX + CONSONANTS) + "." + bad_tld
        url = f"{scheme}://{host}/{brand}/{action}?{q()}"

    elif kind == "shortener":
        host = rng.choice(sorted(SHORTENERS))
        url = f"{scheme}://{host}/{_rnd_string(rng, rng.randint(5, 9), HEX + 'ABCDEFGHJKLMNPQRSTUVWXYZ')}"

    elif kind == "free_hosting":
        hosting = rng.choice([
            "000webhostapp.com", "weebly.com", "blogspot.com", "github.io",
            "firebaseapp.com", "web.app", "repl.co", "glitch.me", "duckdns.org",
            "ngrok-free.app", "netlify.app", "pages.dev", "r2.dev", "no-ip.org",
        ])
        host = f"{brand}-{action}-{_rnd_string(rng, 4)}.{hosting}"
        url = f"{scheme}://{host}/{action}/{rng.choice(PHISH_FILES)}?{q()}"

    elif kind == "at_trick":
        real = _rnd_string(rng, rng.randint(8, 14), CONSONANTS + "aeiou") + "." + bad_tld
        url = f"{scheme}://{brand}.com%2F{action}@{real}/{rng.choice(PHISH_FILES)}"

    elif kind == "open_redirect":
        host = rng.choice(["t.co", "l.facebook.com", "out.reddit.com", f"{brand}-{action}.{bad_tld}"])
        evil = f"{brand}-{action}.{bad_tld}"
        url = (f"{scheme}://{host}/redirect?url=http%3A%2F%2F{evil}%2F{action}"
               f"%2Flogin.php%3Fsession%3D{_rnd_string(rng, 20)}")

    elif kind == "punycode":
        host = f"xn--{_rnd_string(rng, rng.randint(6, 12), CONSONANTS)}-{_rnd_string(rng, 4)}.{rng.choice(['com', 'net', bad_tld])}"
        url = f"{scheme}://{host}/{brand}/{action}?{q()}"

    elif kind == "port_host":
        host = f"{brand}{rng.randint(10, 9999)}.{bad_tld}"
        url = f"{scheme}://{host}:{rng.choice([8080, 8081, 2095, 2082, 7777])}/{action}/{rng.choice(PHISH_FILES)}"

    elif kind == "deep_path":
        host = f"{_rnd_string(rng, rng.randint(6, 12), CONSONANTS + 'aeiou')}.{bad_tld}"
        depth = rng.randint(4, 8)
        segs = [rng.choice([brand] + PHISH_ACTION_WORDS) for _ in range(depth)]
        url = f"{scheme}://{host}/" + "/".join(segs) + f"/{rng.choice(PHISH_FILES)}?{q()}"

    elif kind == "payload_file":
        host = f"{brand}-{rng.choice(PHISH_LURE_WORDS)}.{bad_tld}"
        payload = rng.choice(["invoice.pdf.exe", "document.zip", "update.apk",
                              "setup.scr", "statement.pdf.js", "photo.jpg.exe"])
        url = f"{scheme}://{host}/download/{payload}"

    else:  # keyword_salad
        words = rng.sample(PHISH_ACTION_WORDS, k=3) + [brand] + rng.sample(PHISH_LURE_WORDS, k=1)
        rng.shuffle(words)
        host = f"{words[0]}-{words[1]}.{bad_tld}"
        url = f"{scheme}://{host}/" + "/".join(words[2:]) + f"/{rng.choice(PHISH_FILES)}?{q()}"

    if rng.random() < 0.12:  # padding seen in long phishing links
        url += "&" + _rnd_string(rng, rng.randint(20, 60), HEX) + "=1"

    # Strip the query from a share of phishing URLs: plenty of real kits use a
    # short, tidy link, and the model must not rely on query noise alone.
    if rng.random() < 0.22 and "?" in url:
        url = url.split("?", 1)[0]
    return url


# --------------------------------------------------------------------------
# Hard negatives / positives - the cases that break naive detectors
# --------------------------------------------------------------------------

HARD_BENIGN = [
    "https://accounts.google.com/signin/v2/identifier?service=mail",
    "https://login.microsoftonline.com/common/oauth2/v2.0/authorize?client_id=abc123",
    "https://secure.paypal.com/myaccount/summary",
    "https://signin.aws.amazon.com/signin?redirect_uri=https%3A%2F%2Fconsole.aws.amazon.com",
    "https://appleid.apple.com/account/manage",
    "https://www.amazon.com/ap/signin?openid.return_to=https%3A%2F%2Fwww.amazon.com%2F",
    "https://github.com/login?return_to=%2Fanthropics%2Fclaude-code",
    "https://id.atlassian.com/login?continue=https%3A%2F%2Fteam.atlassian.net",
    "https://auth.services.adobe.com/en_US/index.html?callback=verify",
    "https://www.facebook.com/login/identify?ctx=recover&lwv=110",
    "https://online.hbl.com/login",
    "https://ibank.ubldigital.com/corp/AuthenticationController?FORMSGROUP_ID__=Authentication",
    "https://www.netflix.com/login?nextpage=https%3A%2F%2Fwww.netflix.com%2Fbrowse",
    "https://account.nutech.edu.pk/student/portal/login",
    "https://portal.nutech.edu.pk/account/password-reset?token=a1b2c3d4e5",
    "https://www.linkedin.com/checkpoint/lg/login-submit?session_redirect=%2Ffeed",
    "https://support.apple.com/en-us/HT204053",
    "https://bit.ly/3xampLe",
    "https://docs.google.com/document/d/1A2b3C4d5E6f7G8h9I0j/edit#heading=h.abc",
    "https://teams.live.com/meet/9381726354?p=secureJoinToken",
    "https://zoom.us/j/98273641829?pwd=aGVsbG93b3JsZDEyMw",
    "https://www.dropbox.com/scl/fi/abc123/report.pdf?rlkey=xyz&dl=0",
    "https://pay.google.com/gp/w/u/0/home/activity",
    "https://easypaisa.com.pk/account/verify-mobile",
    "https://www.ebay.com/signin?ru=https%3A%2F%2Fwww.ebay.com%2Fmys%2Fhome",
]

HARD_PHISH = [
    "https://appleid.apple.com.manage-account.verify-info.cc/signin",
    "https://www.paypa1.com/us/webapps/mpp/home",
    "https://secure-paypal.com.account-limited.support/webscr?cmd=_login-run",
    "https://microsoft-office365-login.authenticate-user.ml/common/oauth2",
    "https://netflix.payment-update.billing-center.xyz/account/verify",
    "http://www.amaz0n-security.com/ap/signin?openid.return_to=account",
    "https://steamcommunlty.com/tradeoffer/new/?partner=4829174",
    "https://instagram-verify-badge.help-center.top/accounts/login/",
    "https://hbl-online.secure-verify.tk/login/index.php",
    "https://jazzcash-bonus-claim.winner-prize.ga/claim/now.php",
    "http://easypaisa.verify-account.000webhostapp.com/login.php",
    "https://nutech-edu-pk.student-portal-login.cf/account/verify.php",
    "https://whatsapp-web-authenticate.secure-session.duckdns.org/qr/scan",
    "https://binance-withdrawal-unlock.account-security.click/auth",
    "https://metamask-wallet-recovery.seed-verify.xyz/restore/phrase",
    "http://103.21.58.117:8080/dhl/tracking/confirm-delivery.php?id=8821",
    "https://dhl-parcel-redelivery.pay-customs-fee.online/track/9281736",
    "https://outlook-owa-mailbox-full.quarantine-release.sbs/owa/auth.aspx",
    "https://chase-online-banking.verify-identity.icu/logon/index.html",
    "https://www.facebook.com-security-checkpoint.recover-id.cyou/login",
    "https://google-docs-shared-file.view-document.monster/open?id=18273",
    "https://roblox-free-robux-generator.claim-reward.lol/get",
    "http://192.168.0.1/cgi-bin/luci/admin/system/flashops?update=http://evil.tk/fw.bin",
    "https://xn--pypal-4ve.com/signin/verify",
    "https://tiktok-coins-giveaway.event-bonus.buzz/claim?user=ali123",
]


def build_dataset(
    n_benign: int = 6000,
    n_phish: int = 6000,
    seed: int = 42,
    include_hard: bool = True,
) -> List[Tuple[str, int]]:
    """Generate a de-duplicated, shuffled, labelled URL list."""
    rng = random.Random(seed)
    seen: set[str] = set()
    rows: List[Tuple[str, int]] = []

    def add(url: str, label: int) -> None:
        key = url.lower()
        if key not in seen:
            seen.add(key)
            rows.append((url, label))

    guard = 0
    while sum(1 for _, l in rows if l == 0) < n_benign and guard < n_benign * 60:
        add(generate_benign(rng), 0)
        guard += 1
    guard = 0
    while sum(1 for _, l in rows if l == 1) < n_phish and guard < n_phish * 60:
        add(generate_phish(rng), 1)
        guard += 1

    if include_hard:
        for url in HARD_BENIGN:
            add(url, 0)
        for url in HARD_PHISH:
            add(url, 1)

    rng.shuffle(rows)
    return rows


def write_csv(rows: Iterable[Tuple[str, int]], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["url", "label"])
        writer.writerows(rows)
    return path


def read_csv(path: str | Path) -> List[Tuple[str, int]]:
    """Read a user-supplied dataset: needs a `url` and a `label` column."""
    rows: List[Tuple[str, int]] = []
    with Path(path).open(newline="", encoding="utf-8", errors="replace") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"{path} has no header row")
        fields = {name.lower().strip(): name for name in reader.fieldnames}
        url_key = next((fields[k] for k in ("url", "urls", "link", "domain") if k in fields), None)
        label_key = next(
            (fields[k] for k in ("label", "class", "target", "result", "type") if k in fields),
            None,
        )
        if not url_key or not label_key:
            raise ValueError(
                f"{path} must contain a url column and a label column; got {reader.fieldnames}"
            )
        for record in reader:
            url = (record.get(url_key) or "").strip()
            raw_label = str(record.get(label_key, "")).strip().lower()
            if not url:
                continue
            if raw_label in {"1", "phish", "phishing", "bad", "malicious", "true", "yes"}:
                label = 1
            elif raw_label in {"0", "benign", "legitimate", "legit", "good", "safe", "false", "no"}:
                label = 0
            else:
                continue
            rows.append((url, label))
    if not rows:
        raise ValueError(f"no usable rows found in {path}")
    return rows


if __name__ == "__main__":  # pragma: no cover
    data = build_dataset()
    out = write_csv(data, Path(__file__).resolve().parents[1] / "data" / "urls.csv")
    print(f"wrote {len(data)} rows -> {out}")
