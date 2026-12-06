"""CLI entrypoint for InferLens (`python3 -m inferlens.cli`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import ProductEngine
from .server import create_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="inferlens",
        description="InferLens — Serving Capacity, KV-Cache & Cost Control Plane",
    )
    parser.add_argument("--demo", action="store_true", help="Run demo workflow and emit JSON")
    parser.add_argument("--bench", action="store_true", help="Run 5-package benchmark suite")
    parser.add_argument("--serve", action="store_true", help="Start local HTTP UI & JSON API server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host for --serve")
    parser.add_argument("--port", type=int, default=8080, help="Bind port for --serve")
    parser.add_argument("--scenario", default=None, help="Scenario ID to execute")
    parser.add_argument(
        "--export-report",
        default=None,
        help="Write JSON report of the workflow run to the specified path",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    engine = ProductEngine()

    if args.serve:
        server = create_server(host=args.host, port=args.port)
        actual_host, actual_port = server.server_address[:2]
        print(f"InferLens server listening on http://{actual_host}:{actual_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    try:
        if args.bench:
            result = engine.run_benchmark()
        else:
            result = engine.run_demo(scenario_id=args.scenario)
    except (KeyError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    rendered = json.dumps(result, indent=2)
    if args.export_report:
        out_path = Path(args.export_report)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered + "\n", encoding="utf-8")

    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
