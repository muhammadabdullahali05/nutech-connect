"""Test suite:  python -m pytest -q   (from the phishguard/ folder)"""

import pytest

from phishguard.dataset import HARD_BENIGN, HARD_PHISH, build_dataset, generate_phish
from phishguard.features import FEATURE_NAMES, extract_features, feature_vector, split_host
from phishguard.heuristics import RULES, evaluate_rules
from phishguard.predict import Scanner
from phishguard.reputation import is_allowlisted

scanner = Scanner()


# ---------------------------------------------------------------- features
def test_vector_matches_declared_feature_order():
    values = extract_features("https://example.com/a?b=1")
    assert list(values.keys()) == FEATURE_NAMES
    assert len(feature_vector("https://example.com")) == len(FEATURE_NAMES)


@pytest.mark.parametrize("bad", ["", "   ", "not a url", "http://", "ht!tp://x", "://///",
                                 "https://" + "a" * 3000, "javascript:alert(1)"])
def test_malformed_input_never_raises(bad):
    values = extract_features(bad)
    assert len(values) == len(FEATURE_NAMES)
    assert all(isinstance(v, float) for v in values.values())


@pytest.mark.parametrize("host,expected", [
    ("www.google.com", "google.com"),
    ("a.b.c.example.co.uk", "example.co.uk"),
    ("portal.nutech.edu.pk", "nutech.edu.pk"),
    ("paypal.com.secure-verify.tk", "secure-verify.tk"),   # the whole point
    ("example.com", "example.com"),
    ("localhost", "localhost"),
])
def test_registrable_domain_handles_multi_part_suffixes(host, expected):
    assert split_host(host)["registrable"] == expected


def test_individual_signals_are_detected():
    assert extract_features("http://192.168.1.1/login")["host_is_ip"] == 1
    assert extract_features("http://good.com@evil.tk/x")["at_symbol_trick"] == 1
    assert extract_features("https://xn--pypal-4ve.com")["has_punycode"] == 1
    assert extract_features("http://a.tk/setup.exe")["risky_extension"] == 1
    assert extract_features("https://site.com/go?redirect=http://x.tk")["redirect_param"] == 1
    assert extract_features("https://paypa1.com")["is_typosquat"] == 1
    assert extract_features("https://example.com")["is_typosquat"] == 0
    assert extract_features("https://a.com:8080/x")["nonstandard_port"] == 1
    assert extract_features("https://a.com/x")["nonstandard_port"] == 0


def test_scheme_is_added_when_missing():
    assert extract_features("example.com/path")["hostname_length"] == len("example.com")


# ---------------------------------------------------------------- rules
def test_every_rule_has_a_unique_id_and_runs_on_any_url():
    ids = [rule.id for rule in RULES]
    assert len(ids) == len(set(ids))
    for url in ["", "https://x.com", "http://1.2.3.4:99/a@b//c%20d.exe?u=http://y.tk"]:
        evaluate_rules(url)   # must not raise


def test_rule_score_is_bounded():
    for url in HARD_BENIGN + HARD_PHISH:
        score = evaluate_rules(url)["score"]
        assert 0.0 <= score <= 99.0


def test_obvious_phishing_fires_a_critical_rule():
    result = evaluate_rules("http://paypal.com.secure-login.tk/verify")
    assert result["critical_count"] >= 1


# ---------------------------------------------------------------- reputation
def test_allowlist_matches_registrable_domain_only():
    assert is_allowlisted("https://accounts.google.com/signin")
    assert is_allowlisted("https://nutech.edu.pk/admissions")
    assert not is_allowlisted("https://google.com.verify-login.tk/signin")
    assert not is_allowlisted("https://nutech-edu-pk.login.cf/")


# ---------------------------------------------------------------- scanner
def test_scan_result_has_the_documented_shape():
    result = scanner.scan("https://example.com")
    for key in ("url", "risk_score", "verdict", "verdict_label", "recommended_action",
                "findings", "rule_score", "scoring_mode", "url_parts", "features"):
        assert key in result
    assert 0.0 <= result["risk_score"] <= 100.0
    assert result["verdict"] in {"safe", "caution", "suspicious", "dangerous"}


def test_known_phishing_urls_are_flagged():
    missed = [u for u in HARD_PHISH if scanner.scan(u, explain=False)["risk_score"] < 55]
    assert not missed, f"phishing URLs scored below 55: {missed}"


def test_known_benign_urls_are_not_flagged():
    flagged = [u for u in HARD_BENIGN if scanner.scan(u, explain=False)["risk_score"] >= 55]
    assert not flagged, f"benign URLs scored 55 or above: {flagged}"


def test_phishing_scores_higher_than_its_benign_counterpart():
    pairs = [
        ("https://accounts.google.com/signin", "http://accounts.google.com.verify.tk/signin"),
        ("https://www.paypal.com/signin", "http://paypa1-secure.tk/signin"),
        ("https://nutech.edu.pk/portal", "http://nutech-edu-pk.portal-login.ml/verify.php"),
    ]
    for benign, phish in pairs:
        assert scanner.scan(phish, explain=False)["risk_score"] > \
               scanner.scan(benign, explain=False)["risk_score"]


def test_batch_scan_returns_one_result_per_url():
    urls = ["https://a.com", "http://b.tk/login", "nope"]
    assert len(scanner.scan_many(urls)) == len(urls)


def test_empty_url_is_reported_not_raised():
    assert scanner.scan("")["error"] == "empty url"


# ---------------------------------------------------------------- dataset
def test_dataset_is_balanced_labelled_and_unique():
    rows = build_dataset(n_benign=250, n_phish=250, seed=7, include_hard=False)
    urls = [u for u, _ in rows]
    assert len(urls) == len(set(u.lower() for u in urls))
    assert {label for _, label in rows} == {0, 1}
    assert abs(sum(l for _, l in rows) - len(rows) / 2) < len(rows) * 0.05


def test_dataset_is_deterministic_for_a_seed():
    assert build_dataset(60, 60, seed=11) == build_dataset(60, 60, seed=11)


def test_generated_phishing_urls_parse():
    import random
    rng = random.Random(3)
    for _ in range(300):
        assert len(extract_features(generate_phish(rng))) == len(FEATURE_NAMES)
