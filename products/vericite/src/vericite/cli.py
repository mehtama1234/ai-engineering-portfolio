"""Command-line interface for VeriCite."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .engine import VeriCiteEngine
from .server import create_server


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vericite",
        description="VeriCite — Multi-Tenant Grounded Knowledge Engine CLI.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a deterministic multi-tenant verification scenario and print JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run real benchmarks across all 5 wrapped packages and print JSON.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the VeriCite HTTP API and interactive single-page UI.",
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
        help="Scenario ID to execute for --demo or --export-report.",
    )
    parser.add_argument(
        "--export-report",
        default=None,
        help="Write the JSON verification report to the given file path.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    engine = VeriCiteEngine()

    if args.serve:
        server = create_server(host=args.host, port=args.port)
        host, port = server.server_address[:2]
        print(f"VeriCite server listening on http://{host}:{port}", file=sys.stderr)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    try:
        if args.bench:
            payload = engine.run_benchmark()
        elif args.export_report:
            payload = engine.run_demo(scenario_id=args.scenario)
            out_path = Path(args.export_report)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(
                json.dumps(payload, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            print(json.dumps({"exported": str(out_path), "decision": payload["decision"]}))
            return 0
        else:
            payload = engine.run_demo(scenario_id=args.scenario)
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
