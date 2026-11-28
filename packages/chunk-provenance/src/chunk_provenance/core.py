"""Core domain models and provenance engine for versioned document chunking."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any


class ProvenanceError(Exception):
    """Base exception for chunk provenance errors."""


class ValidationError(ProvenanceError):
    """Raised when configuration or input data fails validation."""


class TenantIsolationError(ProvenanceError):
    """Raised when an operation attempts to access data owned by another tenant."""


def sha256_hex(*parts: str) -> str:
    """Compute a deterministic SHA-256 hex digest over length-prefixed string parts."""
    hasher = hashlib.sha256()
    for part in parts:
        encoded = part.encode("utf-8")
        hasher.update(f"{len(encoded)}:".encode("ascii"))
        hasher.update(encoded)
        hasher.update(b"|")
    return hasher.hexdigest()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _validate_identifier(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} must be a non-empty string.")
    if value != value.strip():
        raise ValidationError(f"{field_name} must not have leading or trailing whitespace.")
    return value


@dataclass(frozen=True)
class ChunkingConfig:
    """Deterministic text chunking configuration."""

    chunk_size: int = 400
    chunk_overlap: int = 80
    min_chunk_size: int = 20
    strategy: str = "sentence"

    def __post_init__(self) -> None:
        if self.chunk_size <= 0:
            raise ValidationError("chunk_size must be greater than 0.")
        if self.chunk_overlap < 0:
            raise ValidationError("chunk_overlap must be >= 0.")
        if self.chunk_overlap >= self.chunk_size:
            raise ValidationError("chunk_overlap must be strictly less than chunk_size.")
        if self.min_chunk_size <= 0:
            raise ValidationError("min_chunk_size must be greater than 0.")
        if self.min_chunk_size > self.chunk_size:
            raise ValidationError("min_chunk_size must be <= chunk_size.")
        if self.strategy not in {"sentence", "sliding"}:
            raise ValidationError("strategy must be either 'sentence' or 'sliding'.")

    def config_hash(self) -> str:
        payload = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))
        return sha256_hex("config", payload)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DocumentInput:
    """Input payload for ingesting a tenant-scoped document."""

    doc_id: str
    tenant_id: str
    content: str
    source_uri: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _validate_identifier(self.doc_id, "doc_id")
        _validate_identifier(self.tenant_id, "tenant_id")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValidationError("content must be a non-empty string.")


@dataclass(frozen=True)
class ChunkRecord:
    """Immutable chunk record with SHA-256 content and lineage hashes."""

    chunk_id: str
    doc_id: str
    tenant_id: str
    version: int
    chunk_index: int
    start_offset: int
    end_offset: int
    text: str
    content_hash: str
    doc_hash: str
    parent_chunk_hash: str | None
    lineage_hash: str
    created_at: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DocumentVersion:
    """Immutable snapshot of a single document version."""

    doc_id: str
    tenant_id: str
    version: int
    doc_hash: str
    config_hash: str
    parent_version_hash: str | None
    chunk_ids: tuple[str, ...]
    created_at: str
    source_uri: str = ""
    deleted: bool = False

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["chunk_ids"] = list(self.chunk_ids)
        return data


@dataclass(frozen=True)
class TombstoneRecord:
    """Audit record proving deletion of a document version and its chunks."""

    tombstone_id: str
    tenant_id: str
    doc_id: str
    version: int
    deleted_chunk_ids: tuple[str, ...]
    doc_hash: str
    reason: str
    deleted_at: str
    tombstone_hash: str

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["deleted_chunk_ids"] = list(self.deleted_chunk_ids)
        return data


@dataclass(frozen=True)
class VersionDiff:
    """Structural diff between two versions of the same tenant document."""

    tenant_id: str
    doc_id: str
    from_version: int
    to_version: int
    reused_content_hashes: tuple[str, ...]
    added_chunk_ids: tuple[str, ...]
    removed_chunk_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "doc_id": self.doc_id,
            "from_version": self.from_version,
            "to_version": self.to_version,
            "reused_content_hashes": list(self.reused_content_hashes),
            "added_chunk_ids": list(self.added_chunk_ids),
            "removed_chunk_ids": list(self.removed_chunk_ids),
        }


@dataclass(frozen=True)
class LineageReport:
    """Result of verifying SHA-256 hashes and version/tombstone lineage."""

    valid: bool
    tenant_id: str
    doc_id: str
    checked_versions: int
    checked_chunks: int
    tombstones: int
    errors: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "tenant_id": self.tenant_id,
            "doc_id": self.doc_id,
            "checked_versions": self.checked_versions,
            "checked_chunks": self.checked_chunks,
            "tombstones": self.tombstones,
            "errors": list(self.errors),
        }


_BOUNDARY_PATTERN = re.compile(r"(?:\n\n|[.!?]\s+|\n)")


def chunk_text(text: str, config: ChunkingConfig | None = None) -> list[tuple[int, int, str]]:
    """Split text deterministically into (start_offset, end_offset, slice) tuples.

    Guarantees that ``text[start:end] == slice`` for every returned chunk.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValidationError("text must be a non-empty string.")
    cfg = config or ChunkingConfig()
    length = len(text)
    if length <= cfg.chunk_size:
        return [(0, length, text)]

    chunks: list[tuple[int, int, str]] = []
    start = 0

    while start < length:
        max_end = min(start + cfg.chunk_size, length)
        if max_end == length:
            end = length
        elif cfg.strategy == "sliding":
            end = max_end
        else:
            end = _find_sentence_or_word_boundary(text, start, max_end, cfg.min_chunk_size)

        chunk_slice = text[start:end]
        if chunk_slice.strip():
            chunks.append((start, end, chunk_slice))

        if end >= length:
            break

        next_start = max(end - cfg.chunk_overlap, start + 1)
        # Avoid starting in the middle of leading whitespace when overlapping
        if cfg.strategy == "sentence" and next_start < length:
            while next_start < end and text[next_start].isspace():
                next_start += 1
            if next_start >= end:
                next_start = max(end - cfg.chunk_overlap, start + 1)
        start = next_start

    return chunks


def _find_sentence_or_word_boundary(
    text: str, start: int, max_end: int, min_chunk_size: int
) -> int:
    """Pick the furthest natural sentence or whitespace boundary within [start + min, max_end]."""
    window = text[start:max_end]
    min_rel = min(min_chunk_size, len(window))

    # Prefer sentence/paragraph boundaries
    best_boundary = -1
    for match in _BOUNDARY_PATTERN.finditer(window):
        end_pos = match.end()
        if end_pos >= min_rel:
            best_boundary = end_pos

    if best_boundary != -1:
        return start + best_boundary

    # Fall back to last whitespace boundary
    ws_idx = window.rfind(" ")
    if ws_idx >= min_rel:
        return start + ws_idx

    return max_end


def _compute_chunk_id(
    tenant_id: str, doc_id: str, version: int, chunk_index: int, content_hash: str
) -> str:
    return "chk_" + sha256_hex(
        "chunk_id", tenant_id, doc_id, str(version), str(chunk_index), content_hash
    )[:24]


def _compute_lineage_hash(
    tenant_id: str,
    doc_id: str,
    version: int,
    parent_version_hash: str | None,
    parent_chunk_hash: str | None,
    content_hash: str,
    start_offset: int,
    end_offset: int,
) -> str:
    return sha256_hex(
        "lineage",
        tenant_id,
        doc_id,
        str(version),
        parent_version_hash or "ROOT",
        parent_chunk_hash or "NONE",
        content_hash,
        str(start_offset),
        str(end_offset),
    )


def _compute_tombstone_hash(
    tenant_id: str,
    doc_id: str,
    version: int,
    doc_hash: str,
    deleted_chunk_ids: tuple[str, ...],
    reason: str,
    deleted_at: str,
) -> str:
    return sha256_hex(
        "tombstone",
        tenant_id,
        doc_id,
        str(version),
        doc_hash,
        ",".join(deleted_chunk_ids),
        reason,
        deleted_at,
    )


class ProvenanceStore:
    """In-memory versioned document chunk store with tenant isolation and tombstones."""

    def __init__(self) -> None:
        # Keyed by (tenant_id, doc_id) -> list of DocumentVersion in ascending version order
        self._versions: dict[tuple[str, str], list[DocumentVersion]] = {}
        # Keyed by chunk_id -> ChunkRecord (historical + active for lineage audit)
        self._chunks: dict[str, ChunkRecord] = {}
        # Keyed by tenant_id -> set of active chunk_ids
        self._active_chunks_by_tenant: dict[str, set[str]] = {}
        # Keyed by (tenant_id, doc_id) -> list of TombstoneRecord
        self._tombstones: dict[tuple[str, str], list[TombstoneRecord]] = {}

    def ingest(
        self,
        doc: DocumentInput,
        config: ChunkingConfig | None = None,
        timestamp: str | None = None,
    ) -> DocumentVersion:
        """Ingest a document, creating a new versioned set of SHA-256-linked chunks.

        If the latest version for ``(tenant_id, doc_id)`` is active and has the exact
        same content and chunking configuration, ingestion is idempotent and returns
        the existing version.
        """
        cfg = config or ChunkingConfig()
        ts = timestamp or _utc_now_iso()
        key = (doc.tenant_id, doc.doc_id)
        doc_hash = sha256_hex("doc", doc.content)
        cfg_hash = cfg.config_hash()

        history = self._versions.get(key, [])
        parent_version_hash: str | None = None
        prev_chunks_by_content: dict[str, ChunkRecord] = {}
        prev_chunks_by_index: dict[int, ChunkRecord] = {}

        if history:
            latest = history[-1]
            if not latest.deleted and latest.doc_hash == doc_hash and latest.config_hash == cfg_hash:
                return latest
            if latest.deleted:
                tombstones = self._tombstones.get(key, [])
                parent_version_hash = tombstones[-1].tombstone_hash if tombstones else latest.doc_hash
            else:
                parent_version_hash = latest.doc_hash
                for cid in latest.chunk_ids:
                    rec = self._chunks[cid]
                    prev_chunks_by_content.setdefault(rec.content_hash, rec)
                    prev_chunks_by_index[rec.chunk_index] = rec
            version_num = latest.version + 1
        else:
            version_num = 1

        spans = chunk_text(doc.content, cfg)
        new_chunk_ids: list[str] = []

        for idx, (start_offset, end_offset, chunk_slice) in enumerate(spans):
            content_hash = sha256_hex("chunk", chunk_slice)
            chunk_id = _compute_chunk_id(doc.tenant_id, doc.doc_id, version_num, idx, content_hash)

            parent_chunk_hash: str | None = None
            if content_hash in prev_chunks_by_content:
                parent_chunk_hash = prev_chunks_by_content[content_hash].lineage_hash
            elif idx in prev_chunks_by_index:
                parent_chunk_hash = prev_chunks_by_index[idx].lineage_hash

            lineage_hash = _compute_lineage_hash(
                tenant_id=doc.tenant_id,
                doc_id=doc.doc_id,
                version=version_num,
                parent_version_hash=parent_version_hash,
                parent_chunk_hash=parent_chunk_hash,
                content_hash=content_hash,
                start_offset=start_offset,
                end_offset=end_offset,
            )

            record = ChunkRecord(
                chunk_id=chunk_id,
                doc_id=doc.doc_id,
                tenant_id=doc.tenant_id,
                version=version_num,
                chunk_index=idx,
                start_offset=start_offset,
                end_offset=end_offset,
                text=chunk_slice,
                content_hash=content_hash,
                doc_hash=doc_hash,
                parent_chunk_hash=parent_chunk_hash,
                lineage_hash=lineage_hash,
                created_at=ts,
                metadata=dict(doc.metadata),
            )
            self._chunks[chunk_id] = record
            new_chunk_ids.append(chunk_id)

        # Deactivate previous version's active chunks for this document
        tenant_active = self._active_chunks_by_tenant.setdefault(doc.tenant_id, set())
        if history and not history[-1].deleted:
            for old_cid in history[-1].chunk_ids:
                tenant_active.discard(old_cid)
        tenant_active.update(new_chunk_ids)

        doc_version = DocumentVersion(
            doc_id=doc.doc_id,
            tenant_id=doc.tenant_id,
            version=version_num,
            doc_hash=doc_hash,
            config_hash=cfg_hash,
            parent_version_hash=parent_version_hash,
            chunk_ids=tuple(new_chunk_ids),
            created_at=ts,
            source_uri=doc.source_uri,
            deleted=False,
        )
        self._versions.setdefault(key, []).append(doc_version)
        return doc_version

    def get_chunk(
        self, tenant_id: str, chunk_id: str, *, include_inactive: bool = False
    ) -> ChunkRecord:
        """Fetch a chunk strictly scoped to ``tenant_id``."""
        _validate_identifier(tenant_id, "tenant_id")
        _validate_identifier(chunk_id, "chunk_id")
        record = self._chunks.get(chunk_id)
        if record is None:
            raise KeyError(f"Chunk not found: {chunk_id}")
        if record.tenant_id != tenant_id:
            raise TenantIsolationError(
                f"Tenant '{tenant_id}' is not authorized to access chunk '{chunk_id}'."
            )
        if not include_inactive and chunk_id not in self._active_chunks_by_tenant.get(tenant_id, set()):
            raise KeyError(f"Chunk '{chunk_id}' is not active (superseded or tombstoned).")
        return record

    def get_active_chunks(
        self, tenant_id: str, doc_id: str | None = None
    ) -> list[ChunkRecord]:
        """Return active chunks strictly belonging to ``tenant_id``."""
        _validate_identifier(tenant_id, "tenant_id")
        if doc_id is not None:
            _validate_identifier(doc_id, "doc_id")
        active_ids = self._active_chunks_by_tenant.get(tenant_id, set())
        records = [
            self._chunks[cid]
            for cid in active_ids
            if doc_id is None or self._chunks[cid].doc_id == doc_id
        ]
        records.sort(key=lambda rec: (rec.doc_id, rec.version, rec.chunk_index))
        return records

    def get_versions(self, tenant_id: str, doc_id: str) -> list[DocumentVersion]:
        """Return all versions for a tenant-scoped document."""
        _validate_identifier(tenant_id, "tenant_id")
        _validate_identifier(doc_id, "doc_id")
        return list(self._versions.get((tenant_id, doc_id), []))

    def delete_document(
        self,
        tenant_id: str,
        doc_id: str,
        reason: str = "user_request",
        timestamp: str | None = None,
    ) -> TombstoneRecord:
        """Delete the active version of a document and emit a cryptographic tombstone."""
        _validate_identifier(tenant_id, "tenant_id")
        _validate_identifier(doc_id, "doc_id")
        if not isinstance(reason, str) or not reason.strip():
            raise ValidationError("reason must be a non-empty string.")

        key = (tenant_id, doc_id)
        history = self._versions.get(key)
        if not history:
            raise KeyError(f"Document '{doc_id}' not found for tenant '{tenant_id}'.")

        latest = history[-1]
        if latest.deleted:
            raise ProvenanceError(
                f"Document '{doc_id}' version {latest.version} is already tombstoned."
            )

        ts = timestamp or _utc_now_iso()
        tenant_active = self._active_chunks_by_tenant.get(tenant_id, set())
        for cid in latest.chunk_ids:
            tenant_active.discard(cid)

        tombstone_hash = _compute_tombstone_hash(
            tenant_id=tenant_id,
            doc_id=doc_id,
            version=latest.version,
            doc_hash=latest.doc_hash,
            deleted_chunk_ids=latest.chunk_ids,
            reason=reason,
            deleted_at=ts,
        )
        tombstone_id = "tmb_" + tombstone_hash[:24]
        tombstone = TombstoneRecord(
            tombstone_id=tombstone_id,
            tenant_id=tenant_id,
            doc_id=doc_id,
            version=latest.version,
            deleted_chunk_ids=latest.chunk_ids,
            doc_hash=latest.doc_hash,
            reason=reason,
            deleted_at=ts,
            tombstone_hash=tombstone_hash,
        )

        # Replace latest DocumentVersion with deleted=True snapshot
        history[-1] = DocumentVersion(
            doc_id=latest.doc_id,
            tenant_id=latest.tenant_id,
            version=latest.version,
            doc_hash=latest.doc_hash,
            config_hash=latest.config_hash,
            parent_version_hash=latest.parent_version_hash,
            chunk_ids=latest.chunk_ids,
            created_at=latest.created_at,
            source_uri=latest.source_uri,
            deleted=True,
        )
        self._tombstones.setdefault(key, []).append(tombstone)
        return tombstone

    def list_tombstones(
        self, tenant_id: str, doc_id: str | None = None
    ) -> list[TombstoneRecord]:
        """List tombstone records strictly for ``tenant_id``."""
        _validate_identifier(tenant_id, "tenant_id")
        if doc_id is not None:
            _validate_identifier(doc_id, "doc_id")
            return list(self._tombstones.get((tenant_id, doc_id), []))

        results: list[TombstoneRecord] = []
        for (t_id, _d_id), records in self._tombstones.items():
            if t_id == tenant_id:
                results.extend(records)
        results.sort(key=lambda rec: (rec.doc_id, rec.version))
        return results

    def diff_versions(
        self, tenant_id: str, doc_id: str, from_version: int, to_version: int
    ) -> VersionDiff:
        """Compare chunks between two versions of the same tenant-scoped document."""
        versions = self.get_versions(tenant_id, doc_id)
        by_num = {v.version: v for v in versions}
        if from_version not in by_num:
            raise KeyError(f"Version {from_version} not found for document '{doc_id}'.")
        if to_version not in by_num:
            raise KeyError(f"Version {to_version} not found for document '{doc_id}'.")

        old_chunks = [self._chunks[cid] for cid in by_num[from_version].chunk_ids]
        new_chunks = [self._chunks[cid] for cid in by_num[to_version].chunk_ids]

        old_hashes = {c.content_hash for c in old_chunks}
        new_hashes = {c.content_hash for c in new_chunks}

        reused = tuple(sorted(old_hashes & new_hashes))
        added = tuple(c.chunk_id for c in new_chunks if c.content_hash not in old_hashes)
        removed = tuple(c.chunk_id for c in old_chunks if c.content_hash not in new_hashes)

        return VersionDiff(
            tenant_id=tenant_id,
            doc_id=doc_id,
            from_version=from_version,
            to_version=to_version,
            reused_content_hashes=reused,
            added_chunk_ids=added,
            removed_chunk_ids=removed,
        )

    def verify_lineage(self, tenant_id: str, doc_id: str) -> LineageReport:
        """Verify SHA-256 content hashes, chunk lineage chains, and tombstones."""
        _validate_identifier(tenant_id, "tenant_id")
        _validate_identifier(doc_id, "doc_id")
        key = (tenant_id, doc_id)
        history = self._versions.get(key, [])
        tombstones = self._tombstones.get(key, [])
        tombstones_by_version = {t.version: t for t in tombstones}

        errors: list[str] = []
        checked_chunks = 0
        expected_parent_version_hash: str | None = None

        if not history:
            return LineageReport(
                valid=False,
                tenant_id=tenant_id,
                doc_id=doc_id,
                checked_versions=0,
                checked_chunks=0,
                tombstones=0,
                errors=(f"No versions found for tenant '{tenant_id}' document '{doc_id}'.",),
            )

        for idx, ver in enumerate(history):
            expected_ver_num = idx + 1
            if ver.version != expected_ver_num:
                errors.append(
                    f"Version sequence mismatch: expected {expected_ver_num}, got {ver.version}."
                )
            if ver.tenant_id != tenant_id or ver.doc_id != doc_id:
                errors.append(f"Version {ver.version} tenant/doc mismatch.")
            if ver.parent_version_hash != expected_parent_version_hash:
                errors.append(
                    f"Version {ver.version} parent_version_hash mismatch: "
                    f"expected {expected_parent_version_hash}, got {ver.parent_version_hash}."
                )

            for chunk_idx, cid in enumerate(ver.chunk_ids):
                rec = self._chunks.get(cid)
                if rec is None:
                    errors.append(f"Missing chunk record '{cid}' for version {ver.version}.")
                    continue
                checked_chunks += 1
                if rec.tenant_id != tenant_id or rec.doc_id != doc_id:
                    errors.append(f"Chunk '{cid}' violates tenant/document ownership.")
                recomputed_content = sha256_hex("chunk", rec.text)
                if rec.content_hash != recomputed_content:
                    errors.append(f"Chunk '{cid}' content_hash mismatch (tampered text).")
                recomputed_cid = _compute_chunk_id(
                    rec.tenant_id, rec.doc_id, rec.version, chunk_idx, rec.content_hash
                )
                if rec.chunk_id != recomputed_cid:
                    errors.append(f"Chunk '{cid}' chunk_id does not match deterministic hash.")
                recomputed_lineage = _compute_lineage_hash(
                    tenant_id=rec.tenant_id,
                    doc_id=rec.doc_id,
                    version=rec.version,
                    parent_version_hash=ver.parent_version_hash,
                    parent_chunk_hash=rec.parent_chunk_hash,
                    content_hash=rec.content_hash,
                    start_offset=rec.start_offset,
                    end_offset=rec.end_offset,
                )
                if rec.lineage_hash != recomputed_lineage:
                    errors.append(f"Chunk '{cid}' lineage_hash mismatch.")

            if ver.deleted:
                tomb = tombstones_by_version.get(ver.version)
                if tomb is None:
                    errors.append(f"Deleted version {ver.version} is missing a tombstone record.")
                    expected_parent_version_hash = ver.doc_hash
                else:
                    recomputed_tomb = _compute_tombstone_hash(
                        tenant_id=tomb.tenant_id,
                        doc_id=tomb.doc_id,
                        version=tomb.version,
                        doc_hash=tomb.doc_hash,
                        deleted_chunk_ids=tomb.deleted_chunk_ids,
                        reason=tomb.reason,
                        deleted_at=tomb.deleted_at,
                    )
                    if tomb.tombstone_hash != recomputed_tomb:
                        errors.append(f"Tombstone '{tomb.tombstone_id}' hash mismatch.")
                    if tomb.deleted_chunk_ids != ver.chunk_ids:
                        errors.append(
                            f"Tombstone '{tomb.tombstone_id}' deleted_chunk_ids mismatch."
                        )
                    # Ensure tombstoned chunks are not active
                    active = self._active_chunks_by_tenant.get(tenant_id, set())
                    leaked = [cid for cid in ver.chunk_ids if cid in active]
                    if leaked:
                        errors.append(
                            f"Tombstoned chunks still active for version {ver.version}: {leaked}."
                        )
                    expected_parent_version_hash = tomb.tombstone_hash
            else:
                expected_parent_version_hash = ver.doc_hash

        return LineageReport(
            valid=len(errors) == 0,
            tenant_id=tenant_id,
            doc_id=doc_id,
            checked_versions=len(history),
            checked_chunks=checked_chunks,
            tombstones=len(tombstones),
            errors=tuple(errors),
        )

    def export_state(self, tenant_id: str) -> dict[str, Any]:
        """Export a JSON-serializable snapshot strictly scoped to ``tenant_id``."""
        _validate_identifier(tenant_id, "tenant_id")
        docs: dict[str, Any] = {}
        for (t_id, doc_id), versions in sorted(self._versions.items()):
            if t_id != tenant_id:
                continue
            docs[doc_id] = {
                "versions": [v.to_dict() for v in versions],
                "tombstones": [t.to_dict() for t in self._tombstones.get((t_id, doc_id), [])],
            }
        active_chunks = [c.to_dict() for c in self.get_active_chunks(tenant_id)]
        return {
            "tenant_id": tenant_id,
            "documents": docs,
            "active_chunks": active_chunks,
        }
