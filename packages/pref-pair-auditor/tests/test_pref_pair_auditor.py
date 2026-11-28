"""Unit and CLI tests for pref-pair-auditor."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pref_pair_auditor import (
    AuditConfig,
    PreferencePair,
    __version__,
    audit_preference_pairs,
    build_demo_dataset,
    load_pairs_from_jsonl,
)
from pref_pair_auditor.cli import main


def test_length_bias_detection_and_significance() -> None:
    pairs = [
        PreferencePair(
            pair_id=f"lb_{i}",
            prompt=f"Question {i}",
            chosen="This is a noticeably longer and much more detailed response than the alternative.",
            rejected="Short answer.",
            source="synthetic",
            annotator_id="judge_a",
        )
        for i in range(12)
    ]
    report = audit_preference_pairs(pairs)
    assert report.total_pairs == 12
    assert report.valid_non_tie_pairs == 12
    assert report.length_bias.longer_chosen_count == 12
    assert report.length_bias.longer_chosen_rate == 1.0
    assert report.length_bias.p_value < 0.01
    assert report.length_bias.flagged is True
    assert report.passed is False
    assert report.by_source["synthetic"].length_bias_flagged is True


def test_ties_explicit_identical_and_empty_responses() -> None:
    pairs = [
        PreferencePair(
            pair_id="t1",
            prompt="P1",
            chosen="Option A",
            rejected="Option B",
            is_tie=True,
        ),
        PreferencePair(
            pair_id="t2",
            prompt="P2",
            chosen="Same   text",
            rejected="Same text",
        ),
        PreferencePair(
            pair_id="t3",
            prompt="P3",
            chosen="Valid text",
            rejected="   ",
        ),
        PreferencePair(
            pair_id="v1",
            prompt="P4",
            chosen="Good answer here",
            rejected="Bad answer",
        ),
    ]
    report = audit_preference_pairs(pairs, config=AuditConfig(max_tie_rate=0.20))
    assert report.valid_non_tie_pairs == 1
    assert report.ties.total_ties == 3
    assert report.ties.explicit_tie_count == 1
    assert report.ties.identical_text_tie_count == 1
    assert report.ties.empty_response_count == 1
    assert report.ties.tie_rate == 0.75
    assert report.ties.flagged is True
    assert report.ties.tie_pair_ids == ["t1", "t2", "t3"]


def test_label_flips_self_flips_and_krippendorff_alpha() -> None:
    pairs = [
        # Item 1: unanimous agreement across 2 annotators
        PreferencePair(
            pair_id="a1",
            prompt="Explain DNS.",
            chosen="Maps domain names to IP addresses.",
            rejected="Encrypts web traffic.",
            source="human",
            annotator_id="u1",
        ),
        PreferencePair(
            pair_id="a2",
            prompt="Explain DNS.",
            chosen="Maps domain names to IP addresses.",
            rejected="Encrypts web traffic.",
            source="synthetic",
            annotator_id="judge_1",
        ),
        # Item 2: cross-source flip AND self-flip by u1
        PreferencePair(
            pair_id="b1",
            prompt="Explain TLS.",
            chosen="Secures transport with encryption.",
            rejected="Routes packets across networks.",
            source="human",
            annotator_id="u1",
        ),
        PreferencePair(
            pair_id="b2",
            prompt="Explain TLS.",
            chosen="Routes packets across networks.",
            rejected="Secures transport with encryption.",
            source="synthetic",
            annotator_id="u1",
        ),
    ]
    report = audit_preference_pairs(pairs)
    assert report.label_flips.canonical_groups == 2
    assert report.label_flips.total_flipped_groups == 1
    assert report.label_flips.cross_source_flip_groups == 1
    assert report.label_flips.self_flip_groups == 1
    assert report.label_flips.flip_groups[0].self_flip_annotators == ["u1"]
    assert report.agreement.multi_annotated_items == 2
    assert report.agreement.raw_agreement_rate == 0.5
    assert report.agreement.krippendorff_alpha is not None
    assert report.agreement.human_vs_synthetic_items == 2
    assert report.agreement.human_vs_synthetic_agreement == 0.5
    u1_stats = next(a for a in report.agreement.annotators if a.annotator_id == "u1")
    assert u1_stats.self_flip_count == 1


def test_validation_and_duplicate_id_errors() -> None:
    with pytest.raises(ValueError, match="pair_id"):
        PreferencePair(pair_id="", prompt="Q", chosen="A", rejected="B")

    with pytest.raises(ValueError, match="prompt"):
        PreferencePair(pair_id="x1", prompt="   ", chosen="A", rejected="B")

    with pytest.raises(ValueError, match="Duplicate pair_id"):
        audit_preference_pairs(
            [
                PreferencePair(pair_id="dup", prompt="Q1", chosen="A", rejected="B"),
                PreferencePair(pair_id="dup", prompt="Q2", chosen="C", rejected="D"),
            ]
        )

    with pytest.raises(ValueError, match="length_bias_threshold"):
        AuditConfig(length_bias_threshold=0.9)


def test_cli_demo_and_jsonl_input(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert __version__ == "0.1.0"

    exit_code = main(["--demo"])
    assert exit_code == 0
    demo_payload = json.loads(capsys.readouterr().out)
    assert demo_payload["total_pairs"] == len(build_demo_dataset())
    assert "length_bias" in demo_payload
    assert "label_flips" in demo_payload
    assert "agreement" in demo_payload
    assert set(demo_payload["by_source"].keys()) == {"human", "synthetic"}

    # Write a clean JSONL file with balanced lengths and unanimous agreement
    clean_records = [
        {
            "pair_id": "c1",
            "prompt": "P1",
            "chosen": "Concise right answer.",
            "rejected": "A slightly longer wrong answer here.",
            "source": "human",
            "annotator_id": "a1",
        },
        {
            "pair_id": "c2",
            "prompt": "P1",
            "chosen": "Concise right answer.",
            "rejected": "A slightly longer wrong answer here.",
            "source": "synthetic",
            "annotator_id": "s1",
        },
        {
            "pair_id": "c3",
            "prompt": "P2",
            "chosen": "A slightly longer right answer here.",
            "rejected": "Short wrong answer.",
            "source": "human",
            "annotator_id": "a1",
        },
    ]
    jsonl_path = tmp_path / "pairs.jsonl"
    jsonl_path.write_text(
        "\n".join(json.dumps(r) for r in clean_records) + "\n",
        encoding="utf-8",
    )

    loaded = load_pairs_from_jsonl(jsonl_path)
    assert len(loaded) == 3

    exit_code_clean = main(["--input", str(jsonl_path), "--fail-on-warnings"])
    assert exit_code_clean == 0
    clean_payload = json.loads(capsys.readouterr().out)
    assert clean_payload["passed"] is True
    assert clean_payload["warnings"] == []


def test_bradley_terry_transitivity_cycles_and_transitive_order() -> None:
    from pref_pair_auditor import detect_transitivity_violations

    # Prompt 1: strict Condorcet 3-cycle A > B > C > A
    cyclic_pairs = [
        PreferencePair(pair_id="c1", prompt="P_cycle", chosen="Resp A", rejected="Resp B"),
        PreferencePair(pair_id="c2", prompt="P_cycle", chosen="Resp B", rejected="Resp C"),
        PreferencePair(pair_id="c3", prompt="P_cycle", chosen="Resp C", rejected="Resp A"),
        # Prompt 2: strictly transitive X > Y > Z and X > Z
        PreferencePair(pair_id="t1", prompt="P_trans", chosen="Resp X", rejected="Resp Y"),
        PreferencePair(pair_id="t2", prompt="P_trans", chosen="Resp Y", rejected="Resp Z"),
        PreferencePair(pair_id="t3", prompt="P_trans", chosen="Resp X", rejected="Resp Z"),
        # Prompt 3: tied majority edge (1 win each way) should not create a cycle
        PreferencePair(pair_id="m1", prompt="P_tie_edge", chosen="M1", rejected="M2"),
        PreferencePair(pair_id="m2", prompt="P_tie_edge", chosen="M2", rejected="M1"),
        PreferencePair(pair_id="m3", prompt="P_tie_edge", chosen="M2", rejected="M3"),
        PreferencePair(pair_id="m4", prompt="P_tie_edge", chosen="M3", rejected="M1"),
    ]

    report = detect_transitivity_violations(cyclic_pairs)
    assert report.prompts_evaluated == 2
    assert report.total_triads == 2
    assert report.cycle_count == 1
    assert report.violation_rate == 0.5
    assert report.flagged is True
    assert report.cycles[0].cycle == ("Resp A", "Resp B", "Resp C")
    assert report.cycles[0].min_edge_margin == 1
    assert report.cycles[0].bt_inconsistency > 0.0

    # Transitive prompt should have strictly ordered Bradley-Terry scores
    scores_t = report.bt_scores_by_prompt["P_trans"]
    assert scores_t["Resp X"] > scores_t["Resp Y"] > scores_t["Resp Z"]

    with pytest.raises(ValueError, match="max_violation_rate"):
        detect_transitivity_violations(cyclic_pairs, max_violation_rate=1.5)


def test_inter_annotator_confusion_matrix_and_cohen_kappa() -> None:
    from pref_pair_auditor import compute_annotator_confusion_matrix

    # a1 and a2 agree on 3/3 shared items (kappa = 1.0)
    # a1 and a3 disagree on 3/3 shared items (agreement = 0.0, kappa < 0)
    # a4 has no shared items with anyone
    pairs = [
        # Item 1 (a1=+1, a2=+1, a3=-1)
        PreferencePair(pair_id="p1", prompt="Q1", chosen="Alpha", rejected="Beta", annotator_id="a1"),
        PreferencePair(pair_id="p2", prompt="Q1", chosen="Alpha", rejected="Beta", annotator_id="a2"),
        PreferencePair(pair_id="p3", prompt="Q1", chosen="Beta", rejected="Alpha", annotator_id="a3"),
        # Item 2 (a1=-1, a2=-1, a3=+1)
        PreferencePair(pair_id="p4", prompt="Q2", chosen="Beta", rejected="Alpha", annotator_id="a1"),
        PreferencePair(pair_id="p5", prompt="Q2", chosen="Beta", rejected="Alpha", annotator_id="a2"),
        PreferencePair(pair_id="p6", prompt="Q2", chosen="Alpha", rejected="Beta", annotator_id="a3"),
        # Item 3 (a1=+1, a2=+1, a3=-1)
        PreferencePair(pair_id="p7", prompt="Q3", chosen="Alpha", rejected="Beta", annotator_id="a1"),
        PreferencePair(pair_id="p8", prompt="Q3", chosen="Alpha", rejected="Beta", annotator_id="a2"),
        PreferencePair(pair_id="p9", prompt="Q3", chosen="Beta", rejected="Alpha", annotator_id="a3"),
        # Disjoint annotator a4
        PreferencePair(pair_id="p10", prompt="Q4", chosen="One", rejected="Two", annotator_id="a4"),
    ]

    cm = compute_annotator_confusion_matrix(pairs)
    assert cm.annotator_ids == ["a1", "a2", "a3", "a4"]
    assert cm.agreement_matrix["a1"]["a2"] == 1.0
    assert cm.cohen_kappa_matrix["a1"]["a2"] == 1.0
    assert cm.agreement_matrix["a1"]["a3"] == 0.0
    assert cm.cohen_kappa_matrix["a1"]["a3"] is not None
    assert cm.cohen_kappa_matrix["a1"]["a3"] < 0.0
    assert cm.agreement_matrix["a1"]["a4"] is None
    assert cm.shared_counts["a1"]["a4"] == 0
    assert cm.most_disagreeing_pair == ("a1", "a3")

    cell_a1_a3 = next(c for c in cm.pairwise_cells if (c.annotator_a, c.annotator_b) == ("a1", "a3"))
    assert cell_a1_a3.shared_items == 3
    assert cell_a1_a3.both_first == 0
    assert cell_a1_a3.both_second == 0
    assert cell_a1_a3.a_first_b_second == 2
    assert cell_a1_a3.a_second_b_first == 1


def test_debiased_subset_sampler_balances_length_and_cleans_noise() -> None:
    from pref_pair_auditor import sample_debiased_subset

    pairs: list[PreferencePair] = []
    # 16 longer-chosen pairs
    for i in range(16):
        pairs.append(
            PreferencePair(
                pair_id=f"long_{i:02d}",
                prompt=f"Prompt L{i}",
                chosen="This is a much longer chosen answer with many extra words for length bias.",
                rejected="Short answer.",
                source="synthetic",
            )
        )
    # 4 shorter-chosen pairs
    for i in range(4):
        pairs.append(
            PreferencePair(
                pair_id=f"short_{i:02d}",
                prompt=f"Prompt S{i}",
                chosen="Concise answer.",
                rejected="This is a verbose rejected answer that contains many unnecessary filler words.",
                source="human",
            )
        )
    # Add a tie, a duplicate, and a contradictory flip group
    pairs.extend(
        [
            PreferencePair(pair_id="tie_1", prompt="Tie P", chosen="A", rejected="B", is_tie=True),
            PreferencePair(
                pair_id="dup_1",
                prompt="Prompt S0",
                chosen="Concise answer.",
                rejected="This is a verbose rejected answer that contains many unnecessary filler words.",
                source="synthetic",
            ),
            PreferencePair(pair_id="flip_1", prompt="Flip P", chosen="Longer option here", rejected="Short"),
            PreferencePair(pair_id="flip_2", prompt="Flip P", chosen="Short", rejected="Longer option here"),
        ]
    )

    result = sample_debiased_subset(pairs, target_longer_rate=0.5, seed=7)
    assert result.dropped_ties == 1
    assert result.dropped_flips == 2
    assert result.dropped_duplicates == 1
    assert result.selected_count == 8  # 4 longer + 4 shorter
    assert result.before_longer_chosen_rate > 0.7
    assert result.after_longer_chosen_rate == 0.5
    assert result.after_p_value == 1.0

    # Deterministic across repeated calls with same seed
    result_repeat = sample_debiased_subset(pairs, target_longer_rate=0.5, seed=7)
    assert [p.pair_id for p in result.selected_pairs] == [p.pair_id for p in result_repeat.selected_pairs]

    # Adversarial: all-longer dataset cannot balance to 0.5, returns 0 decisive pairs
    all_longer = pairs[:5]
    empty_balanced = sample_debiased_subset(all_longer, target_longer_rate=0.5)
    assert empty_balanced.selected_count == 0

    with pytest.raises(ValueError, match="target_longer_rate"):
        sample_debiased_subset(pairs, target_longer_rate=1.0)


def test_cli_bench_fast_deterministic_receipts(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--bench", "--bench-pairs", "1000"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["benchmark"] == "pref_pair_auditor_stress"
    assert payload["num_pairs"] == 1000
    assert payload["timings_ms"]["total"] <= 200.0
    assert payload["throughput_pairs_per_sec"] > 0.0
    assert payload["receipts"]["cycles_detected"] == 5
    assert payload["receipts"]["annotators"] == 5
    assert payload["receipts"]["after_longer_chosen_rate"] == 0.5

