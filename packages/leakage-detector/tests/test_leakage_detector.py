"""Tests for leakage_detector."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from leakage_detector import (
    ContaminationScanner,
    Document,
    ScanConfig,
    __version__,
    build_demo_dataset,
    longest_common_token_span,
    minhash_signature,
    normalize_text,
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
