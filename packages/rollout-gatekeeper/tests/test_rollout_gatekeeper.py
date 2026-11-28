"""Tests for rollout_gatekeeper."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rollout_gatekeeper import (
    BernoulliSPRT,
    BlastRadiusSchedule,
    BlastRadiusStep,
    CanaryObservation,
    GateAction,
    GuardrailRule,
    RolloutGatekeeper,
    RolloutStage,
    SPRTCanaryEngine,
    SPRTConfig,
    SPRTVerdict,
    TelemetryWindow,
    __version__,
    wilson_interval,
)
from rollout_gatekeeper.cli import main


def test_shadow_promotes_to_canary_when_all_bounds_clear() -> None:
    gatekeeper = RolloutGatekeeper()
    window = TelemetryWindow(
        stage=RolloutStage.SHADOW,
        sample_count=400,
        quality_passes=384,
        override_count=16,
        critical_error_count=0,
        latency_p95_ms=480.0,
        baseline_quality=0.95,
        shadow_agreement_count=380,
    )
    decision = gatekeeper.evaluate(window)

    assert decision.action == GateAction.PROMOTE
    assert decision.recommended_stage == RolloutStage.CANARY
    assert decision.current_traffic_percent == 0.0
    assert decision.recommended_traffic_percent == 5.0
    assert all(check.status == "pass" for check in decision.checks)


def test_canary_holds_when_confidence_bound_is_not_yet_clear() -> None:
    gatekeeper = RolloutGatekeeper()
    # Point quality is 0.93 (> 0.92 floor) and sample count meets 300,
    # but the 95% Wilson lower bound at 279/300 is ~0.895 < 0.92.
    window = TelemetryWindow(
        stage=RolloutStage.CANARY,
        sample_count=300,
        quality_passes=279,
        override_count=10,
        critical_error_count=0,
        latency_p95_ms=500.0,
        baseline_quality=0.93,
    )
    decision = gatekeeper.evaluate(window)

    assert decision.action == GateAction.HOLD
    assert decision.recommended_stage == RolloutStage.CANARY
    quality_check = next(c for c in decision.checks if c.metric == "quality_score")
    assert quality_check.status == "warn"
    assert quality_check.bound_value < quality_check.threshold


def test_phased_stage_rolls_back_on_override_breach() -> None:
    gatekeeper = RolloutGatekeeper()
    # PHASED_25 max_override_rate is 0.06; 54/600 = 0.09 (> 0.06, <= 0.12 freeze limit)
    window = TelemetryWindow(
        stage=RolloutStage.PHASED_25,
        sample_count=600,
        quality_passes=582,
        override_count=54,
        critical_error_count=0,
        latency_p95_ms=520.0,
        baseline_quality=0.96,
    )
    decision = gatekeeper.evaluate(window)

    assert decision.action == GateAction.ROLLBACK
    assert decision.recommended_stage == RolloutStage.CANARY
    assert decision.recommended_traffic_percent == 5.0


def test_live_critical_error_spike_triggers_emergency_freeze() -> None:
    gatekeeper = RolloutGatekeeper()
    # PHASED_50 max_critical_error_rate is 0.001; freeze limit is 0.002.
    # 5/500 = 0.01 triggers FREEZE even before min_samples (800) is reached.
    window = TelemetryWindow(
        stage=RolloutStage.PHASED_50,
        sample_count=500,
        quality_passes=490,
        override_count=10,
        critical_error_count=5,
        latency_p95_ms=450.0,
        baseline_quality=0.96,
    )
    decision = gatekeeper.evaluate(window)

    assert decision.action == GateAction.FREEZE
    assert decision.recommended_stage == RolloutStage.SHADOW
    assert decision.recommended_traffic_percent == 0.0


def test_empty_window_holds_and_invalid_inputs_raise() -> None:
    gatekeeper = RolloutGatekeeper()
    empty = TelemetryWindow(
        stage=RolloutStage.CANARY,
        sample_count=0,
        quality_passes=0,
        override_count=0,
        critical_error_count=0,
        latency_p95_ms=0.0,
        baseline_quality=0.95,
    )
    decision = gatekeeper.evaluate(empty)
    assert decision.action == GateAction.HOLD
    assert decision.metrics_summary["quality_rate"] is None

    assert wilson_interval(0, 0) == (0.0, 1.0)
    with pytest.raises(ValueError):
        TelemetryWindow(
            stage=RolloutStage.CANARY,
            sample_count=10,
            quality_passes=11,
            override_count=0,
            critical_error_count=0,
            latency_p95_ms=100.0,
            baseline_quality=0.9,
        )


def test_cli_demo_and_json_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert __version__ == "0.1.0"

    rc = main(["--demo"])
    assert rc == 0
    demo_payload = json.loads(capsys.readouterr().out)
    assert demo_payload["window_count"] == 3
    assert demo_payload["action_counts"]["promote"] == 2
    assert demo_payload["action_counts"]["rollback"] == 1
    assert demo_payload["final_recommended_stage"] == "canary"

    sample_file = tmp_path / "window.json"
    sample_file.write_text(
        json.dumps(
            {
                "stage": "canary",
                "sample_count": 500,
                "quality_passes": 485,
                "override_count": 15,
                "critical_error_count": 0,
                "latency_p95_ms": 490.0,
                "baseline_quality": 0.96,
            }
        ),
        encoding="utf-8",
    )
    rc_file = main(["--input-json", str(sample_file)])
    assert rc_file == 0
    file_payload = json.loads(capsys.readouterr().out)
    assert file_payload["action"] == "promote"
    assert file_payload["recommended_stage"] == "phased_25"


def test_sprt_canary_promotes_through_blast_radius_schedule_with_soak_gate() -> None:
    schedule = BlastRadiusSchedule(
        steps=(
            BlastRadiusStep("canary_1", 1.0, min_samples=100, max_samples=2000, soak_seconds=60.0),
            BlastRadiusStep("canary_25", 25.0, min_samples=100, max_samples=2000, soak_seconds=30.0),
            BlastRadiusStep("full_100", 100.0, min_samples=100, max_samples=2000, soak_seconds=0.0),
        )
    )
    engine = SPRTCanaryEngine(
        sprt_config=SPRTConfig(p0=0.01, p1=0.05, alpha=0.01, beta=0.05),
        schedule=schedule,
        guardrails=(
            GuardrailRule(name="latency_p95_ms", threshold=500.0, comparator="le"),
        ),
    )

    # First batch clears SPRT H0 (0/200 errors), but soak timer is only 20s < 60s -> HOLD.
    d1 = engine.ingest(
        CanaryObservation(
            trials=200,
            events=0,
            elapsed_seconds=20.0,
            guardrails={"latency_p95_ms": 420.0},
        )
    )
    assert d1.sprt.verdict == SPRTVerdict.ACCEPT_H0
    assert d1.action == GateAction.HOLD
    assert d1.step_name == "canary_1"

    # Second batch finishes soak time -> PROMOTE to canary_25.
    d2 = engine.ingest(
        CanaryObservation(
            trials=20,
            events=0,
            elapsed_seconds=45.0,
            guardrails={"latency_p95_ms": 430.0},
        )
    )
    assert d2.action == GateAction.PROMOTE
    assert d2.next_step_name == "canary_25"
    assert d2.next_traffic_percent == 25.0

    # Promote from canary_25 to full_100.
    d3 = engine.ingest(
        CanaryObservation(
            trials=200,
            events=0,
            elapsed_seconds=35.0,
            guardrails={"latency_p95_ms": 440.0},
        )
    )
    assert d3.action == GateAction.PROMOTE
    assert d3.next_step_name == "full_100"
    assert d3.next_traffic_percent == 100.0

    # Verify completion at full_100.
    d4 = engine.ingest(
        CanaryObservation(
            trials=200,
            events=0,
            elapsed_seconds=10.0,
            guardrails={"latency_p95_ms": 445.0},
        )
    )
    assert d4.action == GateAction.HOLD
    assert engine.is_completed is True
    assert engine.snapshot()["max_traffic_exposed"] == 100.0


def test_sprt_canary_auto_rollback_contains_blast_radius_and_halts_until_reset() -> None:
    engine = SPRTCanaryEngine(
        sprt_config=SPRTConfig(p0=0.01, p1=0.05, alpha=0.01, beta=0.05),
    )

    # 10% error rate (20/200) rapidly crosses Wald's upper bound A -> ROLLBACK to 0%.
    decision = engine.ingest(CanaryObservation(trials=200, events=20, elapsed_seconds=30.0))
    assert decision.sprt.verdict == SPRTVerdict.ACCEPT_H1
    assert decision.action == GateAction.ROLLBACK
    assert decision.next_traffic_percent == 0.0
    assert engine.is_terminated is True
    assert engine.snapshot()["max_traffic_exposed"] == 1.0

    # Subsequent ticks stay halted until reset().
    halted = engine.ingest(CanaryObservation(trials=50, events=0, elapsed_seconds=30.0))
    assert halted.action == GateAction.ROLLBACK
    assert halted.next_traffic_percent == 0.0

    engine.reset()
    assert engine.is_terminated is False
    assert engine.snapshot()["ticks"] == 0


def test_guardrail_debounce_and_hard_circuit_breaker_freeze() -> None:
    guardrails = (
        GuardrailRule(
            name="latency_p95_ms",
            threshold=500.0,
            comparator="le",
            hard_rollback_threshold=1000.0,
            consecutive_breaches_to_rollback=2,
        ),
        GuardrailRule(
            name="quality_score",
            threshold=0.92,
            comparator="ge",
            hard_rollback_threshold=0.80,
            consecutive_breaches_to_rollback=1,
        ),
    )
    engine = SPRTCanaryEngine(
        sprt_config=SPRTConfig(p0=0.01, p1=0.05),
        guardrails=guardrails,
    )

    # Single soft breach on latency_p95_ms holds (debounce = 2).
    d1 = engine.ingest(
        CanaryObservation(
            trials=40,
            events=0,
            guardrails={"latency_p95_ms": 650.0, "quality_score": 0.96},
        )
    )
    assert d1.action == GateAction.HOLD
    assert d1.guardrail_results[0].consecutive_breaches == 1

    # Recovery resets consecutive breach streak to 0.
    d2 = engine.ingest(
        CanaryObservation(
            trials=40,
            events=0,
            guardrails={"latency_p95_ms": 450.0, "quality_score": 0.96},
        )
    )
    assert d2.action == GateAction.HOLD
    assert d2.guardrail_results[0].consecutive_breaches == 0

    # Hard circuit breaker breach on latency_p95_ms (> 1000ms) immediately freezes to 0%.
    d3 = engine.ingest(
        CanaryObservation(
            trials=40,
            events=0,
            guardrails={"latency_p95_ms": 1250.0, "quality_score": 0.96},
        )
    )
    assert d3.action == GateAction.FREEZE
    assert d3.next_traffic_percent == 0.0
    assert engine.is_terminated is True


def test_sprt_edge_and_adversarial_inputs() -> None:
    # Invalid SPRT configs
    with pytest.raises(ValueError):
        SPRTConfig(p0=0.05, p1=0.05)
    with pytest.raises(ValueError):
        SPRTConfig(p0=0.05, p1=0.01)
    with pytest.raises(ValueError):
        SPRTConfig(alpha=0.5)

    # Non-monotonic blast-radius schedule rejected
    with pytest.raises(ValueError):
        BlastRadiusSchedule(
            steps=(
                BlastRadiusStep("high", 50.0),
                BlastRadiusStep("low", 10.0),
            )
        )

    # Inconclusive max_samples handling when observed rate sits between p0 and p1
    sprt = BernoulliSPRT(
        SPRTConfig(p0=0.01, p1=0.05, alpha=0.001, beta=0.001, min_samples=10, max_samples=50)
    )
    s0 = sprt.update(0, 0)
    assert s0.verdict == SPRTVerdict.CONTINUE
    assert s0.observed_rate == 0.0

    s_final = sprt.update(50, 1)  # 2% rate sits in indifference zone -> hits max_samples
    assert s_final.verdict == SPRTVerdict.INCONCLUSIVE_MAX_SAMPLES

    # Step-back rollback mode (rollback_to_zero=False) steps down from canary_25 -> canary_1
    schedule = BlastRadiusSchedule(
        steps=(
            BlastRadiusStep("canary_1", 1.0, min_samples=50, max_samples=500, soak_seconds=0.0),
            BlastRadiusStep("canary_25", 25.0, min_samples=50, max_samples=500, soak_seconds=0.0),
        )
    )
    engine = SPRTCanaryEngine(
        sprt_config=SPRTConfig(p0=0.01, p1=0.05),
        schedule=schedule,
        rollback_to_zero=False,
    )
    promo = engine.ingest(CanaryObservation(trials=200, events=0))
    assert promo.action == GateAction.PROMOTE
    assert engine.current_step.name == "canary_25"

    rb = engine.ingest(CanaryObservation(trials=200, events=20))
    assert rb.action == GateAction.ROLLBACK
    assert rb.next_step_name == "canary_1"
    assert rb.next_traffic_percent == 1.0
    assert engine.is_terminated is False


def test_cli_bench_emits_deterministic_receipts(
    capsys: pytest.CaptureFixture[str],
) -> None:
    rc = main(["--bench"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)

    assert payload["benchmark"] == "sprt_canary_engine"
    assert payload["total_batches_processed"] > 0
    assert payload["elapsed_ms"] < 2000.0
    assert payload["healthy_scenario"]["full_promotion_rate"] >= 0.95
    assert payload["degraded_scenario"]["auto_rollback_rate"] >= 0.95
    assert payload["guardrail_circuit_breaker"]["freeze_detection_rate"] == 1.0
