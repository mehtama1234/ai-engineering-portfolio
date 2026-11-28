"""Extended roofline modeling: operator library, HBM/L2/SRAM hierarchy, SVG plotting, and benchmarks."""

from __future__ import annotations

import hashlib
import html
import json
import math
import time
from dataclasses import dataclass
from typing import Any, Sequence

from .core import (
    HARDWARE_PRESETS,
    HardwareSpec,
    KernelSpec,
    RooflineResult,
    _validate_positive,
    _validate_positive_int,
)


def _validate_non_negative(name: str, value: float) -> None:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    if math.isnan(value) or math.isinf(value) or value < 0:
        raise ValueError(f"{name} must be a finite non-negative number, got {value}")


@dataclass(frozen=True)
class MemoryTierSpec:
    """Specification for a single memory hierarchy tier (HBM, L2, or SRAM)."""

    name: str
    bandwidth_gbs: float
    capacity_mb: float

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        _validate_positive("bandwidth_gbs", self.bandwidth_gbs)
        _validate_positive("capacity_mb", self.capacity_mb)

    @property
    def capacity_bytes(self) -> float:
        """Tier capacity in bytes (decimal megabytes, 1e6 bytes)."""
        return self.capacity_mb * 1e6

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "bandwidth_gbs": round(self.bandwidth_gbs, 4),
            "capacity_mb": round(self.capacity_mb, 4),
        }


@dataclass(frozen=True)
class MemoryHierarchySpec:
    """Three-tier memory hierarchy (HBM, L2 cache, on-chip SRAM) paired with compute peak."""

    hardware: HardwareSpec
    hbm: MemoryTierSpec
    l2: MemoryTierSpec
    sram: MemoryTierSpec

    def __post_init__(self) -> None:
        if self.l2.bandwidth_gbs < self.hbm.bandwidth_gbs:
            raise ValueError("l2 bandwidth_gbs must be >= hbm bandwidth_gbs")
        if self.sram.bandwidth_gbs < self.l2.bandwidth_gbs:
            raise ValueError("sram bandwidth_gbs must be >= l2 bandwidth_gbs")

    @property
    def hbm_ridge_point(self) -> float:
        return self.hardware.peak_gflops / self.hbm.bandwidth_gbs

    @property
    def l2_ridge_point(self) -> float:
        return self.hardware.peak_gflops / self.l2.bandwidth_gbs

    @property
    def sram_ridge_point(self) -> float:
        return self.hardware.peak_gflops / self.sram.bandwidth_gbs

    def to_dict(self) -> dict[str, Any]:
        return {
            "hardware": self.hardware.to_dict(),
            "hbm": self.hbm.to_dict(),
            "l2": self.l2.to_dict(),
            "sram": self.sram.to_dict(),
            "ridge_points_flops_per_byte": {
                "hbm": round(self.hbm_ridge_point, 4),
                "l2": round(self.l2_ridge_point, 4),
                "sram": round(self.sram_ridge_point, 4),
            },
        }


HIERARCHY_PRESETS: dict[str, MemoryHierarchySpec] = {
    "h100_sxm_bf16": MemoryHierarchySpec(
        hardware=HARDWARE_PRESETS["h100_sxm_bf16"],
        hbm=MemoryTierSpec("hbm", bandwidth_gbs=3350.0, capacity_mb=80_000.0),
        l2=MemoryTierSpec("l2", bandwidth_gbs=6500.0, capacity_mb=50.0),
        sram=MemoryTierSpec("sram", bandwidth_gbs=19_000.0, capacity_mb=33.0),
    ),
    "a100_sxm_bf16": MemoryHierarchySpec(
        hardware=HARDWARE_PRESETS["a100_sxm_bf16"],
        hbm=MemoryTierSpec("hbm", bandwidth_gbs=2039.0, capacity_mb=80_000.0),
        l2=MemoryTierSpec("l2", bandwidth_gbs=4600.0, capacity_mb=40.0),
        sram=MemoryTierSpec("sram", bandwidth_gbs=12_000.0, capacity_mb=20.0),
    ),
    "mi300x_bf16": MemoryHierarchySpec(
        hardware=HARDWARE_PRESETS["mi300x_bf16"],
        hbm=MemoryTierSpec("hbm", bandwidth_gbs=5300.0, capacity_mb=192_000.0),
        l2=MemoryTierSpec("l2", bandwidth_gbs=9200.0, capacity_mb=256.0),
        sram=MemoryTierSpec("sram", bandwidth_gbs=22_000.0, capacity_mb=19.5),
    ),
    "tpu_v5p_bf16": MemoryHierarchySpec(
        hardware=HARDWARE_PRESETS["tpu_v5p_bf16"],
        hbm=MemoryTierSpec("hbm", bandwidth_gbs=2765.0, capacity_mb=95_000.0),
        l2=MemoryTierSpec("l2", bandwidth_gbs=5500.0, capacity_mb=128.0),
        sram=MemoryTierSpec("sram", bandwidth_gbs=15_000.0, capacity_mb=64.0),
    ),
    "l4_fp16": MemoryHierarchySpec(
        hardware=HARDWARE_PRESETS["l4_fp16"],
        hbm=MemoryTierSpec("hbm", bandwidth_gbs=300.0, capacity_mb=24_000.0),
        l2=MemoryTierSpec("l2", bandwidth_gbs=1200.0, capacity_mb=48.0),
        sram=MemoryTierSpec("sram", bandwidth_gbs=4800.0, capacity_mb=5.8),
    ),
}


def get_hierarchy_preset(preset_id: str) -> MemoryHierarchySpec:
    """Return a built-in three-tier MemoryHierarchySpec by preset identifier."""
    key = preset_id.strip().lower()
    if key not in HIERARCHY_PRESETS:
        available = ", ".join(sorted(HIERARCHY_PRESETS))
        raise KeyError(f"Unknown hierarchy preset '{preset_id}'. Available: {available}")
    return HIERARCHY_PRESETS[key]


@dataclass(frozen=True)
class HierarchyTraffic:
    """Bytes transferred across each level of the memory hierarchy."""

    hbm_bytes: float
    l2_bytes: float
    sram_bytes: float

    def __post_init__(self) -> None:
        _validate_non_negative("hbm_bytes", self.hbm_bytes)
        _validate_non_negative("l2_bytes", self.l2_bytes)
        _validate_non_negative("sram_bytes", self.sram_bytes)
        if self.hbm_bytes == 0.0 and self.l2_bytes == 0.0 and self.sram_bytes == 0.0:
            raise ValueError("At least one memory tier must transfer > 0 bytes")

    def to_dict(self) -> dict[str, float]:
        return {
            "hbm_bytes": self.hbm_bytes,
            "l2_bytes": self.l2_bytes,
            "sram_bytes": self.sram_bytes,
        }


@dataclass(frozen=True)
class OperatorProfile:
    """Detailed operator profile combining KernelSpec with hierarchical memory traffic."""

    op_type: str
    kernel: KernelSpec
    traffic: HierarchyTraffic
    working_set_bytes: float
    metadata: dict[str, Any]

    def __post_init__(self) -> None:
        if not self.op_type or not self.op_type.strip():
            raise ValueError("op_type must be a non-empty string")
        _validate_positive("working_set_bytes", self.working_set_bytes)

    def to_dict(self) -> dict[str, Any]:
        return {
            "op_type": self.op_type,
            "kernel": self.kernel.to_dict(),
            "traffic": self.traffic.to_dict(),
            "working_set_bytes": self.working_set_bytes,
            "metadata": dict(self.metadata),
        }


def flash_attention_operator(
    batch: int,
    heads: int,
    seq_len: int,
    head_dim: int,
    *,
    kv_heads: int | None = None,
    causal: bool = True,
    block_q: int = 128,
    block_kv: int = 64,
    dtype_bytes: int = 2,
    name: str | None = None,
    measured_time_ms: float | None = None,
) -> OperatorProfile:
    """Build a FlashAttention-2 style operator profile with GQA/MQA and SRAM tiling traffic."""
    _validate_positive_int("batch", batch)
    _validate_positive_int("heads", heads)
    _validate_positive_int("seq_len", seq_len)
    _validate_positive_int("head_dim", head_dim)
    _validate_positive_int("block_q", block_q)
    _validate_positive_int("block_kv", block_kv)
    _validate_positive_int("dtype_bytes", dtype_bytes)

    effective_kv_heads = heads if kv_heads is None else kv_heads
    _validate_positive_int("kv_heads", effective_kv_heads)
    if heads % effective_kv_heads != 0:
        raise ValueError(
            f"heads ({heads}) must be divisible by kv_heads ({effective_kv_heads})"
        )

    # Full attention is 4 * B * H * S^2 * D (QK^T + PV). Causal masking skips ~50% of tiles.
    causal_scale = 0.5 if causal and seq_len > 1 else 1.0
    flops = float(4 * batch * heads * seq_len * seq_len * head_dim) * causal_scale

    # HBM traffic: read Q, K, V and write O. K/V scale with kv_heads for GQA/MQA.
    q_o_bytes = 2.0 * batch * heads * seq_len * head_dim * dtype_bytes
    k_v_bytes = 2.0 * batch * effective_kv_heads * seq_len * head_dim * dtype_bytes
    hbm_bytes = q_o_bytes + k_v_bytes

    # Tiled K/V reuse in L2 across Q blocks (group_size = heads // kv_heads shares K/V).
    num_q_blocks = math.ceil(seq_len / block_q)
    num_kv_blocks = math.ceil(seq_len / block_kv)
    avg_kv_blocks_per_q = max(1.0, num_kv_blocks * causal_scale)
    l2_bytes = q_o_bytes + k_v_bytes * max(1.0, math.sqrt(num_q_blocks))

    # On-chip SRAM traffic: load Q tile once per Q-block, stream K/V tiles, read/write S/P tile.
    tile_q_bytes = min(seq_len, block_q) * head_dim * dtype_bytes
    tile_kv_bytes = min(seq_len, block_kv) * head_dim * dtype_bytes
    tile_score_bytes = min(seq_len, block_q) * min(seq_len, block_kv) * dtype_bytes
    sram_bytes = float(batch * heads * num_q_blocks) * (
        2.0 * tile_q_bytes + avg_kv_blocks_per_q * (2.0 * tile_kv_bytes + 2.0 * tile_score_bytes)
    )

    working_set_bytes = float(tile_q_bytes + 2 * tile_kv_bytes + tile_score_bytes)
    default_name = (
        f"flash_attn_b{batch}_h{heads}_kv{effective_kv_heads}_s{seq_len}_d{head_dim}"
        + ("_causal" if causal else "")
    )
    kernel = KernelSpec(
        name=name or default_name,
        flops=flops,
        bytes_moved=hbm_bytes,
        measured_time_ms=measured_time_ms,
        dtype_bytes=dtype_bytes,
    )
    return OperatorProfile(
        op_type="flash_attention",
        kernel=kernel,
        traffic=HierarchyTraffic(
            hbm_bytes=hbm_bytes,
            l2_bytes=l2_bytes,
            sram_bytes=sram_bytes,
        ),
        working_set_bytes=working_set_bytes,
        metadata={
            "batch": batch,
            "heads": heads,
            "kv_heads": effective_kv_heads,
            "seq_len": seq_len,
            "head_dim": head_dim,
            "causal": causal,
            "block_q": block_q,
            "block_kv": block_kv,
        },
    )


def gemm_operator(
    m: int,
    n: int,
    k: int,
    *,
    batch: int = 1,
    tile_m: int = 128,
    tile_n: int = 128,
    tile_k: int = 64,
    dtype_bytes: int = 2,
    split_k: int = 1,
    name: str | None = None,
    measured_time_ms: float | None = None,
) -> OperatorProfile:
    """Build a tiled dense/batched GEMM operator profile C[B,M,N] = A[B,M,K] @ B[B,K,N]."""
    _validate_positive_int("m", m)
    _validate_positive_int("n", n)
    _validate_positive_int("k", k)
    _validate_positive_int("batch", batch)
    _validate_positive_int("tile_m", tile_m)
    _validate_positive_int("tile_n", tile_n)
    _validate_positive_int("tile_k", tile_k)
    _validate_positive_int("dtype_bytes", dtype_bytes)
    _validate_positive_int("split_k", split_k)

    flops = float(2 * batch * m * n * k)
    # Split-K adds partial output writes + reduction reads of C[B, M, N].
    split_k_extra = (2 * (split_k - 1) * m * n) if split_k > 1 else 0
    hbm_bytes = float(batch * (m * k + k * n + m * n + split_k_extra) * dtype_bytes)

    tiles_m = math.ceil(m / tile_m)
    tiles_n = math.ceil(n / tile_n)
    tiles_k = math.ceil(k / tile_k)

    # L2 traffic captures wave-level reuse of A and B tiles across CTAs.
    l2_reuse_m = max(1.0, math.sqrt(tiles_n))
    l2_reuse_n = max(1.0, math.sqrt(tiles_m))
    l2_bytes = float(batch) * (
        (m * k * l2_reuse_m + k * n * l2_reuse_n + m * n * split_k) * dtype_bytes
    )

    # SRAM traffic: each CTA loads (tile_m x tile_k) + (tile_k x tile_n) per K-step.
    eff_tm = min(m, tile_m)
    eff_tn = min(n, tile_n)
    eff_tk = min(k, tile_k)
    sram_bytes = float(batch * tiles_m * tiles_n) * (
        float(tiles_k) * (eff_tm * eff_tk + eff_tk * eff_tn) + eff_tm * eff_tn
    ) * dtype_bytes

    working_set_bytes = float((eff_tm * eff_tk + eff_tk * eff_tn + eff_tm * eff_tn) * dtype_bytes)
    default_name = f"gemm_b{batch}_{m}x{n}x{k}" if batch > 1 else f"gemm_{m}x{n}x{k}"
    kernel = KernelSpec(
        name=name or default_name,
        flops=flops,
        bytes_moved=hbm_bytes,
        measured_time_ms=measured_time_ms,
        dtype_bytes=dtype_bytes,
    )
    return OperatorProfile(
        op_type="gemm",
        kernel=kernel,
        traffic=HierarchyTraffic(
            hbm_bytes=hbm_bytes,
            l2_bytes=l2_bytes,
            sram_bytes=sram_bytes,
        ),
        working_set_bytes=working_set_bytes,
        metadata={
            "batch": batch,
            "m": m,
            "n": n,
            "k": k,
            "tile_m": tile_m,
            "tile_n": tile_n,
            "tile_k": tile_k,
            "split_k": split_k,
        },
    )


def moe_operator(
    tokens: int,
    hidden_dim: int,
    ffn_dim: int,
    num_experts: int,
    top_k: int,
    *,
    gated: bool = True,
    dtype_bytes: int = 2,
    capacity_factor: float = 1.0,
    ep_size: int = 1,
    name: str | None = None,
    measured_time_ms: float | None = None,
) -> OperatorProfile:
    """Build a Mixture-of-Experts (MoE) FFN layer profile with expected active-expert loading."""
    _validate_positive_int("tokens", tokens)
    _validate_positive_int("hidden_dim", hidden_dim)
    _validate_positive_int("ffn_dim", ffn_dim)
    _validate_positive_int("num_experts", num_experts)
    _validate_positive_int("top_k", top_k)
    _validate_positive_int("dtype_bytes", dtype_bytes)
    _validate_positive_int("ep_size", ep_size)
    _validate_positive("capacity_factor", capacity_factor)
    if top_k > num_experts:
        raise ValueError(f"top_k ({top_k}) cannot exceed num_experts ({num_experts})")
    if capacity_factor < 1.0:
        raise ValueError(f"capacity_factor must be >= 1.0, got {capacity_factor}")

    # SwiGLU/GeGLU has 3 matrices (up, gate, down); standard FFN has 2 (up, down).
    num_projections = 3 if gated else 2
    router_flops = float(2 * tokens * hidden_dim * num_experts)
    expert_flops = float(2 * num_projections * tokens * top_k * hidden_dim * ffn_dim)
    flops = router_flops + expert_flops

    # Expected unique active experts under uniform routing: E * (1 - (1 - k/E)^T).
    if top_k == num_experts:
        active_experts = float(num_experts)
    else:
        prob_inactive = (1.0 - (top_k / num_experts)) ** tokens
        active_experts = max(float(top_k), min(float(num_experts), num_experts * (1.0 - prob_inactive)))

    # Expert weight bytes loaded from HBM (only active experts need to be fetched).
    weights_per_expert_bytes = float(num_projections * hidden_dim * ffn_dim * dtype_bytes)
    router_weight_bytes = float(hidden_dim * num_experts * dtype_bytes)
    active_weight_bytes = active_experts * weights_per_expert_bytes + router_weight_bytes

    # Token activation traffic (input read, hidden intermediate, output write) scaled by capacity_factor.
    activation_bytes = float(
        tokens * top_k * (2 * hidden_dim + num_projections * ffn_dim) * dtype_bytes
    ) * capacity_factor

    # Expert-parallel dispatch/combine adds extra HBM staging traffic when ep_size > 1.
    ep_staging_bytes = (
        float(2 * tokens * top_k * hidden_dim * dtype_bytes) * ((ep_size - 1) / ep_size)
        if ep_size > 1
        else 0.0
    )

    hbm_bytes = active_weight_bytes + activation_bytes + ep_staging_bytes

    # L2 and SRAM traffic scale with per-expert grouped GEMM tiling.
    tokens_per_expert = max(1.0, (tokens * top_k) / active_experts)
    l2_reuse = max(1.0, math.sqrt(tokens_per_expert / 64.0))
    l2_bytes = active_weight_bytes * l2_reuse + activation_bytes * 1.5
    sram_bytes = active_weight_bytes * max(1.0, tokens_per_expert / 32.0) + activation_bytes * 2.0

    working_set_bytes = float(
        min(active_weight_bytes, weights_per_expert_bytes)
        + tokens * hidden_dim * dtype_bytes
    )
    default_name = f"moe_t{tokens}_h{hidden_dim}_f{ffn_dim}_e{num_experts}_k{top_k}"
    kernel = KernelSpec(
        name=name or default_name,
        flops=flops,
        bytes_moved=hbm_bytes,
        measured_time_ms=measured_time_ms,
        dtype_bytes=dtype_bytes,
    )
    return OperatorProfile(
        op_type="moe",
        kernel=kernel,
        traffic=HierarchyTraffic(
            hbm_bytes=hbm_bytes,
            l2_bytes=l2_bytes,
            sram_bytes=sram_bytes,
        ),
        working_set_bytes=working_set_bytes,
        metadata={
            "tokens": tokens,
            "hidden_dim": hidden_dim,
            "ffn_dim": ffn_dim,
            "num_experts": num_experts,
            "top_k": top_k,
            "expected_active_experts": round(active_experts, 3),
            "gated": gated,
            "capacity_factor": capacity_factor,
            "ep_size": ep_size,
        },
    )


@dataclass(frozen=True)
class TierAnalysis:
    """Roofline ceiling and transfer time for a single memory tier."""

    tier: str
    bytes_moved: float
    arithmetic_intensity: float
    ridge_point: float
    ceiling_tflops: float
    time_ms: float
    bandwidth_gbs: float
    capacity_mb: float
    working_set_fits: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "tier": self.tier,
            "bytes_moved": self.bytes_moved,
            "arithmetic_intensity": round(self.arithmetic_intensity, 4),
            "ridge_point": round(self.ridge_point, 4),
            "ceiling_tflops": round(self.ceiling_tflops, 4),
            "time_ms": round(self.time_ms, 6),
            "bandwidth_gbs": round(self.bandwidth_gbs, 4),
            "capacity_mb": round(self.capacity_mb, 4),
            "working_set_fits": self.working_set_fits,
        }


@dataclass(frozen=True)
class HierarchyRooflineResult:
    """Multi-tier (HBM / L2 / SRAM + compute) roofline evaluation result."""

    hardware_name: str
    kernel_name: str
    flops: float
    compute_time_ms: float
    tiers: tuple[TierAnalysis, ...]
    bottleneck: str
    attainable_tflops: float
    ideal_time_ms: float
    hbm_arithmetic_intensity: float
    achieved_tflops: float | None = None
    roofline_utilization: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "hardware_name": self.hardware_name,
            "kernel_name": self.kernel_name,
            "flops": self.flops,
            "compute_time_ms": round(self.compute_time_ms, 6),
            "hbm_arithmetic_intensity": round(self.hbm_arithmetic_intensity, 4),
            "bottleneck": self.bottleneck,
            "attainable_tflops": round(self.attainable_tflops, 4),
            "ideal_time_ms": round(self.ideal_time_ms, 6),
            "achieved_tflops": (
                round(self.achieved_tflops, 4)
                if self.achieved_tflops is not None
                else None
            ),
            "roofline_utilization": (
                round(self.roofline_utilization, 4)
                if self.roofline_utilization is not None
                else None
            ),
            "tiers": [t.to_dict() for t in self.tiers],
        }


def analyze_memory_hierarchy(
    hierarchy: MemoryHierarchySpec,
    kernel_or_profile: KernelSpec | OperatorProfile,
    *,
    traffic: HierarchyTraffic | None = None,
    working_set_bytes: float | None = None,
) -> HierarchyRooflineResult:
    """Evaluate a kernel or OperatorProfile across HBM, L2, SRAM, and compute ceilings."""
    if isinstance(kernel_or_profile, OperatorProfile):
        kernel = kernel_or_profile.kernel
        eff_traffic = traffic or kernel_or_profile.traffic
        eff_ws = (
            working_set_bytes
            if working_set_bytes is not None
            else kernel_or_profile.working_set_bytes
        )
    else:
        kernel = kernel_or_profile
        eff_ws = working_set_bytes if working_set_bytes is not None else kernel.bytes_moved
        if traffic is not None:
            eff_traffic = traffic
        else:
            # Estimate hierarchical traffic when only off-chip bytes are provided.
            if eff_ws <= hierarchy.sram.capacity_bytes:
                eff_traffic = HierarchyTraffic(
                    hbm_bytes=kernel.bytes_moved * 0.25,
                    l2_bytes=kernel.bytes_moved * 0.5,
                    sram_bytes=kernel.bytes_moved,
                )
            elif eff_ws <= hierarchy.l2.capacity_bytes:
                eff_traffic = HierarchyTraffic(
                    hbm_bytes=kernel.bytes_moved * 0.6,
                    l2_bytes=kernel.bytes_moved,
                    sram_bytes=kernel.bytes_moved * 1.25,
                )
            else:
                eff_traffic = HierarchyTraffic(
                    hbm_bytes=kernel.bytes_moved,
                    l2_bytes=kernel.bytes_moved * 1.25,
                    sram_bytes=kernel.bytes_moved * 1.5,
                )

    _validate_positive("working_set_bytes", eff_ws)

    hw = hierarchy.hardware
    compute_time_ms = (kernel.flops / (hw.peak_tflops * 1e12)) * 1000.0

    tier_pairs = (
        (hierarchy.hbm, eff_traffic.hbm_bytes, hierarchy.hbm_ridge_point),
        (hierarchy.l2, eff_traffic.l2_bytes, hierarchy.l2_ridge_point),
        (hierarchy.sram, eff_traffic.sram_bytes, hierarchy.sram_ridge_point),
    )

    tier_analyses: list[TierAnalysis] = []
    for tier_spec, tier_bytes, ridge in tier_pairs:
        if tier_bytes > 0.0:
            ai = kernel.flops / tier_bytes
            ceiling = min(hw.peak_tflops, (ai * tier_spec.bandwidth_gbs) / 1000.0)
            t_ms = (tier_bytes / (tier_spec.bandwidth_gbs * 1e9)) * 1000.0
        else:
            ai = float("inf")
            ceiling = hw.peak_tflops
            t_ms = 0.0
        tier_analyses.append(
            TierAnalysis(
                tier=tier_spec.name,
                bytes_moved=tier_bytes,
                arithmetic_intensity=ai if math.isfinite(ai) else 0.0,
                ridge_point=ridge,
                ceiling_tflops=ceiling,
                time_ms=t_ms,
                bandwidth_gbs=tier_spec.bandwidth_gbs,
                capacity_mb=tier_spec.capacity_mb,
                working_set_fits=eff_ws <= tier_spec.capacity_bytes,
            )
        )

    candidates: list[tuple[str, float]] = [("compute", compute_time_ms)]
    candidates.extend((t.tier, t.time_ms) for t in tier_analyses)
    bottleneck, ideal_time_ms = max(candidates, key=lambda item: item[1])
    attainable_tflops = (kernel.flops / (ideal_time_ms / 1000.0)) / 1e12

    hbm_ai = (
        kernel.flops / eff_traffic.hbm_bytes
        if eff_traffic.hbm_bytes > 0.0
        else kernel.arithmetic_intensity
    )

    achieved_tflops: float | None = None
    roofline_util: float | None = None
    if kernel.measured_time_ms is not None:
        achieved_tflops = (kernel.flops / (kernel.measured_time_ms / 1000.0)) / 1e12
        roofline_util = achieved_tflops / attainable_tflops

    return HierarchyRooflineResult(
        hardware_name=hw.name,
        kernel_name=kernel.name,
        flops=kernel.flops,
        compute_time_ms=compute_time_ms,
        tiers=tuple(tier_analyses),
        bottleneck=bottleneck,
        attainable_tflops=attainable_tflops,
        ideal_time_ms=ideal_time_ms,
        hbm_arithmetic_intensity=hbm_ai,
        achieved_tflops=achieved_tflops,
        roofline_utilization=roofline_util,
    )


def build_operator_suite() -> list[OperatorProfile]:
    """Return a deterministic suite of FlashAttention, GEMM, and MoE operators."""
    return [
        gemm_operator(m=16, n=4096, k=4096, name="gemm_decode_b16"),
        gemm_operator(m=2048, n=4096, k=4096, name="gemm_prefill_2k"),
        gemm_operator(m=4096, n=14336, k=4096, name="gemm_mlp_up_4k"),
        flash_attention_operator(
            batch=4, heads=32, kv_heads=8, seq_len=2048, head_dim=128, causal=True, name="flash_attn_gqa_2k"
        ),
        flash_attention_operator(
            batch=2, heads=32, kv_heads=8, seq_len=8192, head_dim=128, causal=True, name="flash_attn_gqa_8k"
        ),
        moe_operator(
            tokens=16, hidden_dim=4096, ffn_dim=14336, num_experts=8, top_k=2, name="moe_decode_8x2_t16"
        ),
        moe_operator(
            tokens=2048, hidden_dim=4096, ffn_dim=14336, num_experts=8, top_k=2, ep_size=4, name="moe_prefill_8x2_ep4"
        ),
    ]


_BOTTLENECK_COLORS: dict[str, str] = {
    "compute": "#2563eb",
    "hbm": "#dc2626",
    "memory": "#dc2626",
    "l2": "#d97706",
    "sram": "#7c3aed",
    "balanced": "#059669",
}


def render_roofline_svg(
    hierarchy: MemoryHierarchySpec,
    results: Sequence[HierarchyRooflineResult | RooflineResult] | None = None,
    *,
    width: int = 860,
    height: int = 520,
    title: str | None = None,
) -> str:
    """Render a self-contained log-log multi-tier roofline SVG plot."""
    _validate_positive_int("width", width)
    _validate_positive_int("height", height)
    if width < 320 or height < 240:
        raise ValueError("SVG dimensions must be at least 320x240")

    margin_left = 76
    margin_right = 36
    margin_top = 56
    margin_bottom = 64
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom

    # Extract plotted points: (name, ai, y_tflops, bottleneck)
    points: list[tuple[str, float, float, str]] = []
    if results:
        for res in results:
            if isinstance(res, HierarchyRooflineResult):
                y_val = res.achieved_tflops if res.achieved_tflops is not None else res.attainable_tflops
                points.append((res.kernel_name, res.hbm_arithmetic_intensity, y_val, res.bottleneck))
            else:
                y_val = res.achieved_tflops if res.achieved_tflops is not None else res.attainable_tflops
                points.append((res.kernel_name, res.arithmetic_intensity, y_val, res.bound))

    peak = hierarchy.hardware.peak_tflops
    hbm_ridge = hierarchy.hbm_ridge_point
    sram_ridge = hierarchy.sram_ridge_point

    x_candidates = [0.25, sram_ridge * 0.25, hbm_ridge * 8.0]
    y_candidates = [0.1, peak * 1.6]
    for _, ai, perf, _ in points:
        if ai > 0:
            x_candidates.append(ai)
        if perf > 0:
            y_candidates.append(perf)

    x_min_exp = math.floor(math.log10(max(1e-3, min(x_candidates) * 0.5)))
    x_max_exp = math.ceil(math.log10(max(x_candidates) * 2.0))
    if x_max_exp <= x_min_exp:
        x_max_exp = x_min_exp + 2

    y_min_exp = math.floor(math.log10(max(1e-3, min(y_candidates) * 0.5)))
    y_max_exp = math.ceil(math.log10(max(y_candidates) * 1.5))
    if y_max_exp <= y_min_exp:
        y_max_exp = y_min_exp + 2

    def map_x(val: float) -> float:
        lv = math.log10(max(10.0**x_min_exp, val))
        frac = (lv - x_min_exp) / (x_max_exp - x_min_exp)
        return margin_left + frac * plot_w

    def map_y(val: float) -> float:
        lv = math.log10(max(10.0**y_min_exp, val))
        frac = (lv - y_min_exp) / (y_max_exp - y_min_exp)
        return margin_top + (1.0 - frac) * plot_h

    def tier_polyline(bw_gbs: float) -> str:
        ridge = hierarchy.hardware.peak_gflops / bw_gbs
        x_lo = 10.0**x_min_exp
        x_hi = 10.0**x_max_exp
        coords: list[tuple[float, float]] = []
        y_lo = min(peak, (x_lo * bw_gbs) / 1000.0)
        coords.append((map_x(x_lo), map_y(y_lo)))
        if x_lo < ridge < x_hi:
            coords.append((map_x(ridge), map_y(peak)))
        y_hi = min(peak, (x_hi * bw_gbs) / 1000.0)
        coords.append((map_x(x_hi), map_y(y_hi)))
        return " ".join(f"{x:.2f},{y:.2f}" for x, y in coords)

    plot_title = html.escape(title or f"Multi-Tier Roofline: {hierarchy.hardware.name}")
    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{width / 2:.1f}" y="30" text-anchor="middle" font-family="monospace" font-size="16" font-weight="bold" fill="#0f172a">{plot_title}</text>',
        f'<rect x="{margin_left}" y="{margin_top}" width="{plot_w}" height="{plot_h}" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>',
    ]

    # Grid lines and axis ticks
    for exp in range(x_min_exp, x_max_exp + 1):
        val = 10.0**exp
        px = map_x(val)
        lines.append(
            f'<line x1="{px:.2f}" y1="{margin_top}" x2="{px:.2f}" y2="{margin_top + plot_h}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        label = f"{val:g}"
        lines.append(
            f'<text x="{px:.2f}" y="{margin_top + plot_h + 18}" text-anchor="middle" font-family="monospace" font-size="11" fill="#475569">{label}</text>'
        )

    for exp in range(y_min_exp, y_max_exp + 1):
        val = 10.0**exp
        py = map_y(val)
        lines.append(
            f'<line x1="{margin_left}" y1="{py:.2f}" x2="{margin_left + plot_w}" y2="{py:.2f}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        label = f"{val:g}"
        lines.append(
            f'<text x="{margin_left - 8}" y="{py + 4:.2f}" text-anchor="end" font-family="monospace" font-size="11" fill="#475569">{label}</text>'
        )

    # Roofline curves: SRAM, L2, HBM
    lines.append(
        f'<polyline fill="none" stroke="#7c3aed" stroke-width="2" stroke-dasharray="3,4" points="{tier_polyline(hierarchy.sram.bandwidth_gbs)}"/>'
    )
    lines.append(
        f'<polyline fill="none" stroke="#d97706" stroke-width="2" stroke-dasharray="7,4" points="{tier_polyline(hierarchy.l2.bandwidth_gbs)}"/>'
    )
    lines.append(
        f'<polyline fill="none" stroke="#dc2626" stroke-width="2.5" points="{tier_polyline(hierarchy.hbm.bandwidth_gbs)}"/>'
    )

    # HBM ridge marker
    rx = map_x(hbm_ridge)
    ry = map_y(peak)
    lines.append(
        f'<line x1="{rx:.2f}" y1="{ry:.2f}" x2="{rx:.2f}" y2="{margin_top + plot_h}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="4,4"/>'
    )
    lines.append(
        f'<text x="{rx + 4:.2f}" y="{margin_top + 14}" font-family="monospace" font-size="10" fill="#475569">HBM ridge {hbm_ridge:.1f} F/B</text>'
    )

    # Plotted kernels
    for idx, (kname, ai, perf, bottleneck) in enumerate(points):
        px = map_x(ai)
        py = map_y(perf)
        color = _BOTTLENECK_COLORS.get(bottleneck, "#0f172a")
        safe_name = html.escape(kname)
        dy = -10 if idx % 2 == 0 else 15
        lines.append(
            f'<circle cx="{px:.2f}" cy="{py:.2f}" r="5" fill="{color}" stroke="#ffffff" stroke-width="1.5"/>'
        )
        lines.append(
            f'<text x="{px + 7:.2f}" y="{py + dy:.2f}" font-family="monospace" font-size="10" fill="#0f172a">{safe_name}</text>'
        )

    # Axis labels
    lines.append(
        f'<text x="{margin_left + plot_w / 2:.1f}" y="{height - 16}" text-anchor="middle" font-family="monospace" font-size="12" fill="#0f172a">Arithmetic Intensity (FLOPs / Byte)</text>'
    )
    lines.append(
        f'<text x="20" y="{margin_top + plot_h / 2:.1f}" text-anchor="middle" font-family="monospace" font-size="12" fill="#0f172a" transform="rotate(-90 20 {margin_top + plot_h / 2:.1f})">Performance (TFLOP/s)</text>'
    )

    # Legend
    lx = margin_left + 12
    ly = margin_top + 18
    lines.append(
        f'<text x="{lx}" y="{ly}" font-family="monospace" font-size="10" fill="#dc2626">&#8212; HBM {hierarchy.hbm.bandwidth_gbs:.0f} GB/s</text>'
    )
    lines.append(
        f'<text x="{lx}" y="{ly + 14}" font-family="monospace" font-size="10" fill="#d97706">-- L2 {hierarchy.l2.bandwidth_gbs:.0f} GB/s</text>'
    )
    lines.append(
        f'<text x="{lx}" y="{ly + 28}" font-family="monospace" font-size="10" fill="#7c3aed">.. SRAM {hierarchy.sram.bandwidth_gbs:.0f} GB/s</text>'
    )

    lines.append("</svg>")
    return "\n".join(lines)


def run_benchmark(preset: str = "h100_sxm_bf16", iterations: int = 40) -> dict[str, Any]:
    """Run a deterministic scale/stress roofline benchmark and return a JSON receipt."""
    _validate_positive_int("iterations", iterations)
    hierarchy = get_hierarchy_preset(preset)
    suite = build_operator_suite()

    start = time.perf_counter()
    last_results: list[HierarchyRooflineResult] = []
    bottleneck_counts: dict[str, int] = {"compute": 0, "hbm": 0, "l2": 0, "sram": 0}
    total_analyses = 0

    for _ in range(iterations):
        batch_results = [analyze_memory_hierarchy(hierarchy, op) for op in suite]
        for res in batch_results:
            bottleneck_counts[res.bottleneck] = bottleneck_counts.get(res.bottleneck, 0) + 1
            total_analyses += 1
        last_results = batch_results

    svg = render_roofline_svg(hierarchy, last_results)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    analyses_per_sec = total_analyses / max(1e-9, elapsed_ms / 1000.0)

    sample_results = [
        {
            "kernel_name": r.kernel_name,
            "bottleneck": r.bottleneck,
            "hbm_arithmetic_intensity": round(r.hbm_arithmetic_intensity, 4),
            "attainable_tflops": round(r.attainable_tflops, 4),
            "ideal_time_ms": round(r.ideal_time_ms, 6),
        }
        for r in last_results
    ]
    digest_payload = json.dumps(
        {"preset": preset, "sample_results": sample_results, "svg_bytes": len(svg.encode("utf-8"))},
        sort_keys=True,
    )
    digest = hashlib.sha256(digest_payload.encode("utf-8")).hexdigest()[:16]

    return {
        "benchmark": "accel-roofline-calc-hierarchy-suite",
        "preset": preset,
        "hardware": hierarchy.hardware.name,
        "iterations": iterations,
        "operators_per_iteration": len(suite),
        "total_analyses": total_analyses,
        "elapsed_ms": round(elapsed_ms, 3),
        "analyses_per_sec": round(analyses_per_sec, 1),
        "bottleneck_counts": bottleneck_counts,
        "svg_bytes": len(svg.encode("utf-8")),
        "svg_valid": svg.startswith("<svg ") and svg.rstrip().endswith("</svg>"),
        "deterministic_digest": digest,
        "sample_results": sample_results,
    }
