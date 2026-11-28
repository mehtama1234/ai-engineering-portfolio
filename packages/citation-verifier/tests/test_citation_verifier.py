"""Tests for citation_verifier package."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from citation_verifier import (
    SourceSpan,
    VerificationConfig,
    __version__,
    extract_citations,
    find_best_exact_span,
    split_claim_sentences,
    verify_answer,
)
from citation_verifier.cli import main


def test_supported_exact_claims_pass() -> None:
    spans = [
        SourceSpan(
            doc_id="doc-a",
            span_id="s1",
            text="The batch indexer processes 12,500 documents per minute on a single CPU core.",
        ),
        SourceSpan(
            doc_id="doc-b",
            span_id="s2",
            text="Checkpoints are written to disk every 30 seconds to bound recovery time.",
        ),
    ]
    answer = (
        "The batch indexer processes 12,500 documents per minute on a single CPU core [s1]. "
        "Checkpoints are written to disk every 30 seconds [s2]."
    )

    report = verify_answer(answer, spans)
    assert __version__ == "0.1.0"
    assert report.passed is True
    assert report.total_claims == 2
    assert report.supported_count == 2
    assert report.grounded_ratio == 1.0
    assert report.claims[0].best_match is not None
    assert "12,500" in report.claims[0].best_match.matched_quote


def test_numeric_hallucination_and_negation_conflict_detected() -> None:
    spans = [
        SourceSpan(
            doc_id="perf",
            span_id="s1",
            text="Memory usage dropped by 18% after switching to compact integer arrays.",
        ),
        SourceSpan(
            doc_id="ops",
            span_id="s2",
            text="The schema migration did not lock the primary orders table.",
        ),
    ]
    answer = (
        "Memory usage dropped by 45% after switching to compact integer arrays [s1]. "
        "The schema migration locked the primary orders table [s2]."
    )

    report = verify_answer(answer, spans)
    assert report.passed is False
    assert report.claims[0].status == "unsupported"
    assert report.claims[0].best_match is not None
    assert report.claims[0].best_match.numeric_match is False
    assert "45%" in report.claims[0].best_match.missing_numbers

    assert report.claims[1].status == "contradicted"
    assert report.claims[1].best_match is not None
    assert report.claims[1].best_match.negation_conflict is True


def test_missing_and_invalid_citations_and_allow_uncited_mode() -> None:
    spans = [
        SourceSpan(
            doc_id="guide",
            span_id="s1",
            text="Retry backoff starts at 200ms and doubles on each failed attempt.",
        )
    ]
    answer = (
        "Retry backoff starts at 200ms and doubles on each failed attempt. "
        "Maximum queue depth is capped at 500 items [s99]."
    )

    strict_report = verify_answer(answer, spans)
    assert strict_report.passed is False
    assert strict_report.missing_citation_count == 1
    assert strict_report.invalid_citation_count == 1
    assert strict_report.claims[0].status == "missing_citation"
    assert strict_report.claims[1].status == "invalid_citation"

    relaxed_report = verify_answer(
        "Retry backoff starts at 200ms and doubles on each failed attempt.",
        spans,
        config=VerificationConfig(require_explicit_citation=False),
    )
    assert relaxed_report.passed is True
    assert relaxed_report.supported_count == 1


def test_sentence_splitter_handles_abbreviations_and_decimals() -> None:
    text = (
        "Dr. Lin reported a 3.5x speedup in v2.1 benchmarks [doc1]. "
        "Latency stayed below 12.4ms across all regions [doc1, doc2]."
    )
    claims = split_claim_sentences(text)
    assert len(claims) == 2
    assert claims[0].citations == ("doc1",)
    assert claims[1].citations == ("doc1", "doc2")
    clean, cits = extract_citations("Throughput rose 15% [s1; s2].")
    assert clean == "Throughput rose 15%."
    assert cits == ("s1", "s2")


def test_validation_errors_on_bad_inputs() -> None:
    with pytest.raises(ValueError):
        SourceSpan(doc_id="", span_id="s1", text="valid")
    with pytest.raises(ValueError):
        SourceSpan(doc_id="d1", span_id="s1", text="   ")
    with pytest.raises(ValueError):
        verify_answer("Claim [s1].", [])
    with pytest.raises(ValueError):
        verify_answer(
            "Claim [s1].",
            [
                SourceSpan(doc_id="d1", span_id="s1", text="First span."),
                SourceSpan(doc_id="d1", span_id="s1", text="Duplicate id."),
            ],
        )
    match = find_best_exact_span(
        "completely unrelated words",
        SourceSpan(doc_id="d1", span_id="s1", text="Database backups run nightly."),
    )
    assert match.token_coverage == 0.0
    assert match.matched_quote == ""


def test_cli_demo_and_input_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--demo"])
    assert exit_code == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert demo_out["total_claims"] == 3
    assert demo_out["supported_count"] == 1
    assert demo_out["contradicted_count"] == 1
    assert demo_out["missing_citation_count"] == 1
    assert demo_out["passed"] is False

    payload_path = tmp_path / "sample.json"
    payload_path.write_text(
        json.dumps(
            {
                "answer": "Cache entries expire after 60 seconds [s1].",
                "spans": [
                    {
                        "doc_id": "cache-spec",
                        "span_id": "s1",
                        "text": "By default, cache entries expire after 60 seconds.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    exit_code = main(["--input", str(payload_path)])
    assert exit_code == 0
    file_out = json.loads(capsys.readouterr().out)
    assert file_out["passed"] is True
    assert file_out["supported_count"] == 1
