"""Core rollout decision engine for shadow, canary, and phased deployments."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping, Sequence


class RolloutStage(str, Enum):
    """Ordered deployment stages from shadow evaluation to full traffic."""

    SHADOW = "shadow"
    CANARY = "canary"
    PHASED_25 = "phased_25"
    PHASED_50 = "phased_50"
    FULL = "full"


class GateAction(str, Enum):
    """Decision output produced by the rollout gatekeeper."""

    PROMOTE = "promote"
    HOLD = "hold"
    ROLLBACK = "rollback"
    FREEZE = "freeze"


STAGE_ORDER: tuple[RolloutStage, ...] = (
    RolloutStage.SHADOW,
    RolloutStage.CANARY,
    RolloutStage.PHASED_25,
    RolloutStage.PHASED_50,
    RolloutStage.FULL,
)


def wilson_interval(
    successes: int,
    total: int,
    z: float = 1.959963984540054,
) -> tuple[float, float]:
    """Return the (lower, upper) Wilson score confidence interval for a proportion.

    Uses the standard Wilson formula without external dependencies. For ``total == 0``
    returns ``(0.0, 1.0)`` to represent complete uncertainty.
    """
    if total < 0:
        raise ValueError("total must be non-negative")
    if successes < 0 or successes > total:
        raise ValueError("successes must be between 0 and total")
    if z <= 0:
        raise ValueError("z must be positive")
    if total == 0:
        return (0.0, 1.0)

    p_hat = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p_hat + z2 / (2.0 * total)) / denom
    half_width = (z / denom) * math.sqrt(
        (p_hat * (1.0 - p_hat) + z2 / (4.0 * total)) / total
    )
    lower = max(0.0, center - half_width)
    upper = min(1.0, center + half_width)
    return (round(lower, 6), round(upper, 6))


@dataclass(frozen=True)
class StagePolicy:
    """Quality, override, latency, and sample-size thresholds for one stage."""

    stage: RolloutStage
    traffic_percent: float
    min_samples: int
    min_quality_score: float
    max_override_rate: float
    max_critical_error_rate: float
    max_latency_p95_ms: float
    max_quality_regression: float = 0.02
    min_shadow_agreement: float = 0.0

    def __post_init__(self) -> None:
        if not (0.0 <= self.traffic_percent <= 100.0):
            raise ValueError("traffic_percent must be in [0, 100]")
        if self.min_samples < 1:
            raise ValueError("min_samples must be at least 1")
        for name in (
            "min_quality_score",
            "max_override_rate",
            "max_critical_error_rate",
            "max_quality_regression",
            "min_shadow_agreement",
        ):
            val = getattr(self, name)
            if not (0.0 <= val <= 1.0):
                raise ValueError(f"{name} must be in [0.0, 1.0]")
        if self.max_latency_p95_ms <= 0.0:
            raise ValueError("max_latency_p95_ms must be positive")


DEFAULT_STAGE_POLICIES: dict[RolloutStage, StagePolicy] = {
    RolloutStage.SHADOW: StagePolicy(
        stage=RolloutStage.SHADOW,
        traffic_percent=0.0,
        min_samples=200,
        min_quality_score=0.90,
        max_override_rate=0.12,
        max_critical_error_rate=0.005,
        max_latency_p95_ms=800.0,
        max_quality_regression=0.02,
        min_shadow_agreement=0.88,
    ),
    RolloutStage.CANARY: StagePolicy(
        stage=RolloutStage.CANARY,
        traffic_percent=5.0,
        min_samples=300,
        min_quality_score=0.92,
        max_override_rate=0.08,
        max_critical_error_rate=0.003,
        max_latency_p95_ms=700.0,
        max_quality_regression=0.015,
    ),
    RolloutStage.PHASED_25: StagePolicy(
        stage=RolloutStage.PHASED_25,
        traffic_percent=25.0,
        min_samples=500,
        min_quality_score=0.93,
        max_override_rate=0.06,
        max_critical_error_rate=0.002,
        max_latency_p95_ms=650.0,
        max_quality_regression=0.01,
    ),
    RolloutStage.PHASED_50: StagePolicy(
        stage=RolloutStage.PHASED_50,
        traffic_percent=50.0,
        min_samples=800,
        min_quality_score=0.94,
        max_override_rate=0.05,
        max_critical_error_rate=0.001,
        max_latency_p95_ms=600.0,
        max_quality_regression=0.01,
    ),
    RolloutStage.FULL: StagePolicy(
        stage=RolloutStage.FULL,
        traffic_percent=100.0,
        min_samples=1000,
        min_quality_score=0.94,
        max_override_rate=0.05,
        max_critical_error_rate=0.001,
        max_latency_p95_ms=600.0,
        max_quality_regression=0.01,
    ),
}


@dataclass(frozen=True)
class TelemetryWindow:
    """Observed live or shadow telemetry for a single evaluation window."""

    stage: RolloutStage
    sample_count: int
    quality_passes: int
    override_count: int
    critical_error_count: int
    latency_p95_ms: float
    baseline_quality: float
    shadow_agreement_count: int | None = None
    window_minutes: int = 60

    def __post_init__(self) -> None:
        if self.sample_count < 0:
            raise ValueError("sample_count must be non-negative")
        if self.quality_passes < 0 or self.quality_passes > self.sample_count:
            raise ValueError("quality_passes must be between 0 and sample_count")
        if self.override_count < 0 or self.override_count > self.sample_count:
            raise ValueError("override_count must be between 0 and sample_count")
        if (
            self.critical_error_count < 0
            or self.critical_error_count > self.sample_count
        ):
            raise ValueError(
                "critical_error_count must be between 0 and sample_count"
            )
        if self.latency_p95_ms < 0.0:
            raise ValueError("latency_p95_ms must be non-negative")
        if not (0.0 <= self.baseline_quality <= 1.0):
            raise ValueError("baseline_quality must be in [0.0, 1.0]")
        if self.shadow_agreement_count is not None and (
            self.shadow_agreement_count < 0
            or self.shadow_agreement_count > self.sample_count
        ):
            raise ValueError(
                "shadow_agreement_count must be between 0 and sample_count"
            )
        if self.window_minutes <= 0:
            raise ValueError("window_minutes must be positive")


@dataclass(frozen=True)
class ThresholdCheck:
    """Outcome of a single threshold check within an evaluation."""

    metric: str
    observed: float
    bound_value: float
    threshold: float
    status: str  # "pass" | "warn" | "breach" | "critical"
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric": self.metric,
            "observed": round(self.observed, 6),
            "bound_value": round(self.bound_value, 6),
            "threshold": round(self.threshold, 6),
            "status": self.status,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class RolloutDecision:
    """Deterministic decision returned by ``RolloutGatekeeper.evaluate``."""

    current_stage: RolloutStage
    recommended_stage: RolloutStage
    action: GateAction
    current_traffic_percent: float
    recommended_traffic_percent: float
    confidence_z: float
    reasons: tuple[str, ...]
    checks: tuple[ThresholdCheck, ...]
    metrics_summary: dict[str, float | int | None]

    def to_dict(self) -> dict[str, Any]:
        return {
            "current_stage": self.current_stage.value,
            "recommended_stage": self.recommended_stage.value,
            "action": self.action.value,
            "current_traffic_percent": self.current_traffic_percent,
            "recommended_traffic_percent": self.recommended_traffic_percent,
            "confidence_z": round(self.confidence_z, 6),
            "reasons": list(self.reasons),
            "checks": [check.to_dict() for check in self.checks],
            "metrics_summary": dict(self.metrics_summary),
        }


def _next_stage(stage: RolloutStage) -> RolloutStage:
    idx = STAGE_ORDER.index(stage)
    return STAGE_ORDER[min(idx + 1, len(STAGE_ORDER) - 1)]


def _previous_stage(stage: RolloutStage) -> RolloutStage:
    idx = STAGE_ORDER.index(stage)
    return STAGE_ORDER[max(idx - 1, 0)]


class RolloutGatekeeper:
    """Evaluates telemetry windows against stage policies to promote, hold, rollback, or freeze."""

    def __init__(
        self,
        policies: Mapping[RolloutStage, StagePolicy] | None = None,
        confidence_z: float = 1.959963984540054,
        freeze_multiplier: float = 2.0,
    ) -> None:
        if confidence_z <= 0.0:
            raise ValueError("confidence_z must be positive")
        if freeze_multiplier <= 1.0:
            raise ValueError("freeze_multiplier must be greater than 1.0")

        merged = dict(DEFAULT_STAGE_POLICIES)
        if policies is not None:
            for stage, policy in policies.items():
                if policy.stage != stage:
                    raise ValueError(
                        f"policy.stage ({policy.stage.value}) does not match key ({stage.value})"
                    )
                merged[stage] = policy

        self.policies: dict[RolloutStage, StagePolicy] = merged
        self.confidence_z = confidence_z
        self.freeze_multiplier = freeze_multiplier

    def evaluate(self, window: TelemetryWindow) -> RolloutDecision:
        """Evaluate one telemetry window and return a deterministic rollout decision."""
        policy = self.policies[window.stage]
        is_live = window.stage != RolloutStage.SHADOW
        checks: list[ThresholdCheck] = []
        reasons: list[str] = []

        if window.sample_count == 0:
            checks.append(
                ThresholdCheck(
                    metric="sample_count",
                    observed=0.0,
                    bound_value=0.0,
                    threshold=float(policy.min_samples),
                    status="warn",
                    detail="No samples observed in window; holding at current stage.",
                )
            )
            return RolloutDecision(
                current_stage=window.stage,
                recommended_stage=window.stage,
                action=GateAction.HOLD,
                current_traffic_percent=policy.traffic_percent,
                recommended_traffic_percent=policy.traffic_percent,
                confidence_z=self.confidence_z,
                reasons=("No samples observed in evaluation window.",),
                checks=tuple(checks),
                metrics_summary={
                    "sample_count": 0,
                    "quality_rate": None,
                    "quality_lcb": None,
                    "override_rate": None,
                    "override_ucb": None,
                    "critical_error_rate": None,
                    "quality_delta": None,
                    "latency_p95_ms": round(window.latency_p95_ms, 3),
                    "shadow_agreement_rate": None,
                    "window_minutes": window.window_minutes,
                },
            )

        n = window.sample_count
        quality_rate = window.quality_passes / n
        quality_lcb, _ = wilson_interval(window.quality_passes, n, self.confidence_z)

        override_rate = window.override_count / n
        _, override_ucb = wilson_interval(window.override_count, n, self.confidence_z)

        critical_rate = window.critical_error_count / n
        _, critical_ucb = wilson_interval(
            window.critical_error_count, n, self.confidence_z
        )

        quality_delta = quality_rate - window.baseline_quality

        # 1. Sample size gate
        if n < policy.min_samples:
            checks.append(
                ThresholdCheck(
                    metric="sample_count",
                    observed=float(n),
                    bound_value=float(n),
                    threshold=float(policy.min_samples),
                    status="warn",
                    detail=f"Observed {n} samples; need at least {policy.min_samples} to promote.",
                )
            )
            reasons.append(
                f"Insufficient samples ({n}/{policy.min_samples}) for promotion."
            )
        else:
            checks.append(
                ThresholdCheck(
                    metric="sample_count",
                    observed=float(n),
                    bound_value=float(n),
                    threshold=float(policy.min_samples),
                    status="pass",
                    detail=f"Sample volume {n} meets minimum {policy.min_samples}.",
                )
            )

        # 2. Critical error rate gate
        freeze_crit_limit = policy.max_critical_error_rate * self.freeze_multiplier
        if (
            is_live
            and window.critical_error_count > 0
            and critical_rate > freeze_crit_limit
        ):
            checks.append(
                ThresholdCheck(
                    metric="critical_error_rate",
                    observed=critical_rate,
                    bound_value=critical_ucb,
                    threshold=policy.max_critical_error_rate,
                    status="critical",
                    detail=(
                        f"Critical error rate {critical_rate:.4f} exceeds freeze limit "
                        f"{freeze_crit_limit:.4f}."
                    ),
                )
            )
            reasons.append(
                f"Critical error rate {critical_rate:.4f} triggered emergency freeze."
            )
        elif (
            critical_rate > policy.max_critical_error_rate
            or (
                policy.max_critical_error_rate == 0.0
                and window.critical_error_count > 0
            )
        ):
            checks.append(
                ThresholdCheck(
                    metric="critical_error_rate",
                    observed=critical_rate,
                    bound_value=critical_ucb,
                    threshold=policy.max_critical_error_rate,
                    status="breach",
                    detail=(
                        f"Critical error rate {critical_rate:.4f} exceeds max "
                        f"{policy.max_critical_error_rate:.4f}."
                    ),
                )
            )
            reasons.append(
                f"Critical error rate {critical_rate:.4f} breached threshold {policy.max_critical_error_rate:.4f}."
            )
        else:
            checks.append(
                ThresholdCheck(
                    metric="critical_error_rate",
                    observed=critical_rate,
                    bound_value=critical_ucb,
                    threshold=policy.max_critical_error_rate,
                    status="pass",
                    detail=f"Critical error rate {critical_rate:.4f} is within limit.",
                )
            )

        # 3. Human override rate gate
        freeze_override_limit = policy.max_override_rate * self.freeze_multiplier
        min_freeze_samples = min(20, policy.min_samples)
        if (
            is_live
            and n >= min_freeze_samples
            and override_rate > freeze_override_limit
        ):
            checks.append(
                ThresholdCheck(
                    metric="override_rate",
                    observed=override_rate,
                    bound_value=override_ucb,
                    threshold=policy.max_override_rate,
                    status="critical",
                    detail=(
                        f"Override rate {override_rate:.4f} exceeds freeze limit "
                        f"{freeze_override_limit:.4f}."
                    ),
                )
            )
            reasons.append(
                f"Human override rate {override_rate:.4f} triggered emergency freeze."
            )
        elif override_rate > policy.max_override_rate:
            checks.append(
                ThresholdCheck(
                    metric="override_rate",
                    observed=override_rate,
                    bound_value=override_ucb,
                    threshold=policy.max_override_rate,
                    status="breach",
                    detail=(
                        f"Override rate {override_rate:.4f} exceeds max "
                        f"{policy.max_override_rate:.4f}."
                    ),
                )
            )
            reasons.append(
                f"Human override rate {override_rate:.4f} breached limit {policy.max_override_rate:.4f}."
            )
        elif override_ucb > policy.max_override_rate:
            checks.append(
                ThresholdCheck(
                    metric="override_rate",
                    observed=override_rate,
                    bound_value=override_ucb,
                    threshold=policy.max_override_rate,
                    status="warn",
                    detail=(
                        f"Override upper confidence bound {override_ucb:.4f} exceeds "
                        f"{policy.max_override_rate:.4f}; collect more samples."
                    ),
                )
            )
            reasons.append(
                f"Override upper confidence bound ({override_ucb:.4f}) has not cleared {policy.max_override_rate:.4f}."
            )
        else:
            checks.append(
                ThresholdCheck(
                    metric="override_rate",
                    observed=override_rate,
                    bound_value=override_ucb,
                    threshold=policy.max_override_rate,
                    status="pass",
                    detail=f"Override rate {override_rate:.4f} (UCB {override_ucb:.4f}) is within limit.",
                )
            )

        # 4. Quality floor gate
        if quality_rate < policy.min_quality_score:
            checks.append(
                ThresholdCheck(
                    metric="quality_score",
                    observed=quality_rate,
                    bound_value=quality_lcb,
                    threshold=policy.min_quality_score,
                    status="breach",
                    detail=(
                        f"Quality rate {quality_rate:.4f} is below floor "
                        f"{policy.min_quality_score:.4f}."
                    ),
                )
            )
            reasons.append(
                f"Quality score {quality_rate:.4f} fell below floor {policy.min_quality_score:.4f}."
            )
        elif quality_lcb < policy.min_quality_score:
            checks.append(
                ThresholdCheck(
                    metric="quality_score",
                    observed=quality_rate,
                    bound_value=quality_lcb,
                    threshold=policy.min_quality_score,
                    status="warn",
                    detail=(
                        f"Quality lower confidence bound {quality_lcb:.4f} is below "
                        f"{policy.min_quality_score:.4f}; hold for confidence."
                    ),
                )
            )
            reasons.append(
                f"Quality lower confidence bound ({quality_lcb:.4f}) has not cleared {policy.min_quality_score:.4f}."
            )
        else:
            checks.append(
                ThresholdCheck(
                    metric="quality_score",
                    observed=quality_rate,
                    bound_value=quality_lcb,
                    threshold=policy.min_quality_score,
                    status="pass",
                    detail=f"Quality rate {quality_rate:.4f} (LCB {quality_lcb:.4f}) clears floor.",
                )
            )

        # 5. Baseline regression gate
        min_allowed_delta = -policy.max_quality_regression
        if quality_delta < min_allowed_delta:
            checks.append(
                ThresholdCheck(
                    metric="quality_regression",
                    observed=quality_delta,
                    bound_value=quality_lcb - window.baseline_quality,
                    threshold=min_allowed_delta,
                    status="breach",
                    detail=(
                        f"Quality delta {quality_delta:+.4f} vs baseline {window.baseline_quality:.4f} "
                        f"exceeds max drop {policy.max_quality_regression:.4f}."
                    ),
                )
            )
            reasons.append(
                f"Quality regressed by {abs(quality_delta):.4f} against baseline."
            )
        else:
            checks.append(
                ThresholdCheck(
                    metric="quality_regression",
                    observed=quality_delta,
                    bound_value=quality_lcb - window.baseline_quality,
                    threshold=min_allowed_delta,
                    status="pass",
                    detail=f"Quality delta {quality_delta:+.4f} vs baseline is acceptable.",
                )
            )

        # 6. Latency p95 gate
        if window.latency_p95_ms > policy.max_latency_p95_ms:
            checks.append(
                ThresholdCheck(
                    metric="latency_p95_ms",
                    observed=window.latency_p95_ms,
                    bound_value=window.latency_p95_ms,
                    threshold=policy.max_latency_p95_ms,
                    status="breach",
                    detail=(
                        f"Latency p95 {window.latency_p95_ms:.1f}ms exceeds ceiling "
                        f"{policy.max_latency_p95_ms:.1f}ms."
                    ),
                )
            )
            reasons.append(
                f"Latency p95 ({window.latency_p95_ms:.1f}ms) breached {policy.max_latency_p95_ms:.1f}ms ceiling."
            )
        else:
            checks.append(
                ThresholdCheck(
                    metric="latency_p95_ms",
                    observed=window.latency_p95_ms,
                    bound_value=window.latency_p95_ms,
                    threshold=policy.max_latency_p95_ms,
                    status="pass",
                    detail=f"Latency p95 {window.latency_p95_ms:.1f}ms is within ceiling.",
                )
            )

        # 7. Shadow agreement gate (only when required by policy)
        shadow_agreement_rate: float | None = None
        if policy.min_shadow_agreement > 0.0:
            if window.shadow_agreement_count is None:
                checks.append(
                    ThresholdCheck(
                        metric="shadow_agreement",
                        observed=0.0,
                        bound_value=0.0,
                        threshold=policy.min_shadow_agreement,
                        status="warn",
                        detail="Shadow agreement count is missing; cannot promote out of shadow.",
                    )
                )
                reasons.append("Missing shadow agreement telemetry.")
            else:
                shadow_agreement_rate = window.shadow_agreement_count / n
                agreement_lcb, _ = wilson_interval(
                    window.shadow_agreement_count, n, self.confidence_z
                )
                if shadow_agreement_rate < policy.min_shadow_agreement:
                    checks.append(
                        ThresholdCheck(
                            metric="shadow_agreement",
                            observed=shadow_agreement_rate,
                            bound_value=agreement_lcb,
                            threshold=policy.min_shadow_agreement,
                            status="breach",
                            detail=(
                                f"Shadow agreement {shadow_agreement_rate:.4f} is below "
                                f"{policy.min_shadow_agreement:.4f}."
                            ),
                        )
                    )
                    reasons.append(
                        f"Shadow agreement {shadow_agreement_rate:.4f} below {policy.min_shadow_agreement:.4f}."
                    )
                elif agreement_lcb < policy.min_shadow_agreement:
                    checks.append(
                        ThresholdCheck(
                            metric="shadow_agreement",
                            observed=shadow_agreement_rate,
                            bound_value=agreement_lcb,
                            threshold=policy.min_shadow_agreement,
                            status="warn",
                            detail=(
                                f"Shadow agreement LCB {agreement_lcb:.4f} is below "
                                f"{policy.min_shadow_agreement:.4f}; hold in shadow."
                            ),
                        )
                    )
                    reasons.append(
                        f"Shadow agreement LCB ({agreement_lcb:.4f}) has not cleared {policy.min_shadow_agreement:.4f}."
                    )
                else:
                    checks.append(
                        ThresholdCheck(
                            metric="shadow_agreement",
                            observed=shadow_agreement_rate,
                            bound_value=agreement_lcb,
                            threshold=policy.min_shadow_agreement,
                            status="pass",
                            detail=(
                                f"Shadow agreement {shadow_agreement_rate:.4f} "
                                f"(LCB {agreement_lcb:.4f}) clears threshold."
                            ),
                        )
                    )

        statuses = {c.status for c in checks}
        if "critical" in statuses:
            action = GateAction.FREEZE
            target_stage = RolloutStage.SHADOW
        elif "breach" in statuses:
            if is_live:
                action = GateAction.ROLLBACK
                target_stage = _previous_stage(window.stage)
            else:
                action = GateAction.HOLD
                target_stage = RolloutStage.SHADOW
        elif "warn" in statuses:
            action = GateAction.HOLD
            target_stage = window.stage
        elif window.stage == RolloutStage.FULL:
            action = GateAction.HOLD
            target_stage = RolloutStage.FULL
            reasons.append("Already at full traffic; all guardrails passing.")
        else:
            action = GateAction.PROMOTE
            target_stage = _next_stage(window.stage)
            reasons.append(
                f"All quality, override, and latency guardrails cleared for promotion to {target_stage.value}."
            )

        target_policy = self.policies[target_stage]
        return RolloutDecision(
            current_stage=window.stage,
            recommended_stage=target_stage,
            action=action,
            current_traffic_percent=policy.traffic_percent,
            recommended_traffic_percent=target_policy.traffic_percent,
            confidence_z=self.confidence_z,
            reasons=tuple(reasons),
            checks=tuple(checks),
            metrics_summary={
                "sample_count": n,
                "quality_rate": round(quality_rate, 6),
                "quality_lcb": quality_lcb,
                "override_rate": round(override_rate, 6),
                "override_ucb": override_ucb,
                "critical_error_rate": round(critical_rate, 6),
                "quality_delta": round(quality_delta, 6),
                "latency_p95_ms": round(window.latency_p95_ms, 3),
                "shadow_agreement_rate": (
                    round(shadow_agreement_rate, 6)
                    if shadow_agreement_rate is not None
                    else None
                ),
                "window_minutes": window.window_minutes,
            },
        )

    def evaluate_sequence(
        self, windows: Sequence[TelemetryWindow]
    ) -> dict[str, Any]:
        """Evaluate an ordered sequence of telemetry windows and summarize actions."""
        decisions = [self.evaluate(window) for window in windows]
        counts = {action.value: 0 for action in GateAction}
        for decision in decisions:
            counts[decision.action.value] += 1

        final_stage = (
            decisions[-1].recommended_stage.value if decisions else RolloutStage.SHADOW.value
        )
        return {
            "window_count": len(decisions),
            "action_counts": counts,
            "final_recommended_stage": final_stage,
            "decisions": [d.to_dict() for d in decisions],
        }
