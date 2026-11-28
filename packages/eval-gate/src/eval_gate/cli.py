"""Command-line interface for the eval-gate deterministic release-gate runner."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from eval_gate.core import (
    HoldoutDataset,
    HoldoutExample,
    build_demo_scenario,
    evaluate_release_gate,
    load_bundle_from_dict,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eval-gate",
        description=(
            "Deterministic release-gate runner with locked holdouts, "
            "slice metrics, and severity-based deployment blocking."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in deterministic release-gate scenario and print JSON.",
    )
    parser.add_argument(
        "--scenario",
        choices=("pass", "block", "tampered"),
        default="pass",
        help="Demo scenario to run when --demo is passed (default: pass).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Path to a JSON bundle containing holdout, candidate, policy, and optional baseline.",
    )
    parser.add_argument(
        "--lock-holdout",
        type=Path,
        help="Path to a holdout JSON file; prints its deterministic SHA-256 lock digest.",
    )
    parser.add_argument(
        "--fail-on-block",
        action="store_true",
        help="Return exit code 2 when deploy_allowed is false.",
    )
    return parser


def _compute_holdout_lock(path: Path) -> dict[str, str]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    holdout_data = raw.get("holdout", raw)
    dataset = HoldoutDataset(
        dataset_id=holdout_data["dataset_id"],
        version=holdout_data["version"],
        examples=tuple(
            HoldoutExample(
                example_id=item["example_id"],
                expected=item["expected"],
                slice_tags=tuple(item.get("slice_tags", ())),
                weight=float(item.get("weight", 1.0)),
                metadata=dict(item.get("metadata", {})),
            )
            for item in holdout_data["examples"]
        ),
    )
    return {
        "dataset_id": dataset.dataset_id,
        "version": dataset.version,
        "sha256": dataset.compute_sha256(),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.lock_holdout is not None:
        result = _compute_holdout_lock(args.lock_holdout)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0

    if args.config is not None:
        raw = json.loads(args.config.read_text(encoding="utf-8"))
        holdout, candidate, policy, baseline = load_bundle_from_dict(raw)
    elif args.demo:
        holdout, candidate, policy, baseline = build_demo_scenario(args.scenario)
    else:
        parser.error("Provide --demo, --config <path>, or --lock-holdout <path>.")
        return 2

    report = evaluate_release_gate(holdout, candidate, policy, baseline=baseline)
    print(report.to_json(indent=2))

    if args.fail_on_block and not report.deploy_allowed:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
