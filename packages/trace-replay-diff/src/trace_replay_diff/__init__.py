"""Compare execution traces between two model versions to isolate regressions."""

from .core import (
    DiffThresholds,
    ExecutionTrace,
    LatencyDiff,
    OutputDiff,
    RegressionFinding,
    SuiteDiffReport,
    ToolCall,
    ToolCallDiff,
    TraceDiffReport,
    TraceStep,
    build_demo_traces,
    compare_trace_suites,
    compare_traces,
    trace_from_dict,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "DiffThresholds",
    "ExecutionTrace",
    "LatencyDiff",
    "OutputDiff",
    "RegressionFinding",
    "SuiteDiffReport",
    "ToolCall",
    "ToolCallDiff",
    "TraceDiffReport",
    "TraceStep",
    "build_demo_traces",
    "compare_trace_suites",
    "compare_traces",
    "trace_from_dict",
]
