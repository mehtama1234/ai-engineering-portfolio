"""Tests for rollout_gatekeeper."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rollout_gatekeeper import (
    GateAction,
    RolloutGatekeeper,
    RolloutStage,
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
