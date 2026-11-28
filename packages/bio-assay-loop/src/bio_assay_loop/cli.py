"""Command-line interface for bio-assay-loop."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from .core import (
    AssayLoopRanker,
    AssayMeasurement,
    AssayProvenance,
    CandidatePrior,
    build_demo_loop,
)
from .extensions import run_benchmark


def _load_ranker_from_json(payload: dict[str, Any]) -> AssayLoopRanker:
    cfg = payload.get("config", {})
    ranker = AssayLoopRanker(
        hit_threshold=float(cfg.get("hit_threshold", 7.0)),
        target_hit_rate=float(cfg.get("target_hit_rate", 0.30)),
        base_beta=float(cfg.get("base_beta", 1.5)),
        min_beta=float(cfg.get("min_beta", 0.5)),
        max_beta=float(cfg.get("max_beta", 3.5)),
        confidence_level=float(cfg.get("confidence_level", 0.95)),
        cost_aware=bool(cfg.get("cost_aware", True)),
    )

    candidates = [
        CandidatePrior(
            candidate_id=str(item["candidate_id"]),
            predicted_mean=float(item["predicted_mean"]),
            predicted_std=float(item["predicted_std"]),
            cost_units=float(item.get("cost_units", 1.0)),
            metadata={str(k): str(v) for k, v in item.get("metadata", {}).items()},
        )
        for item in payload.get("candidates", [])
    ]
    ranker.register_candidates(candidates)

    measurements = []
    for item in payload.get("measurements", []):
        prov_raw = item["provenance"]
        prov = AssayProvenance(
            assay_id=str(prov_raw["assay_id"]),
            protocol_version=str(prov_raw["protocol_version"]),
            instrument_id=str(prov_raw["instrument_id"]),
            operator=str(prov_raw["operator"]),
            batch_id=str(prov_raw["batch_id"]),
            control_z_prime=float(prov_raw["control_z_prime"]),
            timestamp_iso=str(prov_raw["timestamp_iso"]),
            replicate_count=int(prov_raw.get("replicate_count", 1)),
        )
        measurements.append(
            AssayMeasurement(
                candidate_id=str(item["candidate_id"]),
                measured_activity=float(item["measured_activity"]),
                measurement_std=float(item["measurement_std"]),
                is_hit=bool(item["is_hit"]),
                provenance=prov,
            )
        )
    ranker.record_measurements(measurements)
    return ranker


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bio-assay-loop",
        description="Rank wet-lab assay candidates with provenance weighting, uncertainty intervals, and hit-rate feedback.",
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in deterministic lab-in-the-loop demonstration.",
    )
    source.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file defining config, candidates, and assay measurements.",
    )
    source.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark across normalization, batch acquisition, and hit-rate tracking.",
    )
    parser.add_argument(
        "--strategy",
        choices=AssayLoopRanker.VALID_STRATEGIES,
        default="ucb",
        help="Acquisition strategy: ucb, ei, or pi (default: ucb).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=2,
        help="Number of untested candidates to recommend for the next assay batch (default: 2).",
    )
    parser.add_argument(
        "--bench-candidates",
        type=int,
        default=400,
        help="Candidate count for --bench mode (default: 400).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.bench:
            receipt = run_benchmark(num_candidates=args.bench_candidates)
            print(json.dumps(receipt, indent=2, sort_keys=True))
            return 0

        if args.input is not None:
            raw_text = args.input.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
            ranker = _load_ranker_from_json(payload)
        else:
            ranker = build_demo_loop()

        report = ranker.rank(strategy=args.strategy, batch_size=args.batch_size)
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
