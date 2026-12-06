"""Command-line interface for Gatekeeper — CI/CD LLM Eval & Trace Diff Studio."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from gatekeeper.engine import GatekeeperEngine
from gatekeeper.server import create_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gatekeeper",
        description="Gatekeeper — CI/CD LLM Eval & Trace Diff Studio",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a release gate scenario and print JSON to stdout.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run deterministic benchmarks across all 5 wrapped packages.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the interactive Gatekeeper HTTP server and UI.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host address for --serve (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Port for --serve (default: 8080).",
    )
    parser.add_argument(
        "--scenario",
        default=None,
        help="Scenario ID to execute (e.g. release_pass, latency_drift_warn, safety_regression_block).",
    )
    parser.add_argument(
        "--export-report",
        default=None,
        help="Write the JSON evaluation report to the specified file path.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    engine = GatekeeperEngine()

    if args.serve:
        server = create_server(host=args.host, port=args.port)
        bound_host, bound_port = server.server_address[:2]
        print(f"Gatekeeper serving on http://{bound_host}:{bound_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    if args.bench:
        result = engine.run_benchmark()
        output = json.dumps(result, indent=2)
        if args.export_report:
            Path(args.export_report).write_text(output + "\n", encoding="utf-8")
        print(output)
        return 0

    result = engine.run_demo(scenario_id=args.scenario)
    output = json.dumps(result, indent=2)
    if args.export_report:
        report_path = Path(args.export_report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(output + "\n", encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
