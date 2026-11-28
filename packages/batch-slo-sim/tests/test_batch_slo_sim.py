"""Tests for batch_slo_sim."""

from __future__ import annotations

import json
import pytest

from batch_slo_sim import (
    BatchEngineConfig,
    InferenceRequest,
    SLOTargets,
    generate_poisson_workload,
    percentile,
    run_load_sweep,
    simulate_continuous_batching,
)
from batch_slo_sim.cli import main as cli_main


def test_single_request_exact_timing() -> None:
    cfg = BatchEngineConfig(
        max_batch_size=4,
        max_tokens_per_step=100,
        kv_cache_capacity_tokens=500,
        base_step_overhead_ms=2.0,
        ms_per_prefill_token=0.1,
        ms_per_decode_token=0.5,
        kv_read_ms_per_1k_tokens=0.0,
        chunked_prefill=True,
    )
    req = InferenceRequest(
        request_id="r1",
        arrival_time_ms=10.0,
        prompt_tokens=150,
        output_tokens=3,
    )
    result = simulate_continuous_batching([req], config=cfg)

    # Step 1: prefill 100 tokens -> 2.0 + 100*0.1 = 12.0 ms (t=22.0)
    # Step 2: prefill 50 tokens -> 2.0 + 50*0.1 = 7.0 ms (t=29.0, first token generated)
    # Step 3: decode 1 token -> 2.0 + 0.5 = 2.5 ms (t=31.5)
    # Step 4: decode 1 token -> 2.0 + 0.5 = 2.5 ms (t=34.0, complete)
    assert result.total_requests == 1
    assert result.total_steps == 4
    m = result.requests[0]
    assert m.ttft_ms == pytest.approx(19.0)
    assert m.tpot_ms == pytest.approx(2.5)
    assert m.e2e_latency_ms == pytest.approx(24.0)
    assert m.queue_wait_ms == pytest.approx(0.0)


def test_higher_load_increases_p95_and_triggers_slo_violation() -> None:
    cfg = BatchEngineConfig(
        max_batch_size=8,
        max_tokens_per_step=512,
        kv_cache_capacity_tokens=16384,
    )
    slo = SLOTargets(ttft_p95_ms=120.0, tpot_p95_ms=25.0, e2e_p95_ms=2500.0)

    points = run_load_sweep(
        arrival_rates_rps=[1.0, 25.0],
        num_requests=40,
        config=cfg,
        slo=slo,
        seed=7,
    )
    low, high = points[0], points[1]
    assert high.ttft_p95_ms > low.ttft_p95_ms
    assert high.e2e_p95_ms > low.e2e_p95_ms
    assert low.slo_passed is True
    assert high.slo_passed is False
    assert len(high.slo_violations) >= 1


def test_kv_cache_capacity_backpressure_and_priority_policy() -> None:
    cfg = BatchEngineConfig(
        max_batch_size=4,
        max_tokens_per_step=256,
        kv_cache_capacity_tokens=300,
        scheduling_policy="priority",
    )
    # r1 holds 250 KV tokens, forcing r2 and r3 to wait in queue.
    # Once r1 finishes, r3 (priority=0) should be admitted before r2 (priority=2).
    requests = [
        InferenceRequest("r1", arrival_time_ms=0.0, prompt_tokens=200, output_tokens=50, priority=1),
        InferenceRequest("r2", arrival_time_ms=5.0, prompt_tokens=150, output_tokens=20, priority=2),
        InferenceRequest("r3", arrival_time_ms=6.0, prompt_tokens=150, output_tokens=20, priority=0),
    ]
    result = simulate_continuous_batching(requests, config=cfg)
    by_id = {m.request_id: m for m in result.requests}
    assert by_id["r3"].admit_time_ms < by_id["r2"].admit_time_ms
    assert by_id["r2"].queue_wait_ms > by_id["r3"].queue_wait_ms


def test_validation_rejects_impossible_configs_and_requests() -> None:
    cfg = BatchEngineConfig(max_tokens_per_step=128, kv_cache_capacity_tokens=200, chunked_prefill=False)

    with pytest.raises(ValueError, match="exceeding kv_cache_capacity_tokens"):
        simulate_continuous_batching(
            [InferenceRequest("too-big-kv", 0.0, prompt_tokens=150, output_tokens=100)],
            config=cfg,
        )

    with pytest.raises(ValueError, match="chunked_prefill=False"):
        simulate_continuous_batching(
            [InferenceRequest("too-big-prompt", 0.0, prompt_tokens=150, output_tokens=10)],
            config=cfg,
        )

    with pytest.raises(ValueError, match="duplicate request_id"):
        simulate_continuous_batching(
            [
                InferenceRequest("dup", 0.0, 32, 8),
                InferenceRequest("dup", 1.0, 32, 8),
            ]
        )

    with pytest.raises(ValueError, match="at least one"):
        simulate_continuous_batching([])

    assert percentile([10.0, 20.0, 30.0, 40.0], 50.0) == pytest.approx(25.0)
    assert len(generate_poisson_workload(5, arrival_rate_rps=4.0, seed=1)) == 5


def test_cli_demo_and_single_run_json(capsys: pytest.CaptureFixture[str]) -> None:
    rc_demo = cli_main(["--demo", "--requests", "20", "--seed", "11"])
    assert rc_demo == 0
    demo_data = json.loads(capsys.readouterr().out)
    assert demo_data["mode"] == "load_sweep"
    assert len(demo_data["points"]) == 4
    assert "max_slo_compliant_rps" in demo_data

    rc_single = cli_main(["--requests", "15", "--rps", "5.0", "--policy", "sjf"])
    assert rc_single == 0
    single_data = json.loads(capsys.readouterr().out)
    assert single_data["mode"] == "single_run"
    assert single_data["policy"] == "sjf"
    assert single_data["summary"]["total_requests"] == 15
