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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AttemptRecord",
    "CircuitBreaker",
    "CircuitBreakerConfig",
    "CircuitState",
    "FaultWindow",
    "ModelRouterSimulator",
    "ModelTier",
    "RoutingOutcome",
    "RoutingPolicy",
    "RoutingRequest",
    "SimulationSummary",
    "build_demo_scenario",
]
