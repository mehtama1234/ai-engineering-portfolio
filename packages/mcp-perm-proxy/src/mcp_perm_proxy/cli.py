"""Command-line interface for mcp-perm-proxy."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .core import (
    CapabilityProxy,
    ToolCallRequest,
    ToolSpec,
    build_demo_report,
)
from .extensions import run_benchmark


def _load_json(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _evaluate_policy_file(policy_path: str) -> dict[str, Any]:
    data = _load_json(policy_path)
    tools = [
        ToolSpec(
            server=t["server"],
            tool=t["tool"],
            required_scopes=tuple(t["required_scopes"]),
            risk_level=t.get("risk_level", "low"),
            parameter_prefixes={
                k: tuple(v) for k, v in t.get("parameter_prefixes", {}).items()
            },
            path_parameters=tuple(t.get("path_parameters", ("path",))),
            read_only=bool(t.get("read_only", True)),
        )
        for t in data.get("tools", [])
    ]
    proxy = CapabilityProxy(
        signing_key=data.get("signing_key", "default-policy-signing-key"),
        tools=tools,
    )

    tokens = {}
    for tok in data.get("tokens", []):
        tokens[tok["token_id"]] = proxy.issue_token(
            token_id=tok["token_id"],
            client_id=tok["client_id"],
            allowed_servers=tok["allowed_servers"],
            granted_scopes=tok["granted_scopes"],
            denied_tools=tok.get("denied_tools", ()),
            path_prefixes=tok.get("path_prefixes", ()),
            max_risk=tok.get("max_risk", "medium"),
            issued_at=int(tok.get("issued_at", 1700000000)),
            expires_at=int(tok.get("expires_at", 1700003600)),
            max_calls=int(tok.get("max_calls", 10)),
        )

    for req in data.get("requests", []):
        token_id = req["token_id"]
        if token_id not in tokens:
            raise ValueError(f"request {req['request_id']!r} references unknown token_id {token_id!r}")
        proxy.evaluate(
            ToolCallRequest(
                request_id=req["request_id"],
                client_id=req["client_id"],
                server=req["server"],
                tool=req["tool"],
                arguments=req.get("arguments", {}),
                timestamp=int(req.get("timestamp", 1700000100)),
                token=tokens[token_id],
            )
        )

    return proxy.export_report()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp-perm-proxy",
        description="Least-privilege capability proxy separating model clients from MCP tool servers.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in least-privilege proxy demonstration and print JSON report.",
    )
    parser.add_argument(
        "--policy-file",
        type=str,
        help="Evaluate a JSON policy and request bundle file and print JSON report.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run the deterministic multi-tenant JSON-RPC 2.0 router benchmark and print JSON receipt.",
    )
    parser.add_argument(
        "--bench-requests",
        type=int,
        default=400,
        help="Number of JSON-RPC requests to execute during --bench (default: 400).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        report = run_benchmark(num_requests=args.bench_requests)
    elif args.demo:
        report = build_demo_report()
    elif args.policy_file:
        report = _evaluate_policy_file(args.policy_file)
    else:
        report = build_demo_report()

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
