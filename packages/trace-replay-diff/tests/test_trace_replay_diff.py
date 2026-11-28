"""Tests for trace-replay-diff."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from trace_replay_diff import (
    DiffThresholds,
    ExecutionTrace,
    ToolCall,
    TraceStep,
    __version__,
    align_tool_calls_levenshtein,
    build_demo_traces,
    compare_trace_suites,
    compare_traces,
    export_diff_flamegraph_svg,
    export_flamegraph_svg,
    export_traces_to_otel_jsonl,
    ingest_otel_jsonl,
    run_benchmark,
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


def test_otel_jsonl_ingestion_flat_and_otlp_and_adversarial(tmp_path: Path) -> None:
    base_suite, cand_suite = build_demo_traces()
    jsonl_text = export_traces_to_otel_jsonl(base_suite)
    ingested = ingest_otel_jsonl(jsonl_text)

    assert len(ingested) == len(base_suite)
    assert ingested[0].task_id == base_suite[0].task_id
    assert ingested[0].model_version == base_suite[0].model_version
    assert [c.name for c in ingested[0].tool_calls] == [
        c.name for c in base_suite[0].tool_calls
    ]
    assert "otel_spans" in ingested[0].metadata

    # OTLP resourceSpans envelope with typed attributes + error status
    otlp_envelope = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {"key": "model.version", "value": {"stringValue": "otlp-v3"}},
                        {"key": "task.id", "value": {"stringValue": "otlp-task-9"}},
                    ]
                },
                "scopeSpans": [
                    {
                        "spans": [
                            {
                                "traceId": "tr-otlp-1",
                                "spanId": "sp-root",
                                "name": "llm.plan",
                                "startTimeUnixNano": "1000000000",
                                "endTimeUnixNano": "1085000000",
                                "attributes": [
                                    {
                                        "key": "gen_ai.usage.input_tokens",
                                        "value": {"intValue": "250"},
                                    },
                                    {
                                        "key": "gen_ai.usage.output_tokens",
                                        "value": {"intValue": "60"},
                                    },
                                ],
                            },
                            {
                                "traceId": "tr-otlp-1",
                                "spanId": "sp-tool",
                                "parentSpanId": "sp-root",
                                "name": "tool.charge_card",
                                "startTimeUnixNano": "1085000000",
                                "endTimeUnixNano": "1205000000",
                                "status": {
                                    "code": "STATUS_CODE_ERROR",
                                    "message": "gateway timeout",
                                },
                                "attributes": [
                                    {
                                        "key": "tool.name",
                                        "value": {"stringValue": "charge_card"},
                                    },
                                    {
                                        "key": "tool.arguments",
                                        "value": {"stringValue": '{"amount": 42}'},
                                    },
                                ],
                            },
                        ]
                    }
                ],
            }
        ]
    }
    otlp_file = tmp_path / "otlp.jsonl"
    otlp_file.write_text(json.dumps(otlp_envelope) + "\n\n", encoding="utf-8")
    otlp_traces = ingest_otel_jsonl(otlp_file)
    assert len(otlp_traces) == 1
    tr = otlp_traces[0]
    assert tr.model_version == "otlp-v3"
    assert tr.task_id == "otlp-task-9"
    assert tr.status == "timeout"
    assert tr.total_tokens_in == 250
    assert tr.tool_calls[0].name == "charge_card"
    assert tr.tool_calls[0].arguments == {"amount": 42}
    assert tr.tool_calls[0].status == "error"

    # Adversarial / malformed inputs
    with pytest.raises(ValueError, match="Invalid JSON on line 1"):
        ingest_otel_jsonl("{not-valid-json")

    with pytest.raises(ValueError, match="trace_id"):
        ingest_otel_jsonl(json.dumps({"span_id": "s1", "name": "llm"}))

    with pytest.raises(ValueError, match="end_time_unix_nano"):
        ingest_otel_jsonl(
            json.dumps(
                {
                    "trace_id": "t1",
                    "span_id": "s1",
                    "start_time_unix_nano": 500,
                    "end_time_unix_nano": 100,
                }
            )
        )


def test_levenshtein_tool_call_alignment_and_edge_cases() -> None:
    base = [
        ToolCall(name="search", arguments={"q": "refund"}, latency_ms=20.0),
        ToolCall(name="lookup_order", arguments={"id": "1"}, latency_ms=30.0),
        ToolCall(name="verify_user", arguments={"uid": 7}, latency_ms=15.0),
    ]
    cand = [
        ToolCall(name="search", arguments={"q": "refund policy"}, latency_ms=22.0),
        ToolCall(name="check_cache", arguments={"k": "1"}, latency_ms=5.0),
        ToolCall(name="lookup_order", arguments={"id": "1"}, latency_ms=31.0),
        ToolCall(name="notify_slack", arguments={"ch": "ops"}, latency_ms=10.0),
    ]

    alignment = align_tool_calls_levenshtein(base, cand, arg_mismatch_cost=0.25)
    # Optimal ops: match(search, arg_diff=+0.25), insert(check_cache, +1.0),
    # match(lookup_order, 0.0), substitute(verify_user->notify_slack, +1.0) -> 2.25
    assert alignment.raw_edit_distance == 2
    assert alignment.edit_distance == 2.25
    assert alignment.matches == 2
    assert alignment.insertions == 1
    assert alignment.substitutions == 1
    assert alignment.deletions == 0
    assert alignment.operations[0].argument_diff is not None
    assert "q" in alignment.operations[0].argument_diff["changed"]
    assert 0.0 < alignment.normalized_similarity < 1.0

    # Empty edge cases
    both_empty = align_tool_calls_levenshtein([], [])
    assert both_empty.edit_distance == 0.0
    assert both_empty.normalized_similarity == 1.0

    all_ins = align_tool_calls_levenshtein([], ["a", "b"])
    assert all_ins.insertions == 2
    assert all_ins.raw_edit_distance == 2

    with pytest.raises(ValueError, match="must be > 0"):
        align_tool_calls_levenshtein(["a"], ["a"], insert_cost=0.0)


def test_flamegraph_svg_exporter_valid_xml_and_xss_escaping() -> None:
    # Adversarial characters in task_id and tool name + zero-latency trace
    evil_trace = _make_trace(
        "tr-xss",
        'v1"<>',
        task_id='task-<script>alert("x")</script>&1',
        tool_calls=[
            ToolCall(name='bad&<tool>"1', arguments={}, latency_ms=0.0),
        ],
        llm_latency=0.0,
    )
    svg = export_flamegraph_svg(evil_trace, width=800)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert "<script>" not in svg
    assert "&lt;script&gt;" in svg

    # Diff flamegraph on OTel-ingested traces (hierarchical spans)
    base_suite, cand_suite = build_demo_traces()
    base_otel = ingest_otel_jsonl(export_traces_to_otel_jsonl([base_suite[0]]))[0]
    cand_otel = ingest_otel_jsonl(export_traces_to_otel_jsonl([cand_suite[0]]))[0]

    single_otel_svg = export_flamegraph_svg(base_otel)
    assert ET.fromstring(single_otel_svg).tag.endswith("svg")

    diff_svg = export_diff_flamegraph_svg(base_otel, cand_otel)
    diff_root = ET.fromstring(diff_svg)
    assert diff_root.tag.endswith("svg")
    assert "Diff Flamegraph:" in diff_svg

    with pytest.raises(ValueError, match="width"):
        export_flamegraph_svg(base_otel, width=100)


def test_cli_bench_and_otel_jsonl_flamegraph_integration(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = main(["--bench", "--bench-tasks", "30"])
    assert exit_code == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["status"] == "ok"
    assert receipt["config"]["num_tasks"] == 30
    assert receipt["receipts"]["matched_tasks"] == 30
    assert receipt["timings_ms"]["total"] < 200.0
    assert receipt["receipts"]["diff_svg_bytes"] > 200

    # End-to-end CLI with OTel .jsonl files + --flamegraph-svg output
    base_suite, cand_suite = build_demo_traces()
    base_jsonl = tmp_path / "baseline.jsonl"
    cand_jsonl = tmp_path / "candidate.jsonl"
    svg_out = tmp_path / "diff.svg"
    base_jsonl.write_text(export_traces_to_otel_jsonl(base_suite), encoding="utf-8")
    cand_jsonl.write_text(export_traces_to_otel_jsonl(cand_suite), encoding="utf-8")

    exit_code = main(
        [
            "--baseline",
            str(base_jsonl),
            "--candidate",
            str(cand_jsonl),
            "--flamegraph-svg",
            str(svg_out),
        ]
    )
    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["matched_tasks"] == 2
    assert svg_out.exists()
    assert ET.fromstring(svg_out.read_text(encoding="utf-8")).tag.endswith("svg")

    # Direct benchmark API validation
    with pytest.raises(ValueError, match="num_tasks"):
        run_benchmark(num_tasks=0)
