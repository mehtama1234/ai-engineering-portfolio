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
    SQLiteCheckpointStore,
    WebhookAlertConfig,
    build_webhook_payload,
    compare_categorical,
    compare_embeddings,
    compare_numeric,
    compute_distribution_distances,
    compute_js_divergence,
    compute_kl_divergence,
    compute_ks_2samp,
    compute_psi,
    compute_wasserstein_1,
    compute_wasserstein_1d,
    verify_webhook_signature,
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


def test_ks_2samp_and_weighted_wasserstein_metrics() -> None:
    rng = random.Random(99)
    ref = [rng.gauss(0.0, 1.0) for _ in range(300)]
    shifted = [rng.gauss(1.2, 1.0) for _ in range(300)]

    # Identical samples -> KS statistic == 0, p_value == 1, not significant
    same = compute_ks_2samp(ref, ref)
    assert same.statistic == pytest.approx(0.0, abs=1e-8)
    assert same.p_value == pytest.approx(1.0, abs=1e-8)
    assert same.significant is False

    # Shifted samples -> significant KS statistic and positive Wasserstein-1
    dist = compute_distribution_distances(ref, shifted)
    assert dist.ks.statistic > 0.35
    assert dist.ks.p_value < 0.001
    assert dist.ks.significant is True
    assert dist.wasserstein_1 > 0.9

    # Heavy ties handled cleanly
    tied = compute_ks_2samp([1.0, 1.0, 2.0, 2.0], [1.0, 2.0, 2.0, 2.0])
    assert tied.statistic == pytest.approx(0.25, abs=1e-8)

    # Weighted Wasserstein-1: shifting all weight to 10.0 vs 0.0 yields distance 10.0
    w_weighted = compute_wasserstein_1(
        [0.0, 10.0],
        [0.0, 10.0],
        weights_ref=[1.0, 0.0],
        weights_cur=[0.0, 1.0],
    )
    assert w_weighted == pytest.approx(10.0, abs=1e-8)

    # Adversarial / invalid inputs
    with pytest.raises(ValueError, match="alpha"):
        compute_ks_2samp([1.0, 2.0], [1.0, 2.0], alpha=1.5)
    with pytest.raises(ValueError, match="length"):
        compute_wasserstein_1([1.0, 2.0], [1.0, 2.0], weights_ref=[1.0])
    with pytest.raises(ValueError, match="non-negative"):
        compute_wasserstein_1([1.0, 2.0], [1.0, 2.0], weights_ref=[-1.0, 2.0])
    with pytest.raises(ValueError, match="positive"):
        compute_wasserstein_1([1.0, 2.0], [1.0, 2.0], weights_ref=[0.0, 0.0])


def test_sqlite_checkpoint_store_sliding_window_and_persistence(tmp_path: Path) -> None:
    db_file = tmp_path / "checkpoints.sqlite3"

    with SQLiteCheckpointStore(db_file, max_windows=3) as store:
        for i in range(5):
            cp = store.record_window(
                "latency_ms",
                [10.0 + i, 20.0 + i, 30.0 + i],
                timestamp=f"2026-01-01T00:0{i}:00+00:00",
                metadata={"batch": i},
            )
            assert cp.sample_count == 3

        assert store.window_count("latency_ms") == 3
        retained = store.list_checkpoints("latency_ms")
        assert [c.metadata["batch"] for c in retained] == [2, 3, 4]
        assert len(store.get_sliding_window("latency_ms")) == 9
        assert len(store.get_sliding_window("latency_ms", window_count=2)) == 6

        sentinel = DriftSentinel(bins=4)
        sentinel.fit_numeric("latency_ms", [10.0, 20.0, 30.0, 40.0, 50.0])
        report = sentinel.evaluate(numeric={"latency_ms": store.get_sliding_window("latency_ms")})
        report_id = store.save_report("latency_ms", report, metadata={"env": "staging"})
        assert report_id >= 1

    # Reopen from disk to verify persistence
    with SQLiteCheckpointStore(db_file, max_windows=3) as reopened:
        assert reopened.window_count("latency_ms") == 3
        history = reopened.get_report_history("latency_ms", limit=5)
        assert len(history) == 1
        assert history[0]["metadata"]["env"] == "staging"
        assert history[0]["overall_status"] == report.overall_status

    # Validation errors
    with pytest.raises(ValueError, match="max_windows"):
        SQLiteCheckpointStore(":memory:", max_windows=0)
    with SQLiteCheckpointStore(":memory:") as store:
        with pytest.raises(ValueError, match="non-empty"):
            store.record_window("   ", [1.0, 2.0])


def test_webhook_payload_builder_targets_and_hmac_verification() -> None:
    rng = random.Random(17)
    sentinel = DriftSentinel(bins=8)
    sentinel.fit_numeric("amount", [rng.gauss(50.0, 5.0) for _ in range(200)])
    drifted_report = sentinel.evaluate(
        numeric={"amount": [rng.gauss(85.0, 5.0) for _ in range(200)]}
    )
    stable_report = sentinel.evaluate(
        numeric={"amount": [rng.gauss(50.0, 5.0) for _ in range(200)]}
    )

    cfg = WebhookAlertConfig(
        service_name="payments-ml",
        environment="production",
        min_severity="moderate",
        routing_key="rk-123",
        runbook_url="https://runbooks.internal/drift",
        extra_tags={"team": "risk"},
    )

    # Generic signed payload
    signed = build_webhook_payload(
        drifted_report,
        target="generic",
        config=cfg,
        timestamp="2026-01-01T00:00:00+00:00",
        signing_secret="top-secret",
    )
    canonical = json.dumps(signed["payload"], sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert verify_webhook_signature(canonical, signed["signature"], "top-secret") is True
    assert verify_webhook_signature(canonical, signed["signature"], "wrong-secret") is False
    assert verify_webhook_signature(canonical + b" ", signed["signature"], "top-secret") is False
    assert signed["payload"]["should_alert"] is True
    assert signed["payload"]["event_type"] == "drift.alert"
    assert signed["payload"]["runbook_url"] == "https://runbooks.internal/drift"

    # Slack payload
    slack = build_webhook_payload(drifted_report, target="slack", config=cfg)
    assert slack["blocks"][0]["type"] == "header"
    assert slack["metadata"]["should_alert"] is True

    # PagerDuty trigger vs resolve
    pd_trigger = build_webhook_payload(drifted_report, target="pagerduty", config=cfg)
    pd_resolve = build_webhook_payload(stable_report, target="pagerduty", config=cfg)
    assert pd_trigger["event_action"] == "trigger"
    assert pd_trigger["payload"]["severity"] == "critical"
    assert pd_resolve["event_action"] == "resolve"
    assert pd_resolve["payload"]["severity"] == "info"

    with pytest.raises(ValueError, match="Unsupported webhook target"):
        build_webhook_payload(drifted_report, target="invalid")  # type: ignore[arg-type]


def test_cli_bench_emits_deterministic_json_receipts(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["--bench", "--seed", "42", "--compact"])
    assert exit_code == 0
    receipt = json.loads(capsys.readouterr().out)

    assert receipt["benchmark"] == "drift-sentinel"
    assert receipt["seed"] == 42
    assert receipt["elapsed_ms"] >= 0.0
    assert receipt["total_samples_processed"] > 0
    assert receipt["distance_metrics"]["ks"]["significant"] is True
    assert receipt["distance_metrics"]["wasserstein_1"] > 0.0
    assert receipt["checkpoint_store"]["windows_retained"] == 5
    assert receipt["webhooks"]["generic_signature_prefix"].startswith("sha256=")
    assert receipt["webhooks"]["pagerduty_action"] == "trigger"
