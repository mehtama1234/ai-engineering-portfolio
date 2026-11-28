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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AllocationReport",
    "BudgetConfig",
    "BudgetError",
    "BudgetOverflowError",
    "ContextItem",
    "DroppedItem",
    "PackedItem",
    "SectionKind",
    "SectionQuota",
    "allocate_budget",
    "estimate_tokens",
    "truncate_to_tokens",
]
