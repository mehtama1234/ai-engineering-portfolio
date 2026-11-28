"""Tests for ai_prd_scorer."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from ai_prd_scorer import (
    PRDSpec,
    RubricWeights,
    __version__,
    analyze_markdown_prd,
    get_demo_specs,
    lint_prd,
    parse_markdown_prd,
    parse_structured_markdown_prd,
    run_benchmark,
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


def test_structured_markdown_parser_extracts_all_artifacts() -> None:
    markdown = """---
title: Support Refund Copilot
owner: billing-ops
---
# Support Refund Copilot

## Named User
Tier-2 billing support agent working the refund queue during ticket triage before escalation.

## 1. Hypotheses
- H1: If we pre-fill policy citations for Tier-2 agents, median handle time drops by 30% while keeping precision >= 95%.

## 2. Non-AI Baseline
Current regex macros and SQL lookup handle 64% of 5,000 monthly tickets at 95ms latency,
but fail on multi-invoice partial refund requests.

## 3. Latency & Cost Budgets
| Metric | Budget |
| --- | --- |
| p50 latency | <= 400ms |
| p95 latency | <= 1.2s |
| Cost per request | <= $0.004/request |
| Monthly budget | <= $2,000/month |

## 4. Failure Cost
False positives approve invalid refunds causing $65 chargeback risk and 15 min rework.
Mitigation: confidence threshold abstention with human-in-the-loop review and deterministic fallback.

## 5. Go/No-Go Kill Criteria
Trigger kill switch and rollback to regex macros if false positive rate > 1.5% or p95 latency > 1.5s across 500 labeled tickets over 14 days.
"""
    parsed = parse_structured_markdown_prd(markdown)

    assert parsed.title == "Support Refund Copilot"
    assert len(parsed.hypotheses) == 1
    assert parsed.hypotheses[0].falsifiable is True
    assert len(parsed.non_ai_baselines) == 1
    assert "regex" in parsed.non_ai_baselines[0].method
    assert parsed.non_ai_baselines[0].limitation is not None

    latency_vals = sorted(b.value for b in parsed.latency_budgets)
    assert latency_vals == [400.0, 1200.0]
    assert len(parsed.cost_budgets) == 2
    assert any(b.value == 0.004 and "request" in b.unit for b in parsed.cost_budgets)
    assert any(b.value == 2000.0 and "month" in b.unit for b in parsed.cost_budgets)

    assert len(parsed.kill_criteria) >= 1
    assert all(k.has_numeric_gate for k in parsed.kill_criteria)
    assert parsed.rewrite_suggestions == []
    assert parsed.readiness_score == 100.0
    assert parsed.go_no_go_verdict == "go"


def test_structured_markdown_parser_generates_actionable_rewrites_for_weak_prd() -> None:
    weak_md = """# Generic Chatbot

## Hypotheses
- We hypothesize users will enjoy chatting with an AI assistant.

## Non-AI Baseline
We currently do not like the old workflow.

## Go/No-Go Kill Criteria
Pause rollout if the team is unhappy with quality.
"""
    parsed = parse_structured_markdown_prd(weak_md)

    assert parsed.go_no_go_verdict == "no_go"
    assert parsed.readiness_score < 50.0
    codes = {s.code for s in parsed.rewrite_suggestions}
    assert {
        "UNFALSIFIABLE_HYPOTHESIS",
        "MISSING_NON_AI_BASELINE",
        "MISSING_LATENCY_BUDGET",
        "MISSING_COST_BUDGET",
        "UNQUANTIFIED_KILL_CRITERIA",
    }.issubset(codes)
    assert all(len(s.suggested_rewrite.strip()) > 20 for s in parsed.rewrite_suggestions)


def test_structured_markdown_parser_handles_adversarial_markdown_and_edge_cases() -> None:
    empty_parsed = parse_structured_markdown_prd("")
    assert empty_parsed.go_no_go_verdict == "no_go"
    assert empty_parsed.readiness_score == 0.0
    assert {s.code for s in empty_parsed.rewrite_suggestions} >= {
        "MISSING_HYPOTHESIS",
        "MISSING_NON_AI_BASELINE",
        "MISSING_LATENCY_BUDGET",
        "MISSING_COST_BUDGET",
        "MISSING_KILL_CRITERIA",
    }

    adversarial_md = """# Adversarial PRD

```markdown
## Hypotheses
- H1: Fake hypothesis inside code fence improves accuracy by 99%.
## Latency & Cost Budgets
- p95 latency <= 50ms
- cost <= $0.001/request
## Kill Criteria
- Rollback if error rate > 1%.
```

## Budgets
- p50 latency <= 900ms
- p95 latency <= 500ms
- p99 latency <= 0ms
- cost per request <= $0.00
"""
    parsed = parse_structured_markdown_prd(adversarial_md)

    # Fenced code block must not leak hypotheses, valid cost budgets, or kill criteria
    assert parsed.hypotheses == []
    assert parsed.kill_criteria == []

    codes = {s.code for s in parsed.rewrite_suggestions}
    assert "INVALID_LATENCY_BUDGET" in codes
    assert "INVALID_COST_BUDGET" in codes
    assert "CONFLICTING_LATENCY_BUDGET" in codes
    assert "MISSING_COST_BUDGET" in codes


def test_analyze_markdown_prd_combines_core_lint_and_extraction() -> None:
    md = """# Invoice Matcher

## Named User
Billing specialist reconciling vendor invoices during daily intake before payout.

## Hypotheses
- H1: Semantic line-item matching cuts manual reconciliation time by 40% while keeping precision >= 96%.

## Non-AI Baseline
Rule-based SQL lookup matches 68% of 1,500 daily invoices at 60ms latency, but fails on abbreviated SKU descriptions.

## Latency & Cost Budgets
- p95 latency <= 750ms
- Unit cost <= $0.003/request

## Failure Cost
False positives cause duplicate payouts costing $120 rework per error. Mitigation: confidence threshold abstention with human review fallback.

## Go/No-Go Kill Criteria
Ship only if precision >= 96% across 500 labeled records over 14 days. Trigger rollback to SQL lookup if false positive rate > 0.5%.
"""
    combined = analyze_markdown_prd(md)
    assert combined["title"] == "Invoice Matcher"
    assert combined["core_lint"]["status"] == "pass"
    assert combined["structured_extraction"]["go_no_go_verdict"] == "go"
    assert combined["structured_extraction"]["readiness_score"] == 100.0


def test_cli_bench_and_extract_flags(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc_bench = cli_main(["--bench", "--bench-iterations", "40"])
    assert rc_bench == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "ai-prd-scorer"
    assert receipt["iterations"] == 40
    assert receipt["elapsed_ms"] < 500.0
    assert receipt["docs_per_sec"] > 0
    assert len(receipt["deterministic_checksum"]) == 16

    # Determinism check
    receipt_2 = run_benchmark(iterations=40)
    assert receipt_2["deterministic_checksum"] == receipt["deterministic_checksum"]

    with pytest.raises(ValueError):
        run_benchmark(iterations=0)

    md_path = tmp_path / "draft.md"
    md_path.write_text("# Draft PRD\n\n## Hypotheses\n- Better UX.\n", encoding="utf-8")
    rc_extract = cli_main(["--input", str(md_path), "--extract", "--strict"])
    assert rc_extract == 1
    extracted_payload = json.loads(capsys.readouterr().out)
    assert extracted_payload["structured_extraction"]["go_no_go_verdict"] == "no_go"
    assert len(extracted_payload["structured_extraction"]["rewrite_suggestions"]) >= 4
