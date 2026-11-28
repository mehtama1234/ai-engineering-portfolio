"""Tests for sim2real-envelope."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sim2real_envelope import (
    EnvelopeThresholds,
    NominalParameters,
    OperatingPoint,
    build_demo_envelope,
    compare_envelopes,
    load_envelope_from_dict,
)
from sim2real_envelope.cli import main


def test_identical_envelopes_pass_with_zero_gap() -> None:
    sim_points = [
        OperatingPoint("p1", 0.6, 1.5, 5.0, 0.96, 0.05, 0.50),
        OperatingPoint("p2", 0.8, 2.0, 10.0, 0.98, 0.04, 0.55),
        OperatingPoint("p3", 1.0, 2.5, 15.0, 0.94, 0.06, 0.65),
    ]
    report = compare_envelopes(sim_points, sim_points)

    assert report.verdict == "PASS"
    assert report.sim_coverage == 1.0
    assert report.real_coverage == 1.0
    assert report.safe_transfer_rate == 1.0
    assert report.coverage_shrinkage == 0.0
    assert report.volume_retention_ratio == 1.0
    assert report.mean_success_gap == 0.0
    assert report.max_success_gap == 0.0


def test_latency_shift_identified_as_dominant_axis() -> None:
    sim_points, real_points, nominal, thresholds = build_demo_envelope()
    report = compare_envelopes(
        sim_points,
        real_points,
        nominal=nominal,
        thresholds=thresholds,
    )

    assert report.sim_coverage == 1.0
    assert report.real_coverage < report.sim_coverage
    assert report.coverage_shrinkage > 0.25
    assert report.dominant_shift_axis == "latency_ms"
    assert report.worst_case_point.real_point_id == "real-combo-1"
    assert report.verdict == "DEGRADED"
    assert len(report.axis_sensitivities) == 3


def test_severe_degradation_triggers_fail_verdict() -> None:
    sim_points = [
        OperatingPoint("s1", 0.8, 2.0, 10.0, 0.95, 0.05, 0.50),
        OperatingPoint("s2", 0.5, 2.5, 25.0, 0.90, 0.08, 0.65),
    ]
    real_points = [
        OperatingPoint("r1", 0.8, 2.0, 10.0, 0.55, 0.28, 0.92),
        OperatingPoint("r2", 0.5, 2.5, 25.0, 0.40, 0.35, 1.15),
    ]
    report = compare_envelopes(
        sim_points,
        real_points,
        nominal=NominalParameters(0.8, 2.0, 10.0),
        thresholds=EnvelopeThresholds(),
    )

    assert report.verdict == "FAIL"
    assert report.safe_transfer_rate == 0.0
    assert report.coverage_shrinkage == 1.0
    assert report.volume_retention_ratio == 0.0


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="friction must be positive"):
        OperatingPoint("bad", 0.0, 2.0, 10.0, 0.9, 0.05, 0.5)

    with pytest.raises(ValueError, match="success_rate must be in"):
        OperatingPoint("bad", 0.8, 2.0, 10.0, 1.2, 0.05, 0.5)

    valid = [OperatingPoint("ok", 0.8, 2.0, 10.0, 0.9, 0.05, 0.5)]
    with pytest.raises(ValueError, match="sim_points"):
        compare_envelopes([], valid)
    with pytest.raises(ValueError, match="real_points"):
        compare_envelopes(valid, [])


def test_cli_demo_and_input_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--demo", "--compact"])
    assert exit_code == 0
    captured = capsys.readouterr()
    demo_data = json.loads(captured.out)
    assert demo_data["dominant_shift_axis"] == "latency_ms"
    assert demo_data["sim_point_count"] == 8
    assert len(demo_data["point_gaps"]) == 8

    payload = {
        "nominal": {"friction": 0.8, "mass": 2.0, "latency_ms": 10.0},
        "sim_points": [
            {
                "point_id": "s1",
                "friction": 0.8,
                "mass": 2.0,
                "latency_ms": 10.0,
                "success_rate": 0.96,
                "tracking_error": 0.05,
                "control_effort": 0.5,
            }
        ],
        "real_points": [
            {
                "point_id": "r1",
                "friction": 0.78,
                "mass": 2.05,
                "latency_ms": 12.0,
                "success_rate": 0.93,
                "tracking_error": 0.06,
                "control_effort": 0.55,
            }
        ],
    }
    sim_pts, real_pts, nom, thresh = load_envelope_from_dict(payload)
    assert len(sim_pts) == 1 and len(real_pts) == 1
    assert nom.friction == 0.8 and thresh.min_success_rate == 0.85

    input_file = tmp_path / "envelope.json"
    input_file.write_text(json.dumps(payload), encoding="utf-8")

    exit_code = main(["--input", str(input_file)])
    assert exit_code == 0
    file_data = json.loads(capsys.readouterr().out)
    assert file_data["verdict"] == "PASS"
    assert file_data["safe_transfer_rate"] == 1.0
