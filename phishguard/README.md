# PhishGuard — URL phishing detector

A working prototype that decides whether a web address is a phishing link, and
explains **why** in plain language. It reads the text of the address only: it
never opens the page, resolves DNS or sends a request, so scanning is fast,
private, and safe to run on a link you do not trust.

```
          ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
  URL ──▶ │  Layer 0     │──▶│  Layer 1     │──▶│  Layer 2     │──▶ score 0–100
          │  reputation  │   │  ML model    │   │  25 rules    │     + reasons
          │  allowlist   │   │  66 features │   │  (why)       │
          └──────────────┘   └──────────────┘   └──────────────┘
```

| | |
|---|---|
| Interfaces | Web dashboard · REST API · command line · Python library |
| Model | Gradient boosting over 66 lexical/structural features |
| Test F1 | **0.9927** (5-fold CV 0.9922 ± 0.0019) — on generated data, see [Honest limitations](#honest-limitations) |
| Scan time | ~0.2 ms feature extraction, ~1 ms end to end |
| Dependencies | scikit-learn, FastAPI; no network access at scan time |

---

## Quick start

```bash
cd phishguard
./run.sh
```

That creates a virtualenv, installs dependencies, trains the model if it is
missing, and serves the dashboard at <http://localhost:8000>.

Other entry points:

```bash
./run.sh train               # retrain and print the full evaluation
./run.sh test                # run the 30-test suite
./run.sh scan https://x.tk/login
```

Manual setup, if you prefer:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m phishguard.train
uvicorn phishguard.api:app --reload
```

---

## What the three layers do

### Layer 0 — reputation allowlist (`reputation.py`)

A real login page is word-for-word full of phishing vocabulary:
`accounts.google.com/signin`, `secure.paypal.com/myaccount`. A purely lexical
detector flags those, and false positives are what make a security tool get
switched off. So the registrable domain is checked against an allowlist of
well-known sites first, exactly as browsers do.

Only an **exact registrable-domain match** counts. `accounts.google.com` is
covered; `google.com.verify-login.tk` is not, because its registrable domain is
`verify-login.tk`. That distinction is the single most useful idea in the whole
project, and it is what the dashboard's "Who really owns this link" panel shows.

In deployment you would swap the built-in list for a live feed — the Tranco
top-1M, your organisation's domain inventory, or Google Safe Browsing. The
interface stays `check_reputation(url)`.

### Layer 1 — machine learning (`features.py`, `train.py`)

66 features are computed from the address string. Grouped roughly:

| Group | Examples |
|---|---|
| Size | `url_length`, `hostname_length`, `path_length`, `query_length` |
| Character counts | dots, hyphens, `@`, `%`, digits, specials, 16 more |
| Ratios | `digit_ratio`, `special_ratio`, `vowel_ratio`, `host_digit_ratio` |
| Structure | `subdomain_count`, `path_depth`, `query_param_count`, token stats |
| Host nature | `is_https`, `host_is_ip`, `nonstandard_port`, `has_punycode`, `host_entropy`, `suspicious_tld`, `risky_hosting`, `is_shortener` |
| Impersonation | `brand_in_subdomain`, `is_typosquat`, `brand_distance` (Levenshtein to the nearest of 90 impersonated brands), `brand_with_hyphen` |
| Trickery | `at_symbol_trick`, `embedded_url`, `redirect_param`, `hex_encoded_count`, `tld_in_path`, `risky_extension`, `random_looking_host` |

Four algorithms are trained and compared on every run (logistic regression,
decision tree, random forest, gradient boosting); the best F1 wins and is saved.
Full numbers land in `models/REPORT.md` and `models/metrics.json`.

### Layer 2 — rule engine (`heuristics.py`)

25 hand-written rules that each carry a severity, a weight and a sentence a
non-technical person can act on. They do three jobs:

1. produce the **explanation** — a score with no reasons is not actionable;
2. act as a **safety net** on URL shapes the training data never contained;
3. keep the tool working with **no model at all** (`rules-only` mode).

Final score = `0.65 × model probability + 0.35 × rule score`, then any single
*critical* finding floors the score at 72 and two floor it at 88, so a decisive
structural giveaway (an `@` trick, an IP host, a brand in the subdomain) is
never averaged away by otherwise ordinary-looking text.

| Band | Score | Meaning |
|---|---|---|
| safe | 0–29 | No strong phishing traits |
| caution | 30–54 | Some unusual traits |
| suspicious | 55–79 | Several phishing traits — do not log in |
| dangerous | 80–100 | Almost certainly phishing |

---

## Interfaces

### Web dashboard

`http://localhost:8000` — paste a link and get the dial, the verdict, the
severity-ranked findings, the URL anatomy panel and the extracted signals.
A batch tab scans up to 200 links at once and ranks them by risk.

The page keeps working if the Python service is down: `web/engine.js` is a port
of the rule engine and reputation layer, with the same rule ids and weights, so
the browser falls back to rules-only scoring rather than showing an error.

### REST API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | service + model status |
| GET | `/api/model` | metadata, metrics, top feature importances |
| POST | `/api/scan` | `{"url": "..."}` → full verdict |
| POST | `/api/scan/batch` | `{"urls": [...]}` → up to 200 verdicts + summary |
| GET | `/api/features/{url}` | raw feature vector (useful for report figures) |
| GET | `/api/rules` | the rule table |
| GET | `/docs` | interactive OpenAPI docs |

```bash
curl -X POST localhost:8000/api/scan \
     -H 'Content-Type: application/json' \
     -d '{"url": "http://paypal.com.secure-verify.tk/login"}'
```

### Command line

```bash
python -m phishguard.cli http://paypal.com.secure-verify.tk/login/update.php
python -m phishguard.cli -f links.txt --quiet
cat links.txt | python -m phishguard.cli - --json
python -m phishguard.cli --demo
```

Exit code is `2` when anything scored suspicious or worse, so it drops into a
shell pipeline or a CI check.

### Python library

```python
from phishguard import scan_url

result = scan_url("http://192.168.4.7:8080/bank/verify.php")
print(result["risk_score"], result["verdict"])
for finding in result["findings"]:
    print(finding["severity"], "-", finding["title"])
```

---

## Results

Held-out test set (25% of 12,050 URLs, stratified):

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|---|
| Logistic regression | 0.9897 | 0.9933 | 0.9861 | 0.9897 | 0.9996 |
| Decision tree | 0.9884 | 0.9900 | 0.9867 | 0.9884 | 0.9951 |
| Random forest | 0.9897 | 0.9913 | 0.9880 | 0.9897 | 0.9997 |
| **Gradient boosting** | **0.9927** | **0.9927** | **0.9927** | **0.9927** | **0.9998** |

Confusion matrix for the selected model:

| | predicted benign | predicted phishing |
|---|---|---|
| **actually benign** | 1496 | 11 |
| **actually phishing** | 11 | 1495 |

Most informative features: `sensitive_in_path`, `suspicious_tld`,
`sensitive_word_count`, `is_shortener`, `host_digit_ratio`,
`host_hyphen_count`, `is_https`.

Regenerate all of this with `./run.sh train`; it rewrites `models/REPORT.md`.

---

## Honest limitations

Read this section before quoting any number above in a report.

1. **The shipped model is trained on generated data.** `dataset.py` composes
   URLs from the structural grammars that real benign and real phishing URLs
   follow, because public phishing feeds expire within days and cannot be
   redistributed. Generated data is cleaner than reality, so 0.9927 is an
   **upper bound, not a field result**. Retrain before publishing:

   ```bash
   python -m phishguard.train --csv data/real_urls.csv   # columns: url,label
   ```

   Benign source: Tranco or Majestic top-sites list. Phishing source:
   PhishTank, OpenPhish, or the APWG feed.

2. **Shortened links cannot be judged from text.** `bit.ly/3xKd9Qa` carries no
   information either way; both real companies and attackers use shorteners.
   The scanner flags the shortener itself and says the destination is unknown.
   Resolving it properly means following the redirect, which is network work.

3. **A compromised legitimate site is invisible here.** When attackers host a
   kit on a hacked WordPress install at a normal-looking domain, the URL has no
   suspicious text at all. Catching that needs page content or a blocklist feed.

4. **The allowlist is a lookup table, not intelligence.** It covers ~200
   domains. Anything outside it is judged on text alone, so a small legitimate
   business on a `.xyz` domain will score higher than it deserves.

5. **Attackers adapt.** Lexical detectors decay as kits change shape, which is
   why the training pipeline is a one-command rerun rather than a frozen model.

---

## Project layout

```
phishguard/
├── run.sh                    setup + launch
├── requirements.txt
├── phishguard/
│   ├── features.py           66 lexical/structural features
│   ├── reputation.py         Layer 0 — domain allowlist
│   ├── heuristics.py         Layer 2 — 25 explainable rules
│   ├── dataset.py            corpus generator + real-CSV loader
│   ├── train.py              train, compare 4 models, evaluate, persist
│   ├── predict.py            Scanner — fuses the three layers
│   ├── api.py                FastAPI service
│   └── cli.py                terminal scanner
├── web/
│   ├── index.html            dashboard
│   └── engine.js             browser port of the rule engine (offline mode)
├── models/                   phishguard.joblib · metrics.json · REPORT.md
├── data/urls.csv             generated corpus
└── tests/test_phishguard.py  30 tests
```

---

## Where to take it next

- Swap the allowlist for a live Tranco feed, and add Google Safe Browsing as a
  Layer 0 blocklist.
- Expand shortened links in a sandbox, then re-scan the destination.
- Add page-content features (forms asking for passwords, cloned branding,
  favicon mismatch) for URLs that survive the lexical pass.
- Add WHOIS domain age — newly registered domains are a strong signal, and the
  feature slot is already there in spirit.
- Ship it as a browser extension: the rule engine already runs in the browser.
- Log scanned URLs with analyst feedback and retrain on real decisions.

---

Built as a prototype. It is a decision aid, not a guarantee: treat a `safe`
verdict as "no strong phishing traits found", never as "this link is safe".
