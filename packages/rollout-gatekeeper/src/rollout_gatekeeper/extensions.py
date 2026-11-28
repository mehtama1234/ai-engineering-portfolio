"""Sequential Probability Ratio Test (SPRT) live canary promoter and auto-rollback engine.

Provides Wald's Bernoulli SPRT, continuous guardrail metric circuit breakers,
and progressive blast-radius step schedules using only the Python standard library.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Sequence

from .core import GateAction


class SPRTVerdict(str, Enum):
    """Decision state of a Sequential Probability Ratio Test."""

    CONTINUE = "continue"
    ACCEPT_H0 = "accept_h0"
    ACCEPT_H1 = "accept_h1"
    INCONCLUSIVE_MAX_SAMPLES = "inconclusive_max_samples"


@dataclass(frozen=True)
class SPRTConfig:
    """Configuration for a Bernoulli Sequential Probability Ratio Test.

    Tests ``H0: p = p0`` (healthy baseline error rate) against
    ``H1: p = p1`` (degraded error rate, ``p1 > p0``).
    """

    p0: float = 0.01
    p1: float = 0.03
    alpha: float = 0.01
    beta: float = 0.05
    min_samples: int = 50
    min_fail_samples: int = 1
    max_samples: int | None = 10_000

    def __post_init__(self) -> None:
        if not (0.0 < self.p0 < 1.0):
            raise ValueError("p0 must be strictly between 0 and 1")
        if not (0.0 < self.p1 < 1.0):
            raise ValueError("p1 must be strictly between 0 and 1")
        if self.p1 <= self.p0:
            raise ValueError("p1 must be strictly greater than p0")
        if not (0.0 < self.alpha < 0.5):
            raise ValueError("alpha must be in (0.0, 0.5)")
        if not (0.0 < self.beta < 0.5):
            raise ValueError("beta must be in (0.0, 0.5)")
        if self.min_samples < 1:
            raise ValueError("min_samples must be at least 1")
        if self.min_fail_samples < 1:
            raise ValueError("min_fail_samples must be at least 1")
        if self.max_samples is not None and self.max_samples < self.min_samples:
            raise ValueError("max_samples must be >= min_samples")

    @property
    def upper_bound(self) -> float:
        """Log-likelihood threshold A = ln((1 - beta) / alpha) for accepting H1."""
        return math.log((1.0 - self.beta) / self.alpha)

    @property
    def lower_bound(self) -> float:
        """Log-likelihood threshold B = ln(beta / (1 - alpha)) for accepting H0."""
        return math.log(self.beta / (1.0 - self.alpha))

    @property
    def expected_samples_h0(self) -> float:
        """Wald's average sample number (ASN) approximation under H0."""
        kl = self.p0 * math.log(self.p0 / self.p1) + (1.0 - self.p0) * math.log(
            (1.0 - self.p0) / (1.0 - self.p1)
        )
        numerator = (1.0 - self.alpha) * self.lower_bound + self.alpha * self.upper_bound
        return abs(numerator / kl)

    @property
    def expected_samples_h1(self) -> float:
        """Wald's average sample number (ASN) approximation under H1."""
        kl = self.p1 * math.log(self.p1 / self.p0) + (1.0 - self.p1) * math.log(
            (1.0 - self.p1) / (1.0 - self.p0)
        )
        numerator = self.beta * self.lower_bound + (1.0 - self.beta) * self.upper_bound
        return abs(numerator / kl)


@dataclass(frozen=True)
class SPRTState:
    """Immutable snapshot of a BernoulliSPRT evaluation."""

    samples: int
    events: int
    observed_rate: float
    log_likelihood_ratio: float
    lower_bound: float
    upper_bound: float
    verdict: SPRTVerdict

    def to_dict(self) -> dict[str, Any]:
        return {
            "samples": self.samples,
            "events": self.events,
            "observed_rate": round(self.observed_rate, 6),
            "log_likelihood_ratio": round(self.log_likelihood_ratio, 6),
            "lower_bound": round(self.lower_bound, 6),
            "upper_bound": round(self.upper_bound, 6),
            "verdict": self.verdict.value,
        }


class BernoulliSPRT:
    """Incremental Wald Sequential Probability Ratio Test for Bernoulli streams."""

    def __init__(self, config: SPRTConfig) -> None:
        self.config = config
        self._log_event_ratio = math.log(config.p1 / config.p0)
        self._log_non_event_ratio = math.log((1.0 - config.p1) / (1.0 - config.p0))
        self._upper = config.upper_bound
        self._lower = config.lower_bound
        self.samples: int = 0
        self.events: int = 0
        self.llr: float = 0.0
        self._verdict: SPRTVerdict = SPRTVerdict.CONTINUE

    def reset(self) -> None:
        """Reset accumulated counts and log-likelihood ratio."""
        self.samples = 0
        self.events = 0
        self.llr = 0.0
        self._verdict = SPRTVerdict.CONTINUE

    def update(self, trials: int, events: int) -> SPRTState:
        """Ingest a batch of ``trials`` with ``events`` failures and return the updated state."""
        if trials < 0:
            raise ValueError("trials must be non-negative")
        if events < 0 or events > trials:
            raise ValueError("events must be between 0 and trials")

        if trials > 0:
            self.samples += trials
            self.events += events
            non_events = trials - events
            self.llr += (
                events * self._log_event_ratio
                + non_events * self._log_non_event_ratio
            )

        if self._verdict == SPRTVerdict.CONTINUE:
            if (
                self.samples >= self.config.min_fail_samples
                and self.llr >= self._upper
            ):
                self._verdict = SPRTVerdict.ACCEPT_H1
            elif (
                self.samples >= self.config.min_samples
                and self.llr <= self._lower
            ):
                self._verdict = SPRTVerdict.ACCEPT_H0
            elif (
                self.config.max_samples is not None
                and self.samples >= self.config.max_samples
            ):
                self._verdict = SPRTVerdict.INCONCLUSIVE_MAX_SAMPLES

        return self.state()

    def state(self) -> SPRTState:
        """Return the current immutable SPRT state."""
        rate = (self.events / self.samples) if self.samples > 0 else 0.0
        return SPRTState(
            samples=self.samples,
            events=self.events,
            observed_rate=rate,
            log_likelihood_ratio=self.llr,
            lower_bound=self._lower,
            upper_bound=self._upper,
            verdict=self._verdict,
        )


_VALID_COMPARATORS = ("le", "lt", "ge", "gt")


def _check_comparator(value: float, threshold: float, comparator: str) -> bool:
    if comparator == "le":
        return value <= threshold
    if comparator == "lt":
        return value < threshold
    if comparator == "ge":
        return value >= threshold
    if comparator == "gt":
        return value > threshold
    raise ValueError(f"Unsupported comparator: {comparator}")


@dataclass(frozen=True)
class GuardrailRule:
    """Guardrail threshold rule with optional hard circuit-breaker limit."""

    name: str
    threshold: float
    comparator: str = "le"
    hard_rollback_threshold: float | None = None
    consecutive_breaches_to_rollback: int = 1

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("GuardrailRule name must be non-empty")
        if self.comparator not in _VALID_COMPARATORS:
            raise ValueError(f"comparator must be one of {_VALID_COMPARATORS}")
        if self.consecutive_breaches_to_rollback < 1:
            raise ValueError("consecutive_breaches_to_rollback must be at least 1")
        if self.hard_rollback_threshold is not None:
            if self.comparator in ("le", "lt") and self.hard_rollback_threshold < self.threshold:
                raise ValueError(
                    "hard_rollback_threshold must be >= threshold for upper-bounded guardrails"
                )
            if self.comparator in ("ge", "gt") and self.hard_rollback_threshold > self.threshold:
                raise ValueError(
                    "hard_rollback_threshold must be <= threshold for lower-bounded guardrails"
                )

    def evaluate_value(self, value: float) -> tuple[bool, bool]:
        """Return ``(passes_soft, breaches_hard)`` for an observed value."""
        passes_soft = _check_comparator(value, self.threshold, self.comparator)
        breaches_hard = False
        if self.hard_rollback_threshold is not None:
            breaches_hard = not _check_comparator(
                value, self.hard_rollback_threshold, self.comparator
            )
        return passes_soft, breaches_hard


@dataclass(frozen=True)
class GuardrailCheckResult:
    """Outcome of evaluating one guardrail metric in a canary tick."""

    name: str
    observed: float | None
    threshold: float
    comparator: str
    status: str  # "pass" | "breach" | "hard_breach" | "missing"
    consecutive_breaches: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "observed": round(self.observed, 6) if self.observed is not None else None,
            "threshold": round(self.threshold, 6),
            "comparator": self.comparator,
            "status": self.status,
            "consecutive_breaches": self.consecutive_breaches,
        }


@dataclass(frozen=True)
class BlastRadiusStep:
    """One progressive traffic step in a canary blast-radius schedule."""

    name: str
    traffic_percent: float
    min_samples: int = 100
    max_samples: int = 5_000
    soak_seconds: float = 0.0

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("BlastRadiusStep name must be non-empty")
        if not (0.0 <= self.traffic_percent <= 100.0):
            raise ValueError("traffic_percent must be in [0.0, 100.0]")
        if self.min_samples < 1:
            raise ValueError("min_samples must be at least 1")
        if self.max_samples < self.min_samples:
            raise ValueError("max_samples must be >= min_samples")
        if self.soak_seconds < 0.0:
            raise ValueError("soak_seconds must be non-negative")


@dataclass(frozen=True)
class BlastRadiusSchedule:
    """Ordered sequence of traffic steps controlling rollout blast radius."""

    steps: tuple[BlastRadiusStep, ...]

    def __post_init__(self) -> None:
        if not self.steps:
            raise ValueError("BlastRadiusSchedule must contain at least one step")
        names: set[str] = set()
        prev_traffic = -1.0
        for step in self.steps:
            if step.name in names:
                raise ValueError(f"Duplicate step name: {step.name}")
            names.add(step.name)
            if step.traffic_percent < prev_traffic:
                raise ValueError("traffic_percent must be non-decreasing across steps")
            prev_traffic = step.traffic_percent

    def __len__(self) -> int:
        return len(self.steps)

    def __getitem__(self, index: int) -> BlastRadiusStep:
        return self.steps[index]


DEFAULT_BLAST_RADIUS_SCHEDULE = BlastRadiusSchedule(
    steps=(
        BlastRadiusStep(
            name="canary_1",
            traffic_percent=1.0,
            min_samples=100,
            max_samples=2_000,
            soak_seconds=60.0,
        ),
        BlastRadiusStep(
            name="canary_5",
            traffic_percent=5.0,
            min_samples=150,
            max_samples=3_000,
            soak_seconds=120.0,
        ),
        BlastRadiusStep(
            name="canary_25",
            traffic_percent=25.0,
            min_samples=250,
            max_samples=5_000,
            soak_seconds=180.0,
        ),
        BlastRadiusStep(
            name="canary_50",
            traffic_percent=50.0,
            min_samples=300,
            max_samples=6_000,
            soak_seconds=180.0,
        ),
        BlastRadiusStep(
            name="full_100",
            traffic_percent=100.0,
            min_samples=300,
            max_samples=6_000,
            soak_seconds=0.0,
        ),
    )
)


@dataclass(frozen=True)
class CanaryObservation:
    """Telemetry batch ingested by ``SPRTCanaryEngine``."""

    trials: int
    events: int
    elapsed_seconds: float = 0.0
    guardrails: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.trials < 0:
            raise ValueError("trials must be non-negative")
        if self.events < 0 or self.events > self.trials:
            raise ValueError("events must be between 0 and trials")
        if self.elapsed_seconds < 0.0:
            raise ValueError("elapsed_seconds must be non-negative")


@dataclass(frozen=True)
class CanaryDecision:
    """Deterministic step-level decision emitted by ``SPRTCanaryEngine``."""

    tick: int
    action: GateAction
    step_index: int
    step_name: str
    traffic_percent: float
    next_step_name: str
    next_traffic_percent: float
    sprt: SPRTState
    guardrail_results: tuple[GuardrailCheckResult, ...]
    soak_seconds_elapsed: float
    soak_seconds_required: float
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "tick": self.tick,
            "action": self.action.value,
            "step_index": self.step_index,
            "step_name": self.step_name,
            "traffic_percent": self.traffic_percent,
            "next_step_name": self.next_step_name,
            "next_traffic_percent": self.next_traffic_percent,
            "sprt": self.sprt.to_dict(),
            "guardrail_results": [g.to_dict() for g in self.guardrail_results],
            "soak_seconds_elapsed": round(self.soak_seconds_elapsed, 3),
            "soak_seconds_required": round(self.soak_seconds_required, 3),
            "reasons": list(self.reasons),
        }


class SPRTCanaryEngine:
    """Live canary promoter and auto-rollback engine combining SPRT, guardrails, and blast-radius schedules."""

    def __init__(
        self,
        sprt_config: SPRTConfig | None = None,
        schedule: BlastRadiusSchedule | None = None,
        guardrails: Sequence[GuardrailRule] = (),
        *,
        rollback_to_zero: bool = True,
        rollback_on_inconclusive: bool = False,
    ) -> None:
        self.base_sprt_config = sprt_config or SPRTConfig()
        self.schedule = schedule or DEFAULT_BLAST_RADIUS_SCHEDULE
        self.guardrail_rules: tuple[GuardrailRule, ...] = tuple(guardrails)
        self.rollback_to_zero = rollback_to_zero
        self.rollback_on_inconclusive = rollback_on_inconclusive

        self._step_index: int = 0
        self._tick: int = 0
        self._soak_elapsed: float = 0.0
        self._total_samples: int = 0
        self._total_events: int = 0
        self._max_traffic_exposed: float = self.schedule[0].traffic_percent
        self._terminated: bool = False
        self._terminal_action: GateAction | None = None
        self._completed_full: bool = False
        self._breach_streaks: dict[str, int] = {
            rule.name: 0 for rule in self.guardrail_rules
        }
        self._sprt: BernoulliSPRT = self._build_step_sprt(0)
        self._history: list[CanaryDecision] = []

    def _build_step_sprt(self, step_index: int) -> BernoulliSPRT:
        step = self.schedule[step_index]
        cfg = SPRTConfig(
            p0=self.base_sprt_config.p0,
            p1=self.base_sprt_config.p1,
            alpha=self.base_sprt_config.alpha,
            beta=self.base_sprt_config.beta,
            min_samples=step.min_samples,
            min_fail_samples=self.base_sprt_config.min_fail_samples,
            max_samples=step.max_samples,
        )
        return BernoulliSPRT(cfg)

    def reset(self) -> None:
        """Reset engine state back to the initial blast-radius step."""
        self._step_index = 0
        self._tick = 0
        self._soak_elapsed = 0.0
        self._total_samples = 0
        self._total_events = 0
        self._max_traffic_exposed = self.schedule[0].traffic_percent
        self._terminated = False
        self._terminal_action = None
        self._completed_full = False
        self._breach_streaks = {rule.name: 0 for rule in self.guardrail_rules}
        self._sprt = self._build_step_sprt(0)
        self._history.clear()

    @property
    def current_step(self) -> BlastRadiusStep:
        return self.schedule[self._step_index]

    @property
    def is_terminated(self) -> bool:
        return self._terminated

    @property
    def is_completed(self) -> bool:
        return self._completed_full

    @property
    def history(self) -> tuple[CanaryDecision, ...]:
        return tuple(self._history)

    def _evaluate_guardrails(
        self, observed: Mapping[str, float]
    ) -> tuple[list[GuardrailCheckResult], bool, bool, list[str]]:
        results: list[GuardrailCheckResult] = []
        hard_triggered = False
        soft_rollback = False
        reasons: list[str] = []

        for rule in self.guardrail_rules:
            if rule.name not in observed:
                results.append(
                    GuardrailCheckResult(
                        name=rule.name,
                        observed=None,
                        threshold=rule.threshold,
                        comparator=rule.comparator,
                        status="missing",
                        consecutive_breaches=self._breach_streaks[rule.name],
                    )
                )
                continue

            value = float(observed[rule.name])
            passes_soft, breaches_hard = rule.evaluate_value(value)

            if breaches_hard:
                self._breach_streaks[rule.name] += 1
                hard_triggered = True
                status = "hard_breach"
                reasons.append(
                    f"Guardrail '{rule.name}' hard-breached ({value:.4f} vs hard limit {rule.hard_rollback_threshold})."
                )
            elif not passes_soft:
                self._breach_streaks[rule.name] += 1
                status = "breach"
                if self._breach_streaks[rule.name] >= rule.consecutive_breaches_to_rollback:
                    soft_rollback = True
                    reasons.append(
                        f"Guardrail '{rule.name}' breached {self._breach_streaks[rule.name]} consecutive ticks "
                        f"({value:.4f} vs {rule.comparator} {rule.threshold})."
                    )
                else:
                    reasons.append(
                        f"Guardrail '{rule.name}' soft-breached ({self._breach_streaks[rule.name]}/"
                        f"{rule.consecutive_breaches_to_rollback}); holding promotion."
                    )
            else:
                self._breach_streaks[rule.name] = 0
                status = "pass"

            results.append(
                GuardrailCheckResult(
                    name=rule.name,
                    observed=value,
                    threshold=rule.threshold,
                    comparator=rule.comparator,
                    status=status,
                    consecutive_breaches=self._breach_streaks[rule.name],
                )
            )

        return results, hard_triggered, soft_rollback, reasons

    def ingest(self, observation: CanaryObservation) -> CanaryDecision:
        """Process one telemetry batch and return the resulting rollout decision."""
        self._tick += 1
        step = self.current_step

        if self._terminated:
            decision = CanaryDecision(
                tick=self._tick,
                action=self._terminal_action or GateAction.FREEZE,
                step_index=self._step_index,
                step_name=step.name,
                traffic_percent=0.0 if self.rollback_to_zero else step.traffic_percent,
                next_step_name="rollback_zero" if self.rollback_to_zero else step.name,
                next_traffic_percent=0.0 if self.rollback_to_zero else step.traffic_percent,
                sprt=self._sprt.state(),
                guardrail_results=(),
                soak_seconds_elapsed=self._soak_elapsed,
                soak_seconds_required=step.soak_seconds,
                reasons=("Rollout is halted after prior rollback/freeze; reset required.",),
            )
            self._history.append(decision)
            return decision

        self._total_samples += observation.trials
        self._total_events += observation.events
        self._soak_elapsed += observation.elapsed_seconds

        guardrail_results, hard_triggered, soft_rollback, reasons = (
            self._evaluate_guardrails(observation.guardrails)
        )
        sprt_state = self._sprt.update(observation.trials, observation.events)

        action = GateAction.HOLD
        next_step_index = self._step_index
        next_step_name = step.name
        next_traffic = step.traffic_percent

        if hard_triggered:
            action = GateAction.FREEZE
            self._terminated = True
            self._terminal_action = GateAction.FREEZE
            next_step_name = "rollback_zero"
            next_traffic = 0.0
        elif soft_rollback or sprt_state.verdict == SPRTVerdict.ACCEPT_H1:
            action = GateAction.ROLLBACK
            if sprt_state.verdict == SPRTVerdict.ACCEPT_H1:
                reasons.append(
                    f"SPRT rejected H0 (LLR={sprt_state.log_likelihood_ratio:.3f} >= "
                    f"{sprt_state.upper_bound:.3f}, rate={sprt_state.observed_rate:.4f}); auto-rolling back."
                )
            if self.rollback_to_zero or self._step_index == 0:
                self._terminated = True
                self._terminal_action = GateAction.ROLLBACK
                next_step_name = "rollback_zero"
                next_traffic = 0.0
            else:
                next_step_index = self._step_index - 1
                next_step_name = self.schedule[next_step_index].name
                next_traffic = self.schedule[next_step_index].traffic_percent
        elif sprt_state.verdict == SPRTVerdict.INCONCLUSIVE_MAX_SAMPLES:
            if self.rollback_on_inconclusive:
                action = GateAction.ROLLBACK
                self._terminated = True
                self._terminal_action = GateAction.ROLLBACK
                next_step_name = "rollback_zero"
                next_traffic = 0.0
                reasons.append(
                    f"SPRT reached max_samples ({step.max_samples}) without decision; rolling back."
                )
            else:
                action = GateAction.HOLD
                reasons.append(
                    f"SPRT reached max_samples ({step.max_samples}) without decision; holding at {step.name}."
                )
        elif sprt_state.verdict == SPRTVerdict.ACCEPT_H0:
            any_guardrail_breach = any(
                g.status in ("breach", "hard_breach") for g in guardrail_results
            )
            if any_guardrail_breach:
                action = GateAction.HOLD
                reasons.append("SPRT passed H0, but active guardrail breach blocks promotion.")
            elif self._soak_elapsed < step.soak_seconds:
                action = GateAction.HOLD
                reasons.append(
                    f"SPRT passed H0, waiting for soak timer ({self._soak_elapsed:.1f}s/{step.soak_seconds:.1f}s)."
                )
            elif self._step_index >= len(self.schedule) - 1:
                action = GateAction.HOLD
                self._completed_full = True
                reasons.append(
                    f"Final blast-radius step '{step.name}' ({step.traffic_percent}%) verified healthy."
                )
            else:
                action = GateAction.PROMOTE
                next_step_index = self._step_index + 1
                next_step_name = self.schedule[next_step_index].name
                next_traffic = self.schedule[next_step_index].traffic_percent
                reasons.append(
                    f"SPRT accepted H0 (LLR={sprt_state.log_likelihood_ratio:.3f} <= "
                    f"{sprt_state.lower_bound:.3f}) and guardrails passed; promoting to {next_step_name}."
                )
        else:
            reasons.append(
                f"Collecting evidence at {step.name} (n={sprt_state.samples}, LLR={sprt_state.log_likelihood_ratio:.3f})."
            )

        decision = CanaryDecision(
            tick=self._tick,
            action=action,
            step_index=self._step_index,
            step_name=step.name,
            traffic_percent=step.traffic_percent,
            next_step_name=next_step_name,
            next_traffic_percent=next_traffic,
            sprt=sprt_state,
            guardrail_results=tuple(guardrail_results),
            soak_seconds_elapsed=self._soak_elapsed,
            soak_seconds_required=step.soak_seconds,
            reasons=tuple(reasons),
        )
        self._history.append(decision)

        if next_step_index != self._step_index:
            self._step_index = next_step_index
            self._soak_elapsed = 0.0
            self._sprt = self._build_step_sprt(next_step_index)
            self._max_traffic_exposed = max(
                self._max_traffic_exposed, self.schedule[next_step_index].traffic_percent
            )

        return decision

    def snapshot(self) -> dict[str, Any]:
        """Return a JSON-serializable summary of current engine state."""
        return {
            "ticks": self._tick,
            "current_step": self.current_step.name,
            "current_traffic_percent": (
                0.0
                if (self._terminated and self.rollback_to_zero)
                else self.current_step.traffic_percent
            ),
            "max_traffic_exposed": self._max_traffic_exposed,
            "total_samples": self._total_samples,
            "total_events": self._total_events,
            "is_terminated": self._terminated,
            "is_completed": self._completed_full,
            "sprt": self._sprt.state().to_dict(),
        }


def _sample_binomial(rng: random.Random, n: int, p: float) -> int:
    count = 0
    for _ in range(n):
        if rng.random() < p:
            count += 1
    return count


def run_sprt_benchmark(
    num_simulations: int = 80,
    batch_size: int = 40,
    seed: int = 42,
) -> dict[str, Any]:
    """Run a deterministic scale/stress benchmark of the SPRT canary engine.

    Executes healthy promotion trials, degraded auto-rollback trials, and
    hard guardrail circuit-breaker trials, returning JSON-serializable receipts.
    """
    if num_simulations < 1:
        raise ValueError("num_simulations must be at least 1")
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")

    rng = random.Random(seed)
    start = time.perf_counter()

    schedule = BlastRadiusSchedule(
        steps=(
            BlastRadiusStep("canary_1", 1.0, min_samples=80, max_samples=1_200, soak_seconds=30.0),
            BlastRadiusStep("canary_10", 10.0, min_samples=120, max_samples=1_600, soak_seconds=60.0),
            BlastRadiusStep("canary_50", 50.0, min_samples=160, max_samples=2_000, soak_seconds=60.0),
            BlastRadiusStep("full_100", 100.0, min_samples=160, max_samples=2_000, soak_seconds=0.0),
        )
    )
    sprt_cfg = SPRTConfig(p0=0.01, p1=0.035, alpha=0.01, beta=0.05)
    guardrails = (
        GuardrailRule(
            name="latency_p95_ms",
            threshold=600.0,
            comparator="le",
            hard_rollback_threshold=1_200.0,
            consecutive_breaches_to_rollback=2,
        ),
    )

    total_batches = 0
    healthy_promoted = 0
    healthy_false_rollbacks = 0
    healthy_samples_list: list[int] = []

    for _ in range(num_simulations):
        engine = SPRTCanaryEngine(
            sprt_config=sprt_cfg, schedule=schedule, guardrails=guardrails
        )
        for _tick in range(120):
            events = _sample_binomial(rng, batch_size, 0.008)
            latency = 420.0 + rng.uniform(-30.0, 40.0)
            engine.ingest(
                CanaryObservation(
                    trials=batch_size,
                    events=events,
                    elapsed_seconds=30.0,
                    guardrails={"latency_p95_ms": latency},
                )
            )
            total_batches += 1
            if engine.is_completed or engine.is_terminated:
                break
        snap = engine.snapshot()
        healthy_samples_list.append(int(snap["total_samples"]))
        if engine.is_completed:
            healthy_promoted += 1
        elif engine.is_terminated:
            healthy_false_rollbacks += 1

    degraded_caught = 0
    degraded_samples_list: list[int] = []
    degraded_max_blast: list[float] = []

    for _ in range(num_simulations):
        engine = SPRTCanaryEngine(
            sprt_config=sprt_cfg, schedule=schedule, guardrails=guardrails
        )
        for _tick in range(120):
            events = _sample_binomial(rng, batch_size, 0.055)
            latency = 460.0 + rng.uniform(-20.0, 50.0)
            engine.ingest(
                CanaryObservation(
                    trials=batch_size,
                    events=events,
                    elapsed_seconds=30.0,
                    guardrails={"latency_p95_ms": latency},
                )
            )
            total_batches += 1
            if engine.is_completed or engine.is_terminated:
                break
        snap = engine.snapshot()
        degraded_samples_list.append(int(snap["total_samples"]))
        degraded_max_blast.append(float(snap["max_traffic_exposed"]))
        if engine.is_terminated:
            degraded_caught += 1

    # Hard guardrail circuit-breaker stress check
    freeze_caught = 0
    for _ in range(max(10, num_simulations // 4)):
        engine = SPRTCanaryEngine(
            sprt_config=sprt_cfg, schedule=schedule, guardrails=guardrails
        )
        decision = engine.ingest(
            CanaryObservation(
                trials=batch_size,
                events=0,
                elapsed_seconds=30.0,
                guardrails={"latency_p95_ms": 1_500.0},
            )
        )
        total_batches += 1
        if decision.action == GateAction.FREEZE and decision.next_traffic_percent == 0.0:
            freeze_caught += 1

    elapsed_ms = (time.perf_counter() - start) * 1000.0
    freeze_trials = max(10, num_simulations // 4)

    return {
        "benchmark": "sprt_canary_engine",
        "seed": seed,
        "num_simulations_per_scenario": num_simulations,
        "batch_size": batch_size,
        "total_batches_processed": total_batches,
        "elapsed_ms": round(elapsed_ms, 3),
        "batches_per_sec": round(total_batches / max(elapsed_ms / 1000.0, 1e-6), 1),
        "sprt_bounds": {
            "lower_bound": round(sprt_cfg.lower_bound, 4),
            "upper_bound": round(sprt_cfg.upper_bound, 4),
            "expected_samples_h0": round(sprt_cfg.expected_samples_h0, 1),
            "expected_samples_h1": round(sprt_cfg.expected_samples_h1, 1),
        },
        "healthy_scenario": {
            "true_error_rate": 0.008,
            "full_promotion_rate": round(healthy_promoted / num_simulations, 4),
            "false_rollback_rate": round(healthy_false_rollbacks / num_simulations, 4),
            "mean_total_samples": round(
                sum(healthy_samples_list) / len(healthy_samples_list), 1
            ),
        },
        "degraded_scenario": {
            "true_error_rate": 0.055,
            "auto_rollback_rate": round(degraded_caught / num_simulations, 4),
            "mean_samples_to_decision": round(
                sum(degraded_samples_list) / len(degraded_samples_list), 1
            ),
            "mean_max_blast_radius_percent": round(
                sum(degraded_max_blast) / len(degraded_max_blast), 2
            ),
        },
        "guardrail_circuit_breaker": {
            "trials": freeze_trials,
            "freeze_detection_rate": round(freeze_caught / freeze_trials, 4),
        },
    }
