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

__version__ = "0.1.0"

__all__ = [
    "AbortAction",
    "FaultEvent",
    "FaultKind",
    "HealthState",
    "SensorReading",
    "SensorSpec",
    "SensorStatus",
    "SensorWatchdog",
    "WatchdogConfig",
    "WatchdogDecision",
    "run_simulation",
    "__version__",
]
