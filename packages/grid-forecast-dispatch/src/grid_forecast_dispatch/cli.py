"""Command-line interface for grid-forecast-dispatch."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import (
    BatterySpec,
    ForecastInput,
    GridConstraints,
    HistoricalInterval,
    ProbabilisticLoadForecaster,
    run_demo_scenario,
    optimize_dispatch,
)
from .extensions import run_benchmark


def _run_from_json(input_path: Path) -> dict[str, object]:
    payload = json.loads(input_path.read_text(encoding="utf-8"))
    history = [HistoricalInterval(**item) for item in payload["history"]]
    horizon = [ForecastInput(**item) for item in payload["horizon"]]
    battery = BatterySpec(**payload["battery"])
    grid = GridConstraints(**payload["grid"])

    forecaster = ProbabilisticLoadForecaster().fit(history)
    forecast = forecaster.predict(horizon)
    plan = optimize_dispatch(forecast, battery, grid)
    return {
        "forecast": [pt.to_dict() for pt in forecast],
        "dispatch_plan": plan.to_dict(),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grid-forecast-dispatch",
        description="Probabilistic load-forecasting and battery-dispatch optimizer.",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in 24-hour peak-shaving and reserve dispatch scenario.",
    )
    group.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file containing history, horizon, battery, and grid keys.",
    )
    group.add_argument(
        "--bench",
        action="store_true",
        help="Run a deterministic multi-horizon receding-horizon stress benchmark and print JSON receipts.",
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

    if args.bench:
        result = run_benchmark()
    elif args.input is not None:
        result = _run_from_json(args.input)
    else:
        result = run_demo_scenario()

    if args.compact:
        print(json.dumps(result, separators=(",", ":")))
    else:
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
