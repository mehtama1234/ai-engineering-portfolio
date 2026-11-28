"""Real-time speech pipeline latency budgeter."""

from .core import (
    BargeInBudget,
    BargeInConfig,
    ComparisonReport,
    LatencyDistribution,
    PipelineConfig,
    PipelineReport,
    StageBreakdown,
    analyze_barge_in,
    analyze_pipeline,
    compare_pipelines,
    get_preset,
    list_presets,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BargeInBudget",
    "BargeInConfig",
    "ComparisonReport",
    "LatencyDistribution",
    "PipelineConfig",
    "PipelineReport",
    "StageBreakdown",
    "analyze_barge_in",
    "analyze_pipeline",
    "compare_pipelines",
    "get_preset",
    "list_presets",
]
