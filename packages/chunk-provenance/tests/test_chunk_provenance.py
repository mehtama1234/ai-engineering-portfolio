"""Tests for chunk_provenance core engine and CLI."""

from __future__ import annotations

from dataclasses import replace
import json
import pytest

from chunk_provenance import (
    ACLPrincipal,
    AccessDeniedError,
    ChunkingConfig,
    CompactionPolicy,
    CorpusMerkleTree,
    DocumentInput,
    IncrementalRechunker,
    ProvenanceError,
    ProvenanceStore,
    TenantIsolationError,
    TombstoneCompactor,
    ValidationError,
    chunk_text,
    compute_corpus_root,
    verify_merkle_proof,
)
from chunk_provenance.cli import main
import chunk_provenance.extensions as ext_mod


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


def test_incremental_diff_rechunking_only_rehashes_changed_paragraphs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = ProvenanceStore()
    rechunker = IncrementalRechunker()
    cfg = ChunkingConfig(chunk_size=120, chunk_overlap=16, min_chunk_size=20)

    p1 = "Paragraph one explains deterministic SHA-256 content addressing."
    p2 = "Paragraph two defines strict multi-tenant storage isolation."
    p3 = "Paragraph three documents retention schedules and tombstone proofs."
    p4 = "Paragraph four specifies immutable audit verification."

    v1_text = "\n\n".join([p1, p2, p3, p4])
    v1, res1 = rechunker.ingest_incremental(
        store,
        DocumentInput(doc_id="policy", tenant_id="acme", content=v1_text),
        config=cfg,
        timestamp="2026-06-01T00:00:00Z",
    )
    assert v1.version == 1
    assert res1.reused_paragraphs == 0
    assert res1.rehashed_paragraphs == 4

    # Count actual chunk sha256_hex calls during incremental update
    chunk_hash_calls = 0
    orig_sha256 = ext_mod.sha256_hex

    def counting_sha256(*parts: str) -> str:
        nonlocal chunk_hash_calls
        if parts and parts[0] == "chunk":
            chunk_hash_calls += 1
        return orig_sha256(*parts)

    monkeypatch.setattr(ext_mod, "sha256_hex", counting_sha256)

    # Insert a new leading paragraph and modify p3; p1, p2, p4 must be reused with shifted offsets
    p0 = "Inserted preamble paragraph shifting all subsequent offsets."
    p3_updated = "Paragraph three UPDATED with 30-day key rotation mandate."
    v2_text = "\n\n".join([p0, p1, p2, p3_updated, p4])

    v2, res2 = rechunker.ingest_incremental(
        store,
        DocumentInput(doc_id="policy", tenant_id="acme", content=v2_text),
        config=cfg,
        timestamp="2026-06-02T00:00:00Z",
    )
    assert v2.version == 2
    assert res2.reused_paragraphs == 3
    assert res2.rehashed_paragraphs == 2
    assert chunk_hash_calls == res2.rehashed_chunks
    for span in res2.chunks:
        assert v2_text[span.start_offset : span.end_offset] == span.text

    # Lineage in ProvenanceStore must verify cleanly
    assert store.verify_lineage("acme", "policy").valid is True

    # Changing chunking config must invalidate paragraph cache and force full re-hash
    cfg_alt = ChunkingConfig(chunk_size=80, chunk_overlap=10, min_chunk_size=15)
    res3 = rechunker.rechunk(
        DocumentInput(doc_id="policy", tenant_id="acme", content=v2_text),
        config=cfg_alt,
    )
    assert res3.reused_paragraphs == 0
    assert res3.rehashed_paragraphs == 5


def test_merkle_corpus_root_proofs_and_tamper_detection() -> None:
    store = ProvenanceStore()
    cfg = ChunkingConfig(chunk_size=90, chunk_overlap=10, min_chunk_size=15)

    # Empty corpus produces a deterministic domain-separated root
    empty_tree = CorpusMerkleTree.from_store(store, "tenant-m")
    assert empty_tree.leaf_count == 0
    assert empty_tree.root_hash == compute_corpus_root(store, "tenant-m")

    # Ingest 3 documents (odd leaf count to exercise odd-node promotion/duplication)
    store.ingest(
        DocumentInput(doc_id="doc-a", tenant_id="tenant-m", content="Alpha clause one."),
        config=cfg,
        timestamp="2026-07-01T00:00:00Z",
    )
    store.ingest(
        DocumentInput(doc_id="doc-b", tenant_id="tenant-m", content="Beta clause two."),
        config=cfg,
        timestamp="2026-07-01T00:01:00Z",
    )
    store.ingest(
        DocumentInput(doc_id="doc-c", tenant_id="tenant-m", content="Gamma clause three."),
        config=cfg,
        timestamp="2026-07-01T00:02:00Z",
    )

    tree = CorpusMerkleTree.from_store(store, "tenant-m")
    assert tree.leaf_count == 3
    assert tree.root_hash != empty_tree.root_hash

    for cid in tree.leaf_ids:
        proof = tree.generate_proof(cid)
        assert tree.verify_proof(proof) is True
        assert verify_merkle_proof(proof) is True

    # Adversarial: tampering with a proof leaf_hash must fail verification
    sample_proof = tree.generate_proof(tree.leaf_ids[1])
    forged_proof = replace(sample_proof, leaf_hash="0" * 64)
    assert verify_merkle_proof(forged_proof) is False
    assert tree.verify_proof(forged_proof) is False

    # Adversarial: cross-tenant chunk rejected by CorpusMerkleTree constructor
    other_ver = store.ingest(
        DocumentInput(doc_id="doc-x", tenant_id="tenant-other", content="Foreign secret."),
        config=cfg,
    )
    foreign_chunk = store.get_chunk("tenant-other", other_ver.chunk_ids[0])
    with pytest.raises(TenantIsolationError):
        CorpusMerkleTree("tenant-m", [foreign_chunk])


def test_acl_enforced_tombstone_compaction_and_retention() -> None:
    store = ProvenanceStore()
    v_old = store.ingest(
        DocumentInput(doc_id="doc-old", tenant_id="tenant-sec", content="Expired record."),
        timestamp="2026-01-01T00:00:00Z",
    )
    v_recent = store.ingest(
        DocumentInput(doc_id="doc-recent", tenant_id="tenant-sec", content="Recent record."),
        timestamp="2026-01-01T00:00:00Z",
    )
    v_active = store.ingest(
        DocumentInput(doc_id="doc-active", tenant_id="tenant-sec", content="Active record."),
        timestamp="2026-01-01T00:00:00Z",
    )

    t_old = store.delete_document(
        tenant_id="tenant-sec",
        doc_id="doc-old",
        reason="retention_expired",
        timestamp="2026-01-02T00:00:00Z",
    )
    t_recent = store.delete_document(
        tenant_id="tenant-sec",
        doc_id="doc-recent",
        reason="user_request",
        timestamp="2026-01-10T23:30:00Z",
    )

    compactor = TombstoneCompactor(
        CompactionPolicy(
            allowed_roles=frozenset({"admin", "compliance_officer"}),
            min_age_seconds=3600,
        )
    )

    # Adversarial 1: same-tenant principal without required role -> AccessDeniedError
    viewer = ACLPrincipal(principal_id="u-view", tenant_id="tenant-sec", roles=frozenset({"viewer"}))
    with pytest.raises(AccessDeniedError):
        compactor.compact(store, viewer, "tenant-sec", as_of="2026-01-11T00:00:00Z")

    # Adversarial 2: cross-tenant admin -> TenantIsolationError
    foreign_admin = ACLPrincipal(
        principal_id="u-foreign", tenant_id="tenant-other", roles=frozenset({"admin"})
    )
    with pytest.raises(TenantIsolationError):
        compactor.compact(store, foreign_admin, "tenant-sec", as_of="2026-01-11T00:00:00Z")

    # Authorized compliance_officer compacts expired tombstone, skips recent one
    officer = ACLPrincipal(
        principal_id="u-officer",
        tenant_id="tenant-sec",
        roles=frozenset({"compliance_officer"}),
    )
    receipt = compactor.compact(store, officer, "tenant-sec", as_of="2026-01-11T00:00:00Z")

    assert compactor.verify_receipt(receipt) is True
    assert receipt.compacted_tombstone_ids == (t_old.tombstone_id,)
    assert receipt.skipped_tombstone_ids == (t_recent.tombstone_id,)
    assert receipt.purged_chunk_ids == v_old.chunk_ids

    # Purged chunk body is gone, recent tombstoned chunk and active chunk remain intact
    assert v_old.chunk_ids[0] not in store._chunks
    assert v_recent.chunk_ids[0] in store._chunks
    assert store.get_chunk("tenant-sec", v_active.chunk_ids[0]).text == "Active record."

    # Tampered receipt fails verification
    tampered = replace(receipt, principal_id="attacker")
    assert compactor.verify_receipt(tampered) is False


def test_cli_bench_outputs_deterministic_receipts(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--bench"])
    assert exit_code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["benchmark"] == "chunk-provenance"
    assert out["status"] == "ok"
    assert out["incremental_rechunk"]["reused_paragraphs"] > 0
    assert out["incremental_rechunk"]["hash_savings_ratio"] >= 0.8
    assert out["merkle_corpus"]["proofs_verified"] > 0
    assert out["merkle_corpus"]["pre_compact_root"] != out["merkle_corpus"]["post_compact_root"]
    assert out["tombstone_compaction"]["receipt_verified"] is True
    assert out["tombstone_compaction"]["compacted_tombstones"] == 10
    assert out["total_ms"] < 200.0
