"""Core trace models and regression diff engine for trace-replay-diff."""

from __future__ import annotations

import difflib
import json
import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any

VALID_STEP_KINDS = frozenset({"llm", "tool", "retrieval", "output"})
VALID_TRACE_STATUSES = frozenset({"ok", "error", "timeout"})
VALID_TOOL_STATUSES = frozenset({"ok", "error"})
SEVERITY_WEIGHTS = {
    "critical": 40.0,
    "high": 25.0,
    "medium": 12.0,
    "low": 5.0,
}


@dataclass(frozen=True)
class ToolCall:
    """Single tool invocation recorded inside a trace step."""

    name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    status: str = "ok"
    latency_ms: float = 0.0
    error_message: str | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("ToolCall.name must be a non-empty string")
        if self.status not in VALID_TOOL_STATUSES:
            raise ValueError(
                f"ToolCall.status must be one of {sorted(VALID_TOOL_STATUSES)}, got {self.status!r}"
            )
        if self.latency_ms < 0:
            raise ValueError("ToolCall.latency_ms must be non-negative")


@dataclass(frozen=True)
class TraceStep:
    """One atomic step inside an agent or model execution trace."""

    step_id: str
    kind: str
    latency_ms: float
    tokens_in: int = 0
    tokens_out: int = 0
    tool_call: ToolCall | None = None
    output_text: str = ""

    def __post_init__(self) -> None:
        if not self.step_id or not self.step_id.strip():
            raise ValueError("TraceStep.step_id must be a non-empty string")
        if self.kind not in VALID_STEP_KINDS:
            raise ValueError(
                f"TraceStep.kind must be one of {sorted(VALID_STEP_KINDS)}, got {self.kind!r}"
            )
        if self.latency_ms < 0:
            raise ValueError("TraceStep.latency_ms must be non-negative")
        if self.tokens_in < 0 or self.tokens_out < 0:
            raise ValueError("TraceStep token counts must be non-negative")
        if self.kind == "tool" and self.tool_call is None:
            raise ValueError("TraceStep with kind='tool' must include a ToolCall")


@dataclass(frozen=True)
class ExecutionTrace:
    """Normalized execution trace for a single model version and task."""

    trace_id: str
    model_version: str
    task_id: str
    steps: tuple[TraceStep, ...]
    final_output: str
    total_latency_ms: float | None = None
    status: str = "ok"
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.trace_id or not self.trace_id.strip():
            raise ValueError("ExecutionTrace.trace_id must be non-empty")
        if not self.model_version or not self.model_version.strip():
            raise ValueError("ExecutionTrace.model_version must be non-empty")
        if not self.task_id or not self.task_id.strip():
            raise ValueError("ExecutionTrace.task_id must be non-empty")
        if self.status not in VALID_TRACE_STATUSES:
            raise ValueError(
                f"ExecutionTrace.status must be one of {sorted(VALID_TRACE_STATUSES)}, got {self.status!r}"
            )
        if isinstance(self.steps, list):
            object.__setattr__(self, "steps", tuple(self.steps))
        computed = round(sum(step.latency_ms for step in self.steps), 3)
        if self.total_latency_ms is None:
            object.__setattr__(self, "total_latency_ms", computed)
        elif self.total_latency_ms < 0:
            raise ValueError("ExecutionTrace.total_latency_ms must be non-negative")

    @property
    def tool_calls(self) -> list[ToolCall]:
        return [step.tool_call for step in self.steps if step.tool_call is not None]

    @property
    def total_tokens_in(self) -> int:
        return sum(step.tokens_in for step in self.steps)

    @property
    def total_tokens_out(self) -> int:
        return sum(step.tokens_out for step in self.steps)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DiffThresholds:
    """Thresholds controlling when trace deltas are flagged as regressions."""

    latency_regression_ratio: float = 1.25
    latency_regression_ms: float = 100.0
    output_similarity_floor: float = 0.85
    token_regression_ratio: float = 1.30

    def __post_init__(self) -> None:
        if self.latency_regression_ratio <= 1.0:
            raise ValueError("latency_regression_ratio must be > 1.0")
        if self.latency_regression_ms < 0:
            raise ValueError("latency_regression_ms must be >= 0")
        if not (0.0 <= self.output_similarity_floor <= 1.0):
            raise ValueError("output_similarity_floor must be in [0.0, 1.0]")
        if self.token_regression_ratio <= 1.0:
            raise ValueError("token_regression_ratio must be > 1.0")


@dataclass(frozen=True)
class RegressionFinding:
    """Isolated regression signal with severity and structured evidence."""

    category: str
    severity: str
    summary: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolCallDiff:
    """Comparison of tool-call sequences, arguments, and error states."""

    baseline_sequence: list[str]
    candidate_sequence: list[str]
    sequence_match_ratio: float
    added_calls: list[dict[str, Any]]
    removed_calls: list[dict[str, Any]]
    replaced_calls: list[dict[str, Any]]
    argument_changes: list[dict[str, Any]]
    new_errors: list[dict[str, Any]]
    resolved_errors: list[dict[str, Any]]


@dataclass(frozen=True)
class LatencyDiff:
    """Comparison of end-to-end and per-kind latency between traces."""

    baseline_total_ms: float
    candidate_total_ms: float
    delta_ms: float
    delta_pct: float
    by_kind_delta_ms: dict[str, float]
    top_regression_source: str | None
    top_regression_delta_ms: float


@dataclass(frozen=True)
class OutputDiff:
    """Comparison of final output text, token usage, and terminal status."""

    baseline_status: str
    candidate_status: str
    sequence_similarity: float
    token_jaccard_similarity: float
    combined_similarity: float
    tokens_in_delta: int
    tokens_out_delta: int
    unified_diff: list[str]


@dataclass(frozen=True)
class TraceDiffReport:
    """Complete deterministic regression report for a pair of traces."""

    task_id: str
    baseline_trace_id: str
    candidate_trace_id: str
    baseline_model: str
    candidate_model: str
    verdict: str
    regression_score: float
    tool_diff: ToolCallDiff
    latency_diff: LatencyDiff
    output_diff: OutputDiff
    findings: list[RegressionFinding]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


@dataclass(frozen=True)
class SuiteDiffReport:
    """Aggregated regression report across a suite of matched tasks."""

    baseline_model: str
    candidate_model: str
    matched_tasks: int
    unmatched_baseline_tasks: list[str]
    unmatched_candidate_tasks: list[str]
    verdict_counts: dict[str, int]
    p50_latency_delta_ms: float
    p95_latency_delta_ms: float
    mean_output_similarity: float
    worst_tasks: list[dict[str, Any]]
    reports: list[TraceDiffReport]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


def trace_from_dict(data: dict[str, Any]) -> ExecutionTrace:
    """Parse a JSON-compatible dictionary into a validated ExecutionTrace."""
    raw_steps = data.get("steps", [])
    steps: list[TraceStep] = []
    for item in raw_steps:
        raw_tc = item.get("tool_call")
        tool_call = None
        if raw_tc is not None:
            tool_call = ToolCall(
                name=str(raw_tc["name"]),
                arguments=dict(raw_tc.get("arguments", {})),
                status=str(raw_tc.get("status", "ok")),
                latency_ms=float(raw_tc.get("latency_ms", 0.0)),
                error_message=raw_tc.get("error_message"),
            )
        steps.append(
            TraceStep(
                step_id=str(item["step_id"]),
                kind=str(item["kind"]),
                latency_ms=float(item["latency_ms"]),
                tokens_in=int(item.get("tokens_in", 0)),
                tokens_out=int(item.get("tokens_out", 0)),
                tool_call=tool_call,
                output_text=str(item.get("output_text", "")),
            )
        )
    total_latency = data.get("total_latency_ms")
    return ExecutionTrace(
        trace_id=str(data["trace_id"]),
        model_version=str(data["model_version"]),
        task_id=str(data["task_id"]),
        steps=tuple(steps),
        final_output=str(data.get("final_output", "")),
        total_latency_ms=float(total_latency) if total_latency is not None else None,
        status=str(data.get("status", "ok")),
        metadata=dict(data.get("metadata", {})),
    )


def _diff_arguments(
    base_args: dict[str, Any], cand_args: dict[str, Any]
) -> dict[str, Any]:
    """Compute structured key-level differences between two tool argument dicts."""
    base_keys = set(base_args.keys())
    cand_keys = set(cand_args.keys())
    added = {k: cand_args[k] for k in sorted(cand_keys - base_keys)}
    removed = {k: base_args[k] for k in sorted(base_keys - cand_keys)}
    changed: dict[str, dict[str, Any]] = {}
    for key in sorted(base_keys & cand_keys):
        if base_args[key] != cand_args[key]:
            changed[key] = {"baseline": base_args[key], "candidate": cand_args[key]}
    return {"added": added, "removed": removed, "changed": changed}


def _compare_tool_calls(
    baseline_calls: list[ToolCall], candidate_calls: list[ToolCall]
) -> ToolCallDiff:
    """Align tool-call sequences and isolate call, argument, and error regressions."""
    base_names = [call.name for call in baseline_calls]
    cand_names = [call.name for call in candidate_calls]

    matcher = difflib.SequenceMatcher(a=base_names, b=cand_names, autojunk=False)
    ratio = 1.0 if (not base_names and not cand_names) else round(matcher.ratio(), 4)

    added_calls: list[dict[str, Any]] = []
    removed_calls: list[dict[str, Any]] = []
    replaced_calls: list[dict[str, Any]] = []
    argument_changes: list[dict[str, Any]] = []
    new_errors: list[dict[str, Any]] = []
    resolved_errors: list[dict[str, Any]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                b_call = baseline_calls[i1 + offset]
                c_call = candidate_calls[j1 + offset]
                arg_delta = _diff_arguments(b_call.arguments, c_call.arguments)
                if arg_delta["added"] or arg_delta["removed"] or arg_delta["changed"]:
                    argument_changes.append(
                        {
                            "tool": b_call.name,
                            "baseline_index": i1 + offset,
                            "candidate_index": j1 + offset,
                            "diff": arg_delta,
                        }
                    )
                if b_call.status == "ok" and c_call.status == "error":
                    new_errors.append(
                        {
                            "tool": c_call.name,
                            "candidate_index": j1 + offset,
                            "error_message": c_call.error_message,
                        }
                    )
                elif b_call.status == "error" and c_call.status == "ok":
                    resolved_errors.append(
                        {
                            "tool": b_call.name,
                            "baseline_index": i1 + offset,
                        }
                    )
        elif tag == "insert":
            for j in range(j1, j2):
                c_call = candidate_calls[j]
                added_calls.append(
                    {
                        "tool": c_call.name,
                        "candidate_index": j,
                        "status": c_call.status,
                        "arguments": c_call.arguments,
                    }
                )
                if c_call.status == "error":
                    new_errors.append(
                        {
                            "tool": c_call.name,
                            "candidate_index": j,
                            "error_message": c_call.error_message,
                        }
                    )
        elif tag == "delete":
            for i in range(i1, i2):
                b_call = baseline_calls[i]
                removed_calls.append(
                    {
                        "tool": b_call.name,
                        "baseline_index": i,
                        "status": b_call.status,
                        "arguments": b_call.arguments,
                    }
                )
        elif tag == "replace":
            replaced_calls.append(
                {
                    "baseline_range": [i1, i2],
                    "candidate_range": [j1, j2],
                    "baseline_tools": base_names[i1:i2],
                    "candidate_tools": cand_names[j1:j2],
                }
            )
            for j in range(j1, j2):
                c_call = candidate_calls[j]
                if c_call.status == "error":
                    new_errors.append(
                        {
                            "tool": c_call.name,
                            "candidate_index": j,
                            "error_message": c_call.error_message,
                        }
                    )

    return ToolCallDiff(
        baseline_sequence=base_names,
        candidate_sequence=cand_names,
        sequence_match_ratio=ratio,
        added_calls=added_calls,
        removed_calls=removed_calls,
        replaced_calls=replaced_calls,
        argument_changes=argument_changes,
        new_errors=new_errors,
        resolved_errors=resolved_errors,
    )


def _compare_latency(
    baseline: ExecutionTrace, candidate: ExecutionTrace
) -> LatencyDiff:
    """Compare total and per-kind latency and isolate the largest slowdown source."""
    base_total = float(baseline.total_latency_ms or 0.0)
    cand_total = float(candidate.total_latency_ms or 0.0)
    delta_ms = round(cand_total - base_total, 3)
    if base_total == 0.0:
        delta_pct = 0.0 if cand_total == 0.0 else 100.0
    else:
        delta_pct = round((delta_ms / base_total) * 100.0, 2)

    base_by_kind: dict[str, float] = {k: 0.0 for k in sorted(VALID_STEP_KINDS)}
    cand_by_kind: dict[str, float] = {k: 0.0 for k in sorted(VALID_STEP_KINDS)}
    for step in baseline.steps:
        base_by_kind[step.kind] += step.latency_ms
    for step in candidate.steps:
        cand_by_kind[step.kind] += step.latency_ms

    by_kind_delta = {
        k: round(cand_by_kind[k] - base_by_kind[k], 3)
        for k in sorted(VALID_STEP_KINDS)
        if base_by_kind[k] > 0 or cand_by_kind[k] > 0
    }

    # Also attribute latency deltas per tool name to pinpoint specific tool slowdowns.
    base_by_tool: dict[str, float] = {}
    cand_by_tool: dict[str, float] = {}
    for step in baseline.steps:
        if step.tool_call is not None:
            key = f"tool:{step.tool_call.name}"
            base_by_tool[key] = base_by_tool.get(key, 0.0) + step.latency_ms
    for step in candidate.steps:
        if step.tool_call is not None:
            key = f"tool:{step.tool_call.name}"
            cand_by_tool[key] = cand_by_tool.get(key, 0.0) + step.latency_ms

    source_deltas: dict[str, float] = {
        k: v for k, v in by_kind_delta.items() if k != "tool"
    }
    for key in set(base_by_tool) | set(cand_by_tool):
        source_deltas[key] = round(
            cand_by_tool.get(key, 0.0) - base_by_tool.get(key, 0.0), 3
        )
    if not base_by_tool and not cand_by_tool and "tool" in by_kind_delta:
        source_deltas["tool"] = by_kind_delta["tool"]

    top_source: str | None = None
    top_delta = 0.0
    for source, delta in sorted(source_deltas.items()):
        if delta > top_delta:
            top_delta = delta
            top_source = source

    return LatencyDiff(
        baseline_total_ms=round(base_total, 3),
        candidate_total_ms=round(cand_total, 3),
        delta_ms=delta_ms,
        delta_pct=delta_pct,
        by_kind_delta_ms=by_kind_delta,
        top_regression_source=top_source,
        top_regression_delta_ms=round(top_delta, 3),
    )


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _compare_output(
    baseline: ExecutionTrace, candidate: ExecutionTrace
) -> OutputDiff:
    """Compare final output text, token budgets, and status."""
    base_text = baseline.final_output.strip()
    cand_text = candidate.final_output.strip()

    if not base_text and not cand_text:
        seq_sim = 1.0
        jaccard = 1.0
    else:
        seq_sim = round(
            difflib.SequenceMatcher(a=base_text, b=cand_text, autojunk=False).ratio(),
            4,
        )
        base_tokens = _tokenize(base_text)
        cand_tokens = _tokenize(cand_text)
        union = base_tokens | cand_tokens
        jaccard = (
            1.0
            if not union
            else round(len(base_tokens & cand_tokens) / len(union), 4)
        )

    combined = round(0.6 * seq_sim + 0.4 * jaccard, 4)

    diff_lines = list(
        difflib.unified_diff(
            base_text.splitlines(),
            cand_text.splitlines(),
            fromfile=f"{baseline.model_version}:{baseline.trace_id}",
            tofile=f"{candidate.model_version}:{candidate.trace_id}",
            lineterm="",
        )
    )

    return OutputDiff(
        baseline_status=baseline.status,
        candidate_status=candidate.status,
        sequence_similarity=seq_sim,
        token_jaccard_similarity=jaccard,
        combined_similarity=combined,
        tokens_in_delta=candidate.total_tokens_in - baseline.total_tokens_in,
        tokens_out_delta=candidate.total_tokens_out - baseline.total_tokens_out,
        unified_diff=diff_lines,
    )


def compare_traces(
    baseline: ExecutionTrace,
    candidate: ExecutionTrace,
    thresholds: DiffThresholds | None = None,
) -> TraceDiffReport:
    """Compare two execution traces and isolate tool, latency, and output regressions."""
    cfg = thresholds or DiffThresholds()
    if baseline.task_id != candidate.task_id:
        raise ValueError(
            f"Cannot compare traces from different tasks: {baseline.task_id!r} vs {candidate.task_id!r}"
        )

    tool_diff = _compare_tool_calls(baseline.tool_calls, candidate.tool_calls)
    latency_diff = _compare_latency(baseline, candidate)
    output_diff = _compare_output(baseline, candidate)

    findings: list[RegressionFinding] = []

    # 1. Terminal status regression
    if baseline.status == "ok" and candidate.status != "ok":
        findings.append(
            RegressionFinding(
                category="status",
                severity="critical",
                summary=f"Trace status regressed from 'ok' to {candidate.status!r}.",
                details={
                    "baseline_status": baseline.status,
                    "candidate_status": candidate.status,
                },
            )
        )

    # 2. Tool-call regressions
    if tool_diff.new_errors:
        findings.append(
            RegressionFinding(
                category="tool_call",
                severity="critical",
                summary=f"{len(tool_diff.new_errors)} new tool error(s) detected in candidate.",
                details={"new_errors": tool_diff.new_errors},
            )
        )

    if tool_diff.removed_calls or tool_diff.replaced_calls:
        findings.append(
            RegressionFinding(
                category="tool_call",
                severity="high",
                summary="Tool call sequence diverged (removed or replaced calls).",
                details={
                    "removed_calls": tool_diff.removed_calls,
                    "replaced_calls": tool_diff.replaced_calls,
                    "sequence_match_ratio": tool_diff.sequence_match_ratio,
                },
            )
        )

    if tool_diff.added_calls:
        findings.append(
            RegressionFinding(
                category="tool_call",
                severity="medium",
                summary=f"{len(tool_diff.added_calls)} extra tool call(s) added in candidate.",
                details={"added_calls": tool_diff.added_calls},
            )
        )

    if tool_diff.argument_changes:
        findings.append(
            RegressionFinding(
                category="tool_call",
                severity="medium",
                summary=f"Tool arguments changed on {len(tool_diff.argument_changes)} matched call(s).",
                details={"argument_changes": tool_diff.argument_changes},
            )
        )

    # 3. Latency regression
    base_ms = latency_diff.baseline_total_ms
    cand_ms = latency_diff.candidate_total_ms
    ratio = (cand_ms / base_ms) if base_ms > 0 else (math.inf if cand_ms > 0 else 1.0)
    if (
        latency_diff.delta_ms >= cfg.latency_regression_ms
        and ratio >= cfg.latency_regression_ratio
    ):
        severity = "high" if ratio >= 1.75 else "medium"
        findings.append(
            RegressionFinding(
                category="latency",
                severity=severity,
                summary=(
                    f"Total latency increased by {latency_diff.delta_ms:.1f} ms "
                    f"(+{latency_diff.delta_pct:.1f}%)."
                ),
                details={
                    "baseline_total_ms": base_ms,
                    "candidate_total_ms": cand_ms,
                    "top_regression_source": latency_diff.top_regression_source,
                    "top_regression_delta_ms": latency_diff.top_regression_delta_ms,
                },
            )
        )

    # 4. Output drift
    if output_diff.combined_similarity < cfg.output_similarity_floor:
        severity = "high" if output_diff.combined_similarity < 0.60 else "medium"
        findings.append(
            RegressionFinding(
                category="output",
                severity=severity,
                summary=(
                    f"Output similarity dropped to {output_diff.combined_similarity:.3f} "
                    f"(floor {cfg.output_similarity_floor:.2f})."
                ),
                details={
                    "sequence_similarity": output_diff.sequence_similarity,
                    "token_jaccard_similarity": output_diff.token_jaccard_similarity,
                    "combined_similarity": output_diff.combined_similarity,
                },
            )
        )

    # 5. Token budget regression
    base_tokens = baseline.total_tokens_in + baseline.total_tokens_out
    cand_tokens = candidate.total_tokens_in + candidate.total_tokens_out
    if base_tokens > 0 and (cand_tokens / base_tokens) >= cfg.token_regression_ratio:
        findings.append(
            RegressionFinding(
                category="tokens",
                severity="low",
                summary=f"Total token usage increased from {base_tokens} to {cand_tokens}.",
                details={
                    "baseline_tokens": base_tokens,
                    "candidate_tokens": cand_tokens,
                    "tokens_in_delta": output_diff.tokens_in_delta,
                    "tokens_out_delta": output_diff.tokens_out_delta,
                },
            )
        )

    raw_score = sum(SEVERITY_WEIGHTS[f.severity] for f in findings)
    regression_score = round(min(100.0, raw_score), 2)

    severities = {f.severity for f in findings}
    if "critical" in severities or "high" in severities or regression_score >= 40.0:
        verdict = "fail"
    elif findings:
        verdict = "warn"
    else:
        verdict = "pass"

    return TraceDiffReport(
        task_id=baseline.task_id,
        baseline_trace_id=baseline.trace_id,
        candidate_trace_id=candidate.trace_id,
        baseline_model=baseline.model_version,
        candidate_model=candidate.model_version,
        verdict=verdict,
        regression_score=regression_score,
        tool_diff=tool_diff,
        latency_diff=latency_diff,
        output_diff=output_diff,
        findings=findings,
    )


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * (pct / 100.0)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(ordered[lo], 3)
    weight = idx - lo
    return round(ordered[lo] * (1.0 - weight) + ordered[hi] * weight, 3)


def compare_trace_suites(
    baseline_traces: list[ExecutionTrace],
    candidate_traces: list[ExecutionTrace],
    thresholds: DiffThresholds | None = None,
) -> SuiteDiffReport:
    """Match traces by task_id and aggregate regressions across a replay suite."""
    if not baseline_traces or not candidate_traces:
        raise ValueError("Both baseline_traces and candidate_traces must be non-empty")

    base_by_task = {t.task_id: t for t in baseline_traces}
    cand_by_task = {t.task_id: t for t in candidate_traces}

    matched_ids = sorted(set(base_by_task) & set(cand_by_task))
    unmatched_base = sorted(set(base_by_task) - set(cand_by_task))
    unmatched_cand = sorted(set(cand_by_task) - set(base_by_task))

    reports = [
        compare_traces(base_by_task[tid], cand_by_task[tid], thresholds=thresholds)
        for tid in matched_ids
    ]

    verdict_counts = {"pass": 0, "warn": 0, "fail": 0}
    for rep in reports:
        verdict_counts[rep.verdict] += 1

    latency_deltas = [r.latency_diff.delta_ms for r in reports]
    similarities = [r.output_diff.combined_similarity for r in reports]
    mean_sim = round(sum(similarities) / len(similarities), 4) if similarities else 0.0

    worst = sorted(
        reports, key=lambda r: (-r.regression_score, -r.latency_diff.delta_ms, r.task_id)
    )[:5]
    worst_summary = [
        {
            "task_id": r.task_id,
            "verdict": r.verdict,
            "regression_score": r.regression_score,
            "latency_delta_ms": r.latency_diff.delta_ms,
            "output_similarity": r.output_diff.combined_similarity,
            "finding_count": len(r.findings),
        }
        for r in worst
    ]

    return SuiteDiffReport(
        baseline_model=baseline_traces[0].model_version,
        candidate_model=candidate_traces[0].model_version,
        matched_tasks=len(reports),
        unmatched_baseline_tasks=unmatched_base,
        unmatched_candidate_tasks=unmatched_cand,
        verdict_counts=verdict_counts,
        p50_latency_delta_ms=_percentile(latency_deltas, 50.0),
        p95_latency_delta_ms=_percentile(latency_deltas, 95.0),
        mean_output_similarity=mean_sim,
        worst_tasks=worst_summary,
        reports=reports,
    )


def build_demo_traces() -> tuple[list[ExecutionTrace], list[ExecutionTrace]]:
    """Return a deterministic pair of baseline and candidate trace suites for demos."""
    baseline = [
        ExecutionTrace(
            trace_id="tr-base-001",
            model_version="model-v1.4",
            task_id="refund-eligibility",
            steps=(
                TraceStep(
                    step_id="s1",
                    kind="llm",
                    latency_ms=180.0,
                    tokens_in=210,
                    tokens_out=45,
                ),
                TraceStep(
                    step_id="s2",
                    kind="tool",
                    latency_ms=120.0,
                    tool_call=ToolCall(
                        name="lookup_order",
                        arguments={"order_id": "ORD-4912"},
                        status="ok",
                        latency_ms=120.0,
                    ),
                ),
                TraceStep(
                    step_id="s3",
                    kind="tool",
                    latency_ms=95.0,
                    tool_call=ToolCall(
                        name="check_refund_policy",
                        arguments={"tier": "standard", "days_since_purchase": 12},
                        status="ok",
                        latency_ms=95.0,
                    ),
                ),
                TraceStep(
                    step_id="s4",
                    kind="output",
                    latency_ms=110.0,
                    tokens_in=340,
                    tokens_out=68,
                    output_text="Order ORD-4912 is eligible for a full refund within the 30-day window.",
                ),
            ),
            final_output="Order ORD-4912 is eligible for a full refund within the 30-day window.",
            status="ok",
        ),
        ExecutionTrace(
            trace_id="tr-base-002",
            model_version="model-v1.4",
            task_id="sql-revenue-summary",
            steps=(
                TraceStep(
                    step_id="s1",
                    kind="llm",
                    latency_ms=200.0,
                    tokens_in=190,
                    tokens_out=55,
                ),
                TraceStep(
                    step_id="s2",
                    kind="tool",
                    latency_ms=140.0,
                    tool_call=ToolCall(
                        name="run_sql",
                        arguments={"query": "SELECT SUM(amount) FROM invoices WHERE quarter='Q3'"},
                        status="ok",
                        latency_ms=140.0,
                    ),
                ),
                TraceStep(
                    step_id="s3",
                    kind="output",
                    latency_ms=90.0,
                    tokens_in=260,
                    tokens_out=32,
                    output_text="Q3 total invoice revenue is $142,800.",
                ),
            ),
            final_output="Q3 total invoice revenue is $142,800.",
            status="ok",
        ),
    ]

    candidate = [
        ExecutionTrace(
            trace_id="tr-cand-001",
            model_version="model-v1.5-rc1",
            task_id="refund-eligibility",
            steps=(
                TraceStep(
                    step_id="s1",
                    kind="llm",
                    latency_ms=310.0,
                    tokens_in=240,
                    tokens_out=82,
                ),
                TraceStep(
                    step_id="s2",
                    kind="tool",
                    latency_ms=290.0,
                    tool_call=ToolCall(
                        name="lookup_order",
                        arguments={"order_id": "ORD-4912", "include_history": True},
                        status="ok",
                        latency_ms=290.0,
                    ),
                ),
                TraceStep(
                    step_id="s3",
                    kind="tool",
                    latency_ms=130.0,
                    tool_call=ToolCall(
                        name="check_refund_policy",
                        arguments={"tier": "standard", "days_since_purchase": 12},
                        status="error",
                        latency_ms=130.0,
                        error_message="policy_service_timeout",
                    ),
                ),
                TraceStep(
                    step_id="s4",
                    kind="output",
                    latency_ms=145.0,
                    tokens_in=410,
                    tokens_out=75,
                    output_text="Unable to confirm refund eligibility for order ORD-4912 at this time.",
                ),
            ),
            final_output="Unable to confirm refund eligibility for order ORD-4912 at this time.",
            status="ok",
        ),
        ExecutionTrace(
            trace_id="tr-cand-002",
            model_version="model-v1.5-rc1",
            task_id="sql-revenue-summary",
            steps=(
                TraceStep(
                    step_id="s1",
                    kind="llm",
                    latency_ms=195.0,
                    tokens_in=192,
                    tokens_out=54,
                ),
                TraceStep(
                    step_id="s2",
                    kind="tool",
                    latency_ms=138.0,
                    tool_call=ToolCall(
                        name="run_sql",
                        arguments={"query": "SELECT SUM(amount) FROM invoices WHERE quarter='Q3'"},
                        status="ok",
                        latency_ms=138.0,
                    ),
                ),
                TraceStep(
                    step_id="s3",
                    kind="output",
                    latency_ms=88.0,
                    tokens_in=258,
                    tokens_out=31,
                    output_text="Q3 total invoice revenue is $142,800.",
                ),
            ),
            final_output="Q3 total invoice revenue is $142,800.",
            status="ok",
        ),
    ]

    return baseline, candidate
