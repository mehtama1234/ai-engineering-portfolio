"""Reproducible ablation tracker enforcing budget-matched baselines, seeds, and paired significance."""

from .core import (
    AblationLedger,
    AblationReport,
    BudgetAudit,
    BudgetSpec,
    PairedComparison,
    RunRecord,
    SeedAudit,
    paired_t_test,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AblationLedger",
    "AblationReport",
    "BudgetAudit",
    "BudgetSpec",
    "PairedComparison",
    "RunRecord",
    "SeedAudit",
    "paired_t_test",
]
