"""Command-line interface for ats-skill-mapper."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import (
    DEFAULT_TAXONOMY,
    PortfolioArtifact,
    SkillMapper,
    default_demo_inputs,
)


def _load_portfolio(path: Path) -> tuple[PortfolioArtifact, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Portfolio JSON must be a list of artifact objects")
    return tuple(PortfolioArtifact.from_dict(item) for item in raw)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ats-skill-mapper",
        description="Map raw job postings onto controlled AI capability taxonomies and surface missing portfolio proof areas.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in Senior Applied AI Engineer mapping demo.",
    )
    parser.add_argument(
        "--taxonomy",
        action="store_true",
        help="Print the built-in controlled AI capability taxonomy as JSON.",
    )
    parser.add_argument(
        "--posting",
        type=Path,
        help="Path to a plain-text job posting file.",
    )
    parser.add_argument(
        "--posting-text",
        type=str,
        help="Inline raw job posting text.",
    )
    parser.add_argument(
        "--portfolio",
        type=Path,
        help="Path to a JSON file listing portfolio artifacts.",
    )
    parser.add_argument(
        "--role-title",
        type=str,
        default="Unspecified AI Role",
        help="Optional role title for the output report.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Emit single-line compact JSON instead of pretty-printed JSON.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    indent = None if args.compact else 2

    if args.taxonomy:
        payload = [spec.to_dict() for spec in DEFAULT_TAXONOMY]
        print(json.dumps(payload, indent=indent))
        return 0

    mapper = SkillMapper()

    if args.demo:
        role_title, posting_text, portfolio = default_demo_inputs()
        report = mapper.map_posting(posting_text, portfolio=portfolio, role_title=role_title)
        print(json.dumps(report.to_dict(), indent=indent))
        return 0

    posting_text: str | None = args.posting_text
    if args.posting is not None:
        if not args.posting.exists():
            print(f"Error: posting file not found: {args.posting}", file=sys.stderr)
            return 2
        posting_text = args.posting.read_text(encoding="utf-8")

    if not posting_text or not posting_text.strip():
        parser.error("Provide --demo, --taxonomy, --posting <file>, or --posting-text <text>.")

    portfolio: tuple[PortfolioArtifact, ...] = ()
    if args.portfolio is not None:
        if not args.portfolio.exists():
            print(f"Error: portfolio file not found: {args.portfolio}", file=sys.stderr)
            return 2
        try:
            portfolio = _load_portfolio(args.portfolio)
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            print(f"Error loading portfolio JSON: {exc}", file=sys.stderr)
            return 2

    report = mapper.map_posting(posting_text, portfolio=portfolio, role_title=args.role_title)
    print(json.dumps(report.to_dict(), indent=indent))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
