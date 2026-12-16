# PhishGuard - training report

- **Generated:** 2026-12-16T22:37:22+00:00
- **Dataset:** 12050 URLs (6025 benign / 6025 phishing)
- **Source:** built-in generator (synthetic)
- **Features per URL:** 66
- **Selected model:** `gradient_boost`

> **Caveat:** Trained on generated data - quote these numbers only alongside that caveat. Retrain with --csv on a real feed before publishing results.

## Model comparison (held-out test set)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | CV F1 (5-fold) |
|---|---|---|---|---|---|---|
| `logreg` | 0.9897 | 0.9933 | 0.9861 | 0.9897 | 0.9996 | 0.9903 ± 0.0019 |
| `tree` | 0.9884 | 0.9900 | 0.9867 | 0.9884 | 0.9951 | 0.9889 ± 0.0017 |
| `random_forest` | 0.9897 | 0.9913 | 0.9880 | 0.9897 | 0.9997 | 0.9917 ± 0.0018 |
| `gradient_boost` **(selected)** | 0.9927 | 0.9927 | 0.9927 | 0.9927 | 0.9998 | 0.9922 ± 0.0019 |

## Confusion matrix - selected model

| | predicted benign | predicted phishing |
|---|---|---|
| **actually benign** | 1496 | 11 |
| **actually phishing** | 11 | 1495 |

- False-positive rate: **0.0073** (benign links wrongly blocked)
- False-negative rate: **0.0073** (phishing links let through)

## Top 20 features by importance

| Rank | Feature | Importance |
|---|---|---|
| 1 | `sensitive_in_path` | 0.6632 |
| 2 | `suspicious_tld` | 0.1045 |
| 3 | `sensitive_word_count` | 0.0545 |
| 4 | `is_shortener` | 0.0511 |
| 5 | `host_digit_ratio` | 0.0261 |
| 6 | `host_hyphen_count` | 0.0255 |
| 7 | `is_https` | 0.0174 |
| 8 | `count_underscore` | 0.0124 |
| 9 | `path_length` | 0.0108 |
| 10 | `count_slash` | 0.0044 |
| 11 | `path_depth` | 0.0044 |
| 12 | `brand_distance` | 0.0031 |
| 13 | `host_is_ip` | 0.0020 |
| 14 | `query_length` | 0.0018 |
| 15 | `is_typosquat` | 0.0017 |
| 16 | `subdomain_count` | 0.0015 |
| 17 | `brand_in_path` | 0.0014 |
| 18 | `longest_token_length` | 0.0013 |
| 19 | `vowel_ratio` | 0.0013 |
| 20 | `hex_encoded_count` | 0.0009 |

## Sample misclassifications

| True label | Predicted | URL |
|---|---|---|
| benign | phishing | `https://urlz.fr/b82649Q` |
| benign | phishing | `https://cutt.ly/YdDaa3` |
| phishing | benign | `https://clck.ru/H05Z4N` |
| phishing | benign | `https://bit.ly/TPNcCHH` |
| benign | phishing | `https://t.co/C0NWZeYN` |
| phishing | benign | `https://x.co/AS3CP2d` |
| phishing | benign | `https://lnkd.in/LBaD6E7N` |
| phishing | benign | `https://x.co/UP5bc6eK` |
| benign | phishing | `https://soo.gd/AVVPFcB2` |
| benign | phishing | `https://portal.nutech.edu.pk/account/password-reset?token=a1b2c3d4e5` |
| benign | phishing | `https://goo.gl/BTRA7TME` |
| benign | phishing | `https://goo.gl/4GZVKFN` |
| phishing | benign | `https://v.gd/GX8fDZL` |
| phishing | benign | `https://rb.gy/15HAV3A5` |
| phishing | benign | `https://s2r.co/e0JH8WN` |
