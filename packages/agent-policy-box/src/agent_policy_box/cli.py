"""Command-line interface for agent-policy-box."""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

from .core import (
    PolicyBox,
    PolicyConfig,
    ToolCallRequest,
    ToolMode,
    ToolSpec,
)
from .extensions import (
    CapabilityTokenAuthority,
    CheckpointManager,
    RateLimitRule,
    TokenBucketRateLimiter,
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


def run_bench() -> dict[str, Any]:
    """Run a fast deterministic scale benchmark (<= 200ms) and return JSON receipts."""
    t_total_start = time.perf_counter()

    # Stage 1: PolicyBox evaluation throughput (1,500 mixed allow/deny evaluations)
    clock1 = _ManualClock(start=100.0)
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
        max_steps=5000,
        deadline_seconds=3600.0,
        require_approval_for_writes=True,
    )
    box = PolicyBox(config, clock=clock1)
    t0 = time.perf_counter()
    policy_ops = 1500
    for i in range(policy_ops):
        mod = i % 3
        if mod == 0:
            box.evaluate(
                ToolCallRequest(tool_name="read_file", args={"path": f"/workspace/file_{i}.txt"})
            )
        elif mod == 1:
            box.evaluate(
                ToolCallRequest(tool_name="read_file", args={"path": "/workspace/../etc/shadow"})
            )
        else:
            box.evaluate(ToolCallRequest(tool_name="shell_exec", args={"cmd": "id"}))
    t_policy_ms = (time.perf_counter() - t0) * 1000.0

    # Stage 2: HMAC-SHA256 capability token mint + encode + verify (800 ops)
    clock2 = _ManualClock(start=200.0)
    authority = CapabilityTokenAuthority(b"bench-hmac-secret-key-v1", clock=clock2)
    t0 = time.perf_counter()
    cap_ops = 400
    cap_verified = 0
    for i in range(cap_ops):
        args = {"path": f"/workspace/doc_{i}.md"}
        tok = authority.mint(
            "read_file",
            subject="bench-agent",
            args=args,
            scopes=("read",),
            ttl_seconds=30.0,
            single_use=True,
        )
        encoded = tok.encode()
        res = authority.verify(encoded, tool_name="read_file", args=args, required_scope="read")
        if res.valid:
            cap_verified += 1
    t_cap_ms = (time.perf_counter() - t0) * 1000.0

    # Stage 3: Per-tool token-bucket rate limiter (2,000 checks with deterministic refill)
    clock3 = _ManualClock(start=300.0)
    limiter = TokenBucketRateLimiter(
        rules={
            "read_file": RateLimitRule(capacity=50.0, refill_rate=100.0),
            "write_file": RateLimitRule(capacity=10.0, refill_rate=20.0),
        },
        clock=clock3,
    )
    t0 = time.perf_counter()
    rl_ops = 2000
    rl_allowed = 0
    rl_denied = 0
    for i in range(rl_ops):
        if i % 25 == 0:
            clock3.advance(0.1)
        tool = "read_file" if (i % 4) != 0 else "write_file"
        dec = limiter.check_and_consume(tool)
        if dec.allowed:
            rl_allowed += 1
        else:
            rl_denied += 1
    t_rl_ms = (time.perf_counter() - t0) * 1000.0

    # Stage 4: Human-approval pause/resume checkpoint serialization (100 full roundtrips)
    clock4 = _ManualClock(start=400.0)
    ckpt_mgr = CheckpointManager(signing_key=b"bench-checkpoint-key-v1")
    t0 = time.perf_counter()
    ckpt_ops = 50
    ckpt_resumed_ok = 0
    for i in range(ckpt_ops):
        run_box = PolicyBox(config, clock=clock4)
        run_box.evaluate(
            ToolCallRequest(tool_name="read_file", args={"path": f"/workspace/in_{i}.txt"})
        )
        pending = ToolCallRequest(
            tool_name="write_file",
            args={"path": f"/workspace/out_{i}.txt", "content": f"payload-{i}"},
        )
        ckpt = ckpt_mgr.pause(run_box, pending, rate_limiter=limiter)
        wire_json = ckpt.to_json()
        _, resumed_decision, _ = ckpt_mgr.resume(wire_json, approved=True, clock=clock4)
        if resumed_decision.allowed:
            ckpt_resumed_ok += 1
    t_ckpt_ms = (time.perf_counter() - t0) * 1000.0

    total_ms = (time.perf_counter() - t_total_start) * 1000.0
    total_ops = policy_ops + cap_ops + rl_ops + ckpt_ops

    def _ops_per_sec(ops: int, ms: float) -> float:
        return round(ops / max(ms / 1000.0, 1e-9), 2)

    return {
        "benchmark": "agent-policy-box",
        "passed": (
            box.allowed_count == 500
            and box.denied_count == 1000
            and cap_verified == cap_ops
            and rl_allowed > 0
            and rl_denied > 0
            and ckpt_resumed_ok == ckpt_ops
        ),
        "total_operations": total_ops,
        "total_elapsed_ms": round(total_ms, 3),
        "overall_ops_per_sec": _ops_per_sec(total_ops, total_ms),
        "stages": {
            "policy_evaluate": {
                "operations": policy_ops,
                "allowed": box.allowed_count,
                "denied": box.denied_count,
                "elapsed_ms": round(t_policy_ms, 3),
                "ops_per_sec": _ops_per_sec(policy_ops, t_policy_ms),
            },
            "hmac_capability_tokens": {
                "operations": cap_ops,
                "verified": cap_verified,
                "elapsed_ms": round(t_cap_ms, 3),
                "ops_per_sec": _ops_per_sec(cap_ops, t_cap_ms),
            },
            "token_bucket_rate_limiter": {
                "operations": rl_ops,
                "allowed": rl_allowed,
                "denied": rl_denied,
                "elapsed_ms": round(t_rl_ms, 3),
                "ops_per_sec": _ops_per_sec(rl_ops, t_rl_ms),
            },
            "checkpoint_pause_resume": {
                "operations": ckpt_ops,
                "resumed_allowed": ckpt_resumed_ok,
                "elapsed_ms": round(t_ckpt_ms, 3),
                "ops_per_sec": _ops_per_sec(ckpt_ops, t_ckpt_ms),
            },
        },
    }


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
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark and emit JSON receipts.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.demo:
        result = run_demo()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    if args.bench:
        result = run_bench()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["passed"] else 1
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
