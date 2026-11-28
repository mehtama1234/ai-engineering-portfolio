"""Tests for context_budgeter core engine and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from context_budgeter import (
    BudgetConfig,
    BudgetError,
    BudgetOverflowError,
    CalibratedTokenEstimator,
    CalibrationSample,
    ContextItem,
    PriorityQueueBudgeter,
    SectionQuota,
    allocate_budget,
    estimate_tokens,
    pack_with_eviction,
    truncate_to_tokens,
)
from context_budgeter.cli import main


def test_estimate_and_truncate_tokens() -> None:
    text = "Service p99 latency rose from 42ms to 188ms after connection pool resize."
    total = estimate_tokens(text)
    assert total > 10

    trimmed = truncate_to_tokens(text, 8)
    assert trimmed.endswith("...")
    assert estimate_tokens(trimmed) <= 8
    assert truncate_to_tokens(text, 0) == ""


def test_allocation_respects_window_quotas_and_deduplication() -> None:
    config = BudgetConfig(
        window_limit=160,
        reserve_output=40,
        framing_overhead=0,
        per_item_overhead=4,
        quotas={
            "system": SectionQuota(min_tokens=10, max_tokens=40),
            "retrieval": SectionQuota(min_tokens=16, max_tokens=50, max_items=2),
            "history": SectionQuota(min_tokens=16, max_tokens=40),
        },
    )
    items = [
        ContextItem("sys-1", "system", "Follow safety rules.", tokens=10, priority=10.0, required=True),
        ContextItem("ret-1", "retrieval", "Exact same chunk.", tokens=12, priority=8.0),
        ContextItem("ret-1-dup", "retrieval", "  exact   same chunk. ", tokens=12, priority=3.0),
        ContextItem("ret-2", "retrieval", "Second high-value chunk.", tokens=14, priority=7.0),
        ContextItem("ret-3", "retrieval", "Third chunk over max_items.", tokens=10, priority=2.0),
        ContextItem("hist-1", "history", "Older turn", tokens=10, priority=1.0, recency=1.0),
        ContextItem("hist-2", "history", "Recent turn", tokens=10, priority=1.0, recency=2.0),
        ContextItem("hist-3", "history", "Latest turn", tokens=10, priority=1.0, recency=3.0),
    ]

    report = allocate_budget(items, config)
    assert report.used_tokens <= report.available_budget
    assert report.section_usage["system"] <= 40
    assert report.section_usage["retrieval"] <= 50
    assert report.section_usage["history"] <= 40

    packed_ids = [p.item_id for p in report.packed]
    assert "sys-1" in packed_ids
    assert "ret-1" in packed_ids
    assert "ret-1-dup" not in packed_ids
    assert "ret-3" not in packed_ids

    # History picks most recent turns first, then outputs them chronologically.
    packed_history = [p.item_id for p in report.packed if p.section == "history"]
    assert packed_history == ["hist-2", "hist-3"]

    dropped_reasons = {d.item_id: d.reason for d in report.dropped}
    assert dropped_reasons["ret-1-dup"] == "duplicate"
    assert dropped_reasons["ret-3"] == "section_item_limit"


def test_required_overflow_strict_and_non_strict() -> None:
    config_strict = BudgetConfig(window_limit=30, reserve_output=10, per_item_overhead=4, strict_required=True)
    items = [
        ContextItem("sys-big", "system", "Too large for window", tokens=25, required=True),
    ]
    with pytest.raises(BudgetOverflowError):
        allocate_budget(items, config_strict)

    config_soft = BudgetConfig(window_limit=30, reserve_output=10, per_item_overhead=4, strict_required=False)
    report = allocate_budget(items, config_soft)
    assert report.packed == []
    assert report.dropped[0].reason == "required_overflow"
    assert report.warnings


def test_truncatable_item_fits_remaining_budget() -> None:
    config = BudgetConfig(window_limit=60, reserve_output=20, per_item_overhead=4)
    long_doc = " ".join(f"metric{i}" for i in range(40))
    items = [
        ContextItem("sys-1", "system", "Be brief.", tokens=6, required=True),
        ContextItem(
            "doc-long",
            "retrieval",
            long_doc,
            priority=5.0,
            truncatable=True,
            min_tokens=6,
        ),
    ]
    report = allocate_budget(items, config)
    assert report.used_tokens <= report.available_budget
    doc = next(p for p in report.packed if p.item_id == "doc-long")
    assert doc.truncated is True
    assert doc.content.endswith("...")
    assert doc.content_tokens >= 6


def test_validation_rejects_bad_config_and_duplicate_ids() -> None:
    with pytest.raises(BudgetError):
        allocate_budget([], BudgetConfig(window_limit=100, reserve_output=120))

    with pytest.raises(BudgetError):
        allocate_budget(
            [],
            BudgetConfig(
                window_limit=100,
                reserve_output=20,
                quotas={"system": SectionQuota(min_tokens=50), "history": SectionQuota(min_tokens=40)},
            ),
        )

    with pytest.raises(BudgetError):
        allocate_budget(
            [
                ContextItem("dup", "system", "a"),
                ContextItem("dup", "history", "b"),
            ],
            BudgetConfig(window_limit=100, reserve_output=20),
        )


def test_cli_demo_and_input_file(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    rc = main(["--demo"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["used_tokens"] <= out["available_budget"]
    assert any(d["reason"] == "duplicate" for d in out["dropped"])

    payload = {
        "config": {"window_limit": 120, "reserve_output": 20, "per_item_overhead": 2},
        "items": [
            {"item_id": "s1", "section": "system", "content": "Rule one.", "required": True},
            {"item_id": "h1", "section": "history", "content": "Hello there.", "recency": 1},
        ],
    }
    in_file = tmp_path / "budget.json"
    in_file.write_text(json.dumps(payload), encoding="utf-8")

    rc2 = main(["--input", str(in_file), "--format", "prompt"])
    assert rc2 == 0
    prompt_out = capsys.readouterr().out
    assert "[SYSTEM]" in prompt_out
    assert "(s1) Rule one." in prompt_out


def test_calibrated_token_estimator_fit_and_truncate() -> None:
    samples = [
        CalibrationSample("alpha beta gamma delta", 8),
        CalibrationSample("alpha beta gamma delta epsilon zeta eta theta", 16),
        CalibrationSample("service_id=prod-01 latency_ms=142.5 status=503", 22),
    ]
    est = CalibratedTokenEstimator.fit(samples, safety_margin=0.05)
    assert est.sample_count == 3
    assert est.scale > 1.0
    assert est.estimate("") == 0
    assert est.estimate("", overhead=4) == 4

    long_text = " ".join(f"token_word_{i}" for i in range(40))
    trimmed = est.truncate(long_text, 14)
    assert trimmed.endswith("...")
    assert est.estimate(trimmed) <= 14

    with pytest.raises(BudgetError):
        CalibratedTokenEstimator.fit([])


def test_priority_queue_eviction_and_prefix_cache_stability() -> None:
    est = CalibratedTokenEstimator(scale=1.1, bias=0.0, safety_margin=0.05)
    budgeter = PriorityQueueBudgeter(estimator=est, pin_static_system_prefix=True)
    config = BudgetConfig(
        window_limit=180,
        reserve_output=40,
        per_item_overhead=4,
        quotas={
            "system": SectionQuota(min_tokens=20, max_tokens=70),
            "retrieval": SectionQuota(min_tokens=16, max_tokens=60, max_items=2),
            "history": SectionQuota(min_tokens=14, max_tokens=50),
        },
    )

    static_prefix = [
        ContextItem(
            "sys-policy",
            "system",
            "Follow strict reliability rules.",
            tokens=12,
            priority=5.0,
            required=True,
            metadata={"prefix_order": 0},
        ),
        ContextItem(
            "sys-schema",
            "system",
            "Return JSON with root_cause and steps.",
            tokens=14,
            priority=9.0,
            required=True,
            metadata={"prefix_order": 1},
        ),
    ]

    turn1_items = [
        *static_prefix,
        ContextItem("ret-low", "retrieval", "Low value archived doc.", tokens=18, priority=1.0),
        ContextItem("ret-high", "retrieval", "Critical p99 spike trace.", tokens=16, priority=9.5),
        ContextItem("ret-mid", "retrieval", "Secondary canary log.", tokens=16, priority=6.0),
        ContextItem("hist-1", "history", "Old user question.", tokens=12, priority=1.0, recency=1.0),
        ContextItem("hist-2", "history", "Recent user follow-up.", tokens=12, priority=2.0, recency=2.0),
        ContextItem("hist-3", "history", "Latest incident prompt.", tokens=12, priority=3.0, recency=3.0),
    ]
    plan1 = budgeter.allocate(turn1_items, config)

    # Pinned static prefix must appear first in exact prefix_order despite differing priorities.
    assert [p.item_id for p in plan1.report.packed[:2]] == ["sys-policy", "sys-schema"]
    assert plan1.pinned_prefix_ids == ["sys-policy", "sys-schema"]
    assert plan1.telemetry.prefix_preserved is True
    assert plan1.report.used_tokens <= plan1.report.available_budget
    assert plan1.telemetry.evicted_count >= 1
    assert plan1.telemetry.evicted_tokens > 0
    assert plan1.telemetry.pressure_ratio > 0.0

    # Turn 2 changes retrieval and history heavily, but static prefix hash must remain identical.
    turn2_items = [
        *static_prefix,
        ContextItem("ret-new-1", "retrieval", "Updated rollback checklist.", tokens=20, priority=8.0),
        ContextItem("ret-new-2", "retrieval", "Unrelated noise chunk.", tokens=25, priority=0.5),
        ContextItem("hist-4", "history", "Fresh turn four.", tokens=14, priority=4.0, recency=4.0),
    ]
    plan2 = budgeter.allocate(turn2_items, config)
    assert plan2.prefix_cache_hash == plan1.prefix_cache_hash
    assert [p.item_id for p in plan2.report.packed[:2]] == ["sys-policy", "sys-schema"]


def test_adversarial_prefix_overflow_and_truncation_telemetry() -> None:
    # Adversarial: pinned static prefix alone exceeds window_limit.
    huge_prefix = [
        ContextItem("sys-huge", "system", "Immutable policy block.", tokens=80, required=True),
        ContextItem("ret-1", "retrieval", "Helpful context.", tokens=10, priority=5.0),
    ]
    tight_strict = BudgetConfig(window_limit=60, reserve_output=20, per_item_overhead=4, strict_required=True)
    with pytest.raises(BudgetOverflowError):
        pack_with_eviction(huge_prefix, tight_strict)

    tight_soft = BudgetConfig(window_limit=60, reserve_output=20, per_item_overhead=4, strict_required=False)
    plan_soft = pack_with_eviction(huge_prefix, tight_soft)
    assert plan_soft.telemetry.prefix_preserved is False
    assert plan_soft.telemetry.evictions_by_reason.get("prefix_overflow", 0) == 1
    assert plan_soft.report.warnings

    # Adversarial: truncatable item resolves exact global overflow without full eviction.
    trunc_cfg = BudgetConfig(window_limit=80, reserve_output=20, per_item_overhead=4)
    long_chunk = " ".join(f"signal{i}" for i in range(45))
    trunc_items = [
        ContextItem("sys-1", "system", "Pin me.", tokens=8, required=True),
        ContextItem("ret-trunc", "retrieval", long_chunk, priority=7.0, truncatable=True, min_tokens=6),
    ]
    plan_trunc = pack_with_eviction(trunc_items, trunc_cfg)
    assert plan_trunc.report.used_tokens <= plan_trunc.report.available_budget
    assert plan_trunc.telemetry.truncated_count == 1
    assert plan_trunc.telemetry.tokens_saved_by_truncation > 0


def test_cli_bench_and_pq_mode(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["--bench"])
    assert rc == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "context-budgeter-pq-eviction"
    assert receipt["prefix_cache_stable"] is True
    assert receipt["elapsed_ms"] <= 200.0
    assert receipt["total_evicted"] > 0
    assert receipt["total_packed"] > 0

    rc_pq = main(["--demo", "--pq"])
    assert rc_pq == 0
    pq_out = json.loads(capsys.readouterr().out)
    assert pq_out["telemetry"]["prefix_preserved"] is True
    assert pq_out["report"]["used_tokens"] <= pq_out["report"]["available_budget"]
