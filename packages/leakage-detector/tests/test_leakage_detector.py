"""Tests for leakage_detector."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from leakage_detector import (
    ContaminationScanner,
    Document,
    MinHash13GramScanner,
    MinHashLSHIndex,
    ScanConfig,
    Scanner13GramConfig,
    __version__,
    build_demo_dataset,
    compute_inflation_bounds,
    longest_common_token_span,
    minhash_signature,
    normalize_text,
    paraphrase_normalize,
    paraphrase_tokens,
    tokenize,
    word_ngrams,
)
from leakage_detector.cli import main


def test_version_and_normalization() -> None:
    assert __version__ == "0.1.0"
    assert normalize_text("  Hello,   WORLD!! \n") == "hello world"
    tokens = tokenize("Dijkstra's algorithm: O(E log V)!")
    assert tokens == ["dijkstra", "s", "algorithm", "o", "e", "log", "v"]
    assert len(word_ngrams(tokens, 3)) == len(tokens) - 2


def test_exact_embedded_substring_and_fuzzy_detection() -> None:
    corpus, benchmark = build_demo_dataset()
    scanner = ContaminationScanner(ScanConfig(ngram_size=5))
    report = scanner.scan(corpus, benchmark)

    assert report.corpus_size == 4
    assert report.benchmark_size == 3
    assert report.contaminated_benchmark_count == 2
    assert report.contamination_rate == pytest.approx(2 / 3, rel=1e-3)

    by_bench = {m.benchmark_id: m for m in report.matches}
    assert "bench-exact-1" in by_bench
    assert by_bench["bench-exact-1"].severity == "exact"
    assert by_bench["bench-exact-1"].ngram_containment == 1.0
    assert by_bench["bench-exact-1"].corpus_id == "train-001"

    assert "bench-fuzzy-2" in by_bench
    assert by_bench["bench-fuzzy-2"].corpus_id == "train-003"
    assert by_bench["bench-fuzzy-2"].fuzzy_ratio >= 0.72

    assert "bench-clean-3" not in by_bench


def test_longest_common_token_span_and_minhash_determinism() -> None:
    span_len, start_idx = longest_common_token_span(
        ["alpha", "beta", "gamma", "delta"],
        ["zero", "alpha", "beta", "gamma", "omega"],
    )
    assert span_len == 3
    assert start_idx == 1

    sig1 = minhash_signature({"abcd", "bcde", "cdef"}, num_perms=16)
    sig2 = minhash_signature({"cdef", "abcd", "bcde"}, num_perms=16)
    assert sig1 == sig2
    assert len(sig1) == 16


def test_validation_and_edge_cases() -> None:
    with pytest.raises(ValueError):
        ScanConfig(ngram_size=0)
    with pytest.raises(ValueError):
        ScanConfig(min_containment=1.5)
    with pytest.raises(ValueError):
        Document(doc_id="   ", text="hello")

    scanner = ContaminationScanner()
    empty_report = scanner.scan([], [])
    assert empty_report.contaminated_benchmark_count == 0
    assert empty_report.contamination_rate == 0.0
    assert empty_report.matches == []

    # Duplicate IDs must raise ValueError.
    dup = [Document(doc_id="dup", text="a"), Document(doc_id="dup", text="b")]
    with pytest.raises(ValueError, match="Duplicate"):
        scanner.scan(dup, [])

    # Short benchmark item (< ngram_size) still detected cleanly without division by zero.
    short_report = scanner.scan(
        [Document(doc_id="c1", text="quantum tunneling")],
        [Document(doc_id="b1", text="quantum tunneling")],
    )
    assert short_report.contaminated_benchmark_count == 1
    assert short_report.matches[0].severity == "exact"


def test_cli_demo_and_file_inputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = main(["--demo"])
    assert rc == 0
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert payload["benchmark_size"] == 3
    assert payload["contaminated_benchmark_count"] == 2

    corpus_file = tmp_path / "corpus.jsonl"
    bench_file = tmp_path / "bench.json"
    corpus_file.write_text(
        json.dumps({"id": "c1", "text": "The quick brown fox jumps over the lazy dog."})
        + "\n",
        encoding="utf-8",
    )
    bench_file.write_text(
        json.dumps(
            [{"id": "b1", "text": "The quick brown fox jumps over the lazy dog."}]
        ),
        encoding="utf-8",
    )

    rc_file = main(
        [
            "--corpus",
            str(corpus_file),
            "--benchmark",
            str(bench_file),
            "--fail-on-contamination",
        ]
    )
    assert rc_file == 2
    file_payload = json.loads(capsys.readouterr().out)
    assert file_payload["contaminated_benchmark_count"] == 1
    assert file_payload["matches"][0]["severity"] == "exact"


def test_minhash_13gram_exact_paraphrase_and_split_masks() -> None:
    corpus, benchmark = build_demo_dataset()
    scanner = MinHash13GramScanner(Scanner13GramConfig())
    report = scanner.scan(
        corpus,
        benchmark,
        item_scores={"bench-exact-1": 1.0, "bench-fuzzy-2": 0.9, "bench-clean-3": 0.5},
    )

    assert report.corpus_size == 4
    assert report.benchmark_size == 3
    assert report.contaminated_count == 2
    assert report.clean_count == 1
    assert report.exact_13gram_count == 1
    assert report.paraphrase_only_count == 1

    mask = report.split_mask
    assert mask.benchmark_ids == ["bench-exact-1", "bench-fuzzy-2", "bench-clean-3"]
    assert mask.clean_mask == [False, False, True]
    assert mask.contaminated_mask == [True, True, False]
    assert mask.clean_ids == ["bench-clean-3"]
    assert mask.contaminated_ids == ["bench-exact-1", "bench-fuzzy-2"]
    assert mask.exact_contaminated_ids == ["bench-exact-1"]
    assert "bench-fuzzy-2" in mask.paraphrase_contaminated_ids

    clean_docs = mask.filter_clean(benchmark)
    contam_docs = mask.filter_contaminated(benchmark)
    assert [d.doc_id for d in clean_docs] == ["bench-clean-3"]
    assert [d.doc_id for d in contam_docs] == ["bench-exact-1", "bench-fuzzy-2"]


def test_inflation_bounds_item_scores_aggregate_and_score_free() -> None:
    corpus, benchmark = build_demo_dataset()
    scanner = MinHash13GramScanner()
    report = scanner.scan(corpus, benchmark)
    mask = report.split_mask  # 2 contaminated, 1 clean => c = 2/3

    # 1. Item-level scores mode (mapping & sequence).
    bounds_map = compute_inflation_bounds(
        mask,
        item_scores={"bench-exact-1": 1.0, "bench-fuzzy-2": 1.0, "bench-clean-3": 0.4},
    )
    assert bounds_map.observed_score == pytest.approx(0.8, abs=1e-4)
    assert bounds_map.clean_score == pytest.approx(0.4, abs=1e-4)
    assert bounds_map.contaminated_score == pytest.approx(1.0, abs=1e-4)
    assert bounds_map.empirical_inflation == pytest.approx(0.4, abs=1e-4)
    # Manski bounds: clean_sum = 0.4 => true in [0.4/3, (0.4+2)/3] = [0.1333, 0.8]
    assert bounds_map.true_score_lower_bound == pytest.approx(0.1333, abs=1e-3)
    assert bounds_map.true_score_upper_bound == pytest.approx(0.8, abs=1e-3)
    assert bounds_map.inflation_upper_bound == pytest.approx(0.6667, abs=1e-3)

    bounds_seq = compute_inflation_bounds(mask, item_scores=[1.0, 1.0, 0.4])
    assert bounds_seq == bounds_map

    # 2. Aggregate observed_score mode.
    bounds_agg = compute_inflation_bounds(mask, observed_score=0.8)
    # (0.8 - 2/3) / (1/3) = 0.4
    assert bounds_agg.true_score_lower_bound == pytest.approx(0.4, abs=1e-3)
    assert bounds_agg.true_score_upper_bound == pytest.approx(1.0, abs=1e-3)
    assert bounds_agg.max_possible_inflation == pytest.approx(0.4, abs=1e-3)

    # 3. Score-free worst-case mode.
    bounds_free = compute_inflation_bounds(mask)
    assert bounds_free.observed_score is None
    assert bounds_free.inflation_lower_bound == 0.0
    assert bounds_free.max_possible_inflation == pytest.approx(2 / 3, abs=1e-3)


def test_13gram_adversarial_and_edge_cases() -> None:
    # Paraphrase normalization handles hyphenation, apostrophes, stopwords, and synonyms.
    p1 = paraphrase_tokens(
        "Calculate the shortest path between node A and node F with non-negative edge weights!"
    )
    p2 = paraphrase_tokens(
        "Compute minimal path from vertex A to vertex F using nonnegative edge weights."
    )
    assert p1 == p2
    assert paraphrase_normalize("  Non-negative  ") == "nonneg"

    scanner = MinHash13GramScanner()

    # Empty inputs.
    empty = scanner.scan([], [])
    assert empty.contaminated_count == 0
    assert empty.split_mask.clean_mask == []
    assert empty.inflation_bounds.max_possible_inflation == 0.0

    # All-contaminated benchmark (c = 1.0).
    exact_text = (
        "Distributed consensus protocols tolerate crash faults by electing a single "
        "leader per term and replicating log entries across a strict majority quorum."
    )
    all_contam = scanner.scan(
        [Document(doc_id="c1", text=exact_text)],
        [Document(doc_id="b1", text=exact_text)],
        observed_score=0.9,
    )
    assert all_contam.contamination_rate == 1.0
    assert all_contam.split_mask.clean_mask == [False]
    assert all_contam.inflation_bounds.true_score_lower_bound == 0.0
    assert all_contam.inflation_bounds.true_score_upper_bound == 1.0

    # Validation errors on bad configs, LSH signatures, and out-of-range scores.
    with pytest.raises(ValueError):
        Scanner13GramConfig(exact_ngram_size=0)
    with pytest.raises(ValueError):
        MinHashLSHIndex(num_bands=4, rows_per_band=2).add(0, (1, 2, 3))
    with pytest.raises(ValueError):
        compute_inflation_bounds(all_contam.split_mask, item_scores={"b1": 1.5})
    with pytest.raises(ValueError):
        compute_inflation_bounds(all_contam.split_mask, item_scores={})


def test_cli_bench_and_13gram_mode(capsys: pytest.CaptureFixture[str]) -> None:
    rc_bench = main(["--bench"])
    assert rc_bench == 0
    bench_payload = json.loads(capsys.readouterr().out)
    assert bench_payload["status"] == "ok"
    assert bench_payload["benchmark"] == "minhash_13gram_contamination"
    assert bench_payload["detection_precision"] == 1.0
    assert bench_payload["detection_recall"] == 1.0
    assert bench_payload["detection_f1"] == 1.0
    assert bench_payload["elapsed_ms"] < 2000.0
    assert bench_payload["inflation_bounds"]["empirical_inflation"] > 0.0

    rc_13 = main(["--demo", "--mode", "13gram", "--observed-score", "0.85"])
    assert rc_13 == 0
    mode_payload = json.loads(capsys.readouterr().out)
    assert mode_payload["contaminated_count"] == 2
    assert mode_payload["clean_count"] == 1
    assert mode_payload["split_mask"]["clean_ids"] == ["bench-clean-3"]
    assert mode_payload["inflation_bounds"]["observed_score"] == 0.85
