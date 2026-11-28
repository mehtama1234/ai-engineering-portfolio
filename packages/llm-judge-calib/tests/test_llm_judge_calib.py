"""Tests for llm_judge_calib core logic, edge cases, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from llm_judge_calib import (
    CalibrationConfig,
    PositionSwapPair,
    RubricJudgment,
    calibrate_judge,
    cohen_kappa,
    diagnose_verbosity_bias,
    evaluate_multi_rater_agreement,
    evaluate_position_swap_bias,
    fit_monotonic_mapping,
    krippendorff_alpha,
    quadratic_weighted_kappa,
)
from llm_judge_calib.cli import main


def test_perfect_agreement_passes_all_gates() -> None:
    judgments = [
        RubricJudgment(f"item-{i}", score, score, group="a" if i % 2 == 0 else "b", is_anchor=(i < 3))
        for i, score in enumerate([1, 2, 3, 4, 5, 1, 2, 3, 4, 5])
    ]
    report = calibrate_judge(judgments)
    assert report.passed is True
    assert report.failures == []
    assert report.agreement.cohen_kappa == 1.0
    assert report.agreement.quadratic_weighted_kappa == 1.0
    assert report.bias.mean_bias == 0.0
    assert report.anchor_drift.drifted is False
    assert report.anchor_drift.anchor_count == 3


def test_detects_verbosity_and_subgroup_bias_and_recalibrates() -> None:
    # Judge consistently inflates scores by +1 on verbose responses.
    judgments = [
        RubricJudgment("c1", 1, 1, group="concise", response_length=100),
        RubricJudgment("c2", 2, 2, group="concise", response_length=110),
        RubricJudgment("c3", 3, 3, group="concise", response_length=120),
        RubricJudgment("c4", 4, 4, group="concise", response_length=130),
        RubricJudgment("v1", 1, 2, group="verbose", response_length=500),
        RubricJudgment("v2", 2, 3, group="verbose", response_length=540),
        RubricJudgment("v3", 3, 4, group="verbose", response_length=580),
        RubricJudgment("v4", 4, 5, group="verbose", response_length=620),
    ]
    report = calibrate_judge(judgments)
    assert report.passed is False
    assert "global_lenient_bias" in report.bias.flags
    assert "subgroup_bias_gap" in report.bias.flags
    assert "verbosity_bias" in report.bias.flags
    assert report.bias.group_bias["concise"] == 0.0
    assert report.bias.group_bias["verbose"] == 1.0
    assert report.bias.verbosity_correlation is not None
    assert report.bias.verbosity_correlation > 0.8

    # Fit monotonic mapping on a globally shifted judge (+1 everywhere) and verify QWK improves.
    shifted = [
        RubricJudgment(f"s{i}", h, min(5, h + 1))
        for i, h in enumerate([1, 1, 2, 2, 3, 3, 4, 4])
    ]
    mapping = fit_monotonic_mapping(shifted, scale_min=1, scale_max=5)
    assert mapping[2] == 1
    assert mapping[3] == 2
    assert mapping[4] == 3
    assert mapping[5] == 4
    shifted_report = calibrate_judge(shifted)
    assert shifted_report.post_mapping_qwk > shifted_report.agreement.quadratic_weighted_kappa


def test_anchor_drift_and_baseline_delta() -> None:
    judgments = [
        RubricJudgment("a1", 3, 4, is_anchor=True, expected_anchor_score=3),
        RubricJudgment("a2", 4, 5, is_anchor=True, expected_anchor_score=4),
        RubricJudgment("n1", 1, 1),
        RubricJudgment("n2", 2, 2),
        RubricJudgment("n3", 5, 5),
    ]
    baseline = {"a1": 3, "a2": 4}
    report = calibrate_judge(judgments, baseline_anchors=baseline)
    assert report.anchor_drift.drifted is True
    assert report.anchor_drift.anchor_mean_shift == 1.0
    assert report.anchor_drift.baseline_shift_delta == 1.0
    assert report.anchor_drift.drifted_item_ids == ["a1", "a2"]
    assert any("anchor_drift" in f for f in report.failures)


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        calibrate_judge([])

    with pytest.raises(ValueError, match="Duplicate item_id"):
        calibrate_judge([RubricJudgment("dup", 2, 2), RubricJudgment("dup", 3, 3)])

    with pytest.raises(ValueError, match="outside"):
        calibrate_judge([RubricJudgment("bad", 6, 3)], CalibrationConfig(scale_min=1, scale_max=5))

    # Constant-score edge case for kappa functions
    assert cohen_kappa([3, 3, 3], [3, 3, 3]) == 1.0
    assert quadratic_weighted_kappa([3, 3, 3], [3, 3, 3]) == 1.0


def test_cli_demo_and_input_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["--demo"])
    assert rc == 0
    demo_payload = json.loads(capsys.readouterr().out)
    assert demo_payload["n_items"] == 12
    assert "agreement" in demo_payload
    assert "bias" in demo_payload
    assert "anchor_drift" in demo_payload

    input_file = tmp_path / "judgments.json"
    input_file.write_text(
        json.dumps(
            [
                {"item_id": "x1", "human_score": 1, "judge_score": 1, "is_anchor": True},
                {"item_id": "x2", "human_score": 3, "judge_score": 3, "is_anchor": True},
                {"item_id": "x3", "human_score": 5, "judge_score": 5},
            ]
        ),
        encoding="utf-8",
    )
    rc_file = main(["--input", str(input_file)])
    assert rc_file == 0
    file_payload = json.loads(capsys.readouterr().out)
    assert file_payload["passed"] is True
    assert file_payload["agreement"]["cohen_kappa"] == 1.0


def test_krippendorff_alpha_canonical_and_edge_cases() -> None:
    # Krippendorff (2011) canonical 4-coder, 12-unit dataset with missing values.
    matrix: list[list[int | None]] = [
        [1, 2, 3, 3, 2, 1, 4, 1, 2, None, None, None],
        [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, None, 3],
        [None, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, None],
        [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, None],
    ]
    assert krippendorff_alpha(matrix, level="nominal") == pytest.approx(0.7434, abs=1e-3)
    assert krippendorff_alpha(matrix, level="ordinal") == pytest.approx(0.8153, abs=1e-3)
    assert krippendorff_alpha(matrix, level="interval") == pytest.approx(0.8489, abs=1e-3)

    report = evaluate_multi_rater_agreement(matrix, level="ratio")
    assert report.pairable_items == 11
    assert report.pairable_values == 40
    assert 0.7 < report.alpha < 0.9

    # Constant unanimous ratings return 1.0
    assert krippendorff_alpha([[4, 4, 4], [4, 4, 4]], level="interval") == 1.0

    # Validation edge cases
    with pytest.raises(ValueError, match="At least 2 raters"):
        krippendorff_alpha([[1, 2, 3]])
    with pytest.raises(ValueError, match="equal length"):
        krippendorff_alpha([[1, 2], [1]])
    with pytest.raises(ValueError, match="2 or more non-missing"):
        krippendorff_alpha([[1, None], [None, 2]])
    with pytest.raises(ValueError, match="non-negative"):
        krippendorff_alpha([[-1, 2], [-1, 2]], level="ratio")


def test_position_swap_bias_consistency_primacy_recency_and_errors() -> None:
    # Perfectly consistent judge
    consistent_pairs = [
        PositionSwapPair("p1", "A", "A"),
        PositionSwapPair("p2", "B", "B"),
        PositionSwapPair("p3", "tie", "tie"),
        PositionSwapPair("p4", "a", "A"),
    ]
    clean = evaluate_position_swap_bias(consistent_pairs)
    assert clean.passed is True
    assert clean.flip_rate == 0.0
    assert clean.consistency_rate == 1.0
    assert clean.primacy_bias_index == 0.0
    assert clean.flipped_pair_ids == []

    # Pure primacy-biased judge: always picks position 1 ('A' in A/B, 'B' in B/A)
    primacy_pairs = [PositionSwapPair(f"prim-{i}", "A", "B") for i in range(5)]
    prim_report = evaluate_position_swap_bias(primacy_pairs)
    assert prim_report.passed is False
    assert prim_report.flip_rate == 1.0
    assert prim_report.primacy_flip_count == 5
    assert prim_report.recency_flip_count == 0
    assert prim_report.position_1_win_rate == 1.0
    assert prim_report.primacy_bias_index == 1.0

    # Recency + tie flip mix
    mixed_pairs = [
        PositionSwapPair("m1", "B", "A"),
        PositionSwapPair("m2", "B", "A"),
        PositionSwapPair("m3", "A", "tie"),
        PositionSwapPair("m4", "A", "A"),
    ]
    mixed = evaluate_position_swap_bias(mixed_pairs)
    assert mixed.recency_flip_count == 2
    assert mixed.tie_flip_count == 1
    assert mixed.flip_count == 3
    assert mixed.primacy_bias_index < 0.0
    assert mixed.flipped_pair_ids == ["m1", "m2", "m3"]

    with pytest.raises(ValueError, match="non-empty"):
        evaluate_position_swap_bias([])
    with pytest.raises(ValueError, match="Duplicate pair_id"):
        evaluate_position_swap_bias([PositionSwapPair("d", "A", "A"), PositionSwapPair("d", "B", "B")])
    with pytest.raises(ValueError, match="Invalid ab_winner"):
        evaluate_position_swap_bias([PositionSwapPair("bad", "C", "A")])


def test_verbosity_bias_diagnostic_and_adversarial_cases() -> None:
    # Strong verbose-favored judge
    verbose_judgments = [
        RubricJudgment("v1", 3, 2, response_length=80),
        RubricJudgment("v2", 3, 3, response_length=160),
        RubricJudgment("v3", 3, 3, response_length=240),
        RubricJudgment("v4", 3, 4, response_length=480),
        RubricJudgment("v5", 3, 4, response_length=620),
        RubricJudgment("v6", 3, 5, response_length=800),
    ]
    v_report = diagnose_verbosity_bias(verbose_judgments)
    assert v_report.biased is True
    assert v_report.direction == "verbose_favored"
    assert v_report.pearson_r is not None and v_report.pearson_r > 0.9
    assert v_report.spearman_rho is not None and v_report.spearman_rho > 0.9
    assert v_report.slope_per_100_chars is not None and v_report.slope_per_100_chars > 0.0
    assert v_report.length_bias_gap > 1.0
    assert v_report.t_statistic is not None and v_report.t_statistic > 4.0

    # Zero-residual neutral judge (constant residuals -> undefined correlation, not biased)
    neutral_judgments = [
        RubricJudgment("n1", 2, 2, response_length=100),
        RubricJudgment("n2", 3, 3, response_length=300),
        RubricJudgment("n3", 4, 4, response_length=600),
        RubricJudgment("n4", 5, 5, response_length=900),
    ]
    n_report = diagnose_verbosity_bias(neutral_judgments)
    assert n_report.biased is False
    assert n_report.direction == "neutral"
    assert n_report.pearson_r is None
    assert n_report.spearman_rho is None
    assert n_report.length_bias_gap == 0.0

    with pytest.raises(ValueError, match="At least 2 judgments"):
        diagnose_verbosity_bias([RubricJudgment("only1", 3, 3, response_length=100)])
    with pytest.raises(ValueError, match="non-negative"):
        diagnose_verbosity_bias(
            [
                RubricJudgment("neg1", 3, 3, response_length=-5),
                RubricJudgment("neg2", 3, 3, response_length=50),
            ]
        )


def test_cli_bench_deterministic_and_fast(capsys: pytest.CaptureFixture[str]) -> None:
    rc1 = main(["--bench"])
    assert rc1 == 0
    out1 = json.loads(capsys.readouterr().out)

    rc2 = main(["--bench"])
    assert rc2 == 0
    out2 = json.loads(capsys.readouterr().out)

    assert out1["status"] == "ok"
    assert out1["benchmark"] == "llm-judge-calib"
    assert out1["timings_ms"]["total"] <= 200.0
    assert out1["receipts"] == out2["receipts"]
    assert 0.0 <= out1["receipts"]["krippendorff_alpha"] <= 1.0
    assert 0.0 <= out1["receipts"]["position_flip_rate"] <= 1.0
