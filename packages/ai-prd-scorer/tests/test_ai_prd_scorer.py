"""Tests for ai_prd_scorer."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from ai_prd_scorer import (
    PRDSpec,
    RubricWeights,
    __version__,
    get_demo_specs,
    lint_prd,
    parse_markdown_prd,
)
from ai_prd_scorer.cli import main as cli_main


def test_strong_prd_passes_all_dimensions() -> None:
    strong = get_demo_specs()["strong_prd"]
    report = lint_prd(strong)

    assert __version__ == "0.1.0"
    assert report.status == "pass"
    assert report.overall_score == 100.0
    assert report.grade == "A"
    assert report.blocking_issues == []
    assert all(dim.passed for dim in report.dimensions)


def test_weak_prd_is_blocked_with_actionable_codes() -> None:
    weak = get_demo_specs()["weak_prd"]
    report = lint_prd(weak)

    assert report.status == "block"
    assert report.overall_score < 30.0
    assert report.grade == "F"
    expected_codes = {
        "USER_ROLE_UNSPECIFIC",
        "USER_VAGUE_PERSONA",
        "BASELINE_METHOD_MISSING",
        "BASELINE_UNMEASURED",
        "FAILURE_MODE_MISSING",
        "FAILURE_IMPACT_UNQUANTIFIED",
        "EXIT_THRESHOLDS_MISSING",
        "EXIT_ROLLBACK_MISSING",
    }
    assert expected_codes.issubset(set(report.blocking_issues))


def test_empty_prd_and_invalid_parameters() -> None:
    empty_spec = PRDSpec(title="Blank Draft")
    report = lint_prd(empty_spec)
    assert report.overall_score == 0.0
    assert report.status == "block"
    assert set(report.blocking_issues) == {
        "USER_MISSING",
        "BASELINE_MISSING",
        "FAILURE_COST_MISSING",
        "EXIT_CRITERIA_MISSING",
    }

    with pytest.raises(ValueError):
        RubricWeights(named_user=-1.0)

    with pytest.raises(ValueError):
        RubricWeights(named_user=0.0, non_ai_baseline=0.0, failure_cost=0.0, exit_criteria=0.0)

    with pytest.raises(ValueError):
        lint_prd(empty_spec, pass_threshold=120.0)


def test_markdown_parser_extracts_all_four_sections() -> None:
    markdown = """
# Claims Intake Classifier

## Named User
Claims adjuster on the regional desk reviewing inbound auto claims during intake before assignment.

## Non-AI Baseline
Existing SQL lookup table and keyword search routes 58% of 2,500 weekly claims at 80ms latency,
but misses multi-party collision descriptions.

## Failure Cost
False negatives delay urgent injury claims causing SLA breach and $300 rework cost per case.
Mitigation: confidence threshold abstention with human review fallback.

## Exit Criteria
Launch only if recall >= 95% and p95 latency <= 900ms across 400 labeled cases over 14 days.
Trigger rollback to keyword search if false negative rate > 1.5%.
"""
    spec = parse_markdown_prd(markdown)
    assert spec.title == "Claims Intake Classifier"
    report = lint_prd(spec)
    assert report.status == "pass"
    assert report.overall_score == 100.0


def test_cli_demo_and_input_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc_demo = cli_main(["--demo"])
    assert rc_demo == 0
    demo_payload = json.loads(capsys.readouterr().out)
    assert demo_payload["strong_prd"]["status"] == "pass"
    assert demo_payload["weak_prd"]["status"] == "block"

    weak_json = tmp_path / "weak.json"
    weak_json.write_text(
        json.dumps(
            {
                "title": "Weak Spec",
                "named_user": "Users",
                "non_ai_baseline": "None",
                "failure_cost": "Low",
                "exit_criteria": "Ship soon",
            }
        ),
        encoding="utf-8",
    )

    rc_non_strict = cli_main(["--input", str(weak_json)])
    assert rc_non_strict == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["status"] == "block"

    rc_strict = cli_main(["--input", str(weak_json), "--strict"])
    assert rc_strict == 1
    _ = capsys.readouterr()

    rc_missing = cli_main(["--input", str(tmp_path / "missing.json")])
    assert rc_missing == 2
