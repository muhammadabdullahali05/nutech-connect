"""Scoring pipeline: ML model + rule engine -> one explainable verdict."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .features import FEATURE_NAMES, describe_url, extract_features, normalise_url
from .heuristics import evaluate_rules
from .reputation import check_reputation

DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "phishguard.joblib"

#: How much of the final score comes from the ML model vs. the rule engine.
#: The rules keep the verdict sane on URL shapes the training set never saw.
ML_WEIGHT = 0.65
RULE_WEIGHT = 0.35

VERDICT_BANDS = [
    (80.0, "dangerous", "Dangerous - almost certainly phishing"),
    (55.0, "suspicious", "Suspicious - several phishing traits"),
    (30.0, "caution", "Caution - some unusual traits"),
    (0.0, "safe", "Looks safe - no strong phishing traits"),
]

RECOMMENDED_ACTION = {
    "dangerous": "Do not open. Do not enter any credentials. Report and delete the message.",
    "suspicious": "Do not log in through this link. Reach the service by typing its address yourself.",
    "caution": "Treat with care. Check the domain spelling before entering anything.",
    "safe": "No strong phishing indicators found, but never enter a password on a link you did not expect.",
}


def _band(score: float) -> Dict[str, str]:
    for threshold, key, label in VERDICT_BANDS:
        if score >= threshold:
            return {"verdict": key, "label": label, "action": RECOMMENDED_ACTION[key]}
    return {"verdict": "safe", "label": VERDICT_BANDS[-1][2], "action": RECOMMENDED_ACTION["safe"]}


class Scanner:
    """Loads the trained model once and scores URLs.

    Works without a model file too - it then runs on rules alone and says so
    via `model_loaded`, so the prototype is never dead on arrival.
    """

    def __init__(self, model_path: str | Path | None = None) -> None:
        self.model_path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
        self.model = None
        self.metadata: Dict[str, Any] = {}
        self.feature_importances: Dict[str, float] = {}
        self._load()

    # ---------------------------------------------------------------- load
    def _load(self) -> None:
        if not self.model_path.exists():
            return
        try:
            import joblib  # imported lazily so rules-only mode needs no deps

            bundle = joblib.load(self.model_path)
            self.model = bundle["model"]
            self.metadata = bundle.get("metadata", {})
            stored_features = bundle.get("feature_names", FEATURE_NAMES)
            if list(stored_features) != list(FEATURE_NAMES):
                # Feature set changed since training - refuse the stale model
                # instead of silently feeding it mismatched columns.
                self.model = None
                self.metadata = {"error": "feature mismatch - retrain the model"}
                return
            importances = getattr(self.model, "feature_importances_", None)
            if importances is not None:
                self.feature_importances = {
                    name: float(value) for name, value in zip(FEATURE_NAMES, importances)
                }
        except Exception as exc:  # corrupt file, version skew, missing joblib
            self.model = None
            self.metadata = {"error": f"{type(exc).__name__}: {exc}"}

    @property
    def model_loaded(self) -> bool:
        return self.model is not None

    # ---------------------------------------------------------------- scan
    def scan(self, url: str, explain: bool = True) -> Dict[str, Any]:
        started = time.perf_counter()
        raw = (url or "").strip()
        if not raw:
            return {
                "url": "",
                "error": "empty url",
                "risk_score": 0.0,
                "verdict": "safe",
                "findings": [],
            }

        features = extract_features(raw)
        rules = evaluate_rules(raw, features)
        rule_score = float(rules["score"])

        ml_probability: Optional[float] = None
        if self.model is not None:
            vector = [[features[name] for name in FEATURE_NAMES]]
            try:
                ml_probability = float(self.model.predict_proba(vector)[0][1])
            except Exception:
                ml_probability = None

        if ml_probability is None:
            risk = rule_score
            blend = "rules-only"
        else:
            risk = ML_WEIGHT * (ml_probability * 100.0) + RULE_WEIGHT * rule_score
            blend = f"ml({ML_WEIGHT:.2f}) + rules({RULE_WEIGHT:.2f})"

        # A critical structural giveaway should never be averaged away.
        if int(rules["critical_count"]) >= 1:
            risk = max(risk, 72.0)
        if int(rules["critical_count"]) >= 2:
            risk = max(risk, 88.0)

        # Layer 0: a domain on the reputation allowlist is capped low. Real
        # login pages are full of phishing vocabulary, so without this a
        # lexical model flags accounts.google.com. Only an exact registrable
        # domain match counts, so look-alike subdomains are unaffected.
        reputation = check_reputation(raw)
        if reputation["allowlisted"]:
            risk = min(risk, 12.0)
            rules["findings"].insert(
                0,
                {
                    "id": "allowlisted_domain",
                    "title": f"Known domain: {reputation['registrable_domain']}",
                    "severity": "info",
                    "weight": -40,
                    "detail": "The registrable domain is on the reputation allowlist "
                              "of well-known sites, so keyword-based warnings below "
                              "are expected for its real login pages.",
                },
            )

        risk = round(max(0.0, min(risk, 99.9)), 1)
        band = _band(risk)

        result: Dict[str, Any] = {
            "url": raw,
            "normalised_url": normalise_url(raw),
            "risk_score": risk,
            "verdict": band["verdict"],
            "verdict_label": band["label"],
            "recommended_action": band["action"],
            "confidence": round(abs(risk - 50.0) * 2.0, 1),
            "ml_probability": round(ml_probability, 4) if ml_probability is not None else None,
            "rule_score": rule_score,
            "scoring_mode": blend,
            "model_loaded": self.model_loaded,
            "reputation": reputation,
            "findings": rules["findings"],
            "finding_count": len(rules["findings"]),
            "scan_ms": round((time.perf_counter() - started) * 1000.0, 3),
        }

        if explain:
            result["url_parts"] = describe_url(raw)
            result["features"] = features
            result["top_features"] = self._top_features(features)
        return result

    def scan_many(self, urls: List[str], explain: bool = False) -> List[Dict[str, Any]]:
        return [self.scan(u, explain=explain) for u in urls]

    # ------------------------------------------------------------- helpers
    def _top_features(self, features: Dict[str, float], k: int = 8) -> List[Dict[str, Any]]:
        """Most influential *active* features for this URL.

        Importance alone is global; multiplying by whether the feature is
        actually non-zero here makes the list specific to this URL.
        """
        if not self.feature_importances:
            active = [(n, v) for n, v in features.items() if v]
            active.sort(key=lambda kv: -kv[1])
            return [{"feature": n, "value": round(v, 3), "importance": None} for n, v in active[:k]]

        scored = [
            (name, features.get(name, 0.0), self.feature_importances.get(name, 0.0))
            for name in FEATURE_NAMES
            if features.get(name, 0.0) != 0.0
        ]
        scored.sort(key=lambda row: -row[2])
        return [
            {"feature": name, "value": round(value, 3), "importance": round(importance, 4)}
            for name, value, importance in scored[:k]
        ]


# -------------------------------------------------------------------------
# Module-level convenience API (lazy singleton)
# -------------------------------------------------------------------------

_SCANNER: Optional[Scanner] = None


def get_scanner(model_path: str | Path | None = None) -> Scanner:
    global _SCANNER
    if _SCANNER is None or model_path is not None:
        _SCANNER = Scanner(model_path)
    return _SCANNER


def scan_url(url: str, explain: bool = True) -> Dict[str, Any]:
    return get_scanner().scan(url, explain=explain)


def scan_urls(urls: List[str], explain: bool = False) -> List[Dict[str, Any]]:
    return get_scanner().scan_many(urls, explain=explain)
