"""Layer 0: domain reputation allowlist.

Lexical detectors have one systematic weakness: a *real* login page is
word-for-word full of phishing vocabulary ("accounts.google.com/signin",
"secure.paypal.com/myaccount"). Production systems solve this the same way
browsers do - with a reputation lookup in front of the classifier.

This is a lookup table, not a classifier: it only matches the exact
registrable domain, so `accounts.google.com` is covered while
`google.com.verify-login.tk` is not (its registrable domain is
`verify-login.tk`).

In a deployment you would swap `KNOWN_GOOD_DOMAINS` for a live feed - the
Tranco top-1M list, your corporate domain inventory, or the Google Safe
Browsing / VirusTotal APIs. The interface stays the same.
"""

from __future__ import annotations

from typing import Dict

from .features import normalise_url, split_host
from urllib.parse import urlparse

#: Curated allowlist of registrable domains (stand-in for a top-sites feed).
KNOWN_GOOD_DOMAINS = {
    # search / social / media
    "google.com", "google.co.uk", "google.com.pk", "youtube.com", "gmail.com",
    "facebook.com", "instagram.com", "whatsapp.com", "threads.net", "meta.com",
    "twitter.com", "x.com", "linkedin.com", "reddit.com", "pinterest.com",
    "tiktok.com", "snapchat.com", "tumblr.com", "quora.com", "medium.com",
    "wikipedia.org", "wikimedia.org", "archive.org",
    # big tech / cloud
    "microsoft.com", "microsoftonline.com", "office.com", "office365.com",
    "live.com", "outlook.com", "msn.com", "bing.com", "windows.com",
    "sharepoint.com", "azure.com", "apple.com", "icloud.com", "amazon.com",
    "amazonaws.com", "aws.amazon.com", "google.cloud", "cloud.google.com",
    "cloudflare.com", "digitalocean.com", "oracle.com", "ibm.com", "sap.com",
    "salesforce.com", "adobe.com", "atlassian.com", "slack.com", "zoom.us",
    "notion.so", "dropbox.com", "box.com", "figma.com", "canva.com",
    # dev
    "github.com", "gitlab.com", "bitbucket.org", "stackoverflow.com",
    "stackexchange.com", "npmjs.com", "pypi.org", "python.org", "nodejs.org",
    "docker.com", "kubernetes.io", "mozilla.org", "apache.org", "debian.org",
    "ubuntu.com", "redhat.com", "jetbrains.com", "visualstudio.com",
    "huggingface.co", "kaggle.com", "anthropic.com", "openai.com",
    "tensorflow.org", "pytorch.org", "scikit-learn.org", "numpy.org",
    # commerce / finance
    "paypal.com", "stripe.com", "visa.com", "mastercard.com", "wise.com",
    "ebay.com", "etsy.com", "shopify.com", "walmart.com", "target.com",
    "alibaba.com", "aliexpress.com", "daraz.pk", "olx.com.pk", "foodpanda.pk",
    "hbl.com", "ubldigital.com", "meezanbank.com", "bankalfalah.com",
    "alliedbank.com.pk", "mcb.com.pk", "jazzcash.com.pk", "easypaisa.com.pk",
    "sadapay.pk", "nayapay.com", "statebank.org.pk", "sbp.org.pk",
    "chase.com", "wellsfargo.com", "citi.com", "hsbc.com", "barclays.co.uk",
    # travel / services
    "booking.com", "airbnb.com", "expedia.com", "tripadvisor.com", "uber.com",
    "careem.com", "bykea.com", "pia.com.pk", "emirates.com", "qatarairways.com",
    "dhl.com", "fedex.com", "ups.com", "usps.com", "tcsexpress.com",
    # entertainment
    "netflix.com", "spotify.com", "soundcloud.com", "twitch.tv", "hulu.com",
    "disneyplus.com", "primevideo.com", "steampowered.com", "epicgames.com",
    "roblox.com", "discord.com", "telegram.org", "signal.org", "imdb.com",
    # news
    "bbc.co.uk", "bbc.com", "cnn.com", "nytimes.com", "theguardian.com",
    "reuters.com", "apnews.com", "aljazeera.com", "dawn.com", "geo.tv",
    "tribune.com.pk", "thenews.com.pk", "arynews.tv", "bloomberg.com",
    # education / government / science
    "nutech.edu.pk", "nust.edu.pk", "comsats.edu.pk", "lums.edu.pk",
    "uet.edu.pk", "pieas.edu.pk", "qau.edu.pk", "iiu.edu.pk", "bahria.edu.pk",
    "hec.gov.pk", "fbr.gov.pk", "nadra.gov.pk", "pakistan.gov.pk",
    "mit.edu", "stanford.edu", "harvard.edu", "berkeley.edu", "ox.ac.uk",
    "cam.ac.uk", "coursera.org", "edx.org", "khanacademy.org", "udemy.com",
    "w3schools.com", "geeksforgeeks.org", "freecodecamp.org",
    "nature.com", "science.org", "sciencedirect.com", "springer.com",
    "ieee.org", "acm.org", "arxiv.org", "researchgate.net", "pubmed.gov",
    "nih.gov", "cdc.gov", "who.int", "un.org", "worldbank.org", "nasa.gov",
    "mayoclinic.org", "webmd.com", "healthline.com", "britannica.com",
    # misc utility
    "letsencrypt.org", "godaddy.com", "namecheap.com", "wordpress.org",
    "wix.com", "squarespace.com", "indeed.com", "glassdoor.com", "rozee.pk",
    "upwork.com", "fiverr.com", "zameen.com", "pakwheels.com", "weather.com",
    "timeanddate.com", "speedtest.net", "cricbuzz.com", "espncricinfo.com",
}


def check_reputation(url: str) -> Dict[str, object]:
    """Look the URL's registrable domain up in the allowlist."""
    parsed = urlparse(normalise_url(url))
    host = (parsed.hostname or "").lower()
    registrable = split_host(host)["registrable"]
    allowlisted = registrable in KNOWN_GOOD_DOMAINS
    return {
        "hostname": host,
        "registrable_domain": registrable,
        "allowlisted": allowlisted,
        "source": "builtin-allowlist" if allowlisted else None,
        "list_size": len(KNOWN_GOOD_DOMAINS),
    }


def is_allowlisted(url: str) -> bool:
    return bool(check_reputation(url)["allowlisted"])
