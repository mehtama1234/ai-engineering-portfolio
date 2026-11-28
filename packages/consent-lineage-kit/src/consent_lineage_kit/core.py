"""Core domain logic for patient consent, purpose limitation, retention, and revocation lineage."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Any

GENESIS_HASH = "0" * 64

VALID_NODE_TYPES = frozenset(
    {"raw_record", "cohort_extract", "feature_store", "model_artifact"}
)

REMEDIATION_BY_NODE_TYPE = {
    "raw_record": "DELETE_RECORD",
    "cohort_extract": "REBUILD_EXTRACT",
    "feature_store": "REBUILD_EXTRACT",
    "model_artifact": "RETRAIN_OR_UNLEARN_MODEL",
}


def parse_utc_timestamp(value: str) -> datetime:
    """Parse an ISO-8601 timestamp string and normalize it to UTC.

    Rejects naive timestamps without timezone designators to prevent silent
    retention-window drift across local timezones.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Timestamp must be a non-empty ISO-8601 string.")
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO-8601 timestamp: {value!r}") from exc
    if dt.tzinfo is None:
        raise ValueError(f"Timestamp must include a timezone offset or 'Z': {value!r}")
    return dt.astimezone(timezone.utc)


def format_utc_timestamp(dt: datetime) -> str:
    """Format a timezone-aware datetime as a canonical UTC ISO-8601 string."""
    utc_dt = dt.astimezone(timezone.utc)
    return utc_dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _canonical_hash(prev_hash: str, payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        {"prev_hash": prev_hash, "payload": payload},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class ConsentGrant:
    """Immutable record of a patient's purpose-limited consent and retention ceiling."""

    grant_id: str
    patient_id: str
    purposes: tuple[str, ...]
    granted_at: str
    retention_days: int
    allow_derived_artifacts: bool = True
    revoked_at: str | None = None
    revocation_reason: str | None = None

    def __post_init__(self) -> None:
        if not self.grant_id.strip():
            raise ValueError("grant_id must be non-empty.")
        if not self.patient_id.strip():
            raise ValueError("patient_id must be non-empty.")
        cleaned_purposes = tuple(
            sorted({p.strip().lower() for p in self.purposes if p and p.strip()})
        )
        if not cleaned_purposes:
            raise ValueError("ConsentGrant requires at least one purpose.")
        object.__setattr__(self, "purposes", cleaned_purposes)

        granted_dt = parse_utc_timestamp(self.granted_at)
        object.__setattr__(self, "granted_at", format_utc_timestamp(granted_dt))

        if not isinstance(self.retention_days, int) or self.retention_days <= 0:
            raise ValueError("retention_days must be a positive integer.")

        if self.revoked_at is not None:
            revoked_dt = parse_utc_timestamp(self.revoked_at)
            if revoked_dt < granted_dt:
                raise ValueError("revoked_at cannot precede granted_at.")
            object.__setattr__(self, "revoked_at", format_utc_timestamp(revoked_dt))

    @property
    def expires_at(self) -> str:
        """UTC timestamp when the retention window closes."""
        granted_dt = parse_utc_timestamp(self.granted_at)
        return format_utc_timestamp(granted_dt + timedelta(days=self.retention_days))

    def allows_purpose(self, purpose: str) -> bool:
        return purpose.strip().lower() in self.purposes

    def is_revoked(self, as_of: str) -> bool:
        if self.revoked_at is None:
            return False
        return parse_utc_timestamp(self.revoked_at) <= parse_utc_timestamp(as_of)

    def is_expired(self, as_of: str) -> bool:
        return parse_utc_timestamp(as_of) > parse_utc_timestamp(self.expires_at)


@dataclass(frozen=True)
class LineageNode:
    """A dataset, extract, feature table, or model artifact in the data lineage DAG."""

    node_id: str
    node_type: str
    purpose: str
    created_at: str
    retention_until: str
    parent_ids: tuple[str, ...] = ()
    patient_ids: tuple[str, ...] = ()
    purged_at: str | None = None

    def __post_init__(self) -> None:
        if not self.node_id.strip():
            raise ValueError("node_id must be non-empty.")
        normalized_type = self.node_type.strip().lower()
        if normalized_type not in VALID_NODE_TYPES:
            raise ValueError(
                f"Invalid node_type {self.node_type!r}; expected one of {sorted(VALID_NODE_TYPES)}."
            )
        object.__setattr__(self, "node_type", normalized_type)

        normalized_purpose = self.purpose.strip().lower()
        if not normalized_purpose:
            raise ValueError("purpose must be non-empty.")
        object.__setattr__(self, "purpose", normalized_purpose)

        created_dt = parse_utc_timestamp(self.created_at)
        retention_dt = parse_utc_timestamp(self.retention_until)
        if retention_dt < created_dt:
            raise ValueError("retention_until cannot precede created_at.")
        object.__setattr__(self, "created_at", format_utc_timestamp(created_dt))
        object.__setattr__(self, "retention_until", format_utc_timestamp(retention_dt))

        parents = tuple(dict.fromkeys(p.strip() for p in self.parent_ids if p.strip()))
        patients = tuple(sorted({p.strip() for p in self.patient_ids if p.strip()}))
        if self.node_id in parents:
            raise ValueError("A node cannot list itself as a parent.")
        object.__setattr__(self, "parent_ids", parents)
        object.__setattr__(self, "patient_ids", patients)

        if self.purged_at is not None:
            purged_dt = parse_utc_timestamp(self.purged_at)
            if purged_dt < created_dt:
                raise ValueError("purged_at cannot precede created_at.")
            object.__setattr__(self, "purged_at", format_utc_timestamp(purged_dt))

    def is_purged(self, as_of: str) -> bool:
        if self.purged_at is None:
            return False
        return parse_utc_timestamp(self.purged_at) <= parse_utc_timestamp(as_of)


@dataclass(frozen=True)
class LedgerEvent:
    """Append-only tamper-evident ledger entry chained via SHA-256."""

    seq: int
    event_type: str
    timestamp: str
    payload: dict[str, Any]
    prev_hash: str
    event_hash: str


@dataclass(frozen=True)
class Violation:
    """Structured compliance violation uncovered during a ledger audit."""

    code: str
    severity: str
    patient_id: str
    node_id: str
    grant_id: str | None
    lineage_path: tuple[str, ...]
    detail: str


@dataclass(frozen=True)
class RevocationPlanItem:
    """Concrete downstream remediation step required after consent revocation."""

    node_id: str
    node_type: str
    depth: int
    lineage_path: tuple[str, ...]
    action: str
    sla_deadline: str
    overdue: bool


@dataclass(frozen=True)
class AuditReport:
    """Deterministic JSON-serializable compliance and revocation propagation report."""

    as_of: str
    total_grants: int
    total_nodes: int
    compliant: bool
    ledger_integrity_ok: bool
    ledger_hash: str
    violations: list[Violation] = field(default_factory=list)
    revocation_plans: dict[str, list[RevocationPlanItem]] = field(default_factory=dict)
    summary_by_code: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


class ConsentLineageLedger:
    """Tamper-evident ledger tracking patient consent, lineage DAGs, and revocation propagation."""

    def __init__(self) -> None:
        self._grants: dict[str, ConsentGrant] = {}
        self._nodes: dict[str, LineageNode] = {}
        self._children: dict[str, list[str]] = {}
        self._events: list[LedgerEvent] = []

    @property
    def grants(self) -> dict[str, ConsentGrant]:
        return dict(self._grants)

    @property
    def nodes(self) -> dict[str, LineageNode]:
        return dict(self._nodes)

    @property
    def events(self) -> tuple[LedgerEvent, ...]:
        return tuple(self._events)

    @property
    def head_hash(self) -> str:
        return self._events[-1].event_hash if self._events else GENESIS_HASH

    def _append_event(self, event_type: str, timestamp: str, payload: dict[str, Any]) -> LedgerEvent:
        prev_hash = self.head_hash
        seq = len(self._events) + 1
        envelope = {
            "seq": seq,
            "event_type": event_type,
            "timestamp": timestamp,
            "payload": payload,
        }
        event_hash = _canonical_hash(prev_hash, envelope)
        event = LedgerEvent(
            seq=seq,
            event_type=event_type,
            timestamp=timestamp,
            payload=payload,
            prev_hash=prev_hash,
            event_hash=event_hash,
        )
        self._events.append(event)
        return event

    def verify_ledger_integrity(self) -> bool:
        """Recompute the full SHA-256 event chain to detect tampering."""
        expected_prev = GENESIS_HASH
        for idx, event in enumerate(self._events, start=1):
            if event.seq != idx or event.prev_hash != expected_prev:
                return False
            envelope = {
                "seq": event.seq,
                "event_type": event.event_type,
                "timestamp": event.timestamp,
                "payload": event.payload,
            }
            if _canonical_hash(expected_prev, envelope) != event.event_hash:
                return False
            expected_prev = event.event_hash
        return True

    def register_grant(self, grant: ConsentGrant) -> ConsentGrant:
        """Record a new patient consent grant."""
        if grant.grant_id in self._grants:
            raise ValueError(f"Duplicate grant_id: {grant.grant_id!r}")
        self._grants[grant.grant_id] = grant
        self._append_event(
            "GRANT_REGISTERED",
            grant.granted_at,
            {
                "grant_id": grant.grant_id,
                "patient_id": grant.patient_id,
                "purposes": list(grant.purposes),
                "retention_days": grant.retention_days,
                "allow_derived_artifacts": grant.allow_derived_artifacts,
                "revoked_at": grant.revoked_at,
            },
        )
        return grant

    def revoke_grant(
        self, grant_id: str, revoked_at: str, reason: str = "patient_request"
    ) -> ConsentGrant:
        """Revoke an existing grant at a specific UTC timestamp."""
        if grant_id not in self._grants:
            raise KeyError(f"Unknown grant_id: {grant_id!r}")
        existing = self._grants[grant_id]
        if existing.revoked_at is not None:
            raise ValueError(f"Grant {grant_id!r} is already revoked at {existing.revoked_at}.")
        updated = ConsentGrant(
            grant_id=existing.grant_id,
            patient_id=existing.patient_id,
            purposes=existing.purposes,
            granted_at=existing.granted_at,
            retention_days=existing.retention_days,
            allow_derived_artifacts=existing.allow_derived_artifacts,
            revoked_at=revoked_at,
            revocation_reason=reason,
        )
        self._grants[grant_id] = updated
        self._append_event(
            "GRANT_REVOKED",
            updated.revoked_at or revoked_at,
            {
                "grant_id": grant_id,
                "patient_id": updated.patient_id,
                "reason": reason,
            },
        )
        return updated

    def register_node(self, node: LineageNode) -> LineageNode:
        """Register a data or model node in the lineage DAG, enforcing acyclicity."""
        if node.node_id in self._nodes:
            raise ValueError(f"Duplicate node_id: {node.node_id!r}")
        for parent_id in node.parent_ids:
            if parent_id not in self._nodes:
                raise ValueError(
                    f"Parent node {parent_id!r} must be registered before child {node.node_id!r}."
                )
            parent_created = parse_utc_timestamp(self._nodes[parent_id].created_at)
            node_created = parse_utc_timestamp(node.created_at)
            if node_created < parent_created:
                raise ValueError(
                    f"Child node {node.node_id!r} created_at ({node.created_at}) precedes "
                    f"parent {parent_id!r} created_at ({self._nodes[parent_id].created_at})."
                )

        self._nodes[node.node_id] = node
        self._children.setdefault(node.node_id, [])
        for parent_id in node.parent_ids:
            self._children.setdefault(parent_id, []).append(node.node_id)
            self._children[parent_id].sort()

        self._append_event(
            "NODE_REGISTERED",
            node.created_at,
            {
                "node_id": node.node_id,
                "node_type": node.node_type,
                "purpose": node.purpose,
                "parent_ids": list(node.parent_ids),
                "patient_ids": list(node.patient_ids),
                "retention_until": node.retention_until,
                "purged_at": node.purged_at,
            },
        )
        return node

    def mark_node_purged(self, node_id: str, purged_at: str) -> LineageNode:
        """Record deletion or unlearning completion for a node."""
        if node_id not in self._nodes:
            raise KeyError(f"Unknown node_id: {node_id!r}")
        existing = self._nodes[node_id]
        updated = LineageNode(
            node_id=existing.node_id,
            node_type=existing.node_type,
            purpose=existing.purpose,
            created_at=existing.created_at,
            retention_until=existing.retention_until,
            parent_ids=existing.parent_ids,
            patient_ids=existing.patient_ids,
            purged_at=purged_at,
        )
        self._nodes[node_id] = updated
        self._append_event(
            "NODE_PURGED",
            updated.purged_at or purged_at,
            {"node_id": node_id},
        )
        return updated

    def trace_patient_lineage(self, patient_id: str) -> dict[str, tuple[str, ...]]:
        """Return shortest lineage path from ingestion to every node containing patient_id."""
        paths: dict[str, tuple[str, ...]] = {}
        queue: deque[tuple[str, tuple[str, ...]]] = deque()

        for node_id in sorted(self._nodes):
            node = self._nodes[node_id]
            if patient_id in node.patient_ids:
                path = (node_id,)
                paths[node_id] = path
                queue.append((node_id, path))

        while queue:
            current_id, path = queue.popleft()
            for child_id in self._children.get(current_id, []):
                if child_id not in paths:
                    child_path = path + (child_id,)
                    paths[child_id] = child_path
                    queue.append((child_id, child_path))

        return paths

    def _all_known_patients(self) -> list[str]:
        patients: set[str] = set()
        for grant in self._grants.values():
            patients.add(grant.patient_id)
        for node in self._nodes.values():
            patients.update(node.patient_ids)
        return sorted(patients)

    def _grants_for_patient(self, patient_id: str) -> list[ConsentGrant]:
        return sorted(
            (g for g in self._grants.values() if g.patient_id == patient_id),
            key=lambda g: (g.granted_at, g.grant_id),
        )

    def plan_revocation(
        self, patient_id: str, as_of: str, sla_hours: int = 72
    ) -> list[RevocationPlanItem]:
        """Compute downstream remediation plan for a patient with revoked consent."""
        if sla_hours <= 0:
            raise ValueError("sla_hours must be a positive integer.")
        as_of_dt = parse_utc_timestamp(as_of)

        revoked_grants = [
            g for g in self._grants_for_patient(patient_id) if g.is_revoked(as_of)
        ]
        if not revoked_grants:
            return []

        earliest_revoked_dt = min(
            parse_utc_timestamp(g.revoked_at)
            for g in revoked_grants
            if g.revoked_at is not None
        )
        sla_deadline_dt = earliest_revoked_dt + timedelta(hours=sla_hours)
        sla_deadline_str = format_utc_timestamp(sla_deadline_dt)

        lineage_paths = self.trace_patient_lineage(patient_id)
        plan: list[RevocationPlanItem] = []

        for node_id, path in sorted(
            lineage_paths.items(), key=lambda item: (len(item[1]), item[0])
        ):
            node = self._nodes[node_id]
            purged = node.is_purged(as_of)
            action = (
                "ALREADY_PURGED"
                if purged
                else REMEDIATION_BY_NODE_TYPE[node.node_type]
            )
            overdue = (not purged) and (as_of_dt > sla_deadline_dt)
            plan.append(
                RevocationPlanItem(
                    node_id=node_id,
                    node_type=node.node_type,
                    depth=len(path) - 1,
                    lineage_path=path,
                    action=action,
                    sla_deadline=sla_deadline_str,
                    overdue=overdue,
                )
            )
        return plan

    def audit(self, as_of: str, revocation_sla_hours: int = 72) -> AuditReport:
        """Verify purpose limitation, retention windows, and revocation propagation."""
        if revocation_sla_hours <= 0:
            raise ValueError("revocation_sla_hours must be a positive integer.")
        as_of_norm = format_utc_timestamp(parse_utc_timestamp(as_of))
        as_of_dt = parse_utc_timestamp(as_of_norm)

        violations: list[Violation] = []
        revocation_plans: dict[str, list[RevocationPlanItem]] = {}

        for patient_id in self._all_known_patients():
            patient_grants = self._grants_for_patient(patient_id)
            lineage_paths = self.trace_patient_lineage(patient_id)

            plan = self.plan_revocation(
                patient_id=patient_id, as_of=as_of_norm, sla_hours=revocation_sla_hours
            )
            if plan:
                revocation_plans[patient_id] = plan

            for node_id, path in sorted(lineage_paths.items()):
                node = self._nodes[node_id]
                if node.is_purged(as_of_norm):
                    continue

                node_created_dt = parse_utc_timestamp(node.created_at)
                node_retention_dt = parse_utc_timestamp(node.retention_until)

                # Grants in existence when the node was created
                prior_grants = [
                    g
                    for g in patient_grants
                    if parse_utc_timestamp(g.granted_at) <= node_created_dt
                ]
                if not prior_grants:
                    violations.append(
                        Violation(
                            code="MISSING_CONSENT",
                            severity="CRITICAL",
                            patient_id=patient_id,
                            node_id=node_id,
                            grant_id=None,
                            lineage_path=path,
                            detail=(
                                f"Node {node_id!r} processed data for {patient_id!r} at "
                                f"{node.created_at} without any prior consent grant."
                            ),
                        )
                    )
                    continue

                purpose_grants = [
                    g for g in prior_grants if g.allows_purpose(node.purpose)
                ]
                if not purpose_grants:
                    violations.append(
                        Violation(
                            code="PURPOSE_EXCEEDED",
                            severity="HIGH",
                            patient_id=patient_id,
                            node_id=node_id,
                            grant_id=prior_grants[-1].grant_id,
                            lineage_path=path,
                            detail=(
                                f"Node {node_id!r} uses purpose {node.purpose!r}, which is not "
                                f"covered by patient {patient_id!r} consent grants."
                            ),
                        )
                    )
                    continue

                # Select the most permissive matching grant (latest expiry)
                grant = max(
                    purpose_grants,
                    key=lambda g: (parse_utc_timestamp(g.expires_at), g.grant_id),
                )
                grant_expires_dt = parse_utc_timestamp(grant.expires_at)

                if len(path) > 1 and not grant.allow_derived_artifacts:
                    violations.append(
                        Violation(
                            code="DERIVED_ARTIFACT_DISALLOWED",
                            severity="HIGH",
                            patient_id=patient_id,
                            node_id=node_id,
                            grant_id=grant.grant_id,
                            lineage_path=path,
                            detail=(
                                f"Grant {grant.grant_id!r} prohibits derived artifacts, "
                                f"but node {node_id!r} derives from {path[0]!r}."
                            ),
                        )
                    )

                if node_created_dt > grant_expires_dt:
                    violations.append(
                        Violation(
                            code="CONSENT_EXPIRED_AT_INGEST",
                            severity="CRITICAL",
                            patient_id=patient_id,
                            node_id=node_id,
                            grant_id=grant.grant_id,
                            lineage_path=path,
                            detail=(
                                f"Node {node_id!r} created at {node.created_at} after grant "
                                f"{grant.grant_id!r} expired at {grant.expires_at}."
                            ),
                        )
                    )

                if node_retention_dt > grant_expires_dt or as_of_dt > grant_expires_dt:
                    violations.append(
                        Violation(
                            code="RETENTION_WINDOW_EXCEEDED",
                            severity="HIGH",
                            patient_id=patient_id,
                            node_id=node_id,
                            grant_id=grant.grant_id,
                            lineage_path=path,
                            detail=(
                                f"Node {node_id!r} retention ({node.retention_until}) or active "
                                f"state at {as_of_norm} exceeds grant {grant.grant_id!r} ceiling "
                                f"({grant.expires_at})."
                            ),
                        )
                    )

                if grant.is_revoked(as_of_norm) and grant.revoked_at is not None:
                    revoked_dt = parse_utc_timestamp(grant.revoked_at)
                    sla_deadline_dt = revoked_dt + timedelta(hours=revocation_sla_hours)
                    sla_status = (
                        "SLA_OVERDUE" if as_of_dt > sla_deadline_dt else "WITHIN_SLA"
                    )
                    violations.append(
                        Violation(
                            code="REVOCATION_NOT_PROPAGATED",
                            severity="CRITICAL" if sla_status == "SLA_OVERDUE" else "HIGH",
                            patient_id=patient_id,
                            node_id=node_id,
                            grant_id=grant.grant_id,
                            lineage_path=path,
                            detail=(
                                f"Grant {grant.grant_id!r} revoked at {grant.revoked_at} "
                                f"({sla_status}); node {node_id!r} remains unpurged at {as_of_norm}."
                            ),
                        )
                    )

        summary_by_code: dict[str, int] = {}
        for v in violations:
            summary_by_code[v.code] = summary_by_code.get(v.code, 0) + 1

        integrity_ok = self.verify_ledger_integrity()
        return AuditReport(
            as_of=as_of_norm,
            total_grants=len(self._grants),
            total_nodes=len(self._nodes),
            compliant=(len(violations) == 0 and integrity_ok),
            ledger_integrity_ok=integrity_ok,
            ledger_hash=self.head_hash,
            violations=violations,
            revocation_plans=revocation_plans,
            summary_by_code=dict(sorted(summary_by_code.items())),
        )


def load_ledger_from_dict(data: dict[str, Any]) -> ConsentLineageLedger:
    """Hydrate a ConsentLineageLedger from a JSON-compatible dictionary."""
    ledger = ConsentLineageLedger()
    for raw_grant in data.get("grants", []):
        grant = ConsentGrant(
            grant_id=raw_grant["grant_id"],
            patient_id=raw_grant["patient_id"],
            purposes=tuple(raw_grant["purposes"]),
            granted_at=raw_grant["granted_at"],
            retention_days=int(raw_grant["retention_days"]),
            allow_derived_artifacts=bool(raw_grant.get("allow_derived_artifacts", True)),
            revoked_at=raw_grant.get("revoked_at"),
            revocation_reason=raw_grant.get("revocation_reason"),
        )
        ledger.register_grant(grant)

    for raw_node in data.get("nodes", []):
        node = LineageNode(
            node_id=raw_node["node_id"],
            node_type=raw_node["node_type"],
            purpose=raw_node["purpose"],
            created_at=raw_node["created_at"],
            retention_until=raw_node["retention_until"],
            parent_ids=tuple(raw_node.get("parent_ids", [])),
            patient_ids=tuple(raw_node.get("patient_ids", [])),
            purged_at=raw_node.get("purged_at"),
        )
        ledger.register_node(node)

    for raw_rev in data.get("revocations", []):
        ledger.revoke_grant(
            grant_id=raw_rev["grant_id"],
            revoked_at=raw_rev["revoked_at"],
            reason=raw_rev.get("reason", "patient_request"),
        )

    for raw_purge in data.get("purges", []):
        ledger.mark_node_purged(
            node_id=raw_purge["node_id"],
            purged_at=raw_purge["purged_at"],
        )

    return ledger


def build_demo_ledger() -> tuple[ConsentLineageLedger, str]:
    """Build a deterministic clinical-AI consent and lineage demo scenario."""
    ledger = ConsentLineageLedger()

    # Patient P-101 consents to clinical care + outcomes research for 90 days, then revokes.
    ledger.register_grant(
        ConsentGrant(
            grant_id="G-101",
            patient_id="P-101",
            purposes=("clinical_care", "outcomes_research"),
            granted_at="2026-01-01T00:00:00Z",
            retention_days=90,
            allow_derived_artifacts=True,
        )
    )

    # Patient P-102 consents only to clinical care for 30 days (no model training).
    ledger.register_grant(
        ConsentGrant(
            grant_id="G-102",
            patient_id="P-102",
            purposes=("clinical_care",),
            granted_at="2026-01-01T00:00:00Z",
            retention_days=30,
            allow_derived_artifacts=False,
        )
    )

    # Root EHR ingestion
    ledger.register_node(
        LineageNode(
            node_id="raw_ehr_2026q1",
            node_type="raw_record",
            purpose="clinical_care",
            created_at="2026-01-05T10:00:00Z",
            retention_until="2026-03-31T00:00:00Z",
            patient_ids=("P-101", "P-102"),
        )
    )

    # Derived research cohort extract
    ledger.register_node(
        LineageNode(
            node_id="cohort_readmission_v1",
            node_type="cohort_extract",
            purpose="outcomes_research",
            created_at="2026-01-10T12:00:00Z",
            retention_until="2026-03-31T00:00:00Z",
            parent_ids=("raw_ehr_2026q1",),
        )
    )

    # Downstream risk model trained from cohort extract
    ledger.register_node(
        LineageNode(
            node_id="risk_model_v2",
            node_type="model_artifact",
            purpose="outcomes_research",
            created_at="2026-01-15T15:00:00Z",
            retention_until="2026-06-01T00:00:00Z",
            parent_ids=("cohort_readmission_v1",),
        )
    )

    # Patient P-101 revokes consent on Feb 1; raw_ehr was purged, downstream artifacts were not.
    ledger.revoke_grant("G-101", "2026-02-01T09:00:00Z", reason="patient_withdrawal")
    ledger.mark_node_purged("raw_ehr_2026q1", "2026-02-02T08:00:00Z")

    return ledger, "2026-02-10T12:00:00Z"
