# tco-build-vs-buy

Zero-dependency Python package that compares 12-month total cost of ownership (TCO) across three LLM deployment paths:

1. **Hosted API** (`hosted_api`): per-token pricing with prompt-cache discounts, platform minimums, and light integration engineering.
2. **Fine-Tuned Open Model** (`finetuned_open`): upfront data curation and training, scheduled retraining cycles, lower per-token inference rates, and evaluation tooling.
3. **Self-Hosted GPU Cluster** (`self_hosted_gpu`): peak-throughput GPU sizing with utilization and redundancy headroom, cloud hourly rental or amortized hardware capex, plus MLOps staffing.

The engine outputs deterministic month-by-month cost curves, pairwise cumulative crossover months, steady-state break-even request volumes, and a volume sensitivity sweep.

## Install

```bash
pip install -e packages/tco-build-vs-buy
```

## CLI Usage

Run the built-in mid-scale scenario:

```bash
tco-build-vs-buy --demo --compact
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
