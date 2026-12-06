"""Command-line interface for LoopCraft."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .engine import ProductEngine
from .server import create_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="loopcraft",
        description="LoopCraft — Real-Time Voice, Science, Energy & Career Proof Suite.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a LoopCraft closed-loop workflow scenario and print JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run deterministic benchmarks across all 5 wrapped packages.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the interactive HTTP API and single-page UI server.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host for --serve (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Bind port for --serve (default: 8080).",
    )
    parser.add_argument(
        "--scenario",
        default=None,
        help="Scenario ID to run for --demo or --export-report.",
    )
    parser.add_argument(
        "--export-report",
        default=None,
        help="Write a full JSON workflow report to the given file path.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    engine = ProductEngine()

    if args.serve:
        server = create_server(host=args.host, port=args.port, engine=engine)
        host, port = server.server_address[:2]
        print(f"LoopCraft server listening on http://{host}:{port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    if args.bench:
        result = engine.run_benchmark()
        print(json.dumps(result, indent=2))
        return 0

    if args.export_report:
        report = engine.run_demo(scenario_id=args.scenario)
        out_path = Path(args.export_report)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": "exported", "path": str(out_path), "decision": report["decision"]}, indent=2))
        return 0

    # Default or explicit --demo
    report = engine.run_demo(scenario_id=args.scenario)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
