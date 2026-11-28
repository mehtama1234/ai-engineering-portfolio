"""Command-line interface for drift-sentinel."""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any, Sequence

from .core import DriftSentinel, DriftThresholds
from .extensions import run_benchmark


def _run_demo(seed: int = 42, bins: int = 10) -> dict[str, Any]:
    """Run a deterministic synthetic drift monitoring scenario."""
    rng = random.Random(seed)
    n_ref = 400
    n_cur = 400

    # 1. Stable numeric input feature (session_length_sec)
    ref_session = [rng.gauss(120.0, 25.0) for _ in range(n_ref)]
    cur_session = [rng.gauss(121.0, 25.5) for _ in range(n_cur)]

    # 2. Drifted model score distribution (fraud_score shifted upward)
    ref_scores = [max(0.0, min(1.0, rng.betavariate(2.0, 8.0))) for _ in range(n_ref)]
    cur_scores = [max(0.0, min(1.0, rng.betavariate(4.0, 5.0))) for _ in range(n_cur)]

    # 3. Categorical input feature with traffic-mix shift and an unseen channel
    ref_channels = rng.choices(["web", "ios", "android"], weights=[0.5, 0.3, 0.2], k=n_ref)
    cur_channels = rng.choices(
        ["web", "ios", "android", "partner_api"], weights=[0.3, 0.25, 0.25, 0.2], k=n_cur
    )

    # 4. Dense 8D embedding stream with directional shift
    ref_emb = [[rng.gauss(0.0, 1.0) for _ in range(8)] for _ in range(200)]
    cur_emb = [
        [rng.gauss(0.6 if d < 3 else 0.0, 1.0) for d in range(8)]
        for _ in range(200)
    ]

    sentinel = DriftSentinel(bins=bins)
    sentinel.fit_numeric("session_length_sec", ref_session)
    sentinel.fit_scores("fraud_score", ref_scores)
    sentinel.fit_categorical("channel", ref_channels)
    sentinel.fit_embeddings("query_embedding", ref_emb)

    report = sentinel.evaluate(
        numeric={"session_length_sec": cur_session},
        scores={"fraud_score": cur_scores},
        categorical={"channel": cur_channels},
        embeddings={"query_embedding": cur_emb},
    )
    return report.to_dict()


def _evaluate_json_payload(payload: dict[str, Any], bins: int, thresholds: DriftThresholds) -> dict[str, Any]:
    """Evaluate a JSON payload containing 'reference' and 'current' sections."""
    if "reference" not in payload or "current" not in payload:
        raise ValueError("Input JSON must contain top-level 'reference' and 'current' objects.")

    ref = payload["reference"]
    cur = payload["current"]
    sentinel = DriftSentinel(bins=bins, thresholds=thresholds)

    for name, vals in ref.get("numeric", {}).items():
        sentinel.fit_numeric(name, vals)
    for name, vals in ref.get("scores", {}).items():
        sentinel.fit_scores(name, vals)
    for name, vals in ref.get("categorical", {}).items():
        sentinel.fit_categorical(name, vals)
    for name, vecs in ref.get("embeddings", {}).items():
        sentinel.fit_embeddings(name, vecs)

    report = sentinel.evaluate(
        numeric=cur.get("numeric"),
        scores=cur.get("scores"),
        categorical=cur.get("categorical"),
        embeddings=cur.get("embeddings"),
    )
    return report.to_dict()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="drift-sentinel",
        description="Zero-dependency PSI and KL-divergence drift monitor.",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--demo",
        action="store_true",
        help="Run a deterministic synthetic drift scenario covering inputs, scores, and embeddings.",
    )
    mode.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file containing 'reference' and 'current' distributions.",
    )
    mode.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale/stress benchmark and emit JSON receipts.",
    )
    parser.add_argument(
        "--bins",
        type=int,
        default=10,
        help="Number of histogram bins for numeric/score/embedding projections (default: 10).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for --demo mode (default: 42).",
    )
    parser.add_argument(
        "--moderate-psi",
        type=float,
        default=0.10,
        help="PSI threshold for moderate drift (default: 0.10).",
    )
    parser.add_argument(
        "--critical-psi",
        type=float,
        default=0.25,
        help="PSI threshold for critical drift (default: 0.25).",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Emit compact single-line JSON output.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.demo:
            result = _run_demo(seed=args.seed, bins=args.bins)
        elif args.bench:
            result = run_benchmark(seed=args.seed, bins=args.bins)
        else:
            raw = json.loads(args.input.read_text(encoding="utf-8"))
            thresholds = DriftThresholds(
                moderate_psi=args.moderate_psi,
                critical_psi=args.critical_psi,
            )
            result = _evaluate_json_payload(raw, bins=args.bins, thresholds=thresholds)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    indent = None if args.compact else 2
    print(json.dumps(result, indent=indent))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
