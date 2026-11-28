"""Real-time sensor-health watchdog and safe-abort state machine."""

from .core import (
    AbortAction,
    FaultEvent,
    FaultKind,
    HealthState,
    SensorReading,
    SensorSpec,
    SensorStatus,
    SensorWatchdog,
    WatchdogConfig,
    WatchdogDecision,
    run_simulation,
)

from .extensions import (
    BlackBoxFrame,
    BlackBoxRingBuffer,
    ChannelSample,
    DegradedModeController,
    InnovationResidualMonitor,
    InnovationStatus,
    ModePolicy,
    ModeTransition,
    MultiSensorVoter,
    OperatingMode,
    RedundantSafetySupervisor,
    SupervisorStep,
    VotingResult,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "AbortAction",
    "BlackBoxFrame",
    "BlackBoxRingBuffer",
    "ChannelSample",
    "DegradedModeController",
    "FaultEvent",
    "FaultKind",
    "HealthState",
    "InnovationResidualMonitor",
    "InnovationStatus",
    "ModePolicy",
    "ModeTransition",
    "MultiSensorVoter",
    "OperatingMode",
    "RedundantSafetySupervisor",
    "SensorReading",
    "SensorSpec",
    "SensorStatus",
    "SensorWatchdog",
    "SupervisorStep",
    "VotingResult",
    "WatchdogConfig",
    "WatchdogDecision",
    "run_benchmark",
    "run_simulation",
    "__version__",
]
