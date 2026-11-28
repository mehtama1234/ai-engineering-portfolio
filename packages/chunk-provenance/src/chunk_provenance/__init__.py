"""Versioned document chunker with SHA-256 lineage, tenant isolation, and tombstone deletion tracking."""

from .core import (
    ChunkRecord,
    ChunkingConfig,
    DocumentInput,
    DocumentVersion,
    LineageReport,
    ProvenanceError,
    ProvenanceStore,
    TenantIsolationError,
    TombstoneRecord,
    ValidationError,
    VersionDiff,
    chunk_text,
    sha256_hex,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ChunkRecord",
    "ChunkingConfig",
    "DocumentInput",
    "DocumentVersion",
    "LineageReport",
    "ProvenanceError",
    "ProvenanceStore",
    "TenantIsolationError",
    "TombstoneRecord",
    "ValidationError",
    "VersionDiff",
    "chunk_text",
    "sha256_hex",
]
