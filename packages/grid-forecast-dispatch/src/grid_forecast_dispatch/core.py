"""Core probabilistic load forecasting and constrained battery dispatch logic."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

Z_90 = 1.2815515655446004  # 90th percentile of standard normal distribution


@dataclass(frozen=True)
class HistoricalInterval:
    """Single historical load observation used to fit the load forecaster."""

    hour_of_day: int
    load_mw: float
    temperature_c: float
    is_weekend: bool = False

    def __post_init__(self) -> None:
        if not (0 <= self.hour_of_day <= 23):
            raise ValueError(f"hour_of_day must be in 0..23, got {self.hour_of_day}")
        if not math.isfinite(self.load_mw) or self.load_mw < 0.0:
            raise ValueError(f"load_mw must be finite and >= 0, got {self.load_mw}")
        if not math.isfinite(self.temperature_c):
            raise ValueError(f"temperature_c must be finite, got {self.temperature_c}")


@dataclass(frozen=True)
class ForecastInput:
    """Exogenous weather and price inputs for one forecast horizon step."""

    step: int
    hour_of_day: int
    temperature_c: float
    price_per_mwh: float
    is_weekend: bool = False

    def __post_init__(self) -> None:
        if self.step < 0:
            raise ValueError(f"step must be >= 0, got {self.step}")
        if not (0 <= self.hour_of_day <= 23):
            raise ValueError(f"hour_of_day must be in 0..23, got {self.hour_of_day}")
        if not math.isfinite(self.temperature_c):
            raise ValueError(f"temperature_c must be finite, got {self.temperature_c}")
        if not math.isfinite(self.price_per_mwh):
            raise ValueError(f"price_per_mwh must be finite, got {self.price_per_mwh}")


@dataclass(frozen=True)
class ProbabilisticLoadPoint:
    """Calibrated P10/P50/P90 load forecast for a single dispatch interval."""

    step: int
    hour_of_day: int
    p10_mw: float
    p50_mw: float
    p90_mw: float
    sigma_mw: float
    price_per_mwh: float

    def __post_init__(self) -> None:
        if not (0 <= self.hour_of_day <= 23):
            raise ValueError(f"hour_of_day must be in 0..23, got {self.hour_of_day}")
        if self.p10_mw < 0.0 or self.p50_mw < self.p10_mw or self.p90_mw < self.p50_mw:
            raise ValueError(
                "Quantiles must satisfy 0 <= p10_mw <= p50_mw <= p90_mw, "
                f"got ({self.p10_mw}, {self.p50_mw}, {self.p90_mw})"
            )
        if self.sigma_mw < 0.0 or not math.isfinite(self.sigma_mw):
            raise ValueError(f"sigma_mw must be finite and >= 0, got {self.sigma_mw}")

    def to_dict(self) -> dict[str, float | int]:
        return {
            "step": self.step,
            "hour_of_day": self.hour_of_day,
            "p10_mw": round(self.p10_mw, 3),
            "p50_mw": round(self.p50_mw, 3),
            "p90_mw": round(self.p90_mw, 3),
            "sigma_mw": round(self.sigma_mw, 3),
            "price_per_mwh": round(self.price_per_mwh, 2),
        }


@dataclass(frozen=True)
class BatterySpec:
    """Physical parameters and limits of a grid-scale battery storage asset."""

    capacity_mwh: float
    max_charge_mw: float
    max_discharge_mw: float
    max_ramp_mw_per_step: float
    round_trip_efficiency: float = 0.88
    min_soc_fraction: float = 0.10
    max_soc_fraction: float = 0.95
    initial_soc_fraction: float = 0.50
    initial_power_mw: float = 0.0
    degradation_cost_per_mwh: float = 4.0

    def __post_init__(self) -> None:
        if self.capacity_mwh <= 0.0:
            raise ValueError("capacity_mwh must be > 0")
        if self.max_charge_mw <= 0.0 or self.max_discharge_mw <= 0.0:
            raise ValueError("max_charge_mw and max_discharge_mw must be > 0")
        if self.max_ramp_mw_per_step <= 0.0:
            raise ValueError("max_ramp_mw_per_step must be > 0")
        if not (0.0 < self.round_trip_efficiency <= 1.0):
            raise ValueError("round_trip_efficiency must be in (0, 1]")
        if not (0.0 <= self.min_soc_fraction < self.max_soc_fraction <= 1.0):
            raise ValueError("Require 0 <= min_soc_fraction < max_soc_fraction <= 1")
        if not (self.min_soc_fraction <= self.initial_soc_fraction <= self.max_soc_fraction):
            raise ValueError("initial_soc_fraction must lie within [min_soc_fraction, max_soc_fraction]")
        if not (-self.max_charge_mw <= self.initial_power_mw <= self.max_discharge_mw):
            raise ValueError("initial_power_mw must lie within [-max_charge_mw, max_discharge_mw]")
        if self.degradation_cost_per_mwh < 0.0:
            raise ValueError("degradation_cost_per_mwh must be >= 0")

    @property
    def charge_efficiency(self) -> float:
        return math.sqrt(self.round_trip_efficiency)

    @property
    def discharge_efficiency(self) -> float:
        return math.sqrt(self.round_trip_efficiency)

    @property
    def min_soc_mwh(self) -> float:
        return self.capacity_mwh * self.min_soc_fraction

    @property
    def max_soc_mwh(self) -> float:
        return self.capacity_mwh * self.max_soc_fraction


@dataclass(frozen=True)
class GridConstraints:
    """Thermal, ramp, and spinning-reserve constraints for the feeder or grid."""

    max_grid_import_mw: float
    thermal_ramp_mw_per_step: float
    initial_grid_import_mw: float = 0.0
    spinning_reserve_fraction: float = 0.08
    reserve_shortfall_penalty_per_mwh: float = 250.0
    unserved_load_penalty_per_mwh: float = 1500.0
    step_hours: float = 1.0

    def __post_init__(self) -> None:
        if self.max_grid_import_mw <= 0.0:
            raise ValueError("max_grid_import_mw must be > 0")
        if self.thermal_ramp_mw_per_step <= 0.0:
            raise ValueError("thermal_ramp_mw_per_step must be > 0")
        if not (0.0 <= self.initial_grid_import_mw <= self.max_grid_import_mw):
            raise ValueError("initial_grid_import_mw must lie in [0, max_grid_import_mw]")
        if not (0.0 <= self.spinning_reserve_fraction <= 1.0):
            raise ValueError("spinning_reserve_fraction must lie in [0, 1]")
        if self.reserve_shortfall_penalty_per_mwh < 0.0:
            raise ValueError("reserve_shortfall_penalty_per_mwh must be >= 0")
        if self.unserved_load_penalty_per_mwh < 0.0:
            raise ValueError("unserved_load_penalty_per_mwh must be >= 0")
        if self.step_hours <= 0.0:
            raise ValueError("step_hours must be > 0")


@dataclass(frozen=True)
class DispatchStep:
    """Optimized battery and grid dispatch decision for one interval."""

    step: int
    hour_of_day: int
    p50_load_mw: float
    p90_load_mw: float
    price_per_mwh: float
    battery_power_mw: float
    grid_import_mw: float
    soc_mwh: float
    soc_fraction: float
    reserve_required_mw: float
    reserve_available_mw: float
    reserve_shortfall_mw: float
    unserved_load_mw: float
    step_cost_usd: float

    def to_dict(self) -> dict[str, float | int]:
        return {
            "step": self.step,
            "hour_of_day": self.hour_of_day,
            "p50_load_mw": round(self.p50_load_mw, 3),
            "p90_load_mw": round(self.p90_load_mw, 3),
            "price_per_mwh": round(self.price_per_mwh, 2),
            "battery_power_mw": round(self.battery_power_mw, 3),
            "grid_import_mw": round(self.grid_import_mw, 3),
            "soc_mwh": round(self.soc_mwh, 3),
            "soc_fraction": round(self.soc_fraction, 4),
            "reserve_required_mw": round(self.reserve_required_mw, 3),
            "reserve_available_mw": round(self.reserve_available_mw, 3),
            "reserve_shortfall_mw": round(self.reserve_shortfall_mw, 3),
            "unserved_load_mw": round(self.unserved_load_mw, 3),
            "step_cost_usd": round(self.step_cost_usd, 2),
        }


@dataclass(frozen=True)
class DispatchPlan:
    """Complete multi-interval dispatch schedule and economic/reliability summary."""

    steps: list[DispatchStep]
    total_cost_usd: float
    baseline_no_battery_cost_usd: float
    savings_usd: float
    peak_grid_import_mw: float
    baseline_peak_import_mw: float
    total_reserve_shortfall_mwh: float
    total_unserved_load_mwh: float
    battery_throughput_mwh: float
    feasible: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "feasible": self.feasible,
            "total_cost_usd": round(self.total_cost_usd, 2),
            "baseline_no_battery_cost_usd": round(self.baseline_no_battery_cost_usd, 2),
            "savings_usd": round(self.savings_usd, 2),
            "peak_grid_import_mw": round(self.peak_grid_import_mw, 3),
            "baseline_peak_import_mw": round(self.baseline_peak_import_mw, 3),
            "total_reserve_shortfall_mwh": round(self.total_reserve_shortfall_mwh, 3),
            "total_unserved_load_mwh": round(self.total_unserved_load_mwh, 3),
            "battery_throughput_mwh": round(self.battery_throughput_mwh, 3),
            "steps": [step.to_dict() for step in self.steps],
        }


def _design_features(hour_of_day: int, temperature_c: float, is_weekend: bool) -> list[float]:
    angle_1 = 2.0 * math.pi * hour_of_day / 24.0
    angle_2 = 4.0 * math.pi * hour_of_day / 24.0
    heating_dd = max(0.0, 18.0 - temperature_c)
    cooling_dd = max(0.0, temperature_c - 22.0)
    return [
        1.0,
        math.sin(angle_1),
        math.cos(angle_1),
        math.sin(angle_2),
        math.cos(angle_2),
        heating_dd,
        cooling_dd,
        1.0 if is_weekend else 0.0,
    ]


def _solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    """Solve Ax = b using Gaussian elimination with partial pivoting."""
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]

    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot_row][col]) < 1e-12:
            raise ValueError("Singular design matrix encountered during regression fit")
        if pivot_row != col:
            aug[col], aug[pivot_row] = aug[pivot_row], aug[col]

        pivot_val = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= pivot_val

        for row in range(n):
            if row == col:
                continue
            factor = aug[row][col]
            if factor == 0.0:
                continue
            for j in range(col, n + 1):
                aug[row][j] -= factor * aug[col][j]

    return [aug[i][n] for i in range(n)]


class ProbabilisticLoadForecaster:
    """Ridge-regularized diurnal and weather regression model with quantile calibration."""

    def __init__(self, ridge_lambda: float = 1e-2) -> None:
        if ridge_lambda < 0.0:
            raise ValueError("ridge_lambda must be >= 0")
        self.ridge_lambda = ridge_lambda
        self._weights: list[float] | None = None
        self._global_sigma: float = 0.0
        self._hour_sigma: dict[int, float] = {}

    @property
    def is_fitted(self) -> bool:
        return self._weights is not None

    def fit(self, history: Sequence[HistoricalInterval]) -> "ProbabilisticLoadForecaster":
        if len(history) < 8:
            raise ValueError("At least 8 historical intervals are required to fit forecaster")

        features = [
            _design_features(obs.hour_of_day, obs.temperature_c, obs.is_weekend)
            for obs in history
        ]
        targets = [obs.load_mw for obs in history]
        n_features = len(features[0])

        xtx = [[0.0 for _ in range(n_features)] for _ in range(n_features)]
        xty = [0.0 for _ in range(n_features)]

        for x_row, y_val in zip(features, targets):
            for i in range(n_features):
                xty[i] += x_row[i] * y_val
                xi = x_row[i]
                for j in range(n_features):
                    xtx[i][j] += xi * x_row[j]

        # Regularize non-intercept terms to keep collinear datasets well-conditioned.
        for i in range(1, n_features):
            xtx[i][i] += self.ridge_lambda

        self._weights = _solve_linear_system(xtx, xty)

        residuals_by_hour: dict[int, list[float]] = {}
        all_sq_errors: list[float] = []
        for obs, x_row in zip(history, features):
            pred = sum(w * x for w, x in zip(self._weights, x_row))
            err = obs.load_mw - pred
            all_sq_errors.append(err * err)
            residuals_by_hour.setdefault(obs.hour_of_day, []).append(err)

        dof = max(1, len(history) - n_features)
        self._global_sigma = math.sqrt(sum(all_sq_errors) / dof)

        self._hour_sigma = {}
        for hour, errs in residuals_by_hour.items():
            if len(errs) >= 3:
                hour_var = sum(e * e for e in errs) / (len(errs) - 1)
                # Shrink hourly volatility toward global sigma to prevent overfitting.
                blended_var = 0.6 * hour_var + 0.4 * (self._global_sigma ** 2)
                self._hour_sigma[hour] = math.sqrt(blended_var)
            else:
                self._hour_sigma[hour] = self._global_sigma

        return self

    def predict(self, inputs: Sequence[ForecastInput]) -> list[ProbabilisticLoadPoint]:
        if self._weights is None:
            raise RuntimeError("Forecaster must be fitted before calling predict()")
        if not inputs:
            raise ValueError("Forecast inputs must be non-empty")

        results: list[ProbabilisticLoadPoint] = []
        for item in inputs:
            x_row = _design_features(item.hour_of_day, item.temperature_c, item.is_weekend)
            mean_mw = max(0.0, sum(w * x for w, x in zip(self._weights, x_row)))
            sigma_mw = max(0.25, self._hour_sigma.get(item.hour_of_day, self._global_sigma))
            p10_mw = max(0.0, mean_mw - Z_90 * sigma_mw)
            p90_mw = max(mean_mw, mean_mw + Z_90 * sigma_mw)
            results.append(
                ProbabilisticLoadPoint(
                    step=item.step,
                    hour_of_day=item.hour_of_day,
                    p10_mw=p10_mw,
                    p50_mw=mean_mw,
                    p90_mw=p90_mw,
                    sigma_mw=sigma_mw,
                    price_per_mwh=item.price_per_mwh,
                )
            )
        return results


def _evaluate_no_battery_baseline(
    forecast: Sequence[ProbabilisticLoadPoint],
    grid: GridConstraints,
) -> tuple[float, float]:
    """Compute total cost and peak import without battery storage."""
    total_cost = 0.0
    peak_import = 0.0
    prev_import = grid.initial_grid_import_mw

    for pt in forecast:
        max_by_ramp = min(grid.max_grid_import_mw, prev_import + grid.thermal_ramp_mw_per_step)
        min_by_ramp = max(0.0, prev_import - grid.thermal_ramp_mw_per_step)
        desired_import = pt.p50_mw
        actual_import = min(max_by_ramp, max(min_by_ramp, desired_import))
        unserved = max(0.0, pt.p50_mw - actual_import)

        reserve_req = (
            grid.spinning_reserve_fraction * pt.p90_mw + max(0.0, pt.p90_mw - pt.p50_mw)
        )
        grid_headroom = max(0.0, min(grid.max_grid_import_mw, actual_import + grid.thermal_ramp_mw_per_step) - actual_import)
        reserve_shortfall = max(0.0, reserve_req - grid_headroom)

        step_cost = (
            actual_import * pt.price_per_mwh * grid.step_hours
            + reserve_shortfall * grid.reserve_shortfall_penalty_per_mwh * grid.step_hours
            + unserved * grid.unserved_load_penalty_per_mwh * grid.step_hours
        )
        total_cost += step_cost
        peak_import = max(peak_import, actual_import)
        prev_import = actual_import

    return total_cost, peak_import


def optimize_dispatch(
    forecast: Sequence[ProbabilisticLoadPoint],
    battery: BatterySpec,
    grid: GridConstraints,
    soc_grid_points: int = 21,
    power_grid_points: int = 11,
) -> DispatchPlan:
    """Optimize battery dispatch over a probabilistic load horizon via dynamic programming.

    Enforces battery energy bounds, charge/discharge limits, battery and thermal ramp rates,
    feeder thermal capacity, and P90 upward spinning reserve requirements.
    """
    if not forecast:
        raise ValueError("forecast must contain at least one interval")
    if soc_grid_points < 3:
        raise ValueError("soc_grid_points must be >= 3")
    if power_grid_points < 3:
        raise ValueError("power_grid_points must be >= 3")

    dt = grid.step_hours
    eta_c = battery.charge_efficiency
    eta_d = battery.discharge_efficiency
    min_soc = battery.min_soc_mwh
    max_soc = battery.max_soc_mwh

    soc_values = [
        min_soc + (max_soc - min_soc) * i / (soc_grid_points - 1)
        for i in range(soc_grid_points)
    ]

    # Build symmetric power grid including exact 0.0 MW idle point.
    power_set = {0.0, -battery.max_charge_mw, battery.max_discharge_mw}
    for i in range(power_grid_points):
        val = -battery.max_charge_mw + (
            battery.max_charge_mw + battery.max_discharge_mw
        ) * i / (power_grid_points - 1)
        power_set.add(round(val, 6))
    power_values = sorted(power_set)
    n_powers = len(power_values)

    def nearest_soc_idx(soc_val: float) -> int:
        if soc_val <= min_soc:
            return 0
        if soc_val >= max_soc:
            return soc_grid_points - 1
        pos = (soc_val - min_soc) / (max_soc - min_soc) * (soc_grid_points - 1)
        return min(soc_grid_points - 1, max(0, int(round(pos))))

    def nearest_power_idx(p_val: float) -> int:
        return min(range(n_powers), key=lambda idx: abs(power_values[idx] - p_val))

    init_soc_mwh = battery.capacity_mwh * battery.initial_soc_fraction
    init_soc_idx = nearest_soc_idx(init_soc_mwh)
    init_power_idx = nearest_power_idx(battery.initial_power_mw)

    # DP state: (soc_idx, power_idx) -> (cumulative_cost, prev_grid_import)
    # Using prev_grid_import from best path reaching (soc_idx, power_idx).
    inf = float("inf")
    n_steps = len(forecast)

    dp_cost: list[dict[tuple[int, int], float]] = [{} for _ in range(n_steps + 1)]
    dp_grid: list[dict[tuple[int, int], float]] = [{} for _ in range(n_steps + 1)]
    backptr: list[dict[tuple[int, int], tuple[tuple[int, int], DispatchStep]]] = [
        {} for _ in range(n_steps + 1)
    ]

    dp_cost[0][(init_soc_idx, init_power_idx)] = 0.0
    dp_grid[0][(init_soc_idx, init_power_idx)] = grid.initial_grid_import_mw

    # Precompute allowed battery ramp transitions between power indices.
    allowed_next_powers: list[list[int]] = []
    for p_idx, p_prev in enumerate(power_values):
        neighbors = [
            n_idx
            for n_idx, p_next in enumerate(power_values)
            if abs(p_next - p_prev) <= battery.max_ramp_mw_per_step + 1e-9
        ]
        if not neighbors:
            neighbors = [p_idx]
        allowed_next_powers.append(neighbors)

    for t, pt in enumerate(forecast):
        reserve_req = (
            grid.spinning_reserve_fraction * pt.p90_mw + max(0.0, pt.p90_mw - pt.p50_mw)
        )
        current_states = dp_cost[t]
        next_cost = dp_cost[t + 1]
        next_grid = dp_grid[t + 1]
        next_back = backptr[t + 1]

        for (s_idx, p_prev_idx), base_cost in current_states.items():
            soc_before = soc_values[s_idx]
            prev_grid_import = dp_grid[t][(s_idx, p_prev_idx)]
            max_grid_by_ramp = min(
                grid.max_grid_import_mw, prev_grid_import + grid.thermal_ramp_mw_per_step
            )
            min_grid_by_ramp = max(0.0, prev_grid_import - grid.thermal_ramp_mw_per_step)

            for p_next_idx in allowed_next_powers[p_prev_idx]:
                p_batt = power_values[p_next_idx]

                # Compute exact energy change for battery power p_batt (+discharge, -charge).
                if p_batt >= 0.0:
                    soc_after = soc_before - (p_batt * dt) / eta_d
                else:
                    soc_after = soc_before + (-p_batt * dt) * eta_c

                if soc_after < min_soc - 1e-6 or soc_after > max_soc + 1e-6:
                    continue

                soc_after_clamped = min(max_soc, max(min_soc, soc_after))
                s_next_idx = nearest_soc_idx(soc_after_clamped)

                # Power balance: grid_import + battery_power + unserved = p50_load.
                desired_import = max(0.0, pt.p50_mw - p_batt)
                actual_import = min(max_grid_by_ramp, max(min_grid_by_ramp, desired_import))
                unserved = max(0.0, pt.p50_mw - (actual_import + p_batt))

                # Available upward spinning reserve from grid and battery combined.
                grid_headroom = max(
                    0.0,
                    min(grid.max_grid_import_mw, actual_import + grid.thermal_ramp_mw_per_step)
                    - actual_import,
                )
                max_batt_up_power = min(
                    battery.max_discharge_mw,
                    p_batt + battery.max_ramp_mw_per_step,
                    max(0.0, (soc_after_clamped - min_soc) * eta_d / dt),
                )
                batt_headroom = max(0.0, max_batt_up_power - p_batt)
                reserve_avail = grid_headroom + batt_headroom
                reserve_shortfall = max(0.0, reserve_req - reserve_avail)

                step_cost = (
                    actual_import * pt.price_per_mwh * dt
                    + abs(p_batt) * dt * battery.degradation_cost_per_mwh
                    + reserve_shortfall * grid.reserve_shortfall_penalty_per_mwh * dt
                    + unserved * grid.unserved_load_penalty_per_mwh * dt
                )

                cand_cost = base_cost + step_cost
                next_state = (s_next_idx, p_next_idx)
                if cand_cost < next_cost.get(next_state, inf):
                    next_cost[next_state] = cand_cost
                    next_grid[next_state] = actual_import
                    next_back[next_state] = (
                        (s_idx, p_prev_idx),
                        DispatchStep(
                            step=pt.step,
                            hour_of_day=pt.hour_of_day,
                            p50_load_mw=pt.p50_mw,
                            p90_load_mw=pt.p90_mw,
                            price_per_mwh=pt.price_per_mwh,
                            battery_power_mw=p_batt,
                            grid_import_mw=actual_import,
                            soc_mwh=soc_after_clamped,
                            soc_fraction=soc_after_clamped / battery.capacity_mwh,
                            reserve_required_mw=reserve_req,
                            reserve_available_mw=reserve_avail,
                            reserve_shortfall_mw=reserve_shortfall,
                            unserved_load_mw=unserved,
                            step_cost_usd=step_cost,
                        ),
                    )

        if not next_cost:
            raise RuntimeError(f"No feasible battery state transitions at step {pt.step}")

    # Apply mild terminal energy valuation so stored energy above initial SoC is not wasted.
    avg_price = sum(pt.price_per_mwh for pt in forecast) / len(forecast)
    best_terminal_state = min(
        dp_cost[n_steps].keys(),
        key=lambda st: dp_cost[n_steps][st]
        - 0.5 * avg_price * (soc_values[st[0]] - init_soc_mwh),
    )

    steps_reversed: list[DispatchStep] = []
    state = best_terminal_state
    for t in range(n_steps, 0, -1):
        prev_state, step_record = backptr[t][state]
        steps_reversed.append(step_record)
        state = prev_state

    steps = list(reversed(steps_reversed))
    total_cost = sum(s.step_cost_usd for s in steps)
    baseline_cost, baseline_peak = _evaluate_no_battery_baseline(forecast, grid)
    peak_import = max(s.grid_import_mw for s in steps)
    total_reserve_shortfall = sum(s.reserve_shortfall_mw * dt for s in steps)
    total_unserved = sum(s.unserved_load_mw * dt for s in steps)
    throughput = sum(abs(s.battery_power_mw) * dt for s in steps)
    feasible = (total_unserved <= 1e-6) and (total_reserve_shortfall <= 1e-6)

    return DispatchPlan(
        steps=steps,
        total_cost_usd=total_cost,
        baseline_no_battery_cost_usd=baseline_cost,
        savings_usd=baseline_cost - total_cost,
        peak_grid_import_mw=peak_import,
        baseline_peak_import_mw=baseline_peak,
        total_reserve_shortfall_mwh=total_reserve_shortfall,
        total_unserved_load_mwh=total_unserved,
        battery_throughput_mwh=throughput,
        feasible=feasible,
    )


def build_synthetic_history(days: int = 7) -> list[HistoricalInterval]:
    """Generate deterministic multi-day historical load and weather observations."""
    if days < 1:
        raise ValueError("days must be >= 1")

    history: list[HistoricalInterval] = []
    for day in range(days):
        is_weekend = (day % 7) in (5, 6)
        base_temp = 20.0 + 3.0 * math.sin(2.0 * math.pi * day / 7.0)
        for hour in range(24):
            temp_c = base_temp + 6.5 * math.sin(2.0 * math.pi * (hour - 9) / 24.0)
            diurnal = (
                42.0
                - 11.0 * math.cos(2.0 * math.pi * (hour - 3) / 24.0)
                + 5.5 * math.sin(4.0 * math.pi * (hour - 6) / 24.0)
            )
            weather_effect = 1.4 * max(0.0, temp_c - 22.0) + 0.9 * max(0.0, 18.0 - temp_c)
            weekend_offset = -4.5 if is_weekend else 0.0
            # Deterministic pseudo-noise for repeatable residual calibration.
            noise = 1.8 * math.sin(1.7 * day + 0.9 * hour) + 0.9 * math.cos(2.3 * day - 0.6 * hour)
            load_mw = max(10.0, diurnal + weather_effect + weekend_offset + noise)
            history.append(
                HistoricalInterval(
                    hour_of_day=hour,
                    load_mw=load_mw,
                    temperature_c=temp_c,
                    is_weekend=is_weekend,
                )
            )
    return history


def run_demo_scenario() -> dict[str, object]:
    """Run an end-to-end 24-hour probabilistic forecast and constrained dispatch demo."""
    history = build_synthetic_history(days=7)
    forecaster = ProbabilisticLoadForecaster().fit(history)

    horizon_inputs: list[ForecastInput] = []
    for hour in range(24):
        temp_c = 24.0 + 7.5 * math.sin(2.0 * math.pi * (hour - 9) / 24.0)
        # Low overnight/midday prices, sharp evening peak prices.
        if 17 <= hour <= 21:
            price = 145.0 + 15.0 * (1.0 - abs(hour - 19) / 3.0)
        elif 10 <= hour <= 15:
            price = 32.0
        else:
            price = 48.0
        horizon_inputs.append(
            ForecastInput(
                step=hour,
                hour_of_day=hour,
                temperature_c=temp_c,
                price_per_mwh=price,
                is_weekend=False,
            )
        )

    forecast = forecaster.predict(horizon_inputs)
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
        max_grid_import_mw=60.5,
        thermal_ramp_mw_per_step=18.0,
        initial_grid_import_mw=35.0,
        spinning_reserve_fraction=0.08,
    )
    plan = optimize_dispatch(forecast, battery, grid)

    return {
        "scenario": "24h_peak_shaving_and_reserve_dispatch",
        "forecast_summary": {
            "intervals": len(forecast),
            "peak_p50_mw": round(max(p.p50_mw for p in forecast), 3),
            "peak_p90_mw": round(max(p.p90_mw for p in forecast), 3),
        },
        "dispatch_plan": plan.to_dict(),
    }
