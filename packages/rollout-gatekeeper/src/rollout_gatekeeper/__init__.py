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
from .extensions import (
    DEFAULT_BLAST_RADIUS_SCHEDULE,
    BernoulliSPRT,
    BlastRadiusSchedule,
    BlastRadiusStep,
    CanaryDecision,
    CanaryObservation,
    GuardrailCheckResult,
    GuardrailRule,
    SPRTCanaryEngine,
    SPRTConfig,
    SPRTState,
    SPRTVerdict,
    run_sprt_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_BLAST_RADIUS_SCHEDULE",
    "DEFAULT_STAGE_POLICIES",
    "STAGE_ORDER",
    "BernoulliSPRT",
    "BlastRadiusSchedule",
    "BlastRadiusStep",
    "CanaryDecision",
    "CanaryObservation",
    "GateAction",
    "GuardrailCheckResult",
    "GuardrailRule",
    "RolloutDecision",
    "RolloutGatekeeper",
    "RolloutStage",
    "SPRTCanaryEngine",
    "SPRTConfig",
    "SPRTState",
    "SPRTVerdict",
    "StagePolicy",
    "TelemetryWindow",
    "ThresholdCheck",
    "__version__",
    "run_sprt_benchmark",
    "wilson_interval",
]
