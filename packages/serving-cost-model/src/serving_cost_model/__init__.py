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

from serving_cost_model.extensions import (
    BreakEvenFrontierReport,
    CapacityPricingTier,
    DiurnalSimulationReport,
    FrontierPoint,
    HourlySimulationPoint,
    PrefixCacheSensitivityPoint,
    PrefixCacheSensitivityReport,
    analyze_prefix_cache_sensitivity,
    build_diurnal_curve,
    compute_break_even_frontier,
    run_benchmark,
    simulate_diurnal_24h,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AutoscalingAnalysis",
    "BreakEvenFrontierReport",
    "CapacityPricingTier",
    "DiurnalSimulationReport",
    "FrontierPoint",
    "GpuClusterSpec",
    "HourlySimulationPoint",
    "PrefixCacheSensitivityPoint",
    "PrefixCacheSensitivityReport",
    "PricingComparison",
    "TrafficProfile",
    "UnitEconomicsReport",
    "analyze_prefix_cache_sensitivity",
    "build_diurnal_curve",
    "calculate_unit_economics",
    "compare_clusters",
    "compute_break_even_frontier",
    "default_demo_scenario",
    "find_break_even_rps",
    "run_benchmark",
    "simulate_diurnal_24h",
    "sweep_traffic_levels",
]
