"""Tests for triage_abstention_lab."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from triage_abstention_lab import (
    AbstentionCostConfig,
    TriageCase,
    apply_temperature_scaling,
    check_subgroup_fairness,
    compute_aurc,
    compute_brier_score,
    compute_ece,
    evaluate_policy,
    fit_temperature_scaling,
    generate_demo_dataset,
    generate_risk_coverage_curve,
    optimize_thresholds,
    risk_coverage_frontier,
    wilson_upper_bound,
)
from triage_abstention_lab.cli import main


def _sample_cases() -> list[TriageCase]:
    return [
        TriageCase("c1", 0.05, 0),
        TriageCase("c2", 0.12, 0),
        TriageCase("c3", 0.25, 0),
        TriageCase("c4", 0.35, 1),  # ambiguous positive
        TriageCase("c5", 0.45, 0),  # ambiguous negative
        TriageCase("c6", 0.55, 1),  # ambiguous positive
        TriageCase("c7", 0.65, 0),  # ambiguous negative
        TriageCase("c8", 0.78, 1),
        TriageCase("c9", 0.88, 1),
        TriageCase("c10", 0.95, 1),
    ]


def test_evaluate_policy_counts_and_rates() -> None:
    cases = _sample_cases()
    metrics = evaluate_policy(cases, low_threshold=0.30, high_threshold=0.70)

    # Auto-negative: c1, c2, c3 (all label 0 -> tn=3, fn=0)
    # Abstained: c4(1), c5(0), c6(1), c7(0) -> abstained=4
    # Auto-positive: c8, c9, c10 (all label 1 -> tp=3, fp=0)
    assert metrics.tn == 3
    assert metrics.fn == 0
    assert metrics.tp == 3
    assert metrics.fp == 0
    assert metrics.abstained == 4
    assert metrics.abstained_positives == 2
    assert metrics.abstained_negatives == 2
    assert metrics.coverage == pytest.approx(0.6)
    assert metrics.missed_positive_rate == 0.0
    assert metrics.selective_accuracy == 1.0


def test_optimize_thresholds_trades_coverage_for_zero_false_negatives() -> None:
    cases = _sample_cases()
    result = optimize_thresholds(
        cases,
        max_missed_positive_rate=0.0,
        max_fp_rate=0.0,
        objective="max_coverage",
    )

    assert result.feasible is True
    assert result.best_policy is not None
    assert result.best_policy.fn == 0
    assert result.best_policy.fp == 0
    assert result.best_policy.coverage == pytest.approx(0.6)
    assert result.best_policy.abstained == 4
    assert result.aurc >= 0.0
    assert len(result.pareto_frontier) >= 2


def test_optimize_with_upper_bound_and_infeasible_constraint() -> None:
    cases = _sample_cases()
    # With only 5 positives, even 0 false negatives has Wilson upper bound > 0.05.
    ub = wilson_upper_bound(0, 5, confidence=0.95)
    assert ub > 0.25

    infeasible = optimize_thresholds(
        cases,
        max_missed_positive_rate=0.05,
        min_coverage=0.5,
        use_upper_bound=True,
        confidence=0.95,
    )
    assert infeasible.feasible is False
    assert infeasible.best_policy is None


def test_min_cost_objective_improves_over_no_abstention_baseline() -> None:
    cases = generate_demo_dataset(seed=7, n_cases=140)
    high_fn_cost = AbstentionCostConfig(fn_cost=25.0, fp_cost=4.0, abstention_cost=1.0)
    result = optimize_thresholds(
        cases,
        max_missed_positive_rate=0.10,
        objective="min_cost",
        cost_config=high_fn_cost,
    )

    assert result.feasible is True
    assert result.best_policy is not None
    assert result.best_policy.expected_cost <= result.baseline_no_abstention.expected_cost

    frontier = risk_coverage_frontier(cases, cost_config=high_fn_cost)
    coverages = [p.coverage for p in frontier]
    assert coverages == sorted(coverages)
    assert 0.0 <= compute_aurc(frontier) <= 1.0


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError):
        TriageCase("bad-score", 1.2, 1)
    with pytest.raises(ValueError):
        TriageCase("bad-label", 0.5, 2)
    with pytest.raises(ValueError):
        evaluate_policy(_sample_cases(), low_threshold=0.8, high_threshold=0.2)
    with pytest.raises(ValueError):
        optimize_thresholds([], max_missed_positive_rate=0.05)


def test_cli_demo_and_input_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--demo", "--seed", "42", "--n-cases", "100", "--max-fn-rate", "0.05"])
    assert exit_code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["mode"] == "optimize"
    assert out["result"]["feasible"] is True
    assert out["result"]["best_policy"]["missed_positive_rate"] <= 0.05

    input_file = tmp_path / "cases.json"
    input_file.write_text(
        json.dumps([c.to_dict() for c in _sample_cases()]),
        encoding="utf-8",
    )
    eval_code = main(["--input", str(input_file), "--evaluate", "0.3", "0.7"])
    assert eval_code == 0
    eval_out = json.loads(capsys.readouterr().out)
    assert eval_out["mode"] == "evaluate"
    assert eval_out["metrics"]["coverage"] == pytest.approx(0.6)


def test_risk_coverage_curve_and_adversarial_ranking() -> None:
    cases = _sample_cases()
    curve = generate_risk_coverage_curve(cases, pivot=0.5)

    assert len(curve.points) >= 2
    coverages = [p.coverage for p in curve.points]
    assert coverages == sorted(coverages)
    assert curve.points[-1].coverage == pytest.approx(1.0)
    assert curve.aurc >= curve.optimal_aurc >= 0.0
    assert curve.e_aurc == pytest.approx(curve.aurc - curve.optimal_aurc, abs=1e-5)

    # Fixed grid sampling produces requested point count (or fewer if n < num_points).
    grid_curve = generate_risk_coverage_curve(cases, num_points=5, pivot=0.5)
    assert len(grid_curve.points) == 5
    assert grid_curve.points[-1].coverage == pytest.approx(1.0)

    # Adversarial case: highest-confidence predictions are all wrong -> large E-AURC.
    adversarial = [
        TriageCase("a1", 0.99, 0),
        TriageCase("a2", 0.01, 1),
        TriageCase("a3", 0.52, 1),
        TriageCase("a4", 0.48, 0),
    ]
    adv_curve = generate_risk_coverage_curve(adversarial, pivot=0.5)
    assert adv_curve.points[0].selective_risk == pytest.approx(1.0)
    assert adv_curve.e_aurc > 0.3

    with pytest.raises(ValueError):
        generate_risk_coverage_curve([], pivot=0.5)
    with pytest.raises(ValueError):
        generate_risk_coverage_curve(cases, num_points=1)


def test_temperature_scaling_improves_overconfident_calibration() -> None:
    # Build systematically overconfident probabilities (true p ~ 0.65/0.35, reported 0.95/0.05).
    cases: list[TriageCase] = []
    for i in range(100):
        is_high = i < 50
        if is_high:
            label = 1 if i < 34 else 0  # 68% positive rate, but reported 0.96
            score = 0.96
        else:
            label = 1 if (i - 50) < 16 else 0  # 32% positive rate, but reported 0.04
            score = 0.04
        cases.append(TriageCase(f"cal-{i}", score, label))

    raw_brier = compute_brier_score(cases)
    raw_cal = compute_ece(cases, n_bins=10)
    assert raw_cal.brier_score == pytest.approx(raw_brier)
    assert raw_cal.ece > 0.2

    res = fit_temperature_scaling(cases, n_bins=10)
    assert res.temperature > 1.5
    assert res.after.nll < res.before.nll
    assert res.after.ece < res.before.ece
    assert res.after.brier_score < res.before.brier_score
    assert res.nll_reduction > 0.0
    assert len(res.calibrated_cases) == len(cases)

    # Edge case: boundary probabilities 0.0 and 1.0 stay finite and within [0, 1].
    extreme = [TriageCase("e1", 0.0, 0), TriageCase("e2", 1.0, 1)]
    scaled = apply_temperature_scaling(extreme, temperature=2.0)
    assert all(0.0 <= c.score <= 1.0 for c in scaled)

    with pytest.raises(ValueError):
        apply_temperature_scaling(extreme, temperature=0.0)
    with pytest.raises(ValueError):
        compute_ece(extreme, n_bins=0)


def test_subgroup_fairness_disparity_checker() -> None:
    # Group A has zero missed positives; Group B has high false-negative rate below low_threshold.
    cases = [
        TriageCase("a1", 0.10, 0),
        TriageCase("a2", 0.20, 0),
        TriageCase("a3", 0.85, 1),
        TriageCase("a4", 0.90, 1),
        TriageCase("b1", 0.10, 1),  # missed positive
        TriageCase("b2", 0.15, 1),  # missed positive
        TriageCase("b3", 0.50, 0),  # abstained
        TriageCase("b4", 0.85, 1),
    ]
    group_map = {
        "a1": "group_a",
        "a2": "group_a",
        "a3": "group_a",
        "a4": "group_a",
        "b1": "group_b",
        "b2": "group_b",
        "b3": "group_b",
        "b4": "group_b",
    }

    report = check_subgroup_fairness(
        cases,
        group_map,
        low_threshold=0.30,
        high_threshold=0.70,
        max_fn_disparity=0.10,
        max_coverage_disparity=0.15,
    )
    assert report.passes_thresholds is False
    assert report.fn_rate_disparity > 0.5
    assert report.coverage_disparity == pytest.approx(0.25)
    assert report.worst_fn_group == "group_b"
    assert report.worst_coverage_group == "group_b"
    assert len(report.violations) == 2

    # Also supports parallel sequence of group labels and passes when thresholds are relaxed.
    seq_report = check_subgroup_fairness(
        cases,
        ["group_a"] * 4 + ["group_b"] * 4,
        low_threshold=0.30,
        high_threshold=0.70,
        max_fn_disparity=0.80,
        max_coverage_disparity=0.30,
    )
    assert seq_report.passes_thresholds is True
    assert seq_report.violations == ()

    with pytest.raises(ValueError):
        check_subgroup_fairness(
            cases,
            {"a1": "group_a"},
            low_threshold=0.30,
            high_threshold=0.70,
        )
    with pytest.raises(ValueError):
        check_subgroup_fairness(
            cases,
            ["group_a"],
            low_threshold=0.30,
            high_threshold=0.70,
        )


def test_cli_bench_outputs_deterministic_receipts(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--bench", "--seed", "42", "--n-cases", "400"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)

    assert payload["mode"] == "bench"
    assert payload["seed"] == 42
    assert payload["n_cases"] == 400
    assert payload["elapsed_ms"] >= 0.0
    assert payload["receipts"]["risk_coverage"]["num_points"] == 20
    assert payload["receipts"]["calibration"]["fitted_temperature"] > 1.0
    assert payload["receipts"]["calibration"]["nll_reduction"] > 0.0
    assert payload["receipts"]["fairness"]["num_subgroups"] == 4
    assert payload["receipts"]["threshold_optimization"]["evaluated_candidates"] > 0

