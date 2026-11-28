"""Command-line interface for agent-policy-box."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .core import (
    PolicyBox,
    PolicyConfig,
    ToolCallRequest,
    ToolMode,
    ToolSpec,
)


class _ManualClock:
    """Deterministic virtual clock for repeatable CLI demonstrations."""

    def __init__(self, start: float = 0.0) -> None:
        self.now = start

    def advance(self, seconds: float) -> None:
        self.now += seconds

    def __call__(self) -> float:
        return self.now


def run_demo() -> dict[str, Any]:
    """Run a deterministic end-to-end demonstration of all PolicyBox gates."""
    clock = _ManualClock(start=1000.0)
    config = PolicyConfig.from_specs(
        [
            ToolSpec(
                name="read_file",
                mode=ToolMode.READ,
                allowed_arg_keys=("path",),
                denied_path_prefixes=("/etc", "/root"),
            ),
            ToolSpec(
                name="write_file",
                mode=ToolMode.WRITE,
                allowed_arg_keys=("path", "content"),
                denied_path_prefixes=("/etc",),
            ),
        ],
        max_steps=3,
        deadline_seconds=10.0,
        require_approval_for_writes=True,
    )
    box = PolicyBox(config, clock=clock)

    # 1. Allowed read call.
    box.evaluate(ToolCallRequest(tool_name="read_file", args={"path": "/workspace/report.txt"}))

    # 2. Denied unknown tool (default-deny).
    clock.advance(1.5)
    box.evaluate(ToolCallRequest(tool_name="shell_exec", args={"cmd": "rm -rf /"}))

    # 3. Denied write without approval token.
    clock.advance(1.0)
    write_args = {"path": "/workspace/out.txt", "content": "verified"}
    box.evaluate(ToolCallRequest(tool_name="write_file", args=write_args))

    # 4. Allowed write with argument-bound approval token.
    token = box.issue_approval("write_file", write_args, ttl_seconds=5.0)
    clock.advance(1.0)
    box.evaluate(
        ToolCallRequest(
            tool_name="write_file",
            args=write_args,
            approval_token_id=token.token_id,
        )
    )

    # 5. Denied after deadline elapses.
    clock.advance(8.0)
    box.evaluate(ToolCallRequest(tool_name="read_file", args={"path": "/workspace/notes.txt"}))

    return box.summary()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-policy-box",
        description="Default-deny tool allowlist, write-approval gate, step budget, and deadline enforcer.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a deterministic demonstration scenario and emit JSON audit output.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.demo:
        result = run_demo()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
