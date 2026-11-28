"""Core schema, freshness, and provenance validation engine for dataset slices."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from typing import Any

VALID_PURPOSES = frozenset({"training", "retrieval"})
VALID_NODE_KINDS = frozenset({"source", "transform", "snapshot", "index"})
VALID_DTYPES = frozenset(
    {"string", "int", "float", "bool", "timestamp", "vector", "json"}
)


def parse_utc_timestamp(value: str) -> datetime:
    """Parse an ISO-8601 timestamp with explicit timezone into UTC."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Timestamp must be a non-empty ISO-8601 string.")
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO-8601 timestamp: {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"Timestamp must include a timezone offset: {value!r}")
    return parsed.astimezone(timezone.utc)


@dataclass(frozen=True)
class ColumnSpec:
    """Expected column definition within a dataset schema contract."""

    name: str
    dtype: str
    nullable: bool = True
    required: bool = True

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("ColumnSpec.name must be non-empty.")
        if self.dtype not in VALID_DTYPES:
            raise ValueError(
                f"Unsupported dtype {self.dtype!r}; expected one of {sorted(VALID_DTYPES)}."
            )


@dataclass(frozen=True)
class SchemaContract:
    """Versioned schema contract for a training or retrieval dataset slice."""

    contract_id: str
    version: str
    columns: tuple[ColumnSpec, ...]
    allow_extra_columns: bool = False

    def __post_init__(self) -> None:
        if not self.contract_id.strip():
            raise ValueError("SchemaContract.contract_id must be non-empty.")
        if not self.version.strip():
            raise ValueError("SchemaContract.version must be non-empty.")
        seen: set[str] = set()
        for col in self.columns:
            if col.name in seen:
                raise ValueError(f"Duplicate column in contract: {col.name!r}")
            seen.add(col.name)


@dataclass(frozen=True)
class ProvenanceNode:
    """Single node in the upstream lineage DAG for a dataset slice."""

    node_id: str
    kind: str
    digest: str
    produced_at: str
    upstream_ids: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.node_id.strip():
            raise ValueError("ProvenanceNode.node_id must be non-empty.")
        if self.kind not in VALID_NODE_KINDS:
            raise ValueError(
                f"Unsupported node kind {self.kind!r}; expected one of {sorted(VALID_NODE_KINDS)}."
            )


@dataclass(frozen=True)
class FreshnessPolicy:
    """Freshness, clock-skew, and volume thresholds enforced on a slice."""

    max_slice_age_hours: float
    max_upstream_age_hours: float
    max_clock_skew_seconds: float = 300.0
    min_row_count: int = 1
    require_monotonic_lineage: bool = True

    def __post_init__(self) -> None:
        if self.max_slice_age_hours < 0:
            raise ValueError("max_slice_age_hours must be >= 0.")
        if self.max_upstream_age_hours < 0:
            raise ValueError("max_upstream_age_hours must be >= 0.")
        if self.max_clock_skew_seconds < 0:
            raise ValueError("max_clock_skew_seconds must be >= 0.")
        if self.min_row_count < 0:
            raise ValueError("min_row_count must be >= 0.")


@dataclass(frozen=True)
class DatasetSlice:
    """Observed metadata, schema statistics, and provenance graph for a slice."""

    slice_id: str
    purpose: str
    schema_columns: dict[str, dict[str, Any]]
    produced_at: str
    row_count: int
    provenance_graph: tuple[ProvenanceNode, ...]
    leaf_node_id: str
    expected_source_digests: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.slice_id.strip():
            raise ValueError("DatasetSlice.slice_id must be non-empty.")
        if self.purpose not in VALID_PURPOSES:
            raise ValueError(
                f"Unsupported purpose {self.purpose!r}; expected one of {sorted(VALID_PURPOSES)}."
            )


@dataclass(frozen=True)
class Violation:
    """Structured validation finding."""

    code: str
    severity: str
    category: str
    message: str
    subject: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ValidationReport:
    """Deterministic validation decision and diagnostics for a dataset slice."""

    slice_id: str
    purpose: str
    evaluated_at: str
    allowed: bool
    status: str
    lineage_fingerprint: str
    slice_age_hours: float
    oldest_upstream_age_hours: float
    topological_order: list[str]
    violations: list[Violation]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "slice_id": self.slice_id,
            "purpose": self.purpose,
            "evaluated_at": self.evaluated_at,
            "allowed": self.allowed,
            "status": self.status,
            "lineage_fingerprint": self.lineage_fingerprint,
            "slice_age_hours": self.slice_age_hours,
            "oldest_upstream_age_hours": self.oldest_upstream_age_hours,
            "topological_order": list(self.topological_order),
            "violations": [v.to_dict() for v in self.violations],
            "summary": dict(self.summary),
        }


def _validate_schema(
    dataset_slice: DatasetSlice, contract: SchemaContract
) -> list[Violation]:
    violations: list[Violation] = []
    observed = dataset_slice.schema_columns
    contract_by_name = {col.name: col for col in contract.columns}

    for spec in contract.columns:
        if spec.name not in observed:
            if spec.required:
                violations.append(
                    Violation(
                        code="SCHEMA_MISSING_COLUMN",
                        severity="BLOCK",
                        category="schema",
                        message=f"Required column {spec.name!r} is missing from slice.",
                        subject=spec.name,
                        details={"expected_dtype": spec.dtype},
                    )
                )
            continue

        col_meta = observed[spec.name]
        obs_dtype = col_meta.get("dtype")
        if obs_dtype != spec.dtype:
            violations.append(
                Violation(
                    code="SCHEMA_TYPE_MISMATCH",
                    severity="BLOCK",
                    category="schema",
                    message=(
                        f"Column {spec.name!r} has dtype {obs_dtype!r}, "
                        f"expected {spec.dtype!r}."
                    ),
                    subject=spec.name,
                    details={"observed_dtype": obs_dtype, "expected_dtype": spec.dtype},
                )
            )

        null_ratio = col_meta.get("null_ratio", 0.0)
        if not isinstance(null_ratio, (int, float)) or not (0.0 <= float(null_ratio) <= 1.0):
            violations.append(
                Violation(
                    code="SCHEMA_INVALID_NULL_RATIO",
                    severity="BLOCK",
                    category="schema",
                    message=f"Column {spec.name!r} has invalid null_ratio {null_ratio!r}.",
                    subject=spec.name,
                    details={"null_ratio": null_ratio},
                )
            )
        elif not spec.nullable and float(null_ratio) > 0.0:
            violations.append(
                Violation(
                    code="SCHEMA_NULLABILITY_VIOLATION",
                    severity="BLOCK",
                    category="schema",
                    message=(
                        f"Non-nullable column {spec.name!r} contains nulls "
                        f"(null_ratio={float(null_ratio):.4f})."
                    ),
                    subject=spec.name,
                    details={"null_ratio": float(null_ratio)},
                )
            )

    if not contract.allow_extra_columns:
        for col_name in sorted(observed.keys()):
            if col_name not in contract_by_name:
                violations.append(
                    Violation(
                        code="SCHEMA_UNEXPECTED_COLUMN",
                        severity="BLOCK",
                        category="schema",
                        message=f"Unexpected column {col_name!r} is not declared in schema contract.",
                        subject=col_name,
                        details={"contract_id": contract.contract_id},
                    )
                )

    return violations


def _analyze_provenance(
    dataset_slice: DatasetSlice, policy: FreshnessPolicy
) -> tuple[list[Violation], list[str], dict[str, ProvenanceNode], dict[str, datetime]]:
    violations: list[Violation] = []
    node_map: dict[str, ProvenanceNode] = {}
    parsed_times: dict[str, datetime] = {}

    for node in dataset_slice.provenance_graph:
        if node.node_id in node_map:
            violations.append(
                Violation(
                    code="PROVENANCE_DUPLICATE_NODE",
                    severity="BLOCK",
                    category="provenance",
                    message=f"Duplicate provenance node_id {node.node_id!r}.",
                    subject=node.node_id,
                )
            )
            continue
        node_map[node.node_id] = node
        try:
            parsed_times[node.node_id] = parse_utc_timestamp(node.produced_at)
        except ValueError as exc:
            violations.append(
                Violation(
                    code="PROVENANCE_INVALID_TIMESTAMP",
                    severity="BLOCK",
                    category="provenance",
                    message=str(exc),
                    subject=node.node_id,
                    details={"produced_at": node.produced_at},
                )
            )

    if dataset_slice.leaf_node_id not in node_map:
        violations.append(
            Violation(
                code="PROVENANCE_MISSING_LEAF",
                severity="BLOCK",
                category="provenance",
                message=(
                    f"Leaf provenance node {dataset_slice.leaf_node_id!r} "
                    "was not found in provenance_graph."
                ),
                subject=dataset_slice.leaf_node_id,
            )
        )
        return violations, [], {}, parsed_times

    # Backwards BFS from leaf to find reachable active lineage nodes.
    active_ids: set[str] = set()
    queue: deque[str] = deque([dataset_slice.leaf_node_id])
    while queue:
        curr_id = queue.popleft()
        if curr_id in active_ids:
            continue
        active_ids.add(curr_id)
        curr_node = node_map[curr_id]
        for up_id in curr_node.upstream_ids:
            if up_id not in node_map:
                violations.append(
                    Violation(
                        code="PROVENANCE_MISSING_UPSTREAM",
                        severity="BLOCK",
                        category="provenance",
                        message=(
                            f"Node {curr_id!r} references missing upstream node {up_id!r}."
                        ),
                        subject=curr_id,
                        details={"missing_upstream_id": up_id},
                    )
                )
            elif up_id not in active_ids:
                queue.append(up_id)

    # Warn on disconnected orphan nodes not reachable from leaf.
    for orphan_id in sorted(set(node_map.keys()) - active_ids):
        violations.append(
            Violation(
                code="PROVENANCE_ORPHAN_NODE",
                severity="WARN",
                category="provenance",
                message=(
                    f"Provenance node {orphan_id!r} is not reachable from leaf "
                    f"{dataset_slice.leaf_node_id!r}."
                ),
                subject=orphan_id,
            )
        )

    active_nodes = {nid: node_map[nid] for nid in active_ids}

    # Kahn's algorithm for deterministic topological sort & cycle detection.
    in_degree: dict[str, int] = {nid: 0 for nid in active_nodes}
    dependents: dict[str, list[str]] = {nid: [] for nid in active_nodes}
    for nid, node in active_nodes.items():
        for up_id in node.upstream_ids:
            if up_id in active_nodes:
                in_degree[nid] += 1
                dependents[up_id].append(nid)

    ready = sorted(nid for nid, deg in in_degree.items() if deg == 0)
    topo_order: list[str] = []
    while ready:
        current = ready.pop(0)
        topo_order.append(current)
        for dep in sorted(dependents[current]):
            in_degree[dep] -= 1
            if in_degree[dep] == 0:
                ready.append(dep)
                ready.sort()

    if len(topo_order) != len(active_nodes):
        cyclic_nodes = sorted(nid for nid, deg in in_degree.items() if deg > 0)
        violations.append(
            Violation(
                code="PROVENANCE_CYCLE_DETECTED",
                severity="BLOCK",
                category="provenance",
                message="Cycle detected in active provenance graph.",
                subject=dataset_slice.leaf_node_id,
                details={"cyclic_nodes": cyclic_nodes},
            )
        )

    # Digest integrity and monotonic lineage timestamp checks.
    for nid in sorted(active_nodes.keys()):
        node = active_nodes[nid]
        if not node.digest or not node.digest.strip():
            violations.append(
                Violation(
                    code="PROVENANCE_MISSING_DIGEST",
                    severity="BLOCK",
                    category="provenance",
                    message=f"Active provenance node {nid!r} has an empty digest.",
                    subject=nid,
                )
            )
        if policy.require_monotonic_lineage and nid in parsed_times:
            child_ts = parsed_times[nid]
            for up_id in node.upstream_ids:
                if up_id in parsed_times:
                    upstream_ts = parsed_times[up_id]
                    delta_seconds = (child_ts - upstream_ts).total_seconds()
                    if delta_seconds < -policy.max_clock_skew_seconds:
                        violations.append(
                            Violation(
                                code="PROVENANCE_NON_MONOTONIC_TIME",
                                severity="BLOCK",
                                category="provenance",
                                message=(
                                    f"Node {nid!r} timestamp precedes upstream {up_id!r} "
                                    f"by {abs(delta_seconds):.1f}s (exceeds skew allowance)."
                                ),
                                subject=nid,
                                details={
                                    "upstream_id": up_id,
                                    "child_produced_at": node.produced_at,
                                    "upstream_produced_at": active_nodes[up_id].produced_at,
                                    "delta_seconds": round(delta_seconds, 3),
                                },
                            )
                        )

    # Verify expected pinned source digests.
    for expected_id, expected_digest in sorted(dataset_slice.expected_source_digests.items()):
        if expected_id not in active_nodes:
            violations.append(
                Violation(
                    code="PROVENANCE_EXPECTED_SOURCE_MISSING",
                    severity="BLOCK",
                    category="provenance",
                    message=(
                        f"Expected pinned source {expected_id!r} is absent from "
                        "active lineage."
                    ),
                    subject=expected_id,
                    details={"expected_digest": expected_digest},
                )
            )
        elif active_nodes[expected_id].digest != expected_digest:
            violations.append(
                Violation(
                    code="PROVENANCE_DIGEST_MISMATCH",
                    severity="BLOCK",
                    category="provenance",
                    message=(
                        f"Pinned source {expected_id!r} digest mismatch: "
                        f"observed {active_nodes[expected_id].digest!r}, "
                        f"expected {expected_digest!r}."
                    ),
                    subject=expected_id,
                    details={
                        "observed_digest": active_nodes[expected_id].digest,
                        "expected_digest": expected_digest,
                    },
                )
            )

    return violations, topo_order, active_nodes, parsed_times


def compute_lineage_fingerprint(
    dataset_slice: DatasetSlice,
    contract: SchemaContract,
    topo_order: list[str],
    active_nodes: dict[str, ProvenanceNode],
) -> str:
    """Compute a deterministic SHA-256 fingerprint over schema and active lineage."""
    ordered_ids = topo_order if topo_order else sorted(active_nodes.keys())
    payload = {
        "slice_id": dataset_slice.slice_id,
        "purpose": dataset_slice.purpose,
        "contract_id": contract.contract_id,
        "contract_version": contract.version,
        "leaf_node_id": dataset_slice.leaf_node_id,
        "schema_columns": {
            k: dataset_slice.schema_columns[k]
            for k in sorted(dataset_slice.schema_columns.keys())
        },
        "nodes": [
            {
                "node_id": active_nodes[nid].node_id,
                "kind": active_nodes[nid].kind,
                "digest": active_nodes[nid].digest,
                "produced_at": active_nodes[nid].produced_at,
                "upstream_ids": sorted(active_nodes[nid].upstream_ids),
            }
            for nid in ordered_ids
            if nid in active_nodes
        ],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def validate_slice(
    dataset_slice: DatasetSlice,
    contract: SchemaContract,
    policy: FreshnessPolicy,
    evaluated_at: str | None = None,
) -> ValidationReport:
    """Validate a training or retrieval slice against schema, freshness, and provenance rules."""
    eval_dt = (
        parse_utc_timestamp(evaluated_at)
        if evaluated_at is not None
        else datetime.now(timezone.utc)
    )
    eval_iso = eval_dt.isoformat().replace("+00:00", "Z")

    violations: list[Violation] = []

    # 1. Volume check
    if dataset_slice.row_count < policy.min_row_count:
        violations.append(
            Violation(
                code="VOLUME_BELOW_MINIMUM",
                severity="BLOCK",
                category="volume",
                message=(
                    f"Slice row_count {dataset_slice.row_count} is below "
                    f"minimum required {policy.min_row_count}."
                ),
                subject=dataset_slice.slice_id,
                details={
                    "row_count": dataset_slice.row_count,
                    "min_row_count": policy.min_row_count,
                },
            )
        )

    # 2. Schema validation
    violations.extend(_validate_schema(dataset_slice, contract))

    # 3. Provenance DAG validation
    prov_violations, topo_order, active_nodes, parsed_times = _analyze_provenance(
        dataset_slice, policy
    )
    violations.extend(prov_violations)

    # 4. Slice freshness validation
    slice_age_hours = 0.0
    try:
        slice_dt = parse_utc_timestamp(dataset_slice.produced_at)
        age_seconds = (eval_dt - slice_dt).total_seconds()
        slice_age_hours = round(age_seconds / 3600.0, 4)
        if age_seconds < -policy.max_clock_skew_seconds:
            violations.append(
                Violation(
                    code="FRESHNESS_FUTURE_TIMESTAMP",
                    severity="BLOCK",
                    category="freshness",
                    message=(
                        f"Slice produced_at {dataset_slice.produced_at!r} is in the future "
                        f"by {abs(age_seconds):.1f}s."
                    ),
                    subject=dataset_slice.slice_id,
                    details={"age_seconds": round(age_seconds, 3)},
                )
            )
        elif slice_age_hours > policy.max_slice_age_hours:
            violations.append(
                Violation(
                    code="FRESHNESS_SLICE_STALE",
                    severity="BLOCK",
                    category="freshness",
                    message=(
                        f"Slice age {slice_age_hours:.2f}h exceeds max_slice_age_hours "
                        f"{policy.max_slice_age_hours:.2f}h."
                    ),
                    subject=dataset_slice.slice_id,
                    details={
                        "slice_age_hours": slice_age_hours,
                        "max_slice_age_hours": policy.max_slice_age_hours,
                    },
                )
            )
    except ValueError as exc:
        violations.append(
            Violation(
                code="FRESHNESS_INVALID_TIMESTAMP",
                severity="BLOCK",
                category="freshness",
                message=str(exc),
                subject=dataset_slice.slice_id,
                details={"produced_at": dataset_slice.produced_at},
            )
        )

    # 5. Upstream freshness validation across active provenance nodes
    oldest_upstream_age_hours = 0.0
    for nid in sorted(active_nodes.keys()):
        if nid not in parsed_times:
            continue
        node_age_seconds = (eval_dt - parsed_times[nid]).total_seconds()
        node_age_hours = round(node_age_seconds / 3600.0, 4)
        if node_age_hours > oldest_upstream_age_hours:
            oldest_upstream_age_hours = node_age_hours

        if node_age_seconds < -policy.max_clock_skew_seconds:
            violations.append(
                Violation(
                    code="FRESHNESS_FUTURE_UPSTREAM",
                    severity="BLOCK",
                    category="freshness",
                    message=(
                        f"Upstream node {nid!r} timestamp is in the future by "
                        f"{abs(node_age_seconds):.1f}s."
                    ),
                    subject=nid,
                    details={"age_seconds": round(node_age_seconds, 3)},
                )
            )
        elif node_age_hours > policy.max_upstream_age_hours:
            violations.append(
                Violation(
                    code="FRESHNESS_UPSTREAM_STALE",
                    severity="BLOCK",
                    category="freshness",
                    message=(
                        f"Upstream node {nid!r} age {node_age_hours:.2f}h exceeds "
                        f"max_upstream_age_hours {policy.max_upstream_age_hours:.2f}h."
                    ),
                    subject=nid,
                    details={
                        "node_age_hours": node_age_hours,
                        "max_upstream_age_hours": policy.max_upstream_age_hours,
                        "node_kind": active_nodes[nid].kind,
                    },
                )
            )

    fingerprint = compute_lineage_fingerprint(
        dataset_slice, contract, topo_order, active_nodes
    )

    block_count = sum(1 for v in violations if v.severity == "BLOCK")
    warn_count = sum(1 for v in violations if v.severity == "WARN")
    allowed = block_count == 0
    if block_count > 0:
        status = "BLOCK"
    elif warn_count > 0:
        status = "WARN"
    else:
        status = "PASS"

    category_counts: dict[str, int] = {}
    for v in violations:
        category_counts[v.category] = category_counts.get(v.category, 0) + 1

    return ValidationReport(
        slice_id=dataset_slice.slice_id,
        purpose=dataset_slice.purpose,
        evaluated_at=eval_iso,
        allowed=allowed,
        status=status,
        lineage_fingerprint=fingerprint,
        slice_age_hours=slice_age_hours,
        oldest_upstream_age_hours=oldest_upstream_age_hours,
        topological_order=topo_order,
        violations=violations,
        summary={
            "block_count": block_count,
            "warn_count": warn_count,
            "active_node_count": len(active_nodes),
            "categories": category_counts,
        },
    )


def evaluate_batch(
    slices: list[DatasetSlice],
    contract: SchemaContract,
    policy: FreshnessPolicy,
    evaluated_at: str | None = None,
) -> dict[str, Any]:
    """Validate a batch of dataset slices and return an aggregated decision summary."""
    reports = [
        validate_slice(s, contract, policy, evaluated_at=evaluated_at) for s in slices
    ]
    return {
        "total": len(reports),
        "allowed_count": sum(1 for r in reports if r.allowed),
        "blocked_count": sum(1 for r in reports if not r.allowed),
        "allowed_slice_ids": [r.slice_id for r in reports if r.allowed],
        "blocked_slice_ids": [r.slice_id for r in reports if not r.allowed],
        "reports": [r.to_dict() for r in reports],
    }


def load_validation_bundle(
    data: dict[str, Any],
) -> tuple[DatasetSlice, SchemaContract, FreshnessPolicy, str | None]:
    """Deserialize a JSON dictionary into typed validation inputs."""
    contract_raw = data["contract"]
    columns = tuple(
        ColumnSpec(
            name=col["name"],
            dtype=col["dtype"],
            nullable=bool(col.get("nullable", True)),
            required=bool(col.get("required", True)),
        )
        for col in contract_raw["columns"]
    )
    contract = SchemaContract(
        contract_id=contract_raw["contract_id"],
        version=contract_raw["version"],
        columns=columns,
        allow_extra_columns=bool(contract_raw.get("allow_extra_columns", False)),
    )

    policy_raw = data["policy"]
    policy = FreshnessPolicy(
        max_slice_age_hours=float(policy_raw["max_slice_age_hours"]),
        max_upstream_age_hours=float(policy_raw["max_upstream_age_hours"]),
        max_clock_skew_seconds=float(policy_raw.get("max_clock_skew_seconds", 300.0)),
        min_row_count=int(policy_raw.get("min_row_count", 1)),
        require_monotonic_lineage=bool(
            policy_raw.get("require_monotonic_lineage", True)
        ),
    )

    slice_raw = data["slice"]
    nodes = tuple(
        ProvenanceNode(
            node_id=node["node_id"],
            kind=node["kind"],
            digest=node["digest"],
            produced_at=node["produced_at"],
            upstream_ids=tuple(node.get("upstream_ids", ())),
            metadata=dict(node.get("metadata", {})),
        )
        for node in slice_raw["provenance_graph"]
    )
    dataset_slice = DatasetSlice(
        slice_id=slice_raw["slice_id"],
        purpose=slice_raw["purpose"],
        schema_columns=dict(slice_raw["schema_columns"]),
        produced_at=slice_raw["produced_at"],
        row_count=int(slice_raw["row_count"]),
        provenance_graph=nodes,
        leaf_node_id=slice_raw["leaf_node_id"],
        expected_source_digests=dict(slice_raw.get("expected_source_digests", {})),
    )

    return dataset_slice, contract, policy, data.get("evaluated_at")


def build_demo_scenarios() -> dict[str, Any]:
    """Run deterministic demo scenarios illustrating pass and block decisions."""
    evaluated_at = "2026-05-10T12:00:00Z"
    contract = SchemaContract(
        contract_id="rag-corpus-v1",
        version="1.2.0",
        columns=(
            ColumnSpec(name="doc_id", dtype="string", nullable=False, required=True),
            ColumnSpec(name="chunk_text", dtype="string", nullable=False, required=True),
            ColumnSpec(name="embedding", dtype="vector", nullable=False, required=True),
            ColumnSpec(name="updated_at", dtype="timestamp", nullable=False, required=True),
        ),
        allow_extra_columns=False,
    )
    policy = FreshnessPolicy(
        max_slice_age_hours=24.0,
        max_upstream_age_hours=48.0,
        max_clock_skew_seconds=300.0,
        min_row_count=100,
    )

    fresh_slice = DatasetSlice(
        slice_id="retrieval-slice-20260510",
        purpose="retrieval",
        schema_columns={
            "doc_id": {"dtype": "string", "null_ratio": 0.0},
            "chunk_text": {"dtype": "string", "null_ratio": 0.0},
            "embedding": {"dtype": "vector", "null_ratio": 0.0},
            "updated_at": {"dtype": "timestamp", "null_ratio": 0.0},
        },
        produced_at="2026-05-10T08:00:00Z",
        row_count=14250,
        leaf_node_id="idx-v42",
        expected_source_digests={"src-docs": "sha256:aaa111"},
        provenance_graph=(
            ProvenanceNode(
                node_id="src-docs",
                kind="source",
                digest="sha256:aaa111",
                produced_at="2026-05-09T16:00:00Z",
            ),
            ProvenanceNode(
                node_id="clean-chunks",
                kind="transform",
                digest="sha256:bbb222",
                produced_at="2026-05-10T04:00:00Z",
                upstream_ids=("src-docs",),
            ),
            ProvenanceNode(
                node_id="idx-v42",
                kind="index",
                digest="sha256:ccc333",
                produced_at="2026-05-10T08:00:00Z",
                upstream_ids=("clean-chunks",),
            ),
        ),
    )

    stale_upstream_slice = DatasetSlice(
        slice_id="training-slice-stale-upstream",
        purpose="training",
        schema_columns={
            "doc_id": {"dtype": "string", "null_ratio": 0.0},
            "chunk_text": {"dtype": "string", "null_ratio": 0.0},
            "embedding": {"dtype": "vector", "null_ratio": 0.0},
            "updated_at": {"dtype": "timestamp", "null_ratio": 0.0},
        },
        produced_at="2026-05-10T09:00:00Z",
        row_count=8400,
        leaf_node_id="snap-stale",
        provenance_graph=(
            ProvenanceNode(
                node_id="src-legacy",
                kind="source",
                digest="sha256:old999",
                produced_at="2026-05-05T00:00:00Z",
            ),
            ProvenanceNode(
                node_id="snap-stale",
                kind="snapshot",
                digest="sha256:snap01",
                produced_at="2026-05-10T09:00:00Z",
                upstream_ids=("src-legacy",),
            ),
        ),
    )

    drifted_slice = DatasetSlice(
        slice_id="retrieval-slice-schema-drift",
        purpose="retrieval",
        schema_columns={
            "doc_id": {"dtype": "string", "null_ratio": 0.0},
            "chunk_text": {"dtype": "string", "null_ratio": 0.04},
            "embedding": {"dtype": "string", "null_ratio": 0.0},
        },
        produced_at="2026-05-10T10:00:00Z",
        row_count=50,
        leaf_node_id="idx-drifted",
        expected_source_digests={"src-docs": "sha256:expected"},
        provenance_graph=(
            ProvenanceNode(
                node_id="src-docs",
                kind="source",
                digest="sha256:tampered",
                produced_at="2026-05-10T06:00:00Z",
            ),
            ProvenanceNode(
                node_id="idx-drifted",
                kind="index",
                digest="sha256:idx999",
                produced_at="2026-05-10T10:00:00Z",
                upstream_ids=("src-docs",),
            ),
        ),
    )

    return evaluate_batch(
        [fresh_slice, stale_upstream_slice, drifted_slice],
        contract=contract,
        policy=policy,
        evaluated_at=evaluated_at,
    )
