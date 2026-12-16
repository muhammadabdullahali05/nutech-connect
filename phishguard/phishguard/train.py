"""Train and evaluate the URL classifier.

    python -m phishguard.train                       # generated dataset
    python -m phishguard.train --csv data/real.csv   # your own url,label CSV
    python -m phishguard.train --model logreg        # force one algorithm

Outputs
    models/phishguard.joblib   trained pipeline + metadata
    models/metrics.json        every metric, machine-readable
    models/REPORT.md           the same numbers, ready to paste into a report
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from .dataset import build_dataset, read_csv, write_csv
from .features import FEATURE_NAMES, extract_features

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models"
DATA_DIR = ROOT / "data"


# --------------------------------------------------------------------------
def vectorise(rows: List[Tuple[str, int]]) -> Tuple[np.ndarray, np.ndarray, List[str]]:
    urls = [url for url, _ in rows]
    labels = np.array([label for _, label in rows], dtype=int)
    matrix = np.array(
        [[features[name] for name in FEATURE_NAMES]
         for features in (extract_features(u) for u in urls)],
        dtype=float,
    )
    return matrix, labels, urls


def build_models(seed: int) -> Dict[str, object]:
    from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.tree import DecisionTreeClassifier

    return {
        "logreg": Pipeline([
            ("scale", StandardScaler()),
            ("clf", LogisticRegression(max_iter=2000, random_state=seed)),
        ]),
        "tree": DecisionTreeClassifier(
            max_depth=12, min_samples_leaf=4, random_state=seed, class_weight="balanced"
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=350, max_depth=22, min_samples_leaf=2, n_jobs=-1,
            random_state=seed, class_weight="balanced_subsample",
        ),
        "gradient_boost": GradientBoostingClassifier(
            n_estimators=250, learning_rate=0.08, max_depth=4, random_state=seed
        ),
    }


def evaluate(model, X_test, y_test) -> Dict[str, float]:
    from sklearn.metrics import (
        accuracy_score, confusion_matrix, f1_score, precision_score,
        recall_score, roc_auc_score,
    )

    predictions = model.predict(X_test)
    try:
        probabilities = model.predict_proba(X_test)[:, 1]
        auc = float(roc_auc_score(y_test, probabilities))
    except Exception:
        auc = float("nan")

    tn, fp, fn, tp = confusion_matrix(y_test, predictions, labels=[0, 1]).ravel()
    return {
        "accuracy": float(accuracy_score(y_test, predictions)),
        "precision": float(precision_score(y_test, predictions, zero_division=0)),
        "recall": float(recall_score(y_test, predictions, zero_division=0)),
        "f1": float(f1_score(y_test, predictions, zero_division=0)),
        "roc_auc": auc,
        "true_negatives": int(tn), "false_positives": int(fp),
        "false_negatives": int(fn), "true_positives": int(tp),
        "false_positive_rate": float(fp / max(fp + tn, 1)),
        "false_negative_rate": float(fn / max(fn + tp, 1)),
    }


# --------------------------------------------------------------------------
def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train the PhishGuard URL classifier")
    parser.add_argument("--csv", help="CSV with url,label columns (real-world data)")
    parser.add_argument("--benign", type=int, default=6000, help="generated benign rows")
    parser.add_argument("--phish", type=int, default=6000, help="generated phishing rows")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--test-size", type=float, default=0.25)
    parser.add_argument("--model", choices=["logreg", "tree", "random_forest",
                                            "gradient_boost", "all"], default="all")
    parser.add_argument("--no-cv", action="store_true", help="skip cross-validation")
    parser.add_argument("--out", default=str(MODEL_DIR / "phishguard.joblib"))
    args = parser.parse_args(argv)

    import joblib
    from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

    # ---- data ------------------------------------------------------------
    if args.csv:
        rows = read_csv(args.csv)
        source = f"user CSV: {args.csv}"
    else:
        rows = build_dataset(args.benign, args.phish, seed=args.seed)
        write_csv(rows, DATA_DIR / "urls.csv")
        source = "built-in generator (synthetic)"

    n_phish = sum(label for _, label in rows)
    print(f"dataset      : {len(rows)} urls  ({len(rows) - n_phish} benign / {n_phish} phishing)")
    print(f"source       : {source}")

    t0 = time.perf_counter()
    X, y, urls = vectorise(rows)
    print(f"features     : {X.shape[1]} per url, extracted in {time.perf_counter() - t0:.2f}s "
          f"({1000 * (time.perf_counter() - t0) / len(rows):.3f} ms/url)")

    X_train, X_test, y_train, y_test, urls_train, urls_test = train_test_split(
        X, y, urls, test_size=args.test_size, random_state=args.seed, stratify=y
    )
    print(f"split        : {len(X_train)} train / {len(X_test)} test\n")

    # ---- train -------------------------------------------------------------
    candidates = build_models(args.seed)
    if args.model != "all":
        candidates = {args.model: candidates[args.model]}

    results: Dict[str, Dict[str, float]] = {}
    fitted: Dict[str, object] = {}
    for name, model in candidates.items():
        start = time.perf_counter()
        model.fit(X_train, y_train)
        train_seconds = time.perf_counter() - start
        metrics = evaluate(model, X_test, y_test)
        metrics["train_seconds"] = round(train_seconds, 2)

        if not args.no_cv:
            cv = cross_val_score(
                model, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=args.seed),
                scoring="f1", n_jobs=-1,
            )
            metrics["cv_f1_mean"] = float(cv.mean())
            metrics["cv_f1_std"] = float(cv.std())

        results[name] = metrics
        fitted[name] = model
        print(f"{name:<16} acc={metrics['accuracy']:.4f}  prec={metrics['precision']:.4f}  "
              f"rec={metrics['recall']:.4f}  f1={metrics['f1']:.4f}  auc={metrics['roc_auc']:.4f}"
              + (f"  cv_f1={metrics['cv_f1_mean']:.4f}+/-{metrics['cv_f1_std']:.4f}"
                 if "cv_f1_mean" in metrics else ""))

    best_name = max(results, key=lambda n: (results[n]["f1"], results[n]["roc_auc"]))
    best_model = fitted[best_name]
    best = results[best_name]
    print(f"\nbest model   : {best_name}")

    # ---- feature importance ------------------------------------------------
    importances: List[Tuple[str, float]] = []
    raw_importances = getattr(best_model, "feature_importances_", None)
    if raw_importances is None and hasattr(best_model, "named_steps"):
        clf = best_model.named_steps.get("clf")
        if clf is not None and hasattr(clf, "coef_"):
            raw_importances = np.abs(clf.coef_[0])
    if raw_importances is not None:
        importances = sorted(
            zip(FEATURE_NAMES, (float(v) for v in raw_importances)),
            key=lambda kv: -kv[1],
        )
        print("\ntop features :")
        for name, value in importances[:15]:
            bar = "#" * max(1, int(value / max(importances[0][1], 1e-9) * 28))
            print(f"  {name:<24} {value:.4f} {bar}")

    # ---- misclassified examples -------------------------------------------
    predictions = best_model.predict(X_test)
    mistakes = [
        {"url": urls_test[i], "true": int(y_test[i]), "predicted": int(predictions[i])}
        for i in range(len(y_test)) if predictions[i] != y_test[i]
    ]
    if mistakes:
        print(f"\nmisclassified: {len(mistakes)} of {len(y_test)}")
        for item in mistakes[:8]:
            kind = "FALSE POSITIVE" if item["true"] == 0 else "FALSE NEGATIVE"
            print(f"  [{kind}] {item['url'][:92]}")

    # ---- persist -----------------------------------------------------------
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "model_name": best_name,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset_source": source,
        "dataset_size": len(rows),
        "benign_count": len(rows) - int(n_phish),
        "phish_count": int(n_phish),
        "test_size": args.test_size,
        "seed": args.seed,
        "feature_count": len(FEATURE_NAMES),
        "metrics": best,
        "all_models": results,
        "python": platform.python_version(),
        "synthetic_warning": None if args.csv else (
            "Trained on generated data - quote these numbers only alongside that caveat. "
            "Retrain with --csv on a real feed before publishing results."
        ),
    }
    joblib.dump(
        {"model": best_model, "feature_names": FEATURE_NAMES, "metadata": metadata},
        out_path,
        compress=3,
    )
    size_kb = out_path.stat().st_size / 1024
    print(f"\nsaved model  : {out_path}  ({size_kb:.0f} KB)")

    (MODEL_DIR / "metrics.json").write_text(
        json.dumps(
            {"metadata": metadata, "feature_importances": dict(importances[:40]),
             "misclassified_sample": mistakes[:25]},
            indent=2,
        ),
        encoding="utf-8",
    )
    _write_report(metadata, results, importances, mistakes)
    print(f"saved metrics: {MODEL_DIR / 'metrics.json'}")
    print(f"saved report : {MODEL_DIR / 'REPORT.md'}")
    return 0


def _write_report(metadata, results, importances, mistakes) -> None:
    best = metadata["metrics"]
    lines = [
        "# PhishGuard - training report", "",
        f"- **Generated:** {metadata['trained_at']}",
        f"- **Dataset:** {metadata['dataset_size']} URLs "
        f"({metadata['benign_count']} benign / {metadata['phish_count']} phishing)",
        f"- **Source:** {metadata['dataset_source']}",
        f"- **Features per URL:** {metadata['feature_count']}",
        f"- **Selected model:** `{metadata['model_name']}`", "",
    ]
    if metadata.get("synthetic_warning"):
        lines += [f"> **Caveat:** {metadata['synthetic_warning']}", ""]

    lines += [
        "## Model comparison (held-out test set)", "",
        "| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | CV F1 (5-fold) |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, m in results.items():
        cv = (f"{m['cv_f1_mean']:.4f} ± {m['cv_f1_std']:.4f}" if "cv_f1_mean" in m else "—")
        star = " **(selected)**" if name == metadata["model_name"] else ""
        lines.append(
            f"| `{name}`{star} | {m['accuracy']:.4f} | {m['precision']:.4f} | "
            f"{m['recall']:.4f} | {m['f1']:.4f} | {m['roc_auc']:.4f} | {cv} |"
        )

    lines += [
        "", "## Confusion matrix - selected model", "",
        "| | predicted benign | predicted phishing |",
        "|---|---|---|",
        f"| **actually benign** | {best['true_negatives']} | {best['false_positives']} |",
        f"| **actually phishing** | {best['false_negatives']} | {best['true_positives']} |",
        "",
        f"- False-positive rate: **{best['false_positive_rate']:.4f}** "
        "(benign links wrongly blocked)",
        f"- False-negative rate: **{best['false_negative_rate']:.4f}** "
        "(phishing links let through)",
        "",
    ]
    if importances:
        lines += ["## Top 20 features by importance", "", "| Rank | Feature | Importance |",
                  "|---|---|---|"]
        for i, (name, value) in enumerate(importances[:20], 1):
            lines.append(f"| {i} | `{name}` | {value:.4f} |")
        lines.append("")
    if mistakes:
        lines += ["## Sample misclassifications", "", "| True label | Predicted | URL |", "|---|---|---|"]
        for item in mistakes[:15]:
            true = "phishing" if item["true"] else "benign"
            pred = "phishing" if item["predicted"] else "benign"
            lines.append(f"| {true} | {pred} | `{item['url'][:100]}` |")
        lines.append("")
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    (MODEL_DIR / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
