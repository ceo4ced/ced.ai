#!/usr/bin/env python3
"""
OSINT Business Agent
====================
Gathers publicly available information about a business contact and
produces a structured Markdown report.

Requirements:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...

Usage:
    python main.py --name "Elon Musk" --company "Tesla"
    python main.py --name "Sam Altman" --output report.md
    python main.py --name "Satya Nadella" --linkedin "https://linkedin.com/in/satyanadella"
    python main.py --name "Linus Torvalds" --email "torvalds@linux-foundation.org"
"""

import argparse
import os
import sys
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="osint",
        description="OSINT Business Agent — research publicly available info on a person.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    parser.add_argument(
        "--name", "-n",
        required=True,
        metavar="NAME",
        help="Full name of the person to research (required).",
    )
    parser.add_argument(
        "--company", "-c",
        metavar="COMPANY",
        help="Known current or recent company (helps narrow search).",
    )
    parser.add_argument(
        "--linkedin", "-l",
        metavar="URL",
        help="LinkedIn profile URL (e.g., https://linkedin.com/in/username).",
    )
    parser.add_argument(
        "--email", "-e",
        metavar="EMAIL",
        help="Business email address (used to infer domain / company).",
    )
    parser.add_argument(
        "--output", "-o",
        metavar="FILE",
        help="Write the report to this file instead of stdout (e.g., report.md).",
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="Suppress progress output (stderr).",
    )

    return parser


def validate_env():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "Error: ANTHROPIC_API_KEY environment variable is not set.\n"
            "Get your key at https://console.anthropic.com and run:\n"
            "  export ANTHROPIC_API_KEY=sk-ant-...",
            file=sys.stderr,
        )
        sys.exit(1)


def main():
    parser = build_parser()
    args = parser.parse_args()

    validate_env()

    # Build target dict — only include provided fields
    target = {"name": args.name}
    if args.company:
        target["company"] = args.company
    if args.linkedin:
        target["linkedin_url"] = args.linkedin
    if args.email:
        target["email"] = args.email

    verbose = not args.quiet

    if verbose:
        print("[osint] Starting research. This typically takes 1-3 minutes.", file=sys.stderr)
        if target.get("company"):
            print(f"[osint] Company hint: {target['company']}", file=sys.stderr)

    # Lazy import so startup is fast
    from agent import run_osint_agent

    try:
        report = run_osint_agent(target, verbose=verbose)
    except KeyboardInterrupt:
        print("\n[osint] Interrupted.", file=sys.stderr)
        sys.exit(130)
    except Exception as exc:
        print(f"[osint] Fatal error: {exc}", file=sys.stderr)
        sys.exit(1)

    if args.output:
        out_path = Path(args.output)
        out_path.write_text(report, encoding="utf-8")
        if verbose:
            print(f"\n[osint] Report saved to: {out_path.resolve()}", file=sys.stderr)
    else:
        print(report)


if __name__ == "__main__":
    main()
