"""Multi-tier model router simulator with circuit breakers, latency SLOs, and fallback cascades."""

from routing_fallback_sim.core import (
    AttemptRecord,
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitState,
    FaultWindow,
    ModelRouterSimulator,
    ModelTier,
    RoutingOutcome,
    RoutingPolicy,
    RoutingRequest,
    SimulationSummary,
    build_demo_scenario,
)
from routing_fallback_sim.extensions import (
    EwmaBreakerConfig,
    EwmaCircuitBreaker,
    HedgePolicy,
    HedgeRecord,
    ResilientRouterSimulator,
    ResilientSimulationSummary,
    ShadowMirrorConfig,
    ShadowMirrorRecord,
    ShadowTrafficReport,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AttemptRecord",
    "CircuitBreaker",
    "CircuitBreakerConfig",
    "CircuitState",
    "EwmaBreakerConfig",
    "EwmaCircuitBreaker",
    "FaultWindow",
    "HedgePolicy",
    "HedgeRecord",
    "ModelRouterSimulator",
    "ModelTier",
    "ResilientRouterSimulator",
    "ResilientSimulationSummary",
    "RoutingOutcome",
    "RoutingPolicy",
    "RoutingRequest",
    "ShadowMirrorConfig",
    "ShadowMirrorRecord",
    "ShadowTrafficReport",
    "SimulationSummary",
    "build_demo_scenario",
    "run_benchmark",
]
