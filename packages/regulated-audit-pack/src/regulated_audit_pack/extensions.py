"""Production extensions: Merkle-chained SQLite audit log, independent tamper auditor,
21 CFR Part 11 export bundle, and deterministic benchmark harness.
"""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import time
from typing import Any, Mapping, Sequence
import zipfile

from .core import (
    EVENT_TYPES,
    GENESIS_HASH,
    AuditEntry,
    AuditError,
    AuditLedger,
    AuditPack,
    canonical_json,
    compute_entry_hash,
    compute_merkle_root,
    compute_sha256,
    parse_utc_timestamp,
    verify_chain,
    verify_pack,
)

CFR11_STANDARD = "21 CFR Part 11"
CFR11_VALID_MEANINGS: tuple[str, ...] = (
    "authorship",
    "review",
    "approval",
    "responsibility",
    "verification",
)
SQLITE_SCHEMA_VERSION = "1.0.0"


def _compute_hmac(key: str, message: str) -> str:
    return hmac.new(key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class MerkleProofStep:
    """Single sibling step in a binary SHA-256 Merkle inclusion proof."""

    sibling_hash: str
    position: str  # "left" or "right"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MerkleProof:
    """Cryptographic inclusion proof linking one leaf digest to a Merkle root."""

    sequence: int
    leaf_hash: str
    merkle_root: str
    tree_size: int
    steps: list[MerkleProofStep]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence,
            "leaf_hash": self.leaf_hash,
            "merkle_root": self.merkle_root,
            "tree_size": self.tree_size,
            "steps": [step.to_dict() for step in self.steps],
        }


def build_merkle_proof(hashes: Sequence[str], index: int) -> MerkleProof:
    """Construct a binary SHA-256 Merkle inclusion proof for ``hashes[index]``."""
    if not hashes:
        raise AuditError("cannot build Merkle proof for empty hash list")
    if index < 0 or index >= len(hashes):
        raise AuditError(f"Merkle proof index {index} out of bounds for size {len(hashes)}")

    steps: list[MerkleProofStep] = []
    level = list(hashes)
    cursor = index
    while len(level) > 1:
        is_right = cursor % 2 == 1
        if is_right:
            sibling = level[cursor - 1]
            steps.append(MerkleProofStep(sibling_hash=sibling, position="left"))
        else:
            sibling = level[cursor + 1] if cursor + 1 < len(level) else level[cursor]
            steps.append(MerkleProofStep(sibling_hash=sibling, position="right"))

        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            left = level[idx]
            right = level[idx + 1] if idx + 1 < len(level) else left
            next_level.append(compute_sha256(f"{left}:{right}"))
        level = next_level
        cursor //= 2

    return MerkleProof(
        sequence=index,
        leaf_hash=hashes[index],
        merkle_root=level[0],
        tree_size=len(hashes),
        steps=steps,
    )


def verify_merkle_proof(proof: MerkleProof) -> bool:
    """Verify a binary SHA-256 Merkle inclusion proof."""
    current = proof.leaf_hash
    for step in proof.steps:
        if step.position == "left":
            current = compute_sha256(f"{step.sibling_hash}:{current}")
        elif step.position == "right":
            current = compute_sha256(f"{current}:{step.sibling_hash}")
        else:
            return False
    return current == proof.merkle_root


@dataclass(frozen=True)
class SQLiteAuditRecord:
    """Single Merkle-chained audit row persisted in SQLite."""

    entry: AuditEntry
    merkle_root: str
    signature: str = ""
    signer_meaning: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.entry.to_dict(),
            "merkle_root": self.merkle_root,
            "signature": self.signature,
            "signer_meaning": self.signer_meaning,
        }


@dataclass(frozen=True)
class MerkleCheckpoint:
    """Signed/hashed checkpoint committing to a prefix of the SQLite audit log."""

    checkpoint_id: int
    up_to_sequence: int
    head_hash: str
    merkle_root: str
    created_at: str
    checkpoint_digest: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _compute_checkpoint_digest(
    up_to_sequence: int,
    head_hash: str,
    merkle_root: str,
    created_at: str,
) -> str:
    return compute_sha256(
        canonical_json(
            {
                "up_to_sequence": up_to_sequence,
                "head_hash": head_hash,
                "merkle_root": merkle_root,
                "created_at": created_at,
            }
        )
    )


class _SQLiteBatchContext:
    """Internal context manager for single-transaction batch appends."""

    def __init__(self, log: SQLiteAuditLog) -> None:
        self._log = log
        self._prev_state = False

    def __enter__(self) -> SQLiteAuditLog:
        self._prev_state = self._log._in_batch
        self._log._in_batch = True
        return self._log

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._log._in_batch = self._prev_state
        if not self._prev_state:
            if exc_type is None:
                self._log._conn.commit()
            else:
                self._log._conn.rollback()


class SQLiteAuditLog:
    """Tamper-evident, append-only Merkle-chained SQLite audit log."""

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        *,
        strict_lineage: bool = True,
        genesis_hash: str = GENESIS_HASH,
        signing_key: str | None = None,
        synchronous: str | None = None,
    ) -> None:
        self._db_path = str(db_path)
        self._signing_key = signing_key
        self._conn = sqlite3.connect(self._db_path)
        self._conn.row_factory = sqlite3.Row
        if synchronous is not None:
            mode = synchronous.upper()
            if mode not in {"OFF", "NORMAL", "FULL", "EXTRA"}:
                raise AuditError(f"invalid SQLite synchronous mode: {synchronous!r}")
            self._conn.execute(f"PRAGMA synchronous = {mode}")
        self._init_schema(strict_lineage=strict_lineage, genesis_hash=genesis_hash)
        self._strict_lineage = self._load_meta("strict_lineage") == "1"
        self._genesis_hash = self._load_meta("genesis_hash")
        self._leaf_hashes: list[str] = []
        self._registered_models: set[tuple[str, str]] = set()
        self._decisions: dict[str, dict[str, Any]] = {}
        self._last_timestamp: datetime | None = None
        self._in_batch: bool = False
        self._hydrate_state()

    def __enter__(self) -> SQLiteAuditLog:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def close(self) -> None:
        self._conn.close()

    def batch(self) -> _SQLiteBatchContext:
        """Group multiple append_entry calls into a single atomic SQLite transaction."""
        return _SQLiteBatchContext(self)

    @property
    def db_path(self) -> str:
        return self._db_path

    @property
    def connection(self) -> sqlite3.Connection:
        return self._conn

    @property
    def count(self) -> int:
        return len(self._leaf_hashes)

    @property
    def head_hash(self) -> str:
        return self._leaf_hashes[-1] if self._leaf_hashes else self._genesis_hash

    @property
    def merkle_root(self) -> str:
        return compute_merkle_root(self._leaf_hashes)

    @property
    def strict_lineage(self) -> bool:
        return self._strict_lineage

    @property
    def genesis_hash(self) -> str:
        return self._genesis_hash

    def _init_schema(self, *, strict_lineage: bool, genesis_hash: str) -> None:
        with self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS audit_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_entries (
                    sequence INTEGER PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL,
                    merkle_root TEXT NOT NULL,
                    signature TEXT NOT NULL DEFAULT '',
                    signer_meaning TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS audit_checkpoints (
                    checkpoint_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    up_to_sequence INTEGER NOT NULL,
                    head_hash TEXT NOT NULL,
                    merkle_root TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    checkpoint_digest TEXT NOT NULL
                );

                CREATE TRIGGER IF NOT EXISTS prevent_audit_entries_update
                BEFORE UPDATE ON audit_entries
                BEGIN
                    SELECT RAISE(ABORT, 'audit_entries is append-only');
                END;

                CREATE TRIGGER IF NOT EXISTS prevent_audit_entries_delete
                BEFORE DELETE ON audit_entries
                BEGIN
                    SELECT RAISE(ABORT, 'audit_entries is append-only');
                END;
                """
            )
            self._conn.execute(
                "INSERT OR IGNORE INTO audit_metadata (key, value) VALUES (?, ?)",
                ("schema_version", SQLITE_SCHEMA_VERSION),
            )
            self._conn.execute(
                "INSERT OR IGNORE INTO audit_metadata (key, value) VALUES (?, ?)",
                ("genesis_hash", genesis_hash),
            )
            self._conn.execute(
                "INSERT OR IGNORE INTO audit_metadata (key, value) VALUES (?, ?)",
                ("strict_lineage", "1" if strict_lineage else "0"),
            )

    def _load_meta(self, key: str) -> str:
        row = self._conn.execute(
            "SELECT value FROM audit_metadata WHERE key = ?", (key,)
        ).fetchone()
        if row is None:
            raise AuditError(f"missing audit_metadata key: {key}")
        return str(row["value"])

    def _hydrate_state(self) -> None:
        rows = self._conn.execute(
            "SELECT sequence, timestamp, event_type, payload_json, entry_hash "
            "FROM audit_entries ORDER BY sequence ASC"
        ).fetchall()
        for row in rows:
            self._leaf_hashes.append(str(row["entry_hash"]))
            self._last_timestamp = parse_utc_timestamp(str(row["timestamp"]))
            payload = json.loads(str(row["payload_json"]))
            event_type = str(row["event_type"])
            if event_type == "model_registration":
                self._registered_models.add(
                    (str(payload.get("model_id", "")), str(payload.get("version", "")))
                )
            elif event_type == "ai_decision":
                self._decisions[str(payload.get("decision_id", ""))] = payload

    def append_entry(
        self,
        *,
        event_type: str,
        timestamp: str,
        actor_id: str,
        payload: Mapping[str, Any],
        signer_meaning: str = "",
    ) -> SQLiteAuditRecord:
        """Validate, hash-chain, Merkle-commit, and persist one audit entry."""
        if event_type not in EVENT_TYPES:
            raise AuditError(f"invalid event_type: {event_type!r}")
        if signer_meaning and signer_meaning not in CFR11_VALID_MEANINGS:
            raise AuditError(
                f"signer_meaning must be one of {CFR11_VALID_MEANINGS}, got {signer_meaning!r}"
            )
        dt = parse_utc_timestamp(timestamp)
        if self._last_timestamp is not None and dt < self._last_timestamp:
            raise AuditError(
                f"timestamp {timestamp!r} precedes previous entry timestamp "
                f"{self._last_timestamp.isoformat()}"
            )
        if not isinstance(actor_id, str) or not actor_id.strip():
            raise AuditError("actor_id must be a non-empty string")
        clean_actor = actor_id.strip()
        clean_ts = timestamp.strip()
        clean_payload = dict(payload)

        if event_type == "ai_decision":
            decision_id = str(clean_payload.get("decision_id", "")).strip()
            model_id = str(clean_payload.get("model_id", "")).strip()
            model_version = str(clean_payload.get("model_version", "")).strip()
            if not decision_id:
                raise AuditError("ai_decision requires decision_id")
            if decision_id in self._decisions:
                raise AuditError(f"duplicate decision_id: {decision_id!r}")
            if self._strict_lineage and (model_id, model_version) not in self._registered_models:
                raise AuditError(
                    f"unregistered model version {model_id}@{model_version}; "
                    "register model before recording decisions"
                )
        elif event_type == "human_override":
            target_id = str(clean_payload.get("target_decision_id", "")).strip()
            if self._strict_lineage and target_id not in self._decisions:
                raise AuditError(f"cannot override unknown decision_id: {target_id!r}")

        sequence = len(self._leaf_hashes)
        prev_hash = self.head_hash
        entry_hash = compute_entry_hash(
            sequence=sequence,
            timestamp=clean_ts,
            event_type=event_type,
            actor_id=clean_actor,
            payload=clean_payload,
            previous_hash=prev_hash,
        )
        candidate_leaves = [*self._leaf_hashes, entry_hash]
        merkle_root = compute_merkle_root(candidate_leaves)
        payload_json = canonical_json(clean_payload)
        signature = (
            _compute_hmac(
                self._signing_key,
                f"{entry_hash}:{merkle_root}:{signer_meaning}",
            )
            if self._signing_key
            else ""
        )

        insert_sql = """
            INSERT INTO audit_entries (
                sequence, timestamp, event_type, actor_id, payload_json,
                previous_hash, entry_hash, merkle_root, signature, signer_meaning
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = (
            sequence,
            clean_ts,
            event_type,
            clean_actor,
            payload_json,
            prev_hash,
            entry_hash,
            merkle_root,
            signature,
            signer_meaning,
        )
        if self._in_batch:
            self._conn.execute(insert_sql, params)
        else:
            with self._conn:
                self._conn.execute(insert_sql, params)

        self._leaf_hashes.append(entry_hash)
        self._last_timestamp = dt
        if event_type == "model_registration":
            self._registered_models.add(
                (str(clean_payload.get("model_id", "")), str(clean_payload.get("version", "")))
            )
        elif event_type == "ai_decision":
            self._decisions[str(clean_payload.get("decision_id", ""))] = clean_payload

        entry = AuditEntry(
            sequence=sequence,
            timestamp=clean_ts,
            event_type=event_type,
            actor_id=clean_actor,
            payload=clean_payload,
            previous_hash=prev_hash,
            entry_hash=entry_hash,
        )
        return SQLiteAuditRecord(
            entry=entry,
            merkle_root=merkle_root,
            signature=signature,
            signer_meaning=signer_meaning,
        )

    def append_ledger(self, ledger: AuditLedger, *, signer_meaning: str = "") -> list[SQLiteAuditRecord]:
        """Persist all entries from an in-memory AuditLedger into this SQLite log."""
        records: list[SQLiteAuditRecord] = []
        for entry in ledger.entries:
            records.append(
                self.append_entry(
                    event_type=entry.event_type,
                    timestamp=entry.timestamp,
                    actor_id=entry.actor_id,
                    payload=entry.payload,
                    signer_meaning=signer_meaning,
                )
            )
        return records

    def create_checkpoint(self, *, created_at: str) -> MerkleCheckpoint:
        """Persist a verifiable Merkle checkpoint for the current log state."""
        parse_utc_timestamp(created_at)
        up_to_seq = self.count - 1
        head = self.head_hash
        root = self.merkle_root
        clean_ts = created_at.strip()
        digest = _compute_checkpoint_digest(up_to_seq, head, root, clean_ts)
        cp_sql = """
            INSERT INTO audit_checkpoints (
                up_to_sequence, head_hash, merkle_root, created_at, checkpoint_digest
            ) VALUES (?, ?, ?, ?, ?)
        """
        cp_params = (up_to_seq, head, root, clean_ts, digest)
        if self._in_batch:
            cursor = self._conn.execute(cp_sql, cp_params)
            cp_id = int(cursor.lastrowid or 0)
        else:
            with self._conn:
                cursor = self._conn.execute(cp_sql, cp_params)
                cp_id = int(cursor.lastrowid or 0)
        return MerkleCheckpoint(
            checkpoint_id=cp_id,
            up_to_sequence=up_to_seq,
            head_hash=head,
            merkle_root=root,
            created_at=clean_ts,
            checkpoint_digest=digest,
        )

    def merkle_proof(self, sequence: int) -> MerkleProof:
        """Generate a Merkle inclusion proof for the entry at ``sequence``."""
        return build_merkle_proof(self._leaf_hashes, sequence)

    def get_records(self) -> list[SQLiteAuditRecord]:
        """Load all persisted records in sequence order."""
        rows = self._conn.execute(
            """
            SELECT sequence, timestamp, event_type, actor_id, payload_json,
                   previous_hash, entry_hash, merkle_root, signature, signer_meaning
            FROM audit_entries
            ORDER BY sequence ASC
            """
        ).fetchall()
        records: list[SQLiteAuditRecord] = []
        for row in rows:
            entry = AuditEntry(
                sequence=int(row["sequence"]),
                timestamp=str(row["timestamp"]),
                event_type=str(row["event_type"]),
                actor_id=str(row["actor_id"]),
                payload=json.loads(str(row["payload_json"])),
                previous_hash=str(row["previous_hash"]),
                entry_hash=str(row["entry_hash"]),
            )
            records.append(
                SQLiteAuditRecord(
                    entry=entry,
                    merkle_root=str(row["merkle_root"]),
                    signature=str(row["signature"]),
                    signer_meaning=str(row["signer_meaning"]),
                )
            )
        return records

    def get_entries(self) -> list[AuditEntry]:
        return [record.entry for record in self.get_records()]

    def seal_pack(
        self,
        *,
        pack_id: str,
        jurisdiction: str,
        regulation: str,
        sealed_at: str,
    ) -> AuditPack:
        """Seal the persisted SQLite log into a standard AuditPack."""
        ledger = AuditLedger(
            strict_lineage=self._strict_lineage,
            genesis_hash=self._genesis_hash,
        )
        for entry in self.get_entries():
            ledger.ingest_event(
                {
                    "event_type": entry.event_type,
                    "timestamp": entry.timestamp,
                    "actor_id": entry.actor_id,
                    "payload": entry.payload,
                }
            )
        return ledger.seal_pack(
            pack_id=pack_id,
            jurisdiction=jurisdiction,
            regulation=regulation,
            sealed_at=sealed_at,
        )


@dataclass(frozen=True)
class TamperFinding:
    """Single integrity or compliance finding emitted by ChainAuditor."""

    code: str
    severity: str  # "critical", "high", "medium"
    sequence: int | None
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AuditVerificationResult:
    """Structured report returned by the independent ChainAuditor."""

    valid: bool
    target: str
    entries_verified: int
    checkpoints_verified: int
    head_hash: str
    merkle_root: str
    file_sha256: str | None = None
    findings: list[TamperFinding] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "target": self.target,
            "entries_verified": self.entries_verified,
            "checkpoints_verified": self.checkpoints_verified,
            "head_hash": self.head_hash,
            "merkle_root": self.merkle_root,
            "file_sha256": self.file_sha256,
            "findings": [finding.to_dict() for finding in self.findings],
        }


@dataclass(frozen=True)
class ElectronicSignature:
    """21 CFR Part 11 § 11.50 / § 11.70 electronic signature manifestation."""

    signer_id: str
    signer_name: str
    role: str
    signed_at: str
    meaning: str
    record_digest: str
    signature_digest: str
    algorithm: str = "SHA-256"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def create(
        cls,
        *,
        signer_id: str,
        signer_name: str,
        role: str,
        signed_at: str,
        meaning: str,
        record_digest: str,
        signing_key: str | None = None,
    ) -> ElectronicSignature:
        if meaning not in CFR11_VALID_MEANINGS:
            raise AuditError(f"meaning must be one of {CFR11_VALID_MEANINGS}, got {meaning!r}")
        parse_utc_timestamp(signed_at)
        for field_name, value in (
            ("signer_id", signer_id),
            ("signer_name", signer_name),
            ("role", role),
            ("record_digest", record_digest),
        ):
            if not isinstance(value, str) or not value.strip():
                raise AuditError(f"{field_name} must be a non-empty string")
        body = canonical_json(
            {
                "signer_id": signer_id.strip(),
                "signer_name": signer_name.strip(),
                "role": role.strip(),
                "signed_at": signed_at.strip(),
                "meaning": meaning,
                "record_digest": record_digest.strip(),
            }
        )
        if signing_key:
            sig = _compute_hmac(signing_key, body)
            algo = "HMAC-SHA256"
        else:
            sig = compute_sha256(body)
            algo = "SHA-256"
        return cls(
            signer_id=signer_id.strip(),
            signer_name=signer_name.strip(),
            role=role.strip(),
            signed_at=signed_at.strip(),
            meaning=meaning,
            record_digest=record_digest.strip(),
            signature_digest=sig,
            algorithm=algo,
        )

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> ElectronicSignature:
        return cls(
            signer_id=str(raw["signer_id"]),
            signer_name=str(raw["signer_name"]),
            role=str(raw["role"]),
            signed_at=str(raw["signed_at"]),
            meaning=str(raw["meaning"]),
            record_digest=str(raw["record_digest"]),
            signature_digest=str(raw["signature_digest"]),
            algorithm=str(raw.get("algorithm", "SHA-256")),
        )


@dataclass(frozen=True)
class CFRPart11Manifest:
    """21 CFR Part 11 compliance manifest describing an exported bundle."""

    standard: str
    pack_id: str
    jurisdiction: str
    regulation: str
    exported_at: str
    head_hash: str
    merkle_root: str
    pack_digest: str
    entry_count: int
    controls_mapped: list[str]
    file_digests: dict[str, str]
    manifest_digest: str
    hmac_signature: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> CFRPart11Manifest:
        return cls(
            standard=str(raw["standard"]),
            pack_id=str(raw["pack_id"]),
            jurisdiction=str(raw["jurisdiction"]),
            regulation=str(raw["regulation"]),
            exported_at=str(raw["exported_at"]),
            head_hash=str(raw["head_hash"]),
            merkle_root=str(raw["merkle_root"]),
            pack_digest=str(raw["pack_digest"]),
            entry_count=int(raw["entry_count"]),
            controls_mapped=[str(c) for c in raw["controls_mapped"]],
            file_digests={str(k): str(v) for k, v in dict(raw["file_digests"]).items()},
            manifest_digest=str(raw["manifest_digest"]),
            hmac_signature=str(raw.get("hmac_signature", "")),
        )


@dataclass(frozen=True)
class CFRPart11Bundle:
    """Exported 21 CFR Part 11 inspection archive with manifest and SHA-256 receipt."""

    manifest: CFRPart11Manifest
    signatures: list[ElectronicSignature]
    archive_bytes: bytes
    archive_sha256: str
    output_path: str | None = None

    def to_receipt(self) -> dict[str, Any]:
        return {
            "standard": self.manifest.standard,
            "pack_id": self.manifest.pack_id,
            "entry_count": self.manifest.entry_count,
            "head_hash": self.manifest.head_hash,
            "merkle_root": self.manifest.merkle_root,
            "manifest_digest": self.manifest.manifest_digest,
            "archive_sha256": self.archive_sha256,
            "archive_bytes_len": len(self.archive_bytes),
            "signature_count": len(self.signatures),
            "output_path": self.output_path,
        }


def _compute_manifest_digest(manifest_body: Mapping[str, Any]) -> str:
    return compute_sha256(canonical_json(manifest_body))


class CFRPart11Exporter:
    """Exports sealed audit packs into 21 CFR Part 11-aligned inspection bundles."""

    CONTROLS_MAPPED: tuple[str, ...] = (
        "11.10(b) Accurate human-readable and electronic copies",
        "11.10(e) Computer-generated time-stamped audit trails",
        "11.50(a) Electronic signature manifestations (name, timestamp, meaning)",
        "11.70 Signature/record cryptographic linking",
    )

    @classmethod
    def export_bundle(
        cls,
        pack: AuditPack,
        *,
        exported_at: str,
        signatures: Sequence[ElectronicSignature],
        signing_key: str | None = None,
        output_path: str | Path | None = None,
    ) -> CFRPart11Bundle:
        """Build a deterministic ZIP bundle aligned with 21 CFR Part 11."""
        parse_utc_timestamp(exported_at)
        if not signatures:
            raise AuditError("21 CFR Part 11 bundle requires at least one ElectronicSignature")

        pack_bytes = (json.dumps(pack.to_dict(), indent=2, sort_keys=True) + "\n").encode("utf-8")
        csv_bytes = cls._render_csv(pack).encode("utf-8")
        report_bytes = cls._render_human_report(pack, signatures, exported_at.strip()).encode("utf-8")
        sigs_bytes = (
            json.dumps([sig.to_dict() for sig in signatures], indent=2, sort_keys=True) + "\n"
        ).encode("utf-8")

        files: dict[str, bytes] = {
            "audit_pack.json": pack_bytes,
            "audit_trail.csv": csv_bytes,
            "human_readable_report.txt": report_bytes,
            "signatures.json": sigs_bytes,
        }
        file_digests = {name: _sha256_bytes(content) for name, content in sorted(files.items())}

        manifest_body = {
            "standard": CFR11_STANDARD,
            "pack_id": pack.pack_id,
            "jurisdiction": pack.jurisdiction,
            "regulation": pack.regulation,
            "exported_at": exported_at.strip(),
            "head_hash": pack.head_hash,
            "merkle_root": pack.merkle_root,
            "pack_digest": pack.pack_digest,
            "entry_count": len(pack.entries),
            "controls_mapped": list(cls.CONTROLS_MAPPED),
            "file_digests": file_digests,
        }
        manifest_digest = _compute_manifest_digest(manifest_body)
        hmac_sig = _compute_hmac(signing_key, manifest_digest) if signing_key else ""
        manifest = CFRPart11Manifest(
            standard=CFR11_STANDARD,
            pack_id=pack.pack_id,
            jurisdiction=pack.jurisdiction,
            regulation=pack.regulation,
            exported_at=exported_at.strip(),
            head_hash=pack.head_hash,
            merkle_root=pack.merkle_root,
            pack_digest=pack.pack_digest,
            entry_count=len(pack.entries),
            controls_mapped=list(cls.CONTROLS_MAPPED),
            file_digests=file_digests,
            manifest_digest=manifest_digest,
            hmac_signature=hmac_sig,
        )
        manifest_bytes = (
            json.dumps(manifest.to_dict(), indent=2, sort_keys=True) + "\n"
        ).encode("utf-8")

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name in sorted([*files.keys(), "manifest.json"]):
                content = manifest_bytes if name == "manifest.json" else files[name]
                info = zipfile.ZipInfo(filename=name, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(info, content)

        archive_bytes = buf.getvalue()
        archive_sha256 = _sha256_bytes(archive_bytes)
        written_path: str | None = None
        if output_path is not None:
            target = Path(output_path)
            target.write_bytes(archive_bytes)
            written_path = str(target)

        return CFRPart11Bundle(
            manifest=manifest,
            signatures=list(signatures),
            archive_bytes=archive_bytes,
            archive_sha256=archive_sha256,
            output_path=written_path,
        )

    @staticmethod
    def _render_csv(pack: AuditPack) -> str:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "sequence",
                "timestamp",
                "event_type",
                "actor_id",
                "previous_hash",
                "entry_hash",
                "payload_json",
            ]
        )
        for entry in pack.entries:
            writer.writerow(
                [
                    entry.sequence,
                    entry.timestamp,
                    entry.event_type,
                    entry.actor_id,
                    entry.previous_hash,
                    entry.entry_hash,
                    canonical_json(entry.payload),
                ]
            )
        return out.getvalue()

    @staticmethod
    def _render_human_report(
        pack: AuditPack,
        signatures: Sequence[ElectronicSignature],
        exported_at: str,
    ) -> str:
        lines = [
            "21 CFR PART 11 ELECTRONIC AUDIT INSPECTION REPORT",
            "=" * 64,
            f"Pack ID:      {pack.pack_id}",
            f"Jurisdiction: {pack.jurisdiction}",
            f"Regulation:   {pack.regulation}",
            f"Sealed At:    {pack.sealed_at}",
            f"Exported At:  {exported_at}",
            f"Entries:      {pack.summary.total_entries}",
            f"Head Hash:    {pack.head_hash}",
            f"Merkle Root:  {pack.merkle_root}",
            f"Pack Digest:  {pack.pack_digest}",
            "",
            "ELECTRONIC SIGNATURE MANIFESTATIONS (§ 11.50)",
            "-" * 64,
        ]
        for sig in signatures:
            lines.append(
                f"- Signer: {sig.signer_name} ({sig.signer_id}, {sig.role}) | "
                f"Signed At: {sig.signed_at} | Meaning: {sig.meaning} | "
                f"Algorithm: {sig.algorithm} | Digest: {sig.signature_digest}"
            )
        lines.extend(["", "AUDIT TRAIL ENTRIES (§ 11.10(e))", "-" * 64])
        for entry in pack.entries:
            lines.append(
                f"[{entry.sequence:04d}] {entry.timestamp} | {entry.event_type} | "
                f"actor={entry.actor_id} | hash={entry.entry_hash[:16]}..."
            )
        return "\n".join(lines) + "\n"


class ChainAuditor:
    """Independent verifier detecting single-byte tampering in SQLite logs and CFR 11 bundles."""

    def audit_sqlite(
        self,
        source: str | Path | sqlite3.Connection | SQLiteAuditLog,
        *,
        signing_key: str | None = None,
        expected_merkle_root: str | None = None,
        expected_head_hash: str | None = None,
        expected_file_sha256: str | None = None,
    ) -> AuditVerificationResult:
        """Independently verify a Merkle-chained SQLite audit log."""
        findings: list[TamperFinding] = []
        close_after = False
        file_sha256: str | None = None
        target_label = ":memory:"

        if isinstance(source, SQLiteAuditLog):
            conn = source.connection
            target_label = source.db_path
            if target_label != ":memory:" and Path(target_label).is_file():
                file_sha256 = _sha256_file(Path(target_label))
        elif isinstance(source, sqlite3.Connection):
            conn = source
        else:
            path = Path(source)
            target_label = str(path)
            if not path.is_file():
                return AuditVerificationResult(
                    valid=False,
                    target=target_label,
                    entries_verified=0,
                    checkpoints_verified=0,
                    head_hash=GENESIS_HASH,
                    merkle_root=GENESIS_HASH,
                    file_sha256=None,
                    findings=[
                        TamperFinding(
                            code="FILE_NOT_FOUND",
                            severity="critical",
                            sequence=None,
                            detail=f"SQLite audit file does not exist: {target_label}",
                        )
                    ],
                )
            file_sha256 = _sha256_file(path)
            if expected_file_sha256 is not None and file_sha256 != expected_file_sha256:
                findings.append(
                    TamperFinding(
                        code="FILE_DIGEST_MISMATCH",
                        severity="critical",
                        sequence=None,
                        detail="SQLite file SHA-256 differs from expected anchor digest",
                    )
                )
            try:
                conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
                conn.row_factory = sqlite3.Row
                close_after = True
            except sqlite3.DatabaseError as exc:
                findings.append(
                    TamperFinding(
                        code="SQLITE_CORRUPTION",
                        severity="critical",
                        sequence=None,
                        detail=f"Unable to open SQLite database: {exc}",
                    )
                )
                return AuditVerificationResult(
                    valid=False,
                    target=target_label,
                    entries_verified=0,
                    checkpoints_verified=0,
                    head_hash=GENESIS_HASH,
                    merkle_root=GENESIS_HASH,
                    file_sha256=file_sha256,
                    findings=findings,
                )

        try:
            return self._verify_sqlite_connection(
                conn=conn,
                target_label=target_label,
                file_sha256=file_sha256,
                findings=findings,
                signing_key=signing_key,
                expected_merkle_root=expected_merkle_root,
                expected_head_hash=expected_head_hash,
            )
        except sqlite3.DatabaseError as exc:
            findings.append(
                TamperFinding(
                    code="SQLITE_CORRUPTION",
                    severity="critical",
                    sequence=None,
                    detail=f"SQLite database error during verification: {exc}",
                )
            )
            return AuditVerificationResult(
                valid=False,
                target=target_label,
                entries_verified=0,
                checkpoints_verified=0,
                head_hash=GENESIS_HASH,
                merkle_root=GENESIS_HASH,
                file_sha256=file_sha256,
                findings=findings,
            )
        finally:
            if close_after:
                conn.close()

    def _verify_sqlite_connection(
        self,
        *,
        conn: sqlite3.Connection,
        target_label: str,
        file_sha256: str | None,
        findings: list[TamperFinding],
        signing_key: str | None,
        expected_merkle_root: str | None,
        expected_head_hash: str | None,
    ) -> AuditVerificationResult:
        # 1. SQLite B-tree / page-level integrity check (catches raw byte corruption)
        integrity_rows = conn.execute("PRAGMA integrity_check").fetchall()
        integrity_msgs = [str(row[0]) for row in integrity_rows]
        if integrity_msgs != ["ok"]:
            findings.append(
                TamperFinding(
                    code="SQLITE_INTEGRITY_FAILED",
                    severity="critical",
                    sequence=None,
                    detail="; ".join(integrity_msgs),
                )
            )

        # 2. Verify append-only triggers remain installed
        trigger_names = {
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'trigger'"
            ).fetchall()
        }
        required_triggers = {"prevent_audit_entries_update", "prevent_audit_entries_delete"}
        missing_triggers = sorted(required_triggers - trigger_names)
        if missing_triggers:
            findings.append(
                TamperFinding(
                    code="APPEND_ONLY_TRIGGERS_MISSING",
                    severity="high",
                    sequence=None,
                    detail=f"missing append-only triggers: {', '.join(missing_triggers)}",
                )
            )

        # 3. Load metadata
        meta = {
            str(row[0]): str(row[1])
            for row in conn.execute("SELECT key, value FROM audit_metadata").fetchall()
        }
        genesis_hash = meta.get("genesis_hash", GENESIS_HASH)
        strict_lineage = meta.get("strict_lineage", "1") == "1"

        # 4. Load and independently verify every row
        rows = conn.execute(
            """
            SELECT sequence, timestamp, event_type, actor_id, payload_json,
                   previous_hash, entry_hash, merkle_root, signature, signer_meaning
            FROM audit_entries
            ORDER BY sequence ASC
            """
        ).fetchall()

        entries: list[AuditEntry] = []
        running_leaves: list[str] = []
        running_roots: dict[int, str] = {}
        entry_hashes_by_seq: dict[int, str] = {}

        for row in rows:
            seq = int(row["sequence"])
            raw_payload_json = str(row["payload_json"])
            try:
                parsed_payload = json.loads(raw_payload_json)
            except json.JSONDecodeError as exc:
                findings.append(
                    TamperFinding(
                        code="CORRUPT_PAYLOAD_JSON",
                        severity="critical",
                        sequence=seq,
                        detail=f"payload_json is not valid JSON: {exc}",
                    )
                )
                parsed_payload = {}

            if isinstance(parsed_payload, dict) and canonical_json(parsed_payload) != raw_payload_json:
                findings.append(
                    TamperFinding(
                        code="NON_CANONICAL_PAYLOAD_BYTES",
                        severity="high",
                        sequence=seq,
                        detail="payload_json bytes differ from canonical JSON serialization",
                    )
                )

            entry = AuditEntry(
                sequence=seq,
                timestamp=str(row["timestamp"]),
                event_type=str(row["event_type"]),
                actor_id=str(row["actor_id"]),
                payload=parsed_payload if isinstance(parsed_payload, dict) else {},
                previous_hash=str(row["previous_hash"]),
                entry_hash=str(row["entry_hash"]),
            )
            entries.append(entry)
            running_leaves.append(entry.entry_hash)
            expected_root = compute_merkle_root(running_leaves)
            running_roots[seq] = expected_root
            entry_hashes_by_seq[seq] = entry.entry_hash

            if str(row["merkle_root"]) != expected_root:
                findings.append(
                    TamperFinding(
                        code="RUNNING_MERKLE_MISMATCH",
                        severity="critical",
                        sequence=seq,
                        detail="stored running merkle_root does not match recomputed Merkle root",
                    )
                )

            if signing_key is not None:
                expected_sig = _compute_hmac(
                    signing_key,
                    f"{entry.entry_hash}:{row['merkle_root']}:{row['signer_meaning']}",
                )
                if not hmac.compare_digest(str(row["signature"]), expected_sig):
                    findings.append(
                        TamperFinding(
                            code="ENTRY_SIGNATURE_INVALID",
                            severity="critical",
                            sequence=seq,
                            detail="HMAC entry signature failed verification",
                        )
                    )

        # 5. Core hash-chain, timestamp, and lineage verification
        chain_report = verify_chain(
            entries,
            genesis_hash=genesis_hash,
            strict_lineage=strict_lineage,
        )
        for issue in chain_report.issues:
            findings.append(
                TamperFinding(
                    code=issue.code,
                    severity="critical",
                    sequence=issue.sequence,
                    detail=issue.message,
                )
            )

        # 6. Verify all checkpoints
        checkpoints = conn.execute(
            """
            SELECT checkpoint_id, up_to_sequence, head_hash, merkle_root,
                   created_at, checkpoint_digest
            FROM audit_checkpoints
            ORDER BY checkpoint_id ASC
            """
        ).fetchall()
        for cp in checkpoints:
            cp_id = int(cp["checkpoint_id"])
            up_to = int(cp["up_to_sequence"])
            cp_head = str(cp["head_hash"])
            cp_root = str(cp["merkle_root"])
            cp_ts = str(cp["created_at"])
            cp_digest = str(cp["checkpoint_digest"])

            expected_cp_digest = _compute_checkpoint_digest(up_to, cp_head, cp_root, cp_ts)
            if cp_digest != expected_cp_digest:
                findings.append(
                    TamperFinding(
                        code="CHECKPOINT_DIGEST_MISMATCH",
                        severity="critical",
                        sequence=up_to,
                        detail=f"checkpoint {cp_id} digest mismatch",
                    )
                )
            if up_to >= 0:
                if entry_hashes_by_seq.get(up_to) != cp_head or running_roots.get(up_to) != cp_root:
                    findings.append(
                        TamperFinding(
                            code="CHECKPOINT_CHAIN_DIVERGENCE",
                            severity="critical",
                            sequence=up_to,
                            detail=f"checkpoint {cp_id} diverges from audit_entries at sequence {up_to}",
                        )
                    )

        # 7. External anchor checks
        if expected_head_hash is not None and chain_report.head_hash != expected_head_hash:
            findings.append(
                TamperFinding(
                    code="EXPECTED_HEAD_MISMATCH",
                    severity="critical",
                    sequence=None,
                    detail="recomputed head_hash differs from expected anchor",
                )
            )
        if expected_merkle_root is not None and chain_report.merkle_root != expected_merkle_root:
            findings.append(
                TamperFinding(
                    code="EXPECTED_MERKLE_MISMATCH",
                    severity="critical",
                    sequence=None,
                    detail="recomputed merkle_root differs from expected anchor",
                )
            )

        return AuditVerificationResult(
            valid=len(findings) == 0,
            target=target_label,
            entries_verified=len(entries),
            checkpoints_verified=len(checkpoints),
            head_hash=chain_report.head_hash,
            merkle_root=chain_report.merkle_root,
            file_sha256=file_sha256,
            findings=findings,
        )

    def audit_cfr11_bundle(
        self,
        bundle: str | Path | bytes | CFRPart11Bundle,
        *,
        signing_key: str | None = None,
    ) -> AuditVerificationResult:
        """Independently verify a 21 CFR Part 11 ZIP bundle for single-byte tampering."""
        findings: list[TamperFinding] = []
        if isinstance(bundle, CFRPart11Bundle):
            raw_bytes = bundle.archive_bytes
            target_label = bundle.output_path or f"cfr11:{bundle.manifest.pack_id}"
        elif isinstance(bundle, bytes):
            raw_bytes = bundle
            target_label = "cfr11:bytes"
        else:
            path = Path(bundle)
            target_label = str(path)
            raw_bytes = path.read_bytes()

        archive_sha = _sha256_bytes(raw_bytes)
        try:
            zf = zipfile.ZipFile(io.BytesIO(raw_bytes), mode="r")
        except zipfile.BadZipFile as exc:
            return AuditVerificationResult(
                valid=False,
                target=target_label,
                entries_verified=0,
                checkpoints_verified=0,
                head_hash=GENESIS_HASH,
                merkle_root=GENESIS_HASH,
                file_sha256=archive_sha,
                findings=[
                    TamperFinding(
                        code="CORRUPT_ZIP_ARCHIVE",
                        severity="critical",
                        sequence=None,
                        detail=f"bundle is not a valid ZIP archive: {exc}",
                    )
                ],
            )

        with zf:
            bad_member = zf.testzip()
            if bad_member is not None:
                findings.append(
                    TamperFinding(
                        code="ZIP_CRC_CORRUPTION",
                        severity="critical",
                        sequence=None,
                        detail=f"CRC check failed for archive member: {bad_member}",
                    )
                )

            required_files = {
                "manifest.json",
                "audit_pack.json",
                "audit_trail.csv",
                "human_readable_report.txt",
                "signatures.json",
            }
            present_files = set(zf.namelist())
            missing = sorted(required_files - present_files)
            if missing:
                findings.append(
                    TamperFinding(
                        code="MISSING_BUNDLE_FILES",
                        severity="critical",
                        sequence=None,
                        detail=f"bundle missing required files: {', '.join(missing)}",
                    )
                )
                return AuditVerificationResult(
                    valid=False,
                    target=target_label,
                    entries_verified=0,
                    checkpoints_verified=0,
                    head_hash=GENESIS_HASH,
                    merkle_root=GENESIS_HASH,
                    file_sha256=archive_sha,
                    findings=findings,
                )

            try:
                manifest = CFRPart11Manifest.from_dict(
                    json.loads(zf.read("manifest.json").decode("utf-8"))
                )
            except (KeyError, ValueError, UnicodeDecodeError) as exc:
                findings.append(
                    TamperFinding(
                        code="INVALID_MANIFEST",
                        severity="critical",
                        sequence=None,
                        detail=f"unable to parse manifest.json: {exc}",
                    )
                )
                return AuditVerificationResult(
                    valid=False,
                    target=target_label,
                    entries_verified=0,
                    checkpoints_verified=0,
                    head_hash=GENESIS_HASH,
                    merkle_root=GENESIS_HASH,
                    file_sha256=archive_sha,
                    findings=findings,
                )

            # Verify every file digest listed in manifest
            for filename, expected_digest in manifest.file_digests.items():
                if filename not in present_files:
                    findings.append(
                        TamperFinding(
                            code="MISSING_MANIFEST_FILE",
                            severity="critical",
                            sequence=None,
                            detail=f"manifest references missing file: {filename}",
                        )
                    )
                    continue
                actual_digest = _sha256_bytes(zf.read(filename))
                if actual_digest != expected_digest:
                    findings.append(
                        TamperFinding(
                            code="BUNDLE_FILE_TAMPERED",
                            severity="critical",
                            sequence=None,
                            detail=f"SHA-256 mismatch for {filename}",
                        )
                    )

            # Verify manifest_digest and optional HMAC
            manifest_body = {
                "standard": manifest.standard,
                "pack_id": manifest.pack_id,
                "jurisdiction": manifest.jurisdiction,
                "regulation": manifest.regulation,
                "exported_at": manifest.exported_at,
                "head_hash": manifest.head_hash,
                "merkle_root": manifest.merkle_root,
                "pack_digest": manifest.pack_digest,
                "entry_count": manifest.entry_count,
                "controls_mapped": manifest.controls_mapped,
                "file_digests": manifest.file_digests,
            }
            if manifest.manifest_digest != _compute_manifest_digest(manifest_body):
                findings.append(
                    TamperFinding(
                        code="MANIFEST_DIGEST_MISMATCH",
                        severity="critical",
                        sequence=None,
                        detail="manifest_digest does not match canonical manifest content",
                    )
                )
            if signing_key is not None:
                expected_hmac = _compute_hmac(signing_key, manifest.manifest_digest)
                if not hmac.compare_digest(manifest.hmac_signature, expected_hmac):
                    findings.append(
                        TamperFinding(
                            code="MANIFEST_HMAC_INVALID",
                            severity="critical",
                            sequence=None,
                            detail="manifest HMAC signature failed verification",
                        )
                    )

            # Verify embedded AuditPack
            pack_raw = json.loads(zf.read("audit_pack.json").decode("utf-8"))
            pack = AuditPack.from_dict(pack_raw)
            pack_report = verify_pack(pack)
            for issue in pack_report.issues:
                findings.append(
                    TamperFinding(
                        code=issue.code,
                        severity="critical",
                        sequence=issue.sequence,
                        detail=issue.message,
                    )
                )
            if pack.merkle_root != manifest.merkle_root or pack.head_hash != manifest.head_hash:
                findings.append(
                    TamperFinding(
                        code="MANIFEST_PACK_MISMATCH",
                        severity="critical",
                        sequence=None,
                        detail="manifest root/head hashes do not match embedded audit_pack.json",
                    )
                )

            # Verify 21 CFR Part 11 signatures (§ 11.50 / § 11.70)
            sigs_raw = json.loads(zf.read("signatures.json").decode("utf-8"))
            if not isinstance(sigs_raw, list) or not sigs_raw:
                findings.append(
                    TamperFinding(
                        code="MISSING_SIGNATURES",
                        severity="critical",
                        sequence=None,
                        detail="signatures.json must contain at least one electronic signature",
                    )
                )
            else:
                for idx, sig_dict in enumerate(sigs_raw):
                    sig = ElectronicSignature.from_dict(sig_dict)
                    if sig.record_digest != pack.pack_digest:
                        findings.append(
                            TamperFinding(
                                code="SIGNATURE_RECORD_LINK_BROKEN",
                                severity="critical",
                                sequence=idx,
                                detail="signature record_digest does not match pack_digest",
                            )
                        )
                    sig_body = canonical_json(
                        {
                            "signer_id": sig.signer_id,
                            "signer_name": sig.signer_name,
                            "role": sig.role,
                            "signed_at": sig.signed_at,
                            "meaning": sig.meaning,
                            "record_digest": sig.record_digest,
                        }
                    )
                    if sig.algorithm == "HMAC-SHA256":
                        if signing_key is None:
                            findings.append(
                                TamperFinding(
                                    code="SIGNING_KEY_REQUIRED",
                                    severity="high",
                                    sequence=idx,
                                    detail="HMAC-SHA256 signature requires signing_key for verification",
                                )
                            )
                        elif not hmac.compare_digest(
                            sig.signature_digest, _compute_hmac(signing_key, sig_body)
                        ):
                            findings.append(
                                TamperFinding(
                                    code="SIGNATURE_TAMPERED",
                                    severity="critical",
                                    sequence=idx,
                                    detail="HMAC-SHA256 signature verification failed",
                                )
                            )
                    elif sig.signature_digest != compute_sha256(sig_body):
                        findings.append(
                            TamperFinding(
                                code="SIGNATURE_TAMPERED",
                                severity="critical",
                                sequence=idx,
                                detail="SHA-256 signature digest mismatch",
                            )
                        )

        return AuditVerificationResult(
            valid=len(findings) == 0,
            target=target_label,
            entries_verified=pack_report.entries_checked,
            checkpoints_verified=0,
            head_hash=pack_report.head_hash,
            merkle_root=pack_report.merkle_root,
            file_sha256=archive_sha,
            findings=findings,
        )


def run_benchmark(num_entries: int = 64) -> dict[str, Any]:
    """Run a fast, deterministic scale benchmark (<= 200ms) and return JSON receipts."""
    if num_entries < 2:
        raise AuditError("num_entries must be at least 2")

    signing_key = "bench-deterministic-key-2026"
    base_time = datetime(2026, 1, 15, 9, 0, 0, tzinfo=timezone.utc)
    t_total_start = time.perf_counter()

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "audit.sqlite"
        bundle_path = Path(tmpdir) / "cfr11_bundle.zip"
        tampered_path = Path(tmpdir) / "audit_tampered.sqlite"

        t0 = time.perf_counter()
        with SQLiteAuditLog(
            db_path,
            strict_lineage=True,
            signing_key=signing_key,
            synchronous="OFF",
        ) as log:
            sealed_ts = (base_time + timedelta(seconds=num_entries + 1)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
            with log.batch():
                log.append_entry(
                    event_type="model_registration",
                    timestamp=base_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    actor_id="bench-governance",
                    payload={
                        "model_id": "clinical-triage-v3",
                        "version": "3.1.0",
                        "artifact_digest": "sha256:benchmodeldigest0001",
                        "risk_tier": "high",
                        "approved_by": "qa-board",
                        "notes": "Benchmark model registration.",
                    },
                    signer_meaning="approval",
                )
                for idx in range(1, num_entries):
                    ts = (base_time + timedelta(seconds=idx)).strftime("%Y-%m-%dT%H:%M:%SZ")
                    log.append_entry(
                        event_type="ai_decision",
                        timestamp=ts,
                        actor_id="triage-engine",
                        payload={
                            "decision_id": f"DEC-BENCH-{idx:05d}",
                            "model_id": "clinical-triage-v3",
                            "model_version": "3.1.0",
                            "subject_id": f"PAT-{idx:05d}",
                            "outcome": "escalate" if idx % 5 == 0 else "routine",
                            "confidence": round(0.75 + (idx % 20) * 0.01, 4),
                            "input_digest": f"sha256:input{idx:05d}",
                            "policy_version": "cfr11-policy-2026.1",
                            "rationale": "Deterministic benchmark decision.",
                        },
                        signer_meaning="authorship",
                    )
                log.create_checkpoint(created_at=sealed_ts)
            append_ms = (time.perf_counter() - t0) * 1000.0

            t_proof = time.perf_counter()
            proof = log.merkle_proof(num_entries // 2)
            proof_valid = verify_merkle_proof(proof)
            merkle_proof_ms = (time.perf_counter() - t_proof) * 1000.0

            pack = log.seal_pack(
                pack_id="PACK-BENCH-2026",
                jurisdiction="US-FDA",
                regulation="21 CFR Part 11",
                sealed_at=sealed_ts,
            )

        auditor = ChainAuditor()
        t_audit = time.perf_counter()
        sqlite_report = auditor.audit_sqlite(db_path, signing_key=signing_key)
        sqlite_audit_ms = (time.perf_counter() - t_audit) * 1000.0

        # Flip 1 byte in a copy of the SQLite file inside a stored payload string
        # (flip every occurrence in case B-tree page splits left stale copies in free space)
        raw_db = bytearray(db_path.read_bytes())
        marker = b"DEC-BENCH-00001"
        offset = raw_db.find(marker)
        if offset != -1:
            while offset != -1:
                raw_db[offset + len(marker) - 1] ^= 0x01
                offset = raw_db.find(marker, offset + len(marker))
        else:
            raw_db[-1] ^= 0x01
        tampered_path.write_bytes(bytes(raw_db))
        tamper_report = auditor.audit_sqlite(tampered_path, signing_key=signing_key)

        t_export = time.perf_counter()
        sig = ElectronicSignature.create(
            signer_id="qa-lead-01",
            signer_name="Dr. Elena Vance",
            role="Quality Assurance Director",
            signed_at=sealed_ts,
            meaning="approval",
            record_digest=pack.pack_digest,
            signing_key=signing_key,
        )
        bundle = CFRPart11Exporter.export_bundle(
            pack,
            exported_at=sealed_ts,
            signatures=[sig],
            signing_key=signing_key,
            output_path=bundle_path,
        )
        cfr11_export_ms = (time.perf_counter() - t_export) * 1000.0

        t_bundle_audit = time.perf_counter()
        bundle_report = auditor.audit_cfr11_bundle(bundle_path, signing_key=signing_key)
        cfr11_audit_ms = (time.perf_counter() - t_bundle_audit) * 1000.0

    total_ms = (time.perf_counter() - t_total_start) * 1000.0
    entries_per_sec = round((num_entries / (append_ms / 1000.0)), 2) if append_ms > 0 else 0.0

    return {
        "benchmark": "regulated-audit-pack",
        "status": "ok"
        if (
            sqlite_report.valid
            and not tamper_report.valid
            and proof_valid
            and bundle_report.valid
        )
        else "failed",
        "entries_appended": num_entries,
        "entries_per_sec": entries_per_sec,
        "timings_ms": {
            "sqlite_append": round(append_ms, 3),
            "merkle_proof_verify": round(merkle_proof_ms, 3),
            "sqlite_audit": round(sqlite_audit_ms, 3),
            "cfr11_export": round(cfr11_export_ms, 3),
            "cfr11_audit": round(cfr11_audit_ms, 3),
            "total": round(total_ms, 3),
        },
        "receipts": {
            "head_hash": sqlite_report.head_hash,
            "merkle_root": sqlite_report.merkle_root,
            "merkle_proof_valid": proof_valid,
            "sqlite_audit_valid": sqlite_report.valid,
            "single_byte_tamper_detected": not tamper_report.valid,
            "tamper_finding_codes": [f.code for f in tamper_report.findings],
            "cfr11_bundle_valid": bundle_report.valid,
            "cfr11_archive_sha256": bundle.archive_sha256,
        },
    }
