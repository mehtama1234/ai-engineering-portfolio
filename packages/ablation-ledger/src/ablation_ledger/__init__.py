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
from .extensions import (
    BootstrapTestResult,
    HolmBonferroniEntry,
    HolmBonferroniReport,
    apply_holm_bonferroni,
    bootstrap_paired_p_value,
    holm_bonferroni_adjust,
    render_ablation_table,
    render_latex_table,
    render_markdown_table,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AblationLedger",
    "AblationReport",
    "BootstrapTestResult",
    "BudgetAudit",
    "BudgetSpec",
    "HolmBonferroniEntry",
    "HolmBonferroniReport",
    "PairedComparison",
    "RunRecord",
    "SeedAudit",
    "apply_holm_bonferroni",
    "bootstrap_paired_p_value",
    "holm_bonferroni_adjust",
    "paired_t_test",
    "render_ablation_table",
    "render_latex_table",
    "render_markdown_table",
    "run_benchmark",
]
