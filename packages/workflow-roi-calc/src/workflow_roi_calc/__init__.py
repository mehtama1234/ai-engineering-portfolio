"""Baseline-vs-assisted workflow economics calculator."""

from .core import (
    AdoptionCurve,
    InvestmentProfile,
    MonthlyCashflow,
    UnitEconomics,
    WorkflowROIReport,
    WorkflowScenario,
    WorkflowState,
    compute_unit_economics,
    demo_scenario,
    evaluate_workflow_roi,
    run_sensitivity_grid,
    scenario_from_dict,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AdoptionCurve",
    "InvestmentProfile",
    "MonthlyCashflow",
    "UnitEconomics",
    "WorkflowROIReport",
    "WorkflowScenario",
    "WorkflowState",
    "compute_unit_economics",
    "demo_scenario",
    "evaluate_workflow_roi",
    "run_sensitivity_grid",
    "scenario_from_dict",
]
