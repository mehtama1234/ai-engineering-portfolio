"""Tests for routing_fallback_sim core routing, circuit breakers, SLOs, and CLI."""

from __future__ import annotations

import json
import pytest

from routing_fallback_sim import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitState,
    FaultWindow,
    ModelRouterSimulator,
    ModelTier,
    RoutingPolicy,
    RoutingRequest,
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
