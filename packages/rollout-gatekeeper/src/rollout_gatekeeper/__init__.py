"""Shadow-mode, canary, and phased rollout decision engine."""

from .core import (
    DEFAULT_STAGE_POLICIES,
    STAGE_ORDER,
    GateAction,
    RolloutDecision,
    RolloutGatekeeper,
    RolloutStage,
    StagePolicy,
    TelemetryWindow,
    ThresholdCheck,
    wilson_interval,
)

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_STAGE_POLICIES",
    "STAGE_ORDER",
    "GateAction",
    "RolloutDecision",
    "RolloutGatekeeper",
    "RolloutStage",
    "StagePolicy",
    "TelemetryWindow",
    "ThresholdCheck",
    "__version__",
    "wilson_interval",
]
