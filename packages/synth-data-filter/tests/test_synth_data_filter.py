"""Tests for synth_data_filter."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from synth_data_filter import (
    DifficultyBinSpec,
    FilterConfig,
    Sample,
    __version__,
    balance_difficulty_bins,
    cluster_near_duplicates,
    compute_minhash_signature,
    compute_self_bleu,
    compute_self_bleu_curve,
    demo_samples,
    estimate_jaccard,
    extract_ngrams,
    filter_dataset,
    score_complexity,
    sentence_bleu,
)
from synth_data_filter.cli import main as cli_main
from synth_data_filter.core import tokenize_words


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


def test_lsh_near_duplicate_clustering_and_edge_cases() -> None:
    samples = [
        Sample(
            sample_id="dup-a",
            domain="code",
            text=(
                "Write a Python function to merge overlapping intervals. "
                "Sort intervals by start time, iterate once in O(n log n), "
                "and extend the tail end whenever current.start <= merged[-1].end."
            ),
        ),
        Sample(
            sample_id="dup-b",
            domain="code",
            text=(
                "Write a Python function to merge overlapping intervals. "
                "Sort intervals by start time, iterate once in O(n log n), "
                "and extend the tail end whenever current.start <= merged[-1].end. "
                "Return the merged list of pairs."
            ),
        ),
        Sample(
            sample_id="dup-c",
            domain="code",
            text=(
                "Write a Python function to merge overlapping intervals. "
                "Sort intervals by start time, iterate once in O(n log n), "
                "and extend the tail end whenever current.start <= merged[-1].end. "
                "Return the merged list of pairs and assert len(merged) >= 1."
            ),
        ),
        Sample(
            sample_id="uniq-math",
            domain="math",
            text=(
                "Prove that the sum of the first n odd integers equals n^2 "
                "by mathematical induction with base case n=1."
            ),
        ),
        Sample(
            sample_id="uniq-sci",
            domain="science",
            text=(
                "Photosynthesis converts solar photons into chemical bonds "
                "inside chloroplasts by fixing carbon dioxide into glucose."
            ),
        ),
    ]

    report = cluster_near_duplicates(samples, jaccard_threshold=0.65)
    assert report.total_samples == 5
    assert report.num_clusters == 3
    assert report.num_duplicate_clusters == 1
    assert report.dedup_reduction_ratio == 0.4
    assert report.pruning_ratio > 0.0

    # Largest cluster groups all three interval-merging variants together
    largest = report.clusters[0]
    assert largest.size == 3
    assert set(largest.member_ids) == {"dup-a", "dup-b", "dup-c"}
    assert largest.mean_intra_jaccard >= 0.65
    # Representative must be the highest-complexity member
    scores = {s.sample_id: score_complexity(s.text).score for s in samples}
    best_dup_score = max(scores[mid] for mid in largest.member_ids)
    assert scores[largest.representative_id] == best_dup_score

    # JSON serialization round-trip
    assert json.loads(json.dumps(report.to_dict()))["num_clusters"] == 3

    # Edge & adversarial cases
    empty_report = cluster_near_duplicates([])
    assert empty_report.total_samples == 0
    assert empty_report.num_clusters == 0

    with pytest.raises(ValueError, match="Duplicate sample_id"):
        cluster_near_duplicates([samples[0], samples[0]])
    with pytest.raises(ValueError, match="divisible"):
        cluster_near_duplicates(samples, num_hashes=64, num_bands=10)


def test_self_bleu_exactness_and_diversity_curve() -> None:
    cloned = [
        "Compute the shortest path in a weighted directed graph using Dijkstra.",
        "Compute the shortest path in a weighted directed graph using Dijkstra.",
        "Compute the shortest path in a weighted directed graph using Dijkstra.",
    ]
    diverse = [
        "Binary heaps support O(log n) insertion and extraction of minimum elements.",
        "Chloroplasts harvest sunlight to synthesize carbohydrates from carbon dioxide.",
        "Every compact subset of a Hausdorff topological space is necessarily closed.",
        "Warehouse dispatch schedules balance truck capacity against delivery deadlines.",
    ]

    assert compute_self_bleu(cloned, max_n=4) > 0.99
    assert compute_self_bleu(diverse, max_n=4) < 0.10

    # Verify fast O(N * L log N) Self-BLEU matches brute-force sentence_bleu average
    mixed = cloned[:2] + diverse[:2]
    fast_sb = compute_self_bleu(mixed, max_n=4)
    toks = [tokenize_words(t) for t in mixed]
    brute_scores = [
        sentence_bleu(toks[i], [toks[j] for j in range(len(toks)) if j != i], max_n=4)
        for i in range(len(toks))
    ]
    brute_sb = round(sum(brute_scores) / len(brute_scores), 4)
    assert fast_sb == pytest.approx(brute_sb, abs=1e-4)

    # Progressive diversity curve
    samples = [Sample(sample_id=f"d-{i}", domain="general", text=t) for i, t in enumerate(diverse)]
    curve = compute_self_bleu_curve(samples, checkpoints=[2, 4], max_n=4)
    assert [p.subset_size for p in curve.points] == [2, 4]
    assert curve.final_self_bleu == curve.points[-1].self_bleu
    assert curve.diversity_index == pytest.approx(1.0 - curve.final_self_bleu, abs=1e-4)
    assert json.loads(json.dumps(curve.to_dict()))["max_n"] == 4

    # Edge cases
    assert compute_self_bleu(["only one document"]) == 0.0
    empty_curve = compute_self_bleu_curve([])
    assert empty_curve.points == []
    with pytest.raises(ValueError, match="checkpoints"):
        compute_self_bleu_curve(samples, checkpoints=[0, 99])


def test_stratified_difficulty_bin_balancer_and_shortfall_redistribution() -> None:
    # Build 12 samples with controlled scores via metadata: 4 easy, 4 medium, 4 hard
    scores_map: dict[str, float] = {}
    samples: list[Sample] = []
    domains = ("code", "math", "science", "reasoning")
    for idx, score in enumerate(
        [0.20, 0.25, 0.30, 0.40, 0.50, 0.55, 0.60, 0.65, 0.75, 0.80, 0.88, 0.95]
    ):
        sid = f"s-{idx:02d}"
        scores_map[sid] = score
        samples.append(
            Sample(
                sample_id=sid,
                domain=domains[idx % len(domains)],
                text=f"Sample {sid} payload for stratified difficulty balancing.",
            )
        )

    bins = (
        DifficultyBinSpec("easy", 0.0, 0.45, 0.25),
        DifficultyBinSpec("medium", 0.45, 0.70, 0.50),
        DifficultyBinSpec("hard", 0.70, 1.0, 0.25),
    )
    report = balance_difficulty_bins(
        samples,
        budget=8,
        bins=bins,
        score_fn=lambda s: scores_map[s.sample_id],
    )
    assert report.total_selected == 8
    assert report.balance_l1_error == 0.0
    by_name = {b.bin_name: b for b in report.bins}
    assert by_name["easy"].selected == 2
    assert by_name["medium"].selected == 4
    assert by_name["hard"].selected == 2

    # Starve the hard bin (only 1 hard sample available for a quota of 3)
    starved_samples = [s for s in samples if scores_map[s.sample_id] < 0.70] + [samples[-1]]
    redist = balance_difficulty_bins(
        starved_samples,
        budget=8,
        bins=bins,
        score_fn=lambda s: scores_map[s.sample_id],
        allow_redistribution=True,
    )
    assert redist.total_selected == 8
    redist_by_name = {b.bin_name: b for b in redist.bins}
    assert redist_by_name["hard"].selected == 1
    assert redist_by_name["hard"].shortfall == 1

    no_redist = balance_difficulty_bins(
        starved_samples,
        budget=8,
        bins=bins,
        score_fn=lambda s: scores_map[s.sample_id],
        allow_redistribution=False,
    )
    assert no_redist.total_selected == 7

    # Adversarial / validation cases
    assert balance_difficulty_bins([], budget=5).total_selected == 0
    with pytest.raises(ValueError, match="budget"):
        balance_difficulty_bins(samples, budget=0)
    with pytest.raises(ValueError, match="unique"):
        balance_difficulty_bins(
            samples,
            budget=4,
            bins=[
                DifficultyBinSpec("dup", 0.0, 0.5, 0.5),
                DifficultyBinSpec("dup", 0.5, 1.0, 0.5),
            ],
        )


def test_cli_bench_emits_deterministic_fast_json_receipt(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code_1 = cli_main(["--bench"])
    assert exit_code_1 == 0
    receipt_1 = json.loads(capsys.readouterr().out)

    exit_code_2 = cli_main(["--bench"])
    assert exit_code_2 == 0
    receipt_2 = json.loads(capsys.readouterr().out)

    assert receipt_1["benchmark"] == "synth-data-filter"
    assert receipt_1["receipts"] == receipt_2["receipts"]
    assert receipt_1["receipts"]["clusters_found"] > 0
    assert receipt_1["receipts"]["duplicate_clusters"] > 0
    assert receipt_1["receipts"]["lsh_pruning_ratio"] > 0.5
    assert receipt_1["receipts"]["stratified_selected"] == receipt_1["budget"]
    assert receipt_1["timings_ms"]["total_ms"] < 500.0
    assert receipt_1["throughput_samples_per_sec"] > 0.0

