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
    detect_lineage_cycles,
    detect_schema_evolution,
    export_lineage_dot,
    propagate_upstream_staleness,
    run_benchmark,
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


def test_multihop_cycle_detection_self_loop_and_disjoint_cycles() -> None:
    nodes = (
        # 3-hop cycle: a -> b -> c -> a
        ProvenanceNode("a", "transform", "sha256:a", "2026-06-01T08:00:00Z", ("c",)),
        ProvenanceNode("b", "transform", "sha256:b", "2026-06-01T09:00:00Z", ("a",)),
        ProvenanceNode("c", "transform", "sha256:c", "2026-06-01T10:00:00Z", ("b",)),
        # Downstream node fed by cycle (not itself cyclic!)
        ProvenanceNode("leaf", "index", "sha256:leaf", "2026-06-01T11:00:00Z", ("c",)),
        # Disjoint self-loop
        ProvenanceNode("self_loop", "snapshot", "sha256:s", "2026-06-01T10:00:00Z", ("self_loop",)),
    )

    report = detect_lineage_cycles(nodes)
    assert report.has_cycles is True
    assert set(report.cyclic_node_ids) == {"a", "b", "c", "self_loop"}
    assert "leaf" not in report.cyclic_node_ids
    assert ("a", "b", "c", "a") in report.cycles
    assert ("self_loop", "self_loop") in report.cycles
    assert ("c", "a") in report.cyclic_edges
    assert ("c", "leaf") not in report.cyclic_edges


def test_multihop_upstream_staleness_propagation_and_cycle_safety() -> None:
    policy = FreshnessPolicy(
        max_slice_age_hours=12.0,
        max_upstream_age_hours=24.0,
    )
    # Diamond DAG:
    #   src_stale (60h) -> tf_left (4h)  -> merge (2h) -> leaf_idx (1h)
    #   src_fresh (6h)  -> tf_right (3h) -> merge (2h)
    #   src_fresh (6h)  -> clean_branch (1h)
    nodes = (
        ProvenanceNode("src_stale", "source", "sha256:1", "2026-05-30T00:00:00Z"),
        ProvenanceNode("src_fresh", "source", "sha256:2", "2026-06-01T06:00:00Z"),
        ProvenanceNode("tf_left", "transform", "sha256:3", "2026-06-01T08:00:00Z", ("src_stale",)),
        ProvenanceNode("tf_right", "transform", "sha256:4", "2026-06-01T09:00:00Z", ("src_fresh",)),
        ProvenanceNode(
            "merge", "snapshot", "sha256:5", "2026-06-01T10:00:00Z", ("tf_left", "tf_right")
        ),
        ProvenanceNode("leaf_idx", "index", "sha256:6", "2026-06-01T11:00:00Z", ("merge",)),
        ProvenanceNode("clean_branch", "index", "sha256:7", "2026-06-01T11:00:00Z", ("src_fresh",)),
    )

    prop = propagate_upstream_staleness(nodes, policy, evaluated_at="2026-06-01T12:00:00Z")
    assert prop.has_cycles is False
    assert prop.directly_stale_ids == ("src_stale",)
    assert prop.propagated_stale_ids == ("leaf_idx", "merge", "tf_left")
    assert prop.fresh_ids == ("clean_branch", "src_fresh", "tf_right")
    assert prop.nodes["leaf_idx"].effective_age_hours == 60.0
    assert prop.nodes["leaf_idx"].direct_age_hours == 1.0
    assert prop.nodes["leaf_idx"].stale_hop_distance == 3
    assert prop.nodes["leaf_idx"].stale_ancestors == ("src_stale",)
    assert prop.blast_radius["src_stale"] == ("leaf_idx", "merge", "tf_left")

    # Cycle-safe propagation must terminate and propagate stale effective age
    cyclic_nodes = (
        ProvenanceNode("c1", "transform", "sha256:c1", "2026-05-30T00:00:00Z", ("c2",)),
        ProvenanceNode("c2", "transform", "sha256:c2", "2026-06-01T11:00:00Z", ("c1",)),
    )
    cyclic_prop = propagate_upstream_staleness(
        cyclic_nodes, policy, evaluated_at="2026-06-01T12:00:00Z"
    )
    assert cyclic_prop.has_cycles is True
    assert cyclic_prop.nodes["c2"].is_propagated_stale is True
    assert cyclic_prop.nodes["c2"].effective_age_hours == 60.0


def test_schema_evolution_breaking_and_non_breaking_changes() -> None:
    v1 = SchemaContract(
        contract_id="docs-contract",
        version="1.0.0",
        columns=(
            ColumnSpec("id", "string", nullable=False, required=True),
            ColumnSpec("count", "int", nullable=True, required=True),
            ColumnSpec("legacy", "string", nullable=True, required=False),
            ColumnSpec("score", "float", nullable=True, required=False),
        ),
        allow_extra_columns=True,
    )
    v2_breaking = SchemaContract(
        contract_id="docs-contract",
        version="2.0.0",
        columns=(
            ColumnSpec("id", "string", nullable=False, required=True),
            ColumnSpec("count", "float", nullable=False, required=True),
            ColumnSpec("score", "float", nullable=True, required=True),
            ColumnSpec("new_req", "vector", nullable=False, required=True),
            ColumnSpec("new_opt", "json", nullable=True, required=False),
        ),
        allow_extra_columns=False,
    )

    strict_report = detect_schema_evolution(v1, v2_breaking, allow_safe_widening=False)
    codes = {c.code for c in strict_report.changes}
    assert strict_report.compatible is False
    assert strict_report.recommended_bump == "major"
    assert {
        "COLUMN_REMOVED",
        "DTYPE_INCOMPATIBLE_CHANGE",
        "NULLABILITY_TIGHTENED",
        "REQUIREDNESS_TIGHTENED",
        "REQUIRED_COLUMN_ADDED",
        "OPTIONAL_COLUMN_ADDED",
        "EXTRA_COLUMNS_DISALLOWED",
    }.issubset(codes)

    widened_report = detect_schema_evolution(v1, v2_breaking, allow_safe_widening=True)
    widened_codes = {c.code for c in widened_report.changes}
    assert "DTYPE_SAFE_WIDENING" in widened_codes
    assert "DTYPE_INCOMPATIBLE_CHANGE" not in widened_codes

    # Purely additive optional column is compatible (minor bump)
    v1_minor = SchemaContract(
        contract_id="docs-contract",
        version="1.1.0",
        columns=v1.columns + (ColumnSpec("meta", "json", nullable=True, required=False),),
        allow_extra_columns=True,
    )
    minor_report = detect_schema_evolution(v1, v1_minor)
    assert minor_report.compatible is True
    assert minor_report.breaking_count == 0
    assert minor_report.recommended_bump == "minor"

    # Identical contract recommends patch
    same_report = detect_schema_evolution(v1, v1)
    assert same_report.compatible is True
    assert same_report.recommended_bump == "patch"


def test_graphviz_dot_export_annotations_and_adversarial_escaping() -> None:
    policy = FreshnessPolicy(max_slice_age_hours=12.0, max_upstream_age_hours=24.0)
    weird_id = 'src "raw"\nline\\1'
    nodes = (
        ProvenanceNode(weird_id, "source", "sha256:abcdef1234567890", "2026-05-30T00:00:00Z"),
        ProvenanceNode("tf-1", "transform", "sha256:1111222233334444", "2026-06-01T11:00:00Z", (weird_id,)),
    )
    dataset_slice = DatasetSlice(
        slice_id='slice "test"',
        purpose="retrieval",
        schema_columns={"id": {"dtype": "string", "null_ratio": 0.0}},
        produced_at="2026-06-01T11:00:00Z",
        row_count=50,
        provenance_graph=nodes,
        leaf_node_id="tf-1",
    )
    staleness = propagate_upstream_staleness(
        dataset_slice, policy, evaluated_at="2026-06-01T12:00:00Z"
    )
    dot = export_lineage_dot(dataset_slice, staleness_report=staleness)

    assert dot.startswith('digraph "slice \\"test\\"" {')
    assert dot.strip().endswith("}")
    assert 'src \\"raw\\"\\nline\\\\1' in dot
    assert "tf-1 [LEAF]" in dot
    assert 'fillcolor="#fecaca"' in dot  # directly stale
    assert 'fillcolor="#fef08a"' in dot  # propagated stale
    assert "->" in dot


def test_cli_bench_and_dot_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = cli_main(["--bench"])
    assert code == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "lineage-guard-scale"
    assert receipt["dag_nodes"] == 200
    assert receipt["receipts"]["directly_stale_nodes"] == 2
    assert receipt["receipts"]["propagated_stale_nodes"] > 0
    assert receipt["receipts"]["cycles_detected"] >= 1
    assert receipt["receipts"]["breaking_changes"] == 3
    assert receipt["receipts"]["dot_bytes"] > 1000
    assert receipt["timings_ms"]["total"] < 500.0

    # Verify programmatic run_benchmark matches schema
    direct = run_benchmark(num_layers=6, width=4, num_columns=10)
    assert direct["dag_nodes"] == 24

    # Verify --input --dot outputs DOT graph
    bundle_path = tmp_path / "dot_bundle.json"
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
                    "max_slice_age_hours": 12.0,
                    "max_upstream_age_hours": 24.0,
                    "min_row_count": 1,
                },
                "slice": {
                    "slice_id": "dot-cli-slice",
                    "purpose": "training",
                    "schema_columns": {"id": {"dtype": "string", "null_ratio": 0.0}},
                    "produced_at": "2026-06-01T11:00:00Z",
                    "row_count": 10,
                    "leaf_node_id": "n1",
                    "provenance_graph": [
                        {
                            "node_id": "n1",
                            "kind": "snapshot",
                            "digest": "sha256:n1",
                            "produced_at": "2026-06-01T11:00:00Z",
                            "upstream_ids": [],
                        }
                    ],
                },
            }
        ),
        encoding="utf-8",
    )
    dot_code = cli_main(["--input", str(bundle_path), "--dot"])
    assert dot_code == 0
    dot_out = capsys.readouterr().out
    assert 'digraph "dot-cli-slice"' in dot_out
    assert "n1 [LEAF]" in dot_out
