"""Production extensions for chunk-provenance.

Provides:
- Incremental diff-rechunking that only re-chunks and re-hashes modified paragraphs.
- Domain-separated SHA-256 Merkle-tree corpus root hashing with O(log N) inclusion proofs.
- ACL-enforced tombstone compaction with verifiable compaction receipts.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import difflib
import re
from typing import Any, Sequence

from .core import (
    ChunkRecord,
    ChunkingConfig,
    DocumentInput,
    DocumentVersion,
    ProvenanceError,
    ProvenanceStore,
    TenantIsolationError,
    ValidationError,
    _compute_chunk_id,
    _compute_lineage_hash,
    _utc_now_iso,
    _validate_identifier,
    chunk_text,
    sha256_hex,
)


class AccessDeniedError(ProvenanceError):
    """Raised when a principal lacks the required ACL role for an operation."""


_PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")


def split_paragraphs(text: str) -> list[tuple[int, int, str]]:
    """Split text into non-empty paragraphs with exact ``(start, end, slice)`` offsets.

    Guarantees ``text[start:end] == slice`` for every returned paragraph.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValidationError("text must be a non-empty string.")

    paragraphs: list[tuple[int, int, str]] = []
    cursor = 0
    for match in _PARAGRAPH_SPLIT_RE.finditer(text):
        seg_start = cursor
        seg_end = match.start()
        segment = text[seg_start:seg_end]
        if segment.strip():
            paragraphs.append((seg_start, seg_end, segment))
        cursor = match.end()

    tail = text[cursor:]
    if tail.strip():
        paragraphs.append((cursor, len(text), tail))

    return paragraphs


@dataclass(frozen=True)
class RechunkedSpan:
    """Single chunk span produced by incremental diff-rechunking."""

    start_offset: int
    end_offset: int
    text: str
    content_hash: str
    paragraph_index: int
    reused: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class _CachedParagraphChunk:
    """Relative chunk span and precomputed hash within a cached paragraph."""

    rel_start: int
    rel_end: int
    text: str
    content_hash: str


@dataclass(frozen=True)
class _CachedDocumentState:
    """Cached paragraph texts and their chunk hashes for a document."""

    config_hash: str
    paragraphs: tuple[str, ...]
    paragraph_chunks: tuple[tuple[_CachedParagraphChunk, ...], ...]


@dataclass(frozen=True)
class IncrementalRechunkResult:
    """Result and efficiency metrics from an incremental diff-rechunk operation."""

    tenant_id: str
    doc_id: str
    config_hash: str
    chunks: tuple[RechunkedSpan, ...]
    total_paragraphs: int
    reused_paragraphs: int
    rehashed_paragraphs: int
    reused_chunks: int
    rehashed_chunks: int
    hash_savings_ratio: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "doc_id": self.doc_id,
            "config_hash": self.config_hash,
            "chunks": [c.to_dict() for c in self.chunks],
            "total_paragraphs": self.total_paragraphs,
            "reused_paragraphs": self.reused_paragraphs,
            "rehashed_paragraphs": self.rehashed_paragraphs,
            "reused_chunks": self.reused_chunks,
            "rehashed_chunks": self.rehashed_chunks,
            "hash_savings_ratio": self.hash_savings_ratio,
        }


class IncrementalRechunker:
    """Paragraph-level incremental rechunker that avoids re-hashing unchanged paragraphs."""

    def __init__(self) -> None:
        self._cache: dict[tuple[str, str], _CachedDocumentState] = {}

    def clear(self, tenant_id: str | None = None, doc_id: str | None = None) -> None:
        """Clear cached paragraph states, optionally scoped by tenant/document."""
        if tenant_id is None:
            self._cache.clear()
            return
        _validate_identifier(tenant_id, "tenant_id")
        if doc_id is not None:
            _validate_identifier(doc_id, "doc_id")
            self._cache.pop((tenant_id, doc_id), None)
            return
        for key in [k for k in self._cache if k[0] == tenant_id]:
            self._cache.pop(key, None)

    def rechunk(
        self,
        doc: DocumentInput,
        config: ChunkingConfig | None = None,
    ) -> IncrementalRechunkResult:
        """Chunk ``doc.content`` incrementally, reusing hashes for unchanged paragraphs.

        Unchanged paragraphs matched via ``difflib.SequenceMatcher`` reuse their
        previously computed relative chunk spans and SHA-256 content hashes without
        re-running ``chunk_text`` or ``sha256_hex``. Changing ``config`` invalidates
        the cached chunks for that document and triggers a full re-hash.
        """
        cfg = config or ChunkingConfig()
        cfg_hash = cfg.config_hash()
        key = (doc.tenant_id, doc.doc_id)

        new_para_spans = split_paragraphs(doc.content)
        new_para_texts = tuple(p[2] for p in new_para_spans)

        cached = self._cache.get(key)
        can_reuse = cached is not None and cached.config_hash == cfg_hash

        reused_map: dict[int, tuple[_CachedParagraphChunk, ...]] = {}
        if can_reuse and cached is not None:
            matcher = difflib.SequenceMatcher(
                a=cached.paragraphs, b=new_para_texts, autojunk=False
            )
            for tag, i1, i2, j1, j2 in matcher.get_opcodes():
                if tag == "equal":
                    for old_idx, new_idx in zip(range(i1, i2), range(j1, j2)):
                        reused_map[new_idx] = cached.paragraph_chunks[old_idx]

        all_spans: list[RechunkedSpan] = []
        new_cached_para_chunks: list[tuple[_CachedParagraphChunk, ...]] = []
        reused_paragraphs = 0
        rehashed_paragraphs = 0
        reused_chunks = 0
        rehashed_chunks = 0

        for para_idx, (para_start, _para_end, para_text) in enumerate(new_para_spans):
            if para_idx in reused_map:
                cached_chunks = reused_map[para_idx]
                reused_paragraphs += 1
                reused_chunks += len(cached_chunks)
                new_cached_para_chunks.append(cached_chunks)
                for c in cached_chunks:
                    all_spans.append(
                        RechunkedSpan(
                            start_offset=para_start + c.rel_start,
                            end_offset=para_start + c.rel_end,
                            text=c.text,
                            content_hash=c.content_hash,
                            paragraph_index=para_idx,
                            reused=True,
                        )
                    )
            else:
                rehashed_paragraphs += 1
                raw_spans = chunk_text(para_text, cfg)
                para_cached: list[_CachedParagraphChunk] = []
                for rel_start, rel_end, chunk_slice in raw_spans:
                    content_hash = sha256_hex("chunk", chunk_slice)
                    para_cached.append(
                        _CachedParagraphChunk(
                            rel_start=rel_start,
                            rel_end=rel_end,
                            text=chunk_slice,
                            content_hash=content_hash,
                        )
                    )
                    all_spans.append(
                        RechunkedSpan(
                            start_offset=para_start + rel_start,
                            end_offset=para_start + rel_end,
                            text=chunk_slice,
                            content_hash=content_hash,
                            paragraph_index=para_idx,
                            reused=False,
                        )
                    )
                rehashed_chunks += len(para_cached)
                new_cached_para_chunks.append(tuple(para_cached))

        self._cache[key] = _CachedDocumentState(
            config_hash=cfg_hash,
            paragraphs=new_para_texts,
            paragraph_chunks=tuple(new_cached_para_chunks),
        )

        total_chunks = reused_chunks + rehashed_chunks
        savings = (reused_chunks / total_chunks) if total_chunks > 0 else 0.0

        return IncrementalRechunkResult(
            tenant_id=doc.tenant_id,
            doc_id=doc.doc_id,
            config_hash=cfg_hash,
            chunks=tuple(all_spans),
            total_paragraphs=len(new_para_spans),
            reused_paragraphs=reused_paragraphs,
            rehashed_paragraphs=rehashed_paragraphs,
            reused_chunks=reused_chunks,
            rehashed_chunks=rehashed_chunks,
            hash_savings_ratio=round(savings, 6),
        )

    def ingest_incremental(
        self,
        store: ProvenanceStore,
        doc: DocumentInput,
        config: ChunkingConfig | None = None,
        timestamp: str | None = None,
    ) -> tuple[DocumentVersion, IncrementalRechunkResult]:
        """Incrementally rechunk ``doc`` and persist a verifiable version into ``store``."""
        cfg = config or ChunkingConfig()
        ts = timestamp or _utc_now_iso()
        key = (doc.tenant_id, doc.doc_id)
        doc_hash = sha256_hex("doc", doc.content)
        cfg_hash = cfg.config_hash()

        history = store._versions.get(key, [])
        if history:
            latest = history[-1]
            if not latest.deleted and latest.doc_hash == doc_hash and latest.config_hash == cfg_hash:
                result = self.rechunk(doc, cfg)
                return latest, result

        result = self.rechunk(doc, cfg)

        parent_version_hash: str | None = None
        prev_chunks_by_content: dict[str, ChunkRecord] = {}
        prev_chunks_by_index: dict[int, ChunkRecord] = {}

        if history:
            latest = history[-1]
            if latest.deleted:
                tombstones = store._tombstones.get(key, [])
                parent_version_hash = (
                    tombstones[-1].tombstone_hash if tombstones else latest.doc_hash
                )
            else:
                parent_version_hash = latest.doc_hash
                for cid in latest.chunk_ids:
                    rec = store._chunks.get(cid)
                    if rec is not None:
                        prev_chunks_by_content.setdefault(rec.content_hash, rec)
                        prev_chunks_by_index[rec.chunk_index] = rec
            version_num = latest.version + 1
        else:
            version_num = 1

        new_chunk_ids: list[str] = []
        for idx, span in enumerate(result.chunks):
            chunk_id = _compute_chunk_id(
                doc.tenant_id, doc.doc_id, version_num, idx, span.content_hash
            )
            parent_chunk_hash: str | None = None
            if span.content_hash in prev_chunks_by_content:
                parent_chunk_hash = prev_chunks_by_content[span.content_hash].lineage_hash
            elif idx in prev_chunks_by_index:
                parent_chunk_hash = prev_chunks_by_index[idx].lineage_hash

            lineage_hash = _compute_lineage_hash(
                tenant_id=doc.tenant_id,
                doc_id=doc.doc_id,
                version=version_num,
                parent_version_hash=parent_version_hash,
                parent_chunk_hash=parent_chunk_hash,
                content_hash=span.content_hash,
                start_offset=span.start_offset,
                end_offset=span.end_offset,
            )

            record = ChunkRecord(
                chunk_id=chunk_id,
                doc_id=doc.doc_id,
                tenant_id=doc.tenant_id,
                version=version_num,
                chunk_index=idx,
                start_offset=span.start_offset,
                end_offset=span.end_offset,
                text=span.text,
                content_hash=span.content_hash,
                doc_hash=doc_hash,
                parent_chunk_hash=parent_chunk_hash,
                lineage_hash=lineage_hash,
                created_at=ts,
                metadata=dict(doc.metadata),
            )
            store._chunks[chunk_id] = record
            new_chunk_ids.append(chunk_id)

        tenant_active = store._active_chunks_by_tenant.setdefault(doc.tenant_id, set())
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
        store._versions.setdefault(key, []).append(doc_version)
        return doc_version, result


# ---------------------------------------------------------------------------
# Merkle-Tree Corpus Root Hash & Inclusion Proofs
# ---------------------------------------------------------------------------


def _merkle_leaf_hash(chunk: ChunkRecord) -> str:
    return sha256_hex(
        "merkle_leaf",
        chunk.tenant_id,
        chunk.doc_id,
        chunk.chunk_id,
        chunk.content_hash,
        chunk.lineage_hash,
    )


def _merkle_node_hash(left: str, right: str) -> str:
    return sha256_hex("merkle_node", left, right)


@dataclass(frozen=True)
class MerkleProofStep:
    """Single sibling step along a Merkle inclusion proof path."""

    sibling_hash: str
    position: str  # "left" or "right"

    def __post_init__(self) -> None:
        if self.position not in {"left", "right"}:
            raise ValidationError("position must be 'left' or 'right'.")

    def to_dict(self) -> dict[str, str]:
        return {"sibling_hash": self.sibling_hash, "position": self.position}


@dataclass(frozen=True)
class MerkleInclusionProof:
    """Cryptographic inclusion proof tying a chunk leaf to a corpus Merkle root."""

    tenant_id: str
    chunk_id: str
    leaf_hash: str
    root_hash: str
    steps: tuple[MerkleProofStep, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "chunk_id": self.chunk_id,
            "leaf_hash": self.leaf_hash,
            "root_hash": self.root_hash,
            "steps": [s.to_dict() for s in self.steps],
        }


def verify_merkle_proof(proof: MerkleInclusionProof) -> bool:
    """Verify a ``MerkleInclusionProof`` by recomputing the root from ``leaf_hash``."""
    current = proof.leaf_hash
    for step in proof.steps:
        if step.position == "left":
            current = _merkle_node_hash(step.sibling_hash, current)
        elif step.position == "right":
            current = _merkle_node_hash(current, step.sibling_hash)
        else:
            return False
    return current == proof.root_hash


class CorpusMerkleTree:
    """Deterministic binary SHA-256 Merkle tree over a tenant's active chunk corpus."""

    def __init__(self, tenant_id: str, chunks: Sequence[ChunkRecord]) -> None:
        _validate_identifier(tenant_id, "tenant_id")
        for chunk in chunks:
            if chunk.tenant_id != tenant_id:
                raise TenantIsolationError(
                    f"Chunk '{chunk.chunk_id}' belongs to tenant '{chunk.tenant_id}', "
                    f"not '{tenant_id}'."
                )

        ordered = sorted(chunks, key=lambda c: (c.doc_id, c.version, c.chunk_index, c.chunk_id))
        self._tenant_id = tenant_id
        self._leaf_ids: tuple[str, ...] = tuple(c.chunk_id for c in ordered)
        self._index_by_id: dict[str, int] = {cid: idx for idx, cid in enumerate(self._leaf_ids)}

        if not ordered:
            self._levels: list[list[str]] = [[sha256_hex("merkle_empty", tenant_id)]]
            return

        leaf_level = [_merkle_leaf_hash(c) for c in ordered]
        levels: list[list[str]] = [leaf_level]
        current = leaf_level
        while len(current) > 1:
            next_level: list[str] = []
            for i in range(0, len(current), 2):
                left = current[i]
                right = current[i + 1] if i + 1 < len(current) else current[i]
                next_level.append(_merkle_node_hash(left, right))
            levels.append(next_level)
            current = next_level
        self._levels = levels

    @classmethod
    def from_store(cls, store: ProvenanceStore, tenant_id: str) -> CorpusMerkleTree:
        """Build a Merkle tree over all active chunks for ``tenant_id``."""
        active = store.get_active_chunks(tenant_id)
        return cls(tenant_id=tenant_id, chunks=active)

    @property
    def tenant_id(self) -> str:
        return self._tenant_id

    @property
    def root_hash(self) -> str:
        return self._levels[-1][0]

    @property
    def leaf_count(self) -> int:
        return len(self._leaf_ids)

    @property
    def depth(self) -> int:
        return len(self._levels) - 1

    @property
    def leaf_ids(self) -> tuple[str, ...]:
        return self._leaf_ids

    def generate_proof(self, chunk_id: str) -> MerkleInclusionProof:
        """Generate an O(log N) Merkle inclusion proof for ``chunk_id``."""
        _validate_identifier(chunk_id, "chunk_id")
        if chunk_id not in self._index_by_id:
            raise KeyError(f"Chunk '{chunk_id}' is not present in tenant '{self._tenant_id}' tree.")

        idx = self._index_by_id[chunk_id]
        leaf_hash = self._levels[0][idx]
        steps: list[MerkleProofStep] = []

        for level in self._levels[:-1]:
            if idx % 2 == 0:
                sibling_idx = idx + 1 if idx + 1 < len(level) else idx
                steps.append(MerkleProofStep(sibling_hash=level[sibling_idx], position="right"))
            else:
                sibling_idx = idx - 1
                steps.append(MerkleProofStep(sibling_hash=level[sibling_idx], position="left"))
            idx //= 2

        return MerkleInclusionProof(
            tenant_id=self._tenant_id,
            chunk_id=chunk_id,
            leaf_hash=leaf_hash,
            root_hash=self.root_hash,
            steps=tuple(steps),
        )

    def verify_proof(self, proof: MerkleInclusionProof) -> bool:
        """Verify an inclusion proof against this tree's root hash."""
        if proof.tenant_id != self._tenant_id or proof.root_hash != self.root_hash:
            return False
        return verify_merkle_proof(proof)

    def to_summary(self) -> dict[str, Any]:
        return {
            "tenant_id": self._tenant_id,
            "root_hash": self.root_hash,
            "leaf_count": self.leaf_count,
            "depth": self.depth,
        }


def compute_corpus_root(store: ProvenanceStore, tenant_id: str) -> str:
    """Compute the deterministic Merkle root hash for a tenant's active corpus."""
    return CorpusMerkleTree.from_store(store, tenant_id).root_hash


# ---------------------------------------------------------------------------
# ACL-Enforced Tombstone Compaction
# ---------------------------------------------------------------------------


def _parse_iso_utc(ts: str) -> datetime:
    if not isinstance(ts, str) or not ts.strip():
        raise ValidationError("timestamp must be a non-empty ISO-8601 string.")
    normalized = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValidationError(f"Invalid ISO-8601 timestamp: {ts!r}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class ACLPrincipal:
    """Authenticated caller identity with tenant scope and assigned roles."""

    principal_id: str
    tenant_id: str
    roles: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        _validate_identifier(self.principal_id, "principal_id")
        _validate_identifier(self.tenant_id, "tenant_id")
        if not isinstance(self.roles, frozenset):
            object.__setattr__(self, "roles", frozenset(self.roles))
        for role in self.roles:
            _validate_identifier(role, "role")


@dataclass(frozen=True)
class CompactionPolicy:
    """Access-control and retention policy governing tombstone compaction."""

    allowed_roles: frozenset[str] = field(
        default_factory=lambda: frozenset({"admin", "compliance_officer"})
    )
    allow_cross_tenant_roles: frozenset[str] = field(default_factory=frozenset)
    min_age_seconds: int = 0
    purge_chunk_bodies: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.allowed_roles, frozenset):
            object.__setattr__(self, "allowed_roles", frozenset(self.allowed_roles))
        if not isinstance(self.allow_cross_tenant_roles, frozenset):
            object.__setattr__(
                self, "allow_cross_tenant_roles", frozenset(self.allow_cross_tenant_roles)
            )
        if not self.allowed_roles:
            raise ValidationError("allowed_roles must contain at least one role.")
        if self.min_age_seconds < 0:
            raise ValidationError("min_age_seconds must be >= 0.")


def _compute_compaction_receipt_hash(
    tenant_id: str,
    principal_id: str,
    compacted_at: str,
    compacted_tombstone_ids: tuple[str, ...],
    purged_chunk_ids: tuple[str, ...],
    skipped_tombstone_ids: tuple[str, ...],
) -> str:
    return sha256_hex(
        "compaction_receipt",
        tenant_id,
        principal_id,
        compacted_at,
        ",".join(compacted_tombstone_ids),
        ",".join(purged_chunk_ids),
        ",".join(skipped_tombstone_ids),
    )


@dataclass(frozen=True)
class CompactionReceipt:
    """Cryptographic audit receipt proving ACL-authorized tombstone compaction."""

    receipt_id: str
    tenant_id: str
    principal_id: str
    compacted_at: str
    compacted_tombstone_ids: tuple[str, ...]
    purged_chunk_ids: tuple[str, ...]
    skipped_tombstone_ids: tuple[str, ...]
    receipt_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "receipt_id": self.receipt_id,
            "tenant_id": self.tenant_id,
            "principal_id": self.principal_id,
            "compacted_at": self.compacted_at,
            "compacted_tombstone_ids": list(self.compacted_tombstone_ids),
            "purged_chunk_ids": list(self.purged_chunk_ids),
            "skipped_tombstone_ids": list(self.skipped_tombstone_ids),
            "receipt_hash": self.receipt_hash,
        }


class TombstoneCompactor:
    """ACL-enforced compactor for purging expired tombstones and dead chunk bodies."""

    def __init__(self, policy: CompactionPolicy | None = None) -> None:
        self._policy = policy or CompactionPolicy()
        self._receipts: list[CompactionReceipt] = []

    @property
    def policy(self) -> CompactionPolicy:
        return self._policy

    @property
    def receipts(self) -> tuple[CompactionReceipt, ...]:
        return tuple(self._receipts)

    def authorize(self, principal: ACLPrincipal, target_tenant_id: str) -> None:
        """Verify that ``principal`` is authorized to compact ``target_tenant_id``."""
        _validate_identifier(target_tenant_id, "target_tenant_id")
        is_same_tenant = principal.tenant_id == target_tenant_id
        has_cross_tenant = bool(principal.roles & self._policy.allow_cross_tenant_roles)
        if not is_same_tenant and not has_cross_tenant:
            raise TenantIsolationError(
                f"Principal '{principal.principal_id}' (tenant '{principal.tenant_id}') "
                f"is not authorized to compact tenant '{target_tenant_id}'."
            )
        if not (principal.roles & self._policy.allowed_roles):
            raise AccessDeniedError(
                f"Principal '{principal.principal_id}' lacks required compaction role "
                f"(needs one of {sorted(self._policy.allowed_roles)})."
            )

    def compact(
        self,
        store: ProvenanceStore,
        principal: ACLPrincipal,
        target_tenant_id: str,
        doc_id: str | None = None,
        as_of: str | None = None,
    ) -> CompactionReceipt:
        """Compact eligible tombstones for ``target_tenant_id`` after ACL enforcement."""
        self.authorize(principal, target_tenant_id)
        if doc_id is not None:
            _validate_identifier(doc_id, "doc_id")

        now_iso = as_of or _utc_now_iso()
        now_dt = _parse_iso_utc(now_iso)
        active_ids = store._active_chunks_by_tenant.get(target_tenant_id, set())

        compacted_tombstone_ids: list[str] = []
        skipped_tombstone_ids: list[str] = []
        purged_chunk_ids: list[str] = []

        matching_keys = sorted(
            key
            for key in store._tombstones
            if key[0] == target_tenant_id and (doc_id is None or key[1] == doc_id)
        )

        for key in matching_keys:
            remaining = []
            for tomb in store._tombstones.get(key, []):
                tomb_dt = _parse_iso_utc(tomb.deleted_at)
                age_seconds = (now_dt - tomb_dt).total_seconds()
                if age_seconds < self._policy.min_age_seconds:
                    remaining.append(tomb)
                    skipped_tombstone_ids.append(tomb.tombstone_id)
                    continue

                compacted_tombstone_ids.append(tomb.tombstone_id)
                if self._policy.purge_chunk_bodies:
                    for cid in tomb.deleted_chunk_ids:
                        if cid not in active_ids and cid in store._chunks:
                            del store._chunks[cid]
                            purged_chunk_ids.append(cid)

            if remaining:
                store._tombstones[key] = remaining
            else:
                store._tombstones.pop(key, None)

        compacted_tuple = tuple(compacted_tombstone_ids)
        purged_tuple = tuple(purged_chunk_ids)
        skipped_tuple = tuple(skipped_tombstone_ids)

        receipt_hash = _compute_compaction_receipt_hash(
            tenant_id=target_tenant_id,
            principal_id=principal.principal_id,
            compacted_at=now_iso,
            compacted_tombstone_ids=compacted_tuple,
            purged_chunk_ids=purged_tuple,
            skipped_tombstone_ids=skipped_tuple,
        )
        receipt = CompactionReceipt(
            receipt_id="cmp_" + receipt_hash[:24],
            tenant_id=target_tenant_id,
            principal_id=principal.principal_id,
            compacted_at=now_iso,
            compacted_tombstone_ids=compacted_tuple,
            purged_chunk_ids=purged_tuple,
            skipped_tombstone_ids=skipped_tuple,
            receipt_hash=receipt_hash,
        )
        self._receipts.append(receipt)
        return receipt

    @staticmethod
    def verify_receipt(receipt: CompactionReceipt) -> bool:
        """Verify the cryptographic integrity of a ``CompactionReceipt``."""
        expected = _compute_compaction_receipt_hash(
            tenant_id=receipt.tenant_id,
            principal_id=receipt.principal_id,
            compacted_at=receipt.compacted_at,
            compacted_tombstone_ids=receipt.compacted_tombstone_ids,
            purged_chunk_ids=receipt.purged_chunk_ids,
            skipped_tombstone_ids=receipt.skipped_tombstone_ids,
        )
        return receipt.receipt_hash == expected and receipt.receipt_id == "cmp_" + expected[:24]
