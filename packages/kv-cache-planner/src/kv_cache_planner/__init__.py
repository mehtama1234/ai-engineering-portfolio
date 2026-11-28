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

from kv_cache_planner.extensions import (
    HARDWARE_PRESETS,
    MODEL_PARAM_ESTIMATES_B,
    HardwarePreset,
    PagedAttentionConfig,
    PagedFragmentationReport,
    ShardingPlan,
    analyze_paged_fragmentation,
    get_hardware_preset,
    plan_sharding,
    recommend_sharding_plans,
    run_benchmark,
)

__version__ = "0.2.0"

__all__ = [
    "__version__",
    "MODEL_PRESETS",
    "MODEL_PARAM_ESTIMATES_B",
    "PRECISION_BYTES",
    "HARDWARE_PRESETS",
    "ModelAttentionConfig",
    "WorkloadConfig",
    "KVFootprintReport",
    "HardwarePreset",
    "PagedAttentionConfig",
    "PagedFragmentationReport",
    "ShardingPlan",
    "get_preset",
    "get_hardware_preset",
    "compute_kv_footprint",
    "max_batch_size_for_budget",
    "max_sequence_length_for_budget",
    "sweep_scenarios",
    "compare_precisions",
    "analyze_paged_fragmentation",
    "plan_sharding",
    "recommend_sharding_plans",
    "run_benchmark",
]

