"""Core roofline model calculations, hardware presets, and kernel estimators."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Sequence


def _validate_positive(name: str, value: float) -> None:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    if math.isnan(value) or math.isinf(value) or value <= 0:
        raise ValueError(f"{name} must be a finite positive number, got {value}")


def _validate_positive_int(name: str, value: int) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"{name} must be a positive integer, got {value}")


@dataclass(frozen=True)
class HardwareSpec:
    """Accelerator hardware roofline specification.

    Attributes:
        name: Human-readable accelerator name.
        peak_tflops: Peak compute throughput in TFLOP/s (1e12 FLOP/s).
        memory_bandwidth_gbs: Peak off-chip HBM/DRAM bandwidth in GB/s (1e9 B/s).
        precision: Numeric format for the quoted peak throughput (e.g. "bf16").
        sram_bandwidth_gbs: Optional on-chip SRAM/cache bandwidth in GB/s.
    """

    name: str
    peak_tflops: float
    memory_bandwidth_gbs: float
    precision: str = "bf16"
    sram_bandwidth_gbs: float | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        _validate_positive("peak_tflops", self.peak_tflops)
        _validate_positive("memory_bandwidth_gbs", self.memory_bandwidth_gbs)
        if not self.precision or not self.precision.strip():
            raise ValueError("precision must be a non-empty string")
        if self.sram_bandwidth_gbs is not None:
            _validate_positive("sram_bandwidth_gbs", self.sram_bandwidth_gbs)

    @property
    def peak_gflops(self) -> float:
        """Peak compute throughput in GFLOP/s."""
        return self.peak_tflops * 1000.0

    @property
    def ridge_point(self) -> float:
        """HBM ridge point in FLOPs/byte where compute and memory ceilings meet."""
        return self.peak_gflops / self.memory_bandwidth_gbs

    @property
    def sram_ridge_point(self) -> float | None:
        """On-chip SRAM ridge point in FLOPs/byte, if SRAM bandwidth is configured."""
        if self.sram_bandwidth_gbs is None:
            return None
        return self.peak_gflops / self.sram_bandwidth_gbs

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "precision": self.precision,
            "peak_tflops": round(self.peak_tflops, 4),
            "memory_bandwidth_gbs": round(self.memory_bandwidth_gbs, 4),
            "ridge_point_flops_per_byte": round(self.ridge_point, 4),
            "sram_bandwidth_gbs": (
                round(self.sram_bandwidth_gbs, 4)
                if self.sram_bandwidth_gbs is not None
                else None
            ),
            "sram_ridge_point_flops_per_byte": (
                round(self.sram_ridge_point, 4)
                if self.sram_ridge_point is not None
                else None
            ),
        }


HARDWARE_PRESETS: dict[str, HardwareSpec] = {
    "h100_sxm_bf16": HardwareSpec(
        name="NVIDIA H100 SXM (BF16 Tensor Core)",
        peak_tflops=989.0,
        memory_bandwidth_gbs=3350.0,
        precision="bf16",
        sram_bandwidth_gbs=12000.0,
    ),
    "a100_sxm_bf16": HardwareSpec(
        name="NVIDIA A100 SXM 80GB (BF16 Tensor Core)",
        peak_tflops=312.0,
        memory_bandwidth_gbs=2039.0,
        precision="bf16",
        sram_bandwidth_gbs=6000.0,
    ),
    "mi300x_bf16": HardwareSpec(
        name="AMD Instinct MI300X (BF16 Matrix Core)",
        peak_tflops=1307.0,
        memory_bandwidth_gbs=5300.0,
        precision="bf16",
    ),
    "tpu_v5p_bf16": HardwareSpec(
        name="Google TPU v5p (BF16 MXU)",
        peak_tflops=459.0,
        memory_bandwidth_gbs=2765.0,
        precision="bf16",
    ),
    "l4_fp16": HardwareSpec(
        name="NVIDIA L4 (FP16 Tensor Core)",
        peak_tflops=121.0,
        memory_bandwidth_gbs=300.0,
        precision="fp16",
    ),
}


def get_hardware_preset(preset_id: str) -> HardwareSpec:
    """Return a built-in HardwareSpec by preset identifier."""
    key = preset_id.strip().lower()
    if key not in HARDWARE_PRESETS:
        available = ", ".join(sorted(HARDWARE_PRESETS))
        raise KeyError(f"Unknown hardware preset '{preset_id}'. Available: {available}")
    return HARDWARE_PRESETS[key]


@dataclass(frozen=True)
class KernelSpec:
    """Workload kernel compute and memory footprint.

    Attributes:
        name: Descriptive kernel name.
        flops: Total floating-point operations executed by the kernel.
        bytes_moved: Total off-chip bytes transferred (reads + writes).
        measured_time_ms: Optional observed runtime in milliseconds.
        dtype_bytes: Element width in bytes (metadata, default 2 for bf16/fp16).
    """

    name: str
    flops: float
    bytes_moved: float
    measured_time_ms: float | None = None
    dtype_bytes: int = 2

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        _validate_positive("flops", self.flops)
        _validate_positive("bytes_moved", self.bytes_moved)
        if self.measured_time_ms is not None:
            _validate_positive("measured_time_ms", self.measured_time_ms)
        _validate_positive_int("dtype_bytes", self.dtype_bytes)

    @property
    def arithmetic_intensity(self) -> float:
        """Arithmetic intensity in FLOPs per byte moved."""
        return self.flops / self.bytes_moved

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "flops": self.flops,
            "bytes_moved": self.bytes_moved,
            "arithmetic_intensity": round(self.arithmetic_intensity, 4),
            "measured_time_ms": (
                round(self.measured_time_ms, 6)
                if self.measured_time_ms is not None
                else None
            ),
            "dtype_bytes": self.dtype_bytes,
        }


def gemm_kernel(
    m: int,
    n: int,
    k: int,
    *,
    dtype_bytes: int = 2,
    name: str | None = None,
    measured_time_ms: float | None = None,
) -> KernelSpec:
    """Construct a KernelSpec for dense matrix multiplication C[M,N] = A[M,K] @ B[K,N]."""
    _validate_positive_int("m", m)
    _validate_positive_int("n", n)
    _validate_positive_int("k", k)
    _validate_positive_int("dtype_bytes", dtype_bytes)
    flops = float(2 * m * n * k)
    bytes_moved = float((m * k + k * n + m * n) * dtype_bytes)
    label = name or f"gemm_{m}x{n}x{k}"
    return KernelSpec(
        name=label,
        flops=flops,
        bytes_moved=bytes_moved,
        measured_time_ms=measured_time_ms,
        dtype_bytes=dtype_bytes,
    )


def attention_kernel(
    batch: int,
    heads: int,
    seq_len: int,
    head_dim: int,
    *,
    dtype_bytes: int = 2,
    flash: bool = True,
    name: str | None = None,
    measured_time_ms: float | None = None,
) -> KernelSpec:
    """Construct a KernelSpec for scaled dot-product attention (standard or Flash)."""
    _validate_positive_int("batch", batch)
    _validate_positive_int("heads", heads)
    _validate_positive_int("seq_len", seq_len)
    _validate_positive_int("head_dim", head_dim)
    _validate_positive_int("dtype_bytes", dtype_bytes)
    # QK^T (2*B*H*S*S*D) + PV (2*B*H*S*S*D)
    flops = float(4 * batch * heads * seq_len * seq_len * head_dim)
    qkv_out_elements = 4 * batch * heads * seq_len * head_dim
    if flash:
        # FlashAttention keeps SxS scores in SRAM; only Q, K, V, O cross HBM.
        bytes_moved = float(qkv_out_elements * dtype_bytes)
        default_name = f"flash_attn_b{batch}_h{heads}_s{seq_len}_d{head_dim}"
    else:
        # Standard attention writes and re-reads the SxS attention matrix in HBM.
        score_elements = 2 * batch * heads * seq_len * seq_len
        bytes_moved = float((qkv_out_elements + score_elements) * dtype_bytes)
        default_name = f"std_attn_b{batch}_h{heads}_s{seq_len}_d{head_dim}"
    return KernelSpec(
        name=name or default_name,
        flops=flops,
        bytes_moved=bytes_moved,
        measured_time_ms=measured_time_ms,
        dtype_bytes=dtype_bytes,
    )


def elementwise_kernel(
    num_elements: int,
    *,
    ops_per_element: float = 1.0,
    reads: int = 1,
    writes: int = 1,
    dtype_bytes: int = 2,
    name: str = "elementwise",
    measured_time_ms: float | None = None,
) -> KernelSpec:
    """Construct a KernelSpec for a streaming elementwise kernel (e.g. GeLU, LayerNorm)."""
    _validate_positive_int("num_elements", num_elements)
    _validate_positive("ops_per_element", ops_per_element)
    _validate_positive_int("reads", reads)
    _validate_positive_int("writes", writes)
    _validate_positive_int("dtype_bytes", dtype_bytes)
    flops = float(num_elements) * ops_per_element
    bytes_moved = float(num_elements * (reads + writes) * dtype_bytes)
    return KernelSpec(
        name=name,
        flops=flops,
        bytes_moved=bytes_moved,
        measured_time_ms=measured_time_ms,
        dtype_bytes=dtype_bytes,
    )


@dataclass(frozen=True)
class RooflineResult:
    """Roofline analysis outcome for a single kernel on a target accelerator."""

    hardware_name: str
    kernel_name: str
    arithmetic_intensity: float
    ridge_point: float
    bound: str
    attainable_tflops: float
    compute_ceiling_tflops: float
    memory_ceiling_tflops: float
    ideal_time_ms: float
    compute_time_ms: float
    memory_time_ms: float
    intensity_gap_to_ridge: float
    achieved_tflops: float | None = None
    achieved_bandwidth_gbs: float | None = None
    roofline_utilization: float | None = None
    peak_compute_utilization: float | None = None
    peak_bandwidth_utilization: float | None = None
    headroom_factor: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "hardware_name": self.hardware_name,
            "kernel_name": self.kernel_name,
            "arithmetic_intensity": round(self.arithmetic_intensity, 4),
            "ridge_point": round(self.ridge_point, 4),
            "bound": self.bound,
            "attainable_tflops": round(self.attainable_tflops, 4),
            "compute_ceiling_tflops": round(self.compute_ceiling_tflops, 4),
            "memory_ceiling_tflops": round(self.memory_ceiling_tflops, 4),
            "ideal_time_ms": round(self.ideal_time_ms, 6),
            "compute_time_ms": round(self.compute_time_ms, 6),
            "memory_time_ms": round(self.memory_time_ms, 6),
            "intensity_gap_to_ridge": round(self.intensity_gap_to_ridge, 4),
            "achieved_tflops": (
                round(self.achieved_tflops, 4)
                if self.achieved_tflops is not None
                else None
            ),
            "achieved_bandwidth_gbs": (
                round(self.achieved_bandwidth_gbs, 4)
                if self.achieved_bandwidth_gbs is not None
                else None
            ),
            "roofline_utilization": (
                round(self.roofline_utilization, 4)
                if self.roofline_utilization is not None
                else None
            ),
            "peak_compute_utilization": (
                round(self.peak_compute_utilization, 4)
                if self.peak_compute_utilization is not None
                else None
            ),
            "peak_bandwidth_utilization": (
                round(self.peak_bandwidth_utilization, 4)
                if self.peak_bandwidth_utilization is not None
                else None
            ),
            "headroom_factor": (
                round(self.headroom_factor, 4)
                if self.headroom_factor is not None
                else None
            ),
        }


def analyze_kernel(
    hardware: HardwareSpec,
    kernel: KernelSpec,
    *,
    balance_rel_tol: float = 1e-6,
) -> RooflineResult:
    """Evaluate a kernel against the hardware compute and memory-bandwidth ceilings."""
    intensity = kernel.arithmetic_intensity
    ridge = hardware.ridge_point
    compute_ceiling = hardware.peak_tflops
    # (FLOP/B) * (GB/s) = GFLOP/s -> divide by 1000 for TFLOP/s
    memory_ceiling = (intensity * hardware.memory_bandwidth_gbs) / 1000.0
    attainable = min(compute_ceiling, memory_ceiling)

    if math.isclose(intensity, ridge, rel_tol=balance_rel_tol):
        bound = "balanced"
    elif intensity < ridge:
        bound = "memory"
    else:
        bound = "compute"

    compute_time_ms = (kernel.flops / (hardware.peak_tflops * 1e12)) * 1000.0
    memory_time_ms = (kernel.bytes_moved / (hardware.memory_bandwidth_gbs * 1e9)) * 1000.0
    ideal_time_ms = max(compute_time_ms, memory_time_ms)
    intensity_gap = max(0.0, ridge - intensity)

    achieved_tflops: float | None = None
    achieved_bw: float | None = None
    roofline_util: float | None = None
    compute_util: float | None = None
    bw_util: float | None = None
    headroom: float | None = None

    if kernel.measured_time_ms is not None:
        time_s = kernel.measured_time_ms / 1000.0
        achieved_tflops = (kernel.flops / time_s) / 1e12
        achieved_bw = (kernel.bytes_moved / time_s) / 1e9
        roofline_util = achieved_tflops / attainable
        compute_util = achieved_tflops / hardware.peak_tflops
        bw_util = achieved_bw / hardware.memory_bandwidth_gbs
        headroom = attainable / achieved_tflops

    return RooflineResult(
        hardware_name=hardware.name,
        kernel_name=kernel.name,
        arithmetic_intensity=intensity,
        ridge_point=ridge,
        bound=bound,
        attainable_tflops=attainable,
        compute_ceiling_tflops=compute_ceiling,
        memory_ceiling_tflops=memory_ceiling,
        ideal_time_ms=ideal_time_ms,
        compute_time_ms=compute_time_ms,
        memory_time_ms=memory_time_ms,
        intensity_gap_to_ridge=intensity_gap,
        achieved_tflops=achieved_tflops,
        achieved_bandwidth_gbs=achieved_bw,
        roofline_utilization=roofline_util,
        peak_compute_utilization=compute_util,
        peak_bandwidth_utilization=bw_util,
        headroom_factor=headroom,
    )


@dataclass(frozen=True)
class WorkloadReport:
    """Aggregated roofline report across a sequence of kernels."""

    hardware: HardwareSpec
    results: tuple[RooflineResult, ...]
    total_flops: float
    total_bytes_moved: float
    aggregate_intensity: float
    total_ideal_time_ms: float
    total_measured_time_ms: float | None
    aggregate_roofline_utilization: float | None
    memory_bound_count: int
    compute_bound_count: int
    balanced_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "hardware": self.hardware.to_dict(),
            "summary": {
                "kernel_count": len(self.results),
                "total_flops": self.total_flops,
                "total_bytes_moved": self.total_bytes_moved,
                "aggregate_arithmetic_intensity": round(self.aggregate_intensity, 4),
                "total_ideal_time_ms": round(self.total_ideal_time_ms, 6),
                "total_measured_time_ms": (
                    round(self.total_measured_time_ms, 6)
                    if self.total_measured_time_ms is not None
                    else None
                ),
                "aggregate_roofline_utilization": (
                    round(self.aggregate_roofline_utilization, 4)
                    if self.aggregate_roofline_utilization is not None
                    else None
                ),
                "memory_bound_count": self.memory_bound_count,
                "compute_bound_count": self.compute_bound_count,
                "balanced_count": self.balanced_count,
            },
            "kernels": [r.to_dict() for r in self.results],
        }


def analyze_workload(
    hardware: HardwareSpec,
    kernels: Sequence[KernelSpec],
) -> WorkloadReport:
    """Analyze a multi-kernel workload and compute aggregate roofline metrics."""
    if not kernels:
        raise ValueError("kernels must contain at least one KernelSpec")

    results = tuple(analyze_kernel(hardware, k) for k in kernels)
    total_flops = sum(k.flops for k in kernels)
    total_bytes = sum(k.bytes_moved for k in kernels)
    agg_intensity = total_flops / total_bytes
    total_ideal_ms = sum(r.ideal_time_ms for r in results)

    if all(k.measured_time_ms is not None for k in kernels):
        total_measured_ms = sum(k.measured_time_ms for k in kernels if k.measured_time_ms is not None)
        agg_util = total_ideal_ms / total_measured_ms
    else:
        total_measured_ms = None
        agg_util = None

    mem_count = sum(1 for r in results if r.bound == "memory")
    comp_count = sum(1 for r in results if r.bound == "compute")
    bal_count = sum(1 for r in results if r.bound == "balanced")

    return WorkloadReport(
        hardware=hardware,
        results=results,
        total_flops=total_flops,
        total_bytes_moved=total_bytes,
        aggregate_intensity=agg_intensity,
        total_ideal_time_ms=total_ideal_ms,
        total_measured_time_ms=total_measured_ms,
        aggregate_roofline_utilization=agg_util,
        memory_bound_count=mem_count,
        compute_bound_count=comp_count,
        balanced_count=bal_count,
    )


def sweep_roofline_curve(
    hardware: HardwareSpec,
    intensities: Sequence[float] | None = None,
) -> list[dict[str, float | str]]:
    """Generate deterministic roofline ceiling points across arithmetic intensities."""
    if intensities is None:
        ridge = hardware.ridge_point
        multipliers = (0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
        points = [ridge * m for m in multipliers]
    else:
        if not intensities:
            raise ValueError("intensities must be non-empty when provided")
        for val in intensities:
            _validate_positive("intensity", val)
        points = list(intensities)

    curve: list[dict[str, float | str]] = []
    for ai in points:
        mem_tflops = (ai * hardware.memory_bandwidth_gbs) / 1000.0
        attainable = min(hardware.peak_tflops, mem_tflops)
        if math.isclose(ai, hardware.ridge_point, rel_tol=1e-6):
            bound = "balanced"
        elif ai < hardware.ridge_point:
            bound = "memory"
        else:
            bound = "compute"
        curve.append(
            {
                "arithmetic_intensity": round(ai, 4),
                "attainable_tflops": round(attainable, 4),
                "bound": bound,
            }
        )
    return curve
