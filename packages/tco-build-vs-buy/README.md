# tco-build-vs-buy

Zero-dependency Python package that compares 12-month and 36-month total cost of ownership (TCO) across three LLM deployment paths:

1. **Hosted API** (`hosted_api`): per-token pricing with prompt-cache discounts, platform minimums, and light integration engineering.
2. **Fine-Tuned Open Model** (`finetuned_open`): upfront data curation and training, scheduled retraining cycles, lower per-token inference rates, and evaluation tooling.
3. **Self-Hosted GPU Cluster** (`self_hosted_gpu`): peak-throughput GPU sizing with utilization and redundancy headroom, cloud hourly rental or amortized hardware capex, plus MLOps staffing.

## 36-Month Extended TCO Engine

`compare_36m_tco` and `find_crossover_volumes` extend the comparator to 36-month enterprise budgets with itemized monthly accounting:

- **Staffing (`StaffingPlan`, `StaffingRole`)**: role-level FTE allocations with annual compensation inflation and optional GPU-fleet headcount scaling.
- **GPU Depreciation (`GpuDepreciationSchedule`)**: cohort-tracked `straight_line`, `double_declining`, and `sum_of_years_digits` schedules with colocation/power, annual warranty/spares, and residual salvage credit.
- **Data Labeling (`DataLabelingPlan`)**: initial seed annotation plus ongoing active-learning sampling with QA review overhead.
- **Eval Maintenance (`EvalMaintenancePlan`)**: recurring regression suites, judge/grading cost, quarterly drift audits, and annual model-upgrade migrations.
- **Crossover-Volume Finder (`find_crossover_volumes`)**: bracketed binary search over 36-month net TCO to locate pairwise request-volume crossover thresholds and contiguous winning volume bands across `hosted_api`, `finetuned_open`, and `self_hosted_gpu`.

## Install

```bash
pip install -e packages/tco-build-vs-buy
```

## CLI Usage

Run the built-in 12-month mid-scale scenario:

```bash
tco-build-vs-buy --demo --compact
```

Run the 36-month staffing, GPU depreciation, labeling, and eval-maintenance engine with crossover volumes:

```bash
tco-build-vs-buy --mode-36m --demo --compact
```

Run the deterministic scale and crossover benchmark:

```bash
tco-build-vs-buy --bench
```

Customize workload and pricing parameters:

```bash
tco-build-vs-buy \
  --monthly-requests 10000000 \
  --avg-input-tokens 1500 \
  --avg-output-tokens 400 \
  --monthly-growth-rate 0.08 \
  --peak-to-average-ratio 3.0 \
  --compact
```

## Example Output

```json
{
  "horizon_months": 12,
  "recommended_option": "finetuned_open",
  "savings_vs_runner_up": 151872.35,
  "savings_vs_most_expensive": 209075.41,
  "workload": {
    "monthly_requests": 4000000,
    "avg_input_tokens": 1200,
    "avg_output_tokens": 350,
    "monthly_growth_rate": 0.07,
    "peak_to_average_ratio": 2.5,
    "horizon_months": 12
  }
}
```
