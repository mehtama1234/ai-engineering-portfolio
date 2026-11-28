"""Tests for lineage_guard schema, freshness, provenance, and CLI behavior."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lineage_guard import (
    ColumnSpec,
    DatasetSlice,
    FreshnessPolicy,
    ProvenanceNode,
    SchemaContract,
    __version__,
    build_demo_scenarios,
    validate_slice,
)
from lineage_guard.cli import main as cli_main


def _base_contract() -> SchemaContract:
    return SchemaContract(
        contract_id="train-events-v1",
        version="1.0.0",
        columns=(
            ColumnSpec(name="id", dtype="string", nullable=False, required=True),
            ColumnSpec(name="text", dtype="string", nullable=False, required=True),
            ColumnSpec(name="score", dtype="float", nullable=True, required=True),
        ),
        allow_extra_columns=False,
    )


def _base_policy() -> FreshnessPolicy:
    return FreshnessPolicy(
        max_slice_age_hours=12.0,
        max_upstream_age_hours=24.0,
        max_clock_skew_seconds=120.0,
        min_row_count=10,
    )


def test_valid_slice_passes_with_deterministic_fingerprint() -> None:
    contract = _base_contract()
    policy = _base_policy()
    dataset_slice = DatasetSlice(
        slice_id="slice-ok",
        purpose="training",
        schema_columns={
            "id": {"dtype": "string", "null_ratio": 0.0},
            "text": {"dtype": "string", "null_ratio": 0.0},
            "score": {"dtype": "float", "null_ratio": 0.1},
        },
        produced_at="2026-06-01T10:00:00Z",
        row_count=250,
        leaf_node_id="snap-1",
        expected_source_digests={"src-1": "sha256:src1"},
        provenance_graph=(
            ProvenanceNode(
                node_id="src-1",
                kind="source",
                digest="sha256:src1",
                produced_at="2026-06-01T02:00:00Z",
            ),
            ProvenanceNode(
                node_id="tf-1",
                kind="transform",
                digest="sha256:tf1",
                produced_at="2026-06-01T06:00:00Z",
                upstream_ids=("src-1",),
            ),
            ProvenanceNode(
                node_id="snap-1",
                kind="snapshot",
                digest="sha256:snap1",
                produced_at="2026-06-01T10:00:00Z",
                upstream_ids=("tf-1",),
            ),
        ),
    )

    report_a = validate_slice(
        dataset_slice, contract, policy, evaluated_at="2026-06-01T12:00:00Z"
    )
    report_b = validate_slice(
        dataset_slice, contract, policy, evaluated_at="2026-06-01T12:00:00Z"
    )

    assert __version__ == "0.1.0"
    assert report_a.allowed is True
    assert report_a.status == "PASS"
    assert report_a.violations == []
    assert report_a.topological_order == ["src-1", "tf-1", "snap-1"]
    assert report_a.slice_age_hours == 2.0
    assert report_a.oldest_upstream_age_hours == 10.0
    assert report_a.lineage_fingerprint == report_b.lineage_fingerprint
    assert len(report_a.lineage_fingerprint) == 64


def test_blocks_stale_slice_and_stale_upstream() -> None:
    contract = _base_contract()
    policy = _base_policy()
    dataset_slice = DatasetSlice(
        slice_id="slice-stale",
        purpose="retrieval",
        schema_columns={
            "id": {"dtype": "string", "null_ratio": 0.0},
            "text": {"dtype": "string", "null_ratio": 0.0},
            "score": {"dtype": "float", "null_ratio": 0.0},
        },
        produced_at="2026-05-31T20:00:00Z",
        row_count=100,
        leaf_node_id="idx-1",
        provenance_graph=(
            ProvenanceNode(
                node_id="src-old",
                kind="source",
                digest="sha256:old",
                produced_at="2026-05-29T00:00:00Z",
            ),
            ProvenanceNode(
                node_id="idx-1",
                kind="index",
                digest="sha256:idx1",
                produced_at="2026-05-31T20:00:00Z",
                upstream_ids=("src-old",),
            ),
        ),
    )

    report = validate_slice(
        dataset_slice, contract, policy, evaluated_at="2026-06-01T12:00:00Z"
    )
    codes = {v.code for v in report.violations}

    assert report.allowed is False
    assert report.status == "BLOCK"
    assert "FRESHNESS_SLICE_STALE" in codes
    assert "FRESHNESS_UPSTREAM_STALE" in codes


def test_blocks_schema_drift_nullability_and_extra_columns() -> None:
    contract = _base_contract()
    policy = _base_policy()
    dataset_slice = DatasetSlice(
        slice_id="slice-schema-bad",
        purpose="training",
        schema_columns={
            "id": {"dtype": "int", "null_ratio": 0.0},
            "text": {"dtype": "string", "null_ratio": 0.05},
            "unexpected_col": {"dtype": "string", "null_ratio": 0.0},
        },
        produced_at="2026-06-01T11:00:00Z",
        row_count=5,
        leaf_node_id="snap-1",
        provenance_graph=(
            ProvenanceNode(
                node_id="snap-1",
                kind="snapshot",
                digest="sha256:snap1",
                produced_at="2026-06-01T11:00:00Z",
            ),
        ),
    )

    report = validate_slice(
        dataset_slice, contract, policy, evaluated_at="2026-06-01T12:00:00Z"
    )
    codes = {v.code for v in report.violations}

    assert report.allowed is False
    assert {
        "SCHEMA_MISSING_COLUMN",
        "SCHEMA_TYPE_MISMATCH",
        "SCHEMA_NULLABILITY_VIOLATION",
        "SCHEMA_UNEXPECTED_COLUMN",
        "VOLUME_BELOW_MINIMUM",
    }.issubset(codes)


def test_blocks_provenance_cycle_non_monotonic_time_and_digest_mismatch() -> None:
    contract = _base_contract()
    policy = _base_policy()
    dataset_slice = DatasetSlice(
        slice_id="slice-bad-dag",
        purpose="retrieval",
        schema_columns={
            "id": {"dtype": "string", "null_ratio": 0.0},
            "text": {"dtype": "string", "null_ratio": 0.0},
            "score": {"dtype": "float", "null_ratio": 0.0},
        },
        produced_at="2026-06-01T11:00:00Z",
        row_count=50,
        leaf_node_id="node-b",
        expected_source_digests={"node-a": "sha256:expected"},
        provenance_graph=(
            ProvenanceNode(
                node_id="node-a",
                kind="transform",
                digest="sha256:actual",
                produced_at="2026-06-01T11:30:00Z",
                upstream_ids=("node-b",),
            ),
            ProvenanceNode(
                node_id="node-b",
                kind="index",
                digest="sha256:b",
                produced_at="2026-06-01T10:00:00Z",
                upstream_ids=("node-a",),
            ),
            ProvenanceNode(
                node_id="orphan-node",
                kind="source",
                digest="sha256:orphan",
                produced_at="2026-06-01T08:00:00Z",
            ),
        ),
    )

    report = validate_slice(
        dataset_slice, contract, policy, evaluated_at="2026-06-01T12:00:00Z"
    )
    codes = {v.code for v in report.violations}

    assert report.allowed is False
    assert "PROVENANCE_CYCLE_DETECTED" in codes
    assert "PROVENANCE_NON_MONOTONIC_TIME" in codes
    assert "PROVENANCE_DIGEST_MISMATCH" in codes
    assert "PROVENANCE_ORPHAN_NODE" in codes


def test_cli_demo_and_input_strict_mode(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = cli_main(["--demo"])
    assert exit_code == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["total"] == 3
    assert payload["allowed_count"] == 1
    assert payload["blocked_count"] == 2
    assert payload == build_demo_scenarios()

    bundle_path = tmp_path / "bundle.json"
    bundle_path.write_text(
        json.dumps(
            {
                "evaluated_at": "2026-06-01T12:00:00Z",
                "contract": {
                    "contract_id": "c1",
                    "version": "1.0",
                    "columns": [
                        {"name": "id", "dtype": "string", "nullable": False, "required": True}
                    ],
                },
                "policy": {
                    "max_slice_age_hours": 1.0,
                    "max_upstream_age_hours": 2.0,
                    "min_row_count": 1,
                },
                "slice": {
                    "slice_id": "stale-cli-slice",
                    "purpose": "training",
                    "schema_columns": {"id": {"dtype": "string", "null_ratio": 0.0}},
                    "produced_at": "2026-06-01T05:00:00Z",
                    "row_count": 20,
                    "leaf_node_id": "n1",
                    "provenance_graph": [
                        {
                            "node_id": "n1",
                            "kind": "snapshot",
                            "digest": "sha256:n1",
                            "produced_at": "2026-06-01T05:00:00Z",
                            "upstream_ids": [],
                        }
                    ],
                },
            }
        ),
        encoding="utf-8",
    )

    strict_code = cli_main(["--input", str(bundle_path), "--strict"])
    assert strict_code == 2
    strict_out = json.loads(capsys.readouterr().out)
    assert strict_out["allowed"] is False
    assert strict_out["status"] == "BLOCK"
