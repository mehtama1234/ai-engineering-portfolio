"""Extended Markdown PRD parser, budget/kill-criteria extractor, rewrite engine, and benchmark.

Extracts structured engineering artifacts from Markdown AI PRDs:
- Explicit hypotheses and falsifiability checks
- Non-AI baselines (method, quantitative metrics, stated limitation)
- Latency and cost budgets (including Markdown tables and inline constraints)
- Go/no-go kill criteria with numeric gate verification
- Actionable, copy-pasteable rewrite suggestions for missing or weak gates
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math
import re
import time
from typing import Any

from .core import (
    BASELINE_GAP_PATTERNS,
    KILL_ROLLBACK_PATTERNS,
    METRIC_PATTERNS,
    NON_AI_BASELINE_PATTERNS,
    PRDSpec,
    THRESHOLD_PATTERNS,
    lint_prd,
    parse_markdown_prd,
)


_EXTENDED_SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "hypotheses": (
        "hypotheses",
        "hypothesis",
        "product hypothesis",
        "key hypotheses",
        "assumptions",
    ),
    "non_ai_baseline": (
        "non-ai baseline",
        "non ai baseline",
        "baseline",
        "current baseline",
        "status quo",
        "deterministic baseline",
    ),
    "budgets": (
        "latency and cost budgets",
        "latency/cost budgets",
        "latency & cost budgets",
        "budgets",
        "cost and latency",
        "performance and cost",
        "slo",
        "sla",
        "constraints",
    ),
    "kill_criteria": (
        "kill criteria",
        "go/no-go",
        "go no go",
        "exit criteria",
        "launch criteria",
        "rollback criteria",
        "rollback",
    ),
}

_HYPOTHESIS_INLINE_RE = re.compile(
    r"^(?:(?:h\d+|hypothesis\s*\d*)\s*[:\-]\s*|we\s+hypothesize\s+that\s+|if\s+we\s+.+?\bthen\b)",
    flags=re.IGNORECASE,
)

_FALSIFIABLE_RE = re.compile(
    r"(?:>=|<=|>|<|by\s+\d+(?:\.\d+)?%?|from\s+\d+(?:\.\d+)?%?\s+to\s+\d+(?:\.\d+)?%?|"
    r"\b\d+(?:\.\d+)?\s*(?:%|percent|ms|s|sec|seconds|min|mins|minutes|hours|hrs|x)\b|"
    r"\$\s*\d+(?:,\d{3})*(?:\.\d+)?)",
    flags=re.IGNORECASE,
)

_LATENCY_BUDGET_RE = re.compile(
    r"(?P<metric>\b(?:p50|p90|p95|p99|ttft|median|max|end-to-end|e2e)?\s*"
    r"(?:latency|response\s+time|ttft|p50|p90|p95|p99))\b"
    r"[^.\n;]{0,24}?"
    r"(?P<op><=|<|under|below|at\s+most|max(?:imum)?(?:\s+of)?|:|=)\s*"
    r"(?P<value>-?\d+(?:\.\d+)?)\s*(?P<unit>ms|milliseconds?|s|sec|secs|seconds?)\b",
    flags=re.IGNORECASE,
)

_COST_BUDGET_RE = re.compile(
    r"(?P<metric>\b(?:unit\s+cost|inference\s+cost|llm\s+cost|token\s+cost|monthly\s+(?:spend|cost|budget)|"
    r"daily\s+(?:spend|cost|budget)|cost\s+per\s+[a-z0-9_]+|cost\s+budget|cost|spend|budget))\b"
    r"[^.\n;]{0,28}?"
    r"(?P<op><=|<|under|below|at\s+most|max(?:imum)?(?:\s+of)?|:|=)\s*"
    r"\$\s*(?P<value>-?\d+(?:,\d{3})*(?:\.\d+)?)(?P<scale>[kmb])?"
    r"(?:\s*(?:/|per\s+)(?P<denom>1k\s+[a-z]+|1m\s+[a-z]+|request|req|ticket|query|call|case|doc|month|mo|day|user))?",
    flags=re.IGNORECASE,
)

_TABLE_LATENCY_RE = re.compile(
    r"^\|\s*(?P<metric>[^|]*(?:latency|p50|p90|p95|p99|ttft)[^|]*)\|\s*"
    r"(?P<op><=|<|under|below|max)?\s*(?P<value>-?\d+(?:\.\d+)?)\s*"
    r"(?P<unit>ms|milliseconds?|s|sec|secs|seconds?)\b[^|]*\|",
    flags=re.IGNORECASE,
)

_TABLE_COST_RE = re.compile(
    r"^\|\s*(?P<metric>[^|]*(?:cost|spend|budget)[^|]*)\|\s*"
    r"(?P<op><=|<|under|below|max)?\s*\$\s*(?P<value>-?\d+(?:,\d{3})*(?:\.\d+)?)(?P<scale>[kmb])?"
    r"(?:\s*(?:/|per\s+)(?P<denom>1k\s+[a-z]+|1m\s+[a-z]+|request|req|ticket|query|call|case|doc|month|mo|day|user))?[^|]*\|",
    flags=re.IGNORECASE,
)

_KILL_ACTION_RE = re.compile(
    r"\b(rollback|roll\s+back|kill\s+switch|abort|halt|pause\s+rollout|revert|"
    r"disable\s+feature|sunset|decommission|stop\s+ship|no-go|demote\s+to\s+shadow)\b",
    flags=re.IGNORECASE,
)

_BULLET_PREFIX_RE = re.compile(r"^(?:[-*+]|\d+[.)])\s+")


@dataclass(frozen=True)
class HypothesisItem:
    """Extracted product hypothesis with falsifiability assessment."""

    statement: str
    falsifiable: bool
    metric_signals: list[str]
    line_number: int


@dataclass(frozen=True)
class BaselineClaim:
    """Extracted non-AI baseline mechanism, metrics, and limitation."""

    method: str
    metrics: list[str]
    limitation: str | None
    raw_text: str


@dataclass(frozen=True)
class BudgetConstraint:
    """Extracted latency or cost budget constraint."""

    kind: str  # "latency" | "cost"
    metric: str
    operator: str
    value: float
    unit: str
    raw_match: str
    line_number: int


@dataclass(frozen=True)
class KillCriterion:
    """Extracted go/no-go rollback or kill-switch criterion."""

    trigger: str
    action: str
    has_numeric_gate: bool
    thresholds: list[str]
    line_number: int


@dataclass(frozen=True)
class RewriteSuggestion:
    """Actionable rewrite recommendation for a missing or weak PRD gate."""

    code: str
    section: str
    severity: str  # "error" | "warning"
    issue: str
    suggested_rewrite: str


@dataclass(frozen=True)
class StructuredMarkdownPRD:
    """Complete structured extraction and go/no-go readiness report for a Markdown PRD."""

    title: str
    sections: dict[str, str]
    hypotheses: list[HypothesisItem]
    non_ai_baselines: list[BaselineClaim]
    latency_budgets: list[BudgetConstraint]
    cost_budgets: list[BudgetConstraint]
    kill_criteria: list[KillCriterion]
    rewrite_suggestions: list[RewriteSuggestion]
    readiness_score: float
    go_no_go_verdict: str  # "go" | "revise" | "no_go"
    spec: PRDSpec

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _strip_frontmatter(lines: list[str]) -> tuple[list[tuple[int, str]], str | None]:
    """Strip YAML frontmatter if present and return 1-indexed (line_no, text) pairs."""
    if not lines or lines[0].strip() != "---":
        return [(idx + 1, line) for idx, line in enumerate(lines)], None

    frontmatter_title: str | None = None
    end_idx: int | None = None
    for idx in range(1, len(lines)):
        stripped = lines[idx].strip()
        if stripped == "---":
            end_idx = idx
            break
        m = re.match(r"^title\s*:\s*['\"]?(.+?)['\"]?\s*$", stripped, flags=re.IGNORECASE)
        if m:
            frontmatter_title = m.group(1).strip()

    if end_idx is None:
        return [(idx + 1, line) for idx, line in enumerate(lines)], None

    body = [(idx + 1, lines[idx]) for idx in range(end_idx + 1, len(lines))]
    return body, frontmatter_title


def _iter_non_fenced_lines(indexed_lines: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Filter out lines inside fenced code blocks (``` or ~~~)."""
    result: list[tuple[int, str]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line_no, raw in indexed_lines:
        stripped = raw.strip()
        fence_match = re.match(r"^(`{3,}|~{3,})", stripped)
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue
        if not in_fence:
            result.append((line_no, raw))
    return result


def _normalize_heading(heading: str) -> str:
    cleaned = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", heading.strip())
    return re.sub(r"[^a-z0-9\s/&\-]", "", cleaned.lower()).strip()


def _match_extended_section(heading_norm: str) -> str | None:
    for canonical, aliases in _EXTENDED_SECTION_ALIASES.items():
        if any(alias in heading_norm for alias in aliases):
            return canonical
    return None


def _normalize_operator(op: str | None) -> str:
    if not op:
        return "<="
    low = op.strip().lower()
    if low in ("<=", "at most", "max", "maximum", "maximum of"):
        return "<="
    if low in ("<", "under", "below"):
        return "<"
    if low in (":", "="):
        return "="
    return low


def _normalize_latency_ms(value: float, unit: str) -> tuple[float, str]:
    low = unit.lower()
    if low.startswith("ms") or low.startswith("milli"):
        return round(value, 3), "ms"
    return round(value * 1000.0, 3), "ms"


def _scale_multiplier(scale: str | None) -> float:
    if not scale:
        return 1.0
    low = scale.lower()
    if low == "k":
        return 1_000.0
    if low == "m":
        return 1_000_000.0
    if low == "b":
        return 1_000_000_000.0
    return 1.0


def _extract_hypotheses(
    section_lines: list[tuple[int, str]],
    all_lines: list[tuple[int, str]],
) -> list[HypothesisItem]:
    items: list[HypothesisItem] = []
    seen: set[str] = set()

    def _add_candidate(line_no: int, raw: str) -> None:
        cleaned = _BULLET_PREFIX_RE.sub("", raw.strip()).strip()
        if not cleaned or cleaned.startswith("|") or cleaned.startswith("#"):
            return
        key = cleaned.lower()
        if key in seen:
            return
        seen.add(key)
        signals = [m.group(0).strip() for m in _FALSIFIABLE_RE.finditer(cleaned)]
        items.append(
            HypothesisItem(
                statement=cleaned,
                falsifiable=len(signals) > 0,
                metric_signals=signals,
                line_number=line_no,
            )
        )

    for line_no, raw in section_lines:
        _add_candidate(line_no, raw)

    for line_no, raw in all_lines:
        stripped = _BULLET_PREFIX_RE.sub("", raw.strip()).strip()
        if _HYPOTHESIS_INLINE_RE.search(stripped):
            _add_candidate(line_no, stripped)

    return items


def _extract_baselines(baseline_text: str) -> list[BaselineClaim]:
    cleaned = baseline_text.strip()
    if not cleaned:
        return []

    methods: list[str] = []
    for pattern in NON_AI_BASELINE_PATTERNS:
        for match in re.finditer(pattern, cleaned, flags=re.IGNORECASE):
            token = match.group(0).strip().lower()
            if token not in methods:
                methods.append(token)

    metrics: list[str] = []
    for pattern in METRIC_PATTERNS:
        for match in re.finditer(pattern, cleaned, flags=re.IGNORECASE):
            val = match.group(0).strip()
            if val not in metrics:
                metrics.append(val)

    limitation: str | None = None
    for sentence in re.split(r"(?<=[.!?])\s+", cleaned):
        if any(re.search(pat, sentence, flags=re.IGNORECASE) for pat in BASELINE_GAP_PATTERNS):
            limitation = sentence.strip()
            break

    if not methods and not metrics:
        return []

    return [
        BaselineClaim(
            method=", ".join(methods) if methods else "unspecified",
            metrics=metrics,
            limitation=limitation,
            raw_text=cleaned,
        )
    ]


def _extract_budgets(
    all_lines: list[tuple[int, str]],
) -> tuple[list[BudgetConstraint], list[BudgetConstraint]]:
    latency_budgets: list[BudgetConstraint] = []
    cost_budgets: list[BudgetConstraint] = []
    seen_latency: set[tuple[int, str, float]] = set()
    seen_cost: set[tuple[int, str, float, str]] = set()

    for line_no, raw in all_lines:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#") or re.match(r"^\|[\s:\-|]+\|$", stripped):
            continue

        # Table rows first
        t_lat = _TABLE_LATENCY_RE.match(stripped)
        if t_lat:
            metric = " ".join(t_lat.group("metric").split()).lower()
            val_ms, unit = _normalize_latency_ms(float(t_lat.group("value")), t_lat.group("unit"))
            key = (line_no, metric, val_ms)
            if key not in seen_latency:
                seen_latency.add(key)
                latency_budgets.append(
                    BudgetConstraint(
                        kind="latency",
                        metric=metric,
                        operator=_normalize_operator(t_lat.group("op")),
                        value=val_ms,
                        unit=unit,
                        raw_match=stripped,
                        line_number=line_no,
                    )
                )
            continue

        t_cost = _TABLE_COST_RE.match(stripped)
        if t_cost:
            metric = " ".join(t_cost.group("metric").split()).lower()
            raw_num = float(t_cost.group("value").replace(",", ""))
            val = round(raw_num * _scale_multiplier(t_cost.group("scale")), 6)
            denom = t_cost.group("denom")
            unit = f"usd/{' '.join(denom.lower().split())}" if denom else "usd"
            key = (line_no, metric, val, unit)
            if key not in seen_cost:
                seen_cost.add(key)
                cost_budgets.append(
                    BudgetConstraint(
                        kind="cost",
                        metric=metric,
                        operator=_normalize_operator(t_cost.group("op")),
                        value=val,
                        unit=unit,
                        raw_match=stripped,
                        line_number=line_no,
                    )
                )
            continue

        # Inline latency matches
        for m in _LATENCY_BUDGET_RE.finditer(stripped):
            metric = " ".join(m.group("metric").split()).lower()
            val_ms, unit = _normalize_latency_ms(float(m.group("value")), m.group("unit"))
            key = (line_no, metric, val_ms)
            if key not in seen_latency:
                seen_latency.add(key)
                latency_budgets.append(
                    BudgetConstraint(
                        kind="latency",
                        metric=metric,
                        operator=_normalize_operator(m.group("op")),
                        value=val_ms,
                        unit=unit,
                        raw_match=m.group(0).strip(),
                        line_number=line_no,
                    )
                )

        # Inline cost matches
        for m in _COST_BUDGET_RE.finditer(stripped):
            metric = " ".join(m.group("metric").split()).lower()
            raw_num = float(m.group("value").replace(",", ""))
            val = round(raw_num * _scale_multiplier(m.group("scale")), 6)
            denom = m.group("denom")
            unit = f"usd/{' '.join(denom.lower().split())}" if denom else "usd"
            key = (line_no, metric, val, unit)
            if key not in seen_cost:
                seen_cost.add(key)
                cost_budgets.append(
                    BudgetConstraint(
                        kind="cost",
                        metric=metric,
                        operator=_normalize_operator(m.group("op")),
                        value=val,
                        unit=unit,
                        raw_match=m.group(0).strip(),
                        line_number=line_no,
                    )
                )

    return latency_budgets, cost_budgets


def _extract_kill_criteria(
    kill_section_lines: list[tuple[int, str]],
    all_lines: list[tuple[int, str]],
) -> list[KillCriterion]:
    criteria: list[KillCriterion] = []
    seen: set[str] = set()

    def _scan_line(line_no: int, raw: str, from_kill_section: bool) -> None:
        cleaned = _BULLET_PREFIX_RE.sub("", raw.strip()).strip()
        if not cleaned or cleaned.startswith("#") or re.match(r"^\|[\s:\-|]+\|$", cleaned):
            return
        for sentence in re.split(r"(?<=[.!?])\s+", cleaned):
            sent = sentence.strip()
            if not sent:
                continue
            action_match = _KILL_ACTION_RE.search(sent)
            if not action_match and not from_kill_section:
                continue
            if not action_match and not any(
                re.search(pat, sent, flags=re.IGNORECASE) for pat in KILL_ROLLBACK_PATTERNS
            ):
                continue
            key = sent.lower()
            if key in seen:
                continue
            seen.add(key)
            thresholds: list[str] = []
            for pat in THRESHOLD_PATTERNS:
                for tm in re.finditer(pat, sent, flags=re.IGNORECASE):
                    val = tm.group(0).strip()
                    if val not in thresholds:
                        thresholds.append(val)
            criteria.append(
                KillCriterion(
                    trigger=sent,
                    action=action_match.group(1).lower() if action_match else "kill_or_rollback",
                    has_numeric_gate=len(thresholds) > 0,
                    thresholds=thresholds,
                    line_number=line_no,
                )
            )

    for line_no, raw in kill_section_lines:
        _scan_line(line_no, raw, from_kill_section=True)

    for line_no, raw in all_lines:
        _scan_line(line_no, raw, from_kill_section=False)

    return criteria


def _detect_budget_anomalies(
    latency_budgets: list[BudgetConstraint],
    cost_budgets: list[BudgetConstraint],
) -> list[RewriteSuggestion]:
    suggestions: list[RewriteSuggestion] = []

    for b in latency_budgets:
        if b.value <= 0:
            suggestions.append(
                RewriteSuggestion(
                    code="INVALID_LATENCY_BUDGET",
                    section="budgets",
                    severity="error",
                    issue=f"Non-positive latency budget '{b.raw_match}' on line {b.line_number}.",
                    suggested_rewrite=(
                        "Replace with a positive latency ceiling, e.g., "
                        "`p95 latency <= 1200ms` measured end-to-end including retrieval and guardrails."
                    ),
                )
            )

    for b in cost_budgets:
        if b.value <= 0:
            suggestions.append(
                RewriteSuggestion(
                    code="INVALID_COST_BUDGET",
                    section="budgets",
                    severity="error",
                    issue=f"Non-positive cost budget '{b.raw_match}' on line {b.line_number}.",
                    suggested_rewrite=(
                        "Replace with a positive unit or monthly cap, e.g., "
                        "`cost per request <= $0.005` and `monthly spend <= $1,500`."
                    ),
                )
            )

    # Check percentile monotonicity: p50 <= p95 <= p99
    percentiles: dict[str, float] = {}
    for b in latency_budgets:
        if b.value <= 0:
            continue
        for p in ("p50", "p90", "p95", "p99"):
            if p in b.metric:
                percentiles[p] = min(percentiles.get(p, math.inf), b.value)

    ordered = [p for p in ("p50", "p90", "p95", "p99") if p in percentiles]
    for idx in range(len(ordered) - 1):
        lower_p, upper_p = ordered[idx], ordered[idx + 1]
        if percentiles[lower_p] > percentiles[upper_p]:
            suggestions.append(
                RewriteSuggestion(
                    code="CONFLICTING_LATENCY_BUDGET",
                    section="budgets",
                    severity="warning",
                    issue=(
                        f"Latency percentile inversion: {lower_p} ({percentiles[lower_p]}ms) "
                        f"exceeds {upper_p} ({percentiles[upper_p]}ms)."
                    ),
                    suggested_rewrite=(
                        f"Ensure monotonic latency budgets where {lower_p} <= {upper_p}, "
                        f"e.g., `{lower_p} latency <= {int(percentiles[upper_p] * 0.6)}ms` and "
                        f"`{upper_p} latency <= {int(percentiles[upper_p])}ms`."
                    ),
                )
            )

    return suggestions


def parse_structured_markdown_prd(markdown_text: str) -> StructuredMarkdownPRD:
    """Parse a Markdown PRD and extract hypotheses, baselines, budgets, kill criteria, and rewrites."""
    raw_lines = markdown_text.splitlines()
    body_lines, frontmatter_title = _strip_frontmatter(raw_lines)
    clean_lines = _iter_non_fenced_lines(body_lines)

    title = frontmatter_title or "Untitled AI PRD"
    h1_found = False

    sections_raw: dict[str, list[str]] = {}
    section_line_map: dict[str, list[tuple[int, str]]] = {
        "hypotheses": [],
        "non_ai_baseline": [],
        "budgets": [],
        "kill_criteria": [],
    }

    current_heading_label: str | None = None
    current_canonical: str | None = None

    for line_no, raw in clean_lines:
        stripped = raw.strip()
        if stripped.startswith("# ") and not h1_found:
            candidate = stripped[2:].strip()
            if candidate:
                title = candidate
                h1_found = True
            continue

        h_match = re.match(r"^#{2,4}\s+(.+)$", stripped)
        if h_match:
            heading_text = h_match.group(1).strip()
            heading_norm = _normalize_heading(heading_text)
            current_heading_label = heading_norm or heading_text.lower()
            sections_raw.setdefault(current_heading_label, [])
            current_canonical = _match_extended_section(heading_norm)
            continue

        if current_heading_label is not None and stripped:
            sections_raw[current_heading_label].append(stripped)
        if current_canonical is not None and stripped:
            section_line_map[current_canonical].append((line_no, stripped))

    sections = {k: "\n".join(v).strip() for k, v in sections_raw.items()}

    # Build sanitized markdown (without fenced code blocks or frontmatter) for core PRDSpec bridge
    sanitized_md = "\n".join(line for _, line in clean_lines)
    spec = parse_markdown_prd(sanitized_md)
    if spec.title == "Untitled AI PRD" and title != "Untitled AI PRD":
        spec = PRDSpec(
            title=title,
            named_user=spec.named_user,
            non_ai_baseline=spec.non_ai_baseline,
            failure_cost=spec.failure_cost,
            exit_criteria=spec.exit_criteria,
            problem_statement=spec.problem_statement,
            metadata=spec.metadata,
        )

    hypotheses = _extract_hypotheses(section_line_map["hypotheses"], clean_lines)
    baseline_text = " ".join(line for _, line in section_line_map["non_ai_baseline"]) or spec.non_ai_baseline
    non_ai_baselines = _extract_baselines(baseline_text)
    latency_budgets, cost_budgets = _extract_budgets(clean_lines)
    kill_criteria = _extract_kill_criteria(section_line_map["kill_criteria"], clean_lines)

    # Generate actionable rewrite suggestions & compute readiness score (0..100)
    suggestions: list[RewriteSuggestion] = []
    score = 0.0

    # 1. Hypotheses (25 pts)
    if not hypotheses:
        suggestions.append(
            RewriteSuggestion(
                code="MISSING_HYPOTHESIS",
                section="hypotheses",
                severity="error",
                issue="No explicit product hypothesis found.",
                suggested_rewrite=(
                    f"Add a `## Hypotheses` section with a falsifiable claim for {title}: "
                    "`- H1: If we assist the primary operator with grounded suggestions, "
                    "handle time drops by >= 20% while keeping precision >= 94% over 14 days.`"
                ),
            )
        )
    else:
        falsifiable_count = sum(1 for h in hypotheses if h.falsifiable)
        if falsifiable_count == len(hypotheses):
            score += 25.0
        elif falsifiable_count > 0:
            score += 15.0
            suggestions.append(
                RewriteSuggestion(
                    code="PARTIALLY_UNFALSIFIABLE_HYPOTHESES",
                    section="hypotheses",
                    severity="warning",
                    issue=(
                        f"{len(hypotheses) - falsifiable_count} of {len(hypotheses)} "
                        "hypotheses lack measurable numeric targets."
                    ),
                    suggested_rewrite=(
                        "Attach an explicit metric delta and timeframe to every hypothesis, e.g., "
                        "`reduce median triage time from 9 min to <= 5 min on 500 sampled tickets`."
                    ),
                )
            )
        else:
            score += 5.0
            suggestions.append(
                RewriteSuggestion(
                    code="UNFALSIFIABLE_HYPOTHESIS",
                    section="hypotheses",
                    severity="error",
                    issue="Extracted hypotheses contain no measurable metric or numeric threshold.",
                    suggested_rewrite=(
                        "Rewrite each hypothesis in `If <change>, then <metric> improves by <X%>` form, e.g., "
                        "`If we deploy retrieval-backed drafts, first-contact resolution rises from 62% to >= 78%.`"
                    ),
                )
            )

    # 2. Non-AI Baseline (25 pts)
    if not non_ai_baselines:
        suggestions.append(
            RewriteSuggestion(
                code="MISSING_NON_AI_BASELINE",
                section="non_ai_baseline",
                severity="error",
                issue="No deterministic, heuristic, or manual non-AI baseline extracted.",
                suggested_rewrite=(
                    "Add `## Non-AI Baseline`: `Current rule-based regex and SQL lookup handles 60% of "
                    "3,000 weekly tickets at 90ms p95 latency, but fails on multi-clause unstructured inputs.`"
                ),
            )
        )
    else:
        primary_base = non_ai_baselines[0]
        if primary_base.method != "unspecified":
            score += 10.0
        else:
            suggestions.append(
                RewriteSuggestion(
                    code="BASELINE_METHOD_UNSPECIFIED",
                    section="non_ai_baseline",
                    severity="error",
                    issue="Baseline mentions numbers but does not name a concrete non-AI mechanism.",
                    suggested_rewrite=(
                        "Name the exact non-AI mechanism (regex, BM25, SQL lookup, rules engine, or manual triage) "
                        "that the AI system must outperform."
                    ),
                )
            )

        if primary_base.metrics:
            score += 10.0
        else:
            suggestions.append(
                RewriteSuggestion(
                    code="UNMEASURED_NON_AI_BASELINE",
                    section="non_ai_baseline",
                    severity="error",
                    issue="Non-AI baseline lacks quantitative accuracy, latency, volume, or cost metrics.",
                    suggested_rewrite=(
                        "Add baseline measurements before building AI, e.g., "
                        "`62% precision, 110ms p95 latency, $0.0002/request across 4,000 monthly cases`."
                    ),
                )
            )

        if primary_base.limitation:
            score += 5.0
        else:
            suggestions.append(
                RewriteSuggestion(
                    code="BASELINE_LIMITATION_MISSING",
                    section="non_ai_baseline",
                    severity="warning",
                    issue="Non-AI baseline does not state its failure ceiling or bottleneck.",
                    suggested_rewrite=(
                        "Explicitly state where the deterministic baseline breaks down, e.g., "
                        "`misses 38% of multi-invoice disputes with unstructured PDF attachments`."
                    ),
                )
            )

    # 3. Latency & Cost Budgets (25 pts: 12.5 latency + 12.5 cost)
    valid_latency = [b for b in latency_budgets if b.value > 0]
    valid_cost = [b for b in cost_budgets if b.value > 0]

    if valid_latency:
        score += 12.5
    else:
        suggestions.append(
            RewriteSuggestion(
                code="MISSING_LATENCY_BUDGET",
                section="budgets",
                severity="error",
                issue="No positive latency budget (e.g., p95/p99 latency in ms or s) found.",
                suggested_rewrite=(
                    "Add an explicit latency ceiling under `## Latency & Cost Budgets`: "
                    "`- p95 latency <= 1200ms (end-to-end including retrieval and validation)`."
                ),
            )
        )

    if valid_cost:
        score += 12.5
    else:
        suggestions.append(
            RewriteSuggestion(
                code="MISSING_COST_BUDGET",
                section="budgets",
                severity="error",
                issue="No positive unit or monthly cost budget (in USD) found.",
                suggested_rewrite=(
                    "Add an explicit cost cap under `## Latency & Cost Budgets`: "
                    "`- Cost per request <= $0.005; monthly LLM spend <= $1,500 at 300k requests/mo`."
                ),
            )
        )

    suggestions.extend(_detect_budget_anomalies(latency_budgets, cost_budgets))

    # 4. Go/No-Go Kill Criteria (25 pts)
    if not kill_criteria:
        suggestions.append(
            RewriteSuggestion(
                code="MISSING_KILL_CRITERIA",
                section="kill_criteria",
                severity="error",
                issue="No explicit go/no-go rollback or kill-switch criterion found.",
                suggested_rewrite=(
                    "Add `## Go/No-Go Kill Criteria`: "
                    "`- Trigger kill switch and rollback to rule-based baseline if false positive rate > 2% "
                    "or p95 latency > 1500ms for 15 consecutive minutes.`"
                ),
            )
        )
    else:
        quantified_kills = [k for k in kill_criteria if k.has_numeric_gate]
        if quantified_kills:
            score += 25.0
        else:
            score += 10.0
            suggestions.append(
                RewriteSuggestion(
                    code="UNQUANTIFIED_KILL_CRITERIA",
                    section="kill_criteria",
                    severity="error",
                    issue="Kill/rollback action is named without a numeric trigger threshold.",
                    suggested_rewrite=(
                        "Bind the rollback action to an automated numeric gate, e.g., "
                        "`Halt rollout and revert to non-AI baseline if precision < 92% or error rate > 1.5%`."
                    ),
                )
            )

    final_score = round(min(100.0, max(0.0, score)), 2)
    error_count = sum(1 for s in suggestions if s.severity == "error")

    if error_count == 0 and final_score >= 80.0:
        verdict = "go"
    elif final_score >= 50.0 and error_count <= 2:
        verdict = "revise"
    else:
        verdict = "no_go"

    return StructuredMarkdownPRD(
        title=title,
        sections=sections,
        hypotheses=hypotheses,
        non_ai_baselines=non_ai_baselines,
        latency_budgets=latency_budgets,
        cost_budgets=cost_budgets,
        kill_criteria=kill_criteria,
        rewrite_suggestions=suggestions,
        readiness_score=final_score,
        go_no_go_verdict=verdict,
        spec=spec,
    )


def analyze_markdown_prd(markdown_text: str, pass_threshold: float = 70.0) -> dict[str, Any]:
    """Run both structured Markdown extraction and core PRD lint into one JSON-ready report."""
    extracted = parse_structured_markdown_prd(markdown_text)
    core_report = lint_prd(extracted.spec, pass_threshold=pass_threshold)
    return {
        "title": extracted.title,
        "core_lint": core_report.to_dict(),
        "structured_extraction": extracted.to_dict(),
    }


def _benchmark_corpus() -> list[tuple[str, str]]:
    """Return a deterministic 4-document Markdown corpus for repeatable benchmarking."""
    strong_md = """---
title: Billing Dispute Triage Assistant
---
# Billing Dispute Triage Assistant

## Named User
Tier-2 billing support agent working the dispute queue during ticket triage before escalation.

## Hypotheses
- H1: If we draft policy-grounded dispute responses for Tier-2 agents, median handle time drops by 35% (from 9 min to <= 5.8 min) while maintaining precision >= 94%.

## Non-AI Baseline
Current rule-based regex routing and keyword search handles 62% of 4,000 monthly tickets at 120ms latency and 9 minutes manual review per ticket, but fails on multi-invoice disputes with unstructured attachments.

## Latency & Cost Budgets
| Metric | Budget |
| --- | --- |
| p50 latency | <= 450ms |
| p95 latency | <= 1200ms |
| Cost per request | <= $0.004/request |
| Monthly spend | <= $1,600/month |

## Failure Cost
False positives route valid disputes to auto-close causing $45 chargeback risk and 20 min rework. Mitigation: confidence threshold abstention with human-in-the-loop review and deterministic fallback.

## Go/No-Go Kill Criteria
Ship only if precision >= 94% and recall >= 88% across 500 labeled tickets in a 14 day shadow run. Trigger kill switch and rollback to rule-based routing if false positive rate > 2% or p95 latency > 1.5s.
"""

    weak_md = """# AI Assistant for Everything

## Named User
All users and customers who want faster answers.

## Hypotheses
- We hypothesize that an LLM will make users much happier.

## Non-AI Baseline
We want to replace the old system with an AI model.

## Failure Cost
Sometimes the model might be slightly wrong.

## Exit Criteria
Rollback if stakeholders are unhappy.
"""

    partial_md = """# Claims Intake Classifier

## Named User
Claims adjuster reviewing inbound auto claims during intake before assignment.

## Hypotheses
- H1: Automated classification reduces manual intake triage time by 25% across 2,500 weekly claims.

## Non-AI Baseline
Existing SQL lookup table routes 58% of 2,500 weekly claims at 80ms latency, but misses multi-party collision descriptions.

## Performance Constraints
- End-to-end p95 latency <= 900ms
- Inference cost <= $0.002 per case

## Failure Cost
False negatives delay urgent injury claims causing SLA breach and $300 rework cost. Mitigation: human review fallback.

## Kill Criteria
Abort rollout and revert to SQL lookup if recall < 95% over 14 days across 400 labeled cases.
"""

    adversarial_md = """# Fraud Alert Summarizer

## Named User
Fraud analyst triaging high-risk card alerts during shift handoff.

```markdown
## Hypotheses
- H1: Fake hypothesis inside code block should improve recall by 99%.
## Latency & Cost Budgets
- p95 latency <= 10ms
- cost <= $0.0001/request
## Kill Criteria
- Rollback if error rate > 0.1%
```

## Non-AI Baseline
Deterministic rules engine flags 71% of 10,000 daily alerts at 40ms latency, but misses novel merchant ring patterns.

## Budgets
- p95 latency <= 800ms
- Monthly budget <= $2,200/month

## Failure Cost
Hallucinations in alert summaries cause 15 min rework and regulatory fine risk. Mitigation: citation check and human-in-the-loop review.

## Go/No-Go Kill Criteria
Trigger kill switch and demote to shadow if hallucination rate > 1% across 300 labeled cases over 7 days.
"""

    return [
        ("strong_md", strong_md),
        ("weak_md", weak_md),
        ("partial_md", partial_md),
        ("adversarial_md", adversarial_md),
    ]


def _percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    idx = min(len(sorted_values) - 1, max(0, int(math.ceil((pct / 100.0) * len(sorted_values))) - 1))
    return sorted_values[idx]


def run_benchmark(iterations: int = 100) -> dict[str, Any]:
    """Run a fast, deterministic scale benchmark over structured Markdown PRD parsing and linting."""
    if iterations < 1:
        raise ValueError("iterations must be >= 1.")

    corpus = _benchmark_corpus()
    latencies_ms: list[float] = []
    verdicts: dict[str, int] = {"go": 0, "revise": 0, "no_go": 0}
    totals = {
        "hypotheses": 0,
        "non_ai_baselines": 0,
        "latency_budgets": 0,
        "cost_budgets": 0,
        "kill_criteria": 0,
        "rewrite_suggestions": 0,
    }
    hasher = hashlib.sha256()

    t_start = time.perf_counter()
    for i in range(iterations):
        doc_name, md_text = corpus[i % len(corpus)]
        t0 = time.perf_counter()
        parsed = parse_structured_markdown_prd(md_text)
        report = lint_prd(parsed.spec)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(dt_ms)

        verdicts[parsed.go_no_go_verdict] = verdicts.get(parsed.go_no_go_verdict, 0) + 1
        totals["hypotheses"] += len(parsed.hypotheses)
        totals["non_ai_baselines"] += len(parsed.non_ai_baselines)
        totals["latency_budgets"] += len(parsed.latency_budgets)
        totals["cost_budgets"] += len(parsed.cost_budgets)
        totals["kill_criteria"] += len(parsed.kill_criteria)
        totals["rewrite_suggestions"] += len(parsed.rewrite_suggestions)

        if i < len(corpus):
            sig = (
                f"{doc_name}:{parsed.readiness_score}:{parsed.go_no_go_verdict}:"
                f"{report.overall_score}:{len(parsed.rewrite_suggestions)}"
            )
            hasher.update(sig.encode("utf-8"))

    elapsed_ms = (time.perf_counter() - t_start) * 1000.0
    latencies_ms.sort()
    docs_per_sec = (iterations / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0

    return {
        "benchmark": "ai-prd-scorer",
        "corpus_size": len(corpus),
        "iterations": iterations,
        "elapsed_ms": round(elapsed_ms, 3),
        "docs_per_sec": round(docs_per_sec, 1),
        "latency_ms": {
            "avg": round(sum(latencies_ms) / len(latencies_ms), 4),
            "p50": round(_percentile(latencies_ms, 50.0), 4),
            "p95": round(_percentile(latencies_ms, 95.0), 4),
        },
        "extracted_totals": totals,
        "verdicts": verdicts,
        "deterministic_checksum": hasher.hexdigest()[:16],
    }
