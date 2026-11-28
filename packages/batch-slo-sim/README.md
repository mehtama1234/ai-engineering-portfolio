# batch-slo-sim

Discrete-event continuous-batching simulator for LLM serving engines. It models chunked prefill, decode-priority token budgeting, KV-cache admission control, and scheduling policies (`fcfs`, `priority`, `sjf`) to measure TTFT, TPOT, p95 end-to-end latency, and throughput under load.

## Installation

```bash
pip install -e packages/batch-slo-sim
```

Requires Python 3.10+ with zero external runtime dependencies.

## CLI Usage

Run the multi-rate load sweep demo:

```bash
batch-slo-sim --demo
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
