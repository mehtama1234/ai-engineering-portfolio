"""Unit and CLI tests for bio_assay_loop."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from bio_assay_loop import (
    AssayLoopRanker,
    AssayMeasurement,
    AssayProvenance,
    CandidatePrior,
    __version__,
    compute_posterior,
    expected_improvement,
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
