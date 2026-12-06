"""Command-line interface for DataForge: Post-Training Data Hygiene & Ablation Workbench."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .engine import DataForgeEngine
from .server import create_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dataforge",
        description="DataForge — Post-Training Data Hygiene & Ablation Workbench",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the default (or --scenario) post-training workflow and print JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run deterministic benchmarks across all 5 wrapped packages and print JSON.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the interactive HTTP server and JSON API.",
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
        help="Port number for --serve (default: 8080).",
    )
    parser.add_argument(
        "--scenario",
        default=None,
        help="Scenario ID to execute with --demo or --export-report.",
    )
    parser.add_argument(
        "--export-report",
        default=None,
        help="Write the JSON workflow report to the specified file path.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        engine = DataForgeEngine()

        if args.serve:
            server = create_server(host=args.host, port=args.port, engine=engine)
            host, port = server.server_address[:2]
            print(f"DataForge listening on http://{host}:{port}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
            return 0

        if args.bench:
            print(json.dumps(engine.run_benchmark(), indent=2))
            return 0

        if args.export_report:
            report = engine.run_demo(scenario_id=args.scenario)
            out_path = Path(args.export_report)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(
                json.dumps(
                    {
                        "status": "ok",
                        "exported_to": str(out_path),
                        "decision": report["decision"],
                    }
                )
            )
            return 0

        # Default action or explicit --demo
        result = engine.run_demo(scenario_id=args.scenario)
        print(json.dumps(result, indent=2))
        return 0
    except (KeyError, ValueError) as exc:
        print(f"dataforge error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
