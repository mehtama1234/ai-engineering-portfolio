# quant-tradeoff-lab

Zero-dependency Python toolkit for modeling FP16, FP8, INT8, INT4, and per-layer mixed-precision inference tradeoffs across weight memory compression, KV cache footprint, decode bandwidth-vs-compute roofline crossover, and perplexity budgets.

## Features

- **Uniform quantization sweeps (`evaluate_sweep`)**: Models weight storage (including group-wise scale/zero-point overhead), KV cache memory, decode throughput, Pareto frontier, and perplexity budgets across FP16, FP8, INT8, and INT4.
- **Per-layer mixed-precision sensitivity modeling (`build_mixed_precision_plan`, `evaluate_mixed_precision`)**: Evaluates asymmetric plans such as FP8 attention + INT4 FFN with optional FP16 protection on sensitive boundary layers, U-shaped per-layer sensitivity profiles, and Amdahl-blended FP8/FP16 compute ceilings.
- **Analytical roofline crossover calculator (`compute_roofline_crossover`)**: Solves the exact batch size where decode transitions from memory-bandwidth bound to compute bound, detects KV-cache bandwidth saturation, and reports whether compute-bound operation is reachable before VRAM exhaustion.
- **VRAM-constrained auto-selector (`auto_select_quant_config`)**: Evaluates uniform and mixed-precision candidates under strict VRAM headroom and perplexity constraints for `throughput`, `quality`, or `balanced` objectives.
- **Deterministic scale benchmark (`--bench`)**: Runs a reproducible multi-scenario benchmark and emits JSON timing receipts with a deterministic checksum.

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

Run VRAM-constrained auto-selection across uniform and mixed-precision plans:

```bash
quant-tradeoff-lab \
  --auto-select \
  --model llama-70b \
  --hardware h100-80gb \
  --batch-size 8 \
  --context-length 4096 \
  --max-ppl-increase-pct 0.55 \
  --objective throughput
```

Run the deterministic scale benchmark:

```bash
quant-tradeoff-lab --bench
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
