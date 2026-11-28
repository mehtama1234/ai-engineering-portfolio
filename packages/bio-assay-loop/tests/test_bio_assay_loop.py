"""Unit and CLI tests for bio_assay_loop."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from bio_assay_loop import (
    AssayLoopRanker,
    AssayMeasurement,
    AssayProvenance,
    BatchAcquisitionSelector,
    BatchNormalizer,
    CandidatePrior,
    ExperimentHitRateTracker,
    NumericCandidate,
    __version__,
    compute_posterior,
    expected_improvement,
    run_benchmark,
    wilson_interval,
)
from bio_assay_loop.cli import main as cli_main


def _make_provenance(
    assay_id: str = "ASSAY-01",
    z_prime: float = 0.8,
    replicates: int = 3,
    batch_id: str = "BATCH-01",
) -> AssayProvenance:
    return AssayProvenance(
        assay_id=assay_id,
        protocol_version="v1.0",
        instrument_id="INST-01",
        operator="op-1",
        batch_id=batch_id,
        control_z_prime=z_prime,
        timestamp_iso="2026-03-14T12:00:00Z",
        replicate_count=replicates,
    )


def test_provenance_quality_weighting_and_posterior_fusion() -> None:
    prior = CandidatePrior("C1", predicted_mean=6.0, predicted_std=1.0)
    high_q = AssayMeasurement("C1", measured_activity=8.0, measurement_std=0.25, is_hit=True, provenance=_make_provenance(z_prime=0.85, replicates=3))
    low_q = AssayMeasurement("C1", measured_activity=8.0, measurement_std=0.25, is_hit=True, provenance=_make_provenance(assay_id="ASSAY-LOW", z_prime=-0.1, replicates=1))

    mean_high, std_high, weight_high = compute_posterior(prior, [high_q])
    mean_low, std_low, weight_low = compute_posterior(prior, [low_q])

    assert weight_high > weight_low
    # Higher quality assay pulls posterior closer to measured 8.0 and shrinks std more tightly.
    assert mean_high > mean_low > prior.predicted_mean
    assert std_high < std_low < prior.predicted_std


def test_hit_rate_feedback_adapts_exploration_beta() -> None:
    ranker = AssayLoopRanker(hit_threshold=7.0, target_hit_rate=0.50, base_beta=1.5)
    ranker.register_candidates(
        [
            CandidatePrior("C1", 7.2, 0.5),
            CandidatePrior("C2", 7.1, 0.5),
            CandidatePrior("C3", 6.8, 1.2),
            CandidatePrior("C4", 7.0, 0.4),
        ]
    )

    # Record two misses -> empirical hit rate below target -> beta should increase.
    prov = _make_provenance()
    ranker.record_measurements(
        [
            AssayMeasurement("C1", 5.5, 0.2, is_hit=False, provenance=prov),
            AssayMeasurement("C2", 5.8, 0.2, is_hit=False, provenance=prov),
        ]
    )
    report_miss = ranker.rank(strategy="ucb", batch_size=2)
    assert report_miss.effective_beta > ranker.base_beta
    assert report_miss.hit_rate_summary.total_tested == 2
    assert report_miss.hit_rate_summary.total_hits == 0
    assert report_miss.recommended_batch == ("C3", "C4")

    # Now test a high-hit scenario -> beta should tighten below base_beta.
    ranker_hits = AssayLoopRanker(hit_threshold=7.0, target_hit_rate=0.30, base_beta=1.5)
    ranker_hits.register_candidates(
        [
            CandidatePrior("H1", 7.5, 0.5),
            CandidatePrior("H2", 7.4, 0.5),
            CandidatePrior("H3", 7.1, 0.6),
        ]
    )
    ranker_hits.record_measurements(
        [
            AssayMeasurement("H1", 7.9, 0.2, is_hit=True, provenance=prov),
            AssayMeasurement("H2", 8.1, 0.2, is_hit=True, provenance=prov),
        ]
    )
    report_hits = ranker_hits.rank(strategy="ucb", batch_size=1)
    assert report_hits.effective_beta < ranker_hits.base_beta
    assert report_hits.hit_rate_summary.observed_hit_rate == 1.0


def test_acquisition_strategies_and_provenance_audit() -> None:
    ranker = AssayLoopRanker(hit_threshold=7.0, cost_aware=False)
    ranker.register_candidates(
        [
            CandidatePrior("A", 7.5, 0.2),
            CandidatePrior("B", 7.2, 1.2),
            CandidatePrior("C", 6.2, 0.3),
        ]
    )
    ranker.record_measurements(
        [
            AssayMeasurement(
                "C",
                measured_activity=6.0,
                measurement_std=0.3,
                is_hit=False,
                provenance=_make_provenance(assay_id="ASSAY-BAD-Z", z_prime=0.2),
            )
        ]
    )

    ei_report = ranker.rank(strategy="ei", batch_size=2)
    pi_report = ranker.rank(strategy="pi", batch_size=2)

    assert ei_report.provenance_audit.low_z_prime_assays == ("ASSAY-BAD-Z",)
    assert ei_report.provenance_audit.unique_assays == 1
    assert ei_report.ranked_candidates[0].candidate_id == "B"
    assert pi_report.ranked_candidates[0].candidate_id == "A"
    assert expected_improvement(7.5, 0.0, 7.0) == pytest.approx(0.5)


def test_validation_and_edge_cases() -> None:
    assert __version__ == "0.1.0"
    assert wilson_interval(0, 0) == (0.0, 1.0)
    lo, hi = wilson_interval(5, 10, confidence_level=0.95)
    assert 0.0 < lo < 0.5 < hi < 1.0

    with pytest.raises(ValueError, match="control_z_prime"):
        _make_provenance(z_prime=1.2)

    with pytest.raises(ValueError, match="predicted_std"):
        CandidatePrior("BAD", predicted_mean=5.0, predicted_std=0.0)

    ranker = AssayLoopRanker()
    with pytest.raises(ValueError, match="No candidates registered"):
        ranker.rank()

    ranker.register_candidates([CandidatePrior("X", 6.0, 0.5)])
    with pytest.raises(KeyError, match="Unknown candidate_id"):
        ranker.record_measurements(
            [AssayMeasurement("MISSING", 7.0, 0.2, True, _make_provenance())]
        )

    with pytest.raises(ValueError, match="Unsupported strategy"):
        ranker.rank(strategy="invalid")


def test_cli_demo_and_input_file(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    rc = cli_main(["--demo", "--strategy", "ucb", "--batch-size", "2"])
    assert rc == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["strategy"] == "ucb"
    assert len(data["recommended_batch"]) == 2
    assert data["provenance_audit"]["low_z_prime_assays"] == ["ASSAY-FRET-04"]

    input_payload = {
        "config": {"hit_threshold": 6.5, "cost_aware": True},
        "candidates": [
            {"candidate_id": "M1", "predicted_mean": 7.0, "predicted_std": 0.4, "cost_units": 1.0},
            {"candidate_id": "M2", "predicted_mean": 7.0, "predicted_std": 0.4, "cost_units": 2.0},
        ],
        "measurements": [],
    }
    input_file = tmp_path / "loop.json"
    input_file.write_text(json.dumps(input_payload), encoding="utf-8")

    rc2 = cli_main(["--input", str(input_file), "--strategy", "ei", "--batch-size", "1"])
    assert rc2 == 0
    data2 = json.loads(capsys.readouterr().out)
    assert data2["recommended_batch"] == ["M1"]


def test_batch_acquisition_ucb_ei_diversity_and_adversarial() -> None:
    candidates = [
        NumericCandidate("A", mean=8.0, std=0.4, features=(0.0, 0.0), cost=1.0),
        NumericCandidate("B", mean=7.95, std=0.4, features=(0.05, 0.0), cost=1.0),
        NumericCandidate("C", mean=7.6, std=0.5, features=(4.0, 4.0), cost=1.0),
        NumericCandidate("D", mean=7.2, std=0.0, features=(8.0, 8.0), cost=2.5),
    ]

    # Without diversity penalization, UCB picks A then B (highest raw UCB).
    ucb_plain = BatchAcquisitionSelector(strategy="ucb", beta=1.0, diversity_weight=0.0)
    res_plain = ucb_plain.select_batch(candidates, batch_size=2)
    assert [p.candidate_id for p in res_plain.picks] == ["A", "B"]

    # With diversity penalization, nearby B is down-weighted so distant C is selected second.
    ucb_div = BatchAcquisitionSelector(
        strategy="ucb", beta=1.0, diversity_weight=0.9, length_scale=0.5
    )
    res_div = ucb_div.select_batch(candidates, batch_size=2)
    assert [p.candidate_id for p in res_div.picks] == ["A", "C"]
    assert res_div.picks[1].penalized_score <= res_div.picks[1].raw_score

    # Expected Improvement with budget constraint skips expensive D.
    ei_sel = BatchAcquisitionSelector(strategy="ei", cost_aware=True)
    res_ei = ei_sel.select_batch(candidates, batch_size=4, incumbent=7.5, budget=3.0)
    assert len(res_ei.picks) == 3
    assert res_ei.total_cost == pytest.approx(3.0)
    assert "D" not in [p.candidate_id for p in res_ei.picks]

    # Adversarial / validation checks.
    with pytest.raises(ValueError, match="incumbent"):
        ei_sel.select_batch(candidates, batch_size=2)

    with pytest.raises(ValueError, match="Duplicate candidate_id"):
        ucb_plain.select_batch([candidates[0], candidates[0]], batch_size=1)

    with pytest.raises(ValueError, match="matching feature dimensions"):
        ucb_div.select_batch(
            [
                NumericCandidate("X", 1.0, 0.2, features=(0.0,)),
                NumericCandidate("Y", 1.0, 0.2, features=(0.0, 1.0)),
            ],
            batch_size=2,
        )


def test_z_score_batch_normalization_and_degenerate_batches() -> None:
    prov_b1 = _make_provenance(assay_id="A1", batch_id="B1")
    prov_b2 = _make_provenance(assay_id="A2", batch_id="B2")
    prov_single = _make_provenance(assay_id="A3", batch_id="B_SINGLE")
    prov_const = _make_provenance(assay_id="A4", batch_id="B_CONST")

    measurements = [
        # Batch B1: mean 10, std 2 (population)
        AssayMeasurement("C1", 8.0, 0.4, False, prov_b1),
        AssayMeasurement("C2", 10.0, 0.4, False, prov_b1),
        AssayMeasurement("C3", 12.0, 0.4, True, prov_b1),
        # Batch B2: shifted & scaled version of B1 (2x + 100)
        AssayMeasurement("C4", 116.0, 0.8, False, prov_b2),
        AssayMeasurement("C5", 120.0, 0.8, False, prov_b2),
        AssayMeasurement("C6", 124.0, 0.8, True, prov_b2),
        # Degenerate batches: single sample and zero variance
        AssayMeasurement("C7", 5.0, 0.3, False, prov_single),
        AssayMeasurement("C8", 7.0, 0.2, True, prov_const),
        AssayMeasurement("C9", 7.0, 0.2, True, prov_const),
    ]

    normalizer = BatchNormalizer(ddof=1, clip_z=3.0)
    normalized, stats = normalizer.fit_transform(measurements)

    z_by_cid = {item.measurement.candidate_id: item.z_score for item in normalized}
    # Corresponding positions across B1 and B2 must align identically after z-scoring.
    assert z_by_cid["C1"] == pytest.approx(z_by_cid["C4"])
    assert z_by_cid["C2"] == pytest.approx(0.0)
    assert z_by_cid["C3"] == pytest.approx(z_by_cid["C6"])
    assert z_by_cid["C3"] == pytest.approx(1.0)

    # Degenerate batches safely emit 0.0 without NaN or ZeroDivisionError.
    assert stats["B_SINGLE"].degenerate is True
    assert stats["B_CONST"].degenerate is True
    assert z_by_cid["C7"] == 0.0
    assert z_by_cid["C8"] == 0.0
    assert z_by_cid["C9"] == 0.0

    # Clipped numeric batch normalization caps extreme outliers.
    clip_norm = BatchNormalizer(ddof=0, clip_z=1.5)
    norm_nums, _ = clip_norm.normalize_numeric_batches({"P1": [0.0, 0.0, 0.0, 0.0, 100.0]})
    assert max(norm_nums["P1"]) == pytest.approx(1.5)

    # Round-trip conversion to AssayMeasurement preserves provenance and hits.
    rebuilt = normalizer.normalize_to_measurements(measurements[:6])
    assert len(rebuilt) == 6
    assert rebuilt[2].measured_activity == pytest.approx(1.0)
    assert rebuilt[2].is_hit is True


def test_experiment_hit_rate_tracker_and_regression_alert() -> None:
    tracker = ExperimentHitRateTracker(
        target_hit_rate=0.40,
        window_size=2,
        baseline_hit_rate=0.10,
        alert_tolerance=0.05,
    )

    r1 = tracker.record_round("R1", tested=10, hits=5, batch_id="B1")
    assert r1.hit_rate == pytest.approx(0.50)
    assert r1.enrichment_factor == pytest.approx(5.0)

    # Record measurements with duplicate candidate_id to verify per-candidate deduplication.
    prov = _make_provenance(batch_id="B2")
    r2 = tracker.record_measurements(
        "R2",
        [
            AssayMeasurement("X1", 8.0, 0.2, True, prov),
            AssayMeasurement("X1", 7.8, 0.2, False, prov),  # same candidate, already hit
            AssayMeasurement("X2", 5.0, 0.2, False, prov),
            AssayMeasurement("X3", 5.1, 0.2, False, prov),
            AssayMeasurement("X4", 5.2, 0.2, False, prov),
        ],
    )
    assert r2.tested == 4
    assert r2.hits == 1
    assert r2.batch_id == "B2"

    # Third round drops sharply -> rolling hit rate below target - tolerance -> regression alert.
    tracker.record_round("R3", tested=10, hits=1, batch_id="B3")
    rep = tracker.report()

    assert rep.rounds_recorded == 3
    assert rep.total_tested == 24
    assert rep.total_hits == 7
    assert rep.best_round_id == "R1"
    assert rep.trend_slope < 0.0
    assert rep.regression_alert is True

    with pytest.raises(ValueError, match="Duplicate round_id"):
        tracker.record_round("R1", tested=5, hits=1)

    with pytest.raises(ValueError, match="0 <= hits <= tested"):
        tracker.record_round("R4", tested=3, hits=4)


def test_cli_bench_determinism_and_latency(capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli_main(["--bench"])
    assert rc == 0
    receipt = json.loads(capsys.readouterr().out)

    assert receipt["benchmark"] == "bio-assay-loop"
    assert receipt["status"] == "ok"
    assert receipt["elapsed_ms"] <= 200.0
    assert receipt["normalization"]["batches_normalized"] == 8
    assert receipt["acquisition"]["ucb_selected_count"] == 16
    assert receipt["acquisition"]["ei_selected_count"] == 16
    assert receipt["hit_rate_tracker"]["rounds_recorded"] == 8

    # Determinism check: identical seed produces identical top picks and hit-rate summary.
    receipt_b = run_benchmark(num_candidates=400, num_batches=8, batch_size=16, seed=42)
    assert receipt_b["acquisition"] == receipt["acquisition"]
    assert receipt_b["hit_rate_tracker"] == receipt["hit_rate_tracker"]

