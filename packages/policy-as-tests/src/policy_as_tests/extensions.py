"""Production extensions for policy-as-tests.

Provides:
- Composable declarative rule expressions with logical combinators (all/any/not).
- Waiver-expiry tracking with configurable warning windows and audit reports.
- GitHub Actions SARIF 2.1.0 security-tab exporter.
- Deterministic scale/stress benchmark for CLI verification.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any, Mapping, Sequence, Union

from .core import (
    VALID_SEVERITIES,
    Condition,
    ConditionEvaluation,
    GateReport,
    Operator,
    RuleEvaluation,
    Severity,
    Waiver,
    _parse_iso_timestamp,
    evaluate_condition,
)

# ---------------------------------------------------------------------------
# Logical Combinators (all / any / not)
# ---------------------------------------------------------------------------

DEFAULT_MAX_EXPR_DEPTH = 32


@dataclass(frozen=True)
class AllOf:
    """Logical conjunction: passes only when every child expression passes."""

    children: tuple[RuleExpr, ...]

    def __post_init__(self) -> None:
        if not self.children:
            raise ValueError("AllOf combinator requires at least one child expression.")


@dataclass(frozen=True)
class AnyOf:
    """Logical disjunction: passes when at least one child expression passes."""

    children: tuple[RuleExpr, ...]

    def __post_init__(self) -> None:
        if not self.children:
            raise ValueError("AnyOf combinator requires at least one child expression.")


@dataclass(frozen=True)
class NotExpr:
    """Logical negation: passes when its child expression fails."""

    child: RuleExpr


RuleExpr = Union[Condition, AllOf, AnyOf, NotExpr]


@dataclass(frozen=True)
class ExpressionEvaluation:
    """Audit-grade recursive evaluation trace for a declarative RuleExpr."""

    kind: str
    passed: bool
    message: str
    condition_evaluation: ConditionEvaluation | None = None
    children: tuple[ExpressionEvaluation, ...] = ()

    def flatten_conditions(self) -> tuple[ConditionEvaluation, ...]:
        """Collect all leaf ConditionEvaluation results in traversal order."""
        if self.condition_evaluation is not None:
            return (self.condition_evaluation,)
        collected: list[ConditionEvaluation] = []
        for child in self.children:
            collected.extend(child.flatten_conditions())
        return tuple(collected)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "kind": self.kind,
            "passed": self.passed,
            "message": self.message,
        }
        if self.condition_evaluation is not None:
            payload["condition"] = self.condition_evaluation.to_dict()
        if self.children:
            payload["children"] = [child.to_dict() for child in self.children]
        return payload


def parse_expression(
    raw: Mapping[str, Any],
    *,
    max_depth: int = DEFAULT_MAX_EXPR_DEPTH,
    _depth: int = 0,
) -> RuleExpr:
    """Parse a JSON-compatible dict into a validated RuleExpr AST.

    Supported forms:
    - ``{"all": [<expr>, ...]}``
    - ``{"any": [<expr>, ...]}``
    - ``{"not": <expr>}``
    - ``{"field": "...", "operator": "...", "expected": ...}``
    """
    if _depth > max_depth:
        raise ValueError(f"Expression exceeds maximum nesting depth of {max_depth}.")
    if not isinstance(raw, Mapping):
        raise ValueError("Expression node must be a mapping.")

    combinator_keys = [k for k in ("all", "any", "not") if k in raw]
    has_condition_keys = "field" in raw or "operator" in raw

    if combinator_keys and has_condition_keys:
        raise ValueError(
            "Expression node cannot mix logical combinators ('all'/'any'/'not') "
            "with leaf condition keys ('field'/'operator')."
        )
    if len(combinator_keys) > 1:
        raise ValueError(
            f"Expression node must specify only one combinator, got {combinator_keys}."
        )

    if "all" in raw:
        items = raw["all"]
        if not isinstance(items, (list, tuple)) or not items:
            raise ValueError("'all' combinator must be a non-empty list of expressions.")
        return AllOf(
            tuple(parse_expression(item, max_depth=max_depth, _depth=_depth + 1) for item in items)
        )

    if "any" in raw:
        items = raw["any"]
        if not isinstance(items, (list, tuple)) or not items:
            raise ValueError("'any' combinator must be a non-empty list of expressions.")
        return AnyOf(
            tuple(parse_expression(item, max_depth=max_depth, _depth=_depth + 1) for item in items)
        )

    if "not" in raw:
        child_raw = raw["not"]
        if not isinstance(child_raw, Mapping):
            raise ValueError("'not' combinator requires a mapping expression as its operand.")
        return NotExpr(parse_expression(child_raw, max_depth=max_depth, _depth=_depth + 1))

    if "field" in raw and "operator" in raw:
        return Condition(
            field=raw["field"],
            operator=raw["operator"],
            expected=raw.get("expected"),
            description=raw.get("description", ""),
        )

    raise ValueError(
        "Expression node must be either a combinator ('all', 'any', 'not') "
        "or a leaf condition with 'field' and 'operator'."
    )


def evaluate_expression(
    payload: Mapping[str, Any],
    expr: RuleExpr,
    *,
    max_depth: int = DEFAULT_MAX_EXPR_DEPTH,
    _depth: int = 0,
) -> ExpressionEvaluation:
    """Recursively evaluate a RuleExpr against a payload with full audit trace."""
    if _depth > max_depth:
        raise ValueError(f"Expression exceeds maximum nesting depth of {max_depth}.")

    if isinstance(expr, Condition):
        cond_eval = evaluate_condition(payload, expr)
        return ExpressionEvaluation(
            kind="condition",
            passed=cond_eval.passed,
            message=cond_eval.message,
            condition_evaluation=cond_eval,
        )

    if isinstance(expr, AllOf):
        child_evals = tuple(
            evaluate_expression(payload, child, max_depth=max_depth, _depth=_depth + 1)
            for child in expr.children
        )
        passed_count = sum(1 for item in child_evals if item.passed)
        passed = passed_count == len(child_evals)
        return ExpressionEvaluation(
            kind="all",
            passed=passed,
            message=f"all({passed_count}/{len(child_evals)} passed) -> {passed}.",
            children=child_evals,
        )

    if isinstance(expr, AnyOf):
        child_evals = tuple(
            evaluate_expression(payload, child, max_depth=max_depth, _depth=_depth + 1)
            for child in expr.children
        )
        passed_count = sum(1 for item in child_evals if item.passed)
        passed = passed_count > 0
        return ExpressionEvaluation(
            kind="any",
            passed=passed,
            message=f"any({passed_count}/{len(child_evals)} passed) -> {passed}.",
            children=child_evals,
        )

    if isinstance(expr, NotExpr):
        child_eval = evaluate_expression(
            payload, expr.child, max_depth=max_depth, _depth=_depth + 1
        )
        passed = not child_eval.passed
        return ExpressionEvaluation(
            kind="not",
            passed=passed,
            message=f"not({child_eval.passed}) -> {passed}.",
            children=(child_eval,),
        )

    raise TypeError(f"Unsupported expression node type: {type(expr).__name__}")


@dataclass(frozen=True)
class DeclarativeRule:
    """Governance rule powered by an arbitrary all/any/not RuleExpr tree."""

    rule_id: str
    title: str
    control_ref: str
    severity: str
    expression: RuleExpr
    remediation: str = ""
    tags: tuple[str, ...] = ()
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.rule_id or not self.rule_id.strip():
            raise ValueError("DeclarativeRule rule_id must be a non-empty string.")
        if not self.title or not self.title.strip():
            raise ValueError(f"DeclarativeRule {self.rule_id!r} title must be non-empty.")
        if self.severity not in VALID_SEVERITIES:
            raise ValueError(
                f"DeclarativeRule {self.rule_id!r} has invalid severity {self.severity!r}. "
                f"Expected one of {sorted(VALID_SEVERITIES)}."
            )


def load_declarative_rules(raw_rules: Sequence[Mapping[str, Any]]) -> tuple[DeclarativeRule, ...]:
    """Parse a sequence of rule dictionaries containing 'expression' ASTs."""
    rules: list[DeclarativeRule] = []
    for item in raw_rules:
        if "expression" not in item:
            raise ValueError(
                f"Declarative rule {item.get('rule_id')!r} must include an 'expression' mapping."
            )
        expr = parse_expression(item["expression"])
        rules.append(
            DeclarativeRule(
                rule_id=item["rule_id"],
                title=item["title"],
                control_ref=item.get("control_ref", "UNMAPPED"),
                severity=item["severity"],
                expression=expr,
                remediation=item.get("remediation", ""),
                tags=tuple(item.get("tags", ())),
                enabled=bool(item.get("enabled", True)),
            )
        )
    return tuple(rules)


class DeclarativePolicyEvaluator:
    """Evaluates DeclarativeRules (all/any/not trees) and emits standard GateReports."""

    def __init__(
        self,
        suite_id: str,
        version: str,
        rules: Sequence[DeclarativeRule],
        *,
        fail_on_severities: Sequence[str] = (Severity.BLOCKER.value, Severity.HIGH.value),
        max_depth: int = DEFAULT_MAX_EXPR_DEPTH,
    ) -> None:
        if not suite_id or not suite_id.strip():
            raise ValueError("suite_id must be a non-empty string.")
        if not version or not version.strip():
            raise ValueError("version must be a non-empty string.")
        seen: set[str] = set()
        for rule in rules:
            if rule.rule_id in seen:
                raise ValueError(f"Duplicate rule_id {rule.rule_id!r} in suite {suite_id!r}.")
            seen.add(rule.rule_id)
        for sev in fail_on_severities:
            if sev not in VALID_SEVERITIES:
                raise ValueError(f"Invalid severity {sev!r} in fail_on_severities.")
        self.suite_id = suite_id
        self.version = version
        self.rules = tuple(rules)
        self.fail_on_severities = tuple(fail_on_severities)
        self.max_depth = max_depth

    def evaluate(
        self,
        payload: Mapping[str, Any],
        *,
        release_id: str = "unassigned",
        waivers: Sequence[Waiver] = (),
        evaluated_at: str | None = None,
    ) -> GateReport:
        """Evaluate all declarative rules and return a deterministic GateReport."""
        timestamp = evaluated_at or "1970-01-01T00:00:00Z"
        _parse_iso_timestamp(timestamp)

        tracker = WaiverExpiryTracker(waivers)
        waiver_report = tracker.audit(timestamp, release_id=release_id)
        active_waiver_by_rule: dict[str, Waiver] = {}
        for waiver in tracker.active_waivers(timestamp, release_id=release_id):
            active_waiver_by_rule.setdefault(waiver.rule_id, waiver)
        expired_waiver_ids = [
            entry.waiver_id for entry in waiver_report.entries if entry.status == "expired"
        ]

        fail_severities = set(self.fail_on_severities)
        evaluations: list[RuleEvaluation] = []
        used_waivers: list[str] = []
        severity_breakdown: dict[str, dict[str, int]] = {
            sev.value: {"pass": 0, "fail": 0, "waived": 0, "skipped": 0}
            for sev in Severity
        }
        summary = {
            "total": len(self.rules),
            "passed": 0,
            "failed": 0,
            "waived": 0,
            "skipped": 0,
            "blocking_failures": 0,
        }

        for rule in self.rules:
            if not rule.enabled:
                evaluations.append(
                    RuleEvaluation(
                        rule_id=rule.rule_id,
                        title=rule.title,
                        control_ref=rule.control_ref,
                        severity=rule.severity,
                        status="skipped",
                        blocking=False,
                        condition_results=(),
                        remediation=rule.remediation,
                    )
                )
                summary["skipped"] += 1
                severity_breakdown[rule.severity]["skipped"] += 1
                continue

            expr_eval = evaluate_expression(payload, rule.expression, max_depth=self.max_depth)
            cond_results = expr_eval.flatten_conditions()

            if expr_eval.passed:
                status = "pass"
                blocking = False
                waiver_id = None
                summary["passed"] += 1
            elif rule.rule_id in active_waiver_by_rule:
                status = "waived"
                blocking = False
                waiver_id = active_waiver_by_rule[rule.rule_id].waiver_id
                used_waivers.append(waiver_id)
                summary["waived"] += 1
            else:
                status = "fail"
                blocking = rule.severity in fail_severities
                waiver_id = None
                summary["failed"] += 1
                if blocking:
                    summary["blocking_failures"] += 1

            severity_breakdown[rule.severity][status] += 1
            evaluations.append(
                RuleEvaluation(
                    rule_id=rule.rule_id,
                    title=rule.title,
                    control_ref=rule.control_ref,
                    severity=rule.severity,
                    status=status,
                    blocking=blocking,
                    condition_results=cond_results,
                    waiver_id=waiver_id,
                    remediation=rule.remediation,
                )
            )

        gate_passed = summary["blocking_failures"] == 0
        return GateReport(
            suite_id=self.suite_id,
            suite_version=self.version,
            release_id=release_id,
            evaluated_at=timestamp,
            passed=gate_passed,
            exit_code=0 if gate_passed else 1,
            summary=summary,
            severity_breakdown=severity_breakdown,
            results=tuple(evaluations),
            active_waivers=tuple(used_waivers),
            expired_waivers=tuple(expired_waiver_ids),
        )


# ---------------------------------------------------------------------------
# Waiver-Expiry Tracking
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class WaiverAuditEntry:
    """Time-resolved audit record for a single policy waiver."""

    waiver_id: str
    rule_id: str
    approver: str
    reason: str
    expires_at: str
    scope_release_id: str | None
    status: str  # "active" | "expiring_soon" | "expired" | "scope_mismatch"
    seconds_remaining: float
    days_remaining: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "waiver_id": self.waiver_id,
            "rule_id": self.rule_id,
            "approver": self.approver,
            "reason": self.reason,
            "expires_at": self.expires_at,
            "scope_release_id": self.scope_release_id,
            "status": self.status,
            "seconds_remaining": self.seconds_remaining,
            "days_remaining": self.days_remaining,
        }


@dataclass(frozen=True)
class WaiverExpiryReport:
    """Aggregated waiver-expiry audit report for governance monitoring."""

    evaluated_at: str
    release_id: str | None
    warning_window_days: float
    total: int
    active_count: int
    expiring_soon_count: int
    expired_count: int
    scope_mismatch_count: int
    entries: tuple[WaiverAuditEntry, ...]

    @property
    def has_expired(self) -> bool:
        return self.expired_count > 0

    @property
    def has_expiring_soon(self) -> bool:
        return self.expiring_soon_count > 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "evaluated_at": self.evaluated_at,
            "release_id": self.release_id,
            "warning_window_days": self.warning_window_days,
            "total": self.total,
            "active_count": self.active_count,
            "expiring_soon_count": self.expiring_soon_count,
            "expired_count": self.expired_count,
            "scope_mismatch_count": self.scope_mismatch_count,
            "has_expired": self.has_expired,
            "has_expiring_soon": self.has_expiring_soon,
            "entries": [entry.to_dict() for entry in self.entries],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)


class WaiverExpiryTracker:
    """Tracks waiver lifecycles, upcoming expirations, and scope mismatches."""

    def __init__(
        self,
        waivers: Sequence[Waiver] = (),
        *,
        warning_window_days: float = 14.0,
    ) -> None:
        if warning_window_days < 0:
            raise ValueError("warning_window_days must be non-negative.")
        seen: set[str] = set()
        for waiver in waivers:
            if waiver.waiver_id in seen:
                raise ValueError(f"Duplicate waiver_id {waiver.waiver_id!r}.")
            seen.add(waiver.waiver_id)
        self.waivers = tuple(waivers)
        self.warning_window_days = float(warning_window_days)

    def audit(
        self,
        evaluated_at: str,
        *,
        release_id: str | None = None,
    ) -> WaiverExpiryReport:
        """Classify every waiver at evaluated_at sorted by urgency."""
        eval_dt = _parse_iso_timestamp(evaluated_at)
        window_seconds = self.warning_window_days * 86400.0

        entries: list[WaiverAuditEntry] = []
        counts = {
            "active": 0,
            "expiring_soon": 0,
            "expired": 0,
            "scope_mismatch": 0,
        }

        for waiver in self.waivers:
            exp_dt = _parse_iso_timestamp(waiver.expires_at)
            seconds_remaining = (exp_dt - eval_dt).total_seconds()
            days_remaining = round(seconds_remaining / 86400.0, 2)

            if waiver.scope_release_id is not None and release_id is not None and waiver.scope_release_id != release_id:
                status = "scope_mismatch"
            elif waiver.scope_release_id is not None and release_id is None:
                status = "scope_mismatch"
            elif seconds_remaining < 0:
                status = "expired"
            elif seconds_remaining <= window_seconds:
                status = "expiring_soon"
            else:
                status = "active"

            counts[status] += 1
            entries.append(
                WaiverAuditEntry(
                    waiver_id=waiver.waiver_id,
                    rule_id=waiver.rule_id,
                    approver=waiver.approver,
                    reason=waiver.reason,
                    expires_at=waiver.expires_at,
                    scope_release_id=waiver.scope_release_id,
                    status=status,
                    seconds_remaining=seconds_remaining,
                    days_remaining=days_remaining,
                )
            )

        entries.sort(key=lambda e: (e.seconds_remaining, e.waiver_id))
        return WaiverExpiryReport(
            evaluated_at=evaluated_at,
            release_id=release_id,
            warning_window_days=self.warning_window_days,
            total=len(entries),
            active_count=counts["active"],
            expiring_soon_count=counts["expiring_soon"],
            expired_count=counts["expired"],
            scope_mismatch_count=counts["scope_mismatch"],
            entries=tuple(entries),
        )

    def expiring_within(
        self,
        evaluated_at: str,
        days: float,
        *,
        release_id: str | None = None,
    ) -> tuple[WaiverAuditEntry, ...]:
        """Return non-expired in-scope waivers expiring within ``days``."""
        if days < 0:
            raise ValueError("days must be non-negative.")
        report = WaiverExpiryTracker(self.waivers, warning_window_days=days).audit(
            evaluated_at, release_id=release_id
        )
        return tuple(entry for entry in report.entries if entry.status == "expiring_soon")

    def active_waivers(
        self,
        evaluated_at: str,
        *,
        release_id: str | None = None,
    ) -> tuple[Waiver, ...]:
        """Return all in-scope, non-expired waivers (both active and expiring_soon)."""
        report = self.audit(evaluated_at, release_id=release_id)
        active_ids = {
            entry.waiver_id
            for entry in report.entries
            if entry.status in {"active", "expiring_soon"}
        }
        return tuple(w for w in self.waivers if w.waiver_id in active_ids)

    def expired_waivers(
        self,
        evaluated_at: str,
        *,
        release_id: str | None = None,
    ) -> tuple[Waiver, ...]:
        """Return all in-scope expired waivers."""
        report = self.audit(evaluated_at, release_id=release_id)
        expired_ids = {
            entry.waiver_id for entry in report.entries if entry.status == "expired"
        }
        return tuple(w for w in self.waivers if w.waiver_id in expired_ids)


# ---------------------------------------------------------------------------
# GitHub Actions SARIF 2.1.0 Security-Tab Exporter
# ---------------------------------------------------------------------------

SARIF_SCHEMA_URI = "https://json.schemastore.org/sarif-2.1.0.json"
SARIF_VERSION = "2.1.0"

_SEVERITY_TO_SARIF_LEVEL: dict[str, str] = {
    Severity.BLOCKER.value: "error",
    Severity.HIGH.value: "error",
    Severity.MEDIUM.value: "warning",
    Severity.LOW.value: "note",
}

_SEVERITY_TO_GH_SCORE: dict[str, str] = {
    Severity.BLOCKER.value: "9.5",
    Severity.HIGH.value: "7.5",
    Severity.MEDIUM.value: "5.0",
    Severity.LOW.value: "2.5",
}


def _fingerprint(suite_id: str, rule_id: str, release_id: str) -> str:
    digest = hashlib.sha256(f"{suite_id}:{rule_id}:{release_id}".encode("utf-8")).hexdigest()
    return digest[:32]


def export_sarif(
    report: GateReport,
    *,
    tool_name: str = "policy-as-tests",
    tool_version: str = "0.1.0",
    artifact_uri: str = "release-evidence.json",
    include_passed: bool = False,
    include_waived: bool = True,
) -> dict[str, Any]:
    """Convert a GateReport into a GitHub Actions SARIF 2.1.0 dictionary.

    Produces a schema-compliant SARIF 2.1.0 log ready for upload via
    ``github/codeql-action/upload-sarif`` to populate the GitHub Security tab.
    """
    driver_rules: list[dict[str, Any]] = []
    sarif_results: list[dict[str, Any]] = []

    for rule_eval in report.results:
        level = _SEVERITY_TO_SARIF_LEVEL.get(rule_eval.severity, "warning")
        security_score = _SEVERITY_TO_GH_SCORE.get(rule_eval.severity, "5.0")

        driver_rules.append(
            {
                "id": rule_eval.rule_id,
                "name": rule_eval.rule_id,
                "shortDescription": {"text": rule_eval.title},
                "help": {"text": rule_eval.remediation or rule_eval.title},
                "defaultConfiguration": {"level": level},
                "properties": {
                    "security-severity": security_score,
                    "control_ref": rule_eval.control_ref,
                    "tags": [
                        "governance",
                        "policy-as-tests",
                        rule_eval.control_ref,
                        f"severity:{rule_eval.severity}",
                    ],
                },
            }
        )

        failed_msgs = [c.message for c in rule_eval.condition_results if not c.passed]
        detail_text = "; ".join(failed_msgs) if failed_msgs else rule_eval.title
        if rule_eval.remediation:
            detail_text = f"{detail_text} Remediation: {rule_eval.remediation}"

        base_location = [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": artifact_uri},
                    "region": {"startLine": 1},
                }
            }
        ]
        fp = _fingerprint(report.suite_id, rule_eval.rule_id, report.release_id)

        if rule_eval.status == "fail":
            sarif_results.append(
                {
                    "ruleId": rule_eval.rule_id,
                    "level": level,
                    "kind": "fail",
                    "message": {"text": detail_text},
                    "locations": base_location,
                    "partialFingerprints": {"primaryLocationLineHash": fp},
                    "properties": {
                        "severity": rule_eval.severity,
                        "blocking": rule_eval.blocking,
                        "control_ref": rule_eval.control_ref,
                        "release_id": report.release_id,
                    },
                }
            )
        elif rule_eval.status == "waived" and include_waived:
            sarif_results.append(
                {
                    "ruleId": rule_eval.rule_id,
                    "level": "note",
                    "kind": "fail",
                    "message": {"text": f"[WAIVED:{rule_eval.waiver_id}] {detail_text}"},
                    "locations": base_location,
                    "partialFingerprints": {"primaryLocationLineHash": fp},
                    "suppressions": [
                        {
                            "kind": "external",
                            "status": "accepted",
                            "justification": f"Active waiver {rule_eval.waiver_id}",
                        }
                    ],
                    "properties": {
                        "severity": rule_eval.severity,
                        "blocking": False,
                        "waiver_id": rule_eval.waiver_id,
                        "control_ref": rule_eval.control_ref,
                        "release_id": report.release_id,
                    },
                }
            )
        elif rule_eval.status == "pass" and include_passed:
            sarif_results.append(
                {
                    "ruleId": rule_eval.rule_id,
                    "level": "none",
                    "kind": "pass",
                    "message": {"text": f"[PASS] {rule_eval.title}"},
                    "locations": base_location,
                    "partialFingerprints": {"primaryLocationLineHash": fp},
                    "properties": {
                        "severity": rule_eval.severity,
                        "control_ref": rule_eval.control_ref,
                        "release_id": report.release_id,
                    },
                }
            )

    return {
        "$schema": SARIF_SCHEMA_URI,
        "version": SARIF_VERSION,
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": tool_name,
                        "version": tool_version,
                        "informationUri": "https://github.com/mehtama1234/ai-engineering-portfolio",
                        "rules": driver_rules,
                    }
                },
                "invocations": [
                    {
                        "executionSuccessful": report.passed,
                        "endTimeUtc": report.evaluated_at,
                    }
                ],
                "results": sarif_results,
                "properties": {
                    "suite_id": report.suite_id,
                    "suite_version": report.suite_version,
                    "release_id": report.release_id,
                    "summary": dict(report.summary),
                },
            }
        ],
    }


def export_sarif_json(
    report: GateReport,
    *,
    indent: int = 2,
    tool_name: str = "policy-as-tests",
    tool_version: str = "0.1.0",
    artifact_uri: str = "release-evidence.json",
    include_passed: bool = False,
    include_waived: bool = True,
) -> str:
    """Serialize a GateReport to a formatted SARIF 2.1.0 JSON string."""
    sarif = export_sarif(
        report,
        tool_name=tool_name,
        tool_version=tool_version,
        artifact_uri=artifact_uri,
        include_passed=include_passed,
        include_waived=include_waived,
    )
    return json.dumps(sarif, indent=indent)


# ---------------------------------------------------------------------------
# Deterministic Scale / Stress Benchmark
# ---------------------------------------------------------------------------


def run_benchmark(
    *,
    num_rules: int = 50,
    num_payloads: int = 20,
    num_waivers: int = 25,
) -> dict[str, Any]:
    """Run a fast deterministic benchmark covering combinators, waivers, and SARIF export."""
    if num_rules <= 0 or num_payloads <= 0 or num_waivers < 0:
        raise ValueError("Benchmark counts must be positive (waivers >= 0).")

    severities = (
        Severity.BLOCKER.value,
        Severity.HIGH.value,
        Severity.MEDIUM.value,
        Severity.LOW.value,
    )
    rules: list[DeclarativeRule] = []
    for idx in range(num_rules):
        sev = severities[idx % len(severities)]
        expr: RuleExpr = AllOf(
            (
                Condition(
                    field="security.critical_findings",
                    operator=Operator.EQ.value,
                    expected=0,
                ),
                AnyOf(
                    (
                        Condition(
                            field="fairness.disparity",
                            operator=Operator.LTE.value,
                            expected=0.05 + (idx % 5) * 0.01,
                        ),
                        Condition(
                            field="approvals.override",
                            operator=Operator.EQ.value,
                            expected=True,
                        ),
                    )
                ),
                NotExpr(
                    Condition(
                        field="data.license",
                        operator=Operator.EQ.value,
                        expected="prohibited",
                    )
                ),
            )
        )
        rules.append(
            DeclarativeRule(
                rule_id=f"BENCH-{idx:04d}",
                title=f"Benchmark governance control {idx}",
                control_ref=f"CTRL-{idx % 10}",
                severity=sev,
                expression=expr,
                remediation="Resolve control violation before promotion.",
            )
        )

    evaluator = DeclarativePolicyEvaluator(
        suite_id="bench-governance-suite",
        version="1.0.0",
        rules=rules,
    )

    waivers: list[Waiver] = []
    for w_idx in range(num_waivers):
        if w_idx % 3 == 0:
            exp = "2026-10-01T00:00:00Z"  # expired
        elif w_idx % 3 == 1:
            exp = "2026-12-05T00:00:00Z"  # expiring_soon
        else:
            exp = "2027-06-01T00:00:00Z"  # active
        waivers.append(
            Waiver(
                waiver_id=f"WVR-BENCH-{w_idx:03d}",
                rule_id=f"BENCH-{w_idx:04d}",
                approver="risk-lead@example.org",
                reason="Deterministic benchmark waiver.",
                expires_at=exp,
                scope_release_id="rel-bench-001" if w_idx % 5 != 0 else "rel-other",
            )
        )

    eval_time = "2026-11-28T00:00:00Z"
    payloads = [
        {
            "security": {"critical_findings": 0 if i % 4 != 0 else 1},
            "fairness": {"disparity": 0.03 + (i % 6) * 0.01},
            "approvals": {"override": i % 7 == 0},
            "data": {"license": "apache-2.0" if i % 9 != 0 else "prohibited"},
        }
        for i in range(num_payloads)
    ]

    t0 = time.perf_counter()
    last_report: GateReport | None = None
    for payload in payloads:
        last_report = evaluator.evaluate(
            payload,
            release_id="rel-bench-001",
            waivers=waivers,
            evaluated_at=eval_time,
        )
    t1 = time.perf_counter()

    tracker = WaiverExpiryTracker(waivers, warning_window_days=14.0)
    waiver_report = tracker.audit(eval_time, release_id="rel-bench-001")
    t2 = time.perf_counter()

    assert last_report is not None
    sarif_doc = export_sarif(last_report, include_waived=True)
    sarif_bytes = len(json.dumps(sarif_doc).encode("utf-8"))
    t3 = time.perf_counter()

    eval_ms = round((t1 - t0) * 1000.0, 3)
    waiver_ms = round((t2 - t1) * 1000.0, 3)
    sarif_ms = round((t3 - t2) * 1000.0, 3)
    total_ms = round((t3 - t0) * 1000.0, 3)
    total_rule_evals = num_rules * num_payloads
    throughput = round(total_rule_evals / max(t1 - t0, 1e-9), 1)

    return {
        "benchmark": "policy-as-tests",
        "config": {
            "num_rules": num_rules,
            "num_payloads": num_payloads,
            "num_waivers": num_waivers,
        },
        "metrics": {
            "total_rule_evaluations": total_rule_evals,
            "eval_ms": eval_ms,
            "waiver_audit_ms": waiver_ms,
            "sarif_export_ms": sarif_ms,
            "total_ms": total_ms,
            "rule_evaluations_per_sec": throughput,
            "sarif_bytes": sarif_bytes,
        },
        "receipts": {
            "last_report_passed": last_report.passed,
            "last_report_summary": dict(last_report.summary),
            "waiver_audit": {
                "total": waiver_report.total,
                "active": waiver_report.active_count,
                "expiring_soon": waiver_report.expiring_soon_count,
                "expired": waiver_report.expired_count,
                "scope_mismatch": waiver_report.scope_mismatch_count,
            },
            "sarif_version": sarif_doc["version"],
            "sarif_rules_count": len(sarif_doc["runs"][0]["tool"]["driver"]["rules"]),
            "sarif_results_count": len(sarif_doc["runs"][0]["results"]),
        },
    }
