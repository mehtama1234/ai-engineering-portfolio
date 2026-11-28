"""Unit-economics calculator for GPU serving workloads."""

from serving_cost_model.core import (
    AutoscalingAnalysis,
    GpuClusterSpec,
    PricingComparison,
    TrafficProfile,
    UnitEconomicsReport,
    calculate_unit_economics,
    compare_clusters,
    default_demo_scenario,
    find_break_even_rps,
    sweep_traffic_levels,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AutoscalingAnalysis",
    "GpuClusterSpec",
    "PricingComparison",
    "TrafficProfile",
    "UnitEconomicsReport",
    "calculate_unit_economics",
    "compare_clusters",
    "default_demo_scenario",
    "find_break_even_rps",
    "sweep_traffic_levels",
]
