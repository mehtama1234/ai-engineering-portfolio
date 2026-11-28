"""quant_tradeoff_lab: Model FP16/FP8/INT8/INT4 memory, bandwidth, and perplexity tradeoffs."""

from .core import (
    DEFAULT_FORMATS,
    PRESET_HARDWARE,
    PRESET_MODELS,
    HardwareSpec,
    ModelSpec,
    QuantFormat,
    SweepReport,
    TradeoffMetrics,
    WorkloadSpec,
    compute_pareto_frontier,
    estimate_kv_cache_gb,
    estimate_perplexity_delta_pct,
    evaluate_format,
    evaluate_sweep,
    max_feasible_batch_size,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "DEFAULT_FORMATS",
    "PRESET_HARDWARE",
    "PRESET_MODELS",
    "HardwareSpec",
    "ModelSpec",
    "QuantFormat",
    "SweepReport",
    "TradeoffMetrics",
    "WorkloadSpec",
    "compute_pareto_frontier",
    "estimate_kv_cache_gb",
    "estimate_perplexity_delta_pct",
    "evaluate_format",
    "evaluate_sweep",
    "max_feasible_batch_size",
]
