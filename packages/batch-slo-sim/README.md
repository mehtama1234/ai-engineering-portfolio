# batch-slo-sim

Discrete-event continuous-batching simulator for LLM serving engines. It models colocated continuous batching, bounded chunked-prefill scheduling, prefill/decode disaggregation with KV-cache transfer, two-state Markov-Modulated Poisson Process (MMPP) bursty arrivals, KV-cache admission control, and scheduling policies (`fcfs`, `priority`, `sjf`) to measure p50/p95/p99 TTFT, TPOT, end-to-end latency, goodput, and SLO-attainment curves under load.

## Installation

```bash
pip install -e packages/batch-slo-sim
```

Requires Python 3.10+ with zero external runtime dependencies.

## Features

- **Colocated Continuous Batching**: Step-level token budgeting, decode-priority batching, and KV-cache capacity backpressure.
- **Chunked-Prefill Scheduler (`ChunkedPrefillScheduler`, `simulate_chunked_prefill`)**: Configurable per-sequence chunk size, per-step prefill token caps, decode priority, and `fcfs`, `round_robin`, or `sjf` prefill fairness.
- **Prefill/Decode Disaggregation (`DisaggregatedEngineConfig`, `simulate_disaggregated_serving`)**: Separate prefill and decode worker pools with configurable `least_loaded` or `round_robin` routing and interconnect KV-cache transfer latency modeling.
- **Bursty Poisson Arrival Generator (`generate_bursty_poisson_workload`)**: Deterministic two-state MMPP generator with configurable base rate, burst multiplier, duty cycle, and mean burst duration.
- **SLO-Attainment Curves (`compute_slo_attainment_curve`)**: Arrival-rate sweeps reporting p50/p95/p99 TTFT, TPOT, and E2E latencies, per-metric and joint SLO attainment rates, and maximum compliant goodput (`goodput_rps`).

## CLI Usage

Run the deterministic scale/stress benchmark comparing colocated, chunked-prefill, and disaggregated serving:

```bash
batch-slo-sim --bench
```

Run the multi-rate load sweep demo:

```bash
batch-slo-sim --demo
```

Compute a p50/p95/p99 TTFT & TPOT SLO-attainment curve under bursty traffic on a disaggregated cluster:

```bash
batch-slo-sim --attainment-curve --disaggregated --bursty --sweep 4,10,18 --requests 80
```

Run a single arrival-rate simulation with custom engine limits:

```bash
batch-slo-sim --requests 100 --rps 8.0 --max-batch-size 16 --max-tokens-per-step 1024 --policy sjf
```

## Example Output

```json
{
  "mode": "load_sweep",
  "policy": "fcfs",
  "chunked_prefill": true,
  "max_slo_compliant_rps": 6.0,
  "points": [
    {
      "arrival_rate_rps": 2.0,
      "throughput_req_per_s": 1.98,
      "output_tokens_per_s": 191.42,
      "ttft_p95_ms": 62.15,
      "tpot_p95_ms": 11.44,
      "e2e_p95_ms": 1612.8,
      "avg_batch_size": 2.41,
      "slo_passed": true,
      "slo_violations": []
    }
  ]
}
```

