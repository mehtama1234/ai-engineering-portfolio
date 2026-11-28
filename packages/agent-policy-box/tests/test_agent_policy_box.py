"""Tests for agent_policy_box core logic, edge cases, and CLI."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from agent_policy_box import (
    DecisionCode,
    PolicyBox,
    PolicyConfig,
    ToolCallRequest,
    ToolMode,
    ToolSpec,
    __version__,
)
from agent_policy_box.cli import main as cli_main


class FakeClock:
    def __init__(self, start: float = 0.0) -> None:
        self.now = start

    def advance(self, seconds: float) -> None:
        self.now += seconds

    def __call__(self) -> float:
        return self.now


def test_default_deny_and_allowed_read() -> None:
    clock = FakeClock(10.0)
    config = PolicyConfig.from_specs(
        [ToolSpec(name="read_file", mode=ToolMode.READ, max_calls=2)],
        max_steps=5,
        deadline_seconds=30.0,
    )
    box = PolicyBox(config, clock=clock)

    denied = box.evaluate(ToolCallRequest(tool_name="delete_db", args={}))
    assert not denied.allowed
    assert denied.code == DecisionCode.DENIED_UNKNOWN_TOOL
    assert box.steps_used == 0

    ok1 = box.evaluate(ToolCallRequest(tool_name="read_file", args={"path": "/tmp/a.txt"}))
    ok2 = box.evaluate(ToolCallRequest(tool_name="read_file", args={"path": "/tmp/b.txt"}))
    capped = box.evaluate(ToolCallRequest(tool_name="read_file", args={"path": "/tmp/c.txt"}))

    assert ok1.allowed and ok1.code == DecisionCode.ALLOWED
    assert ok2.allowed and ok2.steps_used == 2
    assert not capped.allowed and capped.code == DecisionCode.DENIED_TOOL_CALL_CAP
    assert __version__ == "0.1.0"


def test_write_approval_gate_binding_expiry_and_single_use() -> None:
    clock = FakeClock(100.0)
    config = PolicyConfig.from_specs(
        [ToolSpec(name="write_file", mode=ToolMode.WRITE)],
        max_steps=10,
        deadline_seconds=60.0,
        require_approval_for_writes=True,
    )
    box = PolicyBox(config, clock=clock)
    args = {"path": "/workspace/data.json", "content": '{"ok":true}'}

    # Missing approval token
    d1 = box.evaluate(ToolCallRequest(tool_name="write_file", args=args))
    assert not d1.allowed and d1.code == DecisionCode.DENIED_APPROVAL_REQUIRED

    # Unknown approval token
    d2 = box.evaluate(
        ToolCallRequest(tool_name="write_file", args=args, approval_token_id="nope")
    )
    assert not d2.allowed and d2.code == DecisionCode.DENIED_APPROVAL_INVALID

    # Valid approval token fails if args are mutated
    token = box.issue_approval("write_file", args, ttl_seconds=5.0, single_use=True)
    d3 = box.evaluate(
        ToolCallRequest(
            tool_name="write_file",
            args={"path": "/workspace/data.json", "content": "tampered"},
            approval_token_id=token.token_id,
        )
    )
    assert not d3.allowed and d3.code == DecisionCode.DENIED_APPROVAL_MISMATCH

    # Valid approval token succeeds once
    d4 = box.evaluate(
        ToolCallRequest(tool_name="write_file", args=args, approval_token_id=token.token_id)
    )
    assert d4.allowed and d4.code == DecisionCode.ALLOWED

    # Replay of single-use token is denied
    d5 = box.evaluate(
        ToolCallRequest(tool_name="write_file", args=args, approval_token_id=token.token_id)
    )
    assert not d5.allowed and d5.code == DecisionCode.DENIED_APPROVAL_ALREADY_USED

    # Expired token is denied
    token2 = box.issue_approval("write_file", args, ttl_seconds=2.0)
    clock.advance(2.5)
    d6 = box.evaluate(
        ToolCallRequest(tool_name="write_file", args=args, approval_token_id=token2.token_id)
    )
    assert not d6.allowed and d6.code == DecisionCode.DENIED_APPROVAL_EXPIRED


def test_step_budget_deadline_and_circuit_breaker() -> None:
    clock = FakeClock(0.0)
    config = PolicyConfig.from_specs(
        [ToolSpec(name="search", mode=ToolMode.READ)],
        max_steps=3,
        deadline_seconds=10.0,
        max_denied_attempts=2,
    )
    box = PolicyBox(config, clock=clock)

    assert box.evaluate(ToolCallRequest(tool_name="search", step_cost=2)).allowed
    # Exceeds remaining step budget (2 + 2 > 3)
    d_budget = box.evaluate(ToolCallRequest(tool_name="search", step_cost=2))
    assert not d_budget.allowed and d_budget.code == DecisionCode.DENIED_STEP_BUDGET_EXCEEDED

    # Advance past deadline
    clock.advance(11.0)
    d_deadline = box.evaluate(ToolCallRequest(tool_name="search", step_cost=1))
    assert not d_deadline.allowed and d_deadline.code == DecisionCode.DENIED_DEADLINE_EXCEEDED

    # Next call trips circuit breaker (2 prior denials)
    d_cb = box.evaluate(ToolCallRequest(tool_name="search", step_cost=1))
    assert not d_cb.allowed and d_cb.code == DecisionCode.DENIED_CIRCUIT_BREAKER


def test_arg_keys_and_path_traversal_protection() -> None:
    clock = FakeClock(0.0)
    config = PolicyConfig.from_specs(
        [
            ToolSpec(
                name="read_file",
                mode=ToolMode.READ,
                allowed_arg_keys=("path",),
                denied_path_prefixes=("/etc", "/var/secrets"),
            )
        ],
        max_steps=5,
        deadline_seconds=30.0,
    )
    box = PolicyBox(config, clock=clock)

    d_keys = box.evaluate(
        ToolCallRequest(tool_name="read_file", args={"path": "/workspace/a.txt", "raw": True})
    )
    assert not d_keys.allowed and d_keys.code == DecisionCode.DENIED_DISALLOWED_ARG_KEYS

    # Traversal bypass attempt: /workspace/../etc/passwd -> /etc/passwd
    d_path = box.evaluate(
        ToolCallRequest(tool_name="read_file", args={"path": "/workspace/../etc/passwd"})
    )
    assert not d_path.allowed and d_path.code == DecisionCode.DENIED_PATH_RESTRICTED

    # Benign sibling prefix /etcetera should still be allowed
    d_ok = box.evaluate(ToolCallRequest(tool_name="read_file", args={"path": "/etcetera/info.txt"}))
    assert d_ok.allowed and d_ok.code == DecisionCode.ALLOWED


def test_config_validation_errors() -> None:
    with pytest.raises(ValueError):
        ToolSpec(name="   ")
    with pytest.raises(ValueError):
        ToolSpec(name="read", max_calls=0)
    with pytest.raises(ValueError):
        PolicyConfig(max_steps=0)
    with pytest.raises(ValueError):
        PolicyConfig(deadline_seconds=0)


def test_cli_demo_outputs_valid_json(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli_main(["--demo"])
    assert exit_code == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["allowed_count"] == 2
    assert payload["denied_count"] == 3
    assert payload["steps_used"] == 2
    assert len(payload["audit_log"]) == 5
    codes = [entry["code"] for entry in payload["audit_log"]]
    assert codes == [
        "ALLOWED",
        "DENIED_UNKNOWN_TOOL",
        "DENIED_APPROVAL_REQUIRED",
        "ALLOWED",
        "DENIED_DEADLINE_EXCEEDED",
    ]
