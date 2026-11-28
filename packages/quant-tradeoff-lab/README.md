# quant-tradeoff-lab

Zero-dependency Python toolkit for modeling FP16, FP8, INT8, and INT4 inference tradeoffs across weight memory compression, KV cache footprint, decode bandwidth roofline speedup, and perplexity budgets.

## Install

```bash
pip install -e packages/quant-tradeoff-lab
```

Requires Python 3.10+ and uses only the Python standard library.

## CLI Usage

Run the built-in 70B-on-A100 demo sweep:

```bash
quant-tradeoff-lab --demo
```

Or configure a specific model, accelerator, batch size, context length, and perplexity budget:

```bash
quant-tradeoff-lab \
  --model llama-8b \
  --hardware rtx-4090-24gb \
  --batch-size 4 \
  --context-length 4096 \
  --kv-cache-bits 16 \
  --max-ppl-increase-pct 1.0
```

## Example Output

```json
{
  "model": {
    "name": "llama-70b",
    "param_count_b": 70.6,
    "baseline_ppl": 3.72
  },
  "hardware": {
    "name": "a100-80gb",
    "vram_gb": 80.0,
    "usable_vram_gb": 72.0,
    "memory_bandwidth_gbps": 2039.0
  },
  "pareto_frontier": ["FP16", "FP8", "INT4"],
  "recommended_format": "INT4"
}
```
