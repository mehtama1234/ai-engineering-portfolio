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
from .extensions import (
    CompanyRoleSpec,
    OwnedPackage,
    build_company_comparison_matrix,
    default_company_comparison_demo,
    diff_owned_packages_against_posting,
    generate_four_week_plan,
    run_benchmark,
)


def _load_portfolio(path: Path) -> tuple[PortfolioArtifact, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Portfolio JSON must be a list of artifact objects")
    return tuple(PortfolioArtifact.from_dict(item) for item in raw)


def _load_owned_packages(spec: str) -> tuple[OwnedPackage | str, ...]:
    candidate_path = Path(spec)
    if candidate_path.exists() and candidate_path.is_file():
        raw = json.loads(candidate_path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("Owned packages JSON must be a list of strings or package objects")
        parsed: list[OwnedPackage | str] = []
        for item in raw:
            if isinstance(item, str):
                parsed.append(item)
            elif isinstance(item, dict):
                parsed.append(OwnedPackage.from_dict(item))
            else:
                raise ValueError("Owned packages JSON entries must be strings or objects")
        return tuple(parsed)
    return tuple(part.strip() for part in spec.split(",") if part.strip())


def _load_company_roles(path: Path) -> tuple[CompanyRoleSpec, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Company roles JSON must be a list of company role objects")
    return tuple(CompanyRoleSpec.from_dict(item) for item in raw)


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
        "--bench",
        action="store_true",
        help="Run a deterministic scale/stress benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-postings",
        type=int,
        default=16,
        help="Number of synthetic postings for --bench (default: 16).",
    )
    parser.add_argument(
        "--bench-packages",
        type=int,
        default=10,
        help="Number of synthetic owned packages for --bench (default: 10).",
    )
    parser.add_argument(
        "--bench-companies",
        type=int,
        default=6,
        help="Number of companies in the comparison matrix for --bench (default: 6).",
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
        "--owned-packages",
        type=str,
        help="Comma-separated owned package slugs or path to a JSON file of owned packages.",
    )
    parser.add_argument(
        "--study-plan",
        action="store_true",
        help="Generate a ranked 4-week study & build plan JSON for the target role.",
    )
    parser.add_argument(
        "--hours-per-week",
        type=float,
        default=12.0,
        help="Weekly study & build hour budget for --study-plan (default: 12.0).",
    )
    parser.add_argument(
        "--compare-companies",
        type=str,
        help="Path to a company-roles JSON file, or 'demo' for a built-in 3-company comparison matrix.",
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

    if args.bench:
        try:
            receipt = run_benchmark(
                num_postings=args.bench_postings,
                num_packages=args.bench_packages,
                num_companies=args.bench_companies,
            )
        except ValueError as exc:
            print(f"Error running benchmark: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(receipt, indent=indent))
        return 0

    if args.taxonomy:
        payload = [spec.to_dict() for spec in DEFAULT_TAXONOMY]
        print(json.dumps(payload, indent=indent))
        return 0

    mapper = SkillMapper()

    owned_packages: tuple[OwnedPackage | str, ...] = ()
    if args.owned_packages is not None:
        try:
            owned_packages = _load_owned_packages(args.owned_packages)
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            print(f"Error loading owned packages: {exc}", file=sys.stderr)
            return 2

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

    if args.compare_companies is not None:
        if args.compare_companies.strip().lower() == "demo":
            companies, demo_packages = default_company_comparison_demo()
            active_packages = owned_packages if args.owned_packages is not None else demo_packages
        else:
            comp_path = Path(args.compare_companies)
            if not comp_path.exists():
                print(f"Error: company roles file not found: {comp_path}", file=sys.stderr)
                return 2
            try:
                companies = _load_company_roles(comp_path)
            except (ValueError, KeyError, json.JSONDecodeError) as exc:
                print(f"Error loading company roles JSON: {exc}", file=sys.stderr)
                return 2
            active_packages = owned_packages

        matrix = build_company_comparison_matrix(
            companies,
            owned_packages=active_packages,
            portfolio=portfolio,
            mapper=mapper,
        )
        print(json.dumps(matrix.to_dict(), indent=indent))
        return 0

    if args.demo:
        role_title, posting_text, demo_portfolio = default_demo_inputs()
        if args.owned_packages is not None:
            diff_report = diff_owned_packages_against_posting(
                posting_text,
                owned_packages=owned_packages,
                role_title=role_title,
                mapper=mapper,
            )
            if args.study_plan:
                plan = generate_four_week_plan(diff_report, hours_per_week=args.hours_per_week)
                print(json.dumps(plan.to_dict(), indent=indent))
                return 0
            print(json.dumps(diff_report.to_dict(), indent=indent))
            return 0

        report = mapper.map_posting(posting_text, portfolio=demo_portfolio, role_title=role_title)
        if args.study_plan:
            plan = generate_four_week_plan(report, hours_per_week=args.hours_per_week)
            print(json.dumps(plan.to_dict(), indent=indent))
            return 0
        print(json.dumps(report.to_dict(), indent=indent))
        return 0

    posting_text: str | None = args.posting_text
    if args.posting is not None:
        if not args.posting.exists():
            print(f"Error: posting file not found: {args.posting}", file=sys.stderr)
            return 2
        posting_text = args.posting.read_text(encoding="utf-8")

    if not posting_text or not posting_text.strip():
        parser.error(
            "Provide --demo, --taxonomy, --bench, --compare-companies, --posting <file>, or --posting-text <text>."
        )

    if args.owned_packages is not None:
        diff_report = diff_owned_packages_against_posting(
            posting_text,
            owned_packages=owned_packages,
            role_title=args.role_title,
            mapper=mapper,
        )
        if args.study_plan:
            plan = generate_four_week_plan(diff_report, hours_per_week=args.hours_per_week)
            print(json.dumps(plan.to_dict(), indent=indent))
            return 0
        print(json.dumps(diff_report.to_dict(), indent=indent))
        return 0

    report = mapper.map_posting(posting_text, portfolio=portfolio, role_title=args.role_title)
    if args.study_plan:
        plan = generate_four_week_plan(report, hours_per_week=args.hours_per_week)
        print(json.dumps(plan.to_dict(), indent=indent))
        return 0
    print(json.dumps(report.to_dict(), indent=indent))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
