# accel-roofline-calc

Zero-dependency Python package for hardware roofline analysis. Computes arithmetic intensity, accelerator ridge points, compute vs. memory-bandwidth ceilings, ideal runtimes, and achieved utilization for individual kernels or multi-kernel workloads.

## Install

```bash
pip install -e packages/accel-roofline-calc
```

## CLI Usage

Run the built-in multi-kernel demo on an H100 SXM BF16 profile:

```bash
accel-roofline-calc --demo
```

Analyze a dense GEMM kernel (`C[M,N] = A[M,K] @ B[K,N]`):

```bash
accel-roofline-calc --preset h100_sxm_bf16 gemm -m 4096 -n 4096 -k 4096 --time-ms 0.22
```

Analyze a custom kernel against custom accelerator specs:

```bash
accel-roofline-calc --peak-tflops 312 --bandwidth-gbs 2039 \
  analyze --name custom_op --flops 1.37e11 --bytes 1.0e8 --time-ms 0.6
```

List built-in hardware presets:

```bash
accel-roofline-calc --list-presets
```

Run the deterministic scale/stress benchmark across FlashAttention, GEMM, and MoE operators:

```bash
accel-roofline-calc --bench --preset h100_sxm_bf16
```

Evaluate the built-in operator suite against HBM, L2, and SRAM ceilings:

```bash
accel-roofline-calc --preset h100_sxm_bf16 hierarchy
```

Render a self-contained log-log multi-tier roofline SVG chart:

```bash
accel-roofline-calc --preset h100_sxm_bf16 svg > roofline.svg
```

## Extended Capabilities

- **Operator Library (`flash_attention_operator`, `gemm_operator`, `moe_operator`)**: Models FlashAttention-2 with GQA/MQA and causal masking, tiled dense/batched GEMM with split-K traffic, and Mixture-of-Experts FFN layers with expected active-expert weight loading and expert-parallel staging.
- **Memory-Hierarchy Model (`MemoryHierarchySpec`, `analyze_memory_hierarchy`)**: Evaluates kernels across HBM, L2 cache, on-chip SRAM, and compute ceilings, reporting per-tier arithmetic intensity, working-set fit, and the governing bottleneck.
- **Roofline SVG Generator (`render_roofline_svg`)**: Emits deterministic, XML-escaped log-log SVG charts plotting HBM, L2, and SRAM ceilings alongside kernel points.

## Example Output

```json
{
  "hardware": {
    "name": "NVIDIA H100 SXM (BF16 Tensor Core)",
    "precision": "bf16",
    "peak_tflops": 989.0,
    "memory_bandwidth_gbs": 3350.0,
    "ridge_point_flops_per_byte": 295.2239,
    "sram_bandwidth_gbs": 12000.0,
    "sram_ridge_point_flops_per_byte": 82.4167
  },
  "result": {
    "hardware_name": "NVIDIA H100 SXM (BF16 Tensor Core)",
    "kernel_name": "gemm_4096x4096x4096",
    "arithmetic_intensity": 1365.3333,
    "ridge_point": 295.2239,
    "bound": "compute",
    "attainable_tflops": 989.0,
    "compute_ceiling_tflops": 989.0,
    "memory_ceiling_tflops": 4573.8667,
    "ideal_time_ms": 0.138968,
    "compute_time_ms": 0.138968,
    "memory_time_ms": 0.030049,
    "intensity_gap_to_ridge": 0.0,
    "achieved_tflops": 624.7225,
    "achieved_bandwidth_gbs": 457.5604,
    "roofline_utilization": 0.6317,
    "peak_compute_utilization": 0.6317,
    "peak_bandwidth_utilization": 0.1366,
    "headroom_factor": 1.5831
  }
}
```
