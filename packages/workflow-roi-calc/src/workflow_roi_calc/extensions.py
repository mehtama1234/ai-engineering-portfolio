"""Seeded Monte Carlo sensitivity analysis and benchmark utilities for workflow-roi-calc."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, replace
from typing import Any

from .core import (
    WorkflowScenario,
    _r,
    compute_unit_economics,
    demo_scenario,
)


def _percentile(sorted_values: list[float], q: float) -> float:
    """Compute linear-interpolated percentile q in [0, 100] over non-empty sorted values."""
    n = len(sorted_values)
    if n == 0:
        raise ValueError("Cannot compute percentile of an empty sequence")
    if n == 1:
        return sorted_values[0]
    pos = (q / 100.0) * (n - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_values[lo]
    frac = pos - lo
    return sorted_values[lo] + frac * (sorted_values[hi] - sorted_values[lo])


def _pearson_correlation(xs: list[float], ys: list[float]) -> float:
    """Compute Pearson correlation coefficient, returning 0.0 for zero-variance series."""
    n = len(xs)
    if n < 2 or len(ys) != n:
        return 0.0
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    cov = 0.0
    var_x = 0.0
    var_y = 0.0
    for x, y in zip(xs, ys):
        dx = x - mean_x
        dy = y - mean_y
        cov += dx * dy
        var_x += dx * dx
        var_y += dy * dy
    denom = math.sqrt(var_x * var_y)
    if denom <= 1e-15:
        return 0.0
    return max(-1.0, min(1.0, cov / denom))


@dataclass(frozen=True)
class DistributionSummary:
    """Percentile and moment summary for a Monte Carlo output metric."""

    p10: float
    p50: float
    p90: float
    mean: float
    std_dev: float
    min_value: float
    max_value: float

    @classmethod
    def from_samples(cls, samples: list[float]) -> DistributionSummary:
        if not samples:
            raise ValueError("Cannot summarize an empty sample list")
        ordered = sorted(samples)
        n = len(ordered)
        mean = sum(ordered) / n
        variance = sum((v - mean) ** 2 for v in ordered) / n
        return cls(
            p10=_percentile(ordered, 10.0),
            p50=_percentile(ordered, 50.0),
            p90=_percentile(ordered, 90.0),
            mean=mean,
            std_dev=math.sqrt(variance),
            min_value=ordered[0],
            max_value=ordered[-1],
        )

    def to_dict(self, digits: int = 2) -> dict[str, float]:
        return {
            "p10": _r(self.p10, digits),
            "p50": _r(self.p50, digits),
            "p90": _r(self.p90, digits),
            "mean": _r(self.mean, digits),
            "std_dev": _r(self.std_dev, digits),
            "min": _r(self.min_value, digits),
            "max": _r(self.max_value, digits),
        }


@dataclass(frozen=True)
class UncertaintySpec:
    """Bounded triangular uncertainty ranges over adoption, handle time, and rework rate."""

    trials: int = 1000
    seed: int = 42
    adoption_target_range: tuple[float, float] | None = None
    assisted_handle_time_range: tuple[float, float] | None = None
    assisted_rework_rate_range: tuple[float, float] | None = None

    def resolve_ranges(
        self, scenario: WorkflowScenario
    ) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
        """Resolve explicit or default uncertainty bounds and validate against domain limits."""
        if self.trials < 1:
            raise ValueError("uncertainty.trials must be >= 1")

        if self.adoption_target_range is not None:
            adopt_lo, adopt_hi = self.adoption_target_range
        else:
            adopt_lo = max(0.0, scenario.adoption.target_rate - 0.15)
            adopt_hi = min(1.0, scenario.adoption.target_rate + 0.10)

        if self.assisted_handle_time_range is not None:
            ht_lo, ht_hi = self.assisted_handle_time_range
        else:
            ht_lo = max(0.01, scenario.assisted.handle_time_minutes * 0.80)
            ht_hi = scenario.assisted.handle_time_minutes * 1.25

        if self.assisted_rework_rate_range is not None:
            rw_lo, rw_hi = self.assisted_rework_rate_range
        else:
            rw_lo = max(0.0, scenario.assisted.rework_rate - 0.08)
            rw_hi = min(0.95, scenario.assisted.rework_rate + 0.12)

        if not (0.0 <= adopt_lo <= adopt_hi <= 1.0):
            raise ValueError(
                "uncertainty.adoption_target_range must satisfy 0.0 <= low <= high <= 1.0"
            )
        if not (0.0 < ht_lo <= ht_hi):
            raise ValueError(
                "uncertainty.assisted_handle_time_range must satisfy 0.0 < low <= high"
            )
        if not (0.0 <= rw_lo <= rw_hi < 1.0):
            raise ValueError(
                "uncertainty.assisted_rework_rate_range must satisfy 0.0 <= low <= high < 1.0"
            )

        return (adopt_lo, adopt_hi), (ht_lo, ht_hi), (rw_lo, rw_hi)


@dataclass(frozen=True)
class MonteCarloReport:
    """Aggregated P10/P50/P90 distributions and driver correlations from Monte Carlo trials."""

    scenario_name: str
    trials: int
    seed: int
    horizon_months: int
    adoption_target_range: tuple[float, float]
    assisted_handle_time_range: tuple[float, float]
    assisted_rework_rate_range: tuple[float, float]
    npv: DistributionSummary
    payback_months: DistributionSummary | None
    steady_state_monthly_net_savings: DistributionSummary
    probability_positive_npv: float
    probability_of_payback: float
    payback_achieved_trials: int
    driver_correlations: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_name": self.scenario_name,
            "trials": self.trials,
            "seed": self.seed,
            "horizon_months": self.horizon_months,
            "parameter_ranges": {
                "adoption_target": [
                    _r(self.adoption_target_range[0], 4),
                    _r(self.adoption_target_range[1], 4),
                ],
                "assisted_handle_time_minutes": [
                    _r(self.assisted_handle_time_range[0], 4),
                    _r(self.assisted_handle_time_range[1], 4),
                ],
                "assisted_rework_rate": [
                    _r(self.assisted_rework_rate_range[0], 4),
                    _r(self.assisted_rework_rate_range[1], 4),
                ],
            },
            "npv": self.npv.to_dict(digits=2),
            "payback_months": (
                self.payback_months.to_dict(digits=2)
                if self.payback_months is not None
                else None
            ),
            "steady_state_monthly_net_savings": self.steady_state_monthly_net_savings.to_dict(
                digits=2
            ),
            "probability_positive_npv": _r(self.probability_positive_npv, 4),
            "probability_of_payback": _r(self.probability_of_payback, 4),
            "payback_achieved_trials": self.payback_achieved_trials,
            "driver_correlations": {
                k: _r(v, 4) for k, v in self.driver_correlations.items()
            },
        }


def _sample_triangular(rng: random.Random, lo: float, hi: float, mode: float) -> float:
    if lo == hi:
        return lo
    clamped_mode = min(hi, max(lo, mode))
    return rng.triangular(lo, hi, clamped_mode)


def run_monte_carlo_sensitivity(
    scenario: WorkflowScenario,
    config: UncertaintySpec | None = None,
    *,
    trials: int | None = None,
    seed: int | None = None,
) -> MonteCarloReport:
    """Run seeded Monte Carlo sensitivity analysis over adoption, handle time, and rework rate."""
    scenario.validate()
    spec = config if config is not None else UncertaintySpec()
    if trials is not None:
        spec = replace(spec, trials=trials)
    if seed is not None:
        spec = replace(spec, seed=seed)

    adopt_range, ht_range, rw_range = spec.resolve_ranges(scenario)
    adopt_lo, adopt_hi = adopt_range
    ht_lo, ht_hi = ht_range
    rw_lo, rw_hi = rw_range

    baseline_unit = compute_unit_economics(scenario.baseline, scenario.rework_model)
    baseline_cost_per_unit = baseline_unit.total_cost_per_unit

    horizon = scenario.horizon_months
    monthly_volume = scenario.monthly_volume
    upfront = scenario.investment.upfront_implementation_cost
    monthly_fixed = scenario.investment.monthly_fixed_cost
    monthly_discount = (1.0 + scenario.investment.discount_rate_annual) ** (1.0 / 12.0) - 1.0
    inv_discounts = [1.0 / ((1.0 + monthly_discount) ** m) for m in range(1, horizon + 1)]

    # Precompute normalized ramp progress per month so each trial avoids repeated branching.
    ramp_months = scenario.adoption.ramp_months
    is_s_curve = scenario.adoption.curve_type == "s_curve"
    eased_factors: list[float] = []
    for month in range(1, horizon + 1):
        if ramp_months == 0:
            eased_factors.append(1.0)
        else:
            p = min(1.0, max(0.0, (month - 1) / ramp_months))
            eased_factors.append(p * p * (3.0 - 2.0 * p) if is_s_curve else p)

    base_start = scenario.adoption.start_rate
    base_target = scenario.adoption.target_rate
    base_ht = scenario.assisted.handle_time_minutes
    base_rw = scenario.assisted.rework_rate
    rework_mult = scenario.assisted.rework_time_multiplier
    qa_minutes = scenario.assisted.qa_review_minutes
    labor_per_min = scenario.assisted.hourly_labor_cost / 60.0
    var_tool_cost = scenario.assisted.variable_tool_cost_per_unit
    is_geometric = scenario.rework_model == "geometric"

    rng = random.Random(spec.seed)

    npv_samples: list[float] = []
    payback_samples: list[float] = []
    steady_net_samples: list[float] = []
    sampled_adoptions: list[float] = []
    sampled_handle_times: list[float] = []
    sampled_reworks: list[float] = []
    positive_npv_count = 0

    for _ in range(spec.trials):
        target_rate = _sample_triangular(rng, adopt_lo, adopt_hi, base_target)
        handle_time = _sample_triangular(rng, ht_lo, ht_hi, base_ht)
        rework_rate = _sample_triangular(rng, rw_lo, rw_hi, base_rw)

        sampled_adoptions.append(target_rate)
        sampled_handle_times.append(handle_time)
        sampled_reworks.append(rework_rate)

        expected_rework = rework_rate / (1.0 - rework_rate) if is_geometric else rework_rate
        effective_minutes = handle_time + (expected_rework * handle_time * rework_mult) + qa_minutes
        assisted_cost_per_unit = effective_minutes * labor_per_min + var_tool_cost
        cost_saved_per_unit = baseline_cost_per_unit - assisted_cost_per_unit

        start_rate = min(base_start, target_rate)
        delta_rate = target_rate - start_rate
        vol_times_savings = monthly_volume * cost_saved_per_unit

        cumulative = -upfront
        npv = -upfront
        payback_month: float | None = 0.0 if upfront == 0.0 else None
        first_month_negative = False

        for idx in range(horizon):
            rate = target_rate if ramp_months == 0 else start_rate + delta_rate * eased_factors[idx]
            net_savings = rate * vol_times_savings - monthly_fixed
            prev_cumulative = cumulative
            cumulative += net_savings

            if idx == 0 and upfront == 0.0 and net_savings < 0.0:
                first_month_negative = True
                payback_month = None

            if payback_month is None and prev_cumulative < 0.0 <= cumulative:
                if net_savings > 0.0:
                    payback_month = idx + (-prev_cumulative / net_savings)
                elif not first_month_negative:
                    payback_month = float(idx + 1)

            npv += net_savings * inv_discounts[idx]

        steady_net = target_rate * vol_times_savings - monthly_fixed

        npv_samples.append(npv)
        steady_net_samples.append(steady_net)
        if npv > 0.0:
            positive_npv_count += 1
        if payback_month is not None:
            payback_samples.append(payback_month)

    npv_summary = DistributionSummary.from_samples(npv_samples)
    steady_summary = DistributionSummary.from_samples(steady_net_samples)
    payback_summary = (
        DistributionSummary.from_samples(payback_samples) if payback_samples else None
    )

    correlations = {
        "adoption_target": _pearson_correlation(sampled_adoptions, npv_samples),
        "assisted_handle_time": _pearson_correlation(sampled_handle_times, npv_samples),
        "assisted_rework_rate": _pearson_correlation(sampled_reworks, npv_samples),
    }

    return MonteCarloReport(
        scenario_name=scenario.name,
        trials=spec.trials,
        seed=spec.seed,
        horizon_months=horizon,
        adoption_target_range=adopt_range,
        assisted_handle_time_range=ht_range,
        assisted_rework_rate_range=rw_range,
        npv=npv_summary,
        payback_months=payback_summary,
        steady_state_monthly_net_savings=steady_summary,
        probability_positive_npv=positive_npv_count / spec.trials,
        probability_of_payback=len(payback_samples) / spec.trials,
        payback_achieved_trials=len(payback_samples),
        driver_correlations=correlations,
    )


def run_benchmark(trials: int = 1000, seed: int = 42) -> dict[str, Any]:
    """Run a fast deterministic multi-scenario Monte Carlo benchmark and return JSON receipts."""
    if trials < 1:
        raise ValueError("trials must be >= 1")

    base = demo_scenario()
    profiles = [
        base,
        replace(
            base,
            name="High-Volume Contact Center",
            monthly_volume=8000.0,
            horizon_months=36,
        ),
        replace(
            base,
            name="High-Rework Stress Profile",
            assisted=replace(base.assisted, rework_rate=0.35, qa_review_minutes=5.0),
        ),
    ]

    t0 = time.perf_counter()
    receipts: list[dict[str, Any]] = []
    for idx, profile in enumerate(profiles):
        mc = run_monte_carlo_sensitivity(profile, trials=trials, seed=seed + idx)
        receipts.append(
            {
                "scenario_name": mc.scenario_name,
                "horizon_months": mc.horizon_months,
                "trials": mc.trials,
                "seed": mc.seed,
                "npv_p10": _r(mc.npv.p10, 2),
                "npv_p50": _r(mc.npv.p50, 2),
                "npv_p90": _r(mc.npv.p90, 2),
                "payback_p50": (
                    _r(mc.payback_months.p50, 2) if mc.payback_months is not None else None
                ),
                "probability_positive_npv": _r(mc.probability_positive_npv, 4),
                "probability_of_payback": _r(mc.probability_of_payback, 4),
            }
        )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    total_trials = trials * len(profiles)
    trials_per_sec = (total_trials / (elapsed_ms / 1000.0)) if elapsed_ms > 0.0 else 0.0

    return {
        "benchmark": "workflow_roi_calc_monte_carlo",
        "seed": seed,
        "profiles_evaluated": len(profiles),
        "trials_per_profile": trials,
        "total_trials": total_trials,
        "elapsed_ms": _r(elapsed_ms, 3),
        "trials_per_second": _r(trials_per_sec, 1),
        "receipts": receipts,
    }
