# kv-cache-planner

Compute exact KV-cache memory footprints for transformer inference across MHA, GQA, MQA, and MLA attention layouts, sequence lengths, precisions (`fp32`, `fp16`, `bf16`, `fp8`, `int8`, `int4`), tensor parallelism, PagedAttention block sizes, sliding windows, and shared prefix caching.

Zero external runtime dependencies (Python 3.10+ standard library only).

## Install

```bash
pip install -e packages/kv-cache-planner
```

## CLI Usage

Run the built-in multi-architecture demonstration:

```bash
kv-cache-planner --demo
```

List built-in model presets:

```bash
kv-cache-planner --list-presets
```

Plan capacity for a specific preset and per-rank VRAM budget:

```bash
kv-cache-planner \
  --preset llama3-70b \
  --batch-size 32 \
  --prompt-tokens 8192 \
  --decode-tokens 512 \
  --precision fp8 \
  --tp 4 \
  --page-size 16 \
  --shared-prefix 1024 \
  --budget-gib 24.0 \
  --compare-precisions
```

## Example Output

```json
{
  "report": {
    "model_name": "llama3-70b",
    "attention_type": "GQA",
    "gqa_group_size": 8,
    "precision": "fp8",
    "batch_size": 32,
    "total_seq_len": 8704,
    "tensor_parallel": 4,
    "kv_heads_per_rank": 2,
    "per_rank_gib": 9.414062,
    "total_cluster_gib": 37.65625,
    "compression_vs_mha_fp16": 18.0581,
    "fits_budget": true,
    "headroom_gib": 14.585938
  },
  "capacity_limits": {
    "max_batch_size": 81,
    "max_sequence_length": 19648
  }
}
```
