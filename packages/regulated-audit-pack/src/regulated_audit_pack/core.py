"""Core hash-chained audit log assembly and tamper-detection verification."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Mapping, Sequence

GENESIS_HASH: str = "0" * 64

EVENT_TYPES: tuple[str, ...] = (
    "model_registration",
    "ai_decision",
    "human_override",
    "policy_attestation",
    "incident_flag",
)

RISK_TIERS: tuple[str, ...] = ("low", "medium", "high", "critical")


class AuditError(ValueError):
    """Raised when an audit event or pack violates schema or lineage rules."""


def canonical_json(data: Any) -> str:
    """Serialize data to deterministic canonical JSON for cryptographic hashing."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def compute_sha256(text: str) -> str:
    """Return lowercase hexadecimal SHA-256 digest of a UTF-8 string."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parse_utc_timestamp(timestamp: str) -> datetime:
    """Parse and validate an ISO-8601 UTC timestamp string."""
    if not isinstance(timestamp, str) or not timestamp.strip():
        raise AuditError("timestamp must be a non-empty ISO-8601 string")
    normalized = timestamp.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise AuditError(f"invalid ISO-8601 timestamp: {timestamp!r}") from exc
    if dt.tzinfo is None:
        raise AuditError(f"timestamp must include timezone offset or 'Z': {timestamp!r}")
    return dt.astimezone(timezone.utc)


def compute_entry_hash(
    sequence: int,
    timestamp: str,
    event_type: str,
    actor_id: str,
    payload: Mapping[str, Any],
    previous_hash: str,
) -> str:
    """Compute the deterministic SHA-256 hash for a single audit entry."""
    envelope = {
        "sequence": sequence,
        "timestamp": timestamp,
        "event_type": event_type,
        "actor_id": actor_id,
        "payload": payload,
        "previous_hash": previous_hash,
    }
    return compute_sha256(canonical_json(envelope))


def compute_merkle_root(hashes: Sequence[str]) -> str:
    """Compute a binary SHA-256 Merkle root over an ordered sequence of hex digests."""
    if not hashes:
        return GENESIS_HASH
    level = list(hashes)
    while len(level) > 1:
        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            left = level[idx]
            right = level[idx + 1] if idx + 1 < len(level) else left
            next_level.append(compute_sha256(f"{left}:{right}"))
        level = next_level
    return level[0]


@dataclass(frozen=True)
class AuditEntry:
    """Single immutable record in a hash-chained audit ledger."""

    sequence: int
    timestamp: str
    event_type: str
    actor_id: str
    payload: dict[str, Any]
    previous_hash: str
    entry_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence,
            "timestamp": self.timestamp,
            "event_type": self.event_type,
            "actor_id": self.actor_id,
            "payload": self.payload,
            "previous_hash": self.previous_hash,
            "entry_hash": self.entry_hash,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> AuditEntry:
        required = (
            "sequence",
            "timestamp",
            "event_type",
            "actor_id",
            "payload",
            "previous_hash",
            "entry_hash",
        )
        missing = [k for k in required if k not in raw]
        if missing:
            raise AuditError(f"audit entry missing required keys: {', '.join(missing)}")
        if not isinstance(raw["payload"], Mapping):
            raise AuditError("audit entry payload must be a JSON object")
        return cls(
            sequence=int(raw["sequence"]),
            timestamp=str(raw["timestamp"]),
            event_type=str(raw["event_type"]),
            actor_id=str(raw["actor_id"]),
            payload=dict(raw["payload"]),
            previous_hash=str(raw["previous_hash"]),
            entry_hash=str(raw["entry_hash"]),
        )


@dataclass(frozen=True)
class PackSummary:
    """Deterministic aggregate statistics for a sealed audit pack."""

    total_entries: int
    counts_by_event_type: dict[str, int]
    registered_models: list[str]
    total_decisions: int
    total_overrides: int
    override_rate: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AuditPack:
    """Sealed, tamper-evident audit pack ready for regulatory submission."""

    pack_id: str
    jurisdiction: str
    regulation: str
    sealed_at: str
    strict_lineage: bool
    genesis_hash: str
    head_hash: str
    merkle_root: str
    pack_digest: str
    summary: PackSummary
    entries: list[AuditEntry]

    def to_dict(self) -> dict[str, Any]:
        return {
            "pack_id": self.pack_id,
            "jurisdiction": self.jurisdiction,
            "regulation": self.regulation,
            "sealed_at": self.sealed_at,
            "strict_lineage": self.strict_lineage,
            "genesis_hash": self.genesis_hash,
            "head_hash": self.head_hash,
            "merkle_root": self.merkle_root,
            "pack_digest": self.pack_digest,
            "summary": self.summary.to_dict(),
            "entries": [entry.to_dict() for entry in self.entries],
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> AuditPack:
        required = (
            "pack_id",
            "jurisdiction",
            "regulation",
            "sealed_at",
            "strict_lineage",
            "genesis_hash",
            "head_hash",
            "merkle_root",
            "pack_digest",
            "summary",
            "entries",
        )
        missing = [k for k in required if k not in raw]
        if missing:
            raise AuditError(f"audit pack missing required keys: {', '.join(missing)}")
        summary_raw = raw["summary"]
        if not isinstance(summary_raw, Mapping):
            raise AuditError("audit pack summary must be an object")
        summary = PackSummary(
            total_entries=int(summary_raw["total_entries"]),
            counts_by_event_type={
                str(k): int(v) for k, v in dict(summary_raw["counts_by_event_type"]).items()
            },
            registered_models=[str(m) for m in summary_raw["registered_models"]],
            total_decisions=int(summary_raw["total_decisions"]),
            total_overrides=int(summary_raw["total_overrides"]),
            override_rate=float(summary_raw["override_rate"]),
        )
        entries = [AuditEntry.from_dict(item) for item in raw["entries"]]
        return cls(
            pack_id=str(raw["pack_id"]),
            jurisdiction=str(raw["jurisdiction"]),
            regulation=str(raw["regulation"]),
            sealed_at=str(raw["sealed_at"]),
            strict_lineage=bool(raw["strict_lineage"]),
            genesis_hash=str(raw["genesis_hash"]),
            head_hash=str(raw["head_hash"]),
            merkle_root=str(raw["merkle_root"]),
            pack_digest=str(raw["pack_digest"]),
            summary=summary,
            entries=entries,
        )


@dataclass(frozen=True)
class VerificationIssue:
    """Single integrity or lineage violation detected during verification."""

    code: str
    sequence: int | None
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class VerificationReport:
    """Structured result of verifying a hash chain or sealed audit pack."""

    valid: bool
    entries_checked: int
    head_hash: str
    merkle_root: str
    issues: list[VerificationIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "entries_checked": self.entries_checked,
            "head_hash": self.head_hash,
            "merkle_root": self.merkle_root,
            "issues": [issue.to_dict() for issue in self.issues],
        }


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AuditError(f"{field_name} must be a non-empty string")
    return value.strip()


def _compute_pack_digest(
    pack_id: str,
    jurisdiction: str,
    regulation: str,
    sealed_at: str,
    strict_lineage: bool,
    genesis_hash: str,
    head_hash: str,
    merkle_root: str,
    summary: PackSummary,
) -> str:
    manifest = {
        "pack_id": pack_id,
        "jurisdiction": jurisdiction,
        "regulation": regulation,
        "sealed_at": sealed_at,
        "strict_lineage": strict_lineage,
        "genesis_hash": genesis_hash,
        "head_hash": head_hash,
        "merkle_root": merkle_root,
        "summary": summary.to_dict(),
    }
    return compute_sha256(canonical_json(manifest))


def _build_summary(entries: Sequence[AuditEntry]) -> PackSummary:
    counts: dict[str, int] = {event_type: 0 for event_type in EVENT_TYPES}
    models: list[str] = []
    seen_models: set[str] = set()
    for entry in entries:
        counts[entry.event_type] = counts.get(entry.event_type, 0) + 1
        if entry.event_type == "model_registration":
            key = f"{entry.payload.get('model_id')}@{entry.payload.get('version')}"
            if key not in seen_models:
                seen_models.add(key)
                models.append(key)
    total_decisions = counts.get("ai_decision", 0)
    total_overrides = counts.get("human_override", 0)
    override_rate = round(total_overrides / total_decisions, 4) if total_decisions > 0 else 0.0
    return PackSummary(
        total_entries=len(entries),
        counts_by_event_type=counts,
        registered_models=sorted(models),
        total_decisions=total_decisions,
        total_overrides=total_overrides,
        override_rate=override_rate,
    )


class AuditLedger:
    """Append-only hash-chained ledger for regulated AI lifecycle events."""

    def __init__(self, *, strict_lineage: bool = True, genesis_hash: str = GENESIS_HASH) -> None:
        self._strict_lineage = strict_lineage
        self._genesis_hash = _require_non_empty_str(genesis_hash, "genesis_hash")
        self._entries: list[AuditEntry] = []
        self._registered_models: set[tuple[str, str]] = set()
        self._decisions: dict[str, dict[str, Any]] = {}
        self._last_timestamp: datetime | None = None

    @property
    def entries(self) -> tuple[AuditEntry, ...]:
        return tuple(self._entries)

    @property
    def head_hash(self) -> str:
        return self._entries[-1].entry_hash if self._entries else self._genesis_hash

    @property
    def strict_lineage(self) -> bool:
        return self._strict_lineage

    def register_model(
        self,
        *,
        timestamp: str,
        actor_id: str,
        model_id: str,
        version: str,
        artifact_digest: str,
        risk_tier: str,
        approved_by: str,
        notes: str = "",
    ) -> AuditEntry:
        """Record a regulated model version registration in the audit chain."""
        clean_model_id = _require_non_empty_str(model_id, "model_id")
        clean_version = _require_non_empty_str(version, "version")
        clean_digest = _require_non_empty_str(artifact_digest, "artifact_digest")
        clean_approver = _require_non_empty_str(approved_by, "approved_by")
        if risk_tier not in RISK_TIERS:
            raise AuditError(f"risk_tier must be one of {RISK_TIERS}, got {risk_tier!r}")
        payload = {
            "model_id": clean_model_id,
            "version": clean_version,
            "artifact_digest": clean_digest,
            "risk_tier": risk_tier,
            "approved_by": clean_approver,
            "notes": notes.strip(),
        }
        entry = self._append("model_registration", timestamp, actor_id, payload)
        self._registered_models.add((clean_model_id, clean_version))
        return entry

    def record_decision(
        self,
        *,
        timestamp: str,
        actor_id: str,
        decision_id: str,
        model_id: str,
        model_version: str,
        subject_id: str,
        outcome: str,
        confidence: float,
        input_digest: str,
        policy_version: str,
        rationale: str = "",
    ) -> AuditEntry:
        """Record an automated AI decision tied to a registered model version."""
        clean_decision_id = _require_non_empty_str(decision_id, "decision_id")
        if clean_decision_id in self._decisions:
            raise AuditError(f"duplicate decision_id: {clean_decision_id!r}")
        clean_model_id = _require_non_empty_str(model_id, "model_id")
        clean_model_version = _require_non_empty_str(model_version, "model_version")
        if self._strict_lineage and (clean_model_id, clean_model_version) not in self._registered_models:
            raise AuditError(
                f"unregistered model version {clean_model_id}@{clean_model_version}; "
                "register model before recording decisions"
            )
        clean_subject_id = _require_non_empty_str(subject_id, "subject_id")
        clean_outcome = _require_non_empty_str(outcome, "outcome")
        clean_input_digest = _require_non_empty_str(input_digest, "input_digest")
        clean_policy_version = _require_non_empty_str(policy_version, "policy_version")
        if not isinstance(confidence, (int, float)) or isinstance(confidence, bool):
            raise AuditError("confidence must be a float between 0.0 and 1.0")
        conf_val = float(confidence)
        if conf_val < 0.0 or conf_val > 1.0:
            raise AuditError(f"confidence must be within [0.0, 1.0], got {conf_val}")

        payload = {
            "decision_id": clean_decision_id,
            "model_id": clean_model_id,
            "model_version": clean_model_version,
            "subject_id": clean_subject_id,
            "outcome": clean_outcome,
            "confidence": round(conf_val, 6),
            "input_digest": clean_input_digest,
            "policy_version": clean_policy_version,
            "rationale": rationale.strip(),
        }
        entry = self._append("ai_decision", timestamp, actor_id, payload)
        self._decisions[clean_decision_id] = payload
        return entry

    def record_override(
        self,
        *,
        timestamp: str,
        actor_id: str,
        override_id: str,
        target_decision_id: str,
        new_outcome: str,
        justification: str,
        authority_role: str,
        previous_outcome: str | None = None,
    ) -> AuditEntry:
        """Record a human override of a prior AI decision."""
        clean_override_id = _require_non_empty_str(override_id, "override_id")
        clean_target_id = _require_non_empty_str(target_decision_id, "target_decision_id")
        clean_new_outcome = _require_non_empty_str(new_outcome, "new_outcome")
        clean_justification = _require_non_empty_str(justification, "justification")
        clean_role = _require_non_empty_str(authority_role, "authority_role")

        prior_decision = self._decisions.get(clean_target_id)
        if self._strict_lineage and prior_decision is None:
            raise AuditError(f"cannot override unknown decision_id: {clean_target_id!r}")

        resolved_prev = (
            prior_decision["outcome"]
            if prior_decision is not None
            else _require_non_empty_str(previous_outcome, "previous_outcome")
        )
        if resolved_prev == clean_new_outcome:
            raise AuditError(
                f"override new_outcome {clean_new_outcome!r} must differ from previous_outcome"
            )

        payload = {
            "override_id": clean_override_id,
            "target_decision_id": clean_target_id,
            "previous_outcome": resolved_prev,
            "new_outcome": clean_new_outcome,
            "justification": clean_justification,
            "authority_role": clean_role,
        }
        return self._append("human_override", timestamp, actor_id, payload)

    def record_attestation(
        self,
        *,
        timestamp: str,
        actor_id: str,
        attestation_id: str,
        policy_version: str,
        scope: str,
        statement: str,
    ) -> AuditEntry:
        """Record a governance or compliance attestation in the audit chain."""
        payload = {
            "attestation_id": _require_non_empty_str(attestation_id, "attestation_id"),
            "policy_version": _require_non_empty_str(policy_version, "policy_version"),
            "scope": _require_non_empty_str(scope, "scope"),
            "statement": _require_non_empty_str(statement, "statement"),
        }
        return self._append("policy_attestation", timestamp, actor_id, payload)

    def record_incident(
        self,
        *,
        timestamp: str,
        actor_id: str,
        incident_id: str,
        severity: str,
        summary: str,
        related_decision_ids: Sequence[str] = (),
    ) -> AuditEntry:
        """Record a model risk or operational incident flag."""
        if severity not in RISK_TIERS:
            raise AuditError(f"severity must be one of {RISK_TIERS}, got {severity!r}")
        related = [_require_non_empty_str(d, "related_decision_id") for d in related_decision_ids]
        if self._strict_lineage:
            unknown = [d for d in related if d not in self._decisions]
            if unknown:
                raise AuditError(f"incident references unknown decision_ids: {', '.join(unknown)}")
        payload = {
            "incident_id": _require_non_empty_str(incident_id, "incident_id"),
            "severity": severity,
            "summary": _require_non_empty_str(summary, "summary"),
            "related_decision_ids": related,
        }
        return self._append("incident_flag", timestamp, actor_id, payload)

    def ingest_event(self, event: Mapping[str, Any]) -> AuditEntry:
        """Ingest a generic dict event into the typed ledger methods."""
        event_type = event.get("event_type")
        timestamp = event.get("timestamp")
        actor_id = event.get("actor_id")
        payload = event.get("payload")
        if event_type not in EVENT_TYPES:
            raise AuditError(f"unsupported event_type: {event_type!r}")
        if not isinstance(payload, Mapping):
            raise AuditError("event payload must be a mapping")

        if event_type == "model_registration":
            return self.register_model(
                timestamp=str(timestamp),
                actor_id=str(actor_id),
                model_id=str(payload.get("model_id", "")),
                version=str(payload.get("version", "")),
                artifact_digest=str(payload.get("artifact_digest", "")),
                risk_tier=str(payload.get("risk_tier", "")),
                approved_by=str(payload.get("approved_by", "")),
                notes=str(payload.get("notes", "")),
            )
        if event_type == "ai_decision":
            return self.record_decision(
                timestamp=str(timestamp),
                actor_id=str(actor_id),
                decision_id=str(payload.get("decision_id", "")),
                model_id=str(payload.get("model_id", "")),
                model_version=str(payload.get("model_version", "")),
                subject_id=str(payload.get("subject_id", "")),
                outcome=str(payload.get("outcome", "")),
                confidence=payload.get("confidence", -1.0),
                input_digest=str(payload.get("input_digest", "")),
                policy_version=str(payload.get("policy_version", "")),
                rationale=str(payload.get("rationale", "")),
            )
        if event_type == "human_override":
            return self.record_override(
                timestamp=str(timestamp),
                actor_id=str(actor_id),
                override_id=str(payload.get("override_id", "")),
                target_decision_id=str(payload.get("target_decision_id", "")),
                new_outcome=str(payload.get("new_outcome", "")),
                justification=str(payload.get("justification", "")),
                authority_role=str(payload.get("authority_role", "")),
                previous_outcome=payload.get("previous_outcome"),
            )
        if event_type == "policy_attestation":
            return self.record_attestation(
                timestamp=str(timestamp),
                actor_id=str(actor_id),
                attestation_id=str(payload.get("attestation_id", "")),
                policy_version=str(payload.get("policy_version", "")),
                scope=str(payload.get("scope", "")),
                statement=str(payload.get("statement", "")),
            )
        return self.record_incident(
            timestamp=str(timestamp),
            actor_id=str(actor_id),
            incident_id=str(payload.get("incident_id", "")),
            severity=str(payload.get("severity", "")),
            summary=str(payload.get("summary", "")),
            related_decision_ids=tuple(payload.get("related_decision_ids", ())),
        )

    def seal_pack(
        self,
        *,
        pack_id: str,
        jurisdiction: str,
        regulation: str,
        sealed_at: str,
    ) -> AuditPack:
        """Seal the current ledger state into a verifiable regulatory AuditPack."""
        clean_pack_id = _require_non_empty_str(pack_id, "pack_id")
        clean_jurisdiction = _require_non_empty_str(jurisdiction, "jurisdiction")
        clean_regulation = _require_non_empty_str(regulation, "regulation")
        sealed_dt = parse_utc_timestamp(sealed_at)
        if self._last_timestamp is not None and sealed_dt < self._last_timestamp:
            raise AuditError("sealed_at cannot precede the latest audit entry timestamp")

        entries_copy = list(self._entries)
        merkle_root = compute_merkle_root([e.entry_hash for e in entries_copy])
        head = self.head_hash
        summary = _build_summary(entries_copy)
        digest = _compute_pack_digest(
            pack_id=clean_pack_id,
            jurisdiction=clean_jurisdiction,
            regulation=clean_regulation,
            sealed_at=sealed_at.strip(),
            strict_lineage=self._strict_lineage,
            genesis_hash=self._genesis_hash,
            head_hash=head,
            merkle_root=merkle_root,
            summary=summary,
        )
        return AuditPack(
            pack_id=clean_pack_id,
            jurisdiction=clean_jurisdiction,
            regulation=clean_regulation,
            sealed_at=sealed_at.strip(),
            strict_lineage=self._strict_lineage,
            genesis_hash=self._genesis_hash,
            head_hash=head,
            merkle_root=merkle_root,
            pack_digest=digest,
            summary=summary,
            entries=entries_copy,
        )

    def _append(
        self,
        event_type: str,
        timestamp: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> AuditEntry:
        if event_type not in EVENT_TYPES:
            raise AuditError(f"invalid event_type: {event_type!r}")
        dt = parse_utc_timestamp(timestamp)
        if self._last_timestamp is not None and dt < self._last_timestamp:
            raise AuditError(
                f"timestamp {timestamp!r} precedes previous entry timestamp "
                f"{self._last_timestamp.isoformat()}"
            )
        clean_actor = _require_non_empty_str(actor_id, "actor_id")
        sequence = len(self._entries)
        prev_hash = self.head_hash
        clean_ts = timestamp.strip()
        entry_hash = compute_entry_hash(
            sequence=sequence,
            timestamp=clean_ts,
            event_type=event_type,
            actor_id=clean_actor,
            payload=payload,
            previous_hash=prev_hash,
        )
        entry = AuditEntry(
            sequence=sequence,
            timestamp=clean_ts,
            event_type=event_type,
            actor_id=clean_actor,
            payload=payload,
            previous_hash=prev_hash,
            entry_hash=entry_hash,
        )
        self._entries.append(entry)
        self._last_timestamp = dt
        return entry


def verify_chain(
    entries: Sequence[AuditEntry],
    *,
    genesis_hash: str = GENESIS_HASH,
    strict_lineage: bool = True,
) -> VerificationReport:
    """Verify hash continuity, timestamps, and event lineage across an audit chain."""
    issues: list[VerificationIssue] = []
    expected_prev = genesis_hash
    prev_dt: datetime | None = None
    registered_models: set[tuple[str, str]] = set()
    seen_decisions: set[str] = set()

    for idx, entry in enumerate(entries):
        if entry.sequence != idx:
            issues.append(
                VerificationIssue(
                    code="SEQUENCE_GAP",
                    sequence=entry.sequence,
                    message=f"expected sequence {idx}, found {entry.sequence}",
                )
            )
        if entry.event_type not in EVENT_TYPES:
            issues.append(
                VerificationIssue(
                    code="UNKNOWN_EVENT_TYPE",
                    sequence=entry.sequence,
                    message=f"unsupported event_type {entry.event_type!r}",
                )
            )
        if entry.previous_hash != expected_prev:
            issues.append(
                VerificationIssue(
                    code="PREV_HASH_MISMATCH",
                    sequence=entry.sequence,
                    message="previous_hash does not match prior entry_hash",
                )
            )
        recomputed = compute_entry_hash(
            sequence=entry.sequence,
            timestamp=entry.timestamp,
            event_type=entry.event_type,
            actor_id=entry.actor_id,
            payload=entry.payload,
            previous_hash=entry.previous_hash,
        )
        if entry.entry_hash != recomputed:
            issues.append(
                VerificationIssue(
                    code="HASH_TAMPERED",
                    sequence=entry.sequence,
                    message="entry_hash does not match recomputed payload digest",
                )
            )

        try:
            dt = parse_utc_timestamp(entry.timestamp)
            if prev_dt is not None and dt < prev_dt:
                issues.append(
                    VerificationIssue(
                        code="TIMESTAMP_REGRESSION",
                        sequence=entry.sequence,
                        message="entry timestamp precedes previous entry timestamp",
                    )
                )
            prev_dt = dt
        except AuditError as exc:
            issues.append(
                VerificationIssue(
                    code="INVALID_TIMESTAMP",
                    sequence=entry.sequence,
                    message=str(exc),
                )
            )

        if entry.event_type == "model_registration":
            model_id = str(entry.payload.get("model_id", ""))
            version = str(entry.payload.get("version", ""))
            registered_models.add((model_id, version))
        elif entry.event_type == "ai_decision":
            decision_id = str(entry.payload.get("decision_id", ""))
            model_id = str(entry.payload.get("model_id", ""))
            version = str(entry.payload.get("model_version", ""))
            if strict_lineage and (model_id, version) not in registered_models:
                issues.append(
                    VerificationIssue(
                        code="UNREGISTERED_MODEL",
                        sequence=entry.sequence,
                        message=f"decision references unregistered model {model_id}@{version}",
                    )
                )
            if decision_id in seen_decisions:
                issues.append(
                    VerificationIssue(
                        code="DUPLICATE_DECISION",
                        sequence=entry.sequence,
                        message=f"duplicate decision_id {decision_id!r}",
                    )
                )
            seen_decisions.add(decision_id)
        elif entry.event_type == "human_override":
            target_id = str(entry.payload.get("target_decision_id", ""))
            if strict_lineage and target_id not in seen_decisions:
                issues.append(
                    VerificationIssue(
                        code="ORPHAN_OVERRIDE",
                        sequence=entry.sequence,
                        message=f"override targets unknown decision_id {target_id!r}",
                    )
                )

        expected_prev = entry.entry_hash

    head = entries[-1].entry_hash if entries else genesis_hash
    merkle = compute_merkle_root([e.entry_hash for e in entries])
    return VerificationReport(
        valid=len(issues) == 0,
        entries_checked=len(entries),
        head_hash=head,
        merkle_root=merkle,
        issues=issues,
    )


def verify_pack(pack: AuditPack | Mapping[str, Any]) -> VerificationReport:
    """Verify a complete sealed AuditPack including manifest, Merkle root, and chain."""
    resolved = pack if isinstance(pack, AuditPack) else AuditPack.from_dict(pack)
    chain_report = verify_chain(
        resolved.entries,
        genesis_hash=resolved.genesis_hash,
        strict_lineage=resolved.strict_lineage,
    )
    issues = list(chain_report.issues)

    if resolved.head_hash != chain_report.head_hash:
        issues.append(
            VerificationIssue(
                code="HEAD_HASH_MISMATCH",
                sequence=None,
                message="pack head_hash does not match final chain entry_hash",
            )
        )
    if resolved.merkle_root != chain_report.merkle_root:
        issues.append(
            VerificationIssue(
                code="MERKLE_MISMATCH",
                sequence=None,
                message="pack merkle_root does not match recomputed Merkle root",
            )
        )

    expected_summary = _build_summary(resolved.entries)
    if resolved.summary != expected_summary:
        issues.append(
            VerificationIssue(
                code="SUMMARY_MISMATCH",
                sequence=None,
                message="pack summary statistics do not match ledger entries",
            )
        )

    expected_digest = _compute_pack_digest(
        pack_id=resolved.pack_id,
        jurisdiction=resolved.jurisdiction,
        regulation=resolved.regulation,
        sealed_at=resolved.sealed_at,
        strict_lineage=resolved.strict_lineage,
        genesis_hash=resolved.genesis_hash,
        head_hash=resolved.head_hash,
        merkle_root=resolved.merkle_root,
        summary=resolved.summary,
    )
    if resolved.pack_digest != expected_digest:
        issues.append(
            VerificationIssue(
                code="PACK_DIGEST_MISMATCH",
                sequence=None,
                message="pack_digest does not match canonical manifest digest",
            )
        )

    return VerificationReport(
        valid=len(issues) == 0,
        entries_checked=chain_report.entries_checked,
        head_hash=chain_report.head_hash,
        merkle_root=chain_report.merkle_root,
        issues=issues,
    )


def build_demo_pack() -> AuditPack:
    """Construct a deterministic demonstration audit pack for credit underwriting."""
    ledger = AuditLedger(strict_lineage=True)
    ledger.register_model(
        timestamp="2026-01-15T09:00:00Z",
        actor_id="ml-governance-bot",
        model_id="credit-underwriter-v2",
        version="2.4.1",
        artifact_digest="sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
        risk_tier="high",
        approved_by="model-risk-committee",
        notes="Annual SR 11-7 validation passed.",
    )
    ledger.record_decision(
        timestamp="2026-01-15T10:12:04Z",
        actor_id="underwriting-service",
        decision_id="DEC-2026-0001",
        model_id="credit-underwriter-v2",
        model_version="2.4.1",
        subject_id="APP-88412",
        outcome="decline",
        confidence=0.8125,
        input_digest="sha256:3c9909afec25354d551dae21590bb26e38d53f2173b8d3dc3eee4c047e7ab1c1",
        policy_version="credit-policy-2026.1",
        rationale="Debt-to-income ratio above automated approval threshold.",
    )
    ledger.record_decision(
        timestamp="2026-01-15T10:15:30Z",
        actor_id="underwriting-service",
        decision_id="DEC-2026-0002",
        model_id="credit-underwriter-v2",
        model_version="2.4.1",
        subject_id="APP-88413",
        outcome="approve",
        confidence=0.941,
        input_digest="sha256:6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b",
        policy_version="credit-policy-2026.1",
        rationale="All automated risk checks passed.",
    )
    ledger.record_override(
        timestamp="2026-01-15T11:02:18Z",
        actor_id="senior-underwriter-19",
        override_id="OVR-2026-0001",
        target_decision_id="DEC-2026-0001",
        new_outcome="approve_with_conditions",
        justification="Verified supplemental liquidity reserve documentation not in automated feed.",
        authority_role="senior_credit_officer",
    )
    ledger.record_attestation(
        timestamp="2026-01-15T17:00:00Z",
        actor_id="chief-compliance-officer",
        attestation_id="ATT-2026-0115",
        policy_version="credit-policy-2026.1",
        scope="daily-underwriting-batch",
        statement="All automated decisions and human overrides reviewed for adverse-action notice compliance.",
    )
    return ledger.seal_pack(
        pack_id="PACK-CREDIT-2026-01-15",
        jurisdiction="US-Federal",
        regulation="ECOA / SR 11-7",
        sealed_at="2026-01-15T17:05:00Z",
    )
