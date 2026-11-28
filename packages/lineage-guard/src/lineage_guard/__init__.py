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

from .extensions import (
    CycleReport,
    NodeStaleness,
    SchemaChange,
    SchemaEvolutionReport,
    StalenessPropagationReport,
    detect_lineage_cycles,
    detect_schema_evolution,
    export_lineage_dot,
    propagate_upstream_staleness,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ColumnSpec",
    "CycleReport",
    "DatasetSlice",
    "FreshnessPolicy",
    "NodeStaleness",
    "ProvenanceNode",
    "SchemaChange",
    "SchemaContract",
    "SchemaEvolutionReport",
    "StalenessPropagationReport",
    "ValidationReport",
    "Violation",
    "build_demo_scenarios",
    "compute_lineage_fingerprint",
    "detect_lineage_cycles",
    "detect_schema_evolution",
    "evaluate_batch",
    "export_lineage_dot",
    "load_validation_bundle",
    "parse_utc_timestamp",
    "propagate_upstream_staleness",
    "run_benchmark",
    "validate_slice",
]
