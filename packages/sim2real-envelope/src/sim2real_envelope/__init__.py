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

__all__ = [
    "__version__",
    "AxisSensitivity",
    "EnvelopeComparisonReport",
    "EnvelopeThresholds",
    "NominalParameters",
    "OperatingPoint",
    "PointGap",
    "build_demo_envelope",
    "compare_envelopes",
    "load_envelope_from_dict",
]

__version__ = "0.1.0"
