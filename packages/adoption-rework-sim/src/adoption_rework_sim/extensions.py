"""Multi-stage M/M/c human-review queue simulator, fatigue drift, and routing extensions.

Extends ``adoption_rework_sim.core`` with:
1. Exact Erlang-C analytical M/M/c queueing metrics (overflow-safe via log-gamma).
2. Multi-stage discrete-event M/M/c human-review pipelines with per-reviewer
   fatigue error drift and idle recovery.
3. Analytical and empirical queue explosion threshold detection across stages.
4. Counterfactual reviewer fatigue drift attribution.
5. Deterministic optimal escalation routing balancing escaped defects, queue wait,
   escalation overhead, and stage saturation avoidance.
6. Fast deterministic scale/stress benchmark for CLI ``--bench`` verification.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import heapq
import math
import random
import time
from typing import Any

from .core import SimulationConfig, _percentile, run_comparison


@dataclass(frozen=True)
class MMcAnalyticalMetrics:
    """Exact steady-state M/M/c Erlang-C analytical metrics for a single stage."""

    arrival_rate_per_hour: float
    service_rate_per_hour: float
    num_servers: int
    utilization: float
    erlang_c_prob: float
    expected_wait_minutes: float | None
    expected_queue_length: float | None
    expected_system_minutes: float | None
    queue_exploded: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class StageConfig:
    """Configuration for one M/M/c human-review stage in a multi-stage pipeline."""

    name: str
    num_reviewers: int = 2
    service_rate_per_hour: float = 6.0
    base_detection_rate: float = 0.75
    escalation_prob: float = 0.25
    escalate_on_defect: bool = False
    rework_multiplier: float = 1.0
    fatigue_drift_per_task: float = 0.005
    fatigue_recovery_per_hour: float = 0.5
    min_detection_rate: float = 0.20

    def validate(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("stage name must be a non-empty string")
        if self.num_reviewers < 1:
            raise ValueError(f"stage '{self.name}': num_reviewers must be >= 1")
        if self.service_rate_per_hour <= 0.0:
            raise ValueError(f"stage '{self.name}': service_rate_per_hour must be > 0")
        if not 0.0 <= self.base_detection_rate <= 1.0:
            raise ValueError(f"stage '{self.name}': base_detection_rate must be in [0, 1]")
        if not 0.0 <= self.escalation_prob <= 1.0:
            raise ValueError(f"stage '{self.name}': escalation_prob must be in [0, 1]")
        if self.rework_multiplier < 1.0:
            raise ValueError(f"stage '{self.name}': rework_multiplier must be >= 1.0")
        if self.fatigue_drift_per_task < 0.0:
            raise ValueError(f"stage '{self.name}': fatigue_drift_per_task must be >= 0")
        if self.fatigue_recovery_per_hour < 0.0:
            raise ValueError(f"stage '{self.name}': fatigue_recovery_per_hour must be >= 0")
        if not 0.0 <= self.min_detection_rate <= self.base_detection_rate:
            raise ValueError(
                f"stage '{self.name}': min_detection_rate must be in [0, base_detection_rate]"
            )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MultiStageConfig:
    """Configuration for a multi-stage M/M/c human-review pipeline."""

    stages: tuple[StageConfig, ...]
    arrival_rate_per_hour: float = 10.0
    horizon_hours: float = 40.0
    ai_error_rate: float = 0.25
    sla_wait_minutes: float = 30.0
    seed: int = 42

    def validate(self) -> None:
        if not self.stages:
            raise ValueError("stages must contain at least one StageConfig")
        seen_names: set[str] = set()
        for stage in self.stages:
            stage.validate()
            if stage.name in seen_names:
                raise ValueError(f"duplicate stage name: '{stage.name}'")
            seen_names.add(stage.name)
        if self.arrival_rate_per_hour <= 0.0:
            raise ValueError("arrival_rate_per_hour must be > 0")
        if self.horizon_hours <= 0.0:
            raise ValueError("horizon_hours must be > 0")
        if not 0.0 <= self.ai_error_rate <= 1.0:
            raise ValueError("ai_error_rate must be in [0, 1]")
        if self.sla_wait_minutes < 0.0:
            raise ValueError("sla_wait_minutes must be >= 0")

    def to_dict(self) -> dict[str, Any]:
        return {
            "stages": [s.to_dict() for s in self.stages],
            "arrival_rate_per_hour": self.arrival_rate_per_hour,
            "horizon_hours": self.horizon_hours,
            "ai_error_rate": self.ai_error_rate,
            "sla_wait_minutes": self.sla_wait_minutes,
            "seed": self.seed,
        }


@dataclass(frozen=True)
class StageMetrics:
    """Observed discrete-event and analytical M/M/c metrics for a single review stage."""

    name: str
    num_reviewers: int
    tasks_arrived: int
    tasks_completed: int
    tasks_escalated: int
    defects_seen: int
    defects_caught: int
    utilization: float
    mean_wait_minutes: float
    p95_wait_minutes: float
    max_queue_depth: int
    ending_backlog: int
    erlang_c_prob: float
    analytical_utilization: float
    analytical_wait_minutes: float | None
    queue_exploded: bool
    base_detection_rate: float
    mean_effective_detection_rate: float
    final_effective_detection_rate: float
    fatigue_drift: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MultiStageResult:
    """End-to-end summary of a multi-stage M/M/c human-review simulation."""

    total_arrivals: int
    total_completed: int
    total_defects: int
    defects_caught: int
    defects_escaped: int
    overall_escape_rate: float
    mean_end_to_end_minutes: float
    p95_end_to_end_minutes: float
    bottleneck_stage: str
    any_stage_exploded: bool
    stages: tuple[StageMetrics, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_arrivals": self.total_arrivals,
            "total_completed": self.total_completed,
            "total_defects": self.total_defects,
            "defects_caught": self.defects_caught,
            "defects_escaped": self.defects_escaped,
            "overall_escape_rate": self.overall_escape_rate,
            "mean_end_to_end_minutes": self.mean_end_to_end_minutes,
            "p95_end_to_end_minutes": self.p95_end_to_end_minutes,
            "bottleneck_stage": self.bottleneck_stage,
            "any_stage_exploded": self.any_stage_exploded,
            "stages": [s.to_dict() for s in self.stages],
        }


@dataclass(frozen=True)
class ExplosionThresholdReport:
    """Analytical and empirical queue explosion thresholds for a multi-stage pipeline."""

    current_arrival_rate_per_hour: float
    analytical_threshold_per_hour: float
    empirical_threshold_per_hour: float
    bottleneck_stage: str
    stage_critical_rates: dict[str, float | None]
    safety_margin_per_hour: float
    headroom_ratio: float
    currently_exploded: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class FatigueDriftReport:
    """Counterfactual attribution of escaped defects caused by reviewer fatigue."""

    baseline_escape_rate: float
    fatigued_escape_rate: float
    escape_rate_drift: float
    baseline_defects_escaped: int
    fatigued_defects_escaped: int
    additional_escaped_defects: int
    per_stage_drift: dict[str, dict[str, float]]
    fatigue_severity: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EscalationRoutingRecommendation:
    """Optimal escalation probabilities balancing defect escape, wait time, and stability."""

    current_escalation_probs: list[float]
    optimal_escalation_probs: list[float]
    current_total_cost: float
    optimal_total_cost: float
    cost_reduction_pct: float
    current_escape_rate: float
    optimal_escape_rate: float
    optimal_mean_e2e_minutes: float
    avoids_queue_explosion: bool
    candidates_evaluated: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def default_multistage_config(
    *,
    arrival_rate_per_hour: float = 12.0,
    horizon_hours: float = 40.0,
    ai_error_rate: float = 0.25,
    seed: int = 42,
) -> MultiStageConfig:
    """Construct a realistic 3-stage M/M/c human-review pipeline (Triage -> Audit -> Sign-off)."""
    return MultiStageConfig(
        stages=(
            StageConfig(
                name="l1_triage",
                num_reviewers=3,
                service_rate_per_hour=6.0,
                base_detection_rate=0.72,
                escalation_prob=0.35,
                escalate_on_defect=False,
                rework_multiplier=1.35,
                fatigue_drift_per_task=0.008,
                fatigue_recovery_per_hour=0.4,
                min_detection_rate=0.25,
            ),
            StageConfig(
                name="l2_specialist_audit",
                num_reviewers=2,
                service_rate_per_hour=3.5,
                base_detection_rate=0.90,
                escalation_prob=0.25,
                escalate_on_defect=False,
                rework_multiplier=1.50,
                fatigue_drift_per_task=0.006,
                fatigue_recovery_per_hour=0.5,
                min_detection_rate=0.40,
            ),
            StageConfig(
                name="l3_final_signoff",
                num_reviewers=1,
                service_rate_per_hour=4.0,
                base_detection_rate=0.95,
                escalation_prob=0.0,
                escalate_on_defect=False,
                rework_multiplier=1.25,
                fatigue_drift_per_task=0.004,
                fatigue_recovery_per_hour=0.6,
                min_detection_rate=0.55,
            ),
        ),
        arrival_rate_per_hour=arrival_rate_per_hour,
        horizon_hours=horizon_hours,
        ai_error_rate=ai_error_rate,
        sla_wait_minutes=30.0,
        seed=seed,
    )


def compute_mmc_analytical(
    arrival_rate_per_hour: float,
    service_rate_per_hour: float,
    num_servers: int,
) -> MMcAnalyticalMetrics:
    """Compute exact steady-state M/M/c Erlang-C metrics using overflow-safe log-sum-exp."""
    if arrival_rate_per_hour < 0.0:
        raise ValueError("arrival_rate_per_hour must be >= 0")
    if service_rate_per_hour <= 0.0:
        raise ValueError("service_rate_per_hour must be > 0")
    if num_servers < 1:
        raise ValueError("num_servers must be >= 1")

    if arrival_rate_per_hour == 0.0:
        mean_svc_min = 60.0 / service_rate_per_hour
        return MMcAnalyticalMetrics(
            arrival_rate_per_hour=0.0,
            service_rate_per_hour=round(service_rate_per_hour, 4),
            num_servers=num_servers,
            utilization=0.0,
            erlang_c_prob=0.0,
            expected_wait_minutes=0.0,
            expected_queue_length=0.0,
            expected_system_minutes=round(mean_svc_min, 4),
            queue_exploded=False,
        )

    offered_load = arrival_rate_per_hour / service_rate_per_hour
    rho = offered_load / num_servers

    if rho >= 1.0:
        return MMcAnalyticalMetrics(
            arrival_rate_per_hour=round(arrival_rate_per_hour, 4),
            service_rate_per_hour=round(service_rate_per_hour, 4),
            num_servers=num_servers,
            utilization=round(rho, 4),
            erlang_c_prob=1.0,
            expected_wait_minutes=None,
            expected_queue_length=None,
            expected_system_minutes=None,
            queue_exploded=True,
        )

    log_a = math.log(offered_load)
    log_terms = [k * log_a - math.lgamma(k + 1) for k in range(num_servers)]
    log_tail = num_servers * log_a - math.lgamma(num_servers + 1) - math.log(1.0 - rho)
    max_log = max(max(log_terms), log_tail)

    sum_prefix = sum(math.exp(lt - max_log) for lt in log_terms)
    tail_val = math.exp(log_tail - max_log)
    erlang_c = tail_val / (sum_prefix + tail_val)

    net_capacity_per_hour = num_servers * service_rate_per_hour - arrival_rate_per_hour
    wq_minutes = (erlang_c / net_capacity_per_hour) * 60.0
    lq = (rho * erlang_c) / (1.0 - rho)
    w_minutes = wq_minutes + (60.0 / service_rate_per_hour)

    return MMcAnalyticalMetrics(
        arrival_rate_per_hour=round(arrival_rate_per_hour, 4),
        service_rate_per_hour=round(service_rate_per_hour, 4),
        num_servers=num_servers,
        utilization=round(rho, 4),
        erlang_c_prob=round(erlang_c, 6),
        expected_wait_minutes=round(wq_minutes, 4),
        expected_queue_length=round(lq, 4),
        expected_system_minutes=round(w_minutes, 4),
        queue_exploded=False,
    )


def _analytical_stage_flow(
    config: MultiStageConfig,
) -> list[tuple[str, float, float, float | None]]:
    """Compute analytical arrival multiplier, effective service rate, and critical arrival rate per stage."""
    results: list[tuple[str, float, float, float | None]] = []
    m_curr = 1.0
    uncaught_defect_flow = config.ai_error_rate

    for idx, stage in enumerate(config.stages):
        caught_flow = uncaught_defect_flow * stage.base_detection_rate
        if m_curr > 0.0:
            caught_share = caught_flow / m_curr
            svc_mult = 1.0 + caught_share * (stage.rework_multiplier - 1.0)
            eff_service_rate = stage.service_rate_per_hour / svc_mult
            critical_rate: float | None = (stage.num_reviewers * eff_service_rate) / m_curr
        else:
            eff_service_rate = stage.service_rate_per_hour
            critical_rate = None

        results.append((stage.name, m_curr, eff_service_rate, critical_rate))

        if idx < len(config.stages) - 1:
            remaining_uncaught = uncaught_defect_flow - caught_flow
            if stage.escalate_on_defect:
                m_next = caught_flow + max(0.0, m_curr - caught_flow) * stage.escalation_prob
            else:
                m_next = max(0.0, m_curr - caught_flow) * stage.escalation_prob
            uncaught_defect_flow = remaining_uncaught * stage.escalation_prob
            m_curr = m_next

    return results


def simulate_multistage_mmc(config: MultiStageConfig) -> MultiStageResult:
    """Run a deterministic discrete-event multi-stage M/M/c simulation with reviewer fatigue drift."""
    config.validate()
    rng = random.Random(config.seed)
    horizon_minutes = config.horizon_hours * 60.0
    arrival_rate_per_min = config.arrival_rate_per_hour / 60.0

    # Generate Poisson arrivals: (task_id, stage_arrival_time, origin_arrival_time, is_defective, caught)
    current_tasks: list[list[Any]] = []
    t = 0.0
    task_id = 0
    total_defects = 0
    while True:
        t += rng.expovariate(arrival_rate_per_min)
        if t > horizon_minutes:
            break
        is_defective = rng.random() < config.ai_error_rate
        if is_defective:
            total_defects += 1
        current_tasks.append([task_id, t, t, is_defective, False])
        task_id += 1

    total_arrivals = len(current_tasks)
    analytical_flows = _analytical_stage_flow(config)
    stage_metrics_list: list[StageMetrics] = []
    e2e_times: list[float] = []
    total_defects_caught = 0
    total_completed_within_horizon = 0

    for stage_idx, stage in enumerate(config.stages):
        is_last = stage_idx == len(config.stages) - 1
        current_tasks.sort(key=lambda item: (item[1], item[0]))

        # Min-heap of (free_at, reviewer_id)
        reviewers: list[tuple[float, int]] = [(0.0, r) for r in range(stage.num_reviewers)]
        heapq.heapify(reviewers)
        reviewer_load: list[float] = [0.0] * stage.num_reviewers

        service_rate_per_min = stage.service_rate_per_hour / 60.0
        queue_events: list[tuple[float, int]] = []
        wait_times: list[float] = []
        eff_detection_samples: list[float] = []
        next_stage_tasks: list[list[Any]] = []

        total_busy_within_horizon = 0.0
        stage_completed = 0
        defects_seen = 0
        defects_caught = 0

        for task in current_tasks:
            tid, arr_t, origin_t, is_defective, already_caught = task
            free_at, reviewer_id = heapq.heappop(reviewers)
            start_t = max(arr_t, free_at)

            # Apply exponential idle fatigue recovery
            if stage.fatigue_recovery_per_hour > 0.0 and start_t > free_at:
                idle_hours = (start_t - free_at) / 60.0
                reviewer_load[reviewer_id] *= math.exp(
                    -stage.fatigue_recovery_per_hour * idle_hours
                )

            eff_detect = max(
                stage.min_detection_rate,
                stage.base_detection_rate - stage.fatigue_drift_per_task * reviewer_load[reviewer_id],
            )
            eff_detection_samples.append(eff_detect)

            svc = rng.expovariate(service_rate_per_min)
            caught_here = False
            if is_defective and not already_caught:
                defects_seen += 1
                if rng.random() < eff_detect:
                    caught_here = True
                    already_caught = True
                    defects_caught += 1
                    total_defects_caught += 1
                    svc *= stage.rework_multiplier

            finish_t = start_t + svc
            heapq.heappush(reviewers, (finish_t, reviewer_id))
            reviewer_load[reviewer_id] += 1.0

            wait = start_t - arr_t
            wait_times.append(wait)
            if wait > 1e-9:
                queue_events.append((arr_t, 1))
                queue_events.append((start_t, -1))

            if finish_t <= horizon_minutes:
                stage_completed += 1
            if start_t < horizon_minutes:
                total_busy_within_horizon += min(finish_t, horizon_minutes) - start_t

            # Routing decision to next stage
            escalate = False
            if not is_last:
                if caught_here and stage.escalate_on_defect:
                    escalate = True
                elif not caught_here and rng.random() < stage.escalation_prob:
                    escalate = True

            if escalate:
                next_stage_tasks.append([tid, finish_t, origin_t, is_defective, already_caught])
            else:
                e2e_times.append(finish_t - origin_t)
                if finish_t <= horizon_minutes:
                    total_completed_within_horizon += 1

        # Exact peak queue depth via event sweep
        queue_events.sort(key=lambda item: (item[0], item[1]))
        depth = 0
        max_depth = 0
        for _, delta in queue_events:
            depth += delta
            if depth > max_depth:
                max_depth = depth

        n_stage = len(current_tasks)
        wait_sorted = sorted(wait_times)
        capacity_minutes = stage.num_reviewers * horizon_minutes
        utilization = total_busy_within_horizon / capacity_minutes if capacity_minutes > 0 else 0.0
        ending_backlog = max(0, n_stage - stage_completed)

        _, m_mult, eff_svc_rate, _ = analytical_flows[stage_idx]
        analytical = compute_mmc_analytical(
            arrival_rate_per_hour=config.arrival_rate_per_hour * m_mult,
            service_rate_per_hour=eff_svc_rate,
            num_servers=stage.num_reviewers,
        )

        queue_exploded = (
            analytical.queue_exploded
            or (utilization >= 0.98 and ending_backlog > stage.num_reviewers)
        )

        mean_eff_detect = (
            sum(eff_detection_samples) / len(eff_detection_samples)
            if eff_detection_samples
            else stage.base_detection_rate
        )
        final_eff_detect = (
            eff_detection_samples[-1] if eff_detection_samples else stage.base_detection_rate
        )
        fatigue_drift = max(0.0, stage.base_detection_rate - final_eff_detect)

        stage_metrics_list.append(
            StageMetrics(
                name=stage.name,
                num_reviewers=stage.num_reviewers,
                tasks_arrived=n_stage,
                tasks_completed=stage_completed,
                tasks_escalated=len(next_stage_tasks),
                defects_seen=defects_seen,
                defects_caught=defects_caught,
                utilization=round(utilization, 4),
                mean_wait_minutes=round(sum(wait_times) / n_stage, 2) if n_stage else 0.0,
                p95_wait_minutes=round(_percentile(wait_sorted, 95.0), 2),
                max_queue_depth=max_depth,
                ending_backlog=ending_backlog,
                erlang_c_prob=analytical.erlang_c_prob,
                analytical_utilization=analytical.utilization,
                analytical_wait_minutes=analytical.expected_wait_minutes,
                queue_exploded=queue_exploded,
                base_detection_rate=round(stage.base_detection_rate, 4),
                mean_effective_detection_rate=round(mean_eff_detect, 4),
                final_effective_detection_rate=round(final_eff_detect, 4),
                fatigue_drift=round(fatigue_drift, 4),
            )
        )
        current_tasks = next_stage_tasks

    defects_escaped = max(0, total_defects - total_defects_caught)
    overall_escape_rate = (defects_escaped / total_defects) if total_defects > 0 else 0.0
    e2e_sorted = sorted(e2e_times)

    bottleneck = max(
        stage_metrics_list,
        key=lambda sm: (sm.analytical_utilization, sm.utilization, sm.mean_wait_minutes),
    ).name
    any_exploded = any(sm.queue_exploded for sm in stage_metrics_list)

    return MultiStageResult(
        total_arrivals=total_arrivals,
        total_completed=total_completed_within_horizon,
        total_defects=total_defects,
        defects_caught=total_defects_caught,
        defects_escaped=defects_escaped,
        overall_escape_rate=round(overall_escape_rate, 4),
        mean_end_to_end_minutes=round(sum(e2e_times) / len(e2e_times), 2) if e2e_times else 0.0,
        p95_end_to_end_minutes=round(_percentile(e2e_sorted, 95.0), 2),
        bottleneck_stage=bottleneck,
        any_stage_exploded=any_exploded,
        stages=tuple(stage_metrics_list),
    )


def detect_explosion_threshold(
    config: MultiStageConfig,
    *,
    max_arrival_rate: float | None = None,
    search_steps: int = 8,
) -> ExplosionThresholdReport:
    """Detect both analytical and finite-horizon empirical queue explosion thresholds."""
    config.validate()
    if search_steps < 1:
        raise ValueError("search_steps must be >= 1")

    flows = _analytical_stage_flow(config)
    stage_critical: dict[str, float | None] = {}
    best_stage = config.stages[0].name
    best_rate = math.inf

    for name, _, _, crit in flows:
        stage_critical[name] = None if crit is None else round(crit, 4)
        if crit is not None and crit < best_rate:
            best_rate = crit
            best_stage = name

    analytical_threshold = best_rate
    upper_cap = max_arrival_rate if max_arrival_rate is not None else analytical_threshold * 1.6
    if upper_cap <= 0.0:
        raise ValueError("max_arrival_rate must be > 0")

    def _is_overloaded(rate: float) -> bool:
        probe_cfg = replace(config, arrival_rate_per_hour=rate)
        res = simulate_multistage_mmc(probe_cfg)
        if res.any_stage_exploded:
            return True
        if config.sla_wait_minutes > 0.0 and any(
            s.p95_wait_minutes > config.sla_wait_minutes for s in res.stages
        ):
            return True
        return False

    low = max(0.05, analytical_threshold * 0.1)
    high = max(low * 2.0, upper_cap)

    if not _is_overloaded(high):
        empirical_threshold = high
    elif _is_overloaded(low):
        empirical_threshold = low
    else:
        for _ in range(search_steps):
            mid = 0.5 * (low + high)
            if _is_overloaded(mid):
                high = mid
            else:
                low = mid
        empirical_threshold = high

    current_res = simulate_multistage_mmc(config)
    safety_margin = analytical_threshold - config.arrival_rate_per_hour
    headroom_ratio = (
        safety_margin / analytical_threshold if analytical_threshold > 0.0 else 0.0
    )

    return ExplosionThresholdReport(
        current_arrival_rate_per_hour=round(config.arrival_rate_per_hour, 4),
        analytical_threshold_per_hour=round(analytical_threshold, 4),
        empirical_threshold_per_hour=round(empirical_threshold, 4),
        bottleneck_stage=best_stage,
        stage_critical_rates=stage_critical,
        safety_margin_per_hour=round(safety_margin, 4),
        headroom_ratio=round(headroom_ratio, 4),
        currently_exploded=current_res.any_stage_exploded,
    )


def analyze_fatigue_drift(config: MultiStageConfig) -> FatigueDriftReport:
    """Measure reviewer fatigue error drift against a zero-fatigue counterfactual."""
    config.validate()

    fatigued_res = simulate_multistage_mmc(config)
    zero_fatigue_stages = tuple(
        replace(stage, fatigue_drift_per_task=0.0) for stage in config.stages
    )
    baseline_res = simulate_multistage_mmc(replace(config, stages=zero_fatigue_stages))

    escape_drift = fatigued_res.overall_escape_rate - baseline_res.overall_escape_rate
    additional_escapes = fatigued_res.defects_escaped - baseline_res.defects_escaped

    per_stage: dict[str, dict[str, float]] = {}
    max_stage_drift = 0.0
    for sm in fatigued_res.stages:
        per_stage[sm.name] = {
            "base_detection_rate": sm.base_detection_rate,
            "mean_effective_detection_rate": sm.mean_effective_detection_rate,
            "final_effective_detection_rate": sm.final_effective_detection_rate,
            "fatigue_drift": sm.fatigue_drift,
        }
        if sm.fatigue_drift > max_stage_drift:
            max_stage_drift = sm.fatigue_drift

    if escape_drift >= 0.10 or max_stage_drift >= 0.20:
        severity = "severe"
    elif escape_drift >= 0.03 or max_stage_drift >= 0.08:
        severity = "moderate"
    else:
        severity = "negligible"

    return FatigueDriftReport(
        baseline_escape_rate=baseline_res.overall_escape_rate,
        fatigued_escape_rate=fatigued_res.overall_escape_rate,
        escape_rate_drift=round(escape_drift, 4),
        baseline_defects_escaped=baseline_res.defects_escaped,
        fatigued_defects_escaped=fatigued_res.defects_escaped,
        additional_escaped_defects=additional_escapes,
        per_stage_drift=per_stage,
        fatigue_severity=severity,
    )


def optimize_escalation_routing(
    config: MultiStageConfig,
    *,
    escaped_defect_cost: float = 120.0,
    wait_minute_cost: float = 0.8,
    escalation_overhead_cost: float = 4.0,
    explosion_penalty: float = 10_000.0,
    grid_steps: int = 7,
) -> EscalationRoutingRecommendation:
    """Find escalation probabilities minimizing composite defect, wait, and overload cost."""
    config.validate()
    if escaped_defect_cost < 0.0:
        raise ValueError("escaped_defect_cost must be >= 0")
    if wait_minute_cost < 0.0:
        raise ValueError("wait_minute_cost must be >= 0")
    if escalation_overhead_cost < 0.0:
        raise ValueError("escalation_overhead_cost must be >= 0")
    if explosion_penalty < 0.0:
        raise ValueError("explosion_penalty must be >= 0")
    if grid_steps < 2:
        raise ValueError("grid_steps must be >= 2")

    num_links = len(config.stages) - 1
    current_probs = [round(s.escalation_prob, 4) for s in config.stages[:-1]]

    def _evaluate(probs: list[float]) -> tuple[float, MultiStageResult]:
        new_stages = tuple(
            replace(stage, escalation_prob=probs[idx]) if idx < num_links else stage
            for idx, stage in enumerate(config.stages)
        )
        res = simulate_multistage_mmc(replace(config, stages=new_stages))
        total_wait_min = sum(s.mean_wait_minutes * s.tasks_arrived for s in res.stages)
        total_escalations = sum(s.tasks_arrived for s in res.stages[1:])
        cost = (
            escaped_defect_cost * res.defects_escaped
            + wait_minute_cost * total_wait_min
            + escalation_overhead_cost * total_escalations
            + (explosion_penalty if res.any_stage_exploded else 0.0)
        )
        return cost, res

    current_cost, current_res = _evaluate(current_probs)
    if num_links == 0:
        return EscalationRoutingRecommendation(
            current_escalation_probs=[],
            optimal_escalation_probs=[],
            current_total_cost=round(current_cost, 2),
            optimal_total_cost=round(current_cost, 2),
            cost_reduction_pct=0.0,
            current_escape_rate=current_res.overall_escape_rate,
            optimal_escape_rate=current_res.overall_escape_rate,
            optimal_mean_e2e_minutes=current_res.mean_end_to_end_minutes,
            avoids_queue_explosion=not current_res.any_stage_exploded,
            candidates_evaluated=1,
        )

    grid = [round(i / (grid_steps - 1), 4) for i in range(grid_steps)]
    best_probs = list(current_probs)
    best_cost = current_cost
    best_res = current_res
    evaluated = 1
    seen: set[tuple[float, ...]] = {tuple(current_probs)}

    # Seed with boundary policies (no escalation and full escalation)
    for boundary in ([0.0] * num_links, [1.0] * num_links):
        key = tuple(boundary)
        if key not in seen:
            seen.add(key)
            cost, res = _evaluate(boundary)
            evaluated += 1
            if cost < best_cost:
                best_cost = cost
                best_probs = list(boundary)
                best_res = res

    # Deterministic coordinate search over each stage-to-stage escalation link
    passes = 1 if num_links == 1 else 2
    for _ in range(passes):
        improved = False
        for link_idx in range(num_links):
            for val in grid:
                candidate = list(best_probs)
                candidate[link_idx] = val
                key = tuple(candidate)
                if key in seen:
                    continue
                seen.add(key)
                cost, res = _evaluate(candidate)
                evaluated += 1
                if cost < best_cost:
                    best_cost = cost
                    best_probs = candidate
                    best_res = res
                    improved = True
        if not improved:
            break

    reduction_pct = (
        ((current_cost - best_cost) / current_cost) * 100.0 if current_cost > 0.0 else 0.0
    )

    return EscalationRoutingRecommendation(
        current_escalation_probs=current_probs,
        optimal_escalation_probs=[round(p, 4) for p in best_probs],
        current_total_cost=round(current_cost, 2),
        optimal_total_cost=round(best_cost, 2),
        cost_reduction_pct=round(max(0.0, reduction_pct), 2),
        current_escape_rate=current_res.overall_escape_rate,
        optimal_escape_rate=best_res.overall_escape_rate,
        optimal_mean_e2e_minutes=best_res.mean_end_to_end_minutes,
        avoids_queue_explosion=not best_res.any_stage_exploded,
        candidates_evaluated=evaluated,
    )


def run_benchmark(seed: int = 42) -> dict[str, Any]:
    """Run a fast, deterministic scale/stress benchmark (target <= 200ms) with JSON receipts."""
    t0 = time.perf_counter()

    # 1. Core single-stage comparison at scale (~1,800+ tasks across regimes)
    core_cfg = SimulationConfig(
        arrival_rate_per_hour=18.0,
        horizon_hours=50.0,
        num_humans=6,
        ai_error_rate=0.30,
        induced_demand_multiplier=1.15,
        seed=seed,
    )
    core_comp = run_comparison(core_cfg)

    # 2. 3-stage M/M/c simulation with reviewer fatigue drift
    ms_cfg = default_multistage_config(
        arrival_rate_per_hour=12.0,
        horizon_hours=30.0,
        ai_error_rate=0.25,
        seed=seed,
    )
    ms_res = simulate_multistage_mmc(ms_cfg)

    # 3. Queue explosion threshold detection (fast 5-step search)
    threshold_report = detect_explosion_threshold(
        replace(ms_cfg, horizon_hours=20.0),
        search_steps=5,
    )

    # 4. Reviewer fatigue counterfactual attribution
    fatigue_report = analyze_fatigue_drift(ms_cfg)

    # 5. Optimal escalation routing (compact 5-point grid for <= 200ms budget)
    routing_rec = optimize_escalation_routing(
        replace(ms_cfg, horizon_hours=16.0),
        grid_steps=5,
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    total_tasks_simulated = (
        core_comp.baseline.tasks_arrived
        + core_comp.ai_assisted.tasks_arrived
        + ms_res.total_arrivals
    )
    tasks_per_sec = (
        total_tasks_simulated / (elapsed_ms / 1000.0) if elapsed_ms > 0.0 else 0.0
    )

    return {
        "mode": "bench",
        "seed": seed,
        "elapsed_ms": round(elapsed_ms, 2),
        "tasks_simulated": total_tasks_simulated,
        "tasks_per_sec": round(tasks_per_sec, 1),
        "core_verdict": core_comp.verdict,
        "multistage": {
            "total_arrivals": ms_res.total_arrivals,
            "bottleneck_stage": ms_res.bottleneck_stage,
            "any_stage_exploded": ms_res.any_stage_exploded,
            "overall_escape_rate": ms_res.overall_escape_rate,
            "mean_end_to_end_minutes": ms_res.mean_end_to_end_minutes,
        },
        "explosion_threshold": {
            "analytical_threshold_per_hour": threshold_report.analytical_threshold_per_hour,
            "empirical_threshold_per_hour": threshold_report.empirical_threshold_per_hour,
            "bottleneck_stage": threshold_report.bottleneck_stage,
            "headroom_ratio": threshold_report.headroom_ratio,
        },
        "fatigue_drift": {
            "escape_rate_drift": fatigue_report.escape_rate_drift,
            "additional_escaped_defects": fatigue_report.additional_escaped_defects,
            "fatigue_severity": fatigue_report.fatigue_severity,
        },
        "escalation_routing": {
            "current_escalation_probs": routing_rec.current_escalation_probs,
            "optimal_escalation_probs": routing_rec.optimal_escalation_probs,
            "cost_reduction_pct": routing_rec.cost_reduction_pct,
            "avoids_queue_explosion": routing_rec.avoids_queue_explosion,
            "candidates_evaluated": routing_rec.candidates_evaluated,
        },
    }
