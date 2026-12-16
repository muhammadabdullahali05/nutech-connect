"""Command-line scanner.

    python -m phishguard.cli https://example.com
    python -m phishguard.cli -f urls.txt --json
    cat urls.txt | python -m phishguard.cli -
    python -m phishguard.cli --demo
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

from .dataset import HARD_BENIGN, HARD_PHISH
from .predict import Scanner

COLOURS = {
    "dangerous": "\033[97;41m", "suspicious": "\033[30;43m",
    "caution": "\033[30;46m", "safe": "\033[97;42m",
}
SEVERITY_COLOUR = {
    "critical": "\033[91m", "high": "\033[93m", "medium": "\033[96m",
    "low": "\033[94m", "info": "\033[92m",
}
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"


def _bar(score: float, width: int = 34) -> str:
    filled = int(round(score / 100 * width))
    return "█" * filled + "·" * (width - filled)


def print_result(result: dict, colour: bool = True, verbose: bool = True) -> None:
    verdict = result["verdict"]
    tag = f" {verdict.upper()} "
    if colour:
        tag = f"{COLOURS.get(verdict, '')}{BOLD}{tag}{RESET}"

    print(f"\n{BOLD if colour else ''}{result['url']}{RESET if colour else ''}")
    print(f"  {tag}  risk {result['risk_score']:.1f}/100  [{_bar(result['risk_score'])}]")
    print(f"  {result['verdict_label']}")
    if result.get("ml_probability") is not None:
        print(f"  {DIM if colour else ''}model p(phishing)={result['ml_probability']:.3f}"
              f"   rules={result['rule_score']:.1f}"
              f"   mode={result['scoring_mode']}"
              f"   {result['scan_ms']:.2f} ms{RESET if colour else ''}")
    else:
        print(f"  {DIM if colour else ''}rules-only (no trained model found)"
              f"   {result['scan_ms']:.2f} ms{RESET if colour else ''}")

    if verbose and result.get("findings"):
        print(f"\n  {BOLD if colour else ''}Why:{RESET if colour else ''}")
        for finding in result["findings"]:
            mark = SEVERITY_COLOUR.get(finding["severity"], "") if colour else ""
            end = RESET if colour else ""
            print(f"    {mark}[{finding['severity']:^8}]{end} {finding['title']}")
            print(f"               {DIM if colour else ''}{finding['detail']}{RESET if colour else ''}")
    print(f"\n  → {result['recommended_action']}")


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="phishguard", description="Scan URLs for phishing indicators"
    )
    parser.add_argument("urls", nargs="*", help="URLs to scan ('-' reads stdin)")
    parser.add_argument("-f", "--file", help="file with one URL per line")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--quiet", action="store_true", help="one line per URL")
    parser.add_argument("--no-colour", action="store_true")
    parser.add_argument("--demo", action="store_true", help="scan the built-in examples")
    parser.add_argument("--model", help="path to a .joblib model")
    args = parser.parse_args(argv)

    urls: List[str] = []
    if args.demo:
        urls = list(HARD_BENIGN[:6]) + list(HARD_PHISH[:6])
    for item in args.urls:
        if item == "-":
            urls.extend(line.strip() for line in sys.stdin if line.strip())
        else:
            urls.append(item)
    if args.file:
        urls.extend(
            line.strip()
            for line in Path(args.file).read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        )

    if not urls:
        parser.print_help()
        return 1

    scanner = Scanner(args.model)
    results = scanner.scan_many(urls, explain=not args.quiet)

    if args.json:
        print(json.dumps(results, indent=2))
        return 0

    colour = not args.no_colour and sys.stdout.isatty()
    if args.quiet:
        for result in results:
            print(f"{result['risk_score']:5.1f}  {result['verdict']:<10}  {result['url']}")
    else:
        if not scanner.model_loaded:
            print("note: no trained model found - running on rules only. "
                  "Train one with:  python -m phishguard.train")
        for result in results:
            print_result(result, colour=colour)
        worst = max(results, key=lambda r: r["risk_score"])
        print(f"\n{len(results)} URL(s) scanned. Highest risk: "
              f"{worst['risk_score']:.1f} ({worst['verdict']}).")

    return 2 if any(r["verdict"] in ("dangerous", "suspicious") for r in results) else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
