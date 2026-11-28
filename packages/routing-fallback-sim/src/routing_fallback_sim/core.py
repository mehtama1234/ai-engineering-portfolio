"""Core simulation engine for multi-tier model routing with circuit breakers and latency SLOs."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass, field
from enum import Enum
import math
import random
from typing import Any


VALID_STRATEGIES = ("cost_first", "quality_first", "slo_balanced")
VALID_PRIORITIES = ("critical", "standard", "batch")


class CircuitState(str, Enum):
    """Lifecycle states of a per-tier circuit breaker."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass(frozen=True)
class ModelTier:
    """Configuration and performance profile for a single model serving tier."""

    name: str
    cost_per_1k_tokens: float
    base_latency_ms: float
    latency_jitter_ms: float
    quality_score: float
    error_rate: float = 0.01
    timeout_rate: float = 0.005
    supported_capabilities: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("ModelTier.name must be non-empty")
        if self.cost_per_1k_tokens < 0.0:
            raise ValueError("cost_per_1k_tokens must be >= 0")
        if self.base_latency_ms <= 0.0:
            raise ValueError("base_latency_ms must be > 0")
        if self.latency_jitter_ms < 0.0:
            raise ValueError("latency_jitter_ms must be >= 0")
        if not (0.0 <= self.quality_score <= 1.0):
            raise ValueError("quality_score must be within [0.0, 1.0]")
        if not (0.0 <= self.error_rate <= 1.0):
            raise ValueError("error_rate must be within [0.0, 1.0]")
        if not (0.0 <= self.timeout_rate <= 1.0):
            raise ValueError("timeout_rate must be within [0.0, 1.0]")
        if self.error_rate + self.timeout_rate > 1.0:
            raise ValueError("error_rate + timeout_rate must be <= 1.0")

    def estimate_cost_usd(self, prompt_tokens: int, output_tokens: int) -> float:
        """Compute expected USD cost for a request on this tier."""
        return ((prompt_tokens + output_tokens) / 1000.0) * self.cost_per_1k_tokens


@dataclass(frozen=True)
class FaultWindow:
    """Time-bounded degradation injected into a specific model tier."""

    tier_name: str
    start_s: float
    end_s: float
    error_rate_override: float | None = None
    timeout_rate_override: float | None = None
    latency_multiplier: float = 1.0

    def __post_init__(self) -> None:
        if not self.tier_name:
            raise ValueError("FaultWindow.tier_name must be non-empty")
        if self.end_s < self.start_s:
            raise ValueError("FaultWindow.end_s must be >= start_s")
        if self.latency_multiplier <= 0.0:
            raise ValueError("latency_multiplier must be > 0")
        if self.error_rate_override is not None and not (0.0 <= self.error_rate_override <= 1.0):
            raise ValueError("error_rate_override must be within [0.0, 1.0]")
        if self.timeout_rate_override is not None and not (0.0 <= self.timeout_rate_override <= 1.0):
            raise ValueError("timeout_rate_override must be within [0.0, 1.0]")

    def is_active(self, tier_name: str, timestamp_s: float) -> bool:
        """Return True if this fault window applies to the tier at timestamp_s."""
        return self.tier_name == tier_name and self.start_s <= timestamp_s <= self.end_s


@dataclass(frozen=True)
class CircuitBreakerConfig:
    """Thresholds controlling circuit breaker transitions."""

    failure_threshold: int = 3
    failure_rate_threshold: float = 0.5
    window_size: int = 10
    recovery_timeout_s: float = 15.0
    half_open_max_probes: int = 2

    def __post_init__(self) -> None:
        if self.failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if not (0.0 < self.failure_rate_threshold <= 1.0):
            raise ValueError("failure_rate_threshold must be within (0.0, 1.0]")
        if self.window_size < 1:
            raise ValueError("window_size must be >= 1")
        if self.recovery_timeout_s < 0.0:
            raise ValueError("recovery_timeout_s must be >= 0")
        if self.half_open_max_probes < 1:
            raise ValueError("half_open_max_probes must be >= 1")


class CircuitBreaker:
    """Deterministic sliding-window and consecutive-failure circuit breaker."""

    def __init__(self, config: CircuitBreakerConfig) -> None:
        self.config = config
        self.state: CircuitState = CircuitState.CLOSED
        self._window: deque[bool] = deque(maxlen=config.window_size)
        self._consecutive_failures: int = 0
        self._opened_at_s: float | None = None
        self._half_open_in_flight: int = 0
        self._half_open_successes: int = 0
        self.trips: int = 0

    def allow_request(self, now_s: float) -> bool:
        """Check whether a request may be sent to the protected tier at now_s."""
        if self.state is CircuitState.CLOSED:
            return True

        if self.state is CircuitState.OPEN:
            if (
                self._opened_at_s is not None
                and (now_s - self._opened_at_s) >= self.config.recovery_timeout_s
            ):
                self.state = CircuitState.HALF_OPEN
                self._half_open_in_flight = 1
                self._half_open_successes = 0
                return True
            return False

        # HALF_OPEN: allow bounded number of probe requests.
        if (self._half_open_in_flight + self._half_open_successes) < self.config.half_open_max_probes:
            self._half_open_in_flight += 1
            return True
        return False

    def record_success(self, now_s: float) -> None:
        """Record a successful tier call and update breaker state."""
        del now_s  # Reserved for future time-windowed decay.
        self._consecutive_failures = 0
        self._window.append(True)

        if self.state is CircuitState.HALF_OPEN:
            self._half_open_in_flight = max(0, self._half_open_in_flight - 1)
            self._half_open_successes += 1
            if self._half_open_successes >= self.config.half_open_max_probes:
                self.state = CircuitState.CLOSED
                self._opened_at_s = None
                self._half_open_in_flight = 0
                self._half_open_successes = 0
                self._window.clear()

    def record_failure(self, now_s: float) -> None:
        """Record a failed tier call and trip the breaker when thresholds are breached."""
        self._consecutive_failures += 1
        self._window.append(False)

        if self.state is CircuitState.HALF_OPEN:
            self._half_open_in_flight = max(0, self._half_open_in_flight - 1)
            self._trip(now_s)
            return

        if self.state is CircuitState.CLOSED:
            window_full = len(self._window) == self.config.window_size
            failure_rate = (
                sum(1 for ok in self._window if not ok) / len(self._window)
                if self._window
                else 0.0
            )
            if self._consecutive_failures >= self.config.failure_threshold or (
                window_full and failure_rate >= self.config.failure_rate_threshold
            ):
                self._trip(now_s)

    def _trip(self, now_s: float) -> None:
        self.state = CircuitState.OPEN
        self._opened_at_s = now_s
        self._half_open_in_flight = 0
        self._half_open_successes = 0
        self.trips += 1

    def snapshot(self) -> dict[str, Any]:
        """Return a JSON-serializable state snapshot."""
        return {
            "state": self.state.value,
            "consecutive_failures": self._consecutive_failures,
            "window_size": len(self._window),
            "trips": self.trips,
            "opened_at_s": self._opened_at_s,
        }


@dataclass(frozen=True)
class RoutingRequest:
    """Incoming inference request with latency SLO, quality floor, and optional cost cap."""

    request_id: str
    timestamp_s: float
    prompt_tokens: int
    expected_output_tokens: int
    latency_slo_ms: float
    min_quality: float = 0.0
    max_cost_usd: float | None = None
    required_capabilities: tuple[str, ...] = ()
    priority: str = "standard"

    def __post_init__(self) -> None:
        if not self.request_id:
            raise ValueError("request_id must be non-empty")
        if self.timestamp_s < 0.0:
            raise ValueError("timestamp_s must be >= 0")
        if self.prompt_tokens < 0 or self.expected_output_tokens < 0:
            raise ValueError("token counts must be >= 0")
        if self.latency_slo_ms <= 0.0:
            raise ValueError("latency_slo_ms must be > 0")
        if not (0.0 <= self.min_quality <= 1.0):
            raise ValueError("min_quality must be within [0.0, 1.0]")
        if self.max_cost_usd is not None and self.max_cost_usd < 0.0:
            raise ValueError("max_cost_usd must be >= 0 when provided")
        if self.priority not in VALID_PRIORITIES:
            raise ValueError(f"priority must be one of {VALID_PRIORITIES}")


@dataclass(frozen=True)
class RoutingPolicy:
    """Routing objective, cascade bounds, and circuit breaker configuration."""

    strategy: str = "slo_balanced"
    max_cascade_attempts: int = 3
    enforce_slo_on_attempt: bool = True
    trip_breaker_on_slo_breach: bool = True
    circuit_breaker: CircuitBreakerConfig = field(default_factory=CircuitBreakerConfig)

    def __post_init__(self) -> None:
        if self.strategy not in VALID_STRATEGIES:
            raise ValueError(f"strategy must be one of {VALID_STRATEGIES}")
        if self.max_cascade_attempts < 1:
            raise ValueError("max_cascade_attempts must be >= 1")


@dataclass(frozen=True)
class AttemptRecord:
    """Telemetry for a single tier evaluation or invocation within a fallback cascade."""

    tier_name: str
    status: str
    latency_ms: float
    cost_usd: float
    quality_score: float
    circuit_state_before: str
    circuit_state_after: str


@dataclass(frozen=True)
class RoutingOutcome:
    """Final routing outcome for a single request."""

    request_id: str
    succeeded: bool
    served_by: str | None
    total_latency_ms: float
    total_cost_usd: float
    quality_score: float
    slo_met: bool
    fallback_depth: int
    attempts: tuple[AttemptRecord, ...]


@dataclass(frozen=True)
class SimulationSummary:
    """Aggregated routing, SLO, cost, and circuit-breaker metrics for a simulation run."""

    strategy: str
    seed: int
    total_requests: int
    succeeded_requests: int
    failed_requests: int
    success_rate: float
    slo_met_rate: float
    fallback_rate: float
    total_cost_usd: float
    avg_cost_usd: float
    avg_quality_score: float
    latency_p50_ms: float
    latency_p95_ms: float
    latency_p99_ms: float
    tier_breakdown: dict[str, dict[str, Any]]
    outcomes: tuple[RoutingOutcome, ...] = ()

    def to_dict(self, include_outcomes: bool = False) -> dict[str, Any]:
        """Serialize summary to a deterministic JSON-compatible dictionary."""
        payload: dict[str, Any] = {
            "strategy": self.strategy,
            "seed": self.seed,
            "total_requests": self.total_requests,
            "succeeded_requests": self.succeeded_requests,
            "failed_requests": self.failed_requests,
            "success_rate": round(self.success_rate, 6),
            "slo_met_rate": round(self.slo_met_rate, 6),
            "fallback_rate": round(self.fallback_rate, 6),
            "total_cost_usd": round(self.total_cost_usd, 6),
            "avg_cost_usd": round(self.avg_cost_usd, 6),
            "avg_quality_score": round(self.avg_quality_score, 6),
            "latency_p50_ms": round(self.latency_p50_ms, 3),
            "latency_p95_ms": round(self.latency_p95_ms, 3),
            "latency_p99_ms": round(self.latency_p99_ms, 3),
            "tier_breakdown": self.tier_breakdown,
        }
        if include_outcomes:
            payload["outcomes"] = [asdict(outcome) for outcome in self.outcomes]
        return payload


def _percentile(values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile on a non-empty list of floats."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (pct / 100.0) * (len(ordered) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[low]
    weight = rank - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


class ModelRouterSimulator:
    """Deterministic simulator for multi-tier model routing with fallback cascades."""

    def __init__(
        self,
        tiers: list[ModelTier],
        policy: RoutingPolicy | None = None,
        fault_windows: list[FaultWindow] | None = None,
        seed: int = 42,
    ) -> None:
        if not tiers:
            raise ValueError("tiers must contain at least one ModelTier")
        names = [tier.name for tier in tiers]
        if len(set(names)) != len(names):
            raise ValueError("ModelTier names must be unique")

        self.tiers = list(tiers)
        self.policy = policy or RoutingPolicy()
        self.fault_windows = list(fault_windows or [])
        self.seed = seed
        self._rng = random.Random(seed)
        self._breakers: dict[str, CircuitBreaker] = {
            tier.name: CircuitBreaker(self.policy.circuit_breaker) for tier in self.tiers
        }

    def get_breaker_state(self, tier_name: str) -> CircuitState:
        """Return the current circuit breaker state for a tier."""
        return self._breakers[tier_name].state

    def _effective_tier_profile(
        self, tier: ModelTier, timestamp_s: float
    ) -> tuple[float, float, float, float]:
        """Return (base_latency_ms, jitter_ms, error_rate, timeout_rate) with active faults applied."""
        base_latency = tier.base_latency_ms
        jitter = tier.latency_jitter_ms
        error_rate = tier.error_rate
        timeout_rate = tier.timeout_rate

        for window in self.fault_windows:
            if window.is_active(tier.name, timestamp_s):
                base_latency *= window.latency_multiplier
                jitter *= window.latency_multiplier
                if window.error_rate_override is not None:
                    error_rate = window.error_rate_override
                if window.timeout_rate_override is not None:
                    timeout_rate = window.timeout_rate_override

        total_fail = error_rate + timeout_rate
        if total_fail > 1.0:
            scale = 1.0 / total_fail
            error_rate *= scale
            timeout_rate *= scale

        return base_latency, jitter, error_rate, timeout_rate

    def rank_candidates(self, request: RoutingRequest) -> list[ModelTier]:
        """Filter eligible tiers for request and rank them according to policy.strategy."""
        eligible: list[ModelTier] = []
        required = set(request.required_capabilities)
        for tier in self.tiers:
            if not required.issubset(tier.supported_capabilities):
                continue
            if tier.quality_score < request.min_quality:
                continue
            est_cost = tier.estimate_cost_usd(
                request.prompt_tokens, request.expected_output_tokens
            )
            if request.max_cost_usd is not None and est_cost > request.max_cost_usd:
                continue
            eligible.append(tier)

        if not eligible:
            return []

        if self.policy.strategy == "cost_first":
            return sorted(
                eligible,
                key=lambda t: (
                    t.estimate_cost_usd(request.prompt_tokens, request.expected_output_tokens),
                    t.base_latency_ms,
                    -t.quality_score,
                    t.name,
                ),
            )

        if self.policy.strategy == "quality_first":
            return sorted(
                eligible,
                key=lambda t: (
                    -t.quality_score,
                    t.estimate_cost_usd(request.prompt_tokens, request.expected_output_tokens),
                    t.base_latency_ms,
                    t.name,
                ),
            )

        # slo_balanced: normalize cost and latency against request SLO and blend with quality.
        max_cost = max(
            (
                t.estimate_cost_usd(request.prompt_tokens, request.expected_output_tokens)
                for t in eligible
            ),
            default=1.0,
        )
        cost_norm = max(max_cost, 1e-9)

        def _slo_score(tier: ModelTier) -> tuple[float, str]:
            est_cost = tier.estimate_cost_usd(
                request.prompt_tokens, request.expected_output_tokens
            )
            norm_cost = est_cost / cost_norm
            latency_ratio = tier.base_latency_ms / request.latency_slo_ms
            # Penalize tiers whose nominal latency already exceeds the SLO.
            slo_penalty = 0.0 if latency_ratio <= 0.85 else (latency_ratio - 0.85) * 3.0
            priority_quality_weight = 0.45 if request.priority == "critical" else 0.30
            score = (
                (1.0 - tier.quality_score) * priority_quality_weight
                + norm_cost * 0.35
                + latency_ratio * 0.35
                + slo_penalty
            )
            return (score, tier.name)

        return sorted(eligible, key=_slo_score)

    def route_request(self, request: RoutingRequest) -> RoutingOutcome:
        """Route a single request through ranked tiers with circuit breakers and fallback cascade."""
        candidates = self.rank_candidates(request)
        if not candidates:
            return RoutingOutcome(
                request_id=request.request_id,
                succeeded=False,
                served_by=None,
                total_latency_ms=0.0,
                total_cost_usd=0.0,
                quality_score=0.0,
                slo_met=False,
                fallback_depth=0,
                attempts=(),
            )

        attempts: list[AttemptRecord] = []
        total_latency_ms = 0.0
        total_cost_usd = 0.0
        invocations = 0

        for tier in candidates:
            if invocations >= self.policy.max_cascade_attempts:
                break

            remaining_slo_ms = request.latency_slo_ms - total_latency_ms
            if self.policy.enforce_slo_on_attempt and remaining_slo_ms <= 0.0:
                break

            breaker = self._breakers[tier.name]
            state_before = breaker.state.value
            if not breaker.allow_request(request.timestamp_s):
                attempts.append(
                    AttemptRecord(
                        tier_name=tier.name,
                        status="circuit_open",
                        latency_ms=0.0,
                        cost_usd=0.0,
                        quality_score=0.0,
                        circuit_state_before=state_before,
                        circuit_state_after=breaker.state.value,
                    )
                )
                continue

            invocations += 1
            base_lat, jitter, err_rate, timeout_rate = self._effective_tier_profile(
                tier, request.timestamp_s
            )
            draw = self._rng.random()

            if draw < timeout_rate:
                # Request timed out at remaining SLO or 2x nominal latency.
                attempt_latency = min(
                    max(remaining_slo_ms, 1.0),
                    base_lat * 2.0 + jitter,
                )
                # Partial prompt-processing cost on timeout.
                attempt_cost = tier.estimate_cost_usd(request.prompt_tokens, 0)
                total_latency_ms += attempt_latency
                total_cost_usd += attempt_cost
                breaker.record_failure(request.timestamp_s)
                attempts.append(
                    AttemptRecord(
                        tier_name=tier.name,
                        status="timeout",
                        latency_ms=round(attempt_latency, 3),
                        cost_usd=round(attempt_cost, 6),
                        quality_score=0.0,
                        circuit_state_before=state_before,
                        circuit_state_after=breaker.state.value,
                    )
                )
                continue

            if draw < (timeout_rate + err_rate):
                # Fast-fail error (e.g. HTTP 500/503/429).
                attempt_latency = max(5.0, base_lat * 0.25)
                total_latency_ms += attempt_latency
                breaker.record_failure(request.timestamp_s)
                attempts.append(
                    AttemptRecord(
                        tier_name=tier.name,
                        status="error",
                        latency_ms=round(attempt_latency, 3),
                        cost_usd=0.0,
                        quality_score=0.0,
                        circuit_state_before=state_before,
                        circuit_state_after=breaker.state.value,
                    )
                )
                continue

            # Compute deterministic latency sample using triangular distribution around base_lat.
            if jitter > 0.0:
                low = max(1.0, base_lat - jitter)
                high = base_lat + jitter * 1.5
                attempt_latency = self._rng.triangular(low, high, base_lat)
            else:
                attempt_latency = base_lat

            attempt_cost = tier.estimate_cost_usd(
                request.prompt_tokens, request.expected_output_tokens
            )
            total_latency_ms += attempt_latency
            total_cost_usd += attempt_cost

            if self.policy.enforce_slo_on_attempt and total_latency_ms > request.latency_slo_ms:
                if self.policy.trip_breaker_on_slo_breach:
                    breaker.record_failure(request.timestamp_s)
                else:
                    breaker.record_success(request.timestamp_s)
                attempts.append(
                    AttemptRecord(
                        tier_name=tier.name,
                        status="slo_breach",
                        latency_ms=round(attempt_latency, 3),
                        cost_usd=round(attempt_cost, 6),
                        quality_score=0.0,
                        circuit_state_before=state_before,
                        circuit_state_after=breaker.state.value,
                    )
                )
                continue

            breaker.record_success(request.timestamp_s)
            attempts.append(
                AttemptRecord(
                    tier_name=tier.name,
                    status="success",
                    latency_ms=round(attempt_latency, 3),
                    cost_usd=round(attempt_cost, 6),
                    quality_score=tier.quality_score,
                    circuit_state_before=state_before,
                    circuit_state_after=breaker.state.value,
                )
            )
            return RoutingOutcome(
                request_id=request.request_id,
                succeeded=True,
                served_by=tier.name,
                total_latency_ms=round(total_latency_ms, 3),
                total_cost_usd=round(total_cost_usd, 6),
                quality_score=tier.quality_score,
                slo_met=total_latency_ms <= request.latency_slo_ms,
                fallback_depth=max(0, len(attempts) - 1),
                attempts=tuple(attempts),
            )

        return RoutingOutcome(
            request_id=request.request_id,
            succeeded=False,
            served_by=None,
            total_latency_ms=round(total_latency_ms, 3),
            total_cost_usd=round(total_cost_usd, 6),
            quality_score=0.0,
            slo_met=False,
            fallback_depth=max(0, len(attempts) - 1),
            attempts=tuple(attempts),
        )

    def run(self, requests: list[RoutingRequest]) -> SimulationSummary:
        """Run a full sequence of requests in timestamp order and aggregate metrics."""
        ordered_requests = sorted(requests, key=lambda r: (r.timestamp_s, r.request_id))
        outcomes = [self.route_request(req) for req in ordered_requests]

        total = len(outcomes)
        succeeded = [o for o in outcomes if o.succeeded]
        failed = total - len(succeeded)
        slo_met_count = sum(1 for o in succeeded if o.slo_met)
        fallback_count = sum(1 for o in succeeded if o.fallback_depth > 0)
        total_cost = sum(o.total_cost_usd for o in outcomes)
        avg_cost = total_cost / total if total else 0.0
        avg_quality = (
            sum(o.quality_score for o in succeeded) / len(succeeded) if succeeded else 0.0
        )
        latencies = [o.total_latency_ms for o in outcomes if o.total_latency_ms > 0.0]

        tier_stats: dict[str, dict[str, Any]] = {
            tier.name: {
                "attempts": 0,
                "successes": 0,
                "errors": 0,
                "timeouts": 0,
                "slo_breaches": 0,
                "circuit_open_skips": 0,
                "cost_usd": 0.0,
                "final_circuit_state": self._breakers[tier.name].state.value,
                "circuit_trips": self._breakers[tier.name].trips,
            }
            for tier in self.tiers
        }

        for outcome in outcomes:
            for attempt in outcome.attempts:
                stats = tier_stats[attempt.tier_name]
                if attempt.status == "circuit_open":
                    stats["circuit_open_skips"] += 1
                else:
                    stats["attempts"] += 1
                    stats["cost_usd"] += attempt.cost_usd
                    if attempt.status == "success":
                        stats["successes"] += 1
                    elif attempt.status == "error":
                        stats["errors"] += 1
                    elif attempt.status == "timeout":
                        stats["timeouts"] += 1
                    elif attempt.status == "slo_breach":
                        stats["slo_breaches"] += 1

        for tier in self.tiers:
            tier_stats[tier.name]["cost_usd"] = round(tier_stats[tier.name]["cost_usd"], 6)
            tier_stats[tier.name]["final_circuit_state"] = self._breakers[tier.name].state.value
            tier_stats[tier.name]["circuit_trips"] = self._breakers[tier.name].trips

        return SimulationSummary(
            strategy=self.policy.strategy,
            seed=self.seed,
            total_requests=total,
            succeeded_requests=len(succeeded),
            failed_requests=failed,
            success_rate=(len(succeeded) / total) if total else 0.0,
            slo_met_rate=(slo_met_count / total) if total else 0.0,
            fallback_rate=(fallback_count / len(succeeded)) if succeeded else 0.0,
            total_cost_usd=total_cost,
            avg_cost_usd=avg_cost,
            avg_quality_score=avg_quality,
            latency_p50_ms=_percentile(latencies, 50.0),
            latency_p95_ms=_percentile(latencies, 95.0),
            latency_p99_ms=_percentile(latencies, 99.0),
            tier_breakdown=tier_stats,
            outcomes=tuple(outcomes),
        )


def build_demo_scenario(
    num_requests: int = 60,
    strategy: str = "slo_balanced",
    seed: int = 42,
) -> tuple[list[ModelTier], RoutingPolicy, list[FaultWindow], list[RoutingRequest]]:
    """Construct a realistic 3-tier routing scenario with a mid-run primary tier outage."""
    if num_requests < 1:
        raise ValueError("num_requests must be >= 1")

    tiers = [
        ModelTier(
            name="frontier-xl",
            cost_per_1k_tokens=0.015,
            base_latency_ms=420.0,
            latency_jitter_ms=90.0,
            quality_score=0.95,
            error_rate=0.01,
            timeout_rate=0.005,
            supported_capabilities=("chat", "json", "reasoning"),
        ),
        ModelTier(
            name="balanced-pro",
            cost_per_1k_tokens=0.004,
            base_latency_ms=210.0,
            latency_jitter_ms=45.0,
            quality_score=0.86,
            error_rate=0.015,
            timeout_rate=0.005,
            supported_capabilities=("chat", "json", "reasoning"),
        ),
        ModelTier(
            name="fast-mini",
            cost_per_1k_tokens=0.0008,
            base_latency_ms=85.0,
            latency_jitter_ms=20.0,
            quality_score=0.76,
            error_rate=0.005,
            timeout_rate=0.002,
            supported_capabilities=("chat", "json"),
        ),
    ]

    policy = RoutingPolicy(
        strategy=strategy,
        max_cascade_attempts=3,
        enforce_slo_on_attempt=True,
        trip_breaker_on_slo_breach=True,
        circuit_breaker=CircuitBreakerConfig(
            failure_threshold=3,
            failure_rate_threshold=0.5,
            window_size=8,
            recovery_timeout_s=12.0,
            half_open_max_probes=2,
        ),
    )

    # Inject a brownout on balanced-pro and an outage on frontier-xl mid-run.
    fault_windows = [
        FaultWindow(
            tier_name="frontier-xl",
            start_s=12.0,
            end_s=32.0,
            error_rate_override=0.85,
            timeout_rate_override=0.10,
            latency_multiplier=2.2,
        ),
        FaultWindow(
            tier_name="balanced-pro",
            start_s=20.0,
            end_s=30.0,
            error_rate_override=0.35,
            latency_multiplier=1.8,
        ),
    ]

    rng = random.Random(seed)
    requests: list[RoutingRequest] = []
    for idx in range(num_requests):
        is_critical = idx % 5 == 0
        requires_reasoning = idx % 4 == 0
        requests.append(
            RoutingRequest(
                request_id=f"req-{idx + 1:04d}",
                timestamp_s=float(idx),
                prompt_tokens=rng.randint(200, 1400),
                expected_output_tokens=rng.randint(100, 500),
                latency_slo_ms=650.0 if is_critical else 900.0,
                min_quality=0.85 if is_critical else 0.72,
                max_cost_usd=None if is_critical else 0.025,
                required_capabilities=("chat", "reasoning") if requires_reasoning else ("chat",),
                priority="critical" if is_critical else "standard",
            )
        )

    return tiers, policy, fault_windows, requests
