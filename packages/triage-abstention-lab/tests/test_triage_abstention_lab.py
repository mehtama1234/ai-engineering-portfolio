"""Tests for triage_abstention_lab."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from triage_abstention_lab import (
    AbstentionCostConfig,
    TriageCase,
    compute_aurc,
    evaluate_policy,
    generate_demo_dataset,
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
