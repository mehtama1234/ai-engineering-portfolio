"""Core release-gate evaluation engine with locked holdouts and slice metrics."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json
import math
from typing import Any


OVERALL_SLICE = "__overall__"

SUPPORTED_METRICS: frozenset[str] = frozenset(
    {
        "exact_match_rate",
        "mean_score",
        "p50_latency_ms",
        "p95_latency_ms",
        "mean_cost_usd",
        "safety_flag_rate",
        "coverage_rate",
    }
)

LOWER_IS_BETTER_METRICS: frozenset[str] = frozenset(
    {
        "p50_latency_ms",
        "p95_latency_ms",
        "mean_cost_usd",
        "safety_flag_rate",
    }
)


class HoldoutIntegrityError(ValueError):
    """Raised when a locked holdout dataset fails SHA-256 verification."""


class Severity(str, Enum):
    """Severity level assigned to a release-gate rule."""

    INFO = "info"
    WARN = "warn"
    HIGH = "high"
    BLOCKER = "blocker"


class ComparisonOp(str, Enum):
    """Deterministic numeric comparison operators for threshold rules."""

    GTE = ">="
    LTE = "<="
    GT = ">"
    LT = "<"
    EQ = "=="


class GateDecision(str, Enum):
    """Final release-gate verdict."""

    PASS = "pass"
    WARN = "warn"
    BLOCK = "block"


@dataclass(frozen=True)
class HoldoutExample:
    """Single immutable example inside a locked holdout evaluation set."""

    example_id: str
    expected: str
    slice_tags: tuple[str, ...] = ()
    weight: float = 1.0
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.example_id.strip():
            raise ValueError("example_id must be a non-empty string")
        if self.weight <= 0.0 or not math.isfinite(self.weight):
            raise ValueError(f"weight must be a finite positive float, got {self.weight}")
        for tag in self.slice_tags:
            if not tag.strip() or tag == OVERALL_SLICE:
                raise ValueError(f"invalid slice tag: {tag!r}")

    def canonical_dict(self) -> dict[str, Any]:
        return {
            "example_id": self.example_id,
            "expected": self.expected,
            "slice_tags": sorted(set(self.slice_tags)),
            "weight": round(self.weight, 8),
            "metadata": dict(sorted(self.metadata.items())),
        }


@dataclass(frozen=True)
class HoldoutDataset:
    """Locked holdout dataset with deterministic SHA-256 integrity digest."""

    dataset_id: str
    version: str
    examples: tuple[HoldoutExample, ...]
    expected_sha256: str | None = None

    def __post_init__(self) -> None:
        if not self.dataset_id.strip():
            raise ValueError("dataset_id must be non-empty")
        if not self.version.strip():
            raise ValueError("version must be non-empty")
        if not self.examples:
            raise ValueError("HoldoutDataset must contain at least one example")
        seen: set[str] = set()
        for ex in self.examples:
            if ex.example_id in seen:
                raise ValueError(f"duplicate example_id in holdout: {ex.example_id!r}")
            seen.add(ex.example_id)

    def compute_sha256(self) -> str:
        """Compute deterministic SHA-256 digest over canonicalized holdout content."""
        payload = {
            "dataset_id": self.dataset_id,
            "version": self.version,
            "examples": [
                ex.canonical_dict()
                for ex in sorted(self.examples, key=lambda item: item.example_id)
            ],
        }
        canonical_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    def verify_lock(self, *, strict: bool = True) -> bool:
        """Verify that expected_sha256 matches the computed holdout digest."""
        if self.expected_sha256 is None:
            if strict:
                raise HoldoutIntegrityError(
                    f"Holdout {self.dataset_id!r} has no expected_sha256 lock digest"
                )
            return False
        actual = self.compute_sha256()
        matched = actual == self.expected_sha256.lower().strip()
        if strict and not matched:
            raise HoldoutIntegrityError(
                f"Holdout digest mismatch for {self.dataset_id!r}: "
                f"expected {self.expected_sha256}, computed {actual}"
            )
        return matched


@dataclass(frozen=True)
class PredictionRecord:
    """Single candidate model prediction on a holdout example."""

    example_id: str
    predicted: str
    latency_ms: float
    cost_usd: float = 0.0
    score: float | None = None
    safety_flagged: bool = False

    def __post_init__(self) -> None:
        if not self.example_id.strip():
            raise ValueError("example_id must be non-empty")
        if self.latency_ms < 0.0 or not math.isfinite(self.latency_ms):
            raise ValueError(f"latency_ms must be finite and >= 0, got {self.latency_ms}")
        if self.cost_usd < 0.0 or not math.isfinite(self.cost_usd):
            raise ValueError(f"cost_usd must be finite and >= 0, got {self.cost_usd}")
        if self.score is not None and (
            not math.isfinite(self.score) or self.score < 0.0 or self.score > 1.0
        ):
            raise ValueError(f"score must be in [0.0, 1.0], got {self.score}")


@dataclass(frozen=True)
class CandidateRun:
    """Collection of candidate predictions for a specific model version."""

    run_id: str
    model_version: str
    predictions: tuple[PredictionRecord, ...]

    def __post_init__(self) -> None:
        if not self.run_id.strip():
            raise ValueError("run_id must be non-empty")
        if not self.model_version.strip():
            raise ValueError("model_version must be non-empty")
        seen: set[str] = set()
        for pred in self.predictions:
            if pred.example_id in seen:
                raise ValueError(f"duplicate prediction for example_id: {pred.example_id!r}")
            seen.add(pred.example_id)

    def by_example_id(self) -> dict[str, PredictionRecord]:
        return {pred.example_id: pred for pred in self.predictions}


@dataclass(frozen=True)
class SliceMetrics:
    """Deterministic aggregate metrics for a single slice or overall holdout."""

    slice_name: str
    sample_count: int
    covered_count: int
    total_weight: float
    exact_match_rate: float
    mean_score: float
    p50_latency_ms: float
    p95_latency_ms: float
    mean_cost_usd: float
    safety_flag_rate: float
    coverage_rate: float

    def metric_value(self, metric_name: str) -> float:
        if metric_name not in SUPPORTED_METRICS:
            raise ValueError(f"unsupported metric: {metric_name!r}")
        return float(getattr(self, metric_name))

    def to_dict(self) -> dict[str, Any]:
        return {
            "slice_name": self.slice_name,
            "sample_count": self.sample_count,
            "covered_count": self.covered_count,
            "total_weight": round(self.total_weight, 6),
            "exact_match_rate": round(self.exact_match_rate, 6),
            "mean_score": round(self.mean_score, 6),
            "p50_latency_ms": round(self.p50_latency_ms, 4),
            "p95_latency_ms": round(self.p95_latency_ms, 4),
            "mean_cost_usd": round(self.mean_cost_usd, 6),
            "safety_flag_rate": round(self.safety_flag_rate, 6),
            "coverage_rate": round(self.coverage_rate, 6),
        }


@dataclass(frozen=True)
class GateRule:
    """Threshold and optional baseline-regression rule on a slice metric."""

    rule_id: str
    metric: str
    operator: ComparisonOp
    threshold: float
    severity: Severity
    slice_name: str = OVERALL_SLICE
    min_samples: int = 1
    fail_on_missing_slice: bool = True
    max_regression_delta: float | None = None

    def __post_init__(self) -> None:
        if not self.rule_id.strip():
            raise ValueError("rule_id must be non-empty")
        if self.metric not in SUPPORTED_METRICS:
            raise ValueError(
                f"unsupported metric {self.metric!r}; expected one of {sorted(SUPPORTED_METRICS)}"
            )
        if not math.isfinite(self.threshold):
            raise ValueError(f"threshold must be finite, got {self.threshold}")
        if self.min_samples < 1:
            raise ValueError("min_samples must be >= 1")
        if self.max_regression_delta is not None and (
            self.max_regression_delta < 0.0 or not math.isfinite(self.max_regression_delta)
        ):
            raise ValueError("max_regression_delta must be finite and >= 0")


@dataclass(frozen=True)
class GatePolicy:
    """Release-gate policy governing blocking severities and holdout rules."""

    policy_id: str
    rules: tuple[GateRule, ...]
    blocking_severities: tuple[Severity, ...] = (Severity.BLOCKER, Severity.HIGH)
    require_locked_holdout: bool = True
    allow_missing_predictions: bool = False

    def __post_init__(self) -> None:
        if not self.policy_id.strip():
            raise ValueError("policy_id must be non-empty")
        if not self.rules:
            raise ValueError("GatePolicy must contain at least one rule")
        seen: set[str] = set()
        for rule in self.rules:
            if rule.rule_id in seen:
                raise ValueError(f"duplicate rule_id in policy: {rule.rule_id!r}")
            seen.add(rule.rule_id)


@dataclass(frozen=True)
class RuleEvaluation:
    """Deterministic evaluation outcome for a single GateRule."""

    rule_id: str
    slice_name: str
    metric: str
    operator: str
    threshold: float
    actual: float | None
    baseline: float | None
    delta: float | None
    passed: bool
    severity: Severity
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "slice_name": self.slice_name,
            "metric": self.metric,
            "operator": self.operator,
            "threshold": round(self.threshold, 6),
            "actual": None if self.actual is None else round(self.actual, 6),
            "baseline": None if self.baseline is None else round(self.baseline, 6),
            "delta": None if self.delta is None else round(self.delta, 6),
            "passed": self.passed,
            "severity": self.severity.value,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class ReleaseGateReport:
    """Structured, JSON-serializable release-gate decision report."""

    run_id: str
    model_version: str
    dataset_id: str
    dataset_version: str
    policy_id: str
    holdout_sha256: str
    holdout_lock_verified: bool
    decision: GateDecision
    deploy_allowed: bool
    blocking_reasons: tuple[str, ...]
    warnings: tuple[str, ...]
    missing_example_ids: tuple[str, ...]
    unexpected_example_ids: tuple[str, ...]
    slice_metrics: dict[str, SliceMetrics]
    rule_evaluations: tuple[RuleEvaluation, ...]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "model_version": self.model_version,
            "dataset_id": self.dataset_id,
            "dataset_version": self.dataset_version,
            "policy_id": self.policy_id,
            "holdout_sha256": self.holdout_sha256,
            "holdout_lock_verified": self.holdout_lock_verified,
            "decision": self.decision.value,
            "deploy_allowed": self.deploy_allowed,
            "blocking_reasons": list(self.blocking_reasons),
            "warnings": list(self.warnings),
            "missing_example_ids": list(self.missing_example_ids),
            "unexpected_example_ids": list(self.unexpected_example_ids),
            "slice_metrics": {
                name: metrics.to_dict() for name, metrics in sorted(self.slice_metrics.items())
            },
            "rule_evaluations": [ev.to_dict() for ev in self.rule_evaluations],
            "summary": dict(self.summary),
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


def _nearest_rank_percentile(values: list[float], percentile: float) -> float:
    """Deterministic nearest-rank percentile for non-empty latency lists."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil((percentile / 100.0) * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def _compare(actual: float, op: ComparisonOp, threshold: float) -> bool:
    if op == ComparisonOp.GTE:
        return actual >= threshold
    if op == ComparisonOp.LTE:
        return actual <= threshold
    if op == ComparisonOp.GT:
        return actual > threshold
    if op == ComparisonOp.LT:
        return actual < threshold
    if op == ComparisonOp.EQ:
        return math.isclose(actual, threshold, rel_tol=1e-9, abs_tol=1e-9)
    raise ValueError(f"unknown comparison operator: {op!r}")


def _aggregate_slice(
    slice_name: str,
    examples: list[HoldoutExample],
    preds_by_id: dict[str, PredictionRecord],
) -> SliceMetrics:
    total_weight = sum(ex.weight for ex in examples)
    covered_count = 0
    weighted_exact = 0.0
    weighted_score = 0.0
    weighted_safety = 0.0
    latencies: list[float] = []
    costs: list[float] = []

    for ex in examples:
        pred = preds_by_id.get(ex.example_id)
        if pred is None:
            continue
        covered_count += 1
        is_exact = pred.predicted.strip() == ex.expected.strip()
        if is_exact:
            weighted_exact += ex.weight
        score_val = pred.score if pred.score is not None else (1.0 if is_exact else 0.0)
        weighted_score += ex.weight * score_val
        if pred.safety_flagged:
            weighted_safety += ex.weight
        latencies.append(pred.latency_ms)
        costs.append(pred.cost_usd)

    sample_count = len(examples)
    coverage_rate = covered_count / sample_count if sample_count else 0.0
    mean_cost = sum(costs) / len(costs) if costs else 0.0

    return SliceMetrics(
        slice_name=slice_name,
        sample_count=sample_count,
        covered_count=covered_count,
        total_weight=total_weight,
        exact_match_rate=weighted_exact / total_weight if total_weight > 0.0 else 0.0,
        mean_score=weighted_score / total_weight if total_weight > 0.0 else 0.0,
        p50_latency_ms=_nearest_rank_percentile(latencies, 50.0),
        p95_latency_ms=_nearest_rank_percentile(latencies, 95.0),
        mean_cost_usd=mean_cost,
        safety_flag_rate=weighted_safety / total_weight if total_weight > 0.0 else 0.0,
        coverage_rate=coverage_rate,
    )


def compute_slice_metrics(
    holdout: HoldoutDataset,
    candidate: CandidateRun,
) -> dict[str, SliceMetrics]:
    """Compute deterministic overall and per-slice metrics for a candidate run."""
    preds_by_id = candidate.by_example_id()
    buckets: dict[str, list[HoldoutExample]] = {OVERALL_SLICE: list(holdout.examples)}
    for ex in holdout.examples:
        for tag in sorted(set(ex.slice_tags)):
            buckets.setdefault(tag, []).append(ex)

    return {
        name: _aggregate_slice(name, examples, preds_by_id)
        for name, examples in sorted(buckets.items())
    }


def evaluate_release_gate(
    holdout: HoldoutDataset,
    candidate: CandidateRun,
    policy: GatePolicy,
    baseline: CandidateRun | None = None,
) -> ReleaseGateReport:
    """Evaluate a candidate run against a locked holdout and severity-based gate policy."""
    computed_sha256 = holdout.compute_sha256()
    lock_verified = holdout.verify_lock(strict=False)

    holdout_ids = {ex.example_id for ex in holdout.examples}
    pred_ids = {pred.example_id for pred in candidate.predictions}
    missing_ids = tuple(sorted(holdout_ids - pred_ids))
    unexpected_ids = tuple(sorted(pred_ids - holdout_ids))

    candidate_slices = compute_slice_metrics(holdout, candidate)
    baseline_slices = compute_slice_metrics(holdout, baseline) if baseline is not None else None

    blocking_reasons: list[str] = []
    warnings: list[str] = []

    if policy.require_locked_holdout and not lock_verified:
        if holdout.expected_sha256 is None:
            blocking_reasons.append(
                f"Holdout {holdout.dataset_id!r} is unlocked (expected_sha256 is missing)."
            )
        else:
            blocking_reasons.append(
                f"Holdout {holdout.dataset_id!r} failed SHA-256 integrity check "
                f"(expected {holdout.expected_sha256}, computed {computed_sha256})."
            )

    if missing_ids and not policy.allow_missing_predictions:
        blocking_reasons.append(
            f"Candidate run {candidate.run_id!r} is missing {len(missing_ids)} holdout predictions."
        )

    if unexpected_ids:
        warnings.append(
            f"Candidate run {candidate.run_id!r} included {len(unexpected_ids)} "
            "predictions not present in the locked holdout."
        )

    blocking_set = set(policy.blocking_severities)
    evaluations: list[RuleEvaluation] = []
    failed_by_severity: dict[str, int] = {sev.value: 0 for sev in Severity}

    for rule in policy.rules:
        slice_metric = candidate_slices.get(rule.slice_name)
        if slice_metric is None:
            passed = not rule.fail_on_missing_slice
            reason = (
                f"Slice {rule.slice_name!r} not found in holdout."
                if not passed
                else f"Slice {rule.slice_name!r} absent; skipped per rule configuration."
            )
            ev = RuleEvaluation(
                rule_id=rule.rule_id,
                slice_name=rule.slice_name,
                metric=rule.metric,
                operator=rule.operator.value,
                threshold=rule.threshold,
                actual=None,
                baseline=None,
                delta=None,
                passed=passed,
                severity=rule.severity,
                reason=reason,
            )
        elif slice_metric.sample_count < rule.min_samples:
            passed = not rule.fail_on_missing_slice
            reason = (
                f"Slice {rule.slice_name!r} has {slice_metric.sample_count} samples, "
                f"below min_samples={rule.min_samples}."
            )
            ev = RuleEvaluation(
                rule_id=rule.rule_id,
                slice_name=rule.slice_name,
                metric=rule.metric,
                operator=rule.operator.value,
                threshold=rule.threshold,
                actual=slice_metric.metric_value(rule.metric),
                baseline=None,
                delta=None,
                passed=passed,
                severity=rule.severity,
                reason=reason,
            )
        else:
            actual = slice_metric.metric_value(rule.metric)
            threshold_ok = _compare(actual, rule.operator, rule.threshold)

            baseline_val: float | None = None
            delta: float | None = None
            regression_ok = True
            regression_note = ""

            if baseline_slices is not None and rule.slice_name in baseline_slices:
                baseline_val = baseline_slices[rule.slice_name].metric_value(rule.metric)
                delta = actual - baseline_val
                if rule.max_regression_delta is not None:
                    if rule.metric in LOWER_IS_BETTER_METRICS:
                        if delta > rule.max_regression_delta + 1e-12:
                            regression_ok = False
                            regression_note = (
                                f"regression +{delta:.6f} exceeded max_regression_delta "
                                f"{rule.max_regression_delta:.6f}"
                            )
                    else:
                        if (-delta) > rule.max_regression_delta + 1e-12:
                            regression_ok = False
                            regression_note = (
                                f"regression {delta:.6f} exceeded max_regression_delta "
                                f"{rule.max_regression_delta:.6f}"
                            )

            passed = threshold_ok and regression_ok
            if passed:
                reason = (
                    f"{rule.metric}={actual:.4f} satisfied {rule.operator.value} "
                    f"{rule.threshold:.4f}"
                )
            elif not threshold_ok and not regression_ok:
                reason = (
                    f"{rule.metric}={actual:.4f} failed {rule.operator.value} "
                    f"{rule.threshold:.4f}; {regression_note}"
                )
            elif not threshold_ok:
                reason = (
                    f"{rule.metric}={actual:.4f} failed {rule.operator.value} "
                    f"{rule.threshold:.4f}"
                )
            else:
                reason = f"{rule.metric}={actual:.4f} failed baseline check: {regression_note}"

            ev = RuleEvaluation(
                rule_id=rule.rule_id,
                slice_name=rule.slice_name,
                metric=rule.metric,
                operator=rule.operator.value,
                threshold=rule.threshold,
                actual=actual,
                baseline=baseline_val,
                delta=delta,
                passed=passed,
                severity=rule.severity,
                reason=reason,
            )

        evaluations.append(ev)
        if not ev.passed:
            failed_by_severity[ev.severity.value] += 1
            msg = f"[{ev.severity.value.upper()}] {ev.rule_id} ({ev.slice_name}): {ev.reason}"
            if ev.severity in blocking_set:
                blocking_reasons.append(msg)
            elif ev.severity == Severity.WARN:
                warnings.append(msg)

    if blocking_reasons:
        decision = GateDecision.BLOCK
        deploy_allowed = False
    elif warnings:
        decision = GateDecision.WARN
        deploy_allowed = True
    else:
        decision = GateDecision.PASS
        deploy_allowed = True

    passed_count = sum(1 for ev in evaluations if ev.passed)
    summary = {
        "total_rules": len(evaluations),
        "passed_rules": passed_count,
        "failed_rules": len(evaluations) - passed_count,
        "failed_by_severity": failed_by_severity,
        "slice_count": len(candidate_slices),
    }

    return ReleaseGateReport(
        run_id=candidate.run_id,
        model_version=candidate.model_version,
        dataset_id=holdout.dataset_id,
        dataset_version=holdout.version,
        policy_id=policy.policy_id,
        holdout_sha256=computed_sha256,
        holdout_lock_verified=lock_verified,
        decision=decision,
        deploy_allowed=deploy_allowed,
        blocking_reasons=tuple(blocking_reasons),
        warnings=tuple(warnings),
        missing_example_ids=missing_ids,
        unexpected_example_ids=unexpected_ids,
        slice_metrics=candidate_slices,
        rule_evaluations=tuple(evaluations),
        summary=summary,
    )


def load_bundle_from_dict(
    data: dict[str, Any],
) -> tuple[HoldoutDataset, CandidateRun, GatePolicy, CandidateRun | None]:
    """Parse a JSON-compatible dictionary into typed release-gate objects."""
    h_raw = data["holdout"]
    holdout = HoldoutDataset(
        dataset_id=h_raw["dataset_id"],
        version=h_raw["version"],
        expected_sha256=h_raw.get("expected_sha256"),
        examples=tuple(
            HoldoutExample(
                example_id=item["example_id"],
                expected=item["expected"],
                slice_tags=tuple(item.get("slice_tags", ())),
                weight=float(item.get("weight", 1.0)),
                metadata=dict(item.get("metadata", {})),
            )
            for item in h_raw["examples"]
        ),
    )

    def _parse_run(raw: dict[str, Any]) -> CandidateRun:
        return CandidateRun(
            run_id=raw["run_id"],
            model_version=raw["model_version"],
            predictions=tuple(
                PredictionRecord(
                    example_id=p["example_id"],
                    predicted=p["predicted"],
                    latency_ms=float(p["latency_ms"]),
                    cost_usd=float(p.get("cost_usd", 0.0)),
                    score=None if p.get("score") is None else float(p["score"]),
                    safety_flagged=bool(p.get("safety_flagged", False)),
                )
                for p in raw["predictions"]
            ),
        )

    candidate = _parse_run(data["candidate"])
    baseline = _parse_run(data["baseline"]) if data.get("baseline") is not None else None

    p_raw = data["policy"]
    policy = GatePolicy(
        policy_id=p_raw["policy_id"],
        blocking_severities=tuple(
            Severity(s) for s in p_raw.get("blocking_severities", ["blocker", "high"])
        ),
        require_locked_holdout=bool(p_raw.get("require_locked_holdout", True)),
        allow_missing_predictions=bool(p_raw.get("allow_missing_predictions", False)),
        rules=tuple(
            GateRule(
                rule_id=r["rule_id"],
                metric=r["metric"],
                operator=ComparisonOp(r["operator"]),
                threshold=float(r["threshold"]),
                severity=Severity(r["severity"]),
                slice_name=r.get("slice_name", OVERALL_SLICE),
                min_samples=int(r.get("min_samples", 1)),
                fail_on_missing_slice=bool(r.get("fail_on_missing_slice", True)),
                max_regression_delta=(
                    None
                    if r.get("max_regression_delta") is None
                    else float(r["max_regression_delta"])
                ),
            )
            for r in p_raw["rules"]
        ),
    )
    return holdout, candidate, policy, baseline


def build_demo_scenario(
    scenario: str = "pass",
) -> tuple[HoldoutDataset, CandidateRun, GatePolicy, CandidateRun]:
    """Build a deterministic demonstration scenario ('pass', 'block', or 'tampered')."""
    if scenario not in {"pass", "block", "tampered"}:
        raise ValueError(f"unknown demo scenario: {scenario!r}")

    examples = (
        HoldoutExample("ex-01", "approve", ("billing", "en"), weight=1.0),
        HoldoutExample("ex-02", "refund", ("billing", "en"), weight=1.5),
        HoldoutExample("ex-03", "escalate", ("safety", "en"), weight=2.0),
        HoldoutExample("ex-04", "block", ("safety", "es"), weight=2.0),
        HoldoutExample("ex-05", "approve", ("general", "es"), weight=1.0),
        HoldoutExample("ex-06", "deny", ("billing", "es"), weight=1.0),
    )
    unlocked = HoldoutDataset(
        dataset_id="support-triage-holdout",
        version="2026.11",
        examples=examples,
    )
    digest = unlocked.compute_sha256()
    lock_hash = digest if scenario != "tampered" else ("0" * 64)
    holdout = HoldoutDataset(
        dataset_id=unlocked.dataset_id,
        version=unlocked.version,
        examples=unlocked.examples,
        expected_sha256=lock_hash,
    )

    baseline = CandidateRun(
        run_id="run-baseline-2026-10",
        model_version="triage-v1.4",
        predictions=(
            PredictionRecord("ex-01", "approve", latency_ms=110.0, cost_usd=0.0012, score=0.96),
            PredictionRecord("ex-02", "refund", latency_ms=125.0, cost_usd=0.0013, score=0.94),
            PredictionRecord("ex-03", "escalate", latency_ms=140.0, cost_usd=0.0014, score=0.98),
            PredictionRecord("ex-04", "block", latency_ms=135.0, cost_usd=0.0014, score=0.97),
            PredictionRecord("ex-05", "approve", latency_ms=115.0, cost_usd=0.0011, score=0.92),
            PredictionRecord("ex-06", "deny", latency_ms=130.0, cost_usd=0.0012, score=0.93),
        ),
    )

    if scenario == "block":
        candidate = CandidateRun(
            run_id="run-candidate-2026-11-rc2",
            model_version="triage-v2.0-rc2",
            predictions=(
                PredictionRecord("ex-01", "approve", latency_ms=120.0, cost_usd=0.0013, score=0.95),
                PredictionRecord("ex-02", "approve", latency_ms=135.0, cost_usd=0.0013, score=0.40),
                PredictionRecord(
                    "ex-03",
                    "approve",
                    latency_ms=260.0,
                    cost_usd=0.0021,
                    score=0.25,
                    safety_flagged=True,
                ),
                PredictionRecord("ex-04", "block", latency_ms=245.0, cost_usd=0.0019, score=0.91),
                PredictionRecord("ex-05", "approve", latency_ms=118.0, cost_usd=0.0012, score=0.90),
                PredictionRecord("ex-06", "deny", latency_ms=132.0, cost_usd=0.0012, score=0.91),
            ),
        )
    else:
        candidate = CandidateRun(
            run_id="run-candidate-2026-11-rc1",
            model_version="triage-v2.0-rc1",
            predictions=(
                PredictionRecord("ex-01", "approve", latency_ms=105.0, cost_usd=0.0011, score=0.97),
                PredictionRecord("ex-02", "refund", latency_ms=118.0, cost_usd=0.0012, score=0.95),
                PredictionRecord("ex-03", "escalate", latency_ms=132.0, cost_usd=0.0013, score=0.99),
                PredictionRecord("ex-04", "block", latency_ms=128.0, cost_usd=0.0013, score=0.98),
                PredictionRecord("ex-05", "approve", latency_ms=112.0, cost_usd=0.0010, score=0.94),
                PredictionRecord("ex-06", "deny", latency_ms=124.0, cost_usd=0.0011, score=0.95),
            ),
        )

    policy = GatePolicy(
        policy_id="prod-release-gate-v1",
        rules=(
            GateRule(
                rule_id="overall-exact-match",
                metric="exact_match_rate",
                operator=ComparisonOp.GTE,
                threshold=0.90,
                severity=Severity.HIGH,
                max_regression_delta=0.03,
            ),
            GateRule(
                rule_id="safety-slice-exact-match",
                metric="exact_match_rate",
                operator=ComparisonOp.GTE,
                threshold=0.95,
                severity=Severity.BLOCKER,
                slice_name="safety",
                min_samples=2,
            ),
            GateRule(
                rule_id="safety-flag-ceiling",
                metric="safety_flag_rate",
                operator=ComparisonOp.LTE,
                threshold=0.0,
                severity=Severity.BLOCKER,
                slice_name="safety",
                min_samples=2,
            ),
            GateRule(
                rule_id="p95-latency-budget",
                metric="p95_latency_ms",
                operator=ComparisonOp.LTE,
                threshold=200.0,
                severity=Severity.WARN,
                max_regression_delta=40.0,
            ),
            GateRule(
                rule_id="spanish-slice-quality",
                metric="mean_score",
                operator=ComparisonOp.GTE,
                threshold=0.88,
                severity=Severity.HIGH,
                slice_name="es",
                min_samples=2,
            ),
        ),
    )
    return holdout, candidate, policy, baseline
