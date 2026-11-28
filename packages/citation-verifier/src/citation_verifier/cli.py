"""Command-line interface for citation-verifier."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import SourceSpan, VerificationConfig, verify_answer
from .extensions import run_benchmark


def _run_demo() -> dict:
    spans = [
        SourceSpan(
            doc_id="report-2025",
            span_id="s1",
            text="In Q4 2025, median API latency fell by 42% after the connection pool upgrade.",
        ),
        SourceSpan(
            doc_id="report-2025",
            span_id="s2",
            text="The migration did not require any customer downtime during the rollout.",
        ),
    ]
    answer = (
        "Median API latency fell by 42% after the connection pool upgrade [s1]. "
        "The migration required customer downtime during the rollout [s2]. "
        "Throughput doubled overnight."
    )
    report = verify_answer(answer, spans)
    return report.to_dict()


def _load_payload(input_path: Path) -> tuple[str, list[SourceSpan]]:
    data = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "answer" not in data or "spans" not in data:
        raise ValueError("Input JSON must be an object with 'answer' and 'spans' keys.")
    spans = [
        SourceSpan(
            doc_id=item["doc_id"],
            span_id=item["span_id"],
            text=item["text"],
            start_char=int(item.get("start_char", 0)),
            end_char=item.get("end_char"),
            metadata=item.get("metadata", {}),
        )
        for item in data["spans"]
    ]
    return str(data["answer"]), spans


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="citation-verifier",
        description="Verify that every claim sentence in a generated answer is supported by an exact retrieved span.",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in verification example and print structured JSON.",
    )
    group.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file containing {'answer': str, 'spans': [...]}.",
    )
    group.add_argument(
        "--bench",
        action="store_true",
        help="Run a deterministic scale/stress benchmark (verification, contradiction detection, HTML diffing).",
    )
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=0.65,
        help="Minimum content-token coverage for a claim to be marked supported (default: 0.65).",
    )
    parser.add_argument(
        "--allow-uncited",
        action="store_true",
        help="Search all retrieved spans when a claim sentence has no inline citation.",
    )
    parser.add_argument(
        "--bench-claims",
        type=int,
        default=120,
        help="Number of synthetic claims for --bench mode (default: 120).",
    )
    parser.add_argument(
        "--bench-spans",
        type=int,
        default=40,
        help="Number of synthetic source spans for --bench mode (default: 40).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.demo:
        result = _run_demo()
    elif args.bench:
        result = run_benchmark(num_claims=args.bench_claims, num_spans=args.bench_spans)
    else:
        answer, spans = _load_payload(args.input)
        config = VerificationConfig(
            min_token_coverage=args.min_coverage,
            require_explicit_citation=not args.allow_uncited,
        )
        result = verify_answer(answer, spans, config=config).to_dict()

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
