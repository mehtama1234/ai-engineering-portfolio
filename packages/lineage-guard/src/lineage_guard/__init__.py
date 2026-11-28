"""lineage_guard: Dataset schema, freshness, and upstream provenance validator."""

from .core import (
    ColumnSpec,
    DatasetSlice,
    FreshnessPolicy,
    ProvenanceNode,
    SchemaContract,
    ValidationReport,
    Violation,
    build_demo_scenarios,
    compute_lineage_fingerprint,
    evaluate_batch,
    load_validation_bundle,
    parse_utc_timestamp,
    validate_slice,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ColumnSpec",
    "DatasetSlice",
    "FreshnessPolicy",
    "ProvenanceNode",
    "SchemaContract",
    "ValidationReport",
    "Violation",
    "build_demo_scenarios",
    "compute_lineage_fingerprint",
    "evaluate_batch",
    "load_validation_bundle",
    "parse_utc_timestamp",
    "validate_slice",
]
