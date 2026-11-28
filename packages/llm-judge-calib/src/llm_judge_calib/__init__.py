"""Automated LLM rubric grader calibration against human labels."""

from .core import (
    AgreementMetrics,
    AnchorDriftReport,
    BiasReport,
    CalibrationConfig,
    CalibrationReport,
    RubricJudgment,
    calibrate_judge,
    cohen_kappa,
    fit_monotonic_mapping,
    quadratic_weighted_kappa,
)

from .extensions import (
    KrippendorffAlphaReport,
    MeasurementLevel,
    PositionSwapPair,
    PositionSwapReport,
    VerbosityBiasReport,
    diagnose_verbosity_bias,
    evaluate_multi_rater_agreement,
    evaluate_position_swap_bias,
    krippendorff_alpha,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AgreementMetrics",
    "AnchorDriftReport",
    "BiasReport",
    "CalibrationConfig",
    "CalibrationReport",
    "KrippendorffAlphaReport",
    "MeasurementLevel",
    "PositionSwapPair",
    "PositionSwapReport",
    "RubricJudgment",
    "VerbosityBiasReport",
    "calibrate_judge",
    "cohen_kappa",
    "diagnose_verbosity_bias",
    "evaluate_multi_rater_agreement",
    "evaluate_position_swap_bias",
    "fit_monotonic_mapping",
    "krippendorff_alpha",
    "quadratic_weighted_kappa",
    "run_benchmark",
]
