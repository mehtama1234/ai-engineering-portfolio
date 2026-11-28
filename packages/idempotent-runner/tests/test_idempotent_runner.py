"""Tests for idempotent_runner."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from idempotent_runner import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerOpenError,
    DeadLetterQueue,
    IdempotencyConflictError,
    IdempotentRunner,
    JitteredBackoffPolicy,
    JsonFileStore,
    MaxRetriesExceededError,
    PermanentToolError,
    ReplayLog,
    ResilientIdempotentRunner,
    RetryPolicy,
    SQLiteWALStore,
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


def test_sqlite_wal_ledger_survives_restart_and_tracks_in_flight_intents(tmp_path: Path) -> None:
    db_path = tmp_path / "ledger.sqlite3"
    clock = VirtualClock(initial_ms=100, step_ms=5)

    with SQLiteWALStore(db_path) as store:
        assert store.journal_mode == "wal"
        runner = ResilientIdempotentRunner(store=store, clock=clock, namespace="prod")
        calls = 0

        def charge(payload: dict[str, int]) -> dict[str, int]:
            nonlocal calls
            calls += 1
            return {"charged": payload["amount"]}

        first = runner.execute("charge", charge, {"amount": 250})
        assert first.status == "succeeded"
        assert first.from_cache is False
        assert calls == 1

        # Simulate a process crash after writing an intent but before committing a result
        store.begin_intent("crash-key-1", "charge", "hash_crash_1", timestamp_ms=999)
        store.checkpoint()

    # Reopen from disk to simulate a fresh process after restart
    with SQLiteWALStore(db_path) as reopened:
        in_flight = reopened.list_in_flight()
        assert len(in_flight) == 1
        assert in_flight[0]["idempotency_key"] == "crash-key-1"
        # Uncommitted intent must not be returned as a completed record
        assert reopened.get("crash-key-1") is None

        restarted_runner = ResilientIdempotentRunner(store=reopened, clock=VirtualClock(), namespace="prod")
        replayed = restarted_runner.execute(
            "charge",
            lambda _: (_ for _ in ()).throw(AssertionError("should replay from WAL ledger")),
            {"amount": 250},
        )
        assert replayed.from_cache is True
        assert replayed.value == {"charged": 250}

        # Reusing key with mismatched payload must still raise conflict after restart
        with pytest.raises(IdempotencyConflictError):
            restarted_runner.execute(
                "charge",
                lambda _: {"charged": 999},
                {"amount": 999},
                idempotency_key=first.idempotency_key,
            )

        phases = [entry.phase for entry in reopened.journal_entries(first.idempotency_key)]
        assert phases == ["intent", "committed", "replayed"]


def test_jittered_backoff_modes_are_deterministic_and_bounded() -> None:
    for mode in ("full", "equal", "decorrelated", "symmetric"):
        policy = JitteredBackoffPolicy(
            max_attempts=5,
            base_delay_ms=100,
            max_delay_ms=600,
            backoff_factor=2.0,
            jitter_mode=mode,  # type: ignore[arg-type]
            jitter_ratio=0.25,
        )
        prev: int | None = None
        seq_a: list[int] = []
        for attempt in range(1, 5):
            delay = policy.compute_delay_ms(attempt, seed_key="key-42", prev_delay_ms=prev)
            assert 0 <= delay <= 600
            if mode == "equal":
                cap = min(600, 100 * (2 ** (attempt - 1)))
                assert delay >= cap // 2
            seq_a.append(delay)
            prev = delay

        # Recomputing with the same seed_key must produce identical delays
        prev = None
        seq_b = []
        for attempt in range(1, 5):
            delay = policy.compute_delay_ms(attempt, seed_key="key-42", prev_delay_ms=prev)
            seq_b.append(delay)
            prev = delay
        assert seq_a == seq_b

    with pytest.raises(ValueError):
        JitteredBackoffPolicy(jitter_mode="invalid")  # type: ignore[arg-type]


def test_circuit_breaker_lifecycle_and_cache_bypass_while_open() -> None:
    clock = VirtualClock(initial_ms=1000, step_ms=0)
    cb_cfg = CircuitBreakerConfig(
        failure_threshold=2,
        recovery_timeout_ms=500,
        half_open_max_calls=1,
        success_threshold=1,
    )
    policy = JitteredBackoffPolicy(max_attempts=1, base_delay_ms=10, max_delay_ms=100)
    runner = ResilientIdempotentRunner(
        policy=policy,
        circuit_config=cb_cfg,
        clock=clock,
    )

    # Seed one succeeded execution first
    ok = runner.execute("payments", lambda p: {"ok": p["id"]}, {"id": "seed"})
    assert ok.status == "succeeded"

    # Trigger 2 permanent failures to trip the circuit breaker OPEN
    for idx in range(2):
        res = runner.execute(
            "payments",
            lambda _: (_ for _ in ()).throw(PermanentToolError("down")),
            {"id": f"bad-{idx}"},
        )
        assert res.status == "failed"

    breaker: CircuitBreaker = runner.breaker_for("payments")
    assert breaker.state == "open"

    # New calls are rejected immediately without invoking fn
    invoked = False

    def should_not_run(_: dict[str, str]) -> dict[str, str]:
        nonlocal invoked
        invoked = True
        return {"ok": "nope"}

    with pytest.raises(CircuitBreakerOpenError) as exc_info:
        runner.execute("payments", should_not_run, {"id": "blocked"}, raise_on_error=True)
    assert exc_info.value.retry_after_ms == 500
    assert invoked is False

    # Already-succeeded idempotent key STILL replays from cache even while circuit is OPEN
    cached = runner.execute("payments", should_not_run, {"id": "seed"})
    assert cached.from_cache is True
    assert cached.value == {"ok": "seed"}
    assert invoked is False

    # Advance virtual clock past recovery_timeout_ms -> HALF_OPEN -> probe failure re-opens
    clock.advance_ms(500)
    assert breaker.state == "half_open"
    probe_fail = runner.execute(
        "payments",
        lambda _: (_ for _ in ()).throw(PermanentToolError("still down")),
        {"id": "probe-fail"},
    )
    assert probe_fail.status == "failed"
    assert breaker.state == "open"

    # Advance again -> HALF_OPEN -> probe success closes breaker
    clock.advance_ms(500)
    assert breaker.state == "half_open"
    recovered = runner.execute("payments", lambda p: {"recovered": p["id"]}, {"id": "probe-ok"})
    assert recovered.status == "succeeded"
    assert breaker.state == "closed"


def test_dead_letter_queue_jsonl_export_and_store_scan(tmp_path: Path) -> None:
    db_path = tmp_path / "dlq_ledger.sqlite3"
    dlq_path = tmp_path / "dead_letters.jsonl"
    store_dlq_path = tmp_path / "store_dead_letters.jsonl"

    with SQLiteWALStore(db_path) as store:
        runner = ResilientIdempotentRunner(
            store=store,
            policy=JitteredBackoffPolicy(max_attempts=2, base_delay_ms=10, max_delay_ms=50),
            circuit_config=CircuitBreakerConfig(failure_threshold=2, recovery_timeout_ms=1000),
            clock=VirtualClock(initial_ms=100, step_ms=5),
        )
        runner.execute(
            "webhook",
            lambda _: (_ for _ in ()).throw(TransientToolError("503 unavailable")),
            {"event": "e1"},
        )
        runner.execute(
            "webhook",
            lambda _: (_ for _ in ()).throw(PermanentToolError("400 bad payload")),
            {"event": "e2"},
        )
        # Third call rejected by open circuit breaker -> also captured in DLQ
        runner.execute("webhook", lambda _: {"ok": True}, {"event": "e3"})

        receipt = runner.dlq.export_jsonl(dlq_path)
        assert receipt["exported_count"] == 3
        assert len(receipt["sha256"]) == 64

        reloaded_dlq = DeadLetterQueue.load_jsonl(dlq_path)
        assert len(reloaded_dlq) == 3
        assert [e.error_type for e in reloaded_dlq.entries] == [
            "TransientToolError",
            "PermanentToolError",
            "CircuitBreakerOpenError",
        ]
        assert reloaded_dlq.entries[0].payload == {"event": "e1"}

        # Scanning SQLiteWALStore exports persisted failed executions (e1 and e2)
        store_receipt = DeadLetterQueue.export_failed_from_store(store, store_dlq_path)
        assert store_receipt["exported_count"] == 2
        reloaded_from_store = DeadLetterQueue.load_jsonl(store_dlq_path)
        assert len(reloaded_from_store) == 2


def test_cli_bench_emits_deterministic_json_receipt(capsys: pytest.CaptureFixture[str]) -> None:
    code_1 = cli_main(["--bench", "--bench-ops", "120"])
    assert code_1 == 0
    out_1 = json.loads(capsys.readouterr().out)

    code_2 = cli_main(["--bench", "--bench-ops", "120"])
    assert code_2 == 0
    out_2 = json.loads(capsys.readouterr().out)

    assert out_1["benchmark"] == "idempotent-runner-wal-cb-dlq"
    assert out_1["operations"] == 120
    assert out_1["sqlite_wal_mode"] == "wal"
    assert out_1["restart_verified_keys"] > 0
    assert out_1["circuit_rejected"] > 0
    assert out_1["dlq_exported_count"] > 0
    assert out_1["replay_digest"] == out_2["replay_digest"]
    assert out_1["dlq_sha256"] == out_2["dlq_sha256"]

