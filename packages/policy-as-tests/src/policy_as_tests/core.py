"""Core declarative governance rule engine for CI release gates.

Evaluates structured release evidence against versioned compliance policies,
supports scoped time-bounded waivers, and emits deterministic JSON-serializable
gate reports suitable for CI/CD enforcement.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Mapping, Sequence


class Severity(str, Enum):
    """Policy rule severity levels ordered from highest to lowest impact."""

    BLOCKER = "blocker"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


VALID_SEVERITIES = frozenset(item.value for item in Severity)


class Operator(str, Enum):
    """Supported declarative comparison operators."""

    EQ = "eq"
    NE = "ne"
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    IN = "in"
    NOT_IN = "not_in"
    CONTAINS = "contains"
    MATCHES = "matches"
    EXISTS = "exists"
    LENGTH_GTE = "length_gte"
    LENGTH_LTE = "length_lte"


VALID_OPERATORS = frozenset(item.value for item in Operator)
VALID_MATCH_MODES = frozenset({"all", "any"})


def _is_number(value: Any) -> bool:
    """Return True if value is an int or float (excluding bool)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _parse_iso_timestamp(raw: str) -> datetime:
    """Parse an ISO-8601 date or datetime string into a timezone-aware UTC datetime."""
    text = raw.strip()
    if not text:
        raise ValueError("Timestamp string must not be empty.")
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        # Date-only string: treat expiration as end of that UTC calendar day.
        parsed = datetime.fromisoformat(f"{text}T23:59:59+00:00")
    else:
        parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def resolve_field(payload: Mapping[str, Any], path: str) -> tuple[bool, Any]:
    """Resolve a dot-separated field path against a nested mapping/sequence payload.

    Supports dictionary keys and non-negative integer list indices, e.g.
    ``"approvals.0.role"`` or ``"evals.bias.max_disparity"``.
    """
    if not isinstance(path, str) or not path.strip():
        raise ValueError("Field path must be a non-empty string.")

    current: Any = payload
    for segment in path.split("."):
        if isinstance(current, Mapping):
            if segment not in current:
                return False, None
            current = current[segment]
        elif isinstance(current, (list, tuple)):
            if not segment.isdigit():
                return False, None
            idx = int(segment)
            if idx < 0 or idx >= len(current):
                return False, None
            current = current[idx]
        else:
            return False, None
    return True, current


@dataclass(frozen=True)
class Condition:
    """A single declarative assertion over a release evidence payload."""

    field: str
    operator: str
    expected: Any = None
    description: str = ""

    def __post_init__(self) -> None:
        if not self.field or not self.field.strip():
            raise ValueError("Condition field must be a non-empty string.")
        if self.operator not in VALID_OPERATORS:
            raise ValueError(
                f"Unsupported operator {self.operator!r}. "
                f"Expected one of {sorted(VALID_OPERATORS)}."
            )
        if self.operator == Operator.MATCHES.value:
            if not isinstance(self.expected, str):
                raise ValueError("Operator 'matches' requires a regex string as expected.")
            try:
                re.compile(self.expected)
            except re.error as exc:
                raise ValueError(f"Invalid regex pattern {self.expected!r}: {exc}") from exc
        if self.operator in {Operator.IN.value, Operator.NOT_IN.value}:
            if not isinstance(self.expected, (list, tuple, set, frozenset)):
                raise ValueError(
                    f"Operator {self.operator!r} requires a collection as expected."
                )
        if self.operator in {Operator.LENGTH_GTE.value, Operator.LENGTH_LTE.value}:
            if not isinstance(self.expected, int) or isinstance(self.expected, bool) or self.expected < 0:
                raise ValueError(
                    f"Operator {self.operator!r} requires a non-negative integer as expected."
                )


@dataclass(frozen=True)
class Waiver:
    """Time-bounded, approver-attributed exception for a specific policy rule."""

    waiver_id: str
    rule_id: str
    approver: str
    reason: str
    expires_at: str
    scope_release_id: str | None = None

    def __post_init__(self) -> None:
        for attr in ("waiver_id", "rule_id", "approver", "reason", "expires_at"):
            val = getattr(self, attr)
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"Waiver {attr} must be a non-empty string.")
        _parse_iso_timestamp(self.expires_at)


@dataclass(frozen=True)
class PolicyRule:
    """A compliance rule backed by one or more declarative conditions."""

    rule_id: str
    title: str
    control_ref: str
    severity: str
    conditions: tuple[Condition, ...]
    match_mode: str = "all"
    remediation: str = ""
    tags: tuple[str, ...] = ()
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.rule_id or not self.rule_id.strip():
            raise ValueError("PolicyRule rule_id must be a non-empty string.")
        if not self.title or not self.title.strip():
            raise ValueError(f"PolicyRule {self.rule_id!r} title must be non-empty.")
        if self.severity not in VALID_SEVERITIES:
            raise ValueError(
                f"PolicyRule {self.rule_id!r} has invalid severity {self.severity!r}. "
                f"Expected one of {sorted(VALID_SEVERITIES)}."
            )
        if self.match_mode not in VALID_MATCH_MODES:
            raise ValueError(
                f"PolicyRule {self.rule_id!r} has invalid match_mode {self.match_mode!r}. "
                f"Expected one of {sorted(VALID_MATCH_MODES)}."
            )
        if not self.conditions:
            raise ValueError(f"PolicyRule {self.rule_id!r} must define at least one condition.")


@dataclass(frozen=True)
class PolicySuite:
    """A versioned collection of governance rules and release-gate thresholds."""

    suite_id: str
    version: str
    rules: tuple[PolicyRule, ...]
    fail_on_severities: tuple[str, ...] = (Severity.BLOCKER.value, Severity.HIGH.value)
    description: str = ""

    def __post_init__(self) -> None:
        if not self.suite_id or not self.suite_id.strip():
            raise ValueError("PolicySuite suite_id must be a non-empty string.")
        if not self.version or not self.version.strip():
            raise ValueError("PolicySuite version must be a non-empty string.")
        seen: set[str] = set()
        for rule in self.rules:
            if rule.rule_id in seen:
                raise ValueError(f"Duplicate rule_id {rule.rule_id!r} in suite {self.suite_id!r}.")
            seen.add(rule.rule_id)
        for sev in self.fail_on_severities:
            if sev not in VALID_SEVERITIES:
                raise ValueError(
                    f"Invalid severity {sev!r} in fail_on_severities. "
                    f"Expected one of {sorted(VALID_SEVERITIES)}."
                )


@dataclass(frozen=True)
class ConditionEvaluation:
    """Result of evaluating one Condition against a payload."""

    field: str
    operator: str
    expected: Any
    actual: Any
    found: bool
    passed: bool
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "field": self.field,
            "operator": self.operator,
            "expected": self.expected,
            "actual": self.actual,
            "found": self.found,
            "passed": self.passed,
            "message": self.message,
        }


@dataclass(frozen=True)
class RuleEvaluation:
    """Result of evaluating one PolicyRule against a payload."""

    rule_id: str
    title: str
    control_ref: str
    severity: str
    status: str
    blocking: bool
    condition_results: tuple[ConditionEvaluation, ...]
    waiver_id: str | None = None
    remediation: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "title": self.title,
            "control_ref": self.control_ref,
            "severity": self.severity,
            "status": self.status,
            "blocking": self.blocking,
            "waiver_id": self.waiver_id,
            "remediation": self.remediation,
            "condition_results": [item.to_dict() for item in self.condition_results],
        }


@dataclass(frozen=True)
class GateReport:
    """Deterministic CI release gate report emitted by PolicyEngine."""

    suite_id: str
    suite_version: str
    release_id: str
    evaluated_at: str
    passed: bool
    exit_code: int
    summary: dict[str, int]
    severity_breakdown: dict[str, dict[str, int]]
    results: tuple[RuleEvaluation, ...]
    active_waivers: tuple[str, ...]
    expired_waivers: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "suite_id": self.suite_id,
            "suite_version": self.suite_version,
            "release_id": self.release_id,
            "evaluated_at": self.evaluated_at,
            "passed": self.passed,
            "exit_code": self.exit_code,
            "summary": dict(self.summary),
            "severity_breakdown": {
                sev: dict(counts) for sev, counts in self.severity_breakdown.items()
            },
            "active_waivers": list(self.active_waivers),
            "expired_waivers": list(self.expired_waivers),
            "results": [item.to_dict() for item in self.results],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=False)


def evaluate_condition(payload: Mapping[str, Any], condition: Condition) -> ConditionEvaluation:
    """Evaluate a single declarative Condition against a release evidence payload."""
    found, actual = resolve_field(payload, condition.field)
    op = condition.operator
    expected = condition.expected

    if op == Operator.EXISTS.value:
        want_exists = True if expected is None else bool(expected)
        present = found and actual is not None
        passed = present is want_exists
        msg = (
            f"Field '{condition.field}' presence is {present} (expected {want_exists})."
        )
        return ConditionEvaluation(
            field=condition.field,
            operator=op,
            expected=want_exists,
            actual=actual if found else None,
            found=found,
            passed=passed,
            message=msg,
        )

    if not found:
        return ConditionEvaluation(
            field=condition.field,
            operator=op,
            expected=expected,
            actual=None,
            found=False,
            passed=False,
            message=f"Field '{condition.field}' not found in payload.",
        )

    passed = False
    if op == Operator.EQ.value:
        # Guard against True == 1 / False == 0 accidental equality.
        if isinstance(actual, bool) != isinstance(expected, bool):
            passed = False
        else:
            passed = actual == expected
        msg = f"'{condition.field}'={actual!r} {'==' if passed else '!='} {expected!r}."
    elif op == Operator.NE.value:
        if isinstance(actual, bool) != isinstance(expected, bool):
            passed = True
        else:
            passed = actual != expected
        msg = f"'{condition.field}'={actual!r} {'!=' if passed else '=='} {expected!r}."
    elif op in {Operator.GT.value, Operator.GTE.value, Operator.LT.value, Operator.LTE.value}:
        if not _is_number(actual) or not _is_number(expected):
            return ConditionEvaluation(
                field=condition.field,
                operator=op,
                expected=expected,
                actual=actual,
                found=True,
                passed=False,
                message=(
                    f"Numeric comparison '{op}' failed for '{condition.field}': "
                    f"actual={actual!r}, expected={expected!r}."
                ),
            )
        if op == Operator.GT.value:
            passed = actual > expected
        elif op == Operator.GTE.value:
            passed = actual >= expected
        elif op == Operator.LT.value:
            passed = actual < expected
        else:
            passed = actual <= expected
        msg = f"'{condition.field}'={actual!r} {op} {expected!r} -> {passed}."
    elif op == Operator.IN.value:
        passed = actual in expected
        msg = f"'{condition.field}'={actual!r} in {list(expected)!r} -> {passed}."
    elif op == Operator.NOT_IN.value:
        passed = actual not in expected
        msg = f"'{condition.field}'={actual!r} not in {list(expected)!r} -> {passed}."
    elif op == Operator.CONTAINS.value:
        if isinstance(actual, (str, list, tuple, set, frozenset, Mapping)):
            passed = expected in actual
            msg = f"'{condition.field}' contains {expected!r} -> {passed}."
        else:
            passed = False
            msg = f"Field '{condition.field}' of type {type(actual).__name__} does not support 'contains'."
    elif op == Operator.MATCHES.value:
        if isinstance(actual, str):
            passed = re.search(expected, actual) is not None
            msg = f"'{condition.field}' matches /{expected}/ -> {passed}."
        else:
            passed = False
            msg = f"Field '{condition.field}' must be a string for 'matches' (got {type(actual).__name__})."
    elif op in {Operator.LENGTH_GTE.value, Operator.LENGTH_LTE.value}:
        if isinstance(actual, (str, list, tuple, set, frozenset, Mapping)):
            length = len(actual)
            passed = length >= expected if op == Operator.LENGTH_GTE.value else length <= expected
            msg = f"len('{condition.field}')={length} {op} {expected} -> {passed}."
        else:
            passed = False
            msg = f"Field '{condition.field}' of type {type(actual).__name__} has no length."
    else:  # pragma: no cover - guarded by Condition.__post_init__
        raise ValueError(f"Unsupported operator: {op}")

    return ConditionEvaluation(
        field=condition.field,
        operator=op,
        expected=expected,
        actual=actual,
        found=True,
        passed=passed,
        message=msg,
    )


def is_waiver_active(
    waiver: Waiver,
    evaluation_time: str,
    release_id: str | None = None,
) -> tuple[bool, str]:
    """Check whether a waiver is active at evaluation_time for the given release_id."""
    if waiver.scope_release_id is not None and waiver.scope_release_id != release_id:
        return False, "scope_mismatch"
    eval_dt = _parse_iso_timestamp(evaluation_time)
    exp_dt = _parse_iso_timestamp(waiver.expires_at)
    if eval_dt > exp_dt:
        return False, "expired"
    return True, "active"


class PolicyEngine:
    """Evaluates release evidence payloads against a PolicySuite."""

    def __init__(self, suite: PolicySuite) -> None:
        self.suite = suite

    def evaluate(
        self,
        payload: Mapping[str, Any],
        *,
        release_id: str = "unassigned",
        waivers: Sequence[Waiver] = (),
        evaluated_at: str | None = None,
    ) -> GateReport:
        """Run all rules in the suite and return a deterministic GateReport."""
        timestamp = evaluated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        _parse_iso_timestamp(timestamp)

        active_waiver_by_rule: dict[str, Waiver] = {}
        expired_waiver_ids: list[str] = []
        for waiver in waivers:
            active, reason = is_waiver_active(waiver, timestamp, release_id=release_id)
            if active:
                active_waiver_by_rule.setdefault(waiver.rule_id, waiver)
            elif reason == "expired":
                expired_waiver_ids.append(waiver.waiver_id)

        fail_severities = set(self.suite.fail_on_severities)
        evaluations: list[RuleEvaluation] = []
        used_waivers: list[str] = []

        severity_breakdown: dict[str, dict[str, int]] = {
            sev.value: {"pass": 0, "fail": 0, "waived": 0, "skipped": 0}
            for sev in Severity
        }

        summary = {
            "total": len(self.suite.rules),
            "passed": 0,
            "failed": 0,
            "waived": 0,
            "skipped": 0,
            "blocking_failures": 0,
        }

        for rule in self.suite.rules:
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

            cond_results = tuple(evaluate_condition(payload, c) for c in rule.conditions)
            if rule.match_mode == "all":
                rule_passed = all(item.passed for item in cond_results)
            else:
                rule_passed = any(item.passed for item in cond_results)

            if rule_passed:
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
            suite_id=self.suite.suite_id,
            suite_version=self.suite.version,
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


def load_suite_from_dict(data: Mapping[str, Any]) -> PolicySuite:
    """Parse and validate a PolicySuite from a JSON-compatible dictionary."""
    raw_rules = data.get("rules")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise ValueError("Policy suite JSON must include a non-empty 'rules' list.")

    rules: list[PolicyRule] = []
    for raw_rule in raw_rules:
        raw_conditions = raw_rule.get("conditions", [])
        if not isinstance(raw_conditions, list) or not raw_conditions:
            raise ValueError(
                f"Rule {raw_rule.get('rule_id')!r} must include a non-empty 'conditions' list."
            )
        conditions = tuple(
            Condition(
                field=c["field"],
                operator=c["operator"],
                expected=c.get("expected"),
                description=c.get("description", ""),
            )
            for c in raw_conditions
        )
        rules.append(
            PolicyRule(
                rule_id=raw_rule["rule_id"],
                title=raw_rule["title"],
                control_ref=raw_rule.get("control_ref", "UNMAPPED"),
                severity=raw_rule["severity"],
                conditions=conditions,
                match_mode=raw_rule.get("match_mode", "all"),
                remediation=raw_rule.get("remediation", ""),
                tags=tuple(raw_rule.get("tags", ())),
                enabled=bool(raw_rule.get("enabled", True)),
            )
        )

    fail_on = tuple(
        data.get("fail_on_severities", (Severity.BLOCKER.value, Severity.HIGH.value))
    )
    return PolicySuite(
        suite_id=data["suite_id"],
        version=str(data.get("version", "1.0.0")),
        rules=tuple(rules),
        fail_on_severities=fail_on,
        description=data.get("description", ""),
    )


def load_suite_from_json(path: str | Path) -> PolicySuite:
    """Load and validate a PolicySuite from a JSON file on disk."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, Mapping):
        raise ValueError("Policy suite JSON root must be an object.")
    return load_suite_from_dict(raw)


def load_waivers_from_dict(items: Sequence[Mapping[str, Any]]) -> tuple[Waiver, ...]:
    """Parse a sequence of waiver dictionaries into validated Waiver objects."""
    return tuple(
        Waiver(
            waiver_id=item["waiver_id"],
            rule_id=item["rule_id"],
            approver=item["approver"],
            reason=item["reason"],
            expires_at=item["expires_at"],
            scope_release_id=item.get("scope_release_id"),
        )
        for item in items
    )


def build_demo_suite() -> PolicySuite:
    """Return a realistic AI release governance policy suite for CI gating."""
    return PolicySuite(
        suite_id="ai-release-governance-v1",
        version="1.0.0",
        description="Baseline compliance controls required before promoting an AI release.",
        fail_on_severities=(Severity.BLOCKER.value, Severity.HIGH.value),
        rules=(
            PolicyRule(
                rule_id="GOV-001",
                title="Zero unresolved critical red-team findings",
                control_ref="NIST-AI-RMF-MEASURE-2.7",
                severity=Severity.BLOCKER.value,
                conditions=(
                    Condition(
                        field="security.red_team.critical_findings",
                        operator=Operator.EQ.value,
                        expected=0,
                        description="Critical adversarial findings must be zero.",
                    ),
                ),
                remediation="Resolve all critical red-team findings and rerun adversarial suite.",
                tags=("security", "red-team"),
            ),
            PolicyRule(
                rule_id="GOV-002",
                title="Model card published and signed by risk reviewer",
                control_ref="EU-AI-ACT-ART-11",
                severity=Severity.HIGH.value,
                conditions=(
                    Condition(
                        field="artifacts.model_card.present",
                        operator=Operator.EQ.value,
                        expected=True,
                    ),
                    Condition(
                        field="artifacts.model_card.signed_by",
                        operator=Operator.MATCHES.value,
                        expected=r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$",
                    ),
                ),
                remediation="Generate model card and record a valid risk reviewer email signature.",
                tags=("documentation", "signoff"),
            ),
            PolicyRule(
                rule_id="GOV-003",
                title="Demographic parity disparity within threshold",
                control_ref="NIST-AI-RMF-MEASURE-2.11",
                severity=Severity.HIGH.value,
                conditions=(
                    Condition(
                        field="fairness.demographic_parity_diff",
                        operator=Operator.LTE.value,
                        expected=0.05,
                    ),
                ),
                remediation="Retrain or recalibrate decision thresholds until disparity <= 0.05.",
                tags=("fairness",),
            ),
            PolicyRule(
                rule_id="GOV-004",
                title="Training dataset license on approved allowlist",
                control_ref="ISO-42001-A.7.3",
                severity=Severity.BLOCKER.value,
                conditions=(
                    Condition(
                        field="data.license",
                        operator=Operator.IN.value,
                        expected=["apache-2.0", "mit", "cc-by-4.0", "internal-proprietary"],
                    ),
                ),
                remediation="Replace unapproved training data sources or obtain legal clearance.",
                tags=("data", "legal"),
            ),
            PolicyRule(
                rule_id="GOV-005",
                title="Rollback runbook linked for production deployment",
                control_ref="SOC2-CC8.1",
                severity=Severity.MEDIUM.value,
                conditions=(
                    Condition(
                        field="operations.rollback_runbook_url",
                        operator=Operator.EXISTS.value,
                        expected=True,
                    ),
                    Condition(
                        field="operations.canary_stages",
                        operator=Operator.LENGTH_GTE.value,
                        expected=2,
                    ),
                ),
                remediation="Attach a rollback runbook URL and define at least two canary stages.",
                tags=("operations",),
            ),
        ),
    )


def build_demo_payload(*, failing: bool = False) -> dict[str, Any]:
    """Return a sample release evidence payload (passing by default, or failing)."""
    if failing:
        return {
            "security": {"red_team": {"critical_findings": 2}},
            "artifacts": {
                "model_card": {
                    "present": True,
                    "signed_by": "pending-review",
                }
            },
            "fairness": {"demographic_parity_diff": 0.08},
            "data": {"license": "unknown-scraped"},
            "operations": {
                "rollback_runbook_url": None,
                "canary_stages": ["5%"],
            },
        }
    return {
        "security": {"red_team": {"critical_findings": 0}},
        "artifacts": {
            "model_card": {
                "present": True,
                "signed_by": "risk-lead@example.org",
            }
        },
        "fairness": {"demographic_parity_diff": 0.032},
        "data": {"license": "apache-2.0"},
        "operations": {
            "rollback_runbook_url": "https://runbooks.internal/releases/v2-rollback",
            "canary_stages": ["5%", "25%", "100%"],
        },
    }


def build_demo_waivers() -> tuple[Waiver, ...]:
    """Return a sample active waiver for demonstration."""
    return (
        Waiver(
            waiver_id="WVR-2026-014",
            rule_id="GOV-003",
            approver="vp-risk@example.org",
            reason="Temporary exception during shadow-mode calibration window.",
            expires_at="2026-12-31T23:59:59Z",
            scope_release_id="rel-2026.11.28",
        ),
    )
