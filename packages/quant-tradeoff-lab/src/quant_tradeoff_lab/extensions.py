"""Production extensions for quant-tradeoff-lab:
- Per-layer mixed-precision sensitivity modeling (e.g., FP8 attention + INT4 FFN)
- Analytical roofline bandwidth-vs-compute crossover calculator
- VRAM-constrained auto-selector across uniform and mixed-precision plans
- Deterministic scale/stress benchmark harness
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import dataclass
from typing import Iterable, Sequence

from .core import (
    BYTES_PER_GB,
    DEFAULT_FORMATS,
    PRESET_HARDWARE,
    PRESET_MODELS,
    HardwareSpec,
    ModelSpec,
    QuantFormat,
    WorkloadSpec,
    _compute_decode_throughput,
    estimate_activation_overhead_gb,
    estimate_kv_cache_gb,
    estimate_perplexity_delta_pct,
    estimate_weight_memory_gb,
    evaluate_format,
    evaluate_sweep,
)


@dataclass(frozen=True)
class LayerSensitivity:
    """Quantization sensitivity weights for a single transformer layer."""

    layer_index: int
    attention_sensitivity: float
    ffn_sensitivity: float

    def __post_init__(self) -> None:
        if self.layer_index < 0:
            raise ValueError("layer_index must be non-negative")
        if self.attention_sensitivity <= 0:
            raise ValueError("attention_sensitivity must be positive")
        if self.ffn_sensitivity <= 0:
            raise ValueError("ffn_sensitivity must be positive")


@dataclass(frozen=True)
class LayerQuantAssignment:
    """Per-layer quantization format assignment for attention and FFN blocks."""

    layer_index: int
    attention_format: QuantFormat
    ffn_format: QuantFormat
    attention_sensitivity: float = 1.0
    ffn_sensitivity: float = 1.0

    def __post_init__(self) -> None:
        if self.layer_index < 0:
            raise ValueError("layer_index must be non-negative")
        if self.attention_sensitivity <= 0:
            raise ValueError("attention_sensitivity must be positive")
        if self.ffn_sensitivity <= 0:
            raise ValueError("ffn_sensitivity must be positive")


@dataclass(frozen=True)
class MixedPrecisionPlan:
    """Per-layer mixed-precision quantization plan across a transformer."""

    name: str
    layers: tuple[LayerQuantAssignment, ...]
    attention_param_fraction: float = 0.28
    ffn_param_fraction: float = 0.72

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("MixedPrecisionPlan.name must be a non-empty string")
        if not self.layers:
            raise ValueError("MixedPrecisionPlan.layers must be non-empty")
        if self.attention_param_fraction <= 0 or self.ffn_param_fraction <= 0:
            raise ValueError("attention_param_fraction and ffn_param_fraction must be positive")
        if abs((self.attention_param_fraction + self.ffn_param_fraction) - 1.0) > 1e-6:
            raise ValueError("attention_param_fraction + ffn_param_fraction must equal 1.0")

    @property
    def effective_bits_per_weight(self) -> float:
        total = 0.0
        for layer in self.layers:
            total += (
                self.attention_param_fraction * layer.attention_format.effective_bits_per_weight
                + self.ffn_param_fraction * layer.ffn_format.effective_bits_per_weight
            )
        return total / len(self.layers)

    @property
    def attention_avg_bits(self) -> float:
        return sum(layer.attention_format.effective_bits_per_weight for layer in self.layers) / len(
            self.layers
        )

    @property
    def ffn_avg_bits(self) -> float:
        return sum(layer.ffn_format.effective_bits_per_weight for layer in self.layers) / len(
            self.layers
        )

    @property
    def effective_dequant_overhead(self) -> float:
        total = 0.0
        for layer in self.layers:
            total += (
                self.attention_param_fraction * layer.attention_format.dequant_overhead_factor
                + self.ffn_param_fraction * layer.ffn_format.dequant_overhead_factor
            )
        return total / len(self.layers)

    @property
    def fp8_compute_fraction(self) -> float:
        total = 0.0
        for layer in self.layers:
            if layer.attention_format.uses_fp8_tensor_cores:
                total += self.attention_param_fraction
            if layer.ffn_format.uses_fp8_tensor_cores:
                total += self.ffn_param_fraction
        return total / len(self.layers)


@dataclass(frozen=True)
class MixedPrecisionMetrics:
    """Evaluated memory, throughput, and sensitivity-weighted quality metrics for a mixed plan."""

    plan_name: str
    effective_bits_per_weight: float
    attention_avg_bits: float
    ffn_avg_bits: float
    fp8_compute_fraction: float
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
    top_sensitive_layers: tuple[dict[str, object], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "plan_name": self.plan_name,
            "effective_bits_per_weight": round(self.effective_bits_per_weight, 4),
            "attention_avg_bits": round(self.attention_avg_bits, 4),
            "ffn_avg_bits": round(self.ffn_avg_bits, 4),
            "fp8_compute_fraction": round(self.fp8_compute_fraction, 4),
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
            "top_sensitive_layers": list(self.top_sensitive_layers),
        }


@dataclass(frozen=True)
class RooflineCrossover:
    """Analytical bandwidth-vs-compute roofline crossover analysis."""

    config_name: str
    weight_memory_gb: float
    kv_per_request_gb: float
    peak_tflops: float
    ridge_arithmetic_intensity: float
    current_batch_size: int
    current_arithmetic_intensity: float
    current_bottleneck: str
    crossover_batch_size: float | None
    crossover_batch_size_ceil: int | None
    kv_bandwidth_saturated: bool
    max_vram_batch_size: int
    reaches_compute_before_oom: bool
    effective_regime_at_max_batch: str

    def to_dict(self) -> dict[str, object]:
        return {
            "config_name": self.config_name,
            "weight_memory_gb": round(self.weight_memory_gb, 3),
            "kv_per_request_gb": round(self.kv_per_request_gb, 4),
            "peak_tflops": round(self.peak_tflops, 2),
            "ridge_arithmetic_intensity": round(self.ridge_arithmetic_intensity, 2),
            "current_batch_size": self.current_batch_size,
            "current_arithmetic_intensity": round(self.current_arithmetic_intensity, 2),
            "current_bottleneck": self.current_bottleneck,
            "crossover_batch_size": (
                round(self.crossover_batch_size, 2)
                if self.crossover_batch_size is not None
                else None
            ),
            "crossover_batch_size_ceil": self.crossover_batch_size_ceil,
            "kv_bandwidth_saturated": self.kv_bandwidth_saturated,
            "max_vram_batch_size": self.max_vram_batch_size,
            "reaches_compute_before_oom": self.reaches_compute_before_oom,
            "effective_regime_at_max_batch": self.effective_regime_at_max_batch,
        }


@dataclass(frozen=True)
class CandidateSummary:
    """Normalized summary for a uniform or mixed-precision candidate in auto-selection."""

    name: str
    kind: str  # "uniform" or "mixed"
    effective_bits_per_weight: float
    total_memory_gb: float
    effective_tok_per_s: float
    ppl_delta_pct: float
    fits_vram_budget: bool
    within_ppl_budget: bool
    feasible: bool
    bottleneck: str

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "kind": self.kind,
            "effective_bits_per_weight": round(self.effective_bits_per_weight, 4),
            "total_memory_gb": round(self.total_memory_gb, 3),
            "effective_tok_per_s": round(self.effective_tok_per_s, 2),
            "ppl_delta_pct": round(self.ppl_delta_pct, 4),
            "fits_vram_budget": self.fits_vram_budget,
            "within_ppl_budget": self.within_ppl_budget,
            "feasible": self.feasible,
            "bottleneck": self.bottleneck,
        }


@dataclass(frozen=True)
class AutoSelectResult:
    """Result of VRAM-constrained and quality-constrained quantization auto-selection."""

    model_name: str
    hardware_name: str
    objective: str
    vram_budget_gb: float
    max_ppl_increase_pct: float
    selected_name: str | None
    selected_kind: str | None
    feasible: bool
    candidates: tuple[CandidateSummary, ...]
    pareto_frontier: tuple[str, ...]
    crossover_for_selected: RooflineCrossover | None
    fallback_vram_candidate: str | None
    failure_reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "model_name": self.model_name,
            "hardware_name": self.hardware_name,
            "objective": self.objective,
            "vram_budget_gb": round(self.vram_budget_gb, 3),
            "max_ppl_increase_pct": self.max_ppl_increase_pct,
            "selected_name": self.selected_name,
            "selected_kind": self.selected_kind,
            "feasible": self.feasible,
            "candidates": [c.to_dict() for c in self.candidates],
            "pareto_frontier": list(self.pareto_frontier),
            "crossover_for_selected": (
                self.crossover_for_selected.to_dict()
                if self.crossover_for_selected is not None
                else None
            ),
            "fallback_vram_candidate": self.fallback_vram_candidate,
            "failure_reasons": list(self.failure_reasons),
        }


def build_default_layer_sensitivities(model: ModelSpec) -> tuple[LayerSensitivity, ...]:
    """Generate a deterministic U-shaped per-layer quantization sensitivity profile.

    Early and final transformer layers exhibit higher sensitivity to quantization noise
    (activation outliers and output-projection amplification), and attention projections
    are more sensitive than FFN projections.
    """
    n = model.num_layers
    if n == 1:
        return (LayerSensitivity(layer_index=0, attention_sensitivity=1.35, ffn_sensitivity=0.85),)

    profiles: list[LayerSensitivity] = []
    denom = float(n - 1)
    for i in range(n):
        pos = i / denom
        edge_weight = (2.0 * pos - 1.0) ** 4  # 1.0 at first/last layer, ~0.0 in middle
        attn_sens = 1.25 + 0.65 * edge_weight
        ffn_sens = 0.78 + 0.32 * edge_weight
        profiles.append(
            LayerSensitivity(
                layer_index=i,
                attention_sensitivity=attn_sens,
                ffn_sensitivity=ffn_sens,
            )
        )
    return tuple(profiles)


def build_mixed_precision_plan(
    model: ModelSpec,
    *,
    name: str = "MIXED_FP8_ATTN_INT4_FFN",
    attention_format: QuantFormat | None = None,
    ffn_format: QuantFormat | None = None,
    sensitive_edge_layers: int = 0,
    edge_format: QuantFormat | None = None,
    attention_param_fraction: float = 0.28,
    sensitivities: Sequence[LayerSensitivity] | None = None,
) -> MixedPrecisionPlan:
    """Construct a per-layer mixed-precision plan (default: FP8 attention + INT4 FFN)."""
    if sensitive_edge_layers < 0:
        raise ValueError("sensitive_edge_layers must be non-negative")
    if not (0.0 < attention_param_fraction < 1.0):
        raise ValueError("attention_param_fraction must be in (0, 1)")

    attn_fmt = attention_format if attention_format is not None else DEFAULT_FORMATS["FP8"]
    ffn_fmt = ffn_format if ffn_format is not None else DEFAULT_FORMATS["INT4"]
    edge_fmt = edge_format if edge_format is not None else DEFAULT_FORMATS["FP16"]

    if sensitivities is None:
        layer_sens = build_default_layer_sensitivities(model)
    else:
        if len(sensitivities) != model.num_layers:
            raise ValueError(
                f"Expected {model.num_layers} layer sensitivities, got {len(sensitivities)}"
            )
        layer_sens = tuple(sensitivities)

    assignments: list[LayerQuantAssignment] = []
    n = model.num_layers
    for idx, sens in enumerate(layer_sens):
        is_edge = sensitive_edge_layers > 0 and (
            idx < sensitive_edge_layers or idx >= n - sensitive_edge_layers
        )
        assignments.append(
            LayerQuantAssignment(
                layer_index=idx,
                attention_format=edge_fmt if is_edge else attn_fmt,
                ffn_format=edge_fmt if is_edge else ffn_fmt,
                attention_sensitivity=sens.attention_sensitivity,
                ffn_sensitivity=sens.ffn_sensitivity,
            )
        )

    return MixedPrecisionPlan(
        name=name,
        layers=tuple(assignments),
        attention_param_fraction=attention_param_fraction,
        ffn_param_fraction=1.0 - attention_param_fraction,
    )


def _effective_peak_tflops(hardware: HardwareSpec, fp8_fraction: float) -> float:
    """Compute Amdahl-blended peak TFLOPS for mixed FP8/FP16 tensor-core execution."""
    if hardware.fp8_tflops is None or fp8_fraction <= 0.0:
        return hardware.fp16_tflops
    if fp8_fraction >= 1.0:
        return hardware.fp8_tflops
    inv_tflops = (fp8_fraction / hardware.fp8_tflops) + ((1.0 - fp8_fraction) / hardware.fp16_tflops)
    return 1.0 / inv_tflops


def evaluate_mixed_precision(
    model: ModelSpec,
    hardware: HardwareSpec,
    workload: WorkloadSpec,
    plan: MixedPrecisionPlan,
    fp16_baseline_tps: float | None = None,
) -> MixedPrecisionMetrics:
    """Evaluate memory, roofline throughput, and sensitivity-weighted PPL for a mixed plan."""
    if len(plan.layers) != model.num_layers:
        raise ValueError(
            f"Plan layer count ({len(plan.layers)}) does not match model.num_layers ({model.num_layers})"
        )

    fp16_weight_gb = estimate_weight_memory_gb(model, DEFAULT_FORMATS["FP16"])
    params = model.param_count_b * 1e9
    weight_mem_gb = (params * (plan.effective_bits_per_weight / 8.0)) / BYTES_PER_GB
    kv_mem_gb = estimate_kv_cache_gb(model, workload)
    act_mem_gb = estimate_activation_overhead_gb(model, workload)
    total_mem_gb = weight_mem_gb + kv_mem_gb + act_mem_gb

    compression_ratio = fp16_weight_gb / weight_mem_gb
    fits_in_vram = total_mem_gb <= hardware.usable_vram_gb
    vram_utilization_pct = (total_mem_gb / hardware.vram_gb) * 100.0

    # Decode step reads all weights + full KV cache
    decode_step_bytes_gb = weight_mem_gb + kv_mem_gb
    raw_mem_tps = (hardware.memory_bandwidth_gbps / decode_step_bytes_gb) * workload.batch_size
    mem_bound_tps = raw_mem_tps / plan.effective_dequant_overhead

    peak_tflops = _effective_peak_tflops(hardware, plan.fp8_compute_fraction)
    flops_per_token = 2.0 * params
    compute_bound_tps = (peak_tflops * 1e12) / flops_per_token

    if mem_bound_tps <= compute_bound_tps:
        effective_tps = mem_bound_tps
        bottleneck = "memory_bandwidth"
    else:
        effective_tps = compute_bound_tps
        bottleneck = "compute"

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

    # Sensitivity-weighted per-layer perplexity delta
    # Cache per-format deltas to avoid redundant computation across layers.
    fmt_delta_cache: dict[QuantFormat, float] = {}
    total_sens_weight = 0.0
    layer_raw_contribs: list[tuple[int, float, str, str]] = []

    for layer in plan.layers:
        if layer.attention_format not in fmt_delta_cache:
            fmt_delta_cache[layer.attention_format] = estimate_perplexity_delta_pct(
                model, layer.attention_format
            )
        if layer.ffn_format not in fmt_delta_cache:
            fmt_delta_cache[layer.ffn_format] = estimate_perplexity_delta_pct(
                model, layer.ffn_format
            )

        attn_w = plan.attention_param_fraction * layer.attention_sensitivity
        ffn_w = plan.ffn_param_fraction * layer.ffn_sensitivity
        total_sens_weight += attn_w + ffn_w
        contrib = (
            attn_w * fmt_delta_cache[layer.attention_format]
            + ffn_w * fmt_delta_cache[layer.ffn_format]
        )
        layer_raw_contribs.append(
            (layer.layer_index, contrib, layer.attention_format.name, layer.ffn_format.name)
        )

    ppl_delta_pct = sum(item[1] for item in layer_raw_contribs) / total_sens_weight
    estimated_ppl = model.baseline_ppl * (1.0 + ppl_delta_pct / 100.0)
    within_ppl_budget = ppl_delta_pct <= workload.max_ppl_increase_pct
    feasible = fits_in_vram and within_ppl_budget

    # Top-3 layers contributing most to perplexity degradation
    sorted_layers = sorted(layer_raw_contribs, key=lambda x: (-x[1], x[0]))[:3]
    top_sensitive = tuple(
        {
            "layer_index": idx,
            "attention_format": attn_name,
            "ffn_format": ffn_name,
            "ppl_delta_contribution_pct": round(raw / total_sens_weight, 5),
        }
        for idx, raw, attn_name, ffn_name in sorted_layers
    )

    return MixedPrecisionMetrics(
        plan_name=plan.name,
        effective_bits_per_weight=plan.effective_bits_per_weight,
        attention_avg_bits=plan.attention_avg_bits,
        ffn_avg_bits=plan.ffn_avg_bits,
        fp8_compute_fraction=plan.fp8_compute_fraction,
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
        top_sensitive_layers=top_sensitive,
    )


def compute_roofline_crossover(
    model: ModelSpec,
    hardware: HardwareSpec,
    config: QuantFormat | MixedPrecisionPlan,
    *,
    context_length: int = 2048,
    kv_cache_bits: float = 16.0,
    batch_size: int = 1,
) -> RooflineCrossover:
    """Compute exact batch size where decode transitions from memory-bound to compute-bound.

    Solves:
        (BW * B) / ((W_gb + B * KV_1_gb) * dequant_overhead) = compute_bound_tps
    for B. If KV reads alone saturate memory bandwidth (BW <= compute_bound_tps * D * KV_1_gb),
    no finite crossover exists and decode remains memory-bandwidth bound at all batch sizes.
    """
    if context_length <= 0:
        raise ValueError("context_length must be positive")
    if kv_cache_bits <= 0 or kv_cache_bits > 32:
        raise ValueError("kv_cache_bits must be in (0, 32]")
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")

    params = model.param_count_b * 1e9
    if isinstance(config, MixedPrecisionPlan):
        if len(config.layers) != model.num_layers:
            raise ValueError(
                f"Plan layer count ({len(config.layers)}) does not match model.num_layers ({model.num_layers})"
            )
        config_name = config.name
        weight_gb = (params * (config.effective_bits_per_weight / 8.0)) / BYTES_PER_GB
        dequant_overhead = config.effective_dequant_overhead
        peak_tflops = _effective_peak_tflops(hardware, config.fp8_compute_fraction)
    else:
        config_name = config.name
        weight_gb = estimate_weight_memory_gb(model, config)
        dequant_overhead = config.dequant_overhead_factor
        peak_tflops = (
            hardware.fp8_tflops
            if (config.uses_fp8_tensor_cores and hardware.fp8_tflops is not None)
            else hardware.fp16_tflops
        )

    single_workload = WorkloadSpec(
        batch_size=1,
        context_length=context_length,
        kv_cache_bits=kv_cache_bits,
    )
    kv_per_req_gb = estimate_kv_cache_gb(model, single_workload)
    flops_per_token = 2.0 * params
    compute_bound_tps = (peak_tflops * 1e12) / flops_per_token

    # Hardware ridge point in FLOPs / byte
    ridge_ai = (peak_tflops * 1e12) / (hardware.memory_bandwidth_gbps * 1e9)

    # Current batch arithmetic intensity (accounting for dequant overhead on effective bytes)
    current_step_bytes_gb = weight_gb + batch_size * kv_per_req_gb
    current_ai = (flops_per_token * batch_size) / (
        current_step_bytes_gb * BYTES_PER_GB * dequant_overhead
    )
    current_mem_tps = (
        (hardware.memory_bandwidth_gbps / current_step_bytes_gb) * batch_size / dequant_overhead
    )
    current_bottleneck = "memory_bandwidth" if current_mem_tps <= compute_bound_tps else "compute"

    # Analytical crossover batch size
    denom = hardware.memory_bandwidth_gbps - (compute_bound_tps * dequant_overhead * kv_per_req_gb)
    if denom <= 0.0:
        crossover_b: float | None = None
        crossover_b_ceil: int | None = None
        kv_saturated = True
    else:
        crossover_b = (compute_bound_tps * dequant_overhead * weight_gb) / denom
        crossover_b_ceil = math.ceil(crossover_b)
        kv_saturated = False

    # Compute max feasible batch size in VRAM for this config
    fixed_workspace_gb = (model.hidden_size * 4096 * 2.0) / BYTES_PER_GB
    remaining_gb = hardware.usable_vram_gb - weight_gb - fixed_workspace_gb
    per_batch_act_gb = (12 * model.hidden_size * 2.0) / BYTES_PER_GB
    per_batch_gb = kv_per_req_gb + per_batch_act_gb
    if remaining_gb <= 0 or per_batch_gb <= 0:
        max_vram_batch = 0
    else:
        max_vram_batch = int(remaining_gb // per_batch_gb)

    reaches_compute = (
        crossover_b_ceil is not None
        and max_vram_batch > 0
        and crossover_b_ceil <= max_vram_batch
    )
    regime_at_max = "compute" if reaches_compute else "memory_bandwidth"

    return RooflineCrossover(
        config_name=config_name,
        weight_memory_gb=weight_gb,
        kv_per_request_gb=kv_per_req_gb,
        peak_tflops=peak_tflops,
        ridge_arithmetic_intensity=ridge_ai,
        current_batch_size=batch_size,
        current_arithmetic_intensity=current_ai,
        current_bottleneck=current_bottleneck,
        crossover_batch_size=crossover_b,
        crossover_batch_size_ceil=crossover_b_ceil,
        kv_bandwidth_saturated=kv_saturated,
        max_vram_batch_size=max_vram_batch,
        reaches_compute_before_oom=reaches_compute,
        effective_regime_at_max_batch=regime_at_max,
    )


def _pareto_over_candidates(candidates: Sequence[CandidateSummary]) -> tuple[str, ...]:
    frontier: list[CandidateSummary] = []
    for cand in candidates:
        dominated = False
        for other in candidates:
            if other.name == cand.name:
                continue
            no_worse = (
                other.effective_tok_per_s >= cand.effective_tok_per_s
                and other.ppl_delta_pct <= cand.ppl_delta_pct
            )
            strictly_better = (
                other.effective_tok_per_s > cand.effective_tok_per_s
                or other.ppl_delta_pct < cand.ppl_delta_pct
            )
            if no_worse and strictly_better:
                dominated = True
                break
        if not dominated:
            frontier.append(cand)
    frontier.sort(key=lambda c: (c.ppl_delta_pct, -c.effective_tok_per_s, c.name))
    return tuple(c.name for c in frontier)


def auto_select_quant_config(
    model: ModelSpec,
    hardware: HardwareSpec,
    workload: WorkloadSpec,
    *,
    candidate_formats: Iterable[QuantFormat] | None = None,
    include_mixed_precision: bool = True,
    vram_headroom_gb: float = 0.0,
    objective: str = "throughput",
) -> AutoSelectResult:
    """Select the optimal uniform or mixed-precision quantization plan under VRAM and PPL budgets."""
    if vram_headroom_gb < 0:
        raise ValueError("vram_headroom_gb must be non-negative")
    vram_budget_gb = hardware.usable_vram_gb - vram_headroom_gb
    if vram_budget_gb <= 0:
        raise ValueError("vram_headroom_gb leaves no positive VRAM budget")
    if objective not in {"throughput", "quality", "balanced"}:
        raise ValueError("objective must be one of 'throughput', 'quality', or 'balanced'")

    fmt_list = (
        list(candidate_formats)
        if candidate_formats is not None
        else list(DEFAULT_FORMATS.values())
    )
    if not fmt_list and not include_mixed_precision:
        raise ValueError("At least one uniform format or mixed-precision plan must be enabled")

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

    summaries: list[CandidateSummary] = []
    config_lookup: dict[str, QuantFormat | MixedPrecisionPlan] = {}

    for fmt in fmt_list:
        m = evaluate_format(model, hardware, workload, fmt, fp16_baseline_tps=fp16_baseline_tps)
        fits_budget = m.total_memory_gb <= vram_budget_gb
        summaries.append(
            CandidateSummary(
                name=fmt.name,
                kind="uniform",
                effective_bits_per_weight=m.effective_bits_per_weight,
                total_memory_gb=m.total_memory_gb,
                effective_tok_per_s=m.effective_tok_per_s,
                ppl_delta_pct=m.ppl_delta_pct,
                fits_vram_budget=fits_budget,
                within_ppl_budget=m.within_ppl_budget,
                feasible=fits_budget and m.within_ppl_budget,
                bottleneck=m.bottleneck,
            )
        )
        config_lookup[fmt.name] = fmt

    if include_mixed_precision:
        edge_layers = 2 if model.num_layers >= 8 else (1 if model.num_layers >= 4 else 0)
        mixed_plans: list[MixedPrecisionPlan] = [
            build_mixed_precision_plan(
                model,
                name="MIXED_FP8_ATTN_INT4_FFN",
                attention_format=DEFAULT_FORMATS["FP8"],
                ffn_format=DEFAULT_FORMATS["INT4"],
                sensitive_edge_layers=0,
            ),
            build_mixed_precision_plan(
                model,
                name="MIXED_FP16_ATTN_INT4_FFN",
                attention_format=DEFAULT_FORMATS["FP16"],
                ffn_format=DEFAULT_FORMATS["INT4"],
                sensitive_edge_layers=0,
            ),
            build_mixed_precision_plan(
                model,
                name="MIXED_FP16_ATTN_FP8_FFN",
                attention_format=DEFAULT_FORMATS["FP16"],
                ffn_format=DEFAULT_FORMATS["FP8"],
                sensitive_edge_layers=0,
            ),
        ]
        if edge_layers > 0:
            mixed_plans.append(
                build_mixed_precision_plan(
                    model,
                    name="MIXED_FP16_EDGE_FP8_ATTN_INT4_FFN",
                    attention_format=DEFAULT_FORMATS["FP8"],
                    ffn_format=DEFAULT_FORMATS["INT4"],
                    sensitive_edge_layers=edge_layers,
                    edge_format=DEFAULT_FORMATS["FP16"],
                )
            )

        for plan in mixed_plans:
            mm = evaluate_mixed_precision(
                model, hardware, workload, plan, fp16_baseline_tps=fp16_baseline_tps
            )
            fits_budget = mm.total_memory_gb <= vram_budget_gb
            summaries.append(
                CandidateSummary(
                    name=plan.name,
                    kind="mixed",
                    effective_bits_per_weight=mm.effective_bits_per_weight,
                    total_memory_gb=mm.total_memory_gb,
                    effective_tok_per_s=mm.effective_tok_per_s,
                    ppl_delta_pct=mm.ppl_delta_pct,
                    fits_vram_budget=fits_budget,
                    within_ppl_budget=mm.within_ppl_budget,
                    feasible=fits_budget and mm.within_ppl_budget,
                    bottleneck=mm.bottleneck,
                )
            )
            config_lookup[plan.name] = plan

    pareto = _pareto_over_candidates(summaries)
    feasible_candidates = [c for c in summaries if c.feasible]

    if feasible_candidates:
        if objective == "throughput":
            winner = max(
                feasible_candidates,
                key=lambda c: (c.effective_tok_per_s, -c.ppl_delta_pct, -c.total_memory_gb),
            )
        elif objective == "quality":
            winner = min(
                feasible_candidates,
                key=lambda c: (c.ppl_delta_pct, -c.effective_tok_per_s, c.total_memory_gb),
            )
        else:  # balanced
            winner = max(
                feasible_candidates,
                key=lambda c: (
                    c.effective_tok_per_s / (1.0 + c.ppl_delta_pct),
                    -c.ppl_delta_pct,
                    -c.total_memory_gb,
                ),
            )

        crossover = compute_roofline_crossover(
            model,
            hardware,
            config_lookup[winner.name],
            context_length=workload.context_length,
            kv_cache_bits=workload.kv_cache_bits,
            batch_size=workload.batch_size,
        )
        return AutoSelectResult(
            model_name=model.name,
            hardware_name=hardware.name,
            objective=objective,
            vram_budget_gb=vram_budget_gb,
            max_ppl_increase_pct=workload.max_ppl_increase_pct,
            selected_name=winner.name,
            selected_kind=winner.kind,
            feasible=True,
            candidates=tuple(summaries),
            pareto_frontier=pareto,
            crossover_for_selected=crossover,
            fallback_vram_candidate=winner.name,
            failure_reasons=(),
        )

    # No candidate satisfied both VRAM and PPL budgets: gather diagnostics
    vram_fitting = [c for c in summaries if c.fits_vram_budget]
    ppl_fitting = [c for c in summaries if c.within_ppl_budget]
    reasons: list[str] = []
    if not vram_fitting:
        min_mem = min(c.total_memory_gb for c in summaries)
        reasons.append(
            f"All {len(summaries)} candidates exceed VRAM budget ({vram_budget_gb:.2f} GB; smallest is {min_mem:.2f} GB)."
        )
    if not ppl_fitting:
        min_ppl = min(c.ppl_delta_pct for c in summaries)
        reasons.append(
            f"All {len(summaries)} candidates exceed PPL budget ({workload.max_ppl_increase_pct:.3f}%; lowest is {min_ppl:.3f}%)."
        )
    if vram_fitting and ppl_fitting:
        reasons.append(
            "No single candidate simultaneously satisfies both the VRAM budget and the perplexity budget."
        )

    fallback = (
        min(vram_fitting, key=lambda c: (c.ppl_delta_pct, -c.effective_tok_per_s)).name
        if vram_fitting
        else None
    )

    return AutoSelectResult(
        model_name=model.name,
        hardware_name=hardware.name,
        objective=objective,
        vram_budget_gb=vram_budget_gb,
        max_ppl_increase_pct=workload.max_ppl_increase_pct,
        selected_name=None,
        selected_kind=None,
        feasible=False,
        candidates=tuple(summaries),
        pareto_frontier=pareto,
        crossover_for_selected=None,
        fallback_vram_candidate=fallback,
        failure_reasons=tuple(reasons),
    )


def run_benchmark(iterations: int = 10) -> dict[str, object]:
    """Run a fast, deterministic scale/stress benchmark across all presets and extensions."""
    if iterations <= 0:
        raise ValueError("iterations must be positive")

    scenarios = [
        (PRESET_MODELS["llama-8b"], PRESET_HARDWARE["rtx-4090-24gb"], WorkloadSpec(batch_size=4, context_length=2048, max_ppl_increase_pct=1.0)),
        (PRESET_MODELS["qwen-32b"], PRESET_HARDWARE["a100-80gb"], WorkloadSpec(batch_size=8, context_length=4096, max_ppl_increase_pct=0.8)),
        (PRESET_MODELS["llama-70b"], PRESET_HARDWARE["h100-80gb"], WorkloadSpec(batch_size=16, context_length=4096, max_ppl_increase_pct=0.65)),
    ]

    # Pre-build mixed plans once per model to measure steady-state evaluation throughput
    mixed_plans = {
        model.name: build_mixed_precision_plan(
            model,
            name="MIXED_FP8_ATTN_INT4_FFN",
            attention_format=DEFAULT_FORMATS["FP8"],
            ffn_format=DEFAULT_FORMATS["INT4"],
            sensitive_edge_layers=2,
        )
        for model, _, _ in scenarios
    }

    t0 = time.perf_counter()
    total_evals = 0
    last_receipts: list[dict[str, object]] = []

    for i in range(iterations):
        batch_receipts: list[dict[str, object]] = []
        for model, hw, workload in scenarios:
            sweep = evaluate_sweep(model, hw, workload)
            mixed = evaluate_mixed_precision(model, hw, workload, mixed_plans[model.name])
            crossover = compute_roofline_crossover(
                model,
                hw,
                mixed_plans[model.name],
                context_length=workload.context_length,
                kv_cache_bits=workload.kv_cache_bits,
                batch_size=workload.batch_size,
            )
            auto = auto_select_quant_config(model, hw, workload, objective="throughput")
            total_evals += 4
            if i == iterations - 1:
                batch_receipts.append(
                    {
                        "model": model.name,
                        "hardware": hw.name,
                        "uniform_recommended": sweep.recommended_format,
                        "mixed_ppl_delta_pct": round(mixed.ppl_delta_pct, 4),
                        "mixed_tok_per_s": round(mixed.effective_tok_per_s, 2),
                        "crossover_batch_size_ceil": crossover.crossover_batch_size_ceil,
                        "reaches_compute_before_oom": crossover.reaches_compute_before_oom,
                        "auto_selected": auto.selected_name,
                        "auto_selected_kind": auto.selected_kind,
                    }
                )
        if i == iterations - 1:
            last_receipts = batch_receipts

    elapsed_s = max(time.perf_counter() - t0, 1e-9)
    elapsed_ms = elapsed_s * 1000.0
    checksum = hashlib.sha256(
        json.dumps(last_receipts, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]

    return {
        "benchmark": "quant_tradeoff_lab_scale_bench",
        "iterations": iterations,
        "scenarios_per_iteration": len(scenarios),
        "total_evaluations": total_evals,
        "elapsed_ms": round(elapsed_ms, 3),
        "evals_per_sec": round(total_evals / elapsed_s, 1),
        "deterministic_checksum": checksum,
        "sample_receipts": last_receipts,
    }
