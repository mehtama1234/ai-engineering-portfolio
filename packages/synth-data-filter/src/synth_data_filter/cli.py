"""Command-line interface for synth-data-filter."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from synth_data_filter.core import FilterConfig, Sample, demo_samples, filter_dataset
from synth_data_filter.extensions import run_benchmark


def _load_jsonl(path: Path) -> list[Sample]:
    samples: list[Sample] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, raw_line in enumerate(handle, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            record = json.loads(stripped)
            if not isinstance(record, dict):
                raise ValueError(f"Line {line_no} must be a JSON object")
            sample_id = str(record.get("sample_id") or record.get("id") or f"row-{line_no}")
            text = record.get("text")
            if not isinstance(text, str):
                raise ValueError(f"Line {line_no} is missing a string 'text' field")
            domain = str(record.get("domain", "general"))
            metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
            samples.append(
                Sample(sample_id=sample_id, text=text, domain=domain, metadata=metadata)
            )
    return samples


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the synth-data-filter CLI."""
    parser = argparse.ArgumentParser(
        prog="synth-data-filter",
        description=(
            "Multi-stage synthetic dataset deduplicator, complexity scorer, "
            "and diversity filter using MinHash-style n-grams."
        ),
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--demo",
        action="store_true",
        help="Run the filter pipeline on the built-in demonstration dataset.",
    )
    source.add_argument(
        "--input",
        type=Path,
        help="Path to a JSONL file containing objects with 'text' (and optional 'sample_id', 'domain').",
    )
    source.add_argument(
        "--bench",
        action="store_true",
        help="Run the deterministic scale/stress benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-samples",
        type=int,
        default=48,
        help="Number of synthetic samples generated for --bench (default: 48).",
    )
    parser.add_argument(
        "--bench-budget",
        type=int,
        default=18,
        help="Target selection budget for --bench (default: 18).",
    )
    parser.add_argument(
        "--jaccard-threshold",
        type=float,
        default=0.72,
        help="Near-duplicate Jaccard similarity threshold (default: 0.72).",
    )
    parser.add_argument(
        "--min-complexity",
        type=float,
        default=0.30,
        help="Minimum composite complexity score in [0, 1] (default: 0.30).",
    )
    parser.add_argument(
        "--max-repetition",
        type=float,
        default=0.40,
        help="Maximum allowed n-gram repetition ratio in [0, 1] (default: 0.40).",
    )
    parser.add_argument(
        "--diversity-budget",
        type=int,
        default=None,
        help="Optional maximum number of diverse samples to retain.",
    )
    parser.add_argument(
        "--max-domain-share",
        type=float,
        default=1.0,
        help="Maximum fraction of kept samples from any single domain (default: 1.0).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the synth-data-filter CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_benchmark(
            num_samples=args.bench_samples,
            budget=args.bench_budget,
        )
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0

    config = FilterConfig(
        jaccard_threshold=args.jaccard_threshold,
        min_complexity=args.min_complexity,
        max_repetition_ratio=args.max_repetition,
        diversity_budget=args.diversity_budget,
        max_domain_share=args.max_domain_share,
    )

    samples = demo_samples() if args.demo else _load_jsonl(args.input)
    report = filter_dataset(samples, config=config)
    print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
