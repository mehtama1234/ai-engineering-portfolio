"""Tests for sim2real-envelope."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sim2real_envelope import (
    DomainBounds,
    EnvelopeThresholds,
    NominalParameters,
    OperatingPoint,
    analyze_dr_coverage,
    build_demo_envelope,
    build_failure_boundary_grid,
    compare_envelopes,
    fit_mahalanobis_detector,
    generate_grid_unit_points,
    generate_halton_unit_points,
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


def test_dr_coverage_analyzer_halton_vs_clustered_and_oob() -> None:
    bounds = DomainBounds(
        friction_range=(0.4, 1.2),
        mass_range=(1.2, 2.8),
        latency_ms_range=(5.0, 45.0),
    )
    f_lo, f_hi = bounds.friction_range
    m_lo, m_hi = bounds.mass_range
    l_lo, l_hi = bounds.latency_ms_range

    halton_points = [
        OperatingPoint(
            f"h-{i}",
            f_lo + uf * (f_hi - f_lo),
            m_lo + um * (m_hi - m_lo),
            l_lo + ul * (l_hi - l_lo),
            0.95,
            0.05,
            0.50,
        )
        for i, (uf, um, ul) in enumerate(generate_halton_unit_points(64))
    ]
    clustered_points = [
        OperatingPoint(f"c-{i}", 0.45 + 0.002 * i, 1.25, 6.0 + 0.05 * i, 0.95, 0.05, 0.50)
        for i in range(10)
    ] + [
        OperatingPoint("oob-1", 1.8, 4.0, 90.0, 0.50, 0.30, 1.10),
    ]

    halton_report = analyze_dr_coverage(
        halton_points, bounds, bins_per_axis=3, reference_samples=64, reference_mode="halton"
    )
    grid_report = analyze_dr_coverage(
        halton_points, bounds, bins_per_axis=3, reference_samples=27, reference_mode="grid"
    )
    clustered_report = analyze_dr_coverage(
        clustered_points, bounds, bins_per_axis=3, reference_samples=64, reference_mode="halton"
    )

    assert halton_report.out_of_bounds_count == 0
    assert halton_report.cell_coverage_ratio > clustered_report.cell_coverage_ratio
    assert halton_report.uniformity_score > clustered_report.uniformity_score
    assert halton_report.max_fill_distance < clustered_report.max_fill_distance
    assert grid_report.reference_mode == "grid"
    assert grid_report.reference_sample_count == 27
    assert clustered_report.out_of_bounds_count == 1
    assert clustered_report.in_bounds_count == 10
    assert len(generate_grid_unit_points(2)) == 8


def test_mahalanobis_detector_flags_ood_and_handles_collinear_reference() -> None:
    bounds = DomainBounds((0.5, 1.1), (1.5, 2.5), (5.0, 25.0))
    f_lo, f_hi = bounds.friction_range
    m_lo, m_hi = bounds.mass_range
    l_lo, l_hi = bounds.latency_ms_range

    ref_points = [
        OperatingPoint(
            f"ref-{i}",
            f_lo + uf * (f_hi - f_lo),
            m_lo + um * (m_hi - m_lo),
            l_lo + ul * (l_hi - l_lo),
            0.95,
            0.05,
            0.55,
        )
        for i, (uf, um, ul) in enumerate(generate_halton_unit_points(48))
    ]
    detector = fit_mahalanobis_detector(ref_points)

    in_env = OperatingPoint("in-env", 0.80, 2.0, 15.0, 0.94, 0.06, 0.56)
    ood_lat = OperatingPoint("ood-lat", 0.80, 2.0, 75.0, 0.30, 0.40, 1.20)
    ood_fric = OperatingPoint("ood-fric", 2.40, 2.0, 15.0, 0.40, 0.35, 1.10)

    report = detector.detect([in_env, ood_lat, ood_fric])
    assert report.out_of_envelope_count == 2
    assert report.flagged_point_ids == ("ood-lat", "ood-fric")
    scores_by_id = {s.point_id: s for s in report.scores}
    assert not scores_by_id["in-env"].is_out_of_envelope
    assert scores_by_id["in-env"].chi2_p_value > 0.1
    assert scores_by_id["ood-lat"].dominant_z_axis == "latency_ms"
    assert scores_by_id["ood-lat"].chi2_p_value < 1e-4
    assert scores_by_id["ood-fric"].dominant_z_axis == "friction"

    # Adversarial collinear / constant-axis reference set must not fail inversion.
    collinear_ref = [
        OperatingPoint("col-1", 0.6, 2.0, 10.0, 0.95, 0.05, 0.5),
        OperatingPoint("col-2", 0.8, 2.0, 10.0, 0.96, 0.04, 0.5),
        OperatingPoint("col-3", 1.0, 2.0, 10.0, 0.94, 0.06, 0.5),
    ]
    collinear_detector = fit_mahalanobis_detector(collinear_ref)
    off_axis = OperatingPoint("off-mass", 0.8, 3.5, 10.0, 0.60, 0.25, 0.9)
    off_score = collinear_detector.score_point(off_axis)
    assert off_score.is_out_of_envelope
    assert off_score.dominant_z_axis == "mass"


def test_failure_boundary_grid_identifies_boundary_and_critical_axis() -> None:
    bounds = DomainBounds((0.4, 1.2), (1.2, 2.8), (5.0, 45.0))
    f_lo, f_hi = bounds.friction_range
    m_lo, m_hi = bounds.mass_range
    l_lo, l_hi = bounds.latency_ms_range

    # Populate a 3x3x3 lattice where latency_ms >= 30ms fails (top slice) and lower latency passes.
    grid_pts: list[OperatingPoint] = []
    for idx, (uf, um, ul) in enumerate(generate_grid_unit_points(3)):
        f = f_lo + uf * (f_hi - f_lo)
        m = m_lo + um * (m_hi - m_lo)
        lat = l_lo + ul * (l_hi - l_lo)
        passing = lat < 30.0
        grid_pts.append(
            OperatingPoint(
                f"g-{idx}",
                f,
                m,
                lat,
                0.94 if passing else 0.55,
                0.06 if passing else 0.30,
                0.55 if passing else 1.15,
            )
        )

    report = build_failure_boundary_grid(grid_pts, bounds=bounds, bins_per_axis=3)
    assert report.total_cells == 27
    assert report.unexplored_cells == 0
    assert report.fail_cells == 9
    assert report.boundary_cells == 9
    assert report.pass_cells == 9
    assert report.critical_axis == "latency_ms"
    assert report.axis_transition_counts["latency_ms"] == 9
    assert report.axis_transition_counts["friction"] == 0
    assert report.axis_transition_counts["mass"] == 0

    # Auto-inferred bounds on a single constant point must not fail.
    single_report = build_failure_boundary_grid(
        [OperatingPoint("solo", 0.8, 2.0, 10.0, 0.95, 0.05, 0.5)], bins_per_axis=2
    )
    assert single_report.total_cells == 8
    assert single_report.pass_cells == 1
    assert single_report.unexplored_cells == 7


def test_cli_bench_emits_fast_json_receipt(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--bench", "--compact"])
    assert exit_code == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "sim2real-envelope-scale"
    assert receipt["sim_points"] == 200
    assert receipt["real_points"] == 200
    assert receipt["elapsed_ms"] < 200.0
    assert receipt["points_per_second"] > 0.0
    assert receipt["mahalanobis_out_of_envelope_count"] >= 2
    assert receipt["boundary_cells"] > 0
    assert receipt["coverage_cell_ratio"] > 0.5

