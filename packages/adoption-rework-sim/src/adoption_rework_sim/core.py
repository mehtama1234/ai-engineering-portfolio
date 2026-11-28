"""Core discrete-event queueing and human-review rework simulator.

Models a team of human reviewers/operators handling a stream of incoming tasks
under two regimes:
1. Baseline (human-only execution with optional baseline review/rework).
2. AI-assisted execution where a fraction of tasks are drafted by AI, reviewed
   by humans, and—when AI errors occur—either reworked immediately or remediated
   later as escaped defects.

The simulator uses a deterministic multi-server discrete-event queue (FIFO)
alongside closed-form break-even calculations to show the exact AI error rate
at which review and rework consume more human capacity than AI saves.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import heapq
import math
import random
from typing import Any


@dataclass(frozen=True)
class SimulationConfig:
    """Configuration for a queueing and human-review rework simulation.

    All time parameters are in minutes unless noted otherwise.
    """

    arrival_rate_per_hour: float = 12.0
    horizon_hours: float = 40.0
    num_humans: int = 4
    human_exec_minutes: float = 18.0
    baseline_review_minutes: float = 2.0
    human_error_rate: float = 0.05
    human_rework_minutes: float = 10.0
    ai_adoption_rate: float = 0.80
    ai_draft_minutes: float = 1.0
    human_prompt_minutes: float = 2.0
    ai_review_minutes: float = 6.0
    ai_error_rate: float = 0.25
    error_detection_rate: float = 0.85
    ai_rework_minutes: float = 24.0
    re_review_minutes: float = 4.0
    escaped_defect_minutes: float = 45.0
    induced_demand_multiplier: float = 1.0
    service_time_cv: float = 0.25
    seed: int = 42

    def validate(self) -> None:
        """Validate parameter ranges and raise ValueError on invalid inputs."""
        if self.arrival_rate_per_hour <= 0:
            raise ValueError("arrival_rate_per_hour must be > 0")
        if self.horizon_hours <= 0:
            raise ValueError("horizon_hours must be > 0")
        if self.num_humans < 1:
            raise ValueError("num_humans must be >= 1")
        if self.human_exec_minutes <= 0:
            raise ValueError("human_exec_minutes must be > 0")
        if self.baseline_review_minutes < 0:
            raise ValueError("baseline_review_minutes must be >= 0")
        if not 0.0 <= self.human_error_rate <= 1.0:
            raise ValueError("human_error_rate must be in [0, 1]")
        if self.human_rework_minutes < 0:
            raise ValueError("human_rework_minutes must be >= 0")
        if not 0.0 <= self.ai_adoption_rate <= 1.0:
            raise ValueError("ai_adoption_rate must be in [0, 1]")
        if self.ai_draft_minutes < 0:
            raise ValueError("ai_draft_minutes must be >= 0")
        if self.human_prompt_minutes < 0:
            raise ValueError("human_prompt_minutes must be >= 0")
        if self.ai_review_minutes < 0:
            raise ValueError("ai_review_minutes must be >= 0")
        if not 0.0 <= self.ai_error_rate <= 1.0:
            raise ValueError("ai_error_rate must be in [0, 1]")
        if not 0.0 <= self.error_detection_rate <= 1.0:
            raise ValueError("error_detection_rate must be in [0, 1]")
        if self.ai_rework_minutes < 0:
            raise ValueError("ai_rework_minutes must be >= 0")
        if self.re_review_minutes < 0:
            raise ValueError("re_review_minutes must be >= 0")
        if self.escaped_defect_minutes < 0:
            raise ValueError("escaped_defect_minutes must be >= 0")
        if self.induced_demand_multiplier <= 0:
            raise ValueError("induced_demand_multiplier must be > 0")
        if self.service_time_cv < 0:
            raise ValueError("service_time_cv must be >= 0")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BreakEvenAnalysis:
    """Analytical expected work per task and error-rate thresholds."""

    expected_human_minutes_baseline: float
    expected_human_minutes_ai_task: float
    expected_human_minutes_blended: float
    net_minutes_saved_per_ai_task: float
    break_even_ai_error_rate: float | None
    queue_saturation_error_rate: float | None
    theoretical_utilization_baseline: float
    theoretical_utilization_ai: float
    creates_net_extra_work: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QueueMetrics:
    """Summary metrics from a discrete-event multi-server queue simulation."""

    regime: str
    tasks_arrived: int
    tasks_completed: int
    tasks_ai_routed: int
    ai_errors_total: int
    ai_errors_caught: int
    ai_errors_escaped: int
    total_human_work_minutes: float
    mean_human_work_minutes: float
    mean_wait_minutes: float
    p95_wait_minutes: float
    mean_cycle_minutes: float
    p95_cycle_minutes: float
    max_queue_depth: int
    ending_backlog: int
    utilization: float
    queue_unstable: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ReworkComparison:
    """Side-by-side baseline vs. AI-assisted simulation and analytical summary."""

    config: SimulationConfig
    break_even: BreakEvenAnalysis
    baseline: QueueMetrics
    ai_assisted: QueueMetrics
    net_human_hours_saved: float
    wait_time_delta_minutes: float
    cycle_time_delta_minutes: float
    verdict: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "config": self.config.to_dict(),
            "break_even": self.break_even.to_dict(),
            "baseline": self.baseline.to_dict(),
            "ai_assisted": self.ai_assisted.to_dict(),
            "net_human_hours_saved": self.net_human_hours_saved,
            "wait_time_delta_minutes": self.wait_time_delta_minutes,
            "cycle_time_delta_minutes": self.cycle_time_delta_minutes,
            "verdict": self.verdict,
        }


@dataclass(frozen=True)
class SweepPoint:
    """Single point in an AI error-rate sensitivity sweep."""

    ai_error_rate: float
    net_human_hours_saved: float
    mean_wait_minutes: float
    p95_wait_minutes: float
    utilization: float
    ending_backlog: int
    creates_net_extra_work: bool
    verdict: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _sample_duration(mean: float, cv: float, rng: random.Random) -> float:
    """Sample a positive duration with given mean and coefficient of variation.

    Uses a gamma distribution when cv > 0, or returns the exact mean when cv == 0.
    """
    if mean <= 0.0:
        return 0.0
    if cv <= 0.0:
        return mean
    shape = 1.0 / (cv * cv)
    scale = mean / shape
    return rng.gammavariate(shape, scale)


def _percentile(sorted_values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile from a non-empty sorted list."""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (pct / 100.0) * (len(sorted_values) - 1)
    low = int(math.floor(rank))
    high = int(math.ceil(rank))
    if low == high:
        return sorted_values[low]
    weight = rank - low
    return sorted_values[low] * (1.0 - weight) + sorted_values[high] * weight


def compute_break_even(config: SimulationConfig) -> BreakEvenAnalysis:
    """Compute closed-form expected work per task and break-even AI error rates."""
    config.validate()

    t_base = (
        config.human_exec_minutes
        + config.baseline_review_minutes
        + config.human_error_rate * config.human_rework_minutes
    )

    fixed_ai_human_cost = config.human_prompt_minutes + config.ai_review_minutes
    expected_error_penalty = (
        config.error_detection_rate * (config.ai_rework_minutes + config.re_review_minutes)
        + (1.0 - config.error_detection_rate) * config.escaped_defect_minutes
    )
    t_ai = fixed_ai_human_cost + config.ai_error_rate * expected_error_penalty

    adoption = config.ai_adoption_rate
    t_blended = adoption * t_ai + (1.0 - adoption) * t_base

    # Break-even error rate for an individual AI-assisted task: t_ai == t_base
    if expected_error_penalty > 0.0:
        raw_break_even = (t_base - fixed_ai_human_cost) / expected_error_penalty
        break_even_rate: float | None = max(0.0, min(1.0, raw_break_even))
        if raw_break_even < 0.0:
            break_even_rate = 0.0
        elif raw_break_even > 1.0:
            break_even_rate = None
    else:
        break_even_rate = None

    # Theoretical utilization: (arrival_rate_per_min * mean_service_min) / num_humans
    base_arrival_per_min = config.arrival_rate_per_hour / 60.0
    ai_arrival_per_min = base_arrival_per_min * config.induced_demand_multiplier

    rho_base = (base_arrival_per_min * t_base) / config.num_humans
    rho_ai = (ai_arrival_per_min * t_blended) / config.num_humans

    # Saturation error rate where rho_ai == 1.0
    sat_rate: float | None = None
    if adoption > 0.0 and expected_error_penalty > 0.0:
        capacity_per_arrival = config.num_humans / ai_arrival_per_min
        non_error_blended = adoption * fixed_ai_human_cost + (1.0 - adoption) * t_base
        raw_sat = (capacity_per_arrival - non_error_blended) / (adoption * expected_error_penalty)
        if 0.0 <= raw_sat <= 1.0:
            sat_rate = raw_sat
        elif raw_sat < 0.0:
            sat_rate = 0.0
        else:
            sat_rate = None

    # Accounting for induced demand, total human load increases if
    # induced_demand_multiplier * t_blended > t_base.
    creates_extra = (config.induced_demand_multiplier * t_blended) > t_base

    return BreakEvenAnalysis(
        expected_human_minutes_baseline=round(t_base, 4),
        expected_human_minutes_ai_task=round(t_ai, 4),
        expected_human_minutes_blended=round(t_blended, 4),
        net_minutes_saved_per_ai_task=round(t_base - t_ai, 4),
        break_even_ai_error_rate=None if break_even_rate is None else round(break_even_rate, 4),
        queue_saturation_error_rate=None if sat_rate is None else round(sat_rate, 4),
        theoretical_utilization_baseline=round(rho_base, 4),
        theoretical_utilization_ai=round(rho_ai, 4),
        creates_net_extra_work=creates_extra,
    )


def simulate_queue(config: SimulationConfig, *, use_ai: bool) -> QueueMetrics:
    """Run a deterministic discrete-event FIFO multi-server queue simulation.

    Tasks arrive according to a Poisson process over ``config.horizon_hours``.
    When ``use_ai`` is False, all tasks follow the human-only baseline path.
    When ``use_ai`` is True, arrivals are scaled by ``induced_demand_multiplier``
    and each task is routed to AI with probability ``ai_adoption_rate``.
    """
    config.validate()
    rng = random.Random(config.seed + (10_007 if use_ai else 0))

    horizon_minutes = config.horizon_hours * 60.0
    effective_rate_per_min = (
        config.arrival_rate_per_hour * (config.induced_demand_multiplier if use_ai else 1.0)
    ) / 60.0

    # Generate Poisson arrivals within the simulation horizon
    arrivals: list[float] = []
    t = 0.0
    while True:
        inter_arrival = rng.expovariate(effective_rate_per_min)
        t += inter_arrival
        if t > horizon_minutes:
            break
        arrivals.append(t)

    # Min-heap of server next-available timestamps (c = num_humans)
    server_free_at: list[float] = [0.0] * config.num_humans
    heapq.heapify(server_free_at)

    # Track active waiting intervals to compute exact max queue depth
    # Events: (time, delta_queue) where +1 is enqueue, -1 is dequeue
    queue_events: list[tuple[float, int]] = []

    wait_times: list[float] = []
    cycle_times: list[float] = []
    total_human_work = 0.0
    total_busy_within_horizon = 0.0
    tasks_completed_within_horizon = 0
    tasks_ai_routed = 0
    ai_errors_total = 0
    ai_errors_caught = 0
    ai_errors_escaped = 0

    for arrival_time in arrivals:
        is_ai_task = use_ai and (rng.random() < config.ai_adoption_rate)

        if is_ai_task:
            tasks_ai_routed += 1
            ai_draft_delay = _sample_duration(config.ai_draft_minutes, config.service_time_cv, rng)
            human_service = _sample_duration(
                config.human_prompt_minutes, config.service_time_cv, rng
            ) + _sample_duration(config.ai_review_minutes, config.service_time_cv, rng)

            if rng.random() < config.ai_error_rate:
                ai_errors_total += 1
                if rng.random() < config.error_detection_rate:
                    ai_errors_caught += 1
                    human_service += _sample_duration(
                        config.ai_rework_minutes, config.service_time_cv, rng
                    ) + _sample_duration(config.re_review_minutes, config.service_time_cv, rng)
                else:
                    ai_errors_escaped += 1
                    human_service += _sample_duration(
                        config.escaped_defect_minutes, config.service_time_cv, rng
                    )
            ready_for_human = arrival_time + ai_draft_delay
        else:
            ai_draft_delay = 0.0
            human_service = _sample_duration(
                config.human_exec_minutes, config.service_time_cv, rng
            ) + _sample_duration(config.baseline_review_minutes, config.service_time_cv, rng)
            if rng.random() < config.human_error_rate:
                human_service += _sample_duration(
                    config.human_rework_minutes, config.service_time_cv, rng
                )
            ready_for_human = arrival_time

        earliest_free = heapq.heappop(server_free_at)
        start_time = max(ready_for_human, earliest_free)
        finish_time = start_time + human_service
        heapq.heappush(server_free_at, finish_time)

        wait = start_time - ready_for_human
        cycle = finish_time - arrival_time

        if wait > 1e-9:
            queue_events.append((ready_for_human, 1))
            queue_events.append((start_time, -1))

        wait_times.append(wait)
        cycle_times.append(cycle)
        total_human_work += human_service

        if finish_time <= horizon_minutes:
            tasks_completed_within_horizon += 1
        if start_time < horizon_minutes:
            total_busy_within_horizon += min(finish_time, horizon_minutes) - start_time

    # Sweep queue events to find peak queue depth
    # Process dequeues (-1) before enqueues (+1) at identical timestamps
    queue_events.sort(key=lambda item: (item[0], item[1]))
    current_depth = 0
    max_depth = 0
    for _, delta in queue_events:
        current_depth += delta
        if current_depth > max_depth:
            max_depth = current_depth

    n = len(arrivals)
    wait_sorted = sorted(wait_times)
    cycle_sorted = sorted(cycle_times)
    total_capacity_minutes = config.num_humans * horizon_minutes
    utilization = total_busy_within_horizon / total_capacity_minutes if total_capacity_minutes > 0 else 0.0
    ending_backlog = max(0, n - tasks_completed_within_horizon)
    queue_unstable = utilization >= 0.98 and ending_backlog > config.num_humans

    return QueueMetrics(
        regime="ai_assisted" if use_ai else "baseline",
        tasks_arrived=n,
        tasks_completed=tasks_completed_within_horizon,
        tasks_ai_routed=tasks_ai_routed,
        ai_errors_total=ai_errors_total,
        ai_errors_caught=ai_errors_caught,
        ai_errors_escaped=ai_errors_escaped,
        total_human_work_minutes=round(total_human_work, 2),
        mean_human_work_minutes=round(total_human_work / n, 2) if n else 0.0,
        mean_wait_minutes=round(sum(wait_times) / n, 2) if n else 0.0,
        p95_wait_minutes=round(_percentile(wait_sorted, 95.0), 2),
        mean_cycle_minutes=round(sum(cycle_times) / n, 2) if n else 0.0,
        p95_cycle_minutes=round(_percentile(cycle_sorted, 95.0), 2),
        max_queue_depth=max_depth,
        ending_backlog=ending_backlog,
        utilization=round(utilization, 4),
        queue_unstable=queue_unstable,
    )


def run_comparison(config: SimulationConfig) -> ReworkComparison:
    """Run baseline vs. AI-assisted simulation and classify the net outcome."""
    break_even = compute_break_even(config)
    baseline = simulate_queue(config, use_ai=False)
    ai_assisted = simulate_queue(config, use_ai=True)

    net_hours_saved = round(
        (baseline.total_human_work_minutes - ai_assisted.total_human_work_minutes) / 60.0, 2
    )
    wait_delta = round(ai_assisted.mean_wait_minutes - baseline.mean_wait_minutes, 2)
    cycle_delta = round(ai_assisted.mean_cycle_minutes - baseline.mean_cycle_minutes, 2)

    if ai_assisted.queue_unstable or break_even.theoretical_utilization_ai >= 1.0:
        verdict = "queue_collapse"
    elif net_hours_saved < 0 or break_even.creates_net_extra_work:
        verdict = "rework_trap"
    else:
        verdict = "net_savings"

    return ReworkComparison(
        config=config,
        break_even=break_even,
        baseline=baseline,
        ai_assisted=ai_assisted,
        net_human_hours_saved=net_hours_saved,
        wait_time_delta_minutes=wait_delta,
        cycle_time_delta_minutes=cycle_delta,
        verdict=verdict,
    )


def sweep_error_rates(
    base_config: SimulationConfig,
    error_rates: list[float],
) -> list[SweepPoint]:
    """Evaluate how human workload and queue wait times degrade across AI error rates."""
    base_config.validate()
    if not error_rates:
        raise ValueError("error_rates must be a non-empty list")

    points: list[SweepPoint] = []
    base_dict = base_config.to_dict()
    for rate in error_rates:
        if not 0.0 <= rate <= 1.0:
            raise ValueError(f"error rate {rate} must be in [0, 1]")
        cfg = SimulationConfig(**{**base_dict, "ai_error_rate": rate})
        comp = run_comparison(cfg)
        points.append(
            SweepPoint(
                ai_error_rate=round(rate, 4),
                net_human_hours_saved=comp.net_human_hours_saved,
                mean_wait_minutes=comp.ai_assisted.mean_wait_minutes,
                p95_wait_minutes=comp.ai_assisted.p95_wait_minutes,
                utilization=comp.ai_assisted.utilization,
                ending_backlog=comp.ai_assisted.ending_backlog,
                creates_net_extra_work=comp.break_even.creates_net_extra_work,
                verdict=comp.verdict,
            )
        )
    return points
