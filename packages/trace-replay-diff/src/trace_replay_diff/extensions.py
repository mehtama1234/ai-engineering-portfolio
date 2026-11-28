"""Production extensions for trace-replay-diff: OTel JSONL ingestion, Levenshtein alignment, flamegraph SVG export, and benchmarking."""

from __future__ import annotations

import html
import json
import time
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

from .core import (
    ExecutionTrace,
    ToolCall,
    TraceStep,
    _diff_arguments,
    compare_trace_suites,
)


# ---------------------------------------------------------------------------
# 1. OpenTelemetry Span JSONL Ingestion & Export
# ---------------------------------------------------------------------------

_OTEL_ERROR_CODES = frozenset({"ERROR", "STATUS_CODE_ERROR", "2", 2})
_OTEL_STEP_KINDS = frozenset({"llm", "tool", "retrieval", "output"})


@dataclass(frozen=True)
class OtelSpan:
    """Normalized OpenTelemetry span extracted from JSONL or OTLP payloads."""

    trace_id: str
    span_id: str
    name: str
    start_time_ns: int
    end_time_ns: int
    parent_span_id: str | None = None
    status: str = "ok"
    error_message: str | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
    resource_attributes: dict[str, Any] = field(default_factory=dict)

    @property
    def duration_ms(self) -> float:
        delta_ns = max(0, self.end_time_ns - self.start_time_ns)
        return round(delta_ns / 1_000_000.0, 3)


def _unpack_otlp_value(val: Any) -> Any:
    """Unwrap an OTLP AnyValue dict into a native Python value."""
    if not isinstance(val, dict):
        return val
    if "stringValue" in val:
        return str(val["stringValue"])
    if "intValue" in val:
        return int(val["intValue"])
    if "doubleValue" in val:
        return float(val["doubleValue"])
    if "boolValue" in val:
        return bool(val["boolValue"])
    if "arrayValue" in val:
        values = val["arrayValue"].get("values", [])
        return [_unpack_otlp_value(item) for item in values]
    if "kvlistValue" in val:
        return _normalize_otel_attributes(val["kvlistValue"].get("values", []))
    return val


def _normalize_otel_attributes(raw: Any) -> dict[str, Any]:
    """Normalize OTel attributes from either flat dict or OTLP key/value list."""
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return dict(raw)
    if isinstance(raw, list):
        out: dict[str, Any] = {}
        for entry in raw:
            if isinstance(entry, dict) and "key" in entry:
                out[str(entry["key"])] = _unpack_otlp_value(entry.get("value"))
        return out
    raise ValueError(f"Unsupported OTel attributes container: {type(raw).__name__}")


def _parse_otel_status(raw_status: Any) -> tuple[str, str | None]:
    """Map OTel status object or string to ('ok' | 'error' | 'timeout', message)."""
    if raw_status is None:
        return "ok", None
    if isinstance(raw_status, str):
        lowered = raw_status.strip().lower()
        if lowered in ("error", "status_code_error", "err"):
            return "error", None
        if lowered == "timeout":
            return "timeout", "timeout"
        return "ok", None
    if isinstance(raw_status, dict):
        code = raw_status.get("code", raw_status.get("status_code", "OK"))
        msg = raw_status.get("message")
        msg_str = str(msg) if msg else None
        if code in _OTEL_ERROR_CODES or str(code).upper() in {"ERROR", "STATUS_CODE_ERROR"}:
            if msg_str and "timeout" in msg_str.lower():
                return "timeout", msg_str
            return "error", msg_str
        return "ok", msg_str
    return "ok", None


def _extract_timestamps_ns(raw: dict[str, Any]) -> tuple[int, int]:
    """Extract (start_time_ns, end_time_ns) from OTel nanosecond or millisecond fields."""
    start_raw = raw.get("start_time_unix_nano", raw.get("startTimeUnixNano"))
    end_raw = raw.get("end_time_unix_nano", raw.get("endTimeUnixNano"))

    if start_raw is not None and end_raw is not None:
        start_ns = int(start_raw)
        end_ns = int(end_raw)
        if end_ns < start_ns:
            raise ValueError(
                f"Span end_time_unix_nano ({end_ns}) < start_time_unix_nano ({start_ns})"
            )
        return start_ns, end_ns

    start_ms = raw.get("start_time_ms", raw.get("startTimeMs"))
    end_ms = raw.get("end_time_ms", raw.get("endTimeMs"))
    if start_ms is not None and end_ms is not None:
        start_ns = int(round(float(start_ms) * 1_000_000))
        end_ns = int(round(float(end_ms) * 1_000_000))
        if end_ns < start_ns:
            raise ValueError(f"Span end_time_ms ({end_ms}) < start_time_ms ({start_ms})")
        return start_ns, end_ns

    duration_ms = raw.get("duration_ms", raw.get("latency_ms"))
    if duration_ms is not None:
        dur = float(duration_ms)
        if dur < 0:
            raise ValueError(f"Span duration_ms must be non-negative, got {dur}")
        base_ns = int(round(float(start_ms or 0.0) * 1_000_000))
        return base_ns, base_ns + int(round(dur * 1_000_000))

    return 0, 0


def parse_otel_span(
    raw: dict[str, Any],
    *,
    resource_attributes: dict[str, Any] | None = None,
) -> OtelSpan:
    """Parse a single OpenTelemetry span dictionary into a validated OtelSpan."""
    if not isinstance(raw, dict):
        raise ValueError(f"Expected span dict, got {type(raw).__name__}")

    trace_id = str(raw.get("trace_id") or raw.get("traceId") or "").strip()
    span_id = str(raw.get("span_id") or raw.get("spanId") or "").strip()
    if not trace_id:
        raise ValueError("OTel span missing required trace_id / traceId")
    if not span_id:
        raise ValueError("OTel span missing required span_id / spanId")

    name = str(raw.get("name") or span_id).strip()
    parent_raw = raw.get("parent_span_id", raw.get("parentSpanId"))
    parent_span_id = str(parent_raw).strip() if parent_raw else None

    start_ns, end_ns = _extract_timestamps_ns(raw)
    status, error_message = _parse_otel_status(raw.get("status"))

    attrs = _normalize_otel_attributes(raw.get("attributes"))
    res_attrs = dict(resource_attributes or {})
    if isinstance(raw.get("resource"), dict):
        res_attrs.update(_normalize_otel_attributes(raw["resource"].get("attributes")))

    return OtelSpan(
        trace_id=trace_id,
        span_id=span_id,
        name=name,
        start_time_ns=start_ns,
        end_time_ns=end_ns,
        parent_span_id=parent_span_id,
        status=status,
        error_message=error_message,
        attributes=attrs,
        resource_attributes=res_attrs,
    )


def _iter_otel_spans_from_record(record: Any) -> list[OtelSpan]:
    """Expand either a flat span dict or an OTLP resourceSpans envelope into OtelSpans."""
    if not isinstance(record, dict):
        raise ValueError(f"Expected JSON object per JSONL line, got {type(record).__name__}")

    if "resourceSpans" in record:
        spans: list[OtelSpan] = []
        for rs in record.get("resourceSpans", []):
            res_attrs = _normalize_otel_attributes(
                (rs.get("resource") or {}).get("attributes")
            )
            for ss in rs.get("scopeSpans", rs.get("instrumentationLibrarySpans", [])):
                for raw_span in ss.get("spans", []):
                    spans.append(parse_otel_span(raw_span, resource_attributes=res_attrs))
        return spans

    return [parse_otel_span(record)]


def _infer_step_kind(span: OtelSpan) -> str:
    """Infer TraceStep.kind ('llm', 'tool', 'retrieval', 'output') from OTel conventions."""
    attrs = span.attributes
    explicit = str(
        attrs.get("trace.step.kind")
        or attrs.get("step.kind")
        or attrs.get("gen_ai.operation.name")
        or ""
    ).strip().lower()

    if explicit in _OTEL_STEP_KINDS:
        return explicit
    if explicit in {"execute_tool", "tool_call", "function_call"}:
        return "tool"
    if explicit in {"chat", "text_completion", "embeddings", "llm"}:
        return "llm"
    if explicit in {"retrieve", "vector_search", "retrieval"}:
        return "retrieval"

    if attrs.get("tool.name") or attrs.get("gen_ai.tool.name"):
        return "tool"

    lowered_name = span.name.lower()
    if lowered_name.startswith(("tool.", "tool:", "call_tool")):
        return "tool"
    if lowered_name.startswith(("retrieval.", "retrieval:", "retrieve")):
        return "retrieval"
    if lowered_name.startswith(("output.", "output:", "final_output")):
        return "output"
    return "llm"


def _parse_tool_arguments(raw_args: Any) -> dict[str, Any]:
    if raw_args is None:
        return {}
    if isinstance(raw_args, dict):
        return dict(raw_args)
    if isinstance(raw_args, str):
        text = raw_args.strip()
        if not text:
            return {}
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
            return {"value": parsed}
        except json.JSONDecodeError:
            return {"raw": text}
    return {"value": raw_args}


def _spans_to_execution_trace(
    trace_id: str,
    spans: list[OtelSpan],
    *,
    default_model_version: str = "otel-unknown",
) -> ExecutionTrace:
    """Convert a group of OtelSpans sharing a trace_id into an ExecutionTrace."""
    ordered = sorted(spans, key=lambda s: (s.start_time_ns, s.end_time_ns, s.span_id))
    min_start_ns = min(s.start_time_ns for s in ordered)
    max_end_ns = max(s.end_time_ns for s in ordered)

    model_version = default_model_version
    task_id = trace_id
    final_output = ""
    trace_status = "ok"

    steps: list[TraceStep] = []
    otel_span_meta: list[dict[str, Any]] = []

    for span in ordered:
        attrs = span.attributes
        res = span.resource_attributes

        if model_version == default_model_version:
            candidate_model = (
                attrs.get("model.version")
                or attrs.get("gen_ai.response.model")
                or attrs.get("gen_ai.request.model")
                or res.get("model.version")
                or res.get("service.version")
            )
            if candidate_model:
                model_version = str(candidate_model)

        if task_id == trace_id:
            candidate_task = (
                attrs.get("task.id")
                or attrs.get("task_id")
                or attrs.get("eval.task_id")
                or res.get("task.id")
            )
            if candidate_task:
                task_id = str(candidate_task)

        kind = _infer_step_kind(span)
        latency_ms = span.duration_ms

        tokens_in = int(
            attrs.get("gen_ai.usage.input_tokens")
            or attrs.get("gen_ai.usage.prompt_tokens")
            or attrs.get("tokens_in")
            or 0
        )
        tokens_out = int(
            attrs.get("gen_ai.usage.output_tokens")
            or attrs.get("gen_ai.usage.completion_tokens")
            or attrs.get("tokens_out")
            or 0
        )

        output_text = str(
            attrs.get("output.text")
            or attrs.get("gen_ai.completion")
            or attrs.get("final_output")
            or ""
        )
        if output_text and (kind == "output" or not final_output):
            final_output = output_text

        if span.status == "timeout":
            trace_status = "timeout"
        elif span.status == "error" and trace_status == "ok":
            trace_status = "error"

        tool_call: ToolCall | None = None
        if kind == "tool":
            tool_name = str(
                attrs.get("tool.name")
                or attrs.get("gen_ai.tool.name")
                or span.name.removeprefix("tool.").removeprefix("tool:")
                or span.span_id
            ).strip()
            raw_args = (
                attrs.get("tool.arguments")
                if "tool.arguments" in attrs
                else attrs.get("gen_ai.tool.arguments")
            )
            tc_status = "error" if span.status in ("error", "timeout") else "ok"
            tool_call = ToolCall(
                name=tool_name,
                arguments=_parse_tool_arguments(raw_args),
                status=tc_status,
                latency_ms=latency_ms,
                error_message=span.error_message,
            )

        steps.append(
            TraceStep(
                step_id=span.span_id,
                kind=kind,
                latency_ms=latency_ms,
                tokens_in=max(0, tokens_in),
                tokens_out=max(0, tokens_out),
                tool_call=tool_call,
                output_text=output_text,
            )
        )

        otel_span_meta.append(
            {
                "span_id": span.span_id,
                "parent_span_id": span.parent_span_id,
                "name": span.name,
                "kind": kind,
                "start_offset_ms": round(
                    max(0, span.start_time_ns - min_start_ns) / 1_000_000.0, 3
                ),
                "duration_ms": latency_ms,
                "status": span.status,
            }
        )

    wall_ms = round(max(0, max_end_ns - min_start_ns) / 1_000_000.0, 3)
    sum_ms = round(sum(step.latency_ms for step in steps), 3)
    total_latency_ms = wall_ms if wall_ms > 0.0 else sum_ms

    return ExecutionTrace(
        trace_id=trace_id,
        model_version=model_version,
        task_id=task_id,
        steps=tuple(steps),
        final_output=final_output,
        total_latency_ms=total_latency_ms,
        status=trace_status,
        metadata={"source": "otel_jsonl", "otel_spans": otel_span_meta},
    )


def ingest_otel_jsonl(
    source: str | Path | Iterable[str],
    *,
    default_model_version: str = "otel-unknown",
) -> list[ExecutionTrace]:
    """Ingest OpenTelemetry spans from a JSONL file path, string, or line iterable.

    Supports both flat OTel JSONL span records and OTLP `resourceSpans` envelopes.
    Groups spans by `trace_id` and returns deterministic ExecutionTrace objects.
    """
    lines: Iterable[str]
    if isinstance(source, Path):
        lines = source.read_text(encoding="utf-8").splitlines()
    elif isinstance(source, str):
        lines = source.splitlines()
    else:
        lines = source

    grouped: dict[str, list[OtelSpan]] = defaultdict(list)
    trace_order: list[str] = []

    for line_no, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON on line {line_no}: {exc.msg}") from exc
        spans = _iter_otel_spans_from_record(payload)
        for span in spans:
            if span.trace_id not in grouped:
                trace_order.append(span.trace_id)
            grouped[span.trace_id].append(span)

    return [
        _spans_to_execution_trace(
            tid, grouped[tid], default_model_version=default_model_version
        )
        for tid in trace_order
    ]


def export_traces_to_otel_jsonl(traces: Sequence[ExecutionTrace]) -> str:
    """Serialize ExecutionTrace objects into flat OpenTelemetry span JSONL lines."""
    lines: list[str] = []
    base_epoch_ns = 1_700_000_000_000_000_000

    for t_idx, trace in enumerate(traces):
        cursor_ns = base_epoch_ns + t_idx * 10_000_000_000
        prev_span_id: str | None = None
        for step in trace.steps:
            dur_ns = int(round(step.latency_ms * 1_000_000))
            end_ns = cursor_ns + dur_ns
            attrs: dict[str, Any] = {
                "trace.step.kind": step.kind,
                "model.version": trace.model_version,
                "task.id": trace.task_id,
            }
            if step.tokens_in:
                attrs["gen_ai.usage.input_tokens"] = step.tokens_in
            if step.tokens_out:
                attrs["gen_ai.usage.output_tokens"] = step.tokens_out
            if step.output_text:
                attrs["output.text"] = step.output_text

            span_name = f"{step.kind}.{step.step_id}"
            status_obj: dict[str, Any] = {"code": "OK"}
            if step.tool_call is not None:
                span_name = f"tool.{step.tool_call.name}"
                attrs["tool.name"] = step.tool_call.name
                attrs["tool.arguments"] = json.dumps(
                    step.tool_call.arguments, sort_keys=True
                )
                if step.tool_call.status == "error":
                    status_obj = {
                        "code": "STATUS_CODE_ERROR",
                        "message": step.tool_call.error_message or "tool error",
                    }
            elif step.kind == "output" and trace.status != "ok":
                status_obj = {
                    "code": "STATUS_CODE_ERROR",
                    "message": trace.status,
                }

            span_record = {
                "trace_id": trace.trace_id,
                "span_id": step.step_id,
                "parent_span_id": prev_span_id,
                "name": span_name,
                "start_time_unix_nano": cursor_ns,
                "end_time_unix_nano": end_ns,
                "status": status_obj,
                "attributes": attrs,
            }
            lines.append(json.dumps(span_record, sort_keys=True))
            if prev_span_id is None:
                prev_span_id = step.step_id
            cursor_ns = end_ns

    return "\n".join(lines) + ("\n" if lines else "")


# ---------------------------------------------------------------------------
# 2. Levenshtein Tool-Call Sequence Alignment
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AlignmentOp:
    """One edit operation in an optimal Levenshtein tool-call alignment."""

    op: str  # "match" | "substitute" | "insert" | "delete"
    baseline_index: int | None
    candidate_index: int | None
    baseline_tool: str | None
    candidate_tool: str | None
    cost: float
    argument_diff: dict[str, Any] | None = None


@dataclass(frozen=True)
class LevenshteinAlignment:
    """Result of exact Wagner-Fischer Levenshtein alignment on tool-call sequences."""

    edit_distance: float
    raw_edit_distance: int
    normalized_similarity: float
    matches: int
    substitutions: int
    insertions: int
    deletions: int
    operations: tuple[AlignmentOp, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _tool_name(item: ToolCall | str) -> str:
    return item.name if isinstance(item, ToolCall) else str(item)


def align_tool_calls_levenshtein(
    baseline_calls: Sequence[ToolCall | str],
    candidate_calls: Sequence[ToolCall | str],
    *,
    insert_cost: float = 1.0,
    delete_cost: float = 1.0,
    substitute_cost: float = 1.0,
    arg_mismatch_cost: float = 0.25,
) -> LevenshteinAlignment:
    """Compute exact optimal Levenshtein alignment between two tool-call sequences.

    Uses Wagner-Fischer dynamic programming with deterministic backtracking.
    When ToolCall objects are provided, matching tool names with differing
    arguments incur `arg_mismatch_cost` and record structured argument diffs.
    """
    if insert_cost <= 0 or delete_cost <= 0 or substitute_cost <= 0:
        raise ValueError("insert_cost, delete_cost, and substitute_cost must be > 0")
    if arg_mismatch_cost < 0:
        raise ValueError("arg_mismatch_cost must be >= 0")

    m = len(baseline_calls)
    n = len(candidate_calls)

    if m == 0 and n == 0:
        return LevenshteinAlignment(
            edit_distance=0.0,
            raw_edit_distance=0,
            normalized_similarity=1.0,
            matches=0,
            substitutions=0,
            insertions=0,
            deletions=0,
            operations=(),
        )

    # Precompute pairwise match/substitute costs and argument diffs.
    dp: list[list[float]] = [[0.0] * (n + 1) for _ in range(m + 1)]
    raw_dp: list[list[int]] = [[0] * (n + 1) for _ in range(m + 1)]

    for i in range(1, m + 1):
        dp[i][0] = i * delete_cost
        raw_dp[i][0] = i
    for j in range(1, n + 1):
        dp[0][j] = j * insert_cost
        raw_dp[0][j] = j

    arg_diffs: dict[tuple[int, int], dict[str, Any]] = {}

    for i in range(1, m + 1):
        b_item = baseline_calls[i - 1]
        b_name = _tool_name(b_item)
        for j in range(1, n + 1):
            c_item = candidate_calls[j - 1]
            c_name = _tool_name(c_item)

            if b_name == c_name:
                raw_step = 0
                step_cost = 0.0
                if isinstance(b_item, ToolCall) and isinstance(c_item, ToolCall):
                    diff = _diff_arguments(b_item.arguments, c_item.arguments)
                    if diff["added"] or diff["removed"] or diff["changed"]:
                        arg_diffs[(i - 1, j - 1)] = diff
                        step_cost = arg_mismatch_cost
            else:
                raw_step = 1
                step_cost = substitute_cost

            diag = dp[i - 1][j - 1] + step_cost
            delete = dp[i - 1][j] + delete_cost
            insert = dp[i][j - 1] + insert_cost
            dp[i][j] = min(diag, delete, insert)

            raw_dp[i][j] = min(
                raw_dp[i - 1][j - 1] + raw_step,
                raw_dp[i - 1][j] + 1,
                raw_dp[i][j - 1] + 1,
            )

    # Deterministic backtracking: prefer diagonal (match/sub), then delete, then insert.
    ops: list[AlignmentOp] = []
    i, j = m, n
    eps = 1e-9

    while i > 0 or j > 0:
        if i > 0 and j > 0:
            b_item = baseline_calls[i - 1]
            c_item = candidate_calls[j - 1]
            b_name = _tool_name(b_item)
            c_name = _tool_name(c_item)
            diff = arg_diffs.get((i - 1, j - 1))
            if b_name == c_name:
                step_cost = arg_mismatch_cost if diff is not None else 0.0
                op_name = "match"
            else:
                step_cost = substitute_cost
                op_name = "substitute"

            if abs(dp[i][j] - (dp[i - 1][j - 1] + step_cost)) <= eps:
                ops.append(
                    AlignmentOp(
                        op=op_name,
                        baseline_index=i - 1,
                        candidate_index=j - 1,
                        baseline_tool=b_name,
                        candidate_tool=c_name,
                        cost=round(step_cost, 4),
                        argument_diff=diff,
                    )
                )
                i -= 1
                j -= 1
                continue

        if i > 0 and abs(dp[i][j] - (dp[i - 1][j] + delete_cost)) <= eps:
            b_name = _tool_name(baseline_calls[i - 1])
            ops.append(
                AlignmentOp(
                    op="delete",
                    baseline_index=i - 1,
                    candidate_index=None,
                    baseline_tool=b_name,
                    candidate_tool=None,
                    cost=round(delete_cost, 4),
                )
            )
            i -= 1
            continue

        c_name = _tool_name(candidate_calls[j - 1])
        ops.append(
            AlignmentOp(
                op="insert",
                baseline_index=None,
                candidate_index=j - 1,
                baseline_tool=None,
                candidate_tool=c_name,
                cost=round(insert_cost, 4),
            )
        )
        j -= 1

    ops.reverse()
    matches = sum(1 for o in ops if o.op == "match")
    substitutions = sum(1 for o in ops if o.op == "substitute")
    insertions = sum(1 for o in ops if o.op == "insert")
    deletions = sum(1 for o in ops if o.op == "delete")

    max_cost = max(m * delete_cost, n * insert_cost, 1.0)
    edit_dist = round(dp[m][n], 4)
    similarity = round(max(0.0, min(1.0, 1.0 - (edit_dist / max_cost))), 4)

    return LevenshteinAlignment(
        edit_distance=edit_dist,
        raw_edit_distance=raw_dp[m][n],
        normalized_similarity=similarity,
        matches=matches,
        substitutions=substitutions,
        insertions=insertions,
        deletions=deletions,
        operations=tuple(ops),
    )


# ---------------------------------------------------------------------------
# 3. Flamegraph SVG Exporter
# ---------------------------------------------------------------------------

_KIND_COLORS: dict[str, str] = {
    "root": "#3b4252",
    "llm": "#4c78a8",
    "tool": "#f58518",
    "retrieval": "#54a24b",
    "output": "#b279a2",
    "error": "#e45756",
}


@dataclass(frozen=True)
class _FlameFrame:
    label: str
    depth: int
    start_ms: float
    duration_ms: float
    color: str
    tooltip: str


def _build_trace_frames(trace: ExecutionTrace) -> tuple[list[_FlameFrame], float]:
    """Build hierarchical flamegraph frames from an ExecutionTrace."""
    otel_spans = trace.metadata.get("otel_spans")
    total_ms = float(trace.total_latency_ms or 0.0)

    frames: list[_FlameFrame] = []

    if isinstance(otel_spans, list) and otel_spans:
        span_by_id = {str(s["span_id"]): s for s in otel_spans if "span_id" in s}
        max_end = max(
            (float(s.get("start_offset_ms", 0.0)) + float(s.get("duration_ms", 0.0)))
            for s in otel_spans
        )
        total_ms = max(total_ms, max_end)

        def _depth_of(span_id: str) -> int:
            depth = 1
            seen: set[str] = {span_id}
            cur = span_by_id.get(span_id)
            while cur and cur.get("parent_span_id"):
                pid = str(cur["parent_span_id"])
                if pid in seen or pid not in span_by_id:
                    break
                seen.add(pid)
                depth += 1
                cur = span_by_id[pid]
            return depth

        frames.append(
            _FlameFrame(
                label=f"{trace.task_id} ({trace.model_version}) [{total_ms:.1f}ms]",
                depth=0,
                start_ms=0.0,
                duration_ms=total_ms,
                color=_KIND_COLORS["error"] if trace.status != "ok" else _KIND_COLORS["root"],
                tooltip=f"trace={trace.trace_id} model={trace.model_version} status={trace.status} total={total_ms:.2f}ms",
            )
        )
        for s in otel_spans:
            sid = str(s["span_id"])
            kind = str(s.get("kind", "llm"))
            status = str(s.get("status", "ok"))
            dur = float(s.get("duration_ms", 0.0))
            start = float(s.get("start_offset_ms", 0.0))
            color = _KIND_COLORS["error"] if status != "ok" else _KIND_COLORS.get(kind, "#4c78a8")
            name = str(s.get("name", sid))
            pct = (dur / total_ms * 100.0) if total_ms > 0 else 0.0
            frames.append(
                _FlameFrame(
                    label=f"{name} ({dur:.1f}ms)",
                    depth=_depth_of(sid),
                    start_ms=start,
                    duration_ms=dur,
                    color=color,
                    tooltip=f"{name} | kind={kind} | {dur:.2f}ms ({pct:.1f}%) | status={status}",
                )
            )
        return frames, total_ms

    # Fallback: sequential frames from trace.steps
    sum_ms = sum(step.latency_ms for step in trace.steps)
    total_ms = max(total_ms, sum_ms)
    frames.append(
        _FlameFrame(
            label=f"{trace.task_id} ({trace.model_version}) [{total_ms:.1f}ms]",
            depth=0,
            start_ms=0.0,
            duration_ms=total_ms,
            color=_KIND_COLORS["error"] if trace.status != "ok" else _KIND_COLORS["root"],
            tooltip=f"trace={trace.trace_id} model={trace.model_version} status={trace.status} total={total_ms:.2f}ms",
        )
    )

    cursor = 0.0
    for step in trace.steps:
        is_err = step.tool_call is not None and step.tool_call.status == "error"
        color = _KIND_COLORS["error"] if is_err else _KIND_COLORS.get(step.kind, "#4c78a8")
        pct = (step.latency_ms / total_ms * 100.0) if total_ms > 0 else 0.0
        label = f"{step.kind}:{step.step_id} ({step.latency_ms:.1f}ms)"
        if step.tool_call is not None:
            label = f"tool:{step.tool_call.name} ({step.latency_ms:.1f}ms)"
        frames.append(
            _FlameFrame(
                label=label,
                depth=1,
                start_ms=cursor,
                duration_ms=step.latency_ms,
                color=color,
                tooltip=(
                    f"{label} | {pct:.1f}% | tokens_in={step.tokens_in} tokens_out={step.tokens_out}"
                ),
            )
        )
        cursor += step.latency_ms

    return frames, total_ms


def _render_svg_frames(
    frames: list[_FlameFrame],
    total_ms: float,
    *,
    width: int,
    row_height: int,
    title: str,
) -> str:
    if width < 200:
        raise ValueError("Flamegraph SVG width must be >= 200")
    if row_height < 14:
        raise ValueError("Flamegraph SVG row_height must be >= 14")

    pad_x = 16
    header_h = 36
    footer_h = 16
    max_depth = max((f.depth for f in frames), default=0)
    height = header_h + (max_depth + 1) * (row_height + 2) + footer_h
    usable_w = width - 2 * pad_x
    denom = total_ms if total_ms > 0.0 else 1.0

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">',
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#fafafa"/>',
        f'<text x="{pad_x}" y="24" font-size="14" font-weight="bold" fill="#1f2937">'
        f"{html.escape(title, quote=True)}</text>",
    ]

    for frame in frames:
        x = pad_x + (frame.start_ms / denom) * usable_w
        w = max(2.0, (frame.duration_ms / denom) * usable_w)
        if x + w > pad_x + usable_w:
            w = max(2.0, pad_x + usable_w - x)
        y = header_h + frame.depth * (row_height + 2)

        escaped_tip = html.escape(frame.tooltip, quote=True)
        max_chars = max(0, int((w - 8) / 7))
        display_label = frame.label
        if max_chars < 4:
            display_label = ""
        elif len(display_label) > max_chars:
            display_label = display_label[: max_chars - 1] + "…"

        parts.append("<g>")
        parts.append(f"<title>{escaped_tip}</title>")
        parts.append(
            f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{row_height}" '
            f'rx="3" fill="{html.escape(frame.color, quote=True)}" stroke="#ffffff" stroke-width="1"/>'
        )
        if display_label:
            parts.append(
                f'<text x="{x + 5:.2f}" y="{y + row_height - 8}" font-size="11" fill="#ffffff">'
                f"{html.escape(display_label, quote=True)}</text>"
            )
        parts.append("</g>")

    parts.append("</svg>")
    return "\n".join(parts)


def export_flamegraph_svg(
    trace: ExecutionTrace,
    *,
    width: int = 960,
    row_height: int = 26,
    title: str | None = None,
) -> str:
    """Render an ExecutionTrace as a standalone, XML-valid SVG flamegraph."""
    frames, total_ms = _build_trace_frames(trace)
    chart_title = title or f"Trace Flamegraph: {trace.task_id} ({trace.model_version})"
    return _render_svg_frames(
        frames, total_ms, width=width, row_height=row_height, title=chart_title
    )


def _delta_color(delta_ms: float) -> str:
    if delta_ms > 50.0:
        return "#d9534f"  # strong regression
    if delta_ms > 5.0:
        return "#f0ad4e"  # mild regression
    if delta_ms < -5.0:
        return "#5cb85c"  # speedup
    return "#6c757d"  # neutral


def export_diff_flamegraph_svg(
    baseline: ExecutionTrace,
    candidate: ExecutionTrace,
    *,
    width: int = 960,
    row_height: int = 26,
    title: str | None = None,
) -> str:
    """Render a differential SVG flamegraph comparing baseline vs candidate latency."""
    base_total = float(baseline.total_latency_ms or 0.0)
    cand_total = float(candidate.total_latency_ms or 0.0)
    total_delta = round(cand_total - base_total, 2)
    scale_ms = max(base_total, cand_total, 1.0)

    # Map baseline latencies by (kind, tool_name_or_step_id) for delta coloring.
    base_lat: dict[str, float] = {}
    for step in baseline.steps:
        key = f"tool:{step.tool_call.name}" if step.tool_call else f"{step.kind}:{step.step_id}"
        base_lat[key] = base_lat.get(key, 0.0) + step.latency_ms

    frames: list[_FlameFrame] = [
        _FlameFrame(
            label=(
                f"{candidate.task_id}: {baseline.model_version} -> {candidate.model_version} "
                f"({cand_total:.1f}ms, delta {total_delta:+.1f}ms)"
            ),
            depth=0,
            start_ms=0.0,
            duration_ms=cand_total,
            color=_delta_color(total_delta),
            tooltip=(
                f"baseline={base_total:.2f}ms candidate={cand_total:.2f}ms delta={total_delta:+.2f}ms"
            ),
        )
    ]

    # Depth 1: Baseline steps for visual reference
    b_cursor = 0.0
    for step in baseline.steps:
        key = f"tool:{step.tool_call.name}" if step.tool_call else f"{step.kind}:{step.step_id}"
        frames.append(
            _FlameFrame(
                label=f"base {key} ({step.latency_ms:.1f}ms)",
                depth=1,
                start_ms=b_cursor,
                duration_ms=step.latency_ms,
                color="#4c78a8",
                tooltip=f"baseline {key}: {step.latency_ms:.2f}ms",
            )
        )
        b_cursor += step.latency_ms

    # Depth 2: Candidate steps colored by latency delta vs baseline
    c_cursor = 0.0
    for step in candidate.steps:
        key = f"tool:{step.tool_call.name}" if step.tool_call else f"{step.kind}:{step.step_id}"
        prev = base_lat.get(key, 0.0)
        delta = round(step.latency_ms - prev, 2)
        frames.append(
            _FlameFrame(
                label=f"cand {key} ({step.latency_ms:.1f}ms, {delta:+.1f}ms)",
                depth=2,
                start_ms=c_cursor,
                duration_ms=step.latency_ms,
                color=_delta_color(delta),
                tooltip=f"candidate {key}: {step.latency_ms:.2f}ms (baseline {prev:.2f}ms, delta {delta:+.2f}ms)",
            )
        )
        c_cursor += step.latency_ms

    chart_title = title or (
        f"Diff Flamegraph: {candidate.task_id} ({baseline.model_version} vs {candidate.model_version})"
    )
    return _render_svg_frames(
        frames, scale_ms, width=width, row_height=row_height, title=chart_title
    )


# ---------------------------------------------------------------------------
# 4. Deterministic Scale / Stress Benchmark
# ---------------------------------------------------------------------------


def _build_synthetic_suite(
    num_tasks: int,
    steps_per_trace: int,
) -> tuple[list[ExecutionTrace], list[ExecutionTrace]]:
    """Generate deterministic baseline and candidate suites for benchmarking."""
    tool_pool = (
        "search_docs",
        "lookup_order",
        "check_policy",
        "verify_identity",
        "calc_tax",
        "emit_receipt",
    )
    baseline: list[ExecutionTrace] = []
    candidate: list[ExecutionTrace] = []
    tool_slots = max(1, steps_per_trace - 2)

    for idx in range(num_tasks):
        task_id = f"bench-task-{idx:04d}"
        b_steps: list[TraceStep] = [
            TraceStep(
                step_id="llm-0",
                kind="llm",
                latency_ms=40.0 + (idx % 7) * 5.0,
                tokens_in=180,
                tokens_out=45,
            )
        ]
        c_steps: list[TraceStep] = [
            TraceStep(
                step_id="llm-0",
                kind="llm",
                latency_ms=44.0 + (idx % 7) * 6.0,
                tokens_in=190,
                tokens_out=48,
            )
        ]

        for s in range(tool_slots):
            t_name = tool_pool[(idx + s) % len(tool_pool)]
            b_lat = 20.0 + ((idx + s) % 5) * 4.0
            b_steps.append(
                TraceStep(
                    step_id=f"tool-{s}",
                    kind="tool",
                    latency_ms=b_lat,
                    tool_call=ToolCall(
                        name=t_name,
                        arguments={"task": idx, "slot": s},
                        status="ok",
                        latency_ms=b_lat,
                    ),
                )
            )
            # Inject deterministic drift on every 5th task
            c_name = tool_pool[(idx + s + 1) % len(tool_pool)] if (idx % 5 == 0 and s == 0) else t_name
            c_lat = b_lat * (1.45 if idx % 4 == 0 else 1.05)
            c_steps.append(
                TraceStep(
                    step_id=f"tool-{s}",
                    kind="tool",
                    latency_ms=round(c_lat, 2),
                    tool_call=ToolCall(
                        name=c_name,
                        arguments={"task": idx, "slot": s, "v": 2 if idx % 3 == 0 else 1},
                        status="error" if (idx % 10 == 0 and s == tool_slots - 1) else "ok",
                        latency_ms=round(c_lat, 2),
                        error_message="upstream_503" if (idx % 10 == 0 and s == tool_slots - 1) else None,
                    ),
                )
            )

        b_out = f"Task {task_id} completed with status approved."
        c_out = (
            f"Task {task_id} failed due to upstream error."
            if idx % 10 == 0
            else f"Task {task_id} completed with status approved."
        )
        b_steps.append(
            TraceStep(step_id="out-0", kind="output", latency_ms=15.0, output_text=b_out)
        )
        c_steps.append(
            TraceStep(step_id="out-0", kind="output", latency_ms=18.0, output_text=c_out)
        )

        baseline.append(
            ExecutionTrace(
                trace_id=f"tr-base-{idx:04d}",
                model_version="bench-v1",
                task_id=task_id,
                steps=tuple(b_steps),
                final_output=b_out,
                status="ok",
            )
        )
        candidate.append(
            ExecutionTrace(
                trace_id=f"tr-cand-{idx:04d}",
                model_version="bench-v2",
                task_id=task_id,
                steps=tuple(c_steps),
                final_output=c_out,
                status="error" if idx % 10 == 0 else "ok",
            )
        )

    return baseline, candidate


def run_benchmark(
    *,
    num_tasks: int = 40,
    steps_per_trace: int = 10,
) -> dict[str, Any]:
    """Run a fast, deterministic end-to-end scale benchmark and return JSON receipts."""
    if num_tasks < 1:
        raise ValueError("num_tasks must be >= 1")
    if steps_per_trace < 3:
        raise ValueError("steps_per_trace must be >= 3")

    t_start = time.perf_counter()

    # Stage 1: Synthetic generation + OTel JSONL round-trip ingestion
    base_raw, cand_raw = _build_synthetic_suite(num_tasks, steps_per_trace)
    t_otel_start = time.perf_counter()
    base_jsonl = export_traces_to_otel_jsonl(base_raw)
    cand_jsonl = export_traces_to_otel_jsonl(cand_raw)
    base_traces = ingest_otel_jsonl(base_jsonl, default_model_version="bench-v1")
    cand_traces = ingest_otel_jsonl(cand_jsonl, default_model_version="bench-v2")
    otel_ms = (time.perf_counter() - t_otel_start) * 1000.0

    # Stage 2: Suite diffing
    t_diff_start = time.perf_counter()
    suite_report = compare_trace_suites(base_traces, cand_traces)
    diff_ms = (time.perf_counter() - t_diff_start) * 1000.0

    # Stage 3: Levenshtein tool-call alignment across all matched pairs
    t_align_start = time.perf_counter()
    total_edit_distance = 0.0
    for b_tr, c_tr in zip(base_traces, cand_traces):
        al = align_tool_calls_levenshtein(b_tr.tool_calls, c_tr.tool_calls)
        total_edit_distance += al.edit_distance
    align_ms = (time.perf_counter() - t_align_start) * 1000.0

    # Stage 4: Flamegraph SVG rendering (single + diff)
    t_svg_start = time.perf_counter()
    single_svg = export_flamegraph_svg(base_traces[0])
    diff_svg = export_diff_flamegraph_svg(base_traces[0], cand_traces[0])
    svg_ms = (time.perf_counter() - t_svg_start) * 1000.0

    total_ms = (time.perf_counter() - t_start) * 1000.0
    total_spans = (len(base_traces) + len(cand_traces)) * steps_per_trace

    return {
        "benchmark": "trace-replay-diff",
        "status": "ok",
        "config": {
            "num_tasks": num_tasks,
            "steps_per_trace": steps_per_trace,
            "total_spans": total_spans,
        },
        "timings_ms": {
            "otel_jsonl_roundtrip": round(otel_ms, 3),
            "suite_diff": round(diff_ms, 3),
            "levenshtein_alignment": round(align_ms, 3),
            "flamegraph_svg": round(svg_ms, 3),
            "total": round(total_ms, 3),
        },
        "throughput": {
            "spans_per_sec": round(total_spans / max(otel_ms / 1000.0, 1e-6), 1),
            "trace_pairs_per_sec": round(num_tasks / max(diff_ms / 1000.0, 1e-6), 1),
            "alignments_per_sec": round(num_tasks / max(align_ms / 1000.0, 1e-6), 1),
        },
        "receipts": {
            "matched_tasks": suite_report.matched_tasks,
            "verdict_counts": suite_report.verdict_counts,
            "total_levenshtein_distance": round(total_edit_distance, 4),
            "single_svg_bytes": len(single_svg.encode("utf-8")),
            "diff_svg_bytes": len(diff_svg.encode("utf-8")),
        },
    }
