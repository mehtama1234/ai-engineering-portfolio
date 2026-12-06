"""Command-line interface for TrustPlane."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .engine import TrustPlaneEngine
from .server import create_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trustplane",
        description="TrustPlane — Policy-as-Code AI Firewall & Regulated Audit Vault",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a TrustPlane 10-stage workflow scenario and print JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run deterministic benchmarks across all 10 wrapped packages.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the local TrustPlane HTTP UI and JSON API server.",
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
        dest="export_report",
        default=None,
        help="Write the JSON workflow report to the specified file path.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    engine = TrustPlaneEngine()

    if args.serve:
        server = create_server(host=args.host, port=args.port, engine=engine)
        bound_host, bound_port = server.server_address[:2]
        print(
            f"TrustPlane listening on http://{bound_host}:{bound_port}",
            file=sys.stderr,
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    try:
        if args.bench:
            report = engine.run_benchmark()
            print(json.dumps(report, indent=2))
            return 0

        if args.export_report:
            report = engine.run_demo(scenario_id=args.scenario)
            out_path = Path(args.export_report)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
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

        # Default or explicit --demo
        report = engine.run_demo(scenario_id=args.scenario)
        print(json.dumps(report, indent=2))
        return 0
    except (KeyError, ValueError) as exc:
        print(f"trustplane: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
