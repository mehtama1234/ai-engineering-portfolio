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
    apply_holm_bonferroni,
    bootstrap_paired_p_value,
    holm_bonferroni_adjust,
    paired_t_test,
    render_ablation_table,
    render_latex_table,
    render_markdown_table,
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


def test_bootstrap_paired_p_value_and_edge_cases() -> None:
    # Strong consistent positive diffs -> tiny p-value, CI strictly > 0, deterministic
    strong = [0.025, 0.029, 0.024, 0.027, 0.030, 0.026]
    res_a = bootstrap_paired_p_value(strong, samples=1000, seed=123, alpha=0.05)
    res_b = bootstrap_paired_p_value(strong, samples=1000, seed=123, alpha=0.05)
    assert res_a == res_b
    assert res_a.p_value < 0.01
    assert res_a.ci_low > 0.0
    assert res_a.ci_high >= res_a.observed_mean >= res_a.ci_low

    # One-sided directional checks
    res_greater = bootstrap_paired_p_value(strong, samples=500, seed=7, alternative="greater")
    res_less = bootstrap_paired_p_value(strong, samples=500, seed=7, alternative="less")
    assert res_greater.p_value < 0.02
    assert res_less.p_value > 0.95

    # Symmetric zero-mean diffs -> non-significant
    null_diffs = [-0.02, 0.02, -0.01, 0.01, -0.015, 0.015]
    res_null = bootstrap_paired_p_value(null_diffs, samples=500, seed=9)
    assert res_null.p_value == 1.0

    # Constant non-zero delta -> minimum finite-sample p-value 1/(samples+1)
    res_const = bootstrap_paired_p_value([0.05, 0.05, 0.05], samples=199, seed=1)
    assert res_const.p_value == pytest.approx(1.0 / 200.0)

    # Empty and single-element edge cases
    assert bootstrap_paired_p_value([], samples=100).p_value == 1.0
    assert bootstrap_paired_p_value([0.42], samples=100).p_value == 1.0

    # Adversarial invalid inputs
    with pytest.raises(ValueError, match="finite"):
        bootstrap_paired_p_value([0.1, float("nan")], samples=100)
    with pytest.raises(ValueError, match="samples"):
        bootstrap_paired_p_value([0.1, 0.2], samples=0)
    with pytest.raises(ValueError, match="alternative"):
        bootstrap_paired_p_value([0.1, 0.2], samples=100, alternative="invalid")


def test_holm_bonferroni_exact_and_report_demotion() -> None:
    # Classic reference example: [0.01, 0.04, 0.03, 0.005]
    # Sorted: 0.005 (*4=0.02), 0.01 (*3=0.03), 0.03 (*2=0.06), 0.04 (*1=0.04 -> max=0.06)
    entries = holm_bonferroni_adjust([0.01, 0.04, 0.03, 0.005], alpha=0.05)
    assert [round(e.adjusted_p_value, 6) for e in entries] == [0.03, 0.06, 0.06, 0.02]
    assert [e.rejected for e in entries] == [True, False, False, True]
    assert [e.rank for e in entries] == [2, 4, 3, 1]

    # Empty input and adversarial out-of-range p-values
    assert holm_bonferroni_adjust([]) == []
    with pytest.raises(ValueError, match=r"\[0, 1\]"):
        holm_bonferroni_adjust({"bad": 1.2})
    with pytest.raises(ValueError, match=r"\[0, 1\]"):
        holm_bonferroni_adjust([-0.01])

    # End-to-end demotion of a borderline variant under multiple testing
    ledger = AblationLedger("exp-holm", baseline="base", min_seeds=4, alpha=0.05, bootstrap_samples=200)
    seeds = [1, 2, 3, 4]
    for s, m in zip(seeds, [0.50, 0.50, 0.50, 0.50]):
        ledger.record(RunRecord("base", s, m, _budget()))
    # Strong variant: tiny p
    for s, m in zip(seeds, [0.550, 0.552, 0.549, 0.551]):
        ledger.record(RunRecord("strong", s, m, _budget()))
    # Marginal variant: raw p ≈ 0.0305 (< 0.05), but with a null variant Holm adjusts to ≈ 0.061 (> 0.05)
    for s, m in zip(seeds, [0.51, 0.52, 0.53, 0.54]):
        ledger.record(RunRecord("marginal", s, m, _budget()))
    # Null variant: raw p = 1.0
    for s, m in zip(seeds, [0.49, 0.51, 0.49, 0.51]):
        ledger.record(RunRecord("null_variant", s, m, _budget()))
    # Overbudget variant: must stay REJECT_BUDGET even after Holm
    for s, m in zip(seeds, [0.60, 0.61, 0.60, 0.61]):
        ledger.record(RunRecord("overbudget", s, m, _budget(compute=130.0)))

    report = ledger.evaluate()
    assert set(report.promoted_variants) == {"strong", "marginal"}

    holm = apply_holm_bonferroni(report)
    assert holm.promoted_variants == ["strong"]
    assert holm.demoted_variants == ["marginal"]
    assert holm.adjusted_verdicts["marginal"] == "INCONCLUSIVE"
    assert holm.adjusted_verdicts["overbudget"] == "REJECT_BUDGET"


def test_markdown_and_latex_table_rendering_and_escaping() -> None:
    ledger = AblationLedger("exp_escape", baseline="base_v1", metric_name="f1_score", min_seeds=3, bootstrap_samples=100)
    for s, m in zip([1, 2, 3], [0.70, 0.71, 0.69]):
        ledger.record(RunRecord("base_v1", s, m, _budget()))
    for s, m in zip([1, 2, 3], [0.75, 0.76, 0.74]):
        ledger.record(RunRecord("kv_50% & prune|v2", s, m, _budget(compute=101.0)))

    report = ledger.evaluate()
    holm = apply_holm_bonferroni(report)

    md = render_markdown_table(report, holm=holm)
    assert "| Variant | Seeds | Mean (f1_score) | Signed Gain |" in md
    assert "Holm p" in md
    assert r"**kv_50% & prune\|v2**" in md
    assert "BASELINE" in md

    tex = render_latex_table(report, holm=holm, caption="Ablation 100% & check_1")
    assert r"\begin{table}[t]" in tex
    assert r"\toprule" in tex
    assert r"\bottomrule" in tex
    assert r"\textbf{kv\_50\% \& prune|v2}" in tex
    assert r"\caption{Ablation 100\% \& check\_1}" in tex
    assert r"$p_{\text{Holm}}$" in tex

    assert render_ablation_table(report, fmt="md", holm=holm) == md
    assert render_ablation_table(report, fmt="tex", holm=holm) == render_latex_table(report, holm=holm)
    with pytest.raises(ValueError, match="Unsupported table format"):
        render_ablation_table(report, fmt="csv")


def test_cli_bench_and_table_formats(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--bench"]) == 0
    bench_a = json.loads(capsys.readouterr().out)
    assert bench_a["benchmark"] == "ablation-ledger-scale"
    assert bench_a["elapsed_ms"] <= 200.0
    assert bench_a["counts"]["promoted_raw"] >= bench_a["counts"]["promoted_holm"]
    assert bench_a["counts"]["rejected_budget"] > 0
    assert bench_a["counts"]["rejected_seeds"] > 0
    assert bench_a["table_bytes"]["markdown"] > 100
    assert bench_a["table_bytes"]["latex"] > 100

    # Deterministic digest and counts across runs
    assert main(["--bench"]) == 0
    bench_b = json.loads(capsys.readouterr().out)
    assert bench_a["ledger_digest"] == bench_b["ledger_digest"]
    assert bench_a["counts"] == bench_b["counts"]

    # CLI markdown & latex output with --holm
    assert main(["--demo", "--holm", "--format", "markdown"]) == 0
    md_out = capsys.readouterr().out
    assert "**pruned-kv-matched**" in md_out
    assert "Holm p" in md_out

    assert main(["--demo", "--holm", "--format", "latex"]) == 0
    tex_out = capsys.readouterr().out
    assert r"\begin{table}[t]" in tex_out
    assert r"\textbf{pruned-kv-matched}" in tex_out

