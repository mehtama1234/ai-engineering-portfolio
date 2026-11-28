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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AgreementMetrics",
    "AnchorDriftReport",
    "BiasReport",
    "CalibrationConfig",
    "CalibrationReport",
    "RubricJudgment",
    "calibrate_judge",
    "cohen_kappa",
    "fit_monotonic_mapping",
    "quadratic_weighted_kappa",
]
