"""Command-line interface for AgentBox — Bounded Agent Runtime & MCP Firewall."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .engine import AgentBoxEngine
from .server import create_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentbox",
        description="AgentBox — Bounded Agent Runtime & MCP Firewall CLI.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a deterministic AgentBox scenario and print JSON output.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run benchmarks across all 5 wrapped packages and print JSON receipts.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the AgentBox interactive HTTP UI and JSON API server.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface for --serve (default: 127.0.0.1).",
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
        help="Scenario ID to execute with --demo or --export-report.",
    )
    parser.add_argument(
        "--export-report",
        default=None,
        help="Write a complete JSON workflow report to the given file path.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    engine = AgentBoxEngine()

    if args.serve:
        server = create_server(host=args.host, port=args.port)
        bound_host, bound_port = server.server_address[:2]
        print(f"AgentBox server listening on http://{bound_host}:{bound_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    if args.bench:
        report = engine.run_benchmark()
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0

    if args.export_report:
        try:
            report = engine.run_demo(scenario_id=args.scenario)
        except ValueError as exc:
            print(json.dumps({"status": "error", "error": str(exc)}, sort_keys=True), file=sys.stderr)
            return 1
        out_path = Path(args.export_report)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"exported": str(out_path), "decision": report["decision"]}, sort_keys=True))
        return 0

    if args.demo:
        try:
            report = engine.run_demo(scenario_id=args.scenario)
        except ValueError as exc:
            print(json.dumps({"status": "error", "error": str(exc)}, sort_keys=True), file=sys.stderr)
            return 1
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
