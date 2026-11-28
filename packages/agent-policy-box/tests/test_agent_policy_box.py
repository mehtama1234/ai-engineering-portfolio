"""Tests for agent_policy_box core logic, edge cases, and CLI."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from agent_policy_box import (
    ApprovalCheckpoint,
    CapabilityToken,
    CapabilityTokenAuthority,
    CheckpointIntegrityError,
    CheckpointManager,
    DecisionCode,
    PolicyBox,
    PolicyConfig,
    RateLimitRule,
    TokenBucketRateLimiter,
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


def test_hmac_capability_tokens_lifecycle_and_tamper_resistance() -> None:
    clock = FakeClock(50.0)
    auth = CapabilityTokenAuthority("super-secret-signing-key", key_id="k1", clock=clock)
    other_auth = CapabilityTokenAuthority("different-signing-key", key_id="k1", clock=clock)

    args = {"path": "/workspace/report.md", "content": "ok"}
    token = auth.mint(
        "write_file",
        subject="worker-7",
        args=args,
        scopes=("write",),
        ttl_seconds=10.0,
        single_use=True,
    )
    encoded = token.encode()

    # Wrong authority key fails HMAC verification
    bad_key = other_auth.verify(encoded, tool_name="write_file", args=args)
    assert not bad_key.valid and bad_key.code == "CAPABILITY_INVALID_SIGNATURE"

    # Tampered signature fails verification
    tampered_sig = encoded[:-2] + ("ff" if not encoded.endswith("ff") else "00")
    res_tamper = auth.verify(tampered_sig, tool_name="write_file", args=args)
    assert not res_tamper.valid and res_tamper.code == "CAPABILITY_INVALID_SIGNATURE"

    # Malformed token fails cleanly
    res_malformed = auth.verify("not-a-valid-token")
    assert not res_malformed.valid and res_malformed.code == "CAPABILITY_MALFORMED"

    # Scope and arg mismatches are rejected without consuming single-use token
    res_scope = auth.verify(
        encoded, tool_name="write_file", args=args, required_scope="exec", consume=True
    )
    assert not res_scope.valid and res_scope.code == "CAPABILITY_SCOPE_DENIED"

    res_args = auth.verify(
        encoded,
        tool_name="write_file",
        args={"path": "/workspace/report.md", "content": "mutated"},
    )
    assert not res_args.valid and res_args.code == "CAPABILITY_ARGS_MISMATCH"

    # Valid verification succeeds and consumes single-use token
    res_ok = auth.verify(encoded, tool_name="write_file", args=args, required_scope="write")
    assert res_ok.valid and res_ok.code == "CAPABILITY_VALID"
    assert isinstance(res_ok.token, CapabilityToken)

    # Replay is rejected
    res_replay = auth.verify(encoded, tool_name="write_file", args=args)
    assert not res_replay.valid and res_replay.code == "CAPABILITY_ALREADY_USED"

    # Revocation and expiry
    tok2 = auth.mint("read_file", ttl_seconds=5.0)
    auth.revoke(tok2.token_id)
    assert auth.verify(tok2, tool_name="read_file").code == "CAPABILITY_REVOKED"

    tok3 = auth.mint("read_file", ttl_seconds=3.0)
    clock.advance(4.0)
    assert auth.verify(tok3, tool_name="read_file").code == "CAPABILITY_EXPIRED"


def test_token_bucket_rate_limiter_burst_refill_and_snapshot() -> None:
    clock = FakeClock(10.0)
    limiter = TokenBucketRateLimiter(
        rules={
            "write_file": RateLimitRule(capacity=2.0, refill_rate=0.5),
            "one_shot": RateLimitRule(capacity=1.0, refill_rate=0.0),
        },
        default_rule=RateLimitRule(capacity=5.0, refill_rate=5.0),
        clock=clock,
    )

    # Consume burst capacity of 2
    assert limiter.check_and_consume("write_file").allowed
    assert limiter.check_and_consume("write_file").allowed
    denied = limiter.check_and_consume("write_file")
    assert not denied.allowed
    assert denied.retry_after_seconds == pytest.approx(2.0)

    # Advance 1s -> 0.5 tokens refilled (still insufficient for cost 1.0)
    clock.advance(1.0)
    still_denied = limiter.check_and_consume("write_file")
    assert not still_denied.allowed
    assert still_denied.retry_after_seconds == pytest.approx(1.0)

    # Advance another 1s -> 1.0 token available
    clock.advance(1.0)
    assert limiter.check_and_consume("write_file").allowed

    # Zero-refill bucket reports retry_after_seconds=None once exhausted
    assert limiter.check_and_consume("one_shot").allowed
    exhausted = limiter.check_and_consume("one_shot")
    assert not exhausted.allowed and exhausted.retry_after_seconds is None

    # Snapshot and restore preserves depleted state
    snap = limiter.snapshot()
    restored = TokenBucketRateLimiter.from_snapshot(snap, clock=clock)
    assert not restored.check_and_consume("write_file").allowed
    assert restored.check_and_consume("read_file").allowed  # uses default_rule


def test_checkpoint_pause_resume_and_tamper_detection() -> None:
    clock = FakeClock(100.0)
    config = PolicyConfig.from_specs(
        [
            ToolSpec(name="read_file", mode=ToolMode.READ),
            ToolSpec(name="write_file", mode=ToolMode.WRITE),
        ],
        max_steps=5,
        deadline_seconds=30.0,
        require_approval_for_writes=True,
    )
    box = PolicyBox(config, clock=clock)
    limiter = TokenBucketRateLimiter(
        rules={"write_file": RateLimitRule(capacity=2.0, refill_rate=1.0)},
        clock=clock,
    )

    assert box.evaluate(ToolCallRequest(tool_name="read_file", args={"path": "/a"})).allowed
    clock.advance(4.0)
    pending_req = ToolCallRequest(
        tool_name="write_file", args={"path": "/workspace/out.txt", "content": "v1"}
    )
    d_wait = box.evaluate(pending_req)
    assert not d_wait.allowed and d_wait.code == DecisionCode.DENIED_APPROVAL_REQUIRED
    assert limiter.check_and_consume("write_file").allowed

    mgr = CheckpointManager(signing_key=b"ckpt-hmac-key")
    ckpt = mgr.pause(box, pending_req, rate_limiter=limiter)
    wire_json = ckpt.to_json()

    # Tampered JSON payload fails integrity verification
    tampered_dict = json.loads(wire_json)
    tampered_dict["policy_state"]["steps_used"] = 0
    with pytest.raises(CheckpointIntegrityError):
        ApprovalCheckpoint.from_json(json.dumps(tampered_dict), signing_key=b"ckpt-hmac-key")

    # Wrong signing key fails HMAC verification
    with pytest.raises(CheckpointIntegrityError):
        ApprovalCheckpoint.from_json(wire_json, signing_key=b"wrong-key")

    # Resume with human approval on a fresh clock much later (pause duration does not expire deadline)
    resume_clock = FakeClock(5000.0)
    restored_box, decision, restored_rl = mgr.resume(wire_json, approved=True, clock=resume_clock)
    assert decision.allowed and decision.code == DecisionCode.ALLOWED
    assert restored_box.steps_used == 2
    assert restored_box.allowed_count == 2
    assert restored_box.denied_count == 1
    assert len(restored_box.audit_log) == 3
    assert restored_rl is not None
    assert restored_rl.peek("write_file") == pytest.approx(1.0)

    # Resume with human rejection denies without consuming step budget
    rej_box, rej_decision, _ = mgr.resume(wire_json, approved=False, clock=resume_clock)
    assert not rej_decision.allowed and rej_decision.code == DecisionCode.DENIED_APPROVAL_INVALID
    assert rej_box.steps_used == 1


def test_cli_bench_outputs_valid_receipt(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli_main(["--bench"])
    assert exit_code == 0
    captured = capsys.readouterr()
    receipt = json.loads(captured.out)
    assert receipt["benchmark"] == "agent-policy-box"
    assert receipt["passed"] is True
    assert receipt["total_operations"] == 3950
    assert receipt["total_elapsed_ms"] < 500.0
    for stage in (
        "policy_evaluate",
        "hmac_capability_tokens",
        "token_bucket_rate_limiter",
        "checkpoint_pause_resume",
    ):
        assert stage in receipt["stages"]
        assert receipt["stages"][stage]["ops_per_sec"] > 0
