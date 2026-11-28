"""Multi-horizon receding-horizon battery scheduler, cycle degradation, and benchmarking."""

from __future__ import annotations

from dataclasses import dataclass
import math
import time
from typing import Sequence

from .core import (
    BatterySpec,
    ForecastInput,
    GridConstraints,
    ProbabilisticLoadForecaster,
    ProbabilisticLoadPoint,
    build_synthetic_history,
)


@dataclass(frozen=True)
class CycleDegradationModel:
    """Nonlinear depth-of-discharge and charge/discharge reversal degradation model."""

    base_cost_per_mwh: float = 4.0
    dod_stress_weight: float = 1.5
    dod_exponent: float = 2.0
    reversal_penalty_usd: float = 2.5
    max_equivalent_cycles_budget: float | None = None
    excess_cycle_penalty_usd: float = 120.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.base_cost_per_mwh) or self.base_cost_per_mwh < 0.0:
            raise ValueError("base_cost_per_mwh must be finite and >= 0")
        if not math.isfinite(self.dod_stress_weight) or self.dod_stress_weight < 0.0:
            raise ValueError("dod_stress_weight must be finite and >= 0")
        if not math.isfinite(self.dod_exponent) or self.dod_exponent < 1.0:
            raise ValueError("dod_exponent must be finite and >= 1.0")
        if not math.isfinite(self.reversal_penalty_usd) or self.reversal_penalty_usd < 0.0:
            raise ValueError("reversal_penalty_usd must be finite and >= 0")
        if self.max_equivalent_cycles_budget is not None and (
            not math.isfinite(self.max_equivalent_cycles_budget)
            or self.max_equivalent_cycles_budget <= 0.0
        ):
            raise ValueError("max_equivalent_cycles_budget must be finite and > 0")
        if not math.isfinite(self.excess_cycle_penalty_usd) or self.excess_cycle_penalty_usd < 0.0:
            raise ValueError("excess_cycle_penalty_usd must be finite and >= 0")

    def step_cost(
        self,
        prev_power_mw: float,
        power_mw: float,
        soc_before_mwh: float,
        soc_after_mwh: float,
        capacity_mwh: float,
        step_hours: float,
    ) -> float:
        """Compute degradation cost for one interval including DoD stress and cycle reversal."""
        throughput_mwh = abs(power_mw) * step_hours
        if throughput_mwh <= 1e-12:
            return 0.0

        # Depth of discharge measured relative to full charge at midpoint of transition.
        avg_soc_frac = min(1.0, max(0.0, 0.5 * (soc_before_mwh + soc_after_mwh) / capacity_mwh))
        dod = 1.0 - avg_soc_frac
        stress_multiplier = 1.0 + self.dod_stress_weight * (dod ** self.dod_exponent)
        cost = throughput_mwh * self.base_cost_per_mwh * stress_multiplier

        # Penalize active charge <-> discharge direction reversals (micro-cycling stress).
        if prev_power_mw * power_mw < -1e-9:
            cost += self.reversal_penalty_usd
        return cost

    def estimate_equivalent_cycles(self, total_throughput_mwh: float, capacity_mwh: float) -> float:
        """Convert cumulative charge/discharge throughput into equivalent full cycles (EFC)."""
        if capacity_mwh <= 0.0:
            raise ValueError("capacity_mwh must be > 0")
        return max(0.0, total_throughput_mwh) / (2.0 * capacity_mwh)

    def budget_overage_penalty(self, equivalent_cycles: float) -> float:
        """Compute penalty when equivalent full cycles exceed the configured cycle budget."""
        if self.max_equivalent_cycles_budget is None:
            return 0.0
        overage = max(0.0, equivalent_cycles - self.max_equivalent_cycles_budget)
        return overage * self.excess_cycle_penalty_usd


@dataclass(frozen=True)
class RecedingHorizonConfig:
    """Configuration for rolling receding-horizon model predictive battery dispatch."""

    lookahead_steps: int = 8
    commit_steps: int = 1
    soc_grid_points: int = 15
    power_grid_points: int = 9
    terminal_value_weight: float = 0.5
    reserve_shortfall_escalation: float = 0.0
    degradation_model: CycleDegradationModel = CycleDegradationModel()

    def __post_init__(self) -> None:
        if self.lookahead_steps < 1:
            raise ValueError("lookahead_steps must be >= 1")
        if self.commit_steps < 1:
            raise ValueError("commit_steps must be >= 1")
        if self.commit_steps > self.lookahead_steps:
            raise ValueError("commit_steps must be <= lookahead_steps")
        if self.soc_grid_points < 3:
            raise ValueError("soc_grid_points must be >= 3")
        if self.power_grid_points < 3:
            raise ValueError("power_grid_points must be >= 3")
        if not (0.0 <= self.terminal_value_weight <= 2.0):
            raise ValueError("terminal_value_weight must lie in [0.0, 2.0]")
        if not math.isfinite(self.reserve_shortfall_escalation) or self.reserve_shortfall_escalation < 0.0:
            raise ValueError("reserve_shortfall_escalation must be finite and >= 0")


@dataclass(frozen=True)
class RecedingStepRecord:
    """Committed dispatch decision and itemized cost breakdown for one interval."""

    step: int
    hour_of_day: int
    window_index: int
    forecast_p50_mw: float
    forecast_p90_mw: float
    realized_load_mw: float
    price_per_mwh: float
    battery_power_mw: float
    grid_import_mw: float
    soc_mwh: float
    soc_fraction: float
    reserve_required_mw: float
    reserve_available_mw: float
    reserve_shortfall_mw: float
    unserved_load_mw: float
    energy_cost_usd: float
    degradation_cost_usd: float
    reserve_penalty_usd: float
    unserved_penalty_usd: float
    step_cost_usd: float

    def to_dict(self) -> dict[str, float | int]:
        return {
            "step": self.step,
            "hour_of_day": self.hour_of_day,
            "window_index": self.window_index,
            "forecast_p50_mw": round(self.forecast_p50_mw, 3),
            "forecast_p90_mw": round(self.forecast_p90_mw, 3),
            "realized_load_mw": round(self.realized_load_mw, 3),
            "price_per_mwh": round(self.price_per_mwh, 2),
            "battery_power_mw": round(self.battery_power_mw, 3),
            "grid_import_mw": round(self.grid_import_mw, 3),
            "soc_mwh": round(self.soc_mwh, 3),
            "soc_fraction": round(self.soc_fraction, 4),
            "reserve_required_mw": round(self.reserve_required_mw, 3),
            "reserve_available_mw": round(self.reserve_available_mw, 3),
            "reserve_shortfall_mw": round(self.reserve_shortfall_mw, 3),
            "unserved_load_mw": round(self.unserved_load_mw, 3),
            "energy_cost_usd": round(self.energy_cost_usd, 2),
            "degradation_cost_usd": round(self.degradation_cost_usd, 2),
            "reserve_penalty_usd": round(self.reserve_penalty_usd, 2),
            "unserved_penalty_usd": round(self.unserved_penalty_usd, 2),
            "step_cost_usd": round(self.step_cost_usd, 2),
        }


@dataclass(frozen=True)
class CounterfactualBaselineMetrics:
    """Summary metrics for a counterfactual reference dispatch policy."""

    name: str
    total_cost_usd: float
    energy_cost_usd: float
    degradation_cost_usd: float
    reserve_penalty_usd: float
    unserved_penalty_usd: float
    peak_grid_import_mw: float
    total_reserve_shortfall_mwh: float
    total_unserved_load_mwh: float
    equivalent_full_cycles: float

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "total_cost_usd": round(self.total_cost_usd, 2),
            "energy_cost_usd": round(self.energy_cost_usd, 2),
            "degradation_cost_usd": round(self.degradation_cost_usd, 2),
            "reserve_penalty_usd": round(self.reserve_penalty_usd, 2),
            "unserved_penalty_usd": round(self.unserved_penalty_usd, 2),
            "peak_grid_import_mw": round(self.peak_grid_import_mw, 3),
            "total_reserve_shortfall_mwh": round(self.total_reserve_shortfall_mwh, 3),
            "total_unserved_load_mwh": round(self.total_unserved_load_mwh, 3),
            "equivalent_full_cycles": round(self.equivalent_full_cycles, 4),
        }


@dataclass(frozen=True)
class CounterfactualSavingsReport:
    """Economic and reliability savings relative to counterfactual dispatch baselines."""

    no_battery: CounterfactualBaselineMetrics
    myopic_greedy: CounterfactualBaselineMetrics
    savings_vs_no_battery_usd: float
    savings_vs_no_battery_pct: float
    savings_vs_myopic_usd: float
    savings_vs_myopic_pct: float
    peak_reduction_vs_no_battery_mw: float
    reserve_shortfall_reduction_vs_no_battery_mwh: float

    def to_dict(self) -> dict[str, object]:
        return {
            "no_battery": self.no_battery.to_dict(),
            "myopic_greedy": self.myopic_greedy.to_dict(),
            "savings_vs_no_battery_usd": round(self.savings_vs_no_battery_usd, 2),
            "savings_vs_no_battery_pct": round(self.savings_vs_no_battery_pct, 2),
            "savings_vs_myopic_usd": round(self.savings_vs_myopic_usd, 2),
            "savings_vs_myopic_pct": round(self.savings_vs_myopic_pct, 2),
            "peak_reduction_vs_no_battery_mw": round(self.peak_reduction_vs_no_battery_mw, 3),
            "reserve_shortfall_reduction_vs_no_battery_mwh": round(
                self.reserve_shortfall_reduction_vs_no_battery_mwh, 3
            ),
        }


@dataclass(frozen=True)
class RecedingHorizonPlan:
    """Complete closed-loop receding-horizon schedule, costs, and counterfactuals."""

    lookahead_steps: int
    commit_steps: int
    windows_solved: int
    steps: list[RecedingStepRecord]
    total_cost_usd: float
    energy_cost_usd: float
    degradation_cost_usd: float
    cycle_budget_penalty_usd: float
    reserve_penalty_usd: float
    unserved_penalty_usd: float
    peak_grid_import_mw: float
    total_reserve_shortfall_mwh: float
    total_unserved_load_mwh: float
    battery_throughput_mwh: float
    equivalent_full_cycles: float
    feasible: bool
    counterfactuals: CounterfactualSavingsReport

    def to_dict(self, include_steps: bool = True) -> dict[str, object]:
        out: dict[str, object] = {
            "lookahead_steps": self.lookahead_steps,
            "commit_steps": self.commit_steps,
            "windows_solved": self.windows_solved,
            "feasible": self.feasible,
            "total_cost_usd": round(self.total_cost_usd, 2),
            "energy_cost_usd": round(self.energy_cost_usd, 2),
            "degradation_cost_usd": round(self.degradation_cost_usd, 2),
            "cycle_budget_penalty_usd": round(self.cycle_budget_penalty_usd, 2),
            "reserve_penalty_usd": round(self.reserve_penalty_usd, 2),
            "unserved_penalty_usd": round(self.unserved_penalty_usd, 2),
            "peak_grid_import_mw": round(self.peak_grid_import_mw, 3),
            "total_reserve_shortfall_mwh": round(self.total_reserve_shortfall_mwh, 3),
            "total_unserved_load_mwh": round(self.total_unserved_load_mwh, 3),
            "battery_throughput_mwh": round(self.battery_throughput_mwh, 3),
            "equivalent_full_cycles": round(self.equivalent_full_cycles, 4),
            "counterfactuals": self.counterfactuals.to_dict(),
        }
        if include_steps:
            out["steps"] = [s.to_dict() for s in self.steps]
        return out


@dataclass(frozen=True)
class HorizonEvaluationRow:
    """Single horizon result inside a multi-horizon trade-off sweep."""

    lookahead_steps: int
    total_cost_usd: float
    degradation_cost_usd: float
    reserve_penalty_usd: float
    equivalent_full_cycles: float
    savings_vs_no_battery_usd: float
    savings_vs_myopic_usd: float
    feasible: bool
    solve_ms: float

    def to_dict(self) -> dict[str, object]:
        return {
            "lookahead_steps": self.lookahead_steps,
            "total_cost_usd": round(self.total_cost_usd, 2),
            "degradation_cost_usd": round(self.degradation_cost_usd, 2),
            "reserve_penalty_usd": round(self.reserve_penalty_usd, 2),
            "equivalent_full_cycles": round(self.equivalent_full_cycles, 4),
            "savings_vs_no_battery_usd": round(self.savings_vs_no_battery_usd, 2),
            "savings_vs_myopic_usd": round(self.savings_vs_myopic_usd, 2),
            "feasible": self.feasible,
            "solve_ms": round(self.solve_ms, 3),
        }


def _reserve_penalty(
    reserve_shortfall_mw: float,
    grid: GridConstraints,
    escalation: float,
) -> float:
    if reserve_shortfall_mw <= 0.0:
        return 0.0
    dt = grid.step_hours
    linear = reserve_shortfall_mw * grid.reserve_shortfall_penalty_per_mwh * dt
    quadratic = escalation * (reserve_shortfall_mw * reserve_shortfall_mw) * dt
    return linear + quadratic


def _evaluate_no_battery_counterfactual(
    forecast: Sequence[ProbabilisticLoadPoint],
    realized_loads: Sequence[float],
    grid: GridConstraints,
    escalation: float,
) -> CounterfactualBaselineMetrics:
    dt = grid.step_hours
    prev_import = grid.initial_grid_import_mw
    energy_cost = 0.0
    reserve_penalty = 0.0
    unserved_penalty = 0.0
    peak_import = 0.0
    total_res_shortfall = 0.0
    total_unserved = 0.0

    for pt, load_mw in zip(forecast, realized_loads):
        max_by_ramp = min(grid.max_grid_import_mw, prev_import + grid.thermal_ramp_mw_per_step)
        min_by_ramp = max(0.0, prev_import - grid.thermal_ramp_mw_per_step)
        actual_import = min(max_by_ramp, max(min_by_ramp, load_mw))
        unserved = max(0.0, load_mw - actual_import)

        reserve_req = (
            grid.spinning_reserve_fraction * pt.p90_mw + max(0.0, pt.p90_mw - pt.p50_mw)
        )
        grid_headroom = max(
            0.0,
            min(grid.max_grid_import_mw, actual_import + grid.thermal_ramp_mw_per_step) - actual_import,
        )
        res_shortfall = max(0.0, reserve_req - grid_headroom)

        energy_cost += actual_import * pt.price_per_mwh * dt
        reserve_penalty += _reserve_penalty(res_shortfall, grid, escalation)
        unserved_penalty += unserved * grid.unserved_load_penalty_per_mwh * dt
        peak_import = max(peak_import, actual_import)
        total_res_shortfall += res_shortfall * dt
        total_unserved += unserved * dt
        prev_import = actual_import

    return CounterfactualBaselineMetrics(
        name="no_battery",
        total_cost_usd=energy_cost + reserve_penalty + unserved_penalty,
        energy_cost_usd=energy_cost,
        degradation_cost_usd=0.0,
        reserve_penalty_usd=reserve_penalty,
        unserved_penalty_usd=unserved_penalty,
        peak_grid_import_mw=peak_import,
        total_reserve_shortfall_mwh=total_res_shortfall,
        total_unserved_load_mwh=total_unserved,
        equivalent_full_cycles=0.0,
    )


def _evaluate_myopic_counterfactual(
    forecast: Sequence[ProbabilisticLoadPoint],
    realized_loads: Sequence[float],
    battery: BatterySpec,
    grid: GridConstraints,
    degradation: CycleDegradationModel,
    escalation: float,
) -> CounterfactualBaselineMetrics:
    """Single-step price-threshold greedy heuristic without multi-horizon lookahead."""
    dt = grid.step_hours
    eta_c = battery.charge_efficiency
    eta_d = battery.discharge_efficiency
    min_soc = battery.min_soc_mwh
    max_soc = battery.max_soc_mwh

    prices_sorted = sorted(pt.price_per_mwh for pt in forecast)
    low_thresh = prices_sorted[len(prices_sorted) // 3]
    high_thresh = prices_sorted[(2 * len(prices_sorted)) // 3]

    soc = battery.capacity_mwh * battery.initial_soc_fraction
    prev_p = battery.initial_power_mw
    prev_import = grid.initial_grid_import_mw

    energy_cost = 0.0
    deg_cost = 0.0
    reserve_penalty = 0.0
    unserved_penalty = 0.0
    peak_import = 0.0
    total_res_shortfall = 0.0
    total_unserved = 0.0
    throughput = 0.0

    for pt, load_mw in zip(forecast, realized_loads):
        if pt.price_per_mwh >= high_thresh:
            target_p = battery.max_discharge_mw
        elif pt.price_per_mwh <= low_thresh:
            target_p = -battery.max_charge_mw
        else:
            target_p = 0.0

        # Clamp by battery ramp limits and SoC bounds.
        p_min = max(-battery.max_charge_mw, prev_p - battery.max_ramp_mw_per_step)
        p_max = min(battery.max_discharge_mw, prev_p + battery.max_ramp_mw_per_step)
        max_discharge_soc = max(0.0, (soc - min_soc) * eta_d / dt)
        max_charge_soc = max(0.0, (max_soc - soc) / (eta_c * dt))
        p_batt = min(p_max, max_discharge_soc, max(p_min, -max_charge_soc, target_p))

        if p_batt >= 0.0:
            soc_after = max(min_soc, soc - (p_batt * dt) / eta_d)
        else:
            soc_after = min(max_soc, soc + (-p_batt * dt) * eta_c)

        max_by_ramp = min(grid.max_grid_import_mw, prev_import + grid.thermal_ramp_mw_per_step)
        min_by_ramp = max(0.0, prev_import - grid.thermal_ramp_mw_per_step)
        desired_import = max(0.0, load_mw - p_batt)
        actual_import = min(max_by_ramp, max(min_by_ramp, desired_import))
        unserved = max(0.0, load_mw - (actual_import + p_batt))

        reserve_req = (
            grid.spinning_reserve_fraction * pt.p90_mw + max(0.0, pt.p90_mw - pt.p50_mw)
        )
        grid_headroom = max(
            0.0,
            min(grid.max_grid_import_mw, actual_import + grid.thermal_ramp_mw_per_step) - actual_import,
        )
        max_batt_up = min(
            battery.max_discharge_mw,
            p_batt + battery.max_ramp_mw_per_step,
            max(0.0, (soc_after - min_soc) * eta_d / dt),
        )
        batt_headroom = max(0.0, max_batt_up - p_batt)
        res_shortfall = max(0.0, reserve_req - (grid_headroom + batt_headroom))

        energy_cost += actual_import * pt.price_per_mwh * dt
        deg_cost += degradation.step_cost(prev_p, p_batt, soc, soc_after, battery.capacity_mwh, dt)
        reserve_penalty += _reserve_penalty(res_shortfall, grid, escalation)
        unserved_penalty += unserved * grid.unserved_load_penalty_per_mwh * dt
        peak_import = max(peak_import, actual_import)
        total_res_shortfall += res_shortfall * dt
        total_unserved += unserved * dt
        throughput += abs(p_batt) * dt

        soc = soc_after
        prev_p = p_batt
        prev_import = actual_import

    efc = degradation.estimate_equivalent_cycles(throughput, battery.capacity_mwh)
    budget_pen = degradation.budget_overage_penalty(efc)
    total_deg = deg_cost + budget_pen
    return CounterfactualBaselineMetrics(
        name="myopic_greedy",
        total_cost_usd=energy_cost + total_deg + reserve_penalty + unserved_penalty,
        energy_cost_usd=energy_cost,
        degradation_cost_usd=total_deg,
        reserve_penalty_usd=reserve_penalty,
        unserved_penalty_usd=unserved_penalty,
        peak_grid_import_mw=peak_import,
        total_reserve_shortfall_mwh=total_res_shortfall,
        total_unserved_load_mwh=total_unserved,
        equivalent_full_cycles=efc,
    )


class RecedingHorizonScheduler:
    """Rolling model-predictive battery scheduler with nonlinear cycle degradation."""

    def __init__(self, config: RecedingHorizonConfig | None = None) -> None:
        self.config = config or RecedingHorizonConfig()

    def _solve_window(
        self,
        window: Sequence[ProbabilisticLoadPoint],
        battery: BatterySpec,
        grid: GridConstraints,
        soc_init_mwh: float,
        power_init_mw: float,
        grid_import_init_mw: float,
        soc_values: list[float],
        power_values: list[float],
        allowed_next_powers: list[list[int]],
    ) -> list[float]:
        """Solve one finite-horizon lookahead DP and return planned battery powers."""
        cfg = self.config
        deg = cfg.degradation_model
        dt = grid.step_hours
        eta_c = battery.charge_efficiency
        eta_d = battery.discharge_efficiency
        min_soc = battery.min_soc_mwh
        max_soc = battery.max_soc_mwh
        cap = battery.capacity_mwh
        max_grid = grid.max_grid_import_mw
        therm_ramp = grid.thermal_ramp_mw_per_step
        max_dis = battery.max_discharge_mw
        batt_ramp = battery.max_ramp_mw_per_step
        res_frac = grid.spinning_reserve_fraction
        res_pen_rate = grid.reserve_shortfall_penalty_per_mwh
        uns_pen_rate = grid.unserved_load_penalty_per_mwh
        escalation = cfg.reserve_shortfall_escalation

        n_soc = len(soc_values)
        soc_span = max_soc - min_soc
        inv_soc_step = (n_soc - 1) / soc_span

        def nearest_soc(val: float) -> int:
            if val <= min_soc:
                return 0
            if val >= max_soc:
                return n_soc - 1
            idx = int(round((val - min_soc) * inv_soc_step))
            return 0 if idx < 0 else (n_soc - 1 if idx >= n_soc else idx)

        init_s = nearest_soc(soc_init_mwh)
        init_p = min(range(len(power_values)), key=lambda i: abs(power_values[i] - power_init_mw))

        n_steps = len(window)
        inf = float("inf")
        dp_cost: list[dict[tuple[int, int], float]] = [{} for _ in range(n_steps + 1)]
        dp_grid: list[dict[tuple[int, int], float]] = [{} for _ in range(n_steps + 1)]
        backptr: list[dict[tuple[int, int], tuple[tuple[int, int], float]]] = [
            {} for _ in range(n_steps + 1)
        ]

        dp_cost[0][(init_s, init_p)] = 0.0
        dp_grid[0][(init_s, init_p)] = grid_import_init_mw

        # Precompute recursive-feasibility stopping energy margins for each discrete power level
        # so a rolling window never terminates in a ramp-trapped state at min_soc or max_soc.
        min_soc_required_by_power: list[float] = []
        max_soc_allowed_by_power: list[float] = []
        for p_val in power_values:
            rem = abs(p_val)
            stop_energy = 0.0
            while rem > batt_ramp + 1e-9:
                rem -= batt_ramp
                stop_energy += rem * dt
            if p_val > 0.0:
                min_soc_required_by_power.append(min_soc + stop_energy / eta_d)
                max_soc_allowed_by_power.append(max_soc)
            elif p_val < 0.0:
                min_soc_required_by_power.append(min_soc)
                max_soc_allowed_by_power.append(max_soc - stop_energy * eta_c)
            else:
                min_soc_required_by_power.append(min_soc)
                max_soc_allowed_by_power.append(max_soc)

        zero_p_idx = min(range(len(power_values)), key=lambda i: abs(power_values[i]))

        for t, pt in enumerate(window):
            p50 = pt.p50_mw
            p90 = pt.p90_mw
            price = pt.price_per_mwh
            reserve_req = res_frac * p90 + (p90 - p50 if p90 > p50 else 0.0)

            cur_cost = dp_cost[t]
            cur_grid = dp_grid[t]
            nxt_cost = dp_cost[t + 1]
            nxt_grid = dp_grid[t + 1]
            nxt_back = backptr[t + 1]

            for (s_idx, p_prev_idx), base_cost in cur_cost.items():
                soc_before = soc_values[s_idx]
                p_prev = power_values[p_prev_idx]
                prev_imp = cur_grid[(s_idx, p_prev_idx)]
                max_imp = max_grid if prev_imp + therm_ramp > max_grid else prev_imp + therm_ramp
                min_imp = 0.0 if prev_imp - therm_ramp < 0.0 else prev_imp - therm_ramp

                for p_next_idx in allowed_next_powers[p_prev_idx]:
                    p_batt = power_values[p_next_idx]
                    if p_batt >= 0.0:
                        soc_after = soc_before - (p_batt * dt) / eta_d
                    else:
                        soc_after = soc_before + (-p_batt * dt) * eta_c

                    if (
                        soc_after < min_soc_required_by_power[p_next_idx] - 1e-6
                        or soc_after > max_soc_allowed_by_power[p_next_idx] + 1e-6
                    ):
                        continue
                    if soc_after < min_soc:
                        soc_after = min_soc
                    elif soc_after > max_soc:
                        soc_after = max_soc

                    s_next = nearest_soc(soc_after)
                    # Verify snapped grid point also satisfies recursive feasibility.
                    snapped_soc = soc_values[s_next]
                    if (
                        snapped_soc < min_soc_required_by_power[p_next_idx] - 1e-6
                        or snapped_soc > max_soc_allowed_by_power[p_next_idx] + 1e-6
                    ):
                        continue

                    desired_imp = p50 - p_batt
                    if desired_imp < 0.0:
                        desired_imp = 0.0
                    actual_imp = max_imp if desired_imp > max_imp else (min_imp if desired_imp < min_imp else desired_imp)
                    unserved = p50 - (actual_imp + p_batt)
                    if unserved < 0.0:
                        unserved = 0.0

                    grid_headroom = (
                        max_grid if actual_imp + therm_ramp > max_grid else actual_imp + therm_ramp
                    ) - actual_imp
                    if grid_headroom < 0.0:
                        grid_headroom = 0.0

                    soc_up_lim = (soc_after - min_soc) * eta_d / dt
                    if soc_up_lim < 0.0:
                        soc_up_lim = 0.0
                    ramp_up_lim = p_batt + batt_ramp
                    max_batt_up = max_dis if max_dis < ramp_up_lim else ramp_up_lim
                    if soc_up_lim < max_batt_up:
                        max_batt_up = soc_up_lim
                    batt_headroom = max_batt_up - p_batt
                    if batt_headroom < 0.0:
                        batt_headroom = 0.0

                    res_shortfall = reserve_req - (grid_headroom + batt_headroom)
                    if res_shortfall < 0.0:
                        res_shortfall = 0.0

                    deg_cost = deg.step_cost(p_prev, p_batt, soc_before, soc_after, cap, dt)
                    res_pen = (
                        res_shortfall * res_pen_rate * dt
                        + escalation * res_shortfall * res_shortfall * dt
                    )
                    step_cost = (
                        actual_imp * price * dt
                        + deg_cost
                        + res_pen
                        + unserved * uns_pen_rate * dt
                    )

                    cand = base_cost + step_cost
                    nxt_state = (s_next, p_next_idx)
                    if cand < nxt_cost.get(nxt_state, inf):
                        nxt_cost[nxt_state] = cand
                        nxt_grid[nxt_state] = actual_imp
                        nxt_back[nxt_state] = ((s_idx, p_prev_idx), p_batt)

            # Defensive BMS curtailment fallback to 0 MW if caller supplied an infeasible initial state.
            if not nxt_cost:
                for (s_idx, p_prev_idx), base_cost in cur_cost.items():
                    prev_imp = cur_grid[(s_idx, p_prev_idx)]
                    max_imp = min(max_grid, prev_imp + therm_ramp)
                    min_imp = max(0.0, prev_imp - therm_ramp)
                    actual_imp = min(max_imp, max(min_imp, p50))
                    unserved = max(0.0, p50 - actual_imp)
                    nxt_state = (s_idx, zero_p_idx)
                    step_cost = actual_imp * price * dt + unserved * uns_pen_rate * dt
                    cand = base_cost + step_cost
                    if cand < nxt_cost.get(nxt_state, inf):
                        nxt_cost[nxt_state] = cand
                        nxt_grid[nxt_state] = actual_imp
                        nxt_back[nxt_state] = ((s_idx, p_prev_idx), 0.0)

        avg_price = sum(pt.price_per_mwh for pt in window) / n_steps
        term_weight = cfg.terminal_value_weight
        best_state = min(
            dp_cost[n_steps].keys(),
            key=lambda st: dp_cost[n_steps][st]
            - term_weight * avg_price * (soc_values[st[0]] - soc_init_mwh),
        )

        planned_powers: list[float] = [0.0] * n_steps
        state = best_state
        for t in range(n_steps, 0, -1):
            prev_state, p_batt = backptr[t][state]
            planned_powers[t - 1] = p_batt
            state = prev_state
        return planned_powers

    def schedule(
        self,
        forecast: Sequence[ProbabilisticLoadPoint],
        battery: BatterySpec,
        grid: GridConstraints,
        realized_loads_mw: Sequence[float] | None = None,
    ) -> RecedingHorizonPlan:
        """Execute closed-loop receding-horizon scheduling over the full forecast sequence."""
        if not forecast:
            raise ValueError("forecast must contain at least one interval")
        if realized_loads_mw is not None:
            if len(realized_loads_mw) != len(forecast):
                raise ValueError("realized_loads_mw must match forecast length")
            if any((not math.isfinite(v)) or v < 0.0 for v in realized_loads_mw):
                raise ValueError("realized_loads_mw values must be finite and >= 0")
            realized = list(realized_loads_mw)
        else:
            realized = [pt.p50_mw for pt in forecast]

        cfg = self.config
        deg = cfg.degradation_model
        dt = grid.step_hours
        eta_c = battery.charge_efficiency
        eta_d = battery.discharge_efficiency
        min_soc = battery.min_soc_mwh
        max_soc = battery.max_soc_mwh

        soc_values = [
            min_soc + (max_soc - min_soc) * i / (cfg.soc_grid_points - 1)
            for i in range(cfg.soc_grid_points)
        ]
        power_set = {0.0, -battery.max_charge_mw, battery.max_discharge_mw}
        for i in range(cfg.power_grid_points):
            val = -battery.max_charge_mw + (
                battery.max_charge_mw + battery.max_discharge_mw
            ) * i / (cfg.power_grid_points - 1)
            power_set.add(round(val, 6))
        power_values = sorted(power_set)

        allowed_next_powers: list[list[int]] = []
        for p_idx, p_prev in enumerate(power_values):
            neighbors = [
                n_idx
                for n_idx, p_next in enumerate(power_values)
                if abs(p_next - p_prev) <= battery.max_ramp_mw_per_step + 1e-9
            ]
            allowed_next_powers.append(neighbors if neighbors else [p_idx])

        soc = battery.capacity_mwh * battery.initial_soc_fraction
        prev_power = battery.initial_power_mw
        prev_import = grid.initial_grid_import_mw

        committed: list[RecedingStepRecord] = []
        windows_solved = 0
        n_total = len(forecast)
        cursor = 0

        while cursor < n_total:
            window_end = min(n_total, cursor + cfg.lookahead_steps)
            window = forecast[cursor:window_end]
            planned_powers = self._solve_window(
                window=window,
                battery=battery,
                grid=grid,
                soc_init_mwh=soc,
                power_init_mw=prev_power,
                grid_import_init_mw=prev_import,
                soc_values=soc_values,
                power_values=power_values,
                allowed_next_powers=allowed_next_powers,
            )

            to_commit = min(cfg.commit_steps, len(window))
            for k in range(to_commit):
                idx = cursor + k
                pt = forecast[idx]
                load_mw = realized[idx]
                raw_p = planned_powers[k]

                # Project planned power onto exact continuous physical bounds at execution time.
                p_min = max(-battery.max_charge_mw, prev_power - battery.max_ramp_mw_per_step)
                p_max = min(battery.max_discharge_mw, prev_power + battery.max_ramp_mw_per_step)
                max_dis_soc = max(0.0, (soc - min_soc) * eta_d / dt)
                max_chg_soc = max(0.0, (max_soc - soc) / (eta_c * dt))
                p_batt = min(p_max, max_dis_soc, max(p_min, -max_chg_soc, raw_p))

                if p_batt >= 0.0:
                    soc_after = min(max_soc, max(min_soc, soc - (p_batt * dt) / eta_d))
                else:
                    soc_after = min(max_soc, max(min_soc, soc + (-p_batt * dt) * eta_c))

                max_by_ramp = min(
                    grid.max_grid_import_mw, prev_import + grid.thermal_ramp_mw_per_step
                )
                min_by_ramp = max(0.0, prev_import - grid.thermal_ramp_mw_per_step)
                desired_import = max(0.0, load_mw - p_batt)
                actual_import = min(max_by_ramp, max(min_by_ramp, desired_import))
                unserved = max(0.0, load_mw - (actual_import + p_batt))

                reserve_req = (
                    grid.spinning_reserve_fraction * pt.p90_mw + max(0.0, pt.p90_mw - pt.p50_mw)
                )
                grid_headroom = max(
                    0.0,
                    min(grid.max_grid_import_mw, actual_import + grid.thermal_ramp_mw_per_step)
                    - actual_import,
                )
                max_batt_up = min(
                    battery.max_discharge_mw,
                    p_batt + battery.max_ramp_mw_per_step,
                    max(0.0, (soc_after - min_soc) * eta_d / dt),
                )
                batt_headroom = max(0.0, max_batt_up - p_batt)
                reserve_avail = grid_headroom + batt_headroom
                reserve_shortfall = max(0.0, reserve_req - reserve_avail)

                energy_cost = actual_import * pt.price_per_mwh * dt
                deg_cost = deg.step_cost(
                    prev_power, p_batt, soc, soc_after, battery.capacity_mwh, dt
                )
                res_pen = _reserve_penalty(
                    reserve_shortfall, grid, cfg.reserve_shortfall_escalation
                )
                uns_pen = unserved * grid.unserved_load_penalty_per_mwh * dt
                step_cost = energy_cost + deg_cost + res_pen + uns_pen

                committed.append(
                    RecedingStepRecord(
                        step=pt.step,
                        hour_of_day=pt.hour_of_day,
                        window_index=windows_solved,
                        forecast_p50_mw=pt.p50_mw,
                        forecast_p90_mw=pt.p90_mw,
                        realized_load_mw=load_mw,
                        price_per_mwh=pt.price_per_mwh,
                        battery_power_mw=p_batt,
                        grid_import_mw=actual_import,
                        soc_mwh=soc_after,
                        soc_fraction=soc_after / battery.capacity_mwh,
                        reserve_required_mw=reserve_req,
                        reserve_available_mw=reserve_avail,
                        reserve_shortfall_mw=reserve_shortfall,
                        unserved_load_mw=unserved,
                        energy_cost_usd=energy_cost,
                        degradation_cost_usd=deg_cost,
                        reserve_penalty_usd=res_pen,
                        unserved_penalty_usd=uns_pen,
                        step_cost_usd=step_cost,
                    )
                )

                soc = soc_after
                prev_power = p_batt
                prev_import = actual_import

            windows_solved += 1
            cursor += to_commit

        energy_total = sum(s.energy_cost_usd for s in committed)
        deg_total = sum(s.degradation_cost_usd for s in committed)
        res_pen_total = sum(s.reserve_penalty_usd for s in committed)
        uns_pen_total = sum(s.unserved_penalty_usd for s in committed)
        throughput = sum(abs(s.battery_power_mw) * dt for s in committed)
        efc = deg.estimate_equivalent_cycles(throughput, battery.capacity_mwh)
        cycle_budget_pen = deg.budget_overage_penalty(efc)
        total_cost = energy_total + deg_total + cycle_budget_pen + res_pen_total + uns_pen_total

        peak_import = max(s.grid_import_mw for s in committed)
        total_res_shortfall = sum(s.reserve_shortfall_mw * dt for s in committed)
        total_unserved = sum(s.unserved_load_mw * dt for s in committed)
        feasible = (total_unserved <= 1e-6) and (total_res_shortfall <= 1e-6)

        no_batt = _evaluate_no_battery_counterfactual(
            forecast, realized, grid, cfg.reserve_shortfall_escalation
        )
        myopic = _evaluate_myopic_counterfactual(
            forecast, realized, battery, grid, deg, cfg.reserve_shortfall_escalation
        )

        sav_no_batt = no_batt.total_cost_usd - total_cost
        sav_no_batt_pct = (
            (100.0 * sav_no_batt / no_batt.total_cost_usd) if no_batt.total_cost_usd > 0.0 else 0.0
        )
        sav_myopic = myopic.total_cost_usd - total_cost
        sav_myopic_pct = (
            (100.0 * sav_myopic / myopic.total_cost_usd) if myopic.total_cost_usd > 0.0 else 0.0
        )

        counterfactuals = CounterfactualSavingsReport(
            no_battery=no_batt,
            myopic_greedy=myopic,
            savings_vs_no_battery_usd=sav_no_batt,
            savings_vs_no_battery_pct=sav_no_batt_pct,
            savings_vs_myopic_usd=sav_myopic,
            savings_vs_myopic_pct=sav_myopic_pct,
            peak_reduction_vs_no_battery_mw=no_batt.peak_grid_import_mw - peak_import,
            reserve_shortfall_reduction_vs_no_battery_mwh=(
                no_batt.total_reserve_shortfall_mwh - total_res_shortfall
            ),
        )

        return RecedingHorizonPlan(
            lookahead_steps=cfg.lookahead_steps,
            commit_steps=cfg.commit_steps,
            windows_solved=windows_solved,
            steps=committed,
            total_cost_usd=total_cost,
            energy_cost_usd=energy_total,
            degradation_cost_usd=deg_total,
            cycle_budget_penalty_usd=cycle_budget_pen,
            reserve_penalty_usd=res_pen_total,
            unserved_penalty_usd=uns_pen_total,
            peak_grid_import_mw=peak_import,
            total_reserve_shortfall_mwh=total_res_shortfall,
            total_unserved_load_mwh=total_unserved,
            battery_throughput_mwh=throughput,
            equivalent_full_cycles=efc,
            feasible=feasible,
            counterfactuals=counterfactuals,
        )


def schedule_receding_horizon(
    forecast: Sequence[ProbabilisticLoadPoint],
    battery: BatterySpec,
    grid: GridConstraints,
    config: RecedingHorizonConfig | None = None,
    realized_loads_mw: Sequence[float] | None = None,
) -> RecedingHorizonPlan:
    """Convenience entry point for receding-horizon battery scheduling."""
    return RecedingHorizonScheduler(config).schedule(
        forecast=forecast,
        battery=battery,
        grid=grid,
        realized_loads_mw=realized_loads_mw,
    )


def compare_horizons(
    forecast: Sequence[ProbabilisticLoadPoint],
    battery: BatterySpec,
    grid: GridConstraints,
    lookahead_horizons: Sequence[int],
    base_config: RecedingHorizonConfig | None = None,
    realized_loads_mw: Sequence[float] | None = None,
) -> list[HorizonEvaluationRow]:
    """Sweep multiple lookahead horizons and record cost, degradation, savings, and runtime."""
    if not lookahead_horizons:
        raise ValueError("lookahead_horizons must be non-empty")
    template = base_config or RecedingHorizonConfig()
    rows: list[HorizonEvaluationRow] = []

    for horizon in lookahead_horizons:
        cfg = RecedingHorizonConfig(
            lookahead_steps=horizon,
            commit_steps=min(template.commit_steps, horizon),
            soc_grid_points=template.soc_grid_points,
            power_grid_points=template.power_grid_points,
            terminal_value_weight=template.terminal_value_weight,
            reserve_shortfall_escalation=template.reserve_shortfall_escalation,
            degradation_model=template.degradation_model,
        )
        t0 = time.perf_counter()
        plan = schedule_receding_horizon(
            forecast=forecast,
            battery=battery,
            grid=grid,
            config=cfg,
            realized_loads_mw=realized_loads_mw,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        rows.append(
            HorizonEvaluationRow(
                lookahead_steps=horizon,
                total_cost_usd=plan.total_cost_usd,
                degradation_cost_usd=plan.degradation_cost_usd + plan.cycle_budget_penalty_usd,
                reserve_penalty_usd=plan.reserve_penalty_usd,
                equivalent_full_cycles=plan.equivalent_full_cycles,
                savings_vs_no_battery_usd=plan.counterfactuals.savings_vs_no_battery_usd,
                savings_vs_myopic_usd=plan.counterfactuals.savings_vs_myopic_usd,
                feasible=plan.feasible,
                solve_ms=elapsed_ms,
            )
        )
    return rows


def run_benchmark(horizon_hours: int = 48) -> dict[str, object]:
    """Run a fast, deterministic multi-horizon receding-horizon stress benchmark."""
    if horizon_hours < 12:
        raise ValueError("horizon_hours must be >= 12")

    t_start = time.perf_counter()
    history = build_synthetic_history(days=7)
    forecaster = ProbabilisticLoadForecaster().fit(history)

    inputs: list[ForecastInput] = []
    for step in range(horizon_hours):
        hour = step % 24
        day_offset = step // 24
        temp_c = 24.5 + 1.5 * day_offset + 7.5 * math.sin(2.0 * math.pi * (hour - 9) / 24.0)
        if 17 <= hour <= 21:
            price = 155.0 + 20.0 * (1.0 - abs(hour - 19) / 3.0)
        elif 10 <= hour <= 15:
            price = 28.0
        else:
            price = 46.0
        inputs.append(
            ForecastInput(
                step=step,
                hour_of_day=hour,
                temperature_c=temp_c,
                price_per_mwh=price,
                is_weekend=False,
            )
        )

    forecast = forecaster.predict(inputs)
    # Deterministic realized load perturbations inside P10-P90 band.
    realized = [
        max(0.0, pt.p50_mw + 0.45 * pt.sigma_mw * math.sin(0.7 * pt.step))
        for pt in forecast
    ]

    battery = BatterySpec(
        capacity_mwh=48.0,
        max_charge_mw=12.0,
        max_discharge_mw=12.0,
        max_ramp_mw_per_step=6.0,
        round_trip_efficiency=0.88,
        min_soc_fraction=0.10,
        max_soc_fraction=0.95,
        initial_soc_fraction=0.50,
        initial_power_mw=0.0,
        degradation_cost_per_mwh=4.0,
    )
    grid = GridConstraints(
        max_grid_import_mw=62.5,
        thermal_ramp_mw_per_step=18.0,
        initial_grid_import_mw=35.0,
        spinning_reserve_fraction=0.08,
        reserve_shortfall_penalty_per_mwh=280.0,
    )

    deg = CycleDegradationModel(
        base_cost_per_mwh=4.0,
        dod_stress_weight=1.5,
        dod_exponent=2.0,
        reversal_penalty_usd=2.5,
        max_equivalent_cycles_budget=2.5,
        excess_cycle_penalty_usd=100.0,
    )
    base_cfg = RecedingHorizonConfig(
        lookahead_steps=12,
        commit_steps=2,
        soc_grid_points=11,
        power_grid_points=7,
        reserve_shortfall_escalation=15.0,
        degradation_model=deg,
    )

    sweep: list[HorizonEvaluationRow] = []
    primary_plan: RecedingHorizonPlan | None = None
    for horizon in (4, 8, 12):
        cfg = RecedingHorizonConfig(
            lookahead_steps=horizon,
            commit_steps=min(base_cfg.commit_steps, horizon),
            soc_grid_points=base_cfg.soc_grid_points,
            power_grid_points=base_cfg.power_grid_points,
            terminal_value_weight=base_cfg.terminal_value_weight,
            reserve_shortfall_escalation=base_cfg.reserve_shortfall_escalation,
            degradation_model=base_cfg.degradation_model,
        )
        t0 = time.perf_counter()
        plan = schedule_receding_horizon(
            forecast=forecast,
            battery=battery,
            grid=grid,
            config=cfg,
            realized_loads_mw=realized,
        )
        solve_ms = (time.perf_counter() - t0) * 1000.0
        sweep.append(
            HorizonEvaluationRow(
                lookahead_steps=horizon,
                total_cost_usd=plan.total_cost_usd,
                degradation_cost_usd=plan.degradation_cost_usd + plan.cycle_budget_penalty_usd,
                reserve_penalty_usd=plan.reserve_penalty_usd,
                equivalent_full_cycles=plan.equivalent_full_cycles,
                savings_vs_no_battery_usd=plan.counterfactuals.savings_vs_no_battery_usd,
                savings_vs_myopic_usd=plan.counterfactuals.savings_vs_myopic_usd,
                feasible=plan.feasible,
                solve_ms=solve_ms,
            )
        )
        if horizon == 12:
            primary_plan = plan

    assert primary_plan is not None
    total_ms = (time.perf_counter() - t_start) * 1000.0
    total_steps_evaluated = horizon_hours * len(sweep)
    steps_per_sec = total_steps_evaluated / max(total_ms / 1000.0, 1e-6)

    return {
        "benchmark": "multi_horizon_receding_battery_dispatch",
        "horizon_hours": horizon_hours,
        "elapsed_ms": round(total_ms, 3),
        "steps_per_sec": round(steps_per_sec, 1),
        "primary_schedule": primary_plan.to_dict(include_steps=False),
        "horizon_sweep": [row.to_dict() for row in sweep],
    }
