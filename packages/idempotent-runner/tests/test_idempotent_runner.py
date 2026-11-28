"""Tests for idempotent_runner."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from idempotent_runner import (
    IdempotencyConflictError,
    IdempotentRunner,
    JsonFileStore,
    MaxRetriesExceededError,
    PermanentToolError,
    ReplayLog,
    RetryPolicy,
    TransientToolError,
    VirtualClock,
    compute_idempotency_key,
)
from idempotent_runner.cli import main as cli_main


def test_canonical_idempotency_key_ignores_dict_key_order() -> None:
    key_a = compute_idempotency_key("send_email", {"b": 2, "a": [1, {"y": 9, "x": 8}]})
    key_b = compute_idempotency_key("send_email", {"a": [1, {"x": 8, "y": 9}], "b": 2})
    key_other_ns = compute_idempotency_key(
        "send_email",
        {"a": [1, {"x": 8, "y": 9}], "b": 2},
        namespace="staging",
    )
    assert key_a == key_b
    assert key_a.startswith("idem_")
    assert key_a != key_other_ns


def test_transient_retries_backoff_and_deduplicated_replay() -> None:
    clock = VirtualClock(initial_ms=0, step_ms=10)
    policy = RetryPolicy(max_attempts=4, base_delay_ms=100, max_delay_ms=500, backoff_factor=2.0)
    runner = IdempotentRunner(policy=policy, clock=clock)

    calls = 0

    def flaky_tool(payload: dict[str, int]) -> dict[str, int]:
        nonlocal calls
        calls += 1
        if calls < 3:
            raise TransientToolError(f"temporary failure {calls}")
        return {"doubled": payload["value"] * 2}

    first = runner.execute("double", flaky_tool, {"value": 21})
    assert first.status == "succeeded"
    assert first.value == {"doubled": 42}
    assert first.from_cache is False
    assert first.attempts_made == 3
    # Attempt 1 fails -> 100ms, Attempt 2 fails -> 200ms, Attempt 3 succeeds -> total 300ms
    assert first.total_backoff_ms == 300
    assert calls == 3

    # Re-executing with same payload must return cached result without invoking flaky_tool again
    second = runner.execute("double", flaky_tool, {"value": 21})
    assert second.status == "succeeded"
    assert second.value == {"doubled": 42}
    assert second.from_cache is True
    assert second.idempotency_key == first.idempotency_key
    assert calls == 3


def test_idempotency_key_conflict_raises_and_logs() -> None:
    runner = IdempotentRunner(clock=VirtualClock(initial_ms=100))
    runner.execute("transfer", lambda p: {"ok": True}, {"amount": 50}, idempotency_key="tx-1")

    with pytest.raises(IdempotencyConflictError):
        runner.execute("transfer", lambda p: {"ok": True}, {"amount": 75}, idempotency_key="tx-1")

    conflict_events = [e for e in runner.replay_log.events if e.event_type == "conflict_detected"]
    assert len(conflict_events) == 1
    assert conflict_events[0].idempotency_key == "tx-1"


def test_permanent_error_does_not_retry_and_exhausted_retries_raise_when_requested() -> None:
    policy = RetryPolicy(max_attempts=5, base_delay_ms=50, max_delay_ms=500)
    runner = IdempotentRunner(policy=policy, clock=VirtualClock())

    perm_calls = 0

    def permanent_fail(_: dict[str, str]) -> dict[str, str]:
        nonlocal perm_calls
        perm_calls += 1
        raise PermanentToolError("invalid api key")

    res = runner.execute("auth_check", permanent_fail, {"user": "alice"})
    assert res.status == "failed"
    assert res.attempts_made == 1
    assert res.total_backoff_ms == 0
    assert res.error_type == "PermanentToolError"
    assert perm_calls == 1

    transient_calls = 0

    def always_timeout(_: dict[str, str]) -> dict[str, str]:
        nonlocal transient_calls
        transient_calls += 1
        raise TimeoutError("upstream timed out")

    with pytest.raises(MaxRetriesExceededError) as exc_info:
        runner.execute(
            "fetch_quote",
            always_timeout,
            {"symbol": "ACME"},
            policy=RetryPolicy(max_attempts=3, base_delay_ms=25, max_delay_ms=200),
            raise_on_error=True,
        )
    assert exc_info.value.attempts == 3
    assert transient_calls == 3


def test_deterministic_replay_log_and_file_store_persistence(tmp_path: Path) -> None:
    def run_scenario(store_path: Path) -> tuple[str, ReplayLog]:
        store = JsonFileStore(store_path)
        policy = RetryPolicy(
            max_attempts=3,
            base_delay_ms=100,
            max_delay_ms=1000,
            backoff_factor=2.0,
            jitter_ratio=0.25,
        )
        runner = IdempotentRunner(store=store, policy=policy, clock=VirtualClock(initial_ms=500, step_ms=5))
        state = {"n": 0}

        def op(p: dict[str, int]) -> dict[str, int]:
            state["n"] += 1
            if state["n"] == 1:
                raise TransientToolError("blip")
            return {"sum": p["a"] + p["b"]}

        runner.execute("add", op, {"a": 3, "b": 4})
        runner.execute("add", op, {"a": 3, "b": 4})
        return runner.replay_log.compute_digest(), runner.replay_log

    digest_1, log_1 = run_scenario(tmp_path / "store1.json")
    digest_2, log_2 = run_scenario(tmp_path / "store2.json")

    assert digest_1 == digest_2
    diff = log_1.compare(log_2)
    assert diff["matched"] is True

    # Verify JSONL round-trip preserves exact digest
    rehydrated = ReplayLog.from_jsonl(log_1.to_jsonl())
    assert rehydrated.compute_digest() == digest_1

    # Verify JsonFileStore persisted record across process restarts
    reloaded_store = JsonFileStore(tmp_path / "store1.json")
    assert len(reloaded_store.keys()) == 1
    reloaded_runner = IdempotentRunner(store=reloaded_store, clock=VirtualClock())
    cached = reloaded_runner.execute("add", lambda _: (_ for _ in ()).throw(AssertionError("should not run")), {"a": 3, "b": 4})
    assert cached.from_cache is True
    assert cached.value == {"sum": 7}


def test_cli_demo_and_subcommands(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli_main(["--demo"])
    assert exit_code == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert demo_out["first_execution"]["status"] == "succeeded"
    assert demo_out["first_execution"]["attempts_made"] == 3
    assert demo_out["replayed_execution"]["from_cache"] is True
    assert demo_out["underlying_tool_invocations"] == 3
    assert demo_out["conflict_detected"] is True
    assert len(demo_out["replay_digest"]) == 64

    exit_code = cli_main(["key", "--tool", "charge", "--payload", '{"b":2,"a":1}'])
    assert exit_code == 0
    key_out = json.loads(capsys.readouterr().out)
    assert key_out["idempotency_key"].startswith("idem_")

    exit_code = cli_main(["backoff", "--attempts", "3", "--base-ms", "100", "--factor", "2.0"])
    assert exit_code == 0
    backoff_out = json.loads(capsys.readouterr().out)
    assert [row["delay_ms"] for row in backoff_out["schedule"]] == [100, 200, 400]


def test_cli_module_execution_via_subprocess() -> None:
    pkg_src = str(Path(__file__).resolve().parents[1] / "src")
    proc = subprocess.run(
        [sys.executable, "-m", "idempotent_runner.cli", "--demo"],
        env={"PYTHONPATH": pkg_src},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    parsed = json.loads(proc.stdout)
    assert parsed["first_execution"]["status"] == "succeeded"
