"""GPU Kernel Fusion, FlashAttention-3 & PagedAttention Memory-Layout Lab.

Python 3.10+ standard library only (zero external dependencies).
Deterministically models 5 attention & memory-layout execution engines
(naive_sdpa_hbm, flash_attention_2_tiled, flash_attention_3_fp8_async,
paged_attention_vllm, ring_attention_seq_parallel) across 4 GPUs
(h100_sxm5, h200_sxm, b200_sxm, l40s_pcie) and 2 precisions (bf16, fp8_e4m3).

Computes physics-grounded roofline and memory-layout metrics:
  - HBM bytes transferred per attention layer (GB): O(N^2) materialized S/P
    matrices for naive_sdpa_hbm vs. O(N) SRAM-tiled IO for FlashAttention
  - Arithmetic intensity (FLOPs/Byte) and memory/compute/comm bottleneck regime
  - Achieved TFLOPS & Model FLOPs Utilization (MFU %)
  - Attention layer latency (ms)
  - PagedAttention KV-cache fragmentation waste (%) vs. contiguous pre-allocation waste (%)
  - Peak activation HBM (GB), per-GPU total HBM (GB), and OOM verdict
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "kernel_fusion_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "kernel-fusion-flash3-paged-lab"

REF_MODEL_LAYERS = 64
CONTIGUOUS_KV_WASTE_PCT = 64.5
CUDA_RUNTIME_OVERHEAD_GB = 2.0

ENGINE_ORDER: tuple[str, ...] = (
    "naive_sdpa_hbm",
    "flash_attention_2_tiled",
    "flash_attention_3_fp8_async",
    "paged_attention_vllm",
    "ring_attention_seq_parallel",
)

ENGINE_CATALOG: dict[str, dict[str, Any]] = {
    "naive_sdpa_hbm": {
        "id": "naive_sdpa_hbm",
        "name": "Naive SDPA (HBM Materialized)",
        "short_label": "Naive SDPA",
        "materializes_attn_matrix": True,
        "uses_sram_tiling": False,
        "uses_tma_async": False,
        "uses_paged_kv": False,
        "ring_degree": 1,
        "q_io_mult": 1.0,
        "kv_io_mult": 1.0,
        "bf16_compute_eff": 0.38,
        "fp8_compute_eff": 0.30,
        "fallback_bf16_eff": 0.36,
        "fallback_fp8_eff": 0.28,
        "kernel_launch_ms": 0.14,
        "description": "Unfused QK^T -> HBM write -> Softmax -> HBM write -> PV pipeline. Materializes O(N^2) attention score and probability matrices in HBM.",
    },
    "flash_attention_2_tiled": {
        "id": "flash_attention_2_tiled",
        "name": "FlashAttention-2 (SRAM Tiled)",
        "short_label": "FlashAttn-2",
        "materializes_attn_matrix": False,
        "uses_sram_tiling": True,
        "uses_tma_async": False,
        "uses_paged_kv": False,
        "ring_degree": 1,
        "q_io_mult": 1.0,
        "kv_io_mult": 1.15,
        "bf16_compute_eff": 0.62,
        "fp8_compute_eff": 0.44,
        "fallback_bf16_eff": 0.56,
        "fallback_fp8_eff": 0.40,
        "kernel_launch_ms": 0.04,
        "description": "Fused SRAM-tiled online softmax kernel. Eliminates O(N^2) HBM score materialization and keeps intermediate tiles inside on-chip SRAM.",
    },
    "flash_attention_3_fp8_async": {
        "id": "flash_attention_3_fp8_async",
        "name": "FlashAttention-3 (TMA Async + FP8)",
        "short_label": "FlashAttn-3",
        "materializes_attn_matrix": False,
        "uses_sram_tiling": True,
        "uses_tma_async": True,
        "uses_paged_kv": False,
        "ring_degree": 1,
        "q_io_mult": 1.0,
        "kv_io_mult": 1.05,
        "bf16_compute_eff": 0.78,
        "fp8_compute_eff": 0.68,
        "fallback_bf16_eff": 0.58,
        "fallback_fp8_eff": 0.46,
        "kernel_launch_ms": 0.03,
        "description": "Warp-specialized asynchronous TMA + WGMMA ping-pong pipeline overlapping GEMM and softmax with native FP8 E4M3 block quantization on Hopper/Blackwell.",
    },
    "paged_attention_vllm": {
        "id": "paged_attention_vllm",
        "name": "PagedAttention (vLLM Block Table)",
        "short_label": "PagedAttn",
        "materializes_attn_matrix": False,
        "uses_sram_tiling": True,
        "uses_tma_async": False,
        "uses_paged_kv": True,
        "ring_degree": 1,
        "q_io_mult": 1.0,
        "kv_io_mult": 1.22,
        "bf16_compute_eff": 0.56,
        "fp8_compute_eff": 0.46,
        "fallback_bf16_eff": 0.52,
        "fallback_fp8_eff": 0.42,
        "kernel_launch_ms": 0.05,
        "description": "Virtual-memory-style non-contiguous KV-cache block table with fused tiled attention. Cuts KV fragmentation waste from ~65% to under 4%.",
    },
    "ring_attention_seq_parallel": {
        "id": "ring_attention_seq_parallel",
        "name": "Ring Attention (8x Seq-Parallel)",
        "short_label": "Ring Attn 8x",
        "materializes_attn_matrix": False,
        "uses_sram_tiling": True,
        "uses_tma_async": True,
        "uses_paged_kv": False,
        "ring_degree": 8,
        "q_io_mult": 1.0,
        "kv_io_mult": 1.08,
        "bf16_compute_eff": 0.66,
        "fp8_compute_eff": 0.58,
        "fallback_bf16_eff": 0.50,
        "fallback_fp8_eff": 0.42,
        "kernel_launch_ms": 0.08,
        "description": "Shards long sequences across an 8-GPU NVLink ring and overlaps peer KV-block transfers with SRAM-tiled attention to scale past 256k context.",
    },
}

GPU_ORDER: tuple[str, ...] = (
    "h100_sxm5",
    "h200_sxm",
    "b200_sxm",
    "l40s_pcie",
)

GPU_CATALOG: dict[str, dict[str, Any]] = {
    "h100_sxm5": {
        "id": "h100_sxm5",
        "name": "NVIDIA H100 SXM5 (80 GB HBM3)",
        "short_label": "H100 SXM5",
        "hbm_gb": 80.0,
        "hbm_bw_gb_s": 3350.0,
        "peak_tflops_bf16": 989.0,
        "peak_tflops_fp8": 1979.0,
        "sram_kb_per_sm": 228,
        "sm_count": 132,
        "nvlink_bw_gb_s": 450.0,
        "supports_tma_wgmma": True,
        "description": "Hopper SXM5 flagship: 80 GB HBM3 at 3.35 TB/s, 989 TFLOPS BF16 / 1979 TFLOPS FP8, asynchronous TMA & WGMMA.",
    },
    "h200_sxm": {
        "id": "h200_sxm",
        "name": "NVIDIA H200 SXM (141 GB HBM3e)",
        "short_label": "H200 SXM",
        "hbm_gb": 141.0,
        "hbm_bw_gb_s": 4800.0,
        "peak_tflops_bf16": 989.0,
        "peak_tflops_fp8": 1979.0,
        "sram_kb_per_sm": 228,
        "sm_count": 132,
        "nvlink_bw_gb_s": 450.0,
        "supports_tma_wgmma": True,
        "description": "Hopper HBM3e upgrade: 141 GB capacity and 4.80 TB/s memory bandwidth with full TMA/WGMMA async pipelines.",
    },
    "b200_sxm": {
        "id": "b200_sxm",
        "name": "NVIDIA B200 SXM (192 GB HBM3e)",
        "short_label": "B200 SXM",
        "hbm_gb": 192.0,
        "hbm_bw_gb_s": 8000.0,
        "peak_tflops_bf16": 2250.0,
        "peak_tflops_fp8": 4500.0,
        "sram_kb_per_sm": 256,
        "sm_count": 148,
        "nvlink_bw_gb_s": 900.0,
        "supports_tma_wgmma": True,
        "description": "Blackwell SXM: 192 GB HBM3e at 8.0 TB/s, 2250 TFLOPS BF16 / 4500 TFLOPS FP8, 900 GB/s NVLink ring bandwidth.",
    },
    "l40s_pcie": {
        "id": "l40s_pcie",
        "name": "NVIDIA L40S PCIe (48 GB GDDR6)",
        "short_label": "L40S PCIe",
        "hbm_gb": 48.0,
        "hbm_bw_gb_s": 864.0,
        "peak_tflops_bf16": 362.0,
        "peak_tflops_fp8": 733.0,
        "sram_kb_per_sm": 128,
        "sm_count": 142,
        "nvlink_bw_gb_s": 64.0,
        "supports_tma_wgmma": False,
        "description": "Ada Lovelace PCIe workhorse: 48 GB GDDR6 at 864 GB/s, 362 TFLOPS BF16 / 733 TFLOPS FP8, no Hopper TMA async engine.",
    },
}

PRECISION_ORDER: tuple[str, ...] = ("bf16", "fp8_e4m3")

PRECISION_CATALOG: dict[str, dict[str, Any]] = {
    "bf16": {
        "id": "bf16",
        "name": "BF16 (16-bit Brain Float)",
        "short_label": "BF16",
        "bytes_per_elem": 2.0,
        "description": "Standard 16-bit training and inference precision with wide dynamic range and zero block-scaling overhead.",
    },
    "fp8_e4m3": {
        "id": "fp8_e4m3",
        "name": "FP8 E4M3 (8-bit Tensor Core)",
        "short_label": "FP8 E4M3",
        "bytes_per_elem": 1.0,
        "description": "8-bit floating point doubling Tensor Core throughput and halving Q/K/V/O HBM traffic on Hopper, Blackwell, and Ada.",
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "engine_id": "flash_attention_3_fp8_async",
    "gpu_id": "h100_sxm5",
    "precision": "fp8_e4m3",
    "seq_len": 16384,
    "head_dim": 128,
    "num_heads": 64,
    "gqa_ratio": 8,
    "block_size_tokens": 32,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "seq_len": (1024, 262144),
    "num_heads": (16, 128),
}

_ENUM_INTS: dict[str, tuple[int, ...]] = {
    "head_dim": (64, 128, 256),
    "gqa_ratio": (1, 4, 8),
    "block_size_tokens": (16, 32, 64),
}


def _round2(value: float) -> float:
    return round(float(value), 2)


def _round4(value: float) -> float:
    return round(float(value), 4)


def _validate_int(name: str, value: Any, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer in [{lo}, {hi}]")
    if value < lo or value > hi:
        raise ValueError(f"{name} must be an integer in [{lo}, {hi}], got {value!r}")
    return value


def _validate_enum_int(name: str, value: Any, allowed: tuple[int, ...]) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer in {allowed}")
    if value not in allowed:
        raise ValueError(f"{name} must be one of {allowed}, got {value!r}")
    return value


def list_kernel_fusion_catalog() -> dict[str, Any]:
    """Return deep copies of engines, GPUs, precisions, orders, and defaults."""
    return {
        "engines": copy.deepcopy(ENGINE_CATALOG),
        "gpus": copy.deepcopy(GPU_CATALOG),
        "precisions": copy.deepcopy(PRECISION_CATALOG),
        "engine_order": list(ENGINE_ORDER),
        "gpu_order": list(GPU_ORDER),
        "precision_order": list(PRECISION_ORDER),
        "default_config": copy.deepcopy(DEFAULT_CONFIG),
    }


def _normalize_config(config: dict[str, Any] | None) -> dict[str, Any]:
    if config is None:
        raw: dict[str, Any] = {}
    elif isinstance(config, dict):
        raw = config
    else:
        raise ValueError(f"config must be a dict or None, got {type(config).__name__}")

    unknown = sorted(set(raw.keys()) - _ALLOWED_KEYS)
    if unknown:
        raise KeyError(f"Unknown config key(s): {', '.join(unknown)}")

    engine_id = raw.get("engine_id", DEFAULT_CONFIG["engine_id"])
    if not isinstance(engine_id, str) or engine_id not in ENGINE_CATALOG:
        raise KeyError(
            f"Unknown engine_id {engine_id!r}. Valid: {', '.join(ENGINE_CATALOG.keys())}"
        )

    gpu_id = raw.get("gpu_id", DEFAULT_CONFIG["gpu_id"])
    if not isinstance(gpu_id, str) or gpu_id not in GPU_CATALOG:
        raise KeyError(
            f"Unknown gpu_id {gpu_id!r}. Valid: {', '.join(GPU_CATALOG.keys())}"
        )

    precision = raw.get("precision", DEFAULT_CONFIG["precision"])
    if not isinstance(precision, str) or precision not in PRECISION_CATALOG:
        raise KeyError(
            f"Unknown precision {precision!r}. Valid: {', '.join(PRECISION_CATALOG.keys())}"
        )

    cfg: dict[str, Any] = {
        "engine_id": engine_id,
        "gpu_id": gpu_id,
        "precision": precision,
    }

    for k, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_int(k, val, lo, hi)

    for k, allowed in _ENUM_INTS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_enum_int(k, val, allowed)

    return cfg


def _evaluate_single(
    engine: dict[str, Any],
    gpu: dict[str, Any],
    prec: dict[str, Any],
    seq_len: int,
    head_dim: int,
    num_heads: int,
    gqa_ratio: int,
    block_size_tokens: int,
) -> dict[str, Any]:
    """Core deterministic physics roofline and memory-layout model for one attention layer."""
    n = float(seq_len)
    h_q = float(num_heads)
    h_kv = float(max(1, num_heads // gqa_ratio))
    d = float(head_dim)
    b = float(prec["bytes_per_elem"])
    ring_degree = int(engine["ring_degree"])

    # Causal self-attention GEMM FLOPs: 2 * H_q * N^2 * d (QK^T + PV with 0.5 causal triangle)
    total_flops = 2.0 * h_q * n * n * d
    flops_per_gpu = total_flops / float(ring_degree)

    # HBM traffic per attention layer (per GPU)
    q_o_bytes = 2.0 * h_q * (n / float(ring_degree)) * d * b * float(engine["q_io_mult"])
    kv_bytes = 2.0 * h_kv * n * d * b * float(engine["kv_io_mult"])
    lse_bytes = 4.0 * h_q * (n / float(ring_degree))

    if engine["materializes_attn_matrix"]:
        # Naive SDPA writes/reads S (QK^T) and P (softmax(S)) in FP16/BF16 (2 bytes) in HBM: 4 * H_q * N^2 * 2
        attn_matrix_io_bytes = 4.0 * h_q * n * n * 2.0
        hbm_bytes_per_gpu = q_o_bytes + kv_bytes + attn_matrix_io_bytes
    else:
        attn_matrix_io_bytes = 0.0
        hbm_bytes_per_gpu = q_o_bytes + kv_bytes + lse_bytes

    hbm_bytes_gb = hbm_bytes_per_gpu / 1e9
    arithmetic_intensity = flops_per_gpu / max(hbm_bytes_per_gpu, 1.0)

    # Peak TFLOPS and compute efficiency
    is_fp8 = prec["id"] == "fp8_e4m3"
    peak_tflops = float(gpu["peak_tflops_fp8"] if is_fp8 else gpu["peak_tflops_bf16"])

    if engine["uses_tma_async"] and not gpu["supports_tma_wgmma"]:
        compute_eff = float(engine["fallback_fp8_eff"] if is_fp8 else engine["fallback_bf16_eff"])
    else:
        compute_eff = float(engine["fp8_compute_eff"] if is_fp8 else engine["bf16_compute_eff"])

    # PagedAttention block-size gather efficiency adjustment (larger blocks amortize block-table lookups)
    if engine["uses_paged_kv"]:
        if block_size_tokens == 16:
            compute_eff *= 0.95
        elif block_size_tokens == 64:
            compute_eff *= 1.03

    # Head-dim scaling (head_dim=256 has slightly higher register pressure; head_dim=64 has lower MMA tile ratio)
    if head_dim == 64:
        compute_eff *= 0.94
    elif head_dim == 256:
        compute_eff *= 0.96

    effective_compute_tflops = peak_tflops * compute_eff

    # Roofline times (ms)
    t_mem_ms = (hbm_bytes_per_gpu / (float(gpu["hbm_bw_gb_s"]) * 1e9)) * 1000.0
    t_comp_ms = (flops_per_gpu / (effective_compute_tflops * 1e12)) * 1000.0

    if ring_degree > 1:
        # Each GPU receives (ring_degree - 1) / ring_degree of K,V over NVLink ring
        kv_ring_bytes = 2.0 * h_kv * n * d * b * (1.0 - 1.0 / float(ring_degree))
        t_comm_ms = (kv_ring_bytes / (float(gpu["nvlink_bw_gb_s"]) * 1e9)) * 1000.0
        t_compute_comm_ms = max(t_comp_ms, t_comm_ms) + 0.08 * min(t_comp_ms, t_comm_ms)
    else:
        t_comm_ms = 0.0
        t_compute_comm_ms = t_comp_ms

    latency_ms = (
        max(t_mem_ms, t_compute_comm_ms)
        + 0.12 * min(t_mem_ms, t_compute_comm_ms)
        + float(engine["kernel_launch_ms"])
    )
    achieved_tflops = (flops_per_gpu / (latency_ms / 1000.0)) / 1e12
    mfu_pct = min(100.0, (achieved_tflops / peak_tflops) * 100.0)

    if t_mem_ms >= t_compute_comm_ms:
        regime = "memory_bound"
    elif t_comm_ms > t_comp_ms:
        regime = "comm_bound"
    else:
        regime = "compute_bound"

    # KV-cache memory (64-layer reference model) & PagedAttention vs Contiguous waste (%)
    kv_active_model_gb = (float(REF_MODEL_LAYERS) * 2.0 * h_kv * n * d * b) / 1e9
    kv_mha_ref_gb = (float(REF_MODEL_LAYERS) * 2.0 * h_q * n * d * b) / 1e9
    gqa_kv_reduction_x = kv_mha_ref_gb / max(kv_active_model_gb, 1e-9)

    paged_waste_pct = ((0.5 * float(block_size_tokens)) / (n + 0.5 * float(block_size_tokens))) * 100.0 + 0.15
    contiguous_waste_pct = CONTIGUOUS_KV_WASTE_PCT
    active_kv_waste_pct = paged_waste_pct if engine["uses_paged_kv"] else contiguous_waste_pct

    kv_allocated_per_gpu_gb = (kv_active_model_gb / (1.0 - active_kv_waste_pct / 100.0)) / float(ring_degree)

    # Peak activation HBM per GPU (GB)
    if engine["materializes_attn_matrix"]:
        # Simultaneous S and P matrices in HBM (2 bytes each) + Q, K, V, O tensors
        peak_activation_hbm_gb = (
            (2.0 * h_q * n * n * 2.0) + ((2.0 * h_q + 2.0 * h_kv) * n * d * b)
        ) / 1e9
    elif ring_degree > 1:
        # Sharded Q, O, LSE + double-buffered K, V chunks
        n_shard = n / float(ring_degree)
        peak_activation_hbm_gb = (
            (2.0 * h_q * n_shard * d * b)
            + (4.0 * h_kv * n_shard * d * b)
            + (4.0 * h_q * n_shard)
        ) / 1e9
    else:
        peak_activation_hbm_gb = (
            ((2.0 * h_q + 2.0 * h_kv) * n * d * b) + (4.0 * h_q * n)
        ) / 1e9

    total_hbm_gb = peak_activation_hbm_gb + kv_allocated_per_gpu_gb + CUDA_RUNTIME_OVERHEAD_GB
    gpu_hbm_gb = float(gpu["hbm_gb"])
    hbm_utilization_pct = (total_hbm_gb / gpu_hbm_gb) * 100.0
    oom = total_hbm_gb > gpu_hbm_gb

    if oom:
        verdict_code = "FAIL_HBM_OOM"
        verdict_label = "FAIL — HBM Capacity Exceeded (Switch to FlashAttention / Ring Attention or Reduce Seq Len)"
        pass_all = False
    elif engine["materializes_attn_matrix"] and seq_len >= 8192:
        verdict_code = "WARN_QUADRATIC_HBM_WALL"
        verdict_label = "WARN — Quadratic O(N^2) HBM Bottleneck (Fuse with FlashAttention)"
        pass_all = True
    elif engine["uses_tma_async"] and not gpu["supports_tma_wgmma"]:
        verdict_code = "WARN_NO_TMA_FALLBACK"
        verdict_label = "WARN — GPU Lacks Hopper/Blackwell TMA Async Pipeline (Fallback Efficiency)"
        pass_all = True
    else:
        verdict_code = "PASS"
        verdict_label = "PASS — Fused, HBM-Safe & High Tensor Core Utilization"
        pass_all = True

    return {
        "engine_id": engine["id"],
        "engine_name": engine["name"],
        "engine_short": engine["short_label"],
        "gpu_id": gpu["id"],
        "gpu_short": gpu["short_label"],
        "precision": prec["id"],
        "precision_short": prec["short_label"],
        "ring_degree": ring_degree,
        "num_kv_heads": int(h_kv),
        "hbm_bytes_gb": _round4(hbm_bytes_gb),
        "attn_matrix_io_gb": _round4(attn_matrix_io_bytes / 1e9),
        "arithmetic_intensity": _round2(arithmetic_intensity),
        "peak_tflops": _round2(peak_tflops),
        "achieved_tflops": _round2(achieved_tflops),
        "mfu_pct": _round2(mfu_pct),
        "latency_ms": _round4(latency_ms),
        "t_mem_ms": _round4(t_mem_ms),
        "t_comp_ms": _round4(t_comp_ms),
        "t_comm_ms": _round4(t_comm_ms),
        "regime": regime,
        "kv_active_model_gb": _round4(kv_active_model_gb),
        "kv_allocated_per_gpu_gb": _round4(kv_allocated_per_gpu_gb),
        "gqa_kv_reduction_x": _round2(gqa_kv_reduction_x),
        "paged_waste_pct": _round2(paged_waste_pct),
        "contiguous_waste_pct": _round2(contiguous_waste_pct),
        "active_kv_waste_pct": _round2(active_kv_waste_pct),
        "peak_activation_hbm_gb": _round4(peak_activation_hbm_gb),
        "total_hbm_gb": _round2(total_hbm_gb),
        "gpu_hbm_gb": _round2(gpu_hbm_gb),
        "hbm_utilization_pct": _round2(hbm_utilization_pct),
        "oom": oom,
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "pass_all": pass_all,
    }


def simulate_kernel_fusion(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic GPU Kernel Fusion, FlashAttention-3 & PagedAttention simulation."""
    cfg = _normalize_config(config)
    engine = ENGINE_CATALOG[cfg["engine_id"]]
    gpu = GPU_CATALOG[cfg["gpu_id"]]
    prec = PRECISION_CATALOG[cfg["precision"]]

    primary = _evaluate_single(
        engine=engine,
        gpu=gpu,
        prec=prec,
        seq_len=cfg["seq_len"],
        head_dim=cfg["head_dim"],
        num_heads=cfg["num_heads"],
        gqa_ratio=cfg["gqa_ratio"],
        block_size_tokens=cfg["block_size_tokens"],
    )

    engine_comparison = [
        _evaluate_single(
            engine=ENGINE_CATALOG[eid],
            gpu=gpu,
            prec=prec,
            seq_len=cfg["seq_len"],
            head_dim=cfg["head_dim"],
            num_heads=cfg["num_heads"],
            gqa_ratio=cfg["gqa_ratio"],
            block_size_tokens=cfg["block_size_tokens"],
        )
        for eid in ENGINE_ORDER
    ]

    gpu_comparison = [
        _evaluate_single(
            engine=engine,
            gpu=GPU_CATALOG[gid],
            prec=prec,
            seq_len=cfg["seq_len"],
            head_dim=cfg["head_dim"],
            num_heads=cfg["num_heads"],
            gqa_ratio=cfg["gqa_ratio"],
            block_size_tokens=cfg["block_size_tokens"],
        )
        for gid in GPU_ORDER
    ]

    # Sequence-length sweep (4k..256k) for HBM Bytes Moved chart
    seq_grid = (4096, 8192, 16384, 32768, 65536, 131072, 262144)
    seq_curves: dict[str, list[dict[str, float]]] = {}
    for eid in ENGINE_ORDER:
        pts: list[dict[str, float]] = []
        for s_len in seq_grid:
            pt = _evaluate_single(
                engine=ENGINE_CATALOG[eid],
                gpu=gpu,
                prec=prec,
                seq_len=s_len,
                head_dim=cfg["head_dim"],
                num_heads=cfg["num_heads"],
                gqa_ratio=cfg["gqa_ratio"],
                block_size_tokens=cfg["block_size_tokens"],
            )
            pts.append(
                {
                    "seq_len": s_len,
                    "hbm_bytes_gb": pt["hbm_bytes_gb"],
                    "latency_ms": pt["latency_ms"],
                    "achieved_tflops": pt["achieved_tflops"],
                }
            )
        seq_curves[eid] = pts

    return {
        "config": cfg,
        "engine": copy.deepcopy(engine),
        "gpu": copy.deepcopy(gpu),
        "precision_spec": copy.deepcopy(prec),
        "compute_io": {
            "hbm_bytes_gb": primary["hbm_bytes_gb"],
            "attn_matrix_io_gb": primary["attn_matrix_io_gb"],
            "arithmetic_intensity": primary["arithmetic_intensity"],
            "peak_tflops": primary["peak_tflops"],
            "achieved_tflops": primary["achieved_tflops"],
            "mfu_pct": primary["mfu_pct"],
            "latency_ms": primary["latency_ms"],
            "t_mem_ms": primary["t_mem_ms"],
            "t_comp_ms": primary["t_comp_ms"],
            "t_comm_ms": primary["t_comm_ms"],
            "regime": primary["regime"],
            "ring_degree": primary["ring_degree"],
        },
        "memory_layout": {
            "num_kv_heads": primary["num_kv_heads"],
            "kv_active_model_gb": primary["kv_active_model_gb"],
            "kv_allocated_per_gpu_gb": primary["kv_allocated_per_gpu_gb"],
            "gqa_kv_reduction_x": primary["gqa_kv_reduction_x"],
            "paged_waste_pct": primary["paged_waste_pct"],
            "contiguous_waste_pct": primary["contiguous_waste_pct"],
            "active_kv_waste_pct": primary["active_kv_waste_pct"],
            "peak_activation_hbm_gb": primary["peak_activation_hbm_gb"],
            "total_hbm_gb": primary["total_hbm_gb"],
            "gpu_hbm_gb": primary["gpu_hbm_gb"],
            "hbm_utilization_pct": primary["hbm_utilization_pct"],
            "oom": primary["oom"],
        },
        "verdict": {
            "code": primary["verdict_code"],
            "label": primary["verdict_label"],
            "pass_all": primary["pass_all"],
        },
        "engine_comparison": engine_comparison,
        "gpu_comparison": gpu_comparison,
        "seq_curves": seq_curves,
        "mode": "live_python_simulator",
    }


def sign_receipt(body: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical timestamp-free SHA-256 signature over sorted compact JSON."""
    clean = {k: v for k, v in body.items() if k != "signature"}
    digest = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return {**clean, "signature": digest}


def verify_receipt(receipt: dict[str, Any]) -> bool:
    """Verify canonical SHA-256 signature on a receipt dict."""
    if not isinstance(receipt, dict):
        return False
    claimed = receipt.get("signature")
    if not isinstance(claimed, str) or len(claimed) != 64:
        return False
    clean = {k: v for k, v in receipt.items() if k != "signature"}
    expected = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return claimed == expected


def run_kernel_fusion_suite(
    *,
    write_receipt: bool = False,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run benchmark presets, verify all 8 mathematical invariants, and emit signed receipt."""
    default_sim = simulate_kernel_fusion(DEFAULT_CONFIG)

    preset_specs = [
        ("h100_fa3_fp8_16k", "flash_attention_3_fp8_async", "h100_sxm5", "fp8_e4m3", 16384, 128, 64, 8, 32),
        ("h100_naive_bf16_16k", "naive_sdpa_hbm", "h100_sxm5", "bf16", 16384, 128, 64, 8, 32),
        ("h100_fa2_bf16_16k", "flash_attention_2_tiled", "h100_sxm5", "bf16", 16384, 128, 64, 8, 32),
        ("b200_fa3_fp8_64k", "flash_attention_3_fp8_async", "b200_sxm", "fp8_e4m3", 65536, 128, 64, 8, 32),
        ("h200_paged_bf16_32k", "paged_attention_vllm", "h200_sxm", "bf16", 32768, 128, 64, 8, 16),
        ("h100_ring8_fp8_256k", "ring_attention_seq_parallel", "h100_sxm5", "fp8_e4m3", 262144, 128, 64, 8, 32),
    ]
    benchmarks: list[dict[str, Any]] = []
    for pid, eid, gid, prec, slen, hdim, nheads, gqa, bsz in preset_specs:
        sim = simulate_kernel_fusion(
            {
                "engine_id": eid,
                "gpu_id": gid,
                "precision": prec,
                "seq_len": slen,
                "head_dim": hdim,
                "num_heads": nheads,
                "gqa_ratio": gqa,
                "block_size_tokens": bsz,
            }
        )
        benchmarks.append(
            {
                "preset_id": pid,
                "engine_id": eid,
                "engine_name": sim["engine"]["name"],
                "gpu_id": gid,
                "gpu_name": sim["gpu"]["short_label"],
                "precision": prec,
                "seq_len": slen,
                "gqa_ratio": gqa,
                "block_size_tokens": bsz,
                "hbm_bytes_gb": sim["compute_io"]["hbm_bytes_gb"],
                "arithmetic_intensity": sim["compute_io"]["arithmetic_intensity"],
                "achieved_tflops": sim["compute_io"]["achieved_tflops"],
                "mfu_pct": sim["compute_io"]["mfu_pct"],
                "latency_ms": sim["compute_io"]["latency_ms"],
                "active_kv_waste_pct": sim["memory_layout"]["active_kv_waste_pct"],
                "peak_activation_hbm_gb": sim["memory_layout"]["peak_activation_hbm_gb"],
                "oom": sim["memory_layout"]["oom"],
                "verdict": sim["verdict"]["code"],
            }
        )

    # INV-01: All 5 engines x 4 GPUs and 5 engines x 2 precisions simulate cleanly
    sweep_eng_gpu = [
        simulate_kernel_fusion({"engine_id": eid, "gpu_id": gid})
        for eid in ENGINE_ORDER
        for gid in GPU_ORDER
    ]
    sweep_eng_prec = [
        simulate_kernel_fusion({"engine_id": eid, "precision": pid})
        for eid in ENGINE_ORDER
        for pid in PRECISION_ORDER
    ]
    valid_verdicts = {"PASS", "FAIL_HBM_OOM", "WARN_QUADRATIC_HBM_WALL", "WARN_NO_TMA_FALLBACK"}

    # INV-02: FlashAttention HBM IO << Naive SDPA at seq_len >= 16384
    naive_16k = simulate_kernel_fusion({"engine_id": "naive_sdpa_hbm", "gpu_id": "h100_sxm5", "precision": "bf16", "seq_len": 16384})
    fa2_16k = simulate_kernel_fusion({"engine_id": "flash_attention_2_tiled", "gpu_id": "h100_sxm5", "precision": "bf16", "seq_len": 16384})
    fa3_16k = simulate_kernel_fusion({"engine_id": "flash_attention_3_fp8_async", "gpu_id": "h100_sxm5", "precision": "bf16", "seq_len": 16384})
    io_reduction_fa2 = naive_16k["compute_io"]["hbm_bytes_gb"] / max(fa2_16k["compute_io"]["hbm_bytes_gb"], 1e-9)
    io_reduction_fa3 = naive_16k["compute_io"]["hbm_bytes_gb"] / max(fa3_16k["compute_io"]["hbm_bytes_gb"], 1e-9)

    # INV-03: FlashAttention-3 FP8 achieves higher TFLOPS & lower latency than FA2 BF16 on H100 & B200
    h100_fa3_fp8 = simulate_kernel_fusion({"engine_id": "flash_attention_3_fp8_async", "gpu_id": "h100_sxm5", "precision": "fp8_e4m3", "seq_len": 16384})
    h100_fa2_bf16 = simulate_kernel_fusion({"engine_id": "flash_attention_2_tiled", "gpu_id": "h100_sxm5", "precision": "bf16", "seq_len": 16384})
    b200_fa3_fp8 = simulate_kernel_fusion({"engine_id": "flash_attention_3_fp8_async", "gpu_id": "b200_sxm", "precision": "fp8_e4m3", "seq_len": 16384})
    b200_fa2_bf16 = simulate_kernel_fusion({"engine_id": "flash_attention_2_tiled", "gpu_id": "b200_sxm", "precision": "bf16", "seq_len": 16384})

    # INV-04: PagedAttention reduces KV waste vs contiguous allocation & smaller block wastes less
    paged_b16 = simulate_kernel_fusion({"engine_id": "paged_attention_vllm", "seq_len": 4096, "block_size_tokens": 16})
    paged_b32 = simulate_kernel_fusion({"engine_id": "paged_attention_vllm", "seq_len": 4096, "block_size_tokens": 32})
    paged_b64 = simulate_kernel_fusion({"engine_id": "paged_attention_vllm", "seq_len": 4096, "block_size_tokens": 64})

    # INV-05: GQA ratio 8 reduces KV cache memory by ~8x vs MHA ratio 1
    mha_sim = simulate_kernel_fusion({"num_heads": 64, "gqa_ratio": 1, "seq_len": 16384, "precision": "bf16"})
    gqa4_sim = simulate_kernel_fusion({"num_heads": 64, "gqa_ratio": 4, "seq_len": 16384, "precision": "bf16"})
    gqa8_sim = simulate_kernel_fusion({"num_heads": 64, "gqa_ratio": 8, "seq_len": 16384, "precision": "bf16"})
    gqa8_ratio_actual = mha_sim["memory_layout"]["kv_active_model_gb"] / max(gqa8_sim["memory_layout"]["kv_active_model_gb"], 1e-9)
    gqa4_ratio_actual = mha_sim["memory_layout"]["kv_active_model_gb"] / max(gqa4_sim["memory_layout"]["kv_active_model_gb"], 1e-9)

    # INV-06: HBM traffic & latency scale monotonically with seq_len
    mono_seqs = (2048, 8192, 32768, 131072)
    naive_mono = [simulate_kernel_fusion({"engine_id": "naive_sdpa_hbm", "seq_len": s}) for s in mono_seqs]
    fa3_mono = [simulate_kernel_fusion({"engine_id": "flash_attention_3_fp8_async", "seq_len": s}) for s in mono_seqs]

    # INV-07: Naive SDPA OOMs at 32k on H100 while FlashAttention-3 & Ring Attention survive
    naive_32k_h100 = simulate_kernel_fusion({"engine_id": "naive_sdpa_hbm", "gpu_id": "h100_sxm5", "precision": "bf16", "seq_len": 32768})
    fa3_32k_h100 = simulate_kernel_fusion({"engine_id": "flash_attention_3_fp8_async", "gpu_id": "h100_sxm5", "precision": "bf16", "seq_len": 32768})
    ring_256k_h100 = simulate_kernel_fusion({"engine_id": "ring_attention_seq_parallel", "gpu_id": "h100_sxm5", "precision": "fp8_e4m3", "seq_len": 262144})

    # INV-08: Fusion dramatically raises arithmetic intensity & MFU over Naive SDPA
    ai_gain_fa3 = h100_fa3_fp8["compute_io"]["arithmetic_intensity"] / max(naive_16k["compute_io"]["arithmetic_intensity"], 1e-9)

    invariants = [
        {
            "id": "INV-01",
            "name": "all_engines_gpus_precisions_valid",
            "passed": (
                len(sweep_eng_gpu) == 20
                and len(sweep_eng_prec) == 10
                and all(
                    s["compute_io"]["hbm_bytes_gb"] > 0.0
                    and s["compute_io"]["achieved_tflops"] > 0.0
                    and s["compute_io"]["latency_ms"] > 0.0
                    and s["verdict"]["code"] in valid_verdicts
                    for s in sweep_eng_gpu + sweep_eng_prec
                )
            ),
            "detail": "20 engine x GPU and 10 engine x precision points verified with positive finite HBM IO, TFLOPS, latency, and valid verdicts",
        },
        {
            "id": "INV-02",
            "name": "flash_attention_hbm_io_beats_naive_at_long_seq",
            "passed": (
                io_reduction_fa2 > 100.0
                and io_reduction_fa3 > 100.0
                and fa3_16k["compute_io"]["attn_matrix_io_gb"] == 0.0
                and naive_16k["compute_io"]["attn_matrix_io_gb"] > 100.0
            ),
            "detail": (
                f"At seq=16384 BF16: Naive SDPA moves {naive_16k['compute_io']['hbm_bytes_gb']:.2f} GB vs "
                f"FA2 {fa2_16k['compute_io']['hbm_bytes_gb']:.2f} GB ({io_reduction_fa2:.0f}x less) and "
                f"FA3 {fa3_16k['compute_io']['hbm_bytes_gb']:.2f} GB ({io_reduction_fa3:.0f}x less)"
            ),
        },
        {
            "id": "INV-03",
            "name": "fa3_fp8_outperforms_fa2_bf16_on_h100_and_b200",
            "passed": (
                h100_fa3_fp8["compute_io"]["achieved_tflops"] > h100_fa2_bf16["compute_io"]["achieved_tflops"] * 1.8
                and h100_fa3_fp8["compute_io"]["latency_ms"] < h100_fa2_bf16["compute_io"]["latency_ms"]
                and b200_fa3_fp8["compute_io"]["achieved_tflops"] > b200_fa2_bf16["compute_io"]["achieved_tflops"] * 1.8
                and b200_fa3_fp8["compute_io"]["latency_ms"] < b200_fa2_bf16["compute_io"]["latency_ms"]
            ),
            "detail": (
                f"H100: FA3 FP8 {h100_fa3_fp8['compute_io']['achieved_tflops']:.0f} TFLOPS vs FA2 BF16 {h100_fa2_bf16['compute_io']['achieved_tflops']:.0f} TFLOPS; "
                f"B200: FA3 FP8 {b200_fa3_fp8['compute_io']['achieved_tflops']:.0f} vs FA2 BF16 {b200_fa2_bf16['compute_io']['achieved_tflops']:.0f} TFLOPS"
            ),
        },
        {
            "id": "INV-04",
            "name": "paged_attention_slashes_kv_fragmentation_waste",
            "passed": (
                paged_b16["memory_layout"]["active_kv_waste_pct"]
                < paged_b32["memory_layout"]["active_kv_waste_pct"]
                < paged_b64["memory_layout"]["active_kv_waste_pct"]
                < 4.0
                and paged_b16["memory_layout"]["contiguous_waste_pct"] > 60.0
            ),
            "detail": (
                f"At seq=4096: PagedAttention waste B=16 ({paged_b16['memory_layout']['active_kv_waste_pct']:.2f}%) < "
                f"B=32 ({paged_b32['memory_layout']['active_kv_waste_pct']:.2f}%) < "
                f"B=64 ({paged_b64['memory_layout']['active_kv_waste_pct']:.2f}%) vs contiguous {paged_b16['memory_layout']['contiguous_waste_pct']:.1f}%"
            ),
        },
        {
            "id": "INV-05",
            "name": "gqa_ratio_8_reduces_kv_cache_by_8x",
            "passed": (
                abs(gqa8_ratio_actual - 8.0) <= 0.01
                and abs(gqa4_ratio_actual - 4.0) <= 0.01
                and gqa8_sim["memory_layout"]["gqa_kv_reduction_x"] == 8.0
            ),
            "detail": (
                f"64-layer 16k BF16 KV cache: MHA(1)={mha_sim['memory_layout']['kv_active_model_gb']:.2f} GB -> "
                f"GQA(4)={gqa4_sim['memory_layout']['kv_active_model_gb']:.2f} GB ({gqa4_ratio_actual:.2f}x) -> "
                f"GQA(8)={gqa8_sim['memory_layout']['kv_active_model_gb']:.2f} GB ({gqa8_ratio_actual:.2f}x)"
            ),
        },
        {
            "id": "INV-06",
            "name": "hbm_traffic_and_latency_monotonic_in_seq_len",
            "passed": (
                all(
                    naive_mono[i]["compute_io"]["hbm_bytes_gb"] < naive_mono[i + 1]["compute_io"]["hbm_bytes_gb"]
                    and naive_mono[i]["compute_io"]["latency_ms"] < naive_mono[i + 1]["compute_io"]["latency_ms"]
                    and fa3_mono[i]["compute_io"]["hbm_bytes_gb"] < fa3_mono[i + 1]["compute_io"]["hbm_bytes_gb"]
                    and fa3_mono[i]["compute_io"]["latency_ms"] < fa3_mono[i + 1]["compute_io"]["latency_ms"]
                    for i in range(len(mono_seqs) - 1)
                )
            ),
            "detail": (
                f"FA3 HBM GB across 2k..128k: "
                + " < ".join(f"{s['compute_io']['hbm_bytes_gb']:.3f}" for s in fa3_mono)
                + "; latency strictly increasing across all sequence lengths"
            ),
        },
        {
            "id": "INV-07",
            "name": "naive_sdpa_ooms_while_flash_and_ring_survive",
            "passed": (
                naive_32k_h100["memory_layout"]["oom"] is True
                and naive_32k_h100["verdict"]["code"] == "FAIL_HBM_OOM"
                and fa3_32k_h100["memory_layout"]["oom"] is False
                and ring_256k_h100["memory_layout"]["oom"] is False
            ),
            "detail": (
                f"H100 80GB: Naive SDPA 32k peaks at {naive_32k_h100['memory_layout']['total_hbm_gb']:.1f} GB (OOM) vs "
                f"FA3 32k {fa3_32k_h100['memory_layout']['total_hbm_gb']:.1f} GB and "
                f"Ring-8x 256k {ring_256k_h100['memory_layout']['total_hbm_gb']:.1f} GB/GPU (safe)"
            ),
        },
        {
            "id": "INV-08",
            "name": "arithmetic_intensity_and_mfu_jump_with_fusion",
            "passed": (
                ai_gain_fa3 > 100.0
                and h100_fa3_fp8["compute_io"]["mfu_pct"] > naive_16k["compute_io"]["mfu_pct"] * 4.0
                and h100_fa2_bf16["compute_io"]["mfu_pct"] > naive_16k["compute_io"]["mfu_pct"] * 4.0
                and naive_16k["compute_io"]["regime"] == "memory_bound"
                and h100_fa3_fp8["compute_io"]["regime"] == "compute_bound"
            ),
            "detail": (
                f"H100 16k: Naive AI={naive_16k['compute_io']['arithmetic_intensity']:.1f} FLOPs/B ({naive_16k['compute_io']['mfu_pct']:.1f}% MFU, memory_bound) -> "
                f"FA3 FP8 AI={h100_fa3_fp8['compute_io']['arithmetic_intensity']:.0f} FLOPs/B ({h100_fa3_fp8['compute_io']['mfu_pct']:.1f}% MFU, compute_bound)"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "engines_total": len(ENGINE_CATALOG),
        "gpus_total": len(GPU_CATALOG),
        "precisions_total": len(PRECISION_CATALOG),
        "presets_total": len(benchmarks),
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": default_sim,
        "benchmarks": benchmarks,
        "invariants": invariants,
    }
    signed = sign_receipt(body)

    if write_receipt:
        target = out_path if out_path is not None else RECEIPT_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(signed, indent=2) + "\n", encoding="utf-8")

    return signed


def load_or_run_receipt(path: Path | None = None) -> dict[str, Any]:
    """Load an existing verified receipt from disk or compute a fresh one."""
    target = path if path is not None else RECEIPT_PATH
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8"))
            if (
                isinstance(loaded, dict)
                and verify_receipt(loaded)
                and loaded.get("all_verified") is True
            ):
                return loaded
        except (OSError, json.JSONDecodeError):
            pass
    return run_kernel_fusion_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="GPU Kernel Fusion, FlashAttention-3 & PagedAttention Memory-Layout Lab CLI"
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Run all benchmarks & 8 invariants and write signed receipt JSON",
    )
    parser.add_argument(
        "--verify",
        nargs="?",
        const=str(RECEIPT_PATH),
        default=None,
        help="Verify SHA-256 signature and invariants of receipt JSON (defaults to experiments/results/kernel_fusion_receipt.json)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the default simulation (or receipt when paired with --write) as JSON to stdout",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print engines, GPUs, precisions, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --write",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_kernel_fusion_catalog(), indent=2))
        return 0

    if args.verify is not None:
        receipt_file = Path(args.verify)
        if not receipt_file.exists():
            print(f"ERROR: receipt file not found: {receipt_file}", file=sys.stderr)
            return 1
        try:
            data = json.loads(receipt_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: failed to read receipt JSON: {exc}", file=sys.stderr)
            return 1
        if not isinstance(data, dict) or not verify_receipt(data):
            print("ERROR: receipt SHA-256 signature verification failed", file=sys.stderr)
            return 1
        if data.get("all_verified") is not True:
            print("ERROR: receipt all_verified is not True", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            print(
                f"VERIFIED: {receipt_file} "
                f"(presets={data.get('presets_total')}, "
                f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
                f"signature={data['signature'][:16]}...)"
            )
        return 0

    if args.write:
        receipt = run_kernel_fusion_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        if args.json:
            print(json.dumps(receipt, indent=2))
        else:
            print(
                f"KERNEL FUSION LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
                f"{receipt['presets_total']} presets verified -> {target} "
                f"(signature={receipt['signature'][:16]}...)"
            )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_kernel_fusion(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
