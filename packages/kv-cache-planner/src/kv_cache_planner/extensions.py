"""Production extensions: PagedAttention fragmentation, hardware presets, TP/PP sharding planner, and benchmark."""

from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass
from typing import Any, Sequence

from kv_cache_planner.core import (
    BYTES_PER_GIB,
    MODEL_PRESETS,
    PRECISION_BYTES,
    ModelAttentionConfig,
    WorkloadConfig,
    _effective_bytes_per_element,
    _kv_heads_on_rank,
    compute_kv_footprint,
    get_preset,
    max_batch_size_for_budget,
)

# Reference parameter counts (in billions) for built-in model presets used in weight VRAM estimation.
MODEL_PARAM_ESTIMATES_B: dict[str, float] = {
    "llama3-8b": 8.03,
    "llama3-70b": 70.55,
    "mistral-7b": 7.24,
    "qwen2.5-72b": 72.71,
    "gemma2-27b": 27.23,
    "falcon-40b-mqa": 40.0,
    "deepseek-v3-mla": 671.0,
}


@dataclass(frozen=True)
class HardwarePreset:
    """Datacenter GPU hardware profile for KV-cache and sharding capacity planning."""

    name: str
    architecture: str
    vram_gib: float
    hbm_bandwidth_gbps: float
    nvlink_bandwidth_gbps: float
    fp8_tflops: float
    bf16_tflops: float
    max_gpus_per_node: int = 8
    default_kv_utilization: float = 0.85

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("hardware name must be non-empty")
        if self.vram_gib <= 0:
            raise ValueError("vram_gib must be positive")
        if self.hbm_bandwidth_gbps <= 0:
            raise ValueError("hbm_bandwidth_gbps must be positive")
        if self.nvlink_bandwidth_gbps <= 0:
            raise ValueError("nvlink_bandwidth_gbps must be positive")
        if self.fp8_tflops <= 0 or self.bf16_tflops <= 0:
            raise ValueError("compute tflops must be positive")
        if self.max_gpus_per_node <= 0:
            raise ValueError("max_gpus_per_node must be positive")
        if not (0.0 < self.default_kv_utilization <= 1.0):
            raise ValueError("default_kv_utilization must be in (0, 1]")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


HARDWARE_PRESETS: dict[str, HardwarePreset] = {
    "h100-sxm": HardwarePreset(
        name="h100-sxm",
        architecture="Hopper",
        vram_gib=80.0,
        hbm_bandwidth_gbps=3350.0,
        nvlink_bandwidth_gbps=900.0,
        fp8_tflops=1979.0,
        bf16_tflops=989.0,
        max_gpus_per_node=8,
        default_kv_utilization=0.85,
    ),
    "h100-nvl": HardwarePreset(
        name="h100-nvl",
        architecture="Hopper",
        vram_gib=94.0,
        hbm_bandwidth_gbps=3900.0,
        nvlink_bandwidth_gbps=600.0,
        fp8_tflops=1671.0,
        bf16_tflops=835.0,
        max_gpus_per_node=8,
        default_kv_utilization=0.85,
    ),
    "h200-sxm": HardwarePreset(
        name="h200-sxm",
        architecture="Hopper",
        vram_gib=141.0,
        hbm_bandwidth_gbps=4800.0,
        nvlink_bandwidth_gbps=900.0,
        fp8_tflops=1979.0,
        bf16_tflops=989.0,
        max_gpus_per_node=8,
        default_kv_utilization=0.88,
    ),
    "b200-sxm": HardwarePreset(
        name="b200-sxm",
        architecture="Blackwell",
        vram_gib=192.0,
        hbm_bandwidth_gbps=8000.0,
        nvlink_bandwidth_gbps=1800.0,
        fp8_tflops=4500.0,
        bf16_tflops=2250.0,
        max_gpus_per_node=8,
        default_kv_utilization=0.90,
    ),
}

_HARDWARE_ALIASES: dict[str, str] = {
    "h100": "h100-sxm",
    "h200": "h200-sxm",
    "b200": "b200-sxm",
}


def get_hardware_preset(name: str) -> HardwarePreset:
    """Retrieve a built-in GPU hardware preset by name or short alias (h100, h200, b200)."""
    key = name.strip().lower()
    canonical = _HARDWARE_ALIASES.get(key, key)
    if canonical not in HARDWARE_PRESETS:
        available = ", ".join(sorted(HARDWARE_PRESETS))
        raise KeyError(f"unknown hardware preset '{name}'; available: {available}")
    return HARDWARE_PRESETS[canonical]


@dataclass(frozen=True)
class PagedAttentionConfig:
    """Configuration for PagedAttention block pool and fragmentation modeling."""

    block_size: int = 16
    num_gpu_blocks: int | None = None
    block_table_entry_bytes: int = 4
    watermark_fraction: float = 0.01
    enable_prefix_caching: bool = True
    copy_on_write_overhead_blocks: int = 0

    def __post_init__(self) -> None:
        if self.block_size <= 0:
            raise ValueError("block_size must be positive")
        if self.num_gpu_blocks is not None and self.num_gpu_blocks <= 0:
            raise ValueError("num_gpu_blocks must be positive when provided")
        if self.block_table_entry_bytes < 0:
            raise ValueError("block_table_entry_bytes must be non-negative")
        if not (0.0 <= self.watermark_fraction < 1.0):
            raise ValueError("watermark_fraction must be in [0.0, 1.0)")
        if self.copy_on_write_overhead_blocks < 0:
            raise ValueError("copy_on_write_overhead_blocks must be non-negative")


@dataclass(frozen=True)
class PagedFragmentationReport:
    """Exact PagedAttention block allocation and fragmentation breakdown for heterogeneous batches."""

    model_name: str
    precision: str
    block_size: int
    tensor_parallel: int
    pipeline_parallel: int
    layers_on_rank: int
    num_sequences: int
    total_logical_tokens: int
    shared_prefix_tokens: int
    prefix_blocks_shared: int
    unique_blocks_allocated: int
    cow_overhead_blocks: int
    total_blocks_allocated: int
    bytes_per_block_per_rank: int
    logical_kv_bytes_per_rank: int
    allocated_kv_bytes_per_rank: int
    internal_fragmentation_bytes_per_rank: int
    internal_fragmentation_pct: float
    block_table_metadata_bytes_per_rank: int
    total_kv_and_metadata_bytes_per_rank: int
    per_sequence_waste_tokens_avg: float
    per_sequence_waste_tokens_max: int
    theoretical_expected_waste_tokens_per_seq: float
    prefix_cache_savings_bytes_per_rank: int
    pool_capacity_blocks: int | None
    watermark_reserved_blocks: int
    usable_pool_blocks: int | None
    pool_utilization_pct: float | None
    fits_block_pool: bool | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _distribute_layers_across_pp(num_layers: int, pipeline_parallel: int) -> list[int]:
    """Distribute transformer layers across pipeline stages as evenly as possible."""
    if pipeline_parallel <= 0:
        raise ValueError("pipeline_parallel must be positive")
    if pipeline_parallel > num_layers:
        raise ValueError(
            f"pipeline_parallel ({pipeline_parallel}) cannot exceed num_layers ({num_layers})"
        )
    base, rem = divmod(num_layers, pipeline_parallel)
    return [base + (1 if stage < rem else 0) for stage in range(pipeline_parallel)]


def _stage_sliding_and_full_layers(
    model: ModelAttentionConfig,
    pipeline_parallel: int,
) -> tuple[int, int]:
    """Return (max_full_layers, max_sliding_layers) on the bottleneck PP stage."""
    stage_totals = _distribute_layers_across_pp(model.num_layers, pipeline_parallel)
    if model.effective_sliding_layers == 0:
        return stage_totals[0], 0
    if model.full_attention_layers == 0:
        return 0, stage_totals[0]

    # Distribute full and sliding layers interleaved across stages (matches Gemma-2 alternating layout)
    full_per_stage = [0] * pipeline_parallel
    slide_per_stage = [0] * pipeline_parallel
    rem_full = model.full_attention_layers
    rem_slide = model.effective_sliding_layers

    # Round-robin assign full and sliding layers within each stage's capacity
    stage_idx = 0
    while rem_full > 0:
        if full_per_stage[stage_idx] + slide_per_stage[stage_idx] < stage_totals[stage_idx]:
            full_per_stage[stage_idx] += 1
            rem_full -= 1
        stage_idx = (stage_idx + 1) % pipeline_parallel

    stage_idx = 0
    while rem_slide > 0:
        if full_per_stage[stage_idx] + slide_per_stage[stage_idx] < stage_totals[stage_idx]:
            slide_per_stage[stage_idx] += 1
            rem_slide -= 1
        stage_idx = (stage_idx + 1) % pipeline_parallel

    # Worst-case stage by full-layer weight (full layers hold >= sliding layer tokens)
    worst_stage = max(
        range(pipeline_parallel),
        key=lambda idx: (full_per_stage[idx], slide_per_stage[idx]),
    )
    return full_per_stage[worst_stage], slide_per_stage[worst_stage]


def analyze_paged_fragmentation(
    model: ModelAttentionConfig,
    sequence_lengths: Sequence[int],
    precision: str = "bf16",
    tensor_parallel: int = 1,
    pipeline_parallel: int = 1,
    paged_config: PagedAttentionConfig | None = None,
    shared_prefix_tokens: int = 0,
    quant_group_size: int | None = None,
    scale_bytes: float = 2.0,
    vram_budget_gib: float | None = None,
) -> PagedFragmentationReport:
    """Analyze PagedAttention block allocation, internal waste, prefix deduplication, and pool pressure.

    Models vLLM-style physical KV blocks where:
    - Each sequence allocates ceil(unique_tokens / block_size) private physical blocks.
    - When prefix caching is enabled, only complete blocks within the shared prefix
      (shared_prefix_tokens // block_size) are hash-matched and shared across sequences.
    - Partial tail blocks incur internal fragmentation.
    - Block-table metadata and watermark reservations are accounted for alongside KV bytes.
    """
    if not sequence_lengths:
        raise ValueError("sequence_lengths must be non-empty")
    if any(seq_len <= 0 for seq_len in sequence_lengths):
        raise ValueError("all sequence lengths must be positive")
    if precision not in PRECISION_BYTES:
        supported = ", ".join(sorted(PRECISION_BYTES))
        raise ValueError(f"unsupported precision '{precision}'; choose from: {supported}")
    if tensor_parallel <= 0:
        raise ValueError("tensor_parallel must be positive")
    if shared_prefix_tokens < 0:
        raise ValueError("shared_prefix_tokens must be non-negative")
    if quant_group_size is not None and quant_group_size <= 0:
        raise ValueError("quant_group_size must be positive when provided")
    if scale_bytes < 0:
        raise ValueError("scale_bytes must be non-negative")
    if vram_budget_gib is not None and vram_budget_gib <= 0:
        raise ValueError("vram_budget_gib must be positive when provided")

    cfg = paged_config or PagedAttentionConfig()
    kv_heads_rank, _ = _kv_heads_on_rank(model, tensor_parallel)
    elem_bytes = _effective_bytes_per_element(precision, quant_group_size, scale_bytes)

    if model.mla_latent_dim is not None:
        elements_per_tok_layer = model.mla_latent_dim
    else:
        elements_per_tok_layer = 2 * kv_heads_rank * model.head_dim

    bytes_per_tok_layer = elements_per_tok_layer * elem_bytes
    full_layers, sliding_layers = _stage_sliding_and_full_layers(model, pipeline_parallel)
    layers_on_rank = full_layers + sliding_layers

    # A unified physical block holds block_size tokens across all layers resident on this rank.
    bytes_per_block_per_rank = int(math.ceil(bytes_per_tok_layer * layers_on_rank * cfg.block_size))

    block_size = cfg.block_size
    seq_count = len(sequence_lengths)
    total_logical_tokens = sum(sequence_lengths)

    # Full-attention layer block accounting (handles prefix sharing and heterogeneous lengths)
    max_shared_full_blocks = 0
    unique_blocks_total = 0
    waste_tokens_per_seq: list[int] = []
    unshared_blocks_total = 0
    logical_slot_sum_full = 0

    for seq_len in sequence_lengths:
        unshared_blocks_total += math.ceil(seq_len / block_size)
        if cfg.enable_prefix_caching and shared_prefix_tokens > 0:
            eff_prefix = min(shared_prefix_tokens, seq_len)
            shared_blocks_for_seq = eff_prefix // block_size
            max_shared_full_blocks = max(max_shared_full_blocks, shared_blocks_for_seq)
            unique_tokens = seq_len - (shared_blocks_for_seq * block_size)
        else:
            unique_tokens = seq_len

        unique_blocks = math.ceil(unique_tokens / block_size) if unique_tokens > 0 else 0
        unique_blocks_total += unique_blocks
        allocated_unique_tokens = unique_blocks * block_size
        waste_tokens_per_seq.append(allocated_unique_tokens - unique_tokens)
        logical_slot_sum_full += unique_tokens

    logical_slot_sum_full += max_shared_full_blocks * block_size
    total_full_blocks = max_shared_full_blocks + unique_blocks_total + cfg.copy_on_write_overhead_blocks

    # Sliding-window layers cap retained tokens per sequence at sliding_window
    if sliding_layers > 0 and model.sliding_window is not None:
        win = model.sliding_window
        logical_slot_sum_slide = 0
        slide_blocks_total = 0
        for seq_len in sequence_lengths:
            eff_len = min(seq_len, win)
            logical_slot_sum_slide += eff_len
            slide_blocks_total += math.ceil(eff_len / block_size)
        slide_blocks_total += cfg.copy_on_write_overhead_blocks
    else:
        logical_slot_sum_slide = 0
        slide_blocks_total = 0

    logical_kv_bytes = int(
        math.ceil(
            bytes_per_tok_layer
            * (full_layers * logical_slot_sum_full + sliding_layers * logical_slot_sum_slide)
        )
    )
    allocated_kv_bytes = int(
        math.ceil(
            bytes_per_tok_layer
            * block_size
            * (full_layers * total_full_blocks + sliding_layers * slide_blocks_total)
        )
    )
    internal_frag_bytes = max(0, allocated_kv_bytes - logical_kv_bytes)
    internal_frag_pct = (
        (internal_frag_bytes / allocated_kv_bytes * 100.0) if allocated_kv_bytes > 0 else 0.0
    )

    # Prefix caching savings relative to allocating every sequence independently
    blocks_saved_by_prefix = max(0, unshared_blocks_total - (max_shared_full_blocks + unique_blocks_total))
    prefix_savings_bytes = int(
        math.ceil(bytes_per_tok_layer * full_layers * block_size * blocks_saved_by_prefix)
    )

    # Block table metadata: each sequence stores block indices for all logical blocks it references
    total_logical_block_refs = sum(math.ceil(s / block_size) for s in sequence_lengths)
    block_table_metadata_bytes = total_logical_block_refs * cfg.block_table_entry_bytes

    total_bytes_with_meta = allocated_kv_bytes + block_table_metadata_bytes

    # Pool capacity: explicit num_gpu_blocks or derived from vram_budget_gib
    pool_capacity_blocks: int | None = cfg.num_gpu_blocks
    if pool_capacity_blocks is None and vram_budget_gib is not None and bytes_per_block_per_rank > 0:
        pool_capacity_blocks = int((vram_budget_gib * BYTES_PER_GIB) // bytes_per_block_per_rank)

    watermark_reserved_blocks = 0
    usable_pool_blocks: int | None = None
    pool_utilization_pct: float | None = None
    fits_block_pool: bool | None = None

    if pool_capacity_blocks is not None:
        watermark_reserved_blocks = int(math.ceil(pool_capacity_blocks * cfg.watermark_fraction))
        usable_pool_blocks = max(0, pool_capacity_blocks - watermark_reserved_blocks)
        fits_block_pool = total_full_blocks <= usable_pool_blocks
        pool_utilization_pct = (
            round((total_full_blocks / usable_pool_blocks) * 100.0, 4)
            if usable_pool_blocks > 0
            else (100.0 if total_full_blocks > 0 else 0.0)
        )

    avg_waste = sum(waste_tokens_per_seq) / seq_count
    max_waste = max(waste_tokens_per_seq)
    theoretical_waste = (block_size - 1) / 2.0

    return PagedFragmentationReport(
        model_name=model.name,
        precision=precision,
        block_size=block_size,
        tensor_parallel=tensor_parallel,
        pipeline_parallel=pipeline_parallel,
        layers_on_rank=layers_on_rank,
        num_sequences=seq_count,
        total_logical_tokens=total_logical_tokens,
        shared_prefix_tokens=shared_prefix_tokens,
        prefix_blocks_shared=max_shared_full_blocks,
        unique_blocks_allocated=unique_blocks_total,
        cow_overhead_blocks=cfg.copy_on_write_overhead_blocks,
        total_blocks_allocated=total_full_blocks,
        bytes_per_block_per_rank=bytes_per_block_per_rank,
        logical_kv_bytes_per_rank=logical_kv_bytes,
        allocated_kv_bytes_per_rank=allocated_kv_bytes,
        internal_fragmentation_bytes_per_rank=internal_frag_bytes,
        internal_fragmentation_pct=round(internal_frag_pct, 4),
        block_table_metadata_bytes_per_rank=block_table_metadata_bytes,
        total_kv_and_metadata_bytes_per_rank=total_bytes_with_meta,
        per_sequence_waste_tokens_avg=round(avg_waste, 4),
        per_sequence_waste_tokens_max=max_waste,
        theoretical_expected_waste_tokens_per_seq=round(theoretical_waste, 4),
        prefix_cache_savings_bytes_per_rank=prefix_savings_bytes,
        pool_capacity_blocks=pool_capacity_blocks,
        watermark_reserved_blocks=watermark_reserved_blocks,
        usable_pool_blocks=usable_pool_blocks,
        pool_utilization_pct=pool_utilization_pct,
        fits_block_pool=fits_block_pool,
    )


@dataclass(frozen=True)
class ShardingPlan:
    """Multi-GPU Tensor/Pipeline/Data-parallel sharding and capacity plan."""

    hardware_name: str
    model_name: str
    total_gpus: int
    tensor_parallel: int
    pipeline_parallel: int
    data_parallel: int
    layers_per_pp_stage: list[int]
    max_layers_per_stage: int
    kv_heads_per_rank: int
    kv_heads_replicated: bool
    weight_precision: str
    weight_memory_per_rank_gib: float
    activation_overhead_per_rank_gib: float
    available_kv_vram_per_rank_gib: float
    kv_cache_per_rank_gib: float
    total_cluster_kv_gib: float
    headroom_per_rank_gib: float
    fits_hardware: bool
    estimated_decode_kv_read_ms: float
    estimated_tp_allreduce_ms: float
    estimated_pp_bubble_fraction: float
    max_batch_size_per_replica: int
    total_cluster_max_batch_size: int
    score: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _estimate_model_params_billions(model: ModelAttentionConfig) -> float:
    """Return known parameter count for presets or a conservative architectural estimate."""
    key = model.name.strip().lower()
    if key in MODEL_PARAM_ESTIMATES_B:
        return MODEL_PARAM_ESTIMATES_B[key]
    # Standard dense transformer estimate: ~12 * L * d_model^2 parameters
    d_model = model.num_query_heads * model.head_dim
    approx_params = 12.0 * model.num_layers * (d_model**2)
    return max(0.1, approx_params / 1e9)


def plan_sharding(
    model: ModelAttentionConfig,
    workload: WorkloadConfig,
    hardware: HardwarePreset | str,
    tensor_parallel: int = 1,
    pipeline_parallel: int = 1,
    data_parallel: int = 1,
    model_params_billions: float | None = None,
    weight_precision: str = "bf16",
    activation_overhead_gib: float = 2.0,
    kv_utilization: float | None = None,
    microbatches: int = 4,
) -> ShardingPlan:
    """Evaluate a multi-GPU TP x PP x DP sharding plan on a target GPU hardware preset."""
    hw = get_hardware_preset(hardware) if isinstance(hardware, str) else hardware
    if tensor_parallel <= 0 or pipeline_parallel <= 0 or data_parallel <= 0:
        raise ValueError("tensor_parallel, pipeline_parallel, and data_parallel must be positive")
    if weight_precision not in PRECISION_BYTES:
        supported = ", ".join(sorted(PRECISION_BYTES))
        raise ValueError(f"unsupported weight_precision '{weight_precision}'; choose from: {supported}")
    if activation_overhead_gib < 0:
        raise ValueError("activation_overhead_gib must be non-negative")
    if microbatches <= 0:
        raise ValueError("microbatches must be positive")
    if model_params_billions is not None and model_params_billions < 0:
        raise ValueError("model_params_billions must be non-negative")

    util = hw.default_kv_utilization if kv_utilization is None else kv_utilization
    if not (0.0 < util <= 1.0):
        raise ValueError("kv_utilization must be in (0, 1]")

    stage_layers = _distribute_layers_across_pp(model.num_layers, pipeline_parallel)
    max_layers_stage = max(stage_layers)
    full_stage, slide_stage = _stage_sliding_and_full_layers(model, pipeline_parallel)

    # Construct a stage-local view of the model for exact bottleneck-rank KV footprint
    stage_model = ModelAttentionConfig(
        name=model.name,
        num_layers=full_stage + slide_stage,
        num_query_heads=model.num_query_heads,
        num_kv_heads=model.num_kv_heads,
        head_dim=model.head_dim,
        sliding_window=model.sliding_window if slide_stage > 0 else None,
        num_sliding_layers=slide_stage if slide_stage > 0 else None,
        mla_latent_dim=model.mla_latent_dim,
    )
    stage_workload = WorkloadConfig(
        batch_size=workload.batch_size,
        prompt_tokens=workload.prompt_tokens,
        decode_tokens=workload.decode_tokens,
        precision=workload.precision,
        tensor_parallel=tensor_parallel,
        page_size=workload.page_size,
        shared_prefix_tokens=workload.shared_prefix_tokens,
        quant_group_size=workload.quant_group_size,
        scale_bytes=workload.scale_bytes,
    )
    stage_report = compute_kv_footprint(stage_model, stage_workload)

    params_b = _estimate_model_params_billions(model) if model_params_billions is None else model_params_billions
    total_weight_bytes = params_b * 1e9 * PRECISION_BYTES[weight_precision]
    # Weights are sharded across TP * PP (worst-case stage holds max_layers_stage / num_layers fraction)
    stage_weight_fraction = max_layers_stage / model.num_layers
    weight_per_rank_gib = (total_weight_bytes * stage_weight_fraction / tensor_parallel) / BYTES_PER_GIB

    remaining_vram_gib = hw.vram_gib - weight_per_rank_gib - activation_overhead_gib
    available_kv_gib = max(0.0, remaining_vram_gib * util)

    kv_per_rank_gib = stage_report.per_rank_gib
    headroom_gib = available_kv_gib - kv_per_rank_gib
    fits = remaining_vram_gib > 0.0 and headroom_gib >= 0.0

    # Total cluster KV bytes across all PP stages, TP ranks, and DP replicas
    full_model_report = compute_kv_footprint(
        model,
        WorkloadConfig(
            batch_size=workload.batch_size,
            prompt_tokens=workload.prompt_tokens,
            decode_tokens=workload.decode_tokens,
            precision=workload.precision,
            tensor_parallel=tensor_parallel,
            page_size=workload.page_size,
            shared_prefix_tokens=workload.shared_prefix_tokens,
            quant_group_size=workload.quant_group_size,
            scale_bytes=workload.scale_bytes,
        ),
    )
    total_cluster_kv_gib = full_model_report.total_cluster_gib * data_parallel

    # Analytical decode HBM read time (ms) for per-rank KV cache
    # 1 GB/s = 1e9 bytes/s -> bytes / (gbps * 1e6) = ms
    decode_kv_read_ms = stage_report.allocated_bytes_per_rank / (hw.hbm_bandwidth_gbps * 1e6)

    # Analytical TP all-reduce latency (ms) per decode step: 2 all-reduces per layer (attn + MLP)
    if tensor_parallel > 1:
        d_model = model.num_query_heads * model.head_dim
        msg_bytes = workload.batch_size * d_model * PRECISION_BYTES[weight_precision]
        # Ring all-reduce volume factor = 2 * (tp - 1) / tp; per-step latency over NVLink
        ring_bytes = 2.0 * ((tensor_parallel - 1) / tensor_parallel) * msg_bytes
        allreduce_bw_ms = (2 * max_layers_stage * ring_bytes) / (hw.nvlink_bandwidth_gbps * 1e6)
        # Fixed collective launch overhead (~5 us per all-reduce)
        allreduce_launch_ms = 2 * max_layers_stage * 0.005
        # Cross-node TP penalty if TP exceeds single-node NVLink domain
        cross_node_mult = 4.0 if tensor_parallel > hw.max_gpus_per_node else 1.0
        tp_allreduce_ms = (allreduce_bw_ms + allreduce_launch_ms) * cross_node_mult
    else:
        tp_allreduce_ms = 0.0

    pp_bubble_fraction = (
        (pipeline_parallel - 1) / (pipeline_parallel - 1 + microbatches)
        if pipeline_parallel > 1
        else 0.0
    )

    if available_kv_gib > 0.0:
        max_batch_replica = max_batch_size_for_budget(
            stage_model,
            prompt_tokens=workload.prompt_tokens,
            decode_tokens=workload.decode_tokens,
            vram_budget_gib=available_kv_gib,
            precision=workload.precision,
            tensor_parallel=tensor_parallel,
            page_size=workload.page_size,
            shared_prefix_tokens=workload.shared_prefix_tokens,
            quant_group_size=workload.quant_group_size,
            scale_bytes=workload.scale_bytes,
        )
    else:
        max_batch_replica = 0
    total_cluster_max_batch = max_batch_replica * data_parallel

    # Deterministic composite score: favors feasible plans with high cluster batch capacity,
    # low decode/comm latency, no KV replication, and low PP bubble.
    if fits:
        latency_ms = max(0.01, decode_kv_read_ms + tp_allreduce_ms)
        efficiency = (1.0 - pp_bubble_fraction) * (0.85 if stage_report.kv_heads_replicated else 1.0)
        if tensor_parallel > hw.max_gpus_per_node:
            efficiency *= 0.5
        score = (total_cluster_max_batch * efficiency) / math.sqrt(latency_ms)
    else:
        score = -abs(headroom_gib) - 1000.0

    return ShardingPlan(
        hardware_name=hw.name,
        model_name=model.name,
        total_gpus=tensor_parallel * pipeline_parallel * data_parallel,
        tensor_parallel=tensor_parallel,
        pipeline_parallel=pipeline_parallel,
        data_parallel=data_parallel,
        layers_per_pp_stage=stage_layers,
        max_layers_per_stage=max_layers_stage,
        kv_heads_per_rank=stage_report.kv_heads_per_rank,
        kv_heads_replicated=stage_report.kv_heads_replicated,
        weight_precision=weight_precision,
        weight_memory_per_rank_gib=round(weight_per_rank_gib, 4),
        activation_overhead_per_rank_gib=round(activation_overhead_gib, 4),
        available_kv_vram_per_rank_gib=round(available_kv_gib, 4),
        kv_cache_per_rank_gib=round(kv_per_rank_gib, 6),
        total_cluster_kv_gib=round(total_cluster_kv_gib, 6),
        headroom_per_rank_gib=round(headroom_gib, 6),
        fits_hardware=fits,
        estimated_decode_kv_read_ms=round(decode_kv_read_ms, 4),
        estimated_tp_allreduce_ms=round(tp_allreduce_ms, 4),
        estimated_pp_bubble_fraction=round(pp_bubble_fraction, 4),
        max_batch_size_per_replica=max_batch_replica,
        total_cluster_max_batch_size=total_cluster_max_batch,
        score=round(score, 4),
    )


def recommend_sharding_plans(
    model: ModelAttentionConfig,
    workload: WorkloadConfig,
    hardware: HardwarePreset | str,
    total_gpus: int = 8,
    weight_precision: str = "bf16",
    model_params_billions: float | None = None,
    activation_overhead_gib: float = 2.0,
    microbatches: int = 4,
    top_k: int = 5,
) -> list[ShardingPlan]:
    """Enumerate and rank valid TP x PP x DP topologies for a fixed GPU cluster size."""
    if total_gpus <= 0:
        raise ValueError("total_gpus must be positive")
    if top_k <= 0:
        raise ValueError("top_k must be positive")

    hw = get_hardware_preset(hardware) if isinstance(hardware, str) else hardware
    divisors = [d for d in range(1, total_gpus + 1) if total_gpus % d == 0]

    plans: list[ShardingPlan] = []
    for tp in divisors:
        # Validate TP compatibility with model KV heads
        try:
            _kv_heads_on_rank(model, tp)
        except ValueError:
            continue
        rem = total_gpus // tp
        for pp in divisors:
            if pp > rem or rem % pp != 0:
                continue
            if pp > model.num_layers:
                continue
            dp = rem // pp
            plans.append(
                plan_sharding(
                    model=model,
                    workload=workload,
                    hardware=hw,
                    tensor_parallel=tp,
                    pipeline_parallel=pp,
                    data_parallel=dp,
                    model_params_billions=model_params_billions,
                    weight_precision=weight_precision,
                    activation_overhead_gib=activation_overhead_gib,
                    microbatches=microbatches,
                )
            )

    plans.sort(
        key=lambda p: (
            p.fits_hardware,
            p.score,
            p.total_cluster_max_batch_size,
            -p.estimated_decode_kv_read_ms,
        ),
        reverse=True,
    )
    return plans[:top_k]


def run_benchmark(iterations: int = 50) -> dict[str, Any]:
    """Run a fast, deterministic scale/stress benchmark (target <= 200ms) and return JSON receipts."""
    if iterations <= 0:
        raise ValueError("iterations must be positive")

    t0 = time.perf_counter()

    # 1. Exact footprint sweep across all presets and precisions
    footprint_evals = 0
    for _ in range(iterations):
        for preset in MODEL_PRESETS.values():
            for prec in ("bf16", "fp8", "int4"):
                compute_kv_footprint(
                    preset,
                    WorkloadConfig(
                        batch_size=16,
                        prompt_tokens=4096,
                        decode_tokens=512,
                        precision=prec,
                        tensor_parallel=1,
                        page_size=16,
                    ),
                )
                footprint_evals += 1

    # 2. Heterogeneous PagedAttention fragmentation stress test across 128/256/512 sequences
    llama70b = get_preset("llama3-70b")
    paged_receipts: list[dict[str, Any]] = []
    paged_batches = 0
    for block_size in (16, 32, 64):
        # Deterministic heterogeneous sequence distribution (512 concurrent requests)
        seq_lens = [256 + ((i * 197 + 31) % 4096) for i in range(512)]
        rep = analyze_paged_fragmentation(
            llama70b,
            sequence_lengths=seq_lens,
            precision="fp8",
            tensor_parallel=4,
            pipeline_parallel=1,
            paged_config=PagedAttentionConfig(
                block_size=block_size,
                enable_prefix_caching=True,
                watermark_fraction=0.02,
            ),
            shared_prefix_tokens=256,
            vram_budget_gib=40.0,
        )
        paged_batches += 1
        paged_receipts.append(
            {
                "block_size": block_size,
                "num_sequences": rep.num_sequences,
                "total_blocks_allocated": rep.total_blocks_allocated,
                "internal_fragmentation_pct": rep.internal_fragmentation_pct,
                "fits_block_pool": rep.fits_block_pool,
            }
        )

    # 3. Multi-GPU sharding recommendation across H100, H200, B200 for 8-GPU nodes
    workload_70b = WorkloadConfig(
        batch_size=32,
        prompt_tokens=8192,
        decode_tokens=512,
        precision="fp8",
        page_size=16,
    )
    hardware_receipts: list[dict[str, Any]] = []
    sharding_evals = 0
    for hw_name in ("h100-sxm", "h200-sxm", "b200-sxm"):
        plans = recommend_sharding_plans(
            llama70b,
            workload=workload_70b,
            hardware=hw_name,
            total_gpus=8,
            weight_precision="fp8",
            top_k=3,
        )
        sharding_evals += len(plans)
        best = plans[0]
        hardware_receipts.append(
            {
                "hardware": hw_name,
                "best_topology": f"TP={best.tensor_parallel},PP={best.pipeline_parallel},DP={best.data_parallel}",
                "fits_hardware": best.fits_hardware,
                "available_kv_vram_per_rank_gib": best.available_kv_vram_per_rank_gib,
                "total_cluster_max_batch_size": best.total_cluster_max_batch_size,
                "estimated_decode_kv_read_ms": best.estimated_decode_kv_read_ms,
            }
        )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    total_ops = footprint_evals + paged_batches + sharding_evals
    ops_per_sec = total_ops / (elapsed_ms / 1000.0) if elapsed_ms > 0 else 0.0

    return {
        "benchmark": True,
        "iterations": iterations,
        "elapsed_ms": round(elapsed_ms, 3),
        "within_budget_200ms": elapsed_ms <= 200.0,
        "footprint_evals": footprint_evals,
        "paged_batches_analyzed": paged_batches,
        "sharding_plans_returned": sharding_evals,
        "throughput_ops_per_sec": round(ops_per_sec, 1),
        "paged_summary": paged_receipts,
        "hardware_summary": hardware_receipts,
    }
