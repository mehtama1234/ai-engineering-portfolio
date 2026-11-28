"""Core KV-cache memory footprint models and capacity planning algorithms."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

BYTES_PER_GIB = 1024**3
BYTES_PER_MIB = 1024**2

PRECISION_BYTES: dict[str, float] = {
    "fp32": 4.0,
    "fp16": 2.0,
    "bf16": 2.0,
    "fp8": 1.0,
    "int8": 1.0,
    "int4": 0.5,
}


@dataclass(frozen=True)
class ModelAttentionConfig:
    """Transformer attention geometry relevant to KV-cache sizing."""

    name: str
    num_layers: int
    num_query_heads: int
    num_kv_heads: int
    head_dim: int
    sliding_window: int | None = None
    num_sliding_layers: int | None = None
    mla_latent_dim: int | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        if self.num_layers <= 0:
            raise ValueError("num_layers must be positive")
        if self.num_query_heads <= 0:
            raise ValueError("num_query_heads must be positive")
        if self.num_kv_heads <= 0:
            raise ValueError("num_kv_heads must be positive")
        if self.head_dim <= 0:
            raise ValueError("head_dim must be positive")
        if self.num_kv_heads > self.num_query_heads:
            raise ValueError("num_kv_heads cannot exceed num_query_heads")
        if self.num_query_heads % self.num_kv_heads != 0:
            raise ValueError(
                "num_query_heads must be divisible by num_kv_heads "
                f"(got {self.num_query_heads} and {self.num_kv_heads})"
            )
        if self.sliding_window is not None and self.sliding_window <= 0:
            raise ValueError("sliding_window must be positive when provided")
        if self.num_sliding_layers is not None:
            if self.sliding_window is None:
                raise ValueError("num_sliding_layers requires sliding_window to be set")
            if not (0 <= self.num_sliding_layers <= self.num_layers):
                raise ValueError("num_sliding_layers must be between 0 and num_layers")
        if self.mla_latent_dim is not None and self.mla_latent_dim <= 0:
            raise ValueError("mla_latent_dim must be positive when provided")

    @property
    def attention_type(self) -> str:
        """Classify attention layout as MLA, MQA, GQA, or MHA."""
        if self.mla_latent_dim is not None:
            return "MLA"
        if self.num_kv_heads == 1:
            return "MQA"
        if self.num_kv_heads < self.num_query_heads:
            return "GQA"
        return "MHA"

    @property
    def gqa_group_size(self) -> int:
        """Number of query heads sharing each KV head."""
        return self.num_query_heads // self.num_kv_heads

    @property
    def effective_sliding_layers(self) -> int:
        """Number of layers capped by the sliding window."""
        if self.sliding_window is None:
            return 0
        if self.num_sliding_layers is not None:
            return self.num_sliding_layers
        return self.num_layers

    @property
    def full_attention_layers(self) -> int:
        """Number of layers that retain the full sequence context."""
        return self.num_layers - self.effective_sliding_layers


@dataclass(frozen=True)
class WorkloadConfig:
    """Serving workload and KV-cache layout parameters."""

    batch_size: int
    prompt_tokens: int
    decode_tokens: int = 0
    precision: str = "bf16"
    tensor_parallel: int = 1
    page_size: int | None = None
    shared_prefix_tokens: int = 0
    quant_group_size: int | None = None
    scale_bytes: float = 2.0
    vram_budget_gib: float | None = None

    def __post_init__(self) -> None:
        if self.batch_size <= 0:
            raise ValueError("batch_size must be positive")
        if self.prompt_tokens < 0:
            raise ValueError("prompt_tokens must be non-negative")
        if self.decode_tokens < 0:
            raise ValueError("decode_tokens must be non-negative")
        if self.prompt_tokens + self.decode_tokens <= 0:
            raise ValueError("total sequence length (prompt_tokens + decode_tokens) must be positive")
        if self.precision not in PRECISION_BYTES:
            supported = ", ".join(sorted(PRECISION_BYTES))
            raise ValueError(f"unsupported precision '{self.precision}'; choose from: {supported}")
        if self.tensor_parallel <= 0:
            raise ValueError("tensor_parallel must be positive")
        if self.page_size is not None and self.page_size <= 0:
            raise ValueError("page_size must be positive when provided")
        if self.shared_prefix_tokens < 0:
            raise ValueError("shared_prefix_tokens must be non-negative")
        if self.shared_prefix_tokens > self.prompt_tokens:
            raise ValueError("shared_prefix_tokens cannot exceed prompt_tokens")
        if self.quant_group_size is not None and self.quant_group_size <= 0:
            raise ValueError("quant_group_size must be positive when provided")
        if self.scale_bytes < 0:
            raise ValueError("scale_bytes must be non-negative")
        if self.vram_budget_gib is not None and self.vram_budget_gib <= 0:
            raise ValueError("vram_budget_gib must be positive when provided")

    @property
    def total_seq_len(self) -> int:
        return self.prompt_tokens + self.decode_tokens


@dataclass(frozen=True)
class KVFootprintReport:
    """Deterministic, JSON-serializable KV-cache footprint breakdown."""

    model_name: str
    attention_type: str
    gqa_group_size: int
    precision: str
    bytes_per_element: float
    batch_size: int
    prompt_tokens: int
    decode_tokens: int
    total_seq_len: int
    shared_prefix_tokens: int
    tensor_parallel: int
    kv_heads_per_rank: int
    kv_heads_replicated: bool
    page_size: int | None
    sliding_window: int | None
    sliding_layers: int
    full_layers: int
    bytes_per_token_per_layer_per_rank: float
    bytes_per_token_total_per_rank: float
    logical_bytes_per_rank: int
    allocated_bytes_per_rank: int
    fragmentation_bytes_per_rank: int
    fragmentation_pct: float
    per_rank_mib: float
    per_rank_gib: float
    total_cluster_bytes: int
    total_cluster_gib: float
    mha_fp16_baseline_bytes_per_rank: int
    compression_vs_mha_fp16: float
    vram_budget_gib: float | None
    fits_budget: bool | None
    headroom_gib: float | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


MODEL_PRESETS: dict[str, ModelAttentionConfig] = {
    "llama3-8b": ModelAttentionConfig(
        name="llama3-8b",
        num_layers=32,
        num_query_heads=32,
        num_kv_heads=8,
        head_dim=128,
    ),
    "llama3-70b": ModelAttentionConfig(
        name="llama3-70b",
        num_layers=80,
        num_query_heads=64,
        num_kv_heads=8,
        head_dim=128,
    ),
    "mistral-7b": ModelAttentionConfig(
        name="mistral-7b",
        num_layers=32,
        num_query_heads=32,
        num_kv_heads=8,
        head_dim=128,
        sliding_window=4096,
    ),
    "qwen2.5-72b": ModelAttentionConfig(
        name="qwen2.5-72b",
        num_layers=80,
        num_query_heads=64,
        num_kv_heads=8,
        head_dim=128,
    ),
    "gemma2-27b": ModelAttentionConfig(
        name="gemma2-27b",
        num_layers=46,
        num_query_heads=32,
        num_kv_heads=16,
        head_dim=128,
        sliding_window=4096,
        num_sliding_layers=23,
    ),
    "falcon-40b-mqa": ModelAttentionConfig(
        name="falcon-40b-mqa",
        num_layers=60,
        num_query_heads=128,
        num_kv_heads=1,
        head_dim=64,
    ),
    "deepseek-v3-mla": ModelAttentionConfig(
        name="deepseek-v3-mla",
        num_layers=61,
        num_query_heads=128,
        num_kv_heads=128,
        head_dim=128,
        mla_latent_dim=576,  # 512 compressed KV latent + 64 decoupled RoPE key
    ),
}


def get_preset(name: str) -> ModelAttentionConfig:
    """Retrieve a built-in model attention configuration by name."""
    key = name.strip().lower()
    if key not in MODEL_PRESETS:
        available = ", ".join(sorted(MODEL_PRESETS))
        raise KeyError(f"unknown model preset '{name}'; available: {available}")
    return MODEL_PRESETS[key]


def _effective_bytes_per_element(
    precision: str,
    quant_group_size: int | None,
    scale_bytes: float,
) -> float:
    base = PRECISION_BYTES[precision]
    if quant_group_size is not None:
        return base + (scale_bytes / quant_group_size)
    return base


def _kv_heads_on_rank(model: ModelAttentionConfig, tensor_parallel: int) -> tuple[int, bool]:
    """Compute KV heads stored per TP rank and whether KV heads are replicated.

    Standard inference engines shard KV heads evenly when num_kv_heads >= TP and
    num_kv_heads % TP == 0. When TP > num_kv_heads (e.g., MQA or TP=16 on 8 KV
    heads), each rank stores at least 1 KV head via replication.
    """
    if model.mla_latent_dim is not None:
        # MLA stores the compressed latent vector per rank (replicated across TP ranks)
        return 1, tensor_parallel > 1
    if tensor_parallel <= model.num_kv_heads:
        if model.num_kv_heads % tensor_parallel != 0:
            raise ValueError(
                f"num_kv_heads ({model.num_kv_heads}) must be divisible by "
                f"tensor_parallel ({tensor_parallel}) when tensor_parallel <= num_kv_heads"
            )
        return model.num_kv_heads // tensor_parallel, False
    if tensor_parallel % model.num_kv_heads != 0:
        raise ValueError(
            f"tensor_parallel ({tensor_parallel}) must be a multiple of "
            f"num_kv_heads ({model.num_kv_heads}) when replicating KV heads"
        )
    return 1, True


def _round_up_to_page(tokens: int, page_size: int | None) -> int:
    if tokens <= 0:
        return 0
    if page_size is None:
        return tokens
    return math.ceil(tokens / page_size) * page_size


def _layer_token_slots(
    batch_size: int,
    total_seq_len: int,
    shared_prefix_tokens: int,
    sliding_window: int | None,
    page_size: int | None,
) -> tuple[int, int]:
    """Return (logical_token_slots, allocated_token_slots) for one layer across the batch."""
    if sliding_window is not None:
        effective_total = min(total_seq_len, sliding_window)
        effective_shared = min(shared_prefix_tokens, effective_total)
        # If the sequence exceeds the sliding window, the oldest prefix tokens have been evicted
        if total_seq_len > sliding_window:
            evicted = total_seq_len - sliding_window
            effective_shared = max(0, shared_prefix_tokens - evicted)
    else:
        effective_total = total_seq_len
        effective_shared = shared_prefix_tokens

    unique_per_seq = effective_total - effective_shared

    logical_slots = effective_shared + batch_size * unique_per_seq
    allocated_shared = _round_up_to_page(effective_shared, page_size)
    allocated_unique = _round_up_to_page(unique_per_seq, page_size)
    allocated_slots = allocated_shared + batch_size * allocated_unique
    return logical_slots, allocated_slots


def compute_kv_footprint(
    model: ModelAttentionConfig,
    workload: WorkloadConfig,
) -> KVFootprintReport:
    """Compute exact KV-cache memory footprint for a model and serving workload."""
    kv_heads_rank, replicated = _kv_heads_on_rank(model, workload.tensor_parallel)
    elem_bytes = _effective_bytes_per_element(
        workload.precision,
        workload.quant_group_size,
        workload.scale_bytes,
    )

    if model.mla_latent_dim is not None:
        elements_per_token_per_layer_rank = model.mla_latent_dim
    else:
        # Factor of 2 accounts for both Key and Value tensors
        elements_per_token_per_layer_rank = 2 * kv_heads_rank * model.head_dim

    bytes_per_tok_layer_rank = elements_per_token_per_layer_rank * elem_bytes
    bytes_per_tok_total_rank = bytes_per_tok_layer_rank * model.num_layers

    full_layers = model.full_attention_layers
    sliding_layers = model.effective_sliding_layers

    full_logical_slots, full_alloc_slots = _layer_token_slots(
        batch_size=workload.batch_size,
        total_seq_len=workload.total_seq_len,
        shared_prefix_tokens=workload.shared_prefix_tokens,
        sliding_window=None,
        page_size=workload.page_size,
    )

    if sliding_layers > 0:
        slide_logical_slots, slide_alloc_slots = _layer_token_slots(
            batch_size=workload.batch_size,
            total_seq_len=workload.total_seq_len,
            shared_prefix_tokens=workload.shared_prefix_tokens,
            sliding_window=model.sliding_window,
            page_size=workload.page_size,
        )
    else:
        slide_logical_slots, slide_alloc_slots = 0, 0

    logical_bytes_rank = int(
        math.ceil(
            bytes_per_tok_layer_rank
            * (full_layers * full_logical_slots + sliding_layers * slide_logical_slots)
        )
    )
    allocated_bytes_rank = int(
        math.ceil(
            bytes_per_tok_layer_rank
            * (full_layers * full_alloc_slots + sliding_layers * slide_alloc_slots)
        )
    )
    frag_bytes_rank = allocated_bytes_rank - logical_bytes_rank
    frag_pct = (frag_bytes_rank / allocated_bytes_rank * 100.0) if allocated_bytes_rank > 0 else 0.0

    total_cluster_bytes = allocated_bytes_rank * workload.tensor_parallel

    # MHA FP16 baseline (no GQA/MQA/MLA, no sliding window, no prefix sharing, no quantization)
    mha_heads_rank = max(1, math.ceil(model.num_query_heads / workload.tensor_parallel))
    mha_bytes_per_tok_layer_rank = 2 * mha_heads_rank * model.head_dim * PRECISION_BYTES["fp16"]
    mha_baseline_rank = int(
        math.ceil(
            mha_bytes_per_tok_layer_rank
            * model.num_layers
            * workload.batch_size
            * workload.total_seq_len
        )
    )
    compression_ratio = (
        mha_baseline_rank / allocated_bytes_rank if allocated_bytes_rank > 0 else 0.0
    )

    per_rank_gib = allocated_bytes_rank / BYTES_PER_GIB
    per_rank_mib = allocated_bytes_rank / BYTES_PER_MIB
    total_cluster_gib = total_cluster_bytes / BYTES_PER_GIB

    fits_budget: bool | None = None
    headroom_gib: float | None = None
    if workload.vram_budget_gib is not None:
        headroom_gib = round(workload.vram_budget_gib - per_rank_gib, 6)
        fits_budget = allocated_bytes_rank <= int(workload.vram_budget_gib * BYTES_PER_GIB)

    return KVFootprintReport(
        model_name=model.name,
        attention_type=model.attention_type,
        gqa_group_size=model.gqa_group_size,
        precision=workload.precision,
        bytes_per_element=round(elem_bytes, 6),
        batch_size=workload.batch_size,
        prompt_tokens=workload.prompt_tokens,
        decode_tokens=workload.decode_tokens,
        total_seq_len=workload.total_seq_len,
        shared_prefix_tokens=workload.shared_prefix_tokens,
        tensor_parallel=workload.tensor_parallel,
        kv_heads_per_rank=kv_heads_rank,
        kv_heads_replicated=replicated,
        page_size=workload.page_size,
        sliding_window=model.sliding_window,
        sliding_layers=sliding_layers,
        full_layers=full_layers,
        bytes_per_token_per_layer_per_rank=round(bytes_per_tok_layer_rank, 4),
        bytes_per_token_total_per_rank=round(bytes_per_tok_total_rank, 4),
        logical_bytes_per_rank=logical_bytes_rank,
        allocated_bytes_per_rank=allocated_bytes_rank,
        fragmentation_bytes_per_rank=frag_bytes_rank,
        fragmentation_pct=round(frag_pct, 4),
        per_rank_mib=round(per_rank_mib, 4),
        per_rank_gib=round(per_rank_gib, 6),
        total_cluster_bytes=total_cluster_bytes,
        total_cluster_gib=round(total_cluster_gib, 6),
        mha_fp16_baseline_bytes_per_rank=mha_baseline_rank,
        compression_vs_mha_fp16=round(compression_ratio, 4),
        vram_budget_gib=workload.vram_budget_gib,
        fits_budget=fits_budget,
        headroom_gib=headroom_gib,
    )


def max_batch_size_for_budget(
    model: ModelAttentionConfig,
    prompt_tokens: int,
    decode_tokens: int,
    vram_budget_gib: float,
    precision: str = "bf16",
    tensor_parallel: int = 1,
    page_size: int | None = None,
    shared_prefix_tokens: int = 0,
    quant_group_size: int | None = None,
    scale_bytes: float = 2.0,
) -> int:
    """Find the largest integer batch size whose per-rank KV footprint fits within vram_budget_gib."""
    if vram_budget_gib <= 0:
        raise ValueError("vram_budget_gib must be positive")
    budget_bytes = int(vram_budget_gib * BYTES_PER_GIB)

    def _fits(batch: int) -> bool:
        report = compute_kv_footprint(
            model,
            WorkloadConfig(
                batch_size=batch,
                prompt_tokens=prompt_tokens,
                decode_tokens=decode_tokens,
                precision=precision,
                tensor_parallel=tensor_parallel,
                page_size=page_size,
                shared_prefix_tokens=shared_prefix_tokens,
                quant_group_size=quant_group_size,
                scale_bytes=scale_bytes,
            ),
        )
        return report.allocated_bytes_per_rank <= budget_bytes

    if not _fits(1):
        return 0

    low = 1
    high = 1
    while _fits(high):
        low = high
        high *= 2
        if high > 1_000_000:
            break

    while low < high:
        mid = (low + high + 1) // 2
        if _fits(mid):
            low = mid
        else:
            high = mid - 1
    return low


def max_sequence_length_for_budget(
    model: ModelAttentionConfig,
    batch_size: int,
    vram_budget_gib: float,
    precision: str = "bf16",
    tensor_parallel: int = 1,
    page_size: int | None = None,
    quant_group_size: int | None = None,
    scale_bytes: float = 2.0,
    upper_bound: int = 10_000_000,
) -> int:
    """Find the largest total sequence length per request that fits within vram_budget_gib."""
    if vram_budget_gib <= 0:
        raise ValueError("vram_budget_gib must be positive")
    budget_bytes = int(vram_budget_gib * BYTES_PER_GIB)

    def _fits(seq_len: int) -> bool:
        report = compute_kv_footprint(
            model,
            WorkloadConfig(
                batch_size=batch_size,
                prompt_tokens=seq_len,
                decode_tokens=0,
                precision=precision,
                tensor_parallel=tensor_parallel,
                page_size=page_size,
                quant_group_size=quant_group_size,
                scale_bytes=scale_bytes,
            ),
        )
        return report.allocated_bytes_per_rank <= budget_bytes

    if not _fits(1):
        return 0

    # If all layers use sliding window and even sliding_window fits, sequence length is unbounded
    # by KV cache; cap at upper_bound deterministically.
    if model.full_attention_layers == 0 and _fits(upper_bound):
        return upper_bound

    low = 1
    high = 1
    while high < upper_bound and _fits(high):
        low = high
        high = min(upper_bound, high * 2)

    if _fits(high):
        return high

    while low < high:
        mid = (low + high + 1) // 2
        if _fits(mid):
            low = mid
        else:
            high = mid - 1
    return low


def sweep_scenarios(
    model: ModelAttentionConfig,
    batch_sizes: list[int],
    seq_lens: list[int],
    precisions: list[str],
    tensor_parallel: int = 1,
    page_size: int | None = None,
    vram_budget_gib: float | None = None,
) -> list[KVFootprintReport]:
    """Evaluate a deterministic grid of batch sizes, sequence lengths, and precisions."""
    results: list[KVFootprintReport] = []
    for precision in precisions:
        for seq_len in seq_lens:
            for batch_size in batch_sizes:
                workload = WorkloadConfig(
                    batch_size=batch_size,
                    prompt_tokens=seq_len,
                    decode_tokens=0,
                    precision=precision,
                    tensor_parallel=tensor_parallel,
                    page_size=page_size,
                    vram_budget_gib=vram_budget_gib,
                )
                results.append(compute_kv_footprint(model, workload))
    return results


def compare_precisions(
    model: ModelAttentionConfig,
    workload: WorkloadConfig,
    precisions: tuple[str, ...] = ("fp16", "bf16", "fp8", "int8", "int4"),
) -> list[dict[str, Any]]:
    """Compare per-rank KV-cache footprints across precisions for a fixed workload."""
    rows: list[dict[str, Any]] = []
    for prec in precisions:
        variant = WorkloadConfig(
            batch_size=workload.batch_size,
            prompt_tokens=workload.prompt_tokens,
            decode_tokens=workload.decode_tokens,
            precision=prec,
            tensor_parallel=workload.tensor_parallel,
            page_size=workload.page_size,
            shared_prefix_tokens=workload.shared_prefix_tokens,
            quant_group_size=workload.quant_group_size if prec in ("fp8", "int8", "int4") else None,
            scale_bytes=workload.scale_bytes,
            vram_budget_gib=workload.vram_budget_gib,
        )
        rep = compute_kv_footprint(model, variant)
        rows.append(
            {
                "precision": prec,
                "per_rank_gib": rep.per_rank_gib,
                "total_cluster_gib": rep.total_cluster_gib,
                "compression_vs_mha_fp16": rep.compression_vs_mha_fp16,
                "fits_budget": rep.fits_budget,
            }
        )
    return rows
