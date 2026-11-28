"""Hardware roofline analyzer for compute vs. memory-bandwidth bounds."""

from .core import (
    HARDWARE_PRESETS,
    HardwareSpec,
    KernelSpec,
    RooflineResult,
    WorkloadReport,
    analyze_kernel,
    analyze_workload,
    attention_kernel,
    elementwise_kernel,
    gemm_kernel,
    get_hardware_preset,
    sweep_roofline_curve,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "HARDWARE_PRESETS",
    "HardwareSpec",
    "KernelSpec",
    "RooflineResult",
    "WorkloadReport",
    "analyze_kernel",
    "analyze_workload",
    "attention_kernel",
    "elementwise_kernel",
    "gemm_kernel",
    "get_hardware_preset",
    "sweep_roofline_curve",
]
