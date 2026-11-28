"""Tests for batch_slo_sim."""

from __future__ import annotations

import json
import pytest

from batch_slo_sim import (
    BatchEngineConfig,
    BurstyWorkloadConfig,
    ChunkedPrefillConfig,
    ChunkedPrefillScheduler,
    DisaggregatedEngineConfig,
    InferenceRequest,
    SLOTargets,
    compute_slo_attainment_curve,
    generate_bursty_poisson_workload,
    generate_poisson_workload,
    percentile,
    run_load_sweep,
    simulate_chunked_prefill,
    simulate_continuous_batching,
    simulate_disaggregated_serving,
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


def test_bursty_poisson_generator_determinism_and_validation() -> None:
    w1 = generate_bursty_poisson_workload(
        num_requests=60,
        base_rate_rps=4.0,
        burst_multiplier=5.0,
        burst_duty_cycle=0.3,
        seed=99,
    )
    w2 = generate_bursty_poisson_workload(
        num_requests=60,
        base_rate_rps=4.0,
        burst_multiplier=5.0,
        burst_duty_cycle=0.3,
        seed=99,
    )
    assert w1 == w2
    assert len(w1) == 60
    assert all(w1[i].arrival_time_ms <= w1[i + 1].arrival_time_ms for i in range(len(w1) - 1))

    calm = generate_bursty_poisson_workload(
        num_requests=100, base_rate_rps=4.0, burst_multiplier=5.0, burst_duty_cycle=0.0, seed=5
    )
    always_burst = generate_bursty_poisson_workload(
        num_requests=100, base_rate_rps=4.0, burst_multiplier=5.0, burst_duty_cycle=1.0, seed=5
    )
    assert always_burst[-1].arrival_time_ms < calm[-1].arrival_time_ms

    with pytest.raises(ValueError, match="burst_multiplier"):
        BurstyWorkloadConfig(burst_multiplier=0.5)
    with pytest.raises(ValueError, match="burst_duty_cycle"):
        BurstyWorkloadConfig(burst_duty_cycle=1.2)
    with pytest.raises(ValueError, match="base_rate_rps"):
        BurstyWorkloadConfig(base_rate_rps=float("nan"))


def test_chunked_prefill_scheduler_caps_and_fairness() -> None:
    sched = ChunkedPrefillScheduler(
        ChunkedPrefillConfig(
            max_tokens_per_step=300,
            chunk_size_tokens=100,
            max_prefill_tokens_per_step=250,
            decode_priority=True,
            prefill_fairness="round_robin",
        )
    )
    step1 = sched.plan_step(
        active_prefills=[("p1", 400), ("p2", 400), ("p3", 400)],
        active_decodes=["d1", "d2"],
    )
    assert step1.decode_ids == ["d1", "d2"]
    assert step1.decode_tokens == 2
    assert step1.prefill_tokens == 250
    assert step1.prefill_chunks == [("p1", 100), ("p2", 100), ("p3", 50)]
    assert step1.remaining_budget == 48

    # Round-robin advances cursor so p2 goes first on the next step
    step2 = sched.plan_step(
        active_prefills=[("p1", 300), ("p2", 300), ("p3", 350)],
        active_decodes=["d1"],
    )
    assert step2.prefill_chunks[0][0] == "p2"

    # End-to-end simulation with chunked prefill scheduler
    reqs = [
        InferenceRequest("r1", 0.0, prompt_tokens=600, output_tokens=20),
        InferenceRequest("r2", 1.0, prompt_tokens=600, output_tokens=20),
    ]
    res = simulate_chunked_prefill(
        reqs,
        config=BatchEngineConfig(max_batch_size=4, max_tokens_per_step=512),
        scheduler_config=ChunkedPrefillConfig(
            max_tokens_per_step=512,
            chunk_size_tokens=128,
            max_prefill_tokens_per_step=256,
            prefill_fairness="sjf",
        ),
    )
    assert res.total_requests == 2
    assert res.total_prompt_tokens == 1200
    assert res.total_output_tokens == 40
    assert res.ttft.p50_ms <= res.ttft.p95_ms <= res.ttft.p99_ms


def test_disaggregated_serving_kv_transfer_and_edge_cases() -> None:
    cfg = DisaggregatedEngineConfig(
        num_prefill_workers=2,
        num_decode_workers=2,
        kv_transfer_base_latency_ms=3.0,
        kv_transfer_tokens_per_ms=200.0,
        routing_policy="least_loaded",
    )
    # Include a single-token output request (output_tokens=1) alongside multi-token requests
    requests = [
        InferenceRequest("single-tok", 0.0, prompt_tokens=200, output_tokens=1),
        InferenceRequest("multi-1", 1.0, prompt_tokens=400, output_tokens=25),
        InferenceRequest("multi-2", 2.0, prompt_tokens=300, output_tokens=30),
    ]
    res = simulate_disaggregated_serving(requests, config=cfg)
    assert res.total_requests == 3
    assert res.prefill_steps >= 2
    assert res.decode_steps >= 24

    by_id = {m.request_id: m for m in res.requests}
    assert by_id["single-tok"].tpot_ms == pytest.approx(0.0)
    assert by_id["single-tok"].e2e_latency_ms == pytest.approx(by_id["single-tok"].ttft_ms)
    # KV transfer latency for multi-1 (400 tokens) is 3.0 + 400/200 = 5.0 ms, so e2e > ttft + 5.0
    assert by_id["multi-1"].e2e_latency_ms > by_id["multi-1"].ttft_ms + 5.0
    assert res.kv_transfer_latency.max_ms == pytest.approx(5.0)

    # Validation edge cases
    with pytest.raises(ValueError, match="num_prefill_workers"):
        DisaggregatedEngineConfig(num_prefill_workers=0)
    with pytest.raises(ValueError, match="routing_policy"):
        DisaggregatedEngineConfig(routing_policy="invalid")
    with pytest.raises(ValueError, match="duplicate request_id"):
        simulate_disaggregated_serving(
            [InferenceRequest("dup", 0.0, 64, 4), InferenceRequest("dup", 1.0, 64, 4)],
            config=cfg,
        )


def test_slo_attainment_curve_percentiles_and_modes() -> None:
    for mode in ("colocated", "chunked", "disaggregated"):
        curve = compute_slo_attainment_curve(
            arrival_rates_rps=[2.0, 12.0],
            ttft_slo_ms=250.0,
            tpot_slo_ms=35.0,
            target_attainment=0.95,
            num_requests=30,
            mode=mode,
            bursty=True,
            seed=13,
        )
        assert curve.mode == mode
        assert len(curve.points) == 2
        for pt in curve.points:
            assert pt.ttft_p50_ms <= pt.ttft_p95_ms <= pt.ttft_p99_ms
            assert pt.tpot_p50_ms <= pt.tpot_p95_ms <= pt.tpot_p99_ms
            assert 0.0 <= pt.joint_attainment_rate <= min(pt.ttft_attainment_rate, pt.tpot_attainment_rate)

    with pytest.raises(ValueError, match="mode must be"):
        compute_slo_attainment_curve([2.0], mode="unknown")


def test_cli_bench_and_extended_flags(capsys: pytest.CaptureFixture[str]) -> None:
    rc_bench = cli_main(["--bench", "--seed", "7"])
    assert rc_bench == 0
    bench_data = json.loads(capsys.readouterr().out)
    assert bench_data["mode"] == "benchmark"
    assert bench_data["total_simulated_requests"] > 0
    assert bench_data["elapsed_ms"] >= 0.0
    assert "colocated" in bench_data["bursty_stress"]
    assert "chunked_prefill" in bench_data["bursty_stress"]
    assert "disaggregated" in bench_data["bursty_stress"]
    assert "colocated" in bench_data["slo_attainment_curves"]
    assert "disaggregated" in bench_data["slo_attainment_curves"]

    rc_curve = cli_main(
        ["--attainment-curve", "--disaggregated", "--bursty", "--sweep", "2,8", "--requests", "20"]
    )
    assert rc_curve == 0
    curve_data = json.loads(capsys.readouterr().out)
    assert curve_data["mode"] == "slo_attainment_curve"
    assert curve_data["bursty"] is True
    assert curve_data["curve"]["mode"] == "disaggregated"
    assert len(curve_data["curve"]["points"]) == 2

