# kv-cache-planner

Compute exact KV-cache memory footprints for transformer inference across MHA, GQA, MQA, and MLA attention layouts, sequence lengths, precisions (`fp32`, `fp16`, `bf16`, `fp8`, `int8`, `int4`), tensor/pipeline/data parallelism, PagedAttention block fragmentation, sliding windows, shared prefix caching, and datacenter GPU hardware presets (`H100`, `H200`, `B200`).

Zero external runtime dependencies (Python 3.10+ standard library only).

## Install

```bash
pip install -e packages/kv-cache-planner
```

## Capabilities

- **Exact Attention Footprint**: MHA, GQA, MQA (including KV-head replication when `TP > num_kv_heads`), and DeepSeek-V3 MLA latent caches.
- **PagedAttention Block Fragmentation Model**: Models heterogeneous sequence batches, full-block prefix deduplication, partial tail-block internal waste, block-table metadata overhead, and watermark-reserved GPU block pools.
- **Multi-GPU TP/PP/DP Sharding Planner**: Balances uneven layer counts across pipeline stages, budgets weight and activation VRAM per rank, estimates HBM KV-read latency, NVLink TP all-reduce overhead, and pipeline bubble fraction, and ranks valid `(TP, PP, DP)` cluster topologies.
- **Hardware Presets**: Built-in `h100-sxm` (80 GiB), `h100-nvl` (94 GiB), `h200-sxm` (141 GiB), and `b200-sxm` (192 GiB) profiles (plus aliases `h100`, `h200`, `b200`).

## CLI Usage

Run the built-in multi-architecture demonstration:

```bash
kv-cache-planner --demo
```

Run the deterministic scale/stress benchmark (prints JSON receipts, target <= 200ms):

```bash
kv-cache-planner --bench
```

List built-in model and GPU hardware presets:

```bash
kv-cache-planner --list-presets
kv-cache-planner --list-hardware
```

Plan capacity, PagedAttention fragmentation, and 8-GPU B200 sharding topologies:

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
  --hardware b200 \
  --gpus 8 \
  --weight-precision fp8 \
  --paged-seq-lens 513,1025,2049,4097 \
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

