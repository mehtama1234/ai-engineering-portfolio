"""Exact KV-cache memory footprint planner for transformer inference."""

from kv_cache_planner.core import (
    MODEL_PRESETS,
    PRECISION_BYTES,
    KVFootprintReport,
    ModelAttentionConfig,
    WorkloadConfig,
    compare_precisions,
    compute_kv_footprint,
    get_preset,
    max_batch_size_for_budget,
    max_sequence_length_for_budget,
    sweep_scenarios,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "MODEL_PRESETS",
    "PRECISION_BYTES",
    "ModelAttentionConfig",
    "WorkloadConfig",
    "KVFootprintReport",
    "get_preset",
    "compute_kv_footprint",
    "max_batch_size_for_budget",
    "max_sequence_length_for_budget",
    "sweep_scenarios",
    "compare_precisions",
]
