"""PhishGuard - an explainable URL phishing detector.

Public API:
    from phishguard import scan_url
    result = scan_url("http://paypal.secure-login.tk/verify")
"""

__version__ = "1.0.0"

from .features import FEATURE_NAMES, extract_features, feature_vector
from .heuristics import evaluate_rules
from .predict import Scanner, scan_url, scan_urls

__all__ = [
    "FEATURE_NAMES",
    "extract_features",
    "feature_vector",
    "evaluate_rules",
    "Scanner",
    "scan_url",
    "scan_urls",
    "__version__",
]
