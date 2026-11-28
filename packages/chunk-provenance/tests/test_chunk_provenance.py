"""Tests for chunk_provenance core engine and CLI."""

from __future__ import annotations

from dataclasses import replace
import json
import pytest

from chunk_provenance import (
    ChunkingConfig,
    DocumentInput,
    ProvenanceError,
    ProvenanceStore,
    TenantIsolationError,
    ValidationError,
    chunk_text,
)
from chunk_provenance.cli import main


def test_deterministic_chunking_preserves_exact_offsets() -> None:
    text = (
        "Sentence one explains the ingestion pipeline. "
        "Sentence two covers SHA-256 hashing. "
        "Sentence three describes tenant isolation boundaries. "
        "Sentence four explains tombstone deletion records."
    )
    cfg = ChunkingConfig(chunk_size=90, chunk_overlap=20, min_chunk_size=20)

    first = chunk_text(text, cfg)
    second = chunk_text(text, cfg)

    assert first == second
    assert len(first) >= 2
    for start, end, chunk_slice in first:
        assert text[start:end] == chunk_slice
        assert end - start <= cfg.chunk_size


def test_versioned_ingest_lineage_and_diff() -> None:
    store = ProvenanceStore()
    cfg = ChunkingConfig(chunk_size=70, chunk_overlap=10, min_chunk_size=15)

    v1 = store.ingest(
        DocumentInput(
            doc_id="handbook",
            tenant_id="acme",
            content="Alpha section stays unchanged. Beta section is version one.",
        ),
        config=cfg,
        timestamp="2026-01-01T00:00:00Z",
    )
    # Idempotent re-ingest returns the exact same version
    v1_repeat = store.ingest(
        DocumentInput(
            doc_id="handbook",
            tenant_id="acme",
            content="Alpha section stays unchanged. Beta section is version one.",
        ),
        config=cfg,
        timestamp="2026-01-01T00:05:00Z",
    )
    assert v1_repeat.version == 1
    assert v1_repeat.chunk_ids == v1.chunk_ids

    v2 = store.ingest(
        DocumentInput(
            doc_id="handbook",
            tenant_id="acme",
            content=(
                "Alpha section stays unchanged. "
                "Beta section is updated for version two with extra details."
            ),
        ),
        config=cfg,
        timestamp="2026-01-02T00:00:00Z",
    )
    assert v2.version == 2
    assert v2.parent_version_hash == v1.doc_hash

    diff = store.diff_versions("acme", "handbook", 1, 2)
    assert len(diff.added_chunk_ids) >= 1
    assert len(diff.removed_chunk_ids) >= 1

    # Active chunks should only reflect version 2
    active = store.get_active_chunks("acme", "handbook")
    assert all(c.version == 2 for c in active)
    assert store.verify_lineage("acme", "handbook").valid is True


def test_tenant_isolation_prevents_cross_tenant_access() -> None:
    store = ProvenanceStore()
    cfg = ChunkingConfig(chunk_size=100, chunk_overlap=10, min_chunk_size=10)

    v_alpha = store.ingest(
        DocumentInput(doc_id="shared-id", tenant_id="tenant-a", content="Alpha secret payload."),
        config=cfg,
    )
    v_beta = store.ingest(
        DocumentInput(doc_id="shared-id", tenant_id="tenant-b", content="Beta secret payload."),
        config=cfg,
    )

    assert v_alpha.chunk_ids != v_beta.chunk_ids
    assert len(store.get_active_chunks("tenant-a")) == 1
    assert store.get_active_chunks("tenant-a")[0].text == "Alpha secret payload."

    with pytest.raises(TenantIsolationError):
        store.get_chunk("tenant-b", v_alpha.chunk_ids[0])

    exported_a = store.export_state("tenant-a")
    assert exported_a["tenant_id"] == "tenant-a"
    assert "Beta secret payload." not in json.dumps(exported_a)


def test_tombstone_deletion_and_reingest_lineage() -> None:
    store = ProvenanceStore()
    v1 = store.ingest(
        DocumentInput(doc_id="contract-1", tenant_id="globex", content="Original contract terms."),
        timestamp="2026-04-01T10:00:00Z",
    )

    tombstone = store.delete_document(
        tenant_id="globex",
        doc_id="contract-1",
        reason="retention_expired",
        timestamp="2026-04-02T10:00:00Z",
    )
    assert tombstone.deleted_chunk_ids == v1.chunk_ids
    assert store.get_active_chunks("globex", "contract-1") == []

    with pytest.raises(KeyError):
        store.get_chunk("globex", v1.chunk_ids[0])

    with pytest.raises(ProvenanceError):
        store.delete_document("globex", "contract-1")

    # Re-ingesting after tombstone chains to the tombstone_hash
    v2 = store.ingest(
        DocumentInput(doc_id="contract-1", tenant_id="globex", content="Re-issued contract terms."),
        timestamp="2026-04-03T10:00:00Z",
    )
    assert v2.version == 2
    assert v2.parent_version_hash == tombstone.tombstone_hash

    report = store.verify_lineage("globex", "contract-1")
    assert report.valid is True
    assert report.checked_versions == 2
    assert report.tombstones == 1


def test_verify_lineage_detects_tampered_chunk_text() -> None:
    store = ProvenanceStore()
    v1 = store.ingest(
        DocumentInput(doc_id="ledger", tenant_id="bank-1", content="Balance is 100 USD."),
        timestamp="2026-05-01T00:00:00Z",
    )
    cid = v1.chunk_ids[0]
    original = store._chunks[cid]
    store._chunks[cid] = replace(original, text="Balance is 999999 USD.")

    report = store.verify_lineage("bank-1", "ledger")
    assert report.valid is False
    assert any("content_hash mismatch" in err for err in report.errors)


def test_validation_rejects_invalid_configs_and_inputs() -> None:
    with pytest.raises(ValidationError):
        ChunkingConfig(chunk_size=50, chunk_overlap=50)
    with pytest.raises(ValidationError):
        ChunkingConfig(chunk_size=50, chunk_overlap=10, strategy="unknown")
    with pytest.raises(ValidationError):
        DocumentInput(doc_id=" ", tenant_id="t1", content="hello")
    with pytest.raises(ValidationError):
        DocumentInput(doc_id="d1", tenant_id="t1", content="   ")


def test_cli_demo_and_chunk_subcommand(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--demo"])
    assert exit_code == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["lineage_verification"]["valid"] is True
    assert data["active_chunks_after_delete"] == 0

    exit_code = main(
        [
            "chunk",
            "--tenant-id",
            "t-cli",
            "--doc-id",
            "d-cli",
            "--text",
            "First sentence for CLI test. Second sentence for CLI test.",
            "--chunk-size",
            "40",
            "--overlap",
            "8",
        ]
    )
    assert exit_code == 0
    chunk_out = json.loads(capsys.readouterr().out)
    assert chunk_out["lineage_verification"]["valid"] is True
    assert len(chunk_out["chunks"]) >= 2
