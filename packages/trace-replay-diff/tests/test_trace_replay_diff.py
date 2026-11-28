"""Tests for trace-replay-diff."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from trace_replay_diff import (
    DiffThresholds,
    ExecutionTrace,
    ToolCall,
    TraceStep,
    __version__,
    build_demo_traces,
    compare_trace_suites,
    compare_traces,
)
from trace_replay_diff.cli import main


def _make_trace(
    trace_id: str,
    model_version: str,
    task_id: str = "task-1",
    tool_calls: list[ToolCall] | None = None,
    llm_latency: float = 150.0,
    final_output: str = "Invoice paid in full.",
    status: str = "ok",
    tokens_in: int = 120,
    tokens_out: int = 40,
) -> ExecutionTrace:
    steps: list[TraceStep] = [
        TraceStep(
            step_id="llm-1",
            kind="llm",
            latency_ms=llm_latency,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )
    ]
    for idx, call in enumerate(tool_calls or [], start=1):
        steps.append(
            TraceStep(
                step_id=f"tool-{idx}",
                kind="tool",
                latency_ms=call.latency_ms,
                tool_call=call,
            )
        )
    steps.append(
        TraceStep(
            step_id="out-1",
            kind="output",
            latency_ms=50.0,
            output_text=final_output,
        )
    )
    return ExecutionTrace(
        trace_id=trace_id,
        model_version=model_version,
        task_id=task_id,
        steps=tuple(steps),
        final_output=final_output,
        status=status,
    )


def test_identical_traces_pass_with_zero_score() -> None:
    assert __version__ == "0.1.0"
    tool = ToolCall(name="fetch_invoice", arguments={"id": "INV-7"}, latency_ms=80.0)
    base = _make_trace("b1", "v1", tool_calls=[tool])
    cand = _make_trace("c1", "v2", tool_calls=[tool])

    report = compare_traces(base, cand)
    assert report.verdict == "pass"
    assert report.regression_score == 0.0
    assert report.findings == []
    assert report.tool_diff.sequence_match_ratio == 1.0
    assert report.latency_diff.delta_ms == 0.0
    assert report.output_diff.combined_similarity == 1.0


def test_isolates_tool_argument_error_latency_and_output_regressions() -> None:
    base = _make_trace(
        "b1",
        "v1",
        tool_calls=[
            ToolCall(name="lookup_user", arguments={"uid": 42}, latency_ms=90.0),
            ToolCall(name="charge_card", arguments={"amount": 50}, latency_ms=100.0),
        ],
        llm_latency=150.0,
        final_output="Payment of $50 succeeded for user 42.",
    )
    cand = _make_trace(
        "c1",
        "v2",
        tool_calls=[
            ToolCall(
                name="lookup_user",
                arguments={"uid": 42, "expand": True},
                latency_ms=260.0,
            ),
            ToolCall(
                name="charge_card",
                arguments={"amount": 50},
                status="error",
                latency_ms=110.0,
                error_message="gateway_503",
            ),
        ],
        llm_latency=210.0,
        final_output="Payment failed due to gateway error.",
        status="error",
    )

    report = compare_traces(base, cand)
    assert report.verdict == "fail"
    assert report.regression_score >= 40.0
    categories = {f.category for f in report.findings}
    assert {"status", "tool_call", "latency", "output"} <= categories
    assert len(report.tool_diff.new_errors) == 1
    assert report.tool_diff.new_errors[0]["tool"] == "charge_card"
    assert len(report.tool_diff.argument_changes) == 1
    assert report.latency_diff.top_regression_source == "tool:lookup_user"
    assert report.output_diff.combined_similarity < 0.85


def test_suite_comparison_tracks_unmatched_and_percentiles() -> None:
    base_suite, cand_suite = build_demo_traces()
    extra_base = _make_trace("b-extra", "model-v1.4", task_id="orphan-task")
    suite = compare_trace_suites([*base_suite, extra_base], cand_suite)

    assert suite.matched_tasks == 2
    assert suite.unmatched_baseline_tasks == ["orphan-task"]
    assert suite.unmatched_candidate_tasks == []
    assert suite.verdict_counts["fail"] == 1
    assert suite.verdict_counts["pass"] == 1
    assert suite.worst_tasks[0]["task_id"] == "refund-eligibility"


def test_validation_rejects_mismatched_tasks_and_bad_inputs() -> None:
    t1 = _make_trace("b1", "v1", task_id="task-a")
    t2 = _make_trace("c1", "v2", task_id="task-b")
    with pytest.raises(ValueError, match="different tasks"):
        compare_traces(t1, t2)

    with pytest.raises(ValueError, match="must include a ToolCall"):
        TraceStep(step_id="s1", kind="tool", latency_ms=10.0, tool_call=None)

    with pytest.raises(ValueError, match="latency_regression_ratio"):
        DiffThresholds(latency_regression_ratio=0.9)


def test_cli_demo_and_file_compare(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = main(["--demo"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["matched_tasks"] == 2
    assert payload["verdict_counts"]["fail"] == 1

    base_suite, cand_suite = build_demo_traces()
    base_file = tmp_path / "base.json"
    cand_file = tmp_path / "cand.json"
    base_file.write_text(json.dumps(base_suite[0].to_dict()), encoding="utf-8")
    cand_file.write_text(json.dumps(cand_suite[0].to_dict()), encoding="utf-8")

    exit_code = main(["--baseline", str(base_file), "--candidate", str(cand_file)])
    assert exit_code == 0
    single = json.loads(capsys.readouterr().out)
    assert single["task_id"] == "refund-eligibility"
    assert single["verdict"] == "fail"
