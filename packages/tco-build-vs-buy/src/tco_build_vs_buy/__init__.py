"""12-month TCO comparator for hosted APIs, fine-tuned open models, and self-hosted GPUs."""

from .core import (
    ComparisonReport,
    CrossoverAnalysis,
    FinetunedOpenConfig,
    HostedApiConfig,
    MonthlyCostPoint,
    OptionTcoSummary,
    SelfHostedGpuConfig,
    SensitivityPoint,
    WorkloadProfile,
    compare_tco,
    default_configs,
    default_workload,
    run_sensitivity_sweep,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ComparisonReport",
    "CrossoverAnalysis",
    "FinetunedOpenConfig",
    "HostedApiConfig",
    "MonthlyCostPoint",
    "OptionTcoSummary",
    "SelfHostedGpuConfig",
    "SensitivityPoint",
    "WorkloadProfile",
    "compare_tco",
    "default_configs",
    "default_workload",
    "run_sensitivity_sweep",
]
