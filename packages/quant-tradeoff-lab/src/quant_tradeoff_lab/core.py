"""Core quantization tradeoff modeling for FP16, FP8, INT8, and INT4 inference."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

BYTES_PER_GB = 1_000_000_000.0
REFERENCE_PARAMS_B = 7.0


@dataclass(frozen=True)
class QuantFormat:
    """Specification of a weight quantization format."""

    name: str
    weight_bits: float
    group_size: int | None = None
    scale_bits: float = 0.0
    dequant_overhead_factor: float = 1.0
    base_ppl_delta_pct: float = 0.0
    outlier_sensitivity: float = 0.0
    uses_fp8_tensor_cores: bool = False

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("QuantFormat.name must be a non-empty string")
        if self.weight_bits <= 0 or self.weight_bits > 64:
            raise ValueError("weight_bits must be in (0, 64]")
        if self.group_size is not None and self.group_size <= 0:
            raise ValueError("group_size must be positive when specified")
        if self.scale_bits < 0:
            raise ValueError("scale_bits must be non-negative")
        if self.dequant_overhead_factor < 1.0:
            raise ValueError("dequant_overhead_factor must be >= 1.0")
        if self.base_ppl_delta_pct < 0:
            raise ValueError("base_ppl_delta_pct must be non-negative")
        if self.outlier_sensitivity < 0:
            raise ValueError("outlier_sensitivity must be non-negative")

    @property
    def effective_bits_per_weight(self) -> float:
        """Average bits per weight including group-wise scale and zero-point metadata."""
        if self.group_size is None or self.scale_bits == 0.0:
            return self.weight_bits
        return self.weight_bits + (self.scale_bits / self.group_size)

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "weight_bits": self.weight_bits,
            "group_size": self.group_size,
            "scale_bits": self.scale_bits,
            "effective_bits_per_weight": round(self.effective_bits_per_weight, 4),
            "dequant_overhead_factor": self.dequant_overhead_factor,
            "base_ppl_delta_pct": self.base_ppl_delta_pct,
            "outlier_sensitivity": self.outlier_sensitivity,
        }


@dataclass(frozen=True)
class ModelSpec:
    """Transformer model dimensions and FP16 perplexity baseline."""

    name: str
    param_count_b: float
    num_layers: int
    hidden_size: int
    num_kv_heads: int
    head_dim: int
    baseline_ppl: float
    outlier_factor: float = 1.0

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("ModelSpec.name must be a non-empty string")
        if self.param_count_b <= 0:
            raise ValueError("param_count_b must be positive")
        if self.num_layers <= 0:
            raise ValueError("num_layers must be positive")
        if self.hidden_size <= 0:
            raise ValueError("hidden_size must be positive")
        if self.num_kv_heads <= 0:
            raise ValueError("num_kv_heads must be positive")
        if self.head_dim <= 0:
            raise ValueError("head_dim must be positive")
        if self.baseline_ppl <= 0:
            raise ValueError("baseline_ppl must be positive")
        if self.outlier_factor <= 0:
            raise ValueError("outlier_factor must be positive")

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "param_count_b": self.param_count_b,
            "num_layers": self.num_layers,
            "hidden_size": self.hidden_size,
            "num_kv_heads": self.num_kv_heads,
            "head_dim": self.head_dim,
            "baseline_ppl": self.baseline_ppl,
            "outlier_factor": self.outlier_factor,
        }


@dataclass(frozen=True)
class HardwareSpec:
    """Accelerator memory capacity, bandwidth, and compute roofline."""

    name: str
    vram_gb: float
    memory_bandwidth_gbps: float
    fp16_tflops: float
    fp8_tflops: float | None = None
    usable_vram_fraction: float = 0.90

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("HardwareSpec.name must be a non-empty string")
        if self.vram_gb <= 0:
            raise ValueError("vram_gb must be positive")
        if self.memory_bandwidth_gbps <= 0:
            raise ValueError("memory_bandwidth_gbps must be positive")
        if self.fp16_tflops <= 0:
            raise ValueError("fp16_tflops must be positive")
        if self.fp8_tflops is not None and self.fp8_tflops <= 0:
            raise ValueError("fp8_tflops must be positive when specified")
        if not (0.1 <= self.usable_vram_fraction <= 1.0):
            raise ValueError("usable_vram_fraction must be in [0.1, 1.0]")

    @property
    def usable_vram_gb(self) -> float:
        return self.vram_gb * self.usable_vram_fraction

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "vram_gb": self.vram_gb,
            "usable_vram_gb": round(self.usable_vram_gb, 3),
            "memory_bandwidth_gbps": self.memory_bandwidth_gbps,
            "fp16_tflops": self.fp16_tflops,
            "fp8_tflops": self.fp8_tflops,
        }


@dataclass(frozen=True)
class WorkloadSpec:
    """Decode workload parameters and perplexity budget constraint."""

    batch_size: int = 1
    context_length: int = 2048
    kv_cache_bits: float = 16.0
    max_ppl_increase_pct: float = 1.0

    def __post_init__(self) -> None:
        if self.batch_size <= 0:
            raise ValueError("batch_size must be positive")
        if self.context_length <= 0:
            raise ValueError("context_length must be positive")
        if self.kv_cache_bits <= 0 or self.kv_cache_bits > 32:
            raise ValueError("kv_cache_bits must be in (0, 32]")
        if self.max_ppl_increase_pct < 0:
            raise ValueError("max_ppl_increase_pct must be non-negative")

    def to_dict(self) -> dict[str, object]:
        return {
            "batch_size": self.batch_size,
            "context_length": self.context_length,
            "kv_cache_bits": self.kv_cache_bits,
            "max_ppl_increase_pct": self.max_ppl_increase_pct,
        }


@dataclass(frozen=True)
class TradeoffMetrics:
    """Evaluated memory, throughput, and quality metrics for a single quantization format."""

    format_name: str
    effective_bits_per_weight: float
    weight_memory_gb: float
    kv_cache_memory_gb: float
    activation_overhead_gb: float
    total_memory_gb: float
    compression_ratio: float
    fits_in_vram: bool
    vram_utilization_pct: float
    decode_step_bytes_gb: float
    memory_bound_tok_per_s: float
    compute_bound_tok_per_s: float
    effective_tok_per_s: float
    bottleneck: str
    bandwidth_speedup_vs_fp16: float
    estimated_ppl: float
    ppl_delta_pct: float
    within_ppl_budget: bool
    feasible: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "format_name": self.format_name,
            "effective_bits_per_weight": round(self.effective_bits_per_weight, 4),
            "weight_memory_gb": round(self.weight_memory_gb, 3),
            "kv_cache_memory_gb": round(self.kv_cache_memory_gb, 3),
            "activation_overhead_gb": round(self.activation_overhead_gb, 3),
            "total_memory_gb": round(self.total_memory_gb, 3),
            "compression_ratio": round(self.compression_ratio, 3),
            "fits_in_vram": self.fits_in_vram,
            "vram_utilization_pct": round(self.vram_utilization_pct, 2),
            "decode_step_bytes_gb": round(self.decode_step_bytes_gb, 3),
            "memory_bound_tok_per_s": round(self.memory_bound_tok_per_s, 2),
            "compute_bound_tok_per_s": round(self.compute_bound_tok_per_s, 2),
            "effective_tok_per_s": round(self.effective_tok_per_s, 2),
            "bottleneck": self.bottleneck,
            "bandwidth_speedup_vs_fp16": round(self.bandwidth_speedup_vs_fp16, 3),
            "estimated_ppl": round(self.estimated_ppl, 4),
            "ppl_delta_pct": round(self.ppl_delta_pct, 4),
            "within_ppl_budget": self.within_ppl_budget,
            "feasible": self.feasible,
        }


@dataclass(frozen=True)
class SweepReport:
    """Aggregated evaluation across quantization formats with Pareto analysis."""

    model: ModelSpec
    hardware: HardwareSpec
    workload: WorkloadSpec
    results: tuple[TradeoffMetrics, ...]
    pareto_frontier: tuple[str, ...]
    recommended_format: str | None

    def to_dict(self) -> dict[str, object]:
        return {
            "model": self.model.to_dict(),
            "hardware": self.hardware.to_dict(),
            "workload": self.workload.to_dict(),
            "results": [r.to_dict() for r in self.results],
            "pareto_frontier": list(self.pareto_frontier),
            "recommended_format": self.recommended_format,
        }


DEFAULT_FORMATS: dict[str, QuantFormat] = {
    "FP16": QuantFormat(
        name="FP16",
        weight_bits=16.0,
        group_size=None,
        scale_bits=0.0,
        dequant_overhead_factor=1.00,
        base_ppl_delta_pct=0.00,
        outlier_sensitivity=0.00,
        uses_fp8_tensor_cores=False,
    ),
    "FP8": QuantFormat(
        name="FP8",
        weight_bits=8.0,
        group_size=None,
        scale_bits=0.0,
        dequant_overhead_factor=1.04,
        base_ppl_delta_pct=0.14,
        outlier_sensitivity=0.25,
        uses_fp8_tensor_cores=True,
    ),
    "INT8": QuantFormat(
        name="INT8",
        weight_bits=8.0,
        group_size=None,
        scale_bits=0.0,
        dequant_overhead_factor=1.09,
        base_ppl_delta_pct=0.26,
        outlier_sensitivity=0.55,
        uses_fp8_tensor_cores=False,
    ),
    "INT4": QuantFormat(
        name="INT4",
        weight_bits=4.0,
        group_size=128,
        scale_bits=20.0,  # 16-bit FP16 scale + 4-bit zero-point per 128-weight group
        dequant_overhead_factor=1.20,
        base_ppl_delta_pct=1.55,
        outlier_sensitivity=1.10,
        uses_fp8_tensor_cores=False,
    ),
}

PRESET_MODELS: dict[str, ModelSpec] = {
    "llama-8b": ModelSpec(
        name="llama-8b",
        param_count_b=8.03,
        num_layers=32,
        hidden_size=4096,
        num_kv_heads=8,
        head_dim=128,
        baseline_ppl=6.14,
        outlier_factor=1.0,
    ),
    "qwen-32b": ModelSpec(
        name="qwen-32b",
        param_count_b=32.5,
        num_layers=64,
        hidden_size=5120,
        num_kv_heads=8,
        head_dim=128,
        baseline_ppl=4.85,
        outlier_factor=1.05,
    ),
    "llama-70b": ModelSpec(
        name="llama-70b",
        param_count_b=70.6,
        num_layers=80,
        hidden_size=8192,
        num_kv_heads=8,
        head_dim=128,
        baseline_ppl=3.72,
        outlier_factor=1.1,
    ),
}

PRESET_HARDWARE: dict[str, HardwareSpec] = {
    "rtx-4090-24gb": HardwareSpec(
        name="rtx-4090-24gb",
        vram_gb=24.0,
        memory_bandwidth_gbps=1008.0,
        fp16_tflops=165.0,
        fp8_tflops=330.0,
    ),
    "a100-80gb": HardwareSpec(
        name="a100-80gb",
        vram_gb=80.0,
        memory_bandwidth_gbps=2039.0,
        fp16_tflops=312.0,
        fp8_tflops=None,
    ),
    "h100-80gb": HardwareSpec(
        name="h100-80gb",
        vram_gb=80.0,
        memory_bandwidth_gbps=3350.0,
        fp16_tflops=989.0,
        fp8_tflops=1979.0,
    ),
}


def estimate_weight_memory_gb(model: ModelSpec, fmt: QuantFormat) -> float:
    """Compute weight storage in decimal gigabytes (1e9 bytes)."""
    params = model.param_count_b * 1e9
    bytes_needed = params * (fmt.effective_bits_per_weight / 8.0)
    return bytes_needed / BYTES_PER_GB


def estimate_kv_cache_gb(model: ModelSpec, workload: WorkloadSpec) -> float:
    """Compute KV cache footprint in decimal gigabytes for K and V tensors."""
    elements = (
        2
        * model.num_layers
        * model.num_kv_heads
        * model.head_dim
        * workload.context_length
        * workload.batch_size
    )
    bytes_needed = elements * (workload.kv_cache_bits / 8.0)
    return bytes_needed / BYTES_PER_GB


def estimate_activation_overhead_gb(model: ModelSpec, workload: WorkloadSpec) -> float:
    """Estimate transient decode activation buffers in decimal gigabytes.

    Accounts for residual stream, attention scratchpad, and MLP intermediate buffers
    in FP16 (2 bytes/element) for a single decode step across the active batch.
    """
    # Approx 12 * hidden_size FP16 elements per token for FFN + attention workspaces
    elements = 12 * model.hidden_size * workload.batch_size
    bytes_needed = elements * 2.0
    # Add a small fixed kernel workspace floor proportional to hidden_size
    workspace_bytes = model.hidden_size * 4096 * 2.0
    return (bytes_needed + workspace_bytes) / BYTES_PER_GB


def estimate_perplexity_delta_pct(model: ModelSpec, fmt: QuantFormat) -> float:
    """Estimate relative perplexity increase (%) from weight quantization.

    Larger models tolerate quantization noise better (empirical power-law damping),
    while models with heavier activation/weight outliers suffer larger degradation.
    Group-wise quantization with smaller groups reduces error relative to g=128.
    """
    if fmt.base_ppl_delta_pct == 0.0:
        return 0.0

    # Larger models exhibit lower relative perplexity degradation.
    scale_factor = (REFERENCE_PARAMS_B / model.param_count_b) ** 0.35
    scale_factor = max(0.35, min(2.25, scale_factor))

    # Outlier penalty relative to nominal outlier_factor == 1.0
    outlier_multiplier = 1.0 + max(0.0, model.outlier_factor - 1.0) * fmt.outlier_sensitivity

    # Group-size adjustment around 128 when group-wise quantization is used
    group_multiplier = 1.0
    if fmt.group_size is not None:
        group_multiplier = (fmt.group_size / 128.0) ** 0.25

    return fmt.base_ppl_delta_pct * scale_factor * outlier_multiplier * group_multiplier


def _compute_decode_throughput(
    model: ModelSpec,
    hardware: HardwareSpec,
    workload: WorkloadSpec,
    fmt: QuantFormat,
    weight_mem_gb: float,
    kv_mem_gb: float,
) -> tuple[float, float, float, float, str]:
    """Return (decode_step_bytes_gb, mem_bound_tps, compute_bound_tps, effective_tps, bottleneck)."""
    # Each decode step reads all model weights once plus the full active KV cache
    decode_step_bytes_gb = weight_mem_gb + kv_mem_gb
    # Memory-bound aggregate tokens/sec across the batch, adjusted for dequant overhead
    raw_mem_tps = (hardware.memory_bandwidth_gbps / decode_step_bytes_gb) * workload.batch_size
    mem_bound_tps = raw_mem_tps / fmt.dequant_overhead_factor

    # Roofline compute bound: ~2 FLOPs per parameter per generated token
    peak_tflops = (
        hardware.fp8_tflops
        if (fmt.uses_fp8_tensor_cores and hardware.fp8_tflops is not None)
        else hardware.fp16_tflops
    )
    flops_per_token = 2.0 * model.param_count_b * 1e9
    compute_bound_tps = (peak_tflops * 1e12) / flops_per_token

    if mem_bound_tps <= compute_bound_tps:
        return decode_step_bytes_gb, mem_bound_tps, compute_bound_tps, mem_bound_tps, "memory_bandwidth"
    return decode_step_bytes_gb, mem_bound_tps, compute_bound_tps, compute_bound_tps, "compute"


def evaluate_format(
    model: ModelSpec,
    hardware: HardwareSpec,
    workload: WorkloadSpec,
    fmt: QuantFormat,
    fp16_baseline_tps: float | None = None,
) -> TradeoffMetrics:
    """Evaluate memory, throughput, and perplexity tradeoffs for one quantization format."""
    fp16_weight_gb = estimate_weight_memory_gb(model, DEFAULT_FORMATS["FP16"])
    weight_mem_gb = estimate_weight_memory_gb(model, fmt)
    kv_mem_gb = estimate_kv_cache_gb(model, workload)
    act_mem_gb = estimate_activation_overhead_gb(model, workload)
    total_mem_gb = weight_mem_gb + kv_mem_gb + act_mem_gb

    compression_ratio = fp16_weight_gb / weight_mem_gb
    fits_in_vram = total_mem_gb <= hardware.usable_vram_gb
    vram_utilization_pct = (total_mem_gb / hardware.vram_gb) * 100.0

    (
        decode_step_bytes_gb,
        mem_bound_tps,
        compute_bound_tps,
        effective_tps,
        bottleneck,
    ) = _compute_decode_throughput(
        model, hardware, workload, fmt, weight_mem_gb, kv_mem_gb
    )

    if fp16_baseline_tps is None:
        _, _, _, fp16_baseline_tps, _ = _compute_decode_throughput(
            model,
            hardware,
            workload,
            DEFAULT_FORMATS["FP16"],
            fp16_weight_gb,
            kv_mem_gb,
        )

    speedup = effective_tps / fp16_baseline_tps if fp16_baseline_tps > 0 else 0.0

    ppl_delta_pct = estimate_perplexity_delta_pct(model, fmt)
    estimated_ppl = model.baseline_ppl * (1.0 + ppl_delta_pct / 100.0)
    within_ppl_budget = ppl_delta_pct <= workload.max_ppl_increase_pct
    feasible = fits_in_vram and within_ppl_budget

    return TradeoffMetrics(
        format_name=fmt.name,
        effective_bits_per_weight=fmt.effective_bits_per_weight,
        weight_memory_gb=weight_mem_gb,
        kv_cache_memory_gb=kv_mem_gb,
        activation_overhead_gb=act_mem_gb,
        total_memory_gb=total_mem_gb,
        compression_ratio=compression_ratio,
        fits_in_vram=fits_in_vram,
        vram_utilization_pct=vram_utilization_pct,
        decode_step_bytes_gb=decode_step_bytes_gb,
        memory_bound_tok_per_s=mem_bound_tps,
        compute_bound_tok_per_s=compute_bound_tps,
        effective_tok_per_s=effective_tps,
        bottleneck=bottleneck,
        bandwidth_speedup_vs_fp16=speedup,
        estimated_ppl=estimated_ppl,
        ppl_delta_pct=ppl_delta_pct,
        within_ppl_budget=within_ppl_budget,
        feasible=feasible,
    )


def compute_pareto_frontier(results: Sequence[TradeoffMetrics]) -> tuple[str, ...]:
    """Return format names on the Pareto frontier maximizing throughput and minimizing PPL delta."""
    frontier: list[TradeoffMetrics] = []
    for candidate in results:
        dominated = False
        for other in results:
            if other.format_name == candidate.format_name:
                continue
            no_worse = (
                other.effective_tok_per_s >= candidate.effective_tok_per_s
                and other.ppl_delta_pct <= candidate.ppl_delta_pct
            )
            strictly_better = (
                other.effective_tok_per_s > candidate.effective_tok_per_s
                or other.ppl_delta_pct < candidate.ppl_delta_pct
            )
            if no_worse and strictly_better:
                dominated = True
                break
        if not dominated:
            frontier.append(candidate)

    frontier.sort(key=lambda item: (item.ppl_delta_pct, -item.effective_tok_per_s, item.format_name))
    return tuple(item.format_name for item in frontier)


def evaluate_sweep(
    model: ModelSpec,
    hardware: HardwareSpec,
    workload: WorkloadSpec,
    formats: Iterable[QuantFormat] | None = None,
) -> SweepReport:
    """Run a full quantization tradeoff sweep and select the best feasible format."""
    fmt_list = list(formats) if formats is not None else list(DEFAULT_FORMATS.values())
    if not fmt_list:
        raise ValueError("formats must contain at least one QuantFormat")

    fp16_weight_gb = estimate_weight_memory_gb(model, DEFAULT_FORMATS["FP16"])
    kv_mem_gb = estimate_kv_cache_gb(model, workload)
    _, _, _, fp16_baseline_tps, _ = _compute_decode_throughput(
        model,
        hardware,
        workload,
        DEFAULT_FORMATS["FP16"],
        fp16_weight_gb,
        kv_mem_gb,
    )

    evaluated = tuple(
        evaluate_format(model, hardware, workload, fmt, fp16_baseline_tps=fp16_baseline_tps)
        for fmt in fmt_list
    )
    pareto = compute_pareto_frontier(evaluated)

    feasible_items = [item for item in evaluated if item.feasible]
    if feasible_items:
        best = max(
            feasible_items,
            key=lambda item: (item.effective_tok_per_s, -item.ppl_delta_pct, -item.total_memory_gb),
        )
        recommended: str | None = best.format_name
    else:
        recommended = None

    return SweepReport(
        model=model,
        hardware=hardware,
        workload=workload,
        results=evaluated,
        pareto_frontier=pareto,
        recommended_format=recommended,
    )


def max_feasible_batch_size(
    model: ModelSpec,
    hardware: HardwareSpec,
    fmt: QuantFormat,
    context_length: int = 2048,
    kv_cache_bits: float = 16.0,
) -> int:
    """Compute the largest batch size that fits within usable VRAM for a given format."""
    if context_length <= 0:
        raise ValueError("context_length must be positive")
    if kv_cache_bits <= 0 or kv_cache_bits > 32:
        raise ValueError("kv_cache_bits must be in (0, 32]")

    weight_gb = estimate_weight_memory_gb(model, fmt)
    fixed_workspace_gb = (model.hidden_size * 4096 * 2.0) / BYTES_PER_GB
    remaining_gb = hardware.usable_vram_gb - weight_gb - fixed_workspace_gb
    if remaining_gb <= 0:
        return 0

    single_workload = WorkloadSpec(
        batch_size=1,
        context_length=context_length,
        kv_cache_bits=kv_cache_bits,
    )
    per_batch_kv_gb = estimate_kv_cache_gb(model, single_workload)
    per_batch_act_gb = (12 * model.hidden_size * 2.0) / BYTES_PER_GB
    per_batch_gb = per_batch_kv_gb + per_batch_act_gb
    if per_batch_gb <= 0:
        return 0
    return int(remaining_gb // per_batch_gb)
