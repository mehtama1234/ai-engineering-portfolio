"""Command-line interface for trace-replay-diff."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import (
    DiffThresholds,
    ExecutionTrace,
    build_demo_traces,
    compare_trace_suites,
    compare_traces,
    trace_from_dict,
)
from .extensions import (
    export_diff_flamegraph_svg,
    ingest_otel_jsonl,
    run_benchmark,
)


def _load_traces(path: Path, *, otel_jsonl: bool = False) -> list[ExecutionTrace]:
    if otel_jsonl or path.suffix.lower() in {".jsonl", ".ndjson"}:
        return ingest_otel_jsonl(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        return [trace_from_dict(raw)]
    if isinstance(raw, list):
        return [trace_from_dict(item) for item in raw]
    raise ValueError(f"Expected JSON object or list of trace objects in {path}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trace-replay-diff",
        description="Compare execution traces between two model versions to isolate regressions.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in two-task demo comparison and print JSON output.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-tasks",
        type=int,
        default=40,
        help="Number of synthetic tasks for --bench (default: 40).",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        help="Path to baseline trace JSON or OpenTelemetry span JSONL file.",
    )
    parser.add_argument(
        "--candidate",
        type=Path,
        help="Path to candidate trace JSON or OpenTelemetry span JSONL file.",
    )
    parser.add_argument(
        "--otel-jsonl",
        action="store_true",
        help="Force OpenTelemetry span JSONL ingestion for --baseline and --candidate.",
    )
    parser.add_argument(
        "--flamegraph-svg",
        type=Path,
        help="Optional output path to write a differential flamegraph SVG.",
    )
    parser.add_argument(
        "--latency-ratio",
        type=float,
        default=1.25,
        help="Ratio above which total latency increase is flagged (default: 1.25).",
    )
    parser.add_argument(
        "--latency-ms",
        type=float,
        default=100.0,
        help="Minimum latency increase in ms to flag (default: 100.0).",
    )
    parser.add_argument(
        "--similarity-floor",
        type=float,
        default=0.85,
        help="Output similarity floor below which drift is flagged (default: 0.85).",
    )
    parser.add_argument(
        "--token-ratio",
        type=float,
        default=1.30,
        help="Ratio above which token increase is flagged (default: 1.30).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_benchmark(num_tasks=args.bench_tasks)
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0

    thresholds = DiffThresholds(
        latency_regression_ratio=args.latency_ratio,
        latency_regression_ms=args.latency_ms,
        output_similarity_floor=args.similarity_floor,
        token_regression_ratio=args.token_ratio,
    )

    if args.demo:
        baseline_suite, candidate_suite = build_demo_traces()
        report = compare_trace_suites(
            baseline_suite, candidate_suite, thresholds=thresholds
        )
        if args.flamegraph_svg:
            svg = export_diff_flamegraph_svg(baseline_suite[0], candidate_suite[0])
            args.flamegraph_svg.write_text(svg, encoding="utf-8")
        print(report.to_json())
        return 0

    if not args.baseline or not args.candidate:
        parser.error("Provide --demo, --bench, or both --baseline and --candidate files.")

    baseline_traces = _load_traces(args.baseline, otel_jsonl=args.otel_jsonl)
    candidate_traces = _load_traces(args.candidate, otel_jsonl=args.otel_jsonl)

    if len(baseline_traces) == 1 and len(candidate_traces) == 1:
        single_report = compare_traces(
            baseline_traces[0], candidate_traces[0], thresholds=thresholds
        )
        if args.flamegraph_svg:
            svg = export_diff_flamegraph_svg(baseline_traces[0], candidate_traces[0])
            args.flamegraph_svg.write_text(svg, encoding="utf-8")
        print(single_report.to_json())
        return 0

    suite_report = compare_trace_suites(
        baseline_traces, candidate_traces, thresholds=thresholds
    )
    if args.flamegraph_svg and suite_report.reports:
        worst_id = suite_report.worst_tasks[0]["task_id"]
        b_map = {t.task_id: t for t in baseline_traces}
        c_map = {t.task_id: t for t in candidate_traces}
        svg = export_diff_flamegraph_svg(b_map[worst_id], c_map[worst_id])
        args.flamegraph_svg.write_text(svg, encoding="utf-8")
    print(suite_report.to_json())
    return 0


if __name__ == "__main__":
    sys.exit(main())
