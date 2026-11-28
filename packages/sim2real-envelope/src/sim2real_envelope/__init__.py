"""Operating-envelope comparator for sim-to-real transfer gaps."""

from .core import (
    AxisSensitivity,
    EnvelopeComparisonReport,
    EnvelopeThresholds,
    NominalParameters,
    OperatingPoint,
    PointGap,
    build_demo_envelope,
    compare_envelopes,
    load_envelope_from_dict,
)
from .extensions import (
    DEFAULT_MAHALANOBIS_THRESHOLD,
    CoverageAnalysisReport,
    DomainBounds,
    FailureBoundaryCell,
    FailureBoundaryReport,
    MahalanobisDetectionReport,
    MahalanobisDetector,
    MahalanobisScore,
    analyze_dr_coverage,
    build_failure_boundary_grid,
    fit_mahalanobis_detector,
    generate_grid_unit_points,
    generate_halton_unit_points,
    run_scale_benchmark,
)

__all__ = [
    "__version__",
    "AxisSensitivity",
    "CoverageAnalysisReport",
    "DEFAULT_MAHALANOBIS_THRESHOLD",
    "DomainBounds",
    "EnvelopeComparisonReport",
    "EnvelopeThresholds",
    "FailureBoundaryCell",
    "FailureBoundaryReport",
    "MahalanobisDetectionReport",
    "MahalanobisDetector",
    "MahalanobisScore",
    "NominalParameters",
    "OperatingPoint",
    "PointGap",
    "analyze_dr_coverage",
    "build_demo_envelope",
    "build_failure_boundary_grid",
    "compare_envelopes",
    "fit_mahalanobis_detector",
    "generate_grid_unit_points",
    "generate_halton_unit_points",
    "load_envelope_from_dict",
    "run_scale_benchmark",
]

__version__ = "0.1.0"
