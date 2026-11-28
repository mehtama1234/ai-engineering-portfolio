"""Tests for synth_data_filter."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from synth_data_filter import (
    FilterConfig,
    Sample,
    __version__,
    compute_minhash_signature,
    demo_samples,
    estimate_jaccard,
    extract_ngrams,
    filter_dataset,
    score_complexity,
)
from synth_data_filter.cli import main as cli_main


def test_minhash_determinism_and_similarity_ordering() -> None:
    text_a = (
        "Compute the shortest path in a weighted directed graph using Dijkstra "
        "with a binary min-heap priority queue."
    )
    text_b = (
        "Compute the shortest path in a weighted directed graph using Dijkstra "
        "with a binary min-heap queue and visited set."
    )
    text_c = (
        "Photosynthesis converts solar radiation into chemical energy inside "
        "chloroplasts by fixing carbon dioxide into glucose molecules."
    )

    sig_a1 = compute_minhash_signature(extract_ngrams(text_a, 3), num_hashes=64)
    sig_a2 = compute_minhash_signature(extract_ngrams(text_a, 3), num_hashes=64)
    sig_b = compute_minhash_signature(extract_ngrams(text_b, 3), num_hashes=64)
    sig_c = compute_minhash_signature(extract_ngrams(text_c, 3), num_hashes=64)

    assert sig_a1 == sig_a2
    assert estimate_jaccard(sig_a1, sig_b) > 0.6
    assert estimate_jaccard(sig_a1, sig_c) < 0.15


def test_multistage_pipeline_catches_all_failure_modes() -> None:
    report = filter_dataset(demo_samples())

    assert __version__ == "0.1.0"
    assert report.total_input == 8
    assert report.total_kept == 4
    assert report.total_rejected == 4
    assert report.stage_counts == {
        "quality": 1,
        "exact_dedup": 1,
        "near_dedup": 1,
        "complexity": 1,
        "diversity": 0,
    }

    rejected_by_id = {item.sample_id: item for item in report.rejected}
    assert rejected_by_id["syn-002"].stage == "exact_dedup"
    assert rejected_by_id["syn-002"].duplicate_of == "syn-001"
    assert rejected_by_id["syn-003"].stage == "near_dedup"
    assert rejected_by_id["syn-003"].duplicate_of == "syn-001"
    assert rejected_by_id["syn-006"].stage == "quality"
    assert rejected_by_id["syn-007"].stage == "complexity"


def test_complexity_scorer_penalizes_repetitive_loops() -> None:
    rich = score_complexity(
        "Derive the closed-form solution for a linear recurrence relation T(n) = 2T(n-1) + 3 "
        "with base case T(0) = 1. Unrolling k steps gives 2^k + 3*(2^k - 1) = 4*2^k - 3."
    )
    loop = score_complexity(
        "The model output is valid and clear. " * 6
    )

    assert rich.score > 0.55
    assert rich.repetition_ratio < 0.05
    assert loop.repetition_ratio > 0.65
    assert loop.score < rich.score


def test_diversity_budget_and_domain_cap() -> None:
    samples = [
        Sample(
            sample_id="c1",
            domain="code",
            text=(
                "Implement an LRU cache using a doubly linked list and hash map "
                "so both get(key) and put(key, value) run in O(1) time."
            ),
        ),
        Sample(
            sample_id="c2",
            domain="code",
            text=(
                "Build a topological sort for a directed acyclic graph using Kahn's "
                "algorithm with an in-degree table and FIFO queue."
            ),
        ),
        Sample(
            sample_id="m1",
            domain="math",
            text=(
                "Show that every finite integral domain is a field by proving left "
                "multiplication by any nonzero element is injective and therefore surjective."
            ),
        ),
        Sample(
            sample_id="s1",
            domain="science",
            text=(
                "Describe how CRISPR-Cas9 uses a guide RNA spacer sequence to locate "
                "a target DNA locus adjacent to a protospacer adjacent motif."
            ),
        ),
    ]
    config = FilterConfig(diversity_budget=3, max_domain_share=0.4)
    report = filter_dataset(samples, config=config)

    assert report.total_kept == 3
    assert report.stage_counts["diversity"] == 1
    assert report.domain_distribution["code"] == 1
    assert report.domain_distribution["math"] == 1
    assert report.domain_distribution["science"] == 1


def test_config_validation_errors() -> None:
    with pytest.raises(ValueError, match="divisible"):
        FilterConfig(num_hashes=64, num_bands=10)
    with pytest.raises(ValueError, match="jaccard_threshold"):
        FilterConfig(jaccard_threshold=0.0)
    with pytest.raises(ValueError, match="sample_id"):
        Sample(sample_id="   ", text="Valid text content here.")


def test_cli_demo_and_jsonl_input(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli_main(["--demo", "--diversity-budget", "3"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["total_input"] == 8
    assert payload["total_kept"] == 3
    assert payload["stage_counts"]["diversity"] == 1

    jsonl_path = tmp_path / "synthetic.jsonl"
    jsonl_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "sample_id": "a1",
                        "domain": "math",
                        "text": (
                            "Evaluate the definite integral of x^2 * exp(-x) from 0 to infinity "
                            "using integration by parts twice to obtain Gamma(3) = 2."
                        ),
                    }
                ),
                json.dumps(
                    {
                        "sample_id": "a2",
                        "domain": "math",
                        "text": "Short",
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    exit_code = cli_main(["--input", str(jsonl_path)])
    assert exit_code == 0
    file_payload = json.loads(capsys.readouterr().out)
    assert file_payload["total_input"] == 2
    assert file_payload["total_kept"] == 1
    assert file_payload["stage_counts"]["quality"] == 1
