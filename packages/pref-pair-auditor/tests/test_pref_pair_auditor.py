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
