"""Production-grade extensions: EWMA circuit breakers, hedged requests, shadow mirroring, and benchmarking."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import random
import time
from typing import Any

from routing_fallback_sim.core import (
    AttemptRecord,
    CircuitState,
    FaultWindow,
    ModelRouterSimulator,
    ModelTier,
    RoutingOutcome,
    RoutingPolicy,
    RoutingRequest,
    _percentile,
    build_demo_scenario,
)


@dataclass(frozen=True)
class EwmaBreakerConfig:
    """Configuration for an EWMA latency and error-rate circuit breaker."""

    alpha: float = 0.25
    error_rate_threshold: float = 0.25
    latency_threshold_ms: float = 800.0
    min_samples: int = 4
    consecutive_failure_threshold: int = 5
    recovery_timeout_s: float = 15.0
    half_open_max_probes: int = 2
    half_open_decay_reset: float = 0.5

    def __post_init__(self) -> None:
        if not (0.0 < self.alpha <= 1.0):
            raise ValueError("alpha must be within (0.0, 1.0]")
        if not (0.0 < self.error_rate_threshold <= 1.0):
            raise ValueError("error_rate_threshold must be within (0.0, 1.0]")
        if self.latency_threshold_ms <= 0.0:
            raise ValueError("latency_threshold_ms must be > 0")
        if self.min_samples < 1:
            raise ValueError("min_samples must be >= 1")
        if self.consecutive_failure_threshold < 1:
            raise ValueError("consecutive_failure_threshold must be >= 1")
        if self.recovery_timeout_s < 0.0:
            raise ValueError("recovery_timeout_s must be >= 0")
        if self.half_open_max_probes < 1:
            raise ValueError("half_open_max_probes must be >= 1")
        if not (0.0 <= self.half_open_decay_reset <= 1.0):
            raise ValueError("half_open_decay_reset must be within [0.0, 1.0]")


class EwmaCircuitBreaker:
    """Circuit breaker driven by exponentially weighted moving averages of error rate and latency."""

    def __init__(self, config: EwmaBreakerConfig | None = None) -> None:
        self.config = config or EwmaBreakerConfig()
        self.state: CircuitState = CircuitState.CLOSED
        self.ewma_error_rate: float = 0.0
        self.ewma_latency_ms: float = 0.0
        self.samples: int = 0
        self.consecutive_failures: int = 0
        self.trips: int = 0
        self.error_trips: int = 0
        self.latency_trips: int = 0
        self._opened_at_s: float | None = None
        self._half_open_in_flight: int = 0
        self._half_open_successes: int = 0

    def allow_request(self, now_s: float) -> bool:
        """Return True if a request may proceed to the protected tier at now_s."""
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

        if (self._half_open_in_flight + self._half_open_successes) < self.config.half_open_max_probes:
            self._half_open_in_flight += 1
            return True
        return False

    def record_outcome(self, now_s: float, *, latency_ms: float, failed: bool) -> None:
        """Update EWMA error-rate and latency estimates and transition breaker state."""
        if latency_ms < 0.0:
            raise ValueError("latency_ms must be >= 0")

        err_val = 1.0 if failed else 0.0
        if self.samples == 0:
            self.ewma_error_rate = err_val
            self.ewma_latency_ms = latency_ms
        else:
            a = self.config.alpha
            self.ewma_error_rate = a * err_val + (1.0 - a) * self.ewma_error_rate
            self.ewma_latency_ms = a * latency_ms + (1.0 - a) * self.ewma_latency_ms

        self.samples += 1
        if failed:
            self.consecutive_failures += 1
        else:
            self.consecutive_failures = 0

        if self.state is CircuitState.HALF_OPEN:
            self._half_open_in_flight = max(0, self._half_open_in_flight - 1)
            if failed:
                self._trip(now_s, reason="error")
                return
            if latency_ms >= self.config.latency_threshold_ms:
                self._trip(now_s, reason="latency")
                return
            self._half_open_successes += 1
            if self._half_open_successes >= self.config.half_open_max_probes:
                self.state = CircuitState.CLOSED
                self._opened_at_s = None
                self._half_open_in_flight = 0
                self._half_open_successes = 0
                decay = self.config.half_open_decay_reset
                self.ewma_error_rate *= decay
                self.ewma_latency_ms = min(
                    self.ewma_latency_ms,
                    self.config.latency_threshold_ms * decay,
                )
            return

        if self.state is CircuitState.CLOSED:
            if self.consecutive_failures >= self.config.consecutive_failure_threshold:
                self._trip(now_s, reason="error")
                return
            if self.samples >= self.config.min_samples:
                if self.ewma_error_rate >= self.config.error_rate_threshold:
                    self._trip(now_s, reason="error")
                elif self.ewma_latency_ms >= self.config.latency_threshold_ms:
                    self._trip(now_s, reason="latency")

    def _trip(self, now_s: float, *, reason: str) -> None:
        self.state = CircuitState.OPEN
        self._opened_at_s = now_s
        self._half_open_in_flight = 0
        self._half_open_successes = 0
        self.trips += 1
        if reason == "latency":
            self.latency_trips += 1
        else:
            self.error_trips += 1

    def snapshot(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot of EWMA breaker telemetry."""
        return {
            "state": self.state.value,
            "ewma_error_rate": round(self.ewma_error_rate, 6),
            "ewma_latency_ms": round(self.ewma_latency_ms, 3),
            "samples": self.samples,
            "consecutive_failures": self.consecutive_failures,
            "trips": self.trips,
            "error_trips": self.error_trips,
            "latency_trips": self.latency_trips,
            "opened_at_s": self._opened_at_s,
        }


@dataclass(frozen=True)
class HedgePolicy:
    """Configuration for hedged tail-latency requests with a storm-protection budget."""

    enabled: bool = True
    hedge_delay_ms: float = 150.0
    max_hedges: int = 1
    hedge_budget_ratio: float = 0.25
    min_remaining_slo_ms: float = 20.0
    allow_same_tier_hedge: bool = False

    def __post_init__(self) -> None:
        if self.hedge_delay_ms < 0.0:
            raise ValueError("hedge_delay_ms must be >= 0")
        if self.max_hedges < 1:
            raise ValueError("max_hedges must be >= 1")
        if not (0.0 < self.hedge_budget_ratio <= 1.0):
            raise ValueError("hedge_budget_ratio must be within (0.0, 1.0]")
        if self.min_remaining_slo_ms < 0.0:
            raise ValueError("min_remaining_slo_ms must be >= 0")


@dataclass(frozen=True)
class HedgeRecord:
    """Telemetry for a single hedged tail-latency invocation."""

    request_id: str
    primary_tier: str
    hedge_tier: str
    primary_latency_ms: float
    hedge_started_at_ms: float
    hedge_finish_ms: float
    winner: str
    latency_saved_ms: float
    extra_cost_usd: float


@dataclass(frozen=True)
class ShadowMirrorConfig:
    """Configuration for asynchronous shadow-traffic mirroring to a candidate tier."""

    target_tier: str
    sample_rate: float = 0.25
    mirror_on_primary_failure: bool = False
    max_shadow_cost_usd: float | None = None

    def __post_init__(self) -> None:
        if not self.target_tier or not self.target_tier.strip():
            raise ValueError("target_tier must be non-empty")
        if not (0.0 <= self.sample_rate <= 1.0):
            raise ValueError("sample_rate must be within [0.0, 1.0]")
        if self.max_shadow_cost_usd is not None and self.max_shadow_cost_usd < 0.0:
            raise ValueError("max_shadow_cost_usd must be >= 0 when provided")


@dataclass(frozen=True)
class ShadowMirrorRecord:
    """Telemetry comparing a shadow-mirrored execution against the primary outcome."""

    request_id: str
    primary_tier: str | None
    shadow_tier: str
    shadow_status: str
    shadow_latency_ms: float
    shadow_cost_usd: float
    shadow_quality_score: float
    latency_delta_ms: float
    quality_delta: float


@dataclass(frozen=True)
class ShadowTrafficReport:
    """Aggregated shadow-traffic mirroring metrics."""

    target_tier: str
    total_mirrored: int
    shadow_successes: int
    shadow_failures: int
    shadow_skipped: int
    total_shadow_cost_usd: float
    avg_latency_delta_ms: float
    avg_quality_delta: float
    shadow_p95_latency_ms: float
    records: tuple[ShadowMirrorRecord, ...] = ()

    def to_dict(self, include_records: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "target_tier": self.target_tier,
            "total_mirrored": self.total_mirrored,
            "shadow_successes": self.shadow_successes,
            "shadow_failures": self.shadow_failures,
            "shadow_skipped": self.shadow_skipped,
            "total_shadow_cost_usd": round(self.total_shadow_cost_usd, 6),
            "avg_latency_delta_ms": round(self.avg_latency_delta_ms, 3),
            "avg_quality_delta": round(self.avg_quality_delta, 6),
            "shadow_p95_latency_ms": round(self.shadow_p95_latency_ms, 3),
        }
        if include_records:
            payload["records"] = [asdict(r) for r in self.records]
        return payload


@dataclass(frozen=True)
class ResilientSimulationSummary:
    """Aggregated metrics for a simulation using EWMA breakers, hedging, and shadow mirroring."""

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
    ewma_breakers: dict[str, dict[str, Any]]
    hedge_stats: dict[str, Any]
    shadow_report: ShadowTrafficReport | None
    outcomes: tuple[RoutingOutcome, ...] = ()
    hedge_records: tuple[HedgeRecord, ...] = ()

    def to_dict(self, include_details: bool = False) -> dict[str, Any]:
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
            "ewma_breakers": self.ewma_breakers,
            "hedge_stats": self.hedge_stats,
            "shadow_report": (
                self.shadow_report.to_dict(include_records=include_details)
                if self.shadow_report is not None
                else None
            ),
        }
        if include_details:
            payload["outcomes"] = [asdict(o) for o in self.outcomes]
            payload["hedge_records"] = [asdict(h) for h in self.hedge_records]
        return payload


class ResilientRouterSimulator:
    """Extended router simulator with EWMA circuit breakers, hedged requests, and shadow mirroring."""

    def __init__(
        self,
        tiers: list[ModelTier],
        policy: RoutingPolicy | None = None,
        fault_windows: list[FaultWindow] | None = None,
        ewma_config: EwmaBreakerConfig | None = None,
        hedge_policy: HedgePolicy | None = None,
        shadow_config: ShadowMirrorConfig | None = None,
        seed: int = 42,
    ) -> None:
        if not tiers:
            raise ValueError("tiers must contain at least one ModelTier")
        names = [t.name for t in tiers]
        if len(set(names)) != len(names):
            raise ValueError("ModelTier names must be unique")

        self.tiers = list(tiers)
        self._tier_by_name = {t.name: t for t in self.tiers}
        self.policy = policy or RoutingPolicy()
        self.fault_windows = list(fault_windows or [])
        self.ewma_config = ewma_config or EwmaBreakerConfig()
        self.hedge_policy = hedge_policy
        self.shadow_config = shadow_config
        self.seed = seed

        if shadow_config is not None and shadow_config.target_tier not in self._tier_by_name:
            raise ValueError(f"shadow target_tier '{shadow_config.target_tier}' not found in tiers")

        self._rng = random.Random(seed)
        self._shadow_rng = random.Random(seed ^ 0x5A5A5A5A)
        self._ranker = ModelRouterSimulator(
            tiers=self.tiers,
            policy=self.policy,
            fault_windows=self.fault_windows,
            seed=seed,
        )
        self._breakers: dict[str, EwmaCircuitBreaker] = {
            t.name: EwmaCircuitBreaker(self.ewma_config) for t in self.tiers
        }

        self._total_seen: int = 0
        self._hedges_triggered: int = 0
        self._hedge_wins: int = 0
        self._hedge_budget_throttled: int = 0
        self._hedge_records: list[HedgeRecord] = []
        self._shadow_records: list[ShadowMirrorRecord] = []

    def get_breaker(self, tier_name: str) -> EwmaCircuitBreaker:
        """Return the EWMA circuit breaker for a given tier."""
        return self._breakers[tier_name]

    def _simulate_invocation(
        self,
        tier: ModelTier,
        request: RoutingRequest,
        remaining_slo_ms: float,
        rng: random.Random,
    ) -> tuple[str, float, float, float]:
        """Simulate a single tier call returning (status, latency_ms, cost_usd, quality_score)."""
        base_lat, jitter, err_rate, timeout_rate = self._ranker._effective_tier_profile(
            tier, request.timestamp_s
        )
        draw = rng.random()

        if draw < timeout_rate:
            latency = min(max(remaining_slo_ms, 1.0), base_lat * 2.0 + jitter)
            cost = tier.estimate_cost_usd(request.prompt_tokens, 0)
            return "timeout", latency, cost, 0.0

        if draw < (timeout_rate + err_rate):
            latency = max(5.0, base_lat * 0.25)
            return "error", latency, 0.0, 0.0

        if jitter > 0.0:
            low = max(1.0, base_lat - jitter)
            high = base_lat + jitter * 1.5
            latency = rng.triangular(low, high, base_lat)
        else:
            latency = base_lat

        cost = tier.estimate_cost_usd(request.prompt_tokens, request.expected_output_tokens)
        return "success", latency, cost, tier.quality_score

    def _can_hedge(self, remaining_slo_ms: float) -> bool:
        if self.hedge_policy is None or not self.hedge_policy.enabled:
            return False
        if remaining_slo_ms < self.hedge_policy.min_remaining_slo_ms:
            return False
        allowed_hedges = max(1, int(self._total_seen * self.hedge_policy.hedge_budget_ratio))
        if self._hedges_triggered >= allowed_hedges:
            self._hedge_budget_throttled += 1
            return False
        return True

    def _maybe_mirror_shadow(
        self,
        request: RoutingRequest,
        primary_outcome: RoutingOutcome,
    ) -> None:
        cfg = self.shadow_config
        if cfg is None:
            return
        if not primary_outcome.succeeded and not cfg.mirror_on_primary_failure:
            return
        if self._shadow_rng.random() >= cfg.sample_rate:
            return

        shadow_tier = self._tier_by_name[cfg.target_tier]
        est_cost = shadow_tier.estimate_cost_usd(
            request.prompt_tokens, request.expected_output_tokens
        )
        if cfg.max_shadow_cost_usd is not None and est_cost > cfg.max_shadow_cost_usd:
            self._shadow_records.append(
                ShadowMirrorRecord(
                    request_id=request.request_id,
                    primary_tier=primary_outcome.served_by,
                    shadow_tier=shadow_tier.name,
                    shadow_status="skipped_budget",
                    shadow_latency_ms=0.0,
                    shadow_cost_usd=0.0,
                    shadow_quality_score=0.0,
                    latency_delta_ms=0.0,
                    quality_delta=0.0,
                )
            )
            return

        shadow_breaker = self._breakers[shadow_tier.name]
        if shadow_breaker.state is CircuitState.OPEN:
            self._shadow_records.append(
                ShadowMirrorRecord(
                    request_id=request.request_id,
                    primary_tier=primary_outcome.served_by,
                    shadow_tier=shadow_tier.name,
                    shadow_status="circuit_open",
                    shadow_latency_ms=0.0,
                    shadow_cost_usd=0.0,
                    shadow_quality_score=0.0,
                    latency_delta_ms=0.0,
                    quality_delta=0.0,
                )
            )
            return

        status, latency, cost, quality = self._simulate_invocation(
            shadow_tier, request, request.latency_slo_ms, self._shadow_rng
        )
        self._shadow_records.append(
            ShadowMirrorRecord(
                request_id=request.request_id,
                primary_tier=primary_outcome.served_by,
                shadow_tier=shadow_tier.name,
                shadow_status=status,
                shadow_latency_ms=round(latency, 3),
                shadow_cost_usd=round(cost, 6),
                shadow_quality_score=quality,
                latency_delta_ms=round(latency - primary_outcome.total_latency_ms, 3),
                quality_delta=round(quality - primary_outcome.quality_score, 6),
            )
        )

    def route_request(self, request: RoutingRequest) -> RoutingOutcome:
        """Route a single request with EWMA circuit breakers, tail-latency hedging, and shadow mirroring."""
        self._total_seen += 1
        candidates = self._ranker.rank_candidates(request)
        if not candidates:
            outcome = RoutingOutcome(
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
            self._maybe_mirror_shadow(request, outcome)
            return outcome

        attempts: list[AttemptRecord] = []
        total_latency_ms = 0.0
        total_cost_usd = 0.0
        invocations = 0

        for idx, tier in enumerate(candidates):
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
            p_status, p_latency, p_cost, p_quality = self._simulate_invocation(
                tier, request, remaining_slo_ms, self._rng
            )

            # Check whether to launch a hedged request if primary exceeds hedge_delay_ms.
            hedge_won = False
            if (
                self.hedge_policy is not None
                and self.hedge_policy.enabled
                and p_latency > self.hedge_policy.hedge_delay_ms
                and self._can_hedge(remaining_slo_ms - self.hedge_policy.hedge_delay_ms)
            ):
                healthy_alts = [
                    alt
                    for alt in candidates
                    if alt.name != tier.name
                    and self._breakers[alt.name].state is not CircuitState.OPEN
                ]
                hedge_tier: ModelTier | None = None
                for alt in sorted(healthy_alts, key=lambda t: (t.base_latency_ms, t.name)):
                    if self._breakers[alt.name].allow_request(request.timestamp_s):
                        hedge_tier = alt
                        break
                if hedge_tier is None and self.hedge_policy.allow_same_tier_hedge:
                    hedge_tier = tier

                if hedge_tier is not None:
                    self._hedges_triggered += 1
                    h_breaker = self._breakers[hedge_tier.name]
                    h_state_before = h_breaker.state.value
                    hedge_delay = self.hedge_policy.hedge_delay_ms
                    h_rem_slo = max(1.0, remaining_slo_ms - hedge_delay)
                    h_status, h_latency, h_cost, h_quality = self._simulate_invocation(
                        hedge_tier, request, h_rem_slo, self._rng
                    )
                    h_finish_ms = hedge_delay + h_latency

                    # Record outcomes on both breakers.
                    breaker.record_outcome(
                        request.timestamp_s,
                        latency_ms=p_latency,
                        failed=(p_status != "success"),
                    )
                    h_breaker.record_outcome(
                        request.timestamp_s,
                        latency_ms=h_latency,
                        failed=(h_status != "success"),
                    )

                    # Determine race winner.
                    p_ok = p_status == "success"
                    h_ok = h_status == "success"
                    if h_ok and (not p_ok or h_finish_ms < p_latency):
                        winner = "hedge"
                        hedge_won = True
                        self._hedge_wins += 1
                        effective_latency = h_finish_ms
                        latency_saved = max(0.0, p_latency - h_finish_ms)
                        win_tier = hedge_tier
                        win_quality = h_quality
                    elif p_ok:
                        winner = "primary"
                        effective_latency = p_latency
                        latency_saved = 0.0
                        win_tier = tier
                        win_quality = p_quality
                    else:
                        winner = "none"
                        effective_latency = min(p_latency, h_finish_ms)
                        latency_saved = 0.0
                        win_tier = tier
                        win_quality = 0.0

                    total_cost_usd += p_cost + h_cost
                    total_latency_ms += effective_latency

                    self._hedge_records.append(
                        HedgeRecord(
                            request_id=request.request_id,
                            primary_tier=tier.name,
                            hedge_tier=hedge_tier.name,
                            primary_latency_ms=round(p_latency, 3),
                            hedge_started_at_ms=round(hedge_delay, 3),
                            hedge_finish_ms=round(h_finish_ms, 3),
                            winner=winner,
                            latency_saved_ms=round(latency_saved, 3),
                            extra_cost_usd=round(h_cost, 6),
                        )
                    )

                    attempts.append(
                        AttemptRecord(
                            tier_name=tier.name,
                            status=p_status if not hedge_won else "hedged_lost",
                            latency_ms=round(p_latency, 3),
                            cost_usd=round(p_cost, 6),
                            quality_score=p_quality if winner == "primary" else 0.0,
                            circuit_state_before=state_before,
                            circuit_state_after=breaker.state.value,
                        )
                    )
                    attempts.append(
                        AttemptRecord(
                            tier_name=hedge_tier.name,
                            status="hedge_win" if hedge_won else h_status,
                            latency_ms=round(h_latency, 3),
                            cost_usd=round(h_cost, 6),
                            quality_score=h_quality if hedge_won else 0.0,
                            circuit_state_before=h_state_before,
                            circuit_state_after=h_breaker.state.value,
                        )
                    )

                    if winner != "none":
                        slo_met = total_latency_ms <= request.latency_slo_ms
                        if self.policy.enforce_slo_on_attempt and not slo_met:
                            continue
                        outcome = RoutingOutcome(
                            request_id=request.request_id,
                            succeeded=True,
                            served_by=win_tier.name,
                            total_latency_ms=round(total_latency_ms, 3),
                            total_cost_usd=round(total_cost_usd, 6),
                            quality_score=win_quality,
                            slo_met=slo_met,
                            fallback_depth=max(0, len(attempts) - 1),
                            attempts=tuple(attempts),
                        )
                        self._maybe_mirror_shadow(request, outcome)
                        return outcome
                    continue

            # Standard non-hedged path.
            total_latency_ms += p_latency
            total_cost_usd += p_cost

            if p_status != "success":
                breaker.record_outcome(request.timestamp_s, latency_ms=p_latency, failed=True)
                attempts.append(
                    AttemptRecord(
                        tier_name=tier.name,
                        status=p_status,
                        latency_ms=round(p_latency, 3),
                        cost_usd=round(p_cost, 6),
                        quality_score=0.0,
                        circuit_state_before=state_before,
                        circuit_state_after=breaker.state.value,
                    )
                )
                continue

            if self.policy.enforce_slo_on_attempt and total_latency_ms > request.latency_slo_ms:
                breaker.record_outcome(
                    request.timestamp_s,
                    latency_ms=p_latency,
                    failed=self.policy.trip_breaker_on_slo_breach,
                )
                attempts.append(
                    AttemptRecord(
                        tier_name=tier.name,
                        status="slo_breach",
                        latency_ms=round(p_latency, 3),
                        cost_usd=round(p_cost, 6),
                        quality_score=0.0,
                        circuit_state_before=state_before,
                        circuit_state_after=breaker.state.value,
                    )
                )
                continue

            breaker.record_outcome(request.timestamp_s, latency_ms=p_latency, failed=False)
            attempts.append(
                AttemptRecord(
                    tier_name=tier.name,
                    status="success",
                    latency_ms=round(p_latency, 3),
                    cost_usd=round(p_cost, 6),
                    quality_score=p_quality,
                    circuit_state_before=state_before,
                    circuit_state_after=breaker.state.value,
                )
            )
            outcome = RoutingOutcome(
                request_id=request.request_id,
                succeeded=True,
                served_by=tier.name,
                total_latency_ms=round(total_latency_ms, 3),
                total_cost_usd=round(total_cost_usd, 6),
                quality_score=p_quality,
                slo_met=total_latency_ms <= request.latency_slo_ms,
                fallback_depth=max(0, len(attempts) - 1),
                attempts=tuple(attempts),
            )
            self._maybe_mirror_shadow(request, outcome)
            return outcome

        outcome = RoutingOutcome(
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
        self._maybe_mirror_shadow(request, outcome)
        return outcome

    def _build_shadow_report(self) -> ShadowTrafficReport | None:
        if self.shadow_config is None:
            return None
        recs = self._shadow_records
        successes = [r for r in recs if r.shadow_status == "success"]
        skipped = [r for r in recs if r.shadow_status in ("skipped_budget", "circuit_open")]
        failures = len(recs) - len(successes) - len(skipped)
        total_cost = sum(r.shadow_cost_usd for r in recs)
        lat_deltas = [r.latency_delta_ms for r in successes]
        qual_deltas = [r.quality_delta for r in successes]
        shadow_lats = [r.shadow_latency_ms for r in successes]
        return ShadowTrafficReport(
            target_tier=self.shadow_config.target_tier,
            total_mirrored=len(recs),
            shadow_successes=len(successes),
            shadow_failures=failures,
            shadow_skipped=len(skipped),
            total_shadow_cost_usd=total_cost,
            avg_latency_delta_ms=(sum(lat_deltas) / len(lat_deltas)) if lat_deltas else 0.0,
            avg_quality_delta=(sum(qual_deltas) / len(qual_deltas)) if qual_deltas else 0.0,
            shadow_p95_latency_ms=_percentile(shadow_lats, 95.0),
            records=tuple(recs),
        )

    def run(self, requests: list[RoutingRequest]) -> ResilientSimulationSummary:
        """Run all requests in timestamp order and aggregate resilient routing telemetry."""
        ordered = sorted(requests, key=lambda r: (r.timestamp_s, r.request_id))
        outcomes = [self.route_request(req) for req in ordered]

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

        total_saved = sum(h.latency_saved_ms for h in self._hedge_records)
        extra_hedge_cost = sum(h.extra_cost_usd for h in self._hedge_records)
        hedge_stats = {
            "hedges_triggered": self._hedges_triggered,
            "hedge_wins": self._hedge_wins,
            "hedge_budget_throttled": self._hedge_budget_throttled,
            "total_latency_saved_ms": round(total_saved, 3),
            "avg_latency_saved_ms": round(
                (total_saved / self._hedge_wins) if self._hedge_wins else 0.0, 3
            ),
            "extra_hedge_cost_usd": round(extra_hedge_cost, 6),
        }

        return ResilientSimulationSummary(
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
            ewma_breakers={
                name: brk.snapshot() for name, brk in self._breakers.items()
            },
            hedge_stats=hedge_stats,
            shadow_report=self._build_shadow_report(),
            outcomes=tuple(outcomes),
            hedge_records=tuple(self._hedge_records),
        )


def run_benchmark(num_requests: int = 800, seed: int = 42) -> dict[str, Any]:
    """Run a fast, deterministic scale benchmark comparing baseline vs resilient routing."""
    if num_requests < 1:
        raise ValueError("num_requests must be >= 1")

    tiers, policy, faults, requests = build_demo_scenario(
        num_requests=num_requests,
        strategy="slo_balanced",
        seed=seed,
    )

    t0 = time.perf_counter()
    baseline_sim = ModelRouterSimulator(
        tiers=tiers,
        policy=policy,
        fault_windows=faults,
        seed=seed,
    )
    baseline = baseline_sim.run(requests)

    resilient_sim = ResilientRouterSimulator(
        tiers=tiers,
        policy=policy,
        fault_windows=faults,
        ewma_config=EwmaBreakerConfig(
            alpha=0.25,
            error_rate_threshold=0.25,
            latency_threshold_ms=650.0,
            min_samples=4,
            recovery_timeout_s=12.0,
        ),
        hedge_policy=HedgePolicy(
            enabled=True,
            hedge_delay_ms=160.0,
            hedge_budget_ratio=0.30,
        ),
        shadow_config=ShadowMirrorConfig(
            target_tier="fast-mini",
            sample_rate=0.20,
            max_shadow_cost_usd=0.01,
        ),
        seed=seed,
    )
    resilient = resilient_sim.run(requests)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    total_ops = num_requests * 2
    throughput_rps = (total_ops / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0

    ewma_trips = sum(b["trips"] for b in resilient.ewma_breakers.values())
    shadow_mirrored = (
        resilient.shadow_report.total_mirrored if resilient.shadow_report is not None else 0
    )

    return {
        "benchmark": "routing_fallback_sim",
        "num_requests": num_requests,
        "seed": seed,
        "elapsed_ms": round(elapsed_ms, 3),
        "throughput_rps": round(throughput_rps, 1),
        "baseline": {
            "success_rate": round(baseline.success_rate, 6),
            "slo_met_rate": round(baseline.slo_met_rate, 6),
            "latency_p95_ms": round(baseline.latency_p95_ms, 3),
            "latency_p99_ms": round(baseline.latency_p99_ms, 3),
            "total_cost_usd": round(baseline.total_cost_usd, 6),
        },
        "resilient": {
            "success_rate": round(resilient.success_rate, 6),
            "slo_met_rate": round(resilient.slo_met_rate, 6),
            "latency_p95_ms": round(resilient.latency_p95_ms, 3),
            "latency_p99_ms": round(resilient.latency_p99_ms, 3),
            "total_cost_usd": round(resilient.total_cost_usd, 6),
            "ewma_trips": ewma_trips,
            "hedge_wins": resilient.hedge_stats["hedge_wins"],
            "total_latency_saved_ms": resilient.hedge_stats["total_latency_saved_ms"],
            "shadow_mirrored": shadow_mirrored,
        },
        "p99_latency_reduction_ms": round(
            baseline.latency_p99_ms - resilient.latency_p99_ms, 3
        ),
    }
