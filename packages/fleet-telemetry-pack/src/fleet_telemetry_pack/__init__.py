"""Compact robot fleet incident-bundle packer and reliability metrics calculator."""

from .core import (
    BundleIntegrityError,
    FleetMetrics,
    IncidentBundle,
    IncidentEvent,
    RobotMetrics,
    ShiftTelemetry,
    VALID_SEVERITIES,
    build_demo_dataset,
    compress_bundle,
    pack_bundle,
    unpack_bundle,
    verify_bundle_dict,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "VALID_SEVERITIES",
    "BundleIntegrityError",
    "ShiftTelemetry",
    "IncidentEvent",
    "RobotMetrics",
    "FleetMetrics",
    "IncidentBundle",
    "pack_bundle",
    "compress_bundle",
    "unpack_bundle",
    "verify_bundle_dict",
    "build_demo_dataset",
]
