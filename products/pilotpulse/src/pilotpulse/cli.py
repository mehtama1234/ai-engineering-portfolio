"""Command-line interface for PilotPulse (AI Workflow ROI & Canary Rollout Studio)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from pilotpulse.engine import ProductEngine
from pilotpulse.server import create_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pilotpulse",
        description="PilotPulse — AI Workflow ROI & Canary Rollout Studio",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a sample workflow scenario and print JSON to stdout.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run deterministic benchmarks across all 5 wrapped packages.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the interactive HTTP UI and JSON API server.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host address to bind when using --serve (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="TCP port to bind when using --serve (default: 8080).",
    )
    parser.add_argument(
        "--scenario",
        default=None,
        help="Scenario ID to execute for --demo or --export-report.",
    )
    parser.add_argument(
        "--export-report",
        default=None,
        help="Write the full JSON report to the specified file path.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    engine = ProductEngine()

    if args.serve:
        server = create_server(host=args.host, port=args.port, engine=engine)
        bound_host, bound_port = server.server_address
        print(f"PilotPulse serving on http://{bound_host}:{bound_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    if args.bench:
        output = engine.run_benchmark()
    else:
        output = engine.run_demo(scenario_id=args.scenario)

    serialized = json.dumps(output, indent=2)
    if args.export_report:
        out_path = Path(args.export_report)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(serialized + "\n", encoding="utf-8")

    if args.demo or args.bench or not args.export_report:
        print(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
