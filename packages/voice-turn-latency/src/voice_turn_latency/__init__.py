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

from .extensions import (
    ChunkTrace,
    JitterAnalysisReport,
    StreamingOverlapConfig,
    StreamingOverlapReport,
    analyze_turn_and_barge_in_jitter,
    run_benchmark,
    simulate_streaming_overlap,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BargeInBudget",
    "BargeInConfig",
    "ChunkTrace",
    "ComparisonReport",
    "JitterAnalysisReport",
    "LatencyDistribution",
    "PipelineConfig",
    "PipelineReport",
    "StageBreakdown",
    "StreamingOverlapConfig",
    "StreamingOverlapReport",
    "analyze_barge_in",
    "analyze_pipeline",
    "analyze_turn_and_barge_in_jitter",
    "compare_pipelines",
    "get_preset",
    "list_presets",
    "run_benchmark",
    "simulate_streaming_overlap",
]
