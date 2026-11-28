# serving-cost-model

Zero-dependency Python unit-economics calculator for GPU inference serving. Computes GPU utilization, prefill/decode attributed `$/1M` token costs, autoscaling headroom overhead, 24-hour diurnal traffic simulation with scale-down lag, reserved vs spot vs serverless break-even frontiers, prefix-cache hit-rate sensitivity, and deterministic CLI benchmarks.

## Installation

```bash
pip install -e packages/serving-cost-model
```

## CLI Usage

Run the built-in 4x H100-80GB 70B-class serving demo:

```bash
serving-cost-model --demo
```

Evaluate custom hardware, traffic shape, and API pricing:

```bash
serving-cost-model \
  --gpu-type A100-80GB \
  --gpus-per-replica 4 \
  --hourly-gpu-cost 2.10 \
  --decode-tps 1100 \
  --prefill-tps 8500 \
  --avg-rps 8 \
  --peak-to-avg 2.2 \
  --input-tokens 1000 \
  --output-tokens 250 \
  --api-input-per-1m 0.60 \
  --api-output-per-1m 1.80
```

Sweep across multiple average RPS levels:

```bash
serving-cost-model --demo --sweep 2,5,12,25
```

Simulate a 24-hour diurnal traffic curve with HPA scale-down lag:

```bash
serving-cost-model --demo --diurnal --scale-down-lag 2
```

Compute the reserved vs spot vs serverless break-even frontier:

```bash
serving-cost-model --demo --frontier
```

Measure prefix-cache hit-rate sensitivity on `$/1M` tokens:

```bash
serving-cost-model --demo --prefix-cache
```

Run the deterministic scale benchmark and print JSON receipts:

```bash
serving-cost-model --bench
```

## Example Output

```json
{
  "autoscaling": {
    "avg_gpu_utilization": 0.3891,
    "cold_start_burst_tokens": 2430000.0,
    "effective_avg_replicas": 7.7841,
    "headroom_cost_share": 0.6109,
    "min_replicas_for_avg": 5,
    "peak_gpu_utilization": 0.5824,
    "raw_avg_replica_demand": 3.0286,
    "raw_peak_replica_demand": 7.5714,
    "recommended_peak_replicas": 13,
    "replicas_for_peak_slo": 11
  },
  "break_even_monthly_tokens": 12535142857.14,
  "break_even_rps": 3.1799,
  "break_even_utilization": 0.2972,
  "cost_per_1k_requests_usd": 2.3411,
  "cost_per_1m_blended_tokens_usd": 1.5607,
  "cost_per_1m_input_tokens_usd": 0.6626,
  "cost_per_1m_output_tokens_usd": 5.1534,
  "gpu_type": "H100-80GB",
  "gross_margin_pct": 37.57,
  "monthly_api_cost_usd": 99338.4,
  "monthly_input_tokens": 37843200000.0,
  "monthly_output_tokens": 9460800000.0,
  "monthly_savings_vs_api_usd": 25508.94,
  "monthly_self_hosted_cost_usd": 73829.46,
  "monthly_total_tokens": 47304000000.0,
  "replica_hourly_cost_usd": 12.8
}
```
