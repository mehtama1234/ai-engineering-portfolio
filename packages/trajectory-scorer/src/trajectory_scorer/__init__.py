"""trajectory_scorer: Evaluate multi-step agent trajectories."""

from .core import (
    BatchSummary,
    EndStateReport,
    EndStateSpec,
    RecoveryReport,
    ScoringConfig,
    StepStatus,
    Trajectory,
    TrajectoryScore,
    TrajectoryStep,
    WasteReport,
    analyze_recovery,
    analyze_waste,
    build_demo_scenarios,
    evaluate_end_state,
    resolve_final_state,
    score_batch,
    score_trajectory,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BatchSummary",
    "EndStateReport",
    "EndStateSpec",
    "RecoveryReport",
    "ScoringConfig",
    "StepStatus",
    "Trajectory",
    "TrajectoryScore",
    "TrajectoryStep",
    "WasteReport",
    "analyze_recovery",
    "analyze_waste",
    "build_demo_scenarios",
    "evaluate_end_state",
    "resolve_final_state",
    "score_batch",
    "score_trajectory",
]
