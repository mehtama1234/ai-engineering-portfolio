"""Tests for llm_judge_calib core logic, edge cases, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from llm_judge_calib import (
    CalibrationConfig,
    RubricJudgment,
    calibrate_judge,
    cohen_kappa,
    fit_monotonic_mapping,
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
