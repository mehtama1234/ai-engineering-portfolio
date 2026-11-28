"""Tests for drift-sentinel core metrics, edge cases, embedding drift, and CLI."""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

import pytest

from drift_sentinel import (
    DriftSentinel,
    DriftThresholds,
    compare_categorical,
    compare_embeddings,
    compare_numeric,
    compute_js_divergence,
    compute_kl_divergence,
    compute_psi,
    compute_wasserstein_1d,
)
from drift_sentinel.cli import main


def test_identical_distributions_produce_zero_drift() -> None:
    rng = random.Random(7)
    sample = [rng.gauss(10.0, 2.0) for _ in range(300)]

    report = compare_numeric(sample, sample, name="latency_ms", bins=10)
    assert report.psi == pytest.approx(0.0, abs=1e-7)
    assert report.kl_divergence == pytest.approx(0.0, abs=1e-7)
    assert report.js_divergence == pytest.approx(0.0, abs=1e-7)
    assert report.wasserstein_1d == pytest.approx(0.0, abs=1e-7)
    assert report.status == "stable"
    assert report.reference_count == 300
    assert report.current_count == 300


def test_shifted_score_distribution_triggers_critical_drift() -> None:
    rng = random.Random(11)
    ref = [rng.gauss(0.2, 0.05) for _ in range(400)]
    cur = [rng.gauss(0.6, 0.08) for _ in range(400)]

    report = compare_numeric(ref, cur, name="risk_score", kind="score", bins=10)
    assert report.status == "critical"
    assert report.psi > 0.25
    assert report.kl_divergence > 0.15
    assert 0.0 < report.js_divergence <= 1.0
    assert report.wasserstein_1d is not None and report.wasserstein_1d > 0.35
    # Verify JSON-serializability
    serialized = json.dumps(report.to_dict())
    assert '"risk_score"' in serialized


def test_categorical_drift_detects_unseen_categories() -> None:
    ref = ["web"] * 60 + ["ios"] * 25 + ["android"] * 15
    cur = ["web"] * 30 + ["ios"] * 20 + ["android"] * 15 + ["kiosk"] * 35

    report = compare_categorical(ref, cur, name="device_type")
    assert report.status == "critical"
    assert report.unseen_categories == ("kiosk",)
    assert report.psi > 0.25
    assert any(b.label == "kiosk" and b.reference_count == 0 for b in report.bins)


def test_embedding_drift_detects_directional_shift() -> None:
    rng = random.Random(23)
    ref = [[rng.gauss(0.0, 1.0) for _ in range(6)] for _ in range(200)]
    # Stable batch
    cur_stable = [[rng.gauss(0.0, 1.0) for _ in range(6)] for _ in range(200)]
    # Shifted batch along dimensions 0 and 1
    cur_shifted = [
        [rng.gauss(2.5 if d < 2 else 0.0, 1.0) for d in range(6)]
        for _ in range(200)
    ]

    stable_rep = compare_embeddings(ref, cur_stable, name="doc_emb", bins=8)
    shifted_rep = compare_embeddings(ref, cur_shifted, name="doc_emb", bins=8)

    assert shifted_rep.centroid_l2_distance > stable_rep.centroid_l2_distance
    assert shifted_rep.mean_dimension_psi > stable_rep.mean_dimension_psi
    assert shifted_rep.status == "critical"
    top_dims = {entry["dimension"] for entry in shifted_rep.top_drifted_dimensions[:2]}
    assert top_dims == {0, 1}


def test_edge_cases_and_validation_errors() -> None:
    # Constant reference distribution should not crash
    const_rep = compare_numeric([5.0] * 50, [5.0] * 50, name="const_feat")
    assert const_rep.psi == pytest.approx(0.0, abs=1e-7)
    assert const_rep.status == "stable"

    # Invalid inputs raise ValueError
    with pytest.raises(ValueError, match="at least one value"):
        compare_numeric([], [1.0, 2.0])

    with pytest.raises(ValueError, match="finite"):
        compare_numeric([1.0, math.nan], [1.0, 2.0])

    with pytest.raises(ValueError, match="mismatch"):
        compare_embeddings([[1.0, 2.0]], [[1.0, 2.0, 3.0]])

    with pytest.raises(ValueError, match="strictly less"):
        DriftThresholds(moderate_psi=0.3, critical_psi=0.2)

    # Low-level metric sanity
    assert compute_psi([0.5, 0.5], [0.5, 0.5]) == pytest.approx(0.0, abs=1e-7)
    assert compute_kl_divergence([0.5, 0.5], [0.5, 0.5]) == pytest.approx(0.0, abs=1e-7)
    assert compute_js_divergence([1.0, 0.0], [0.0, 1.0]) > 0.99
    assert compute_wasserstein_1d([0.0, 1.0], [2.0, 3.0]) == pytest.approx(2.0, abs=1e-7)


def test_sentinel_workflow_and_cli_execution(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 1. CLI --demo mode
    exit_code = main(["--demo", "--seed", "42", "--compact"])
    assert exit_code == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert demo_out["overall_status"] == "critical"
    assert demo_out["feature_count"] == 3
    assert demo_out["embedding_count"] == 1
    assert len(demo_out["alerts"]) >= 1

    # 2. CLI --input JSON file mode
    payload = {
        "reference": {
            "numeric": {"age": [20 + i * 2 for i in range(20)]},
            "scores": {"prob": [round(0.05 + i * 0.04, 3) for i in range(20)]},
            "categorical": {"tier": ["free", "free", "pro", "enterprise"] * 5},
        },
        "current": {
            "numeric": {"age": [20.1 + i * 2 for i in range(20)]},
            "scores": {"prob": [round(0.051 + i * 0.04, 3) for i in range(20)]},
            "categorical": {"tier": ["free", "free", "pro", "enterprise"] * 5},
        },
    }
    input_file = tmp_path / "batch.json"
    input_file.write_text(json.dumps(payload), encoding="utf-8")

    exit_code = main(["--input", str(input_file), "--bins", "4"])
    assert exit_code == 0
    file_out = json.loads(capsys.readouterr().out)
    assert file_out["overall_status"] == "stable"
    assert file_out["feature_count"] == 3

    # 3. Unfitted feature raises KeyError in DriftSentinel
    sentinel = DriftSentinel()
    with pytest.raises(KeyError):
        sentinel.evaluate(numeric={"unknown": [1.0, 2.0]})
