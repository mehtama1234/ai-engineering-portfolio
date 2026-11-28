"""Tests for citation_verifier package."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from citation_verifier import (
    SourceSpan,
    VerificationConfig,
    __version__,
    detect_contradictions,
    extract_citations,
    find_best_exact_span,
    render_html_diff,
    render_report_html,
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


def test_numeric_swap_unit_mismatch_and_clean_pass() -> None:
    source = "Atlas improved latency by 12% while Boreal improved latency by 35%."
    swapped_claim = "Atlas improved latency by 35% while Boreal improved latency by 12%."
    swap_report = detect_contradictions(swapped_claim, source)
    assert swap_report.has_contradiction is True
    assert any(f.kind == "numeric_swap" for f in swap_report.findings)

    unit_report = detect_contradictions(
        "Median latency dropped by 42% after tuning.",
        "Median latency dropped by 42ms after tuning.",
    )
    assert unit_report.has_contradiction is True
    assert any(f.kind == "numeric_mismatch" for f in unit_report.findings)

    range_report = detect_contradictions(
        "Error rate fell from 8% to 2% overnight.",
        "Error rate fell from 2% to 8% overnight.",
    )
    assert range_report.has_contradiction is True
    assert any(f.kind == "numeric_swap" for f in range_report.findings)

    clean_report = detect_contradictions(source, source)
    assert clean_report.has_contradiction is False
    assert clean_report.contradiction_score == 0.0


def test_entity_swap_substitution_and_directional_negation() -> None:
    swap_report = detect_contradictions(
        "Bob owns the billing service and Alice owns the auth service.",
        "Alice owns the billing service and Bob owns the auth service.",
    )
    assert swap_report.has_contradiction is True
    assert any(f.kind == "entity_swap" for f in swap_report.findings)

    sub_report = detect_contradictions(
        "Memcached caches session tokens for 300 seconds.",
        "Redis caches session tokens for 300 seconds.",
    )
    assert sub_report.has_contradiction is True
    assert any(f.kind == "entity_mismatch" for f in sub_report.findings)

    antonym_report = detect_contradictions(
        "Median API latency increased by 15% after the upgrade.",
        "Median API latency decreased by 15% after the upgrade.",
    )
    assert antonym_report.has_contradiction is True
    assert any(f.kind == "negation_conflict" for f in antonym_report.findings)

    clause_neg_report = detect_contradictions(
        "The rollout required downtime, and backups completed in 10 minutes.",
        "The rollout did not require downtime, whereas backups completed in 10 minutes.",
    )
    assert clause_neg_report.has_contradiction is True
    assert any(f.kind == "negation_conflict" for f in clause_neg_report.findings)


def test_xss_safe_html_diff_and_report_rendering() -> None:
    import re

    adversarial_claim = '<script>alert("xss")</script> Atlas grew by 35% <img src=x onerror=alert(1)>'
    adversarial_source = '<b onmouseover="evil()">Atlas</b> grew by 12% & stayed stable.'

    html_out = render_html_diff(adversarial_claim, adversarial_source, include_style=True)
    assert "<script" not in html_out
    assert "<img" not in html_out
    assert "onerror=alert(1)>" not in html_out
    assert 'onmouseover="evil()"' not in html_out
    assert "&lt;" in html_out and "&gt;" in html_out and "&quot;" in html_out
    assert "cv-contradiction" in html_out
    assert "<style>" in html_out

    # Removing only allow-listed markup tags must leave zero raw '<' or '>' characters.
    allowlisted = re.compile(
        r"<style>.*?</style>|</?(?:div|span|ins|del|mark|ul|li|strong|section|h3)(?:\s+[a-z-]+=\"[a-z0-9 _-]+\")*>",
        re.DOTALL,
    )
    stripped = allowlisted.sub("", html_out)
    assert "<" not in stripped and ">" not in stripped

    spans = [SourceSpan(doc_id="d1", span_id="s1", text=adversarial_source)]
    report = verify_answer(f"{adversarial_claim} [s1].", spans)
    full_html = render_report_html(report, spans, include_style=True)
    assert "<script" not in full_html
    assert 'class="cv-report"' in full_html
    stripped_report = allowlisted.sub("", full_html)
    assert "<" not in stripped_report and ">" not in stripped_report


def test_cli_bench_flag_and_receipts(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--bench", "--bench-claims", "60", "--bench-spans", "20"])
    assert exit_code == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "citation-verifier"
    assert receipt["num_claims"] == 60
    assert receipt["num_spans"] == 20
    assert receipt["passed"] is True
    assert receipt["contradictions_detected"] > 0
    assert receipt["contradiction_breakdown"]["numeric_swap"] > 0
    assert receipt["contradiction_breakdown"]["entity_swap"] > 0
    assert receipt["contradiction_breakdown"]["negation_conflict"] > 0
    assert receipt["html_diffs_rendered"] == 60
    assert receipt["elapsed_ms"] < 200.0
