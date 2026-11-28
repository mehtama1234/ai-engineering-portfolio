"""Tests for ablation-ledger core logic, statistical accuracy, edge cases, and CLI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from ablation_ledger import (
    AblationLedger,
    BudgetSpec,
    RunRecord,
    paired_t_test,
)
from ablation_ledger.cli import build_demo_ledger, main


def _budget(compute: float = 100.0, wall: float = 600.0, tokens: int | None = 500_000) -> BudgetSpec:
    return BudgetSpec(compute_units=compute, wall_clock_seconds=wall, token_budget=tokens)


def test_promote_budget_matched_significant_variant() -> None:
    ledger = AblationLedger(
        experiment_id="exp-promote",
        baseline="base",
        metric_name="accuracy",
        higher_is_better=True,
        alpha=0.05,
        budget_tolerance=0.05,
        min_seeds=4,
        bootstrap_samples=500,
        bootstrap_seed=7,
    )
    seeds = [1, 2, 3, 4]
    for s, m in zip(seeds, [0.800, 0.804, 0.798, 0.802]):
        ledger.record(RunRecord("base", s, m, _budget()))
    for s, m in zip(seeds, [0.826, 0.831, 0.822, 0.828]):
        ledger.record(RunRecord("candidate", s, m, _budget(compute=103.0, wall=620.0)))

    report = ledger.evaluate()
    assert report.promoted_variants == ["candidate"]
    comp = report.comparisons[0]
    assert comp.verdict == "PROMOTE"
    assert comp.significant is True
    assert comp.p_value_two_sided < 0.001
    assert comp.signed_gain > 0.02
    assert comp.bootstrap_ci_low > 0.0
    assert comp.budget_audit.matched is True
    assert comp.seed_audit.complete is True


def test_reject_budget_overrun_even_with_large_gain() -> None:
    ledger = AblationLedger("exp-budget", baseline="base", min_seeds=3, budget_tolerance=0.05)
    for s, m in zip([10, 20, 30], [1.50, 1.52, 1.48]):
        ledger.record(RunRecord("base", s, m, _budget(compute=100.0, wall=300.0)))
    for s, m in zip([10, 20, 30], [1.20, 1.21, 1.19]):
        ledger.record(RunRecord("heavy", s, m, _budget(compute=115.0, wall=305.0)))

    ledger_lower = AblationLedger(
        "exp-loss",
        baseline="base",
        metric_name="perplexity",
        higher_is_better=False,
        min_seeds=3,
        budget_tolerance=0.05,
    )
    for s, m in zip([10, 20, 30], [1.50, 1.52, 1.48]):
        ledger_lower.record(RunRecord("base", s, m, _budget(compute=100.0, wall=300.0)))
    for s, m in zip([10, 20, 30], [1.20, 1.21, 1.19]):
        ledger_lower.record(RunRecord("heavy", s, m, _budget(compute=115.0, wall=305.0)))

    comp = ledger_lower.compare("heavy")
    assert comp.signed_gain > 0.25
    assert comp.budget_audit.matched is False
    assert comp.verdict == "REJECT_BUDGET"
    assert any("Compute budget exceeded" in msg for msg in comp.reasons)


def test_reject_unpaired_or_missing_seeds_and_duplicate_guard() -> None:
    ledger = AblationLedger("exp-seeds", baseline="base", min_seeds=3)
    for s, m in zip([1, 2, 3], [0.50, 0.51, 0.49]):
        ledger.record(RunRecord("base", s, m, _budget()))

    # Duplicate (variant, seed) must raise ValueError
    with pytest.raises(ValueError, match="Duplicate run"):
        ledger.record(RunRecord("base", 1, 0.99, _budget()))

    # Missing seed 3, extra seed 99
    ledger.record(RunRecord("skewed", 1, 0.60, _budget()))
    ledger.record(RunRecord("skewed", 2, 0.61, _budget()))
    ledger.record(RunRecord("skewed", 99, 0.62, _budget()))

    comp = ledger.compare("skewed")
    assert comp.verdict == "REJECT_SEEDS"
    assert comp.seed_audit.paired_seeds == [1, 2]
    assert comp.seed_audit.missing_from_variant == [3]
    assert comp.seed_audit.extra_in_variant == [99]


def test_paired_t_test_known_reference_and_zero_variance() -> None:
    # Known paired differences: [1, 2, 3, 4], mean=2.5, std=sqrt(5/3), t=3.8729833, df=3, p≈0.030466
    t_stat, p_val, mean_d, std_d, dz = paired_t_test([1.0, 2.0, 3.0, 4.0])
    assert t_stat == pytest.approx(3.8729833462, rel=1e-6)
    assert p_val == pytest.approx(0.0304662916, rel=1e-5)
    assert mean_d == pytest.approx(2.5)
    assert std_d == pytest.approx((5.0 / 3.0) ** 0.5)
    assert dz == pytest.approx(2.5 / ((5.0 / 3.0) ** 0.5))

    # Constant non-zero delta across seeds -> p=0.0, t_stat=None (JSON-safe)
    t_const, p_const, mean_const, std_const, dz_const = paired_t_test([0.1, 0.1, 0.1])
    assert t_const is None
    assert dz_const is None
    assert p_const == 0.0
    assert mean_const == pytest.approx(0.1)
    assert std_const == 0.0


def test_roundtrip_serialization_and_deterministic_digest(tmp_path: Path) -> None:
    ledger_a = build_demo_ledger()
    payload = ledger_a.to_dict()
    json_path = tmp_path / "ledger.json"
    json_path.write_text(json.dumps(payload), encoding="utf-8")

    ledger_b = AblationLedger.from_dict(json.loads(json_path.read_text(encoding="utf-8")))
    assert ledger_a.digest() == ledger_b.digest()
    assert ledger_a.evaluate().to_dict() == ledger_b.evaluate().to_dict()


def test_cli_demo_and_input_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--demo"])
    assert exit_code == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert demo_out["experiment_id"] == "demo-kv-cache-ablation"
    assert demo_out["promoted_variants"] == ["pruned-kv-matched"]
    verdicts = {c["variant"]: c["verdict"] for c in demo_out["comparisons"]}
    assert verdicts == {
        "incomplete-seeds": "REJECT_SEEDS",
        "overbudget-wide": "REJECT_BUDGET",
        "pruned-kv-matched": "PROMOTE",
    }

    input_file = tmp_path / "study.json"
    input_file.write_text(json.dumps(build_demo_ledger().to_dict()), encoding="utf-8")
    exit_code_in = main(["--input", str(input_file), "--indent", "0"])
    assert exit_code_in == 0
    file_out = json.loads(capsys.readouterr().out)
    assert file_out == demo_out


def test_cli_module_execution() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "ablation_ledger.cli", "--demo"],
        capture_output=True,
        text=True,
        check=True,
    )
    parsed = json.loads(proc.stdout)
    assert parsed["promoted_variants"] == ["pruned-kv-matched"]
