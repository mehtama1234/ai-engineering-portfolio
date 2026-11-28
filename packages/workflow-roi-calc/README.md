# workflow-roi-calc

Zero-dependency Python calculator for comparing baseline and assisted workflow economics. It accounts for initial handle time, rework passes (geometric or single-pass), QA review overhead, variable tool cost, adoption ramp curves, fixed monthly costs, net present value (NPV), exact payback month, and seeded Monte Carlo sensitivity analysis (P10/P50/P90 NPV and payback distributions over uncertain adoption, handle-time, and rework rates).

## Install

```bash
pip install -e packages/workflow-roi-calc
```

## CLI Usage

Run the built-in claims triage scenario:

```bash
workflow-roi-calc --demo --no-schedule
```

Include a sensitivity grid over assisted rework rates and target adoption rates:

```bash
workflow-roi-calc --demo --no-schedule --sensitivity --rework-rates 0.10,0.20,0.35 --adoption-targets 0.40,0.70,0.90
```

Run a 1,000-trial seeded Monte Carlo sensitivity analysis (P10/P50/P90 NPV, payback distributions, and driver correlations):

```bash
workflow-roi-calc --demo --no-schedule --monte-carlo --trials 1000 --seed 42
```

Run the deterministic multi-scenario Monte Carlo benchmark:

```bash
workflow-roi-calc --bench
```

Evaluate a custom scenario JSON file:

```bash
workflow-roi-calc --input scenario.json
```

## Example Output

```json
{
  "scenario_name": "Claims Triage & Response Drafting",
  "horizon_months": 24,
  "rework_model": "geometric",
  "minutes_saved_per_assisted_unit": 7.3996,
  "cost_saved_per_assisted_unit": 8.0362,
  "steady_state_monthly_net_savings": 10929.56,
  "total_hours_saved": 5061.33,
  "net_present_value": 137484.96,
  "roi_percent": 90.64,
  "payback_month": 9.65,
  "breakeven_adoption_rate": 0.2333,
  "warnings": []
}
```
