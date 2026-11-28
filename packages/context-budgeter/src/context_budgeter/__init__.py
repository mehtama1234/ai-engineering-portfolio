"""Deterministic token-budget allocator for LLM context windows."""

from .core import (
    AllocationReport,
    BudgetConfig,
    BudgetError,
    BudgetOverflowError,
    ContextItem,
    DroppedItem,
    PackedItem,
    SectionKind,
    SectionQuota,
    allocate_budget,
    estimate_tokens,
    truncate_to_tokens,
)

from .extensions import (
    CalibratedTokenEstimator,
    CalibrationSample,
    EvictionEvent,
    OverflowTelemetry,
    PrefixCachePlan,
    PriorityQueueBudgeter,
    pack_with_eviction,
    run_benchmark,
)

__version__ = "0.2.0"

__all__ = [
    "__version__",
    "AllocationReport",
    "BudgetConfig",
    "BudgetError",
    "BudgetOverflowError",
    "CalibratedTokenEstimator",
    "CalibrationSample",
    "ContextItem",
    "DroppedItem",
    "EvictionEvent",
    "OverflowTelemetry",
    "PackedItem",
    "PrefixCachePlan",
    "PriorityQueueBudgeter",
    "SectionKind",
    "SectionQuota",
    "allocate_budget",
    "estimate_tokens",
    "pack_with_eviction",
    "run_benchmark",
    "truncate_to_tokens",
]
