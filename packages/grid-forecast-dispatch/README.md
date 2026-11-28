# grid-forecast-dispatch

Probabilistic load-forecasting and battery-dispatch optimizer with physical ramp and spinning-reserve constraints, implemented with the Python standard library.

## Purpose

- Fits a ridge-regularized diurnal and heating/cooling degree-day regression model to historical load observations and calibrates P10, P50, and P90 load quantiles.
- Optimizes multi-interval battery charging and discharging schedules using dynamic programming subject to state-of-charge bounds, round-trip efficiency, battery and thermal ramp limits, feeder capacity limits, and upward spinning-reserve requirements against P90 load uncertainty.
- Provides a closed-loop multi-horizon receding-horizon scheduler (`RecedingHorizonScheduler` / `schedule_receding_horizon`) with recursive-feasibility stopping-energy margins, nonlinear depth-of-discharge and reversal cycle degradation (`CycleDegradationModel`), escalated spinning-reserve shortfall penalties, and counterfactual savings comparisons against both no-battery and myopic greedy baselines (`compare_horizons`).

## Installation

```bash
pip install -e packages/grid-forecast-dispatch
```

## CLI Usage

Run the built-in 24-hour peak-shaving and reserve dispatch scenario:

```bash
grid-forecast-dispatch --demo
```

Run from a custom JSON specification (`history`, `horizon`, `battery`, `grid`):

```bash
grid-forecast-dispatch --input scenario.json --compact
```

Run the deterministic 48-hour multi-horizon receding-horizon stress benchmark and emit JSON receipts:

```bash
grid-forecast-dispatch --bench
```

## Example Output

```json
{
  "scenario": "24h_peak_shaving_and_reserve_dispatch",
  "forecast_summary": {
    "intervals": 24,
    "peak_p50_mw": 60.913,
    "peak_p90_mw": 62.937
  },
  "dispatch_plan": {
    "feasible": true,
    "total_cost_usd": 75562.06,
    "baseline_no_battery_cost_usd": 95837.9,
    "savings_usd": 20275.84,
    "peak_grid_import_mw": 58.513,
    "baseline_peak_import_mw": 60.5,
    "total_reserve_shortfall_mwh": 0.0,
    "total_unserved_load_mwh": 0.0,
    "battery_throughput_mwh": 79.2
  }
}
```
