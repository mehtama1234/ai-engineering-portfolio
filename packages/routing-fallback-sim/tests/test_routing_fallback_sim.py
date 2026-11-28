"""Tests for routing_fallback_sim core routing, circuit breakers, SLOs, and CLI."""

from __future__ import annotations

import json
import pytest

from routing_fallback_sim import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitState,
    EwmaBreakerConfig,
    EwmaCircuitBreaker,
    FaultWindow,
    HedgePolicy,
    ModelRouterSimulator,
    ModelTier,
    ResilientRouterSimulator,
    RoutingPolicy,
    RoutingRequest,
    ShadowMirrorConfig,
    __version__,
    build_demo_scenario,
)
from routing_fallback_sim.cli import main as cli_main


def test_circuit_breaker_open_half_open_and_recovery() -> None:
    """Circuit breaker should trip after threshold failures, probe in half-open, and recover."""
    breaker = CircuitBreaker(
        CircuitBreakerConfig(
            failure_threshold=2,
            failure_rate_threshold=0.8,
            window_size=5,
            recovery_timeout_s=10.0,
            half_open_max_probes=2,
        )
    )

    assert breaker.state is CircuitState.CLOSED
    assert breaker.allow_request(0.0) is True
    breaker.record_failure(1.0)
    assert breaker.state is CircuitState.CLOSED
    breaker.record_failure(2.0)
    assert breaker.state is CircuitState.OPEN
    assert breaker.trips == 1

    # Requests blocked until recovery timeout elapses.
    assert breaker.allow_request(8.0) is False
    assert breaker.state is CircuitState.OPEN

    # At t=12.0s (10s after t=2.0s), breaker moves to HALF_OPEN and permits 2 probes.
    assert breaker.allow_request(12.0) is True
    assert breaker.state is CircuitState.HALF_OPEN
    assert breaker.allow_request(12.5) is True
    # Third concurrent probe is blocked while max_probes=2.
    assert breaker.allow_request(12.6) is False

    breaker.record_success(13.0)
    assert breaker.state is CircuitState.HALF_OPEN
    breaker.record_success(13.5)
    assert breaker.state is CircuitState.CLOSED


def test_cost_first_vs_quality_first_and_fallback_cascade() -> None:
    """Cost-first should pick cheapest eligible tier; quality-first should cascade on outage."""
    tiers = [
        ModelTier(
            name="tier-high",
            cost_per_1k_tokens=0.02,
            base_latency_ms=300.0,
            latency_jitter_ms=0.0,
            quality_score=0.96,
            error_rate=0.0,
            timeout_rate=0.0,
            supported_capabilities=("chat", "reasoning"),
        ),
        ModelTier(
            name="tier-low",
            cost_per_1k_tokens=0.002,
            base_latency_ms=100.0,
            latency_jitter_ms=0.0,
            quality_score=0.80,
            error_rate=0.0,
            timeout_rate=0.0,
            supported_capabilities=("chat", "reasoning"),
        ),
    ]
    req = RoutingRequest(
        request_id="r-1",
        timestamp_s=5.0,
        prompt_tokens=500,
        expected_output_tokens=500,
        latency_slo_ms=600.0,
        min_quality=0.75,
        required_capabilities=("chat",),
    )

    cost_sim = ModelRouterSimulator(tiers=tiers, policy=RoutingPolicy(strategy="cost_first"), seed=7)
    cost_outcome = cost_sim.route_request(req)
    assert cost_outcome.succeeded is True
    assert cost_outcome.served_by == "tier-low"
    assert cost_outcome.fallback_depth == 0
    assert cost_outcome.total_cost_usd == pytest.approx(0.002)

    # Inject 100% outage on tier-high and run quality_first -> should fall back to tier-low.
    fault = FaultWindow(
        tier_name="tier-high",
        start_s=0.0,
        end_s=20.0,
        error_rate_override=1.0,
        timeout_rate_override=0.0,
    )
    quality_sim = ModelRouterSimulator(
        tiers=tiers,
        policy=RoutingPolicy(strategy="quality_first"),
        fault_windows=[fault],
        seed=7,
    )
    quality_outcome = quality_sim.route_request(req)
    assert quality_outcome.succeeded is True
    assert quality_outcome.served_by == "tier-low"
    assert quality_outcome.fallback_depth == 1
    assert [a.status for a in quality_outcome.attempts] == ["error", "success"]


def test_slo_breach_and_ineligible_request_edge_cases() -> None:
    """Requests with no eligible tier or impossible latency SLO should fail deterministically."""
    tiers = [
        ModelTier(
            name="slow-tier",
            cost_per_1k_tokens=0.01,
            base_latency_ms=500.0,
            latency_jitter_ms=0.0,
            quality_score=0.90,
            error_rate=0.0,
            timeout_rate=0.0,
            supported_capabilities=("chat",),
        )
    ]
    sim = ModelRouterSimulator(
        tiers=tiers,
        policy=RoutingPolicy(strategy="slo_balanced", enforce_slo_on_attempt=True),
        seed=1,
    )

    # Impossible latency SLO -> slo_breach and request fails.
    tight_req = RoutingRequest(
        request_id="r-tight",
        timestamp_s=1.0,
        prompt_tokens=100,
        expected_output_tokens=100,
        latency_slo_ms=150.0,
    )
    tight_outcome = sim.route_request(tight_req)
    assert tight_outcome.succeeded is False
    assert tight_outcome.slo_met is False
    assert tight_outcome.attempts[0].status == "slo_breach"

    # Missing required capability -> zero attempts, clean failure.
    missing_cap_req = RoutingRequest(
        request_id="r-cap",
        timestamp_s=2.0,
        prompt_tokens=100,
        expected_output_tokens=100,
        latency_slo_ms=1000.0,
        required_capabilities=("vision",),
    )
    cap_outcome = sim.route_request(missing_cap_req)
    assert cap_outcome.succeeded is False
    assert cap_outcome.attempts == ()


def test_validation_rejects_invalid_configs() -> None:
    """Invalid parameters on tiers, policies, and requests should raise ValueError."""
    with pytest.raises(ValueError):
        ModelTier(
            name="bad-rates",
            cost_per_1k_tokens=0.01,
            base_latency_ms=100.0,
            latency_jitter_ms=10.0,
            quality_score=0.8,
            error_rate=0.7,
            timeout_rate=0.5,
        )

    with pytest.raises(ValueError):
        RoutingPolicy(strategy="invalid_strategy")

    with pytest.raises(ValueError):
        RoutingRequest(
            request_id="r-bad",
            timestamp_s=-1.0,
            prompt_tokens=10,
            expected_output_tokens=10,
            latency_slo_ms=100.0,
        )


def test_demo_determinism_and_circuit_trips() -> None:
    """Running the demo scenario twice with the same seed produces identical metrics."""
    tiers1, policy1, faults1, reqs1 = build_demo_scenario(num_requests=50, strategy="quality_first", seed=99)
    tiers2, policy2, faults2, reqs2 = build_demo_scenario(num_requests=50, strategy="quality_first", seed=99)

    summary1 = ModelRouterSimulator(tiers1, policy1, faults1, seed=99).run(reqs1)
    summary2 = ModelRouterSimulator(tiers2, policy2, faults2, seed=99).run(reqs2)

    assert summary1.to_dict() == summary2.to_dict()
    assert summary1.total_requests == 50
    assert summary1.tier_breakdown["frontier-xl"]["circuit_trips"] >= 1
    assert summary1.fallback_rate > 0.0
    assert __version__ == "0.1.0"


def test_cli_demo_and_compare_strategies(capsys: pytest.CaptureFixture[str]) -> None:
    """CLI should output valid JSON and exit 0 for both --demo and --compare-strategies."""
    exit_code = cli_main(["--demo", "--requests", "25", "--seed", "11"])
    assert exit_code == 0
    demo_payload = json.loads(capsys.readouterr().out)
    assert demo_payload["total_requests"] == 25
    assert demo_payload["strategy"] == "slo_balanced"
    assert "tier_breakdown" in demo_payload

    exit_code_cmp = cli_main(["--compare-strategies", "--requests", "20", "--seed", "11"])
    assert exit_code_cmp == 0
    cmp_payload = json.loads(capsys.readouterr().out)
    assert set(cmp_payload["comparison"].keys()) == {"cost_first", "quality_first", "slo_balanced"}


def test_ewma_circuit_breaker_latency_and_error_trips_and_recovery() -> None:
    """EWMA breaker should trip on sustained latency spikes, reject slow half-open probes, and recover."""
    breaker = EwmaCircuitBreaker(
        EwmaBreakerConfig(
            alpha=0.5,
            error_rate_threshold=0.4,
            latency_threshold_ms=500.0,
            min_samples=3,
            consecutive_failure_threshold=4,
            recovery_timeout_s=10.0,
            half_open_max_probes=2,
            half_open_decay_reset=0.4,
        )
    )

    # Sustained high latency with zero errors should still trip via EWMA latency threshold.
    for idx in range(3):
        assert breaker.allow_request(float(idx)) is True
        breaker.record_outcome(float(idx), latency_ms=700.0, failed=False)

    assert breaker.state is CircuitState.OPEN
    assert breaker.latency_trips == 1
    assert breaker.error_trips == 0
    assert breaker.allow_request(5.0) is False

    # After recovery timeout, a slow half-open probe must immediately re-open the breaker.
    assert breaker.allow_request(12.5) is True
    assert breaker.state is CircuitState.HALF_OPEN
    breaker.record_outcome(12.6, latency_ms=650.0, failed=False)
    assert breaker.state is CircuitState.OPEN
    assert breaker.latency_trips == 2

    # After second recovery timeout, two fast healthy probes close and damp the EWMA state.
    assert breaker.allow_request(23.0) is True
    assert breaker.allow_request(23.1) is True
    breaker.record_outcome(23.2, latency_ms=120.0, failed=False)
    breaker.record_outcome(23.3, latency_ms=110.0, failed=False)
    assert breaker.state is CircuitState.CLOSED
    assert breaker.ewma_latency_ms <= 200.0

    with pytest.raises(ValueError):
        breaker.record_outcome(24.0, latency_ms=-1.0, failed=False)


def test_hedged_tail_latency_wins_and_respects_storm_budget() -> None:
    """Hedged requests should cut tail latency on slow primary and throttle when budget is exhausted."""
    tiers = [
        ModelTier(
            name="primary-slow",
            cost_per_1k_tokens=0.01,
            base_latency_ms=400.0,
            latency_jitter_ms=0.0,
            quality_score=0.95,
            error_rate=0.0,
            timeout_rate=0.0,
            supported_capabilities=("chat",),
        ),
        ModelTier(
            name="secondary-fast",
            cost_per_1k_tokens=0.004,
            base_latency_ms=80.0,
            latency_jitter_ms=0.0,
            quality_score=0.88,
            error_rate=0.0,
            timeout_rate=0.0,
            supported_capabilities=("chat",),
        ),
    ]
    requests = [
        RoutingRequest(
            request_id=f"hedge-{i}",
            timestamp_s=float(i),
            prompt_tokens=400,
            expected_output_tokens=200,
            latency_slo_ms=600.0,
            min_quality=0.80,
        )
        for i in range(10)
    ]

    sim = ResilientRouterSimulator(
        tiers=tiers,
        policy=RoutingPolicy(strategy="quality_first"),
        ewma_config=EwmaBreakerConfig(latency_threshold_ms=900.0),
        hedge_policy=HedgePolicy(
            enabled=True,
            hedge_delay_ms=100.0,
            hedge_budget_ratio=0.30,
        ),
        seed=7,
    )
    summary = sim.run(requests)

    assert summary.succeeded_requests == 10
    # First request triggers hedge at 100ms + 80ms = 180ms vs 400ms primary -> 220ms saved.
    assert summary.hedge_stats["hedge_wins"] >= 1
    assert summary.hedge_stats["total_latency_saved_ms"] >= 200.0
    # Budget ratio 0.30 on 10 requests caps hedges at 3, so remaining slow requests are throttled.
    assert summary.hedge_stats["hedges_triggered"] <= 3
    assert summary.hedge_stats["hedge_budget_throttled"] >= 1


def test_shadow_traffic_mirroring_and_budget_guard() -> None:
    """Shadow mirroring should evaluate candidate tier asynchronously and enforce cost caps."""
    tiers = [
        ModelTier(
            name="prod-tier",
            cost_per_1k_tokens=0.005,
            base_latency_ms=150.0,
            latency_jitter_ms=0.0,
            quality_score=0.85,
            error_rate=0.0,
            timeout_rate=0.0,
            supported_capabilities=("chat",),
        ),
        ModelTier(
            name="shadow-candidate",
            cost_per_1k_tokens=0.02,
            base_latency_ms=300.0,
            latency_jitter_ms=0.0,
            quality_score=0.96,
            error_rate=0.0,
            timeout_rate=0.0,
            supported_capabilities=("chat",),
        ),
    ]
    requests = [
        RoutingRequest(
            request_id="small-req",
            timestamp_s=1.0,
            prompt_tokens=200,
            expected_output_tokens=200,
            latency_slo_ms=500.0,
        ),
        RoutingRequest(
            request_id="expensive-req",
            timestamp_s=2.0,
            prompt_tokens=5000,
            expected_output_tokens=2000,
            latency_slo_ms=500.0,
        ),
    ]

    sim = ResilientRouterSimulator(
        tiers=tiers,
        policy=RoutingPolicy(strategy="cost_first"),
        shadow_config=ShadowMirrorConfig(
            target_tier="shadow-candidate",
            sample_rate=1.0,
            max_shadow_cost_usd=0.02,
        ),
        seed=5,
    )
    summary = sim.run(requests)
    assert summary.shadow_report is not None
    assert summary.shadow_report.total_mirrored == 2
    assert summary.shadow_report.shadow_successes == 1
    assert summary.shadow_report.shadow_skipped == 1
    assert summary.shadow_report.avg_quality_delta == pytest.approx(0.11, abs=1e-6)
    # Primary latency must remain unaffected by slower shadow tier (150ms, not 450ms).
    assert summary.latency_p99_ms == pytest.approx(150.0)

    # Unknown shadow target tier should fail fast at initialization.
    with pytest.raises(ValueError):
        ResilientRouterSimulator(
            tiers=tiers,
            shadow_config=ShadowMirrorConfig(target_tier="nonexistent-tier", sample_rate=0.5),
        )


def test_cli_bench_fast_deterministic_json_receipt(capsys: pytest.CaptureFixture[str]) -> None:
    """CLI --bench should exit 0, finish under 200ms, and print deterministic JSON receipts."""
    code1 = cli_main(["--bench", "--requests", "400", "--seed", "19"])
    assert code1 == 0
    receipt1 = json.loads(capsys.readouterr().out)

    code2 = cli_main(["--bench", "--requests", "400", "--seed", "19"])
    assert code2 == 0
    receipt2 = json.loads(capsys.readouterr().out)

    assert receipt1["benchmark"] == "routing_fallback_sim"
    assert receipt1["num_requests"] == 400
    assert receipt1["elapsed_ms"] <= 200.0
    assert receipt1["throughput_rps"] > 0.0
    assert receipt1["baseline"] == receipt2["baseline"]
    assert receipt1["resilient"] == receipt2["resilient"]
    assert receipt1["resilient"]["shadow_mirrored"] > 0

