"""Unit and CLI tests for quant_tradeoff_lab."""

from __future__ import annotations

import json
import pytest

from quant_tradeoff_lab import (
    DEFAULT_FORMATS,
    PRESET_HARDWARE,
    PRESET_MODELS,
    HardwareSpec,
    LayerSensitivity,
    ModelSpec,
    QuantFormat,
    WorkloadSpec,
    auto_select_quant_config,
    build_default_layer_sensitivities,
    build_mixed_precision_plan,
    compute_pareto_frontier,
    compute_roofline_crossover,
    estimate_kv_cache_gb,
    estimate_perplexity_delta_pct,
    evaluate_format,
    evaluate_mixed_precision,
    evaluate_sweep,
    max_feasible_batch_size,
    run_benchmark,
)
from quant_tradeoff_lab.cli import main


def test_memory_compression_and_speedup_ordering() -> None:
    model = PRESET_MODELS["llama-8b"]
    hardware = PRESET_HARDWARE["rtx-4090-24gb"]
    workload = WorkloadSpec(batch_size=1, context_length=2048, max_ppl_increase_pct=2.0)

    report = evaluate_sweep(model, hardware, workload)
    by_name = {r.format_name: r for r in report.results}

    # Weight memory strictly shrinks from FP16 -> FP8/INT8 -> INT4 (with group scale overhead)
    assert by_name["FP16"].weight_memory_gb > by_name["FP8"].weight_memory_gb
    assert by_name["FP8"].weight_memory_gb == pytest.approx(by_name["INT8"].weight_memory_gb)
    assert by_name["INT8"].weight_memory_gb > by_name["INT4"].weight_memory_gb

    # INT4 effective bits reflect group_size=128 and 20-bit scale/zero-point overhead
    assert by_name["INT4"].effective_bits_per_weight == pytest.approx(4.0 + 20.0 / 128.0)
    assert by_name["INT4"].compression_ratio == pytest.approx(16.0 / (4.0 + 20.0 / 128.0), rel=1e-3)

    # Decode at batch=1 is memory-bandwidth bound, so lower precision yields speedup > 1x
    assert by_name["FP16"].bandwidth_speedup_vs_fp16 == pytest.approx(1.0)
    assert by_name["FP8"].bandwidth_speedup_vs_fp16 > 1.5
    assert by_name["INT4"].bandwidth_speedup_vs_fp16 > by_name["FP8"].bandwidth_speedup_vs_fp16
    assert by_name["FP16"].bottleneck == "memory_bandwidth"


def test_perplexity_budget_and_vram_feasibility_selection() -> None:
    model = PRESET_MODELS["llama-70b"]
    hardware = PRESET_HARDWARE["a100-80gb"]
    # 70B in FP16 (~141 GB) cannot fit on a single 80GB A100; INT4 fits easily.
    # With a 1.0% PPL budget, 70B INT4 is damped by scale (~0.70% delta) so INT4 is feasible.
    workload = WorkloadSpec(batch_size=4, context_length=2048, max_ppl_increase_pct=1.0)

    report = evaluate_sweep(model, hardware, workload)
    by_name = {r.format_name: r for r in report.results}

    assert not by_name["FP16"].fits_in_vram
    assert by_name["INT4"].fits_in_vram
    assert by_name["INT4"].within_ppl_budget
    assert report.recommended_format == "INT4"

    # Tighten PPL budget to 0.05%: FP16 fails VRAM, lower precisions fail PPL budget -> None
    strict_workload = WorkloadSpec(batch_size=4, context_length=2048, max_ppl_increase_pct=0.05)
    strict_report = evaluate_sweep(model, hardware, strict_workload)
    assert strict_report.recommended_format is None


def test_pareto_frontier_excludes_dominated_format() -> None:
    model = PRESET_MODELS["llama-8b"]
    hardware = PRESET_HARDWARE["h100-80gb"]
    workload = WorkloadSpec(batch_size=1, context_length=1024, max_ppl_increase_pct=2.0)

    report = evaluate_sweep(model, hardware, workload)
    # INT8 has both higher PPL delta and higher dequant overhead (lower throughput) than FP8
    assert "INT8" not in report.pareto_frontier
    assert "FP16" in report.pareto_frontier
    assert "FP8" in report.pareto_frontier
    assert "INT4" in report.pareto_frontier

    # Direct check on compute_pareto_frontier ordering (ascending ppl_delta_pct)
    frontier = compute_pareto_frontier(report.results)
    assert frontier[0] == "FP16"


def test_scale_and_outlier_sensitivity_in_perplexity_model() -> None:
    small = ModelSpec(
        name="small-3b",
        param_count_b=3.0,
        num_layers=24,
        hidden_size=3072,
        num_kv_heads=8,
        head_dim=128,
        baseline_ppl=7.5,
        outlier_factor=1.0,
    )
    large = PRESET_MODELS["llama-70b"]
    noisy_small = ModelSpec(
        name="small-3b-outliers",
        param_count_b=3.0,
        num_layers=24,
        hidden_size=3072,
        num_kv_heads=8,
        head_dim=128,
        baseline_ppl=7.5,
        outlier_factor=1.8,
    )

    int4 = DEFAULT_FORMATS["INT4"]
    assert estimate_perplexity_delta_pct(small, int4) > estimate_perplexity_delta_pct(large, int4)
    assert estimate_perplexity_delta_pct(noisy_small, int4) > estimate_perplexity_delta_pct(
        small, int4
    )
    assert estimate_perplexity_delta_pct(small, DEFAULT_FORMATS["FP16"]) == 0.0


def test_max_feasible_batch_size_and_kv_cache_scaling() -> None:
    model = PRESET_MODELS["llama-8b"]
    hardware = PRESET_HARDWARE["rtx-4090-24gb"]

    kv_fp16 = estimate_kv_cache_gb(model, WorkloadSpec(batch_size=4, context_length=2048, kv_cache_bits=16.0))
    kv_fp8 = estimate_kv_cache_gb(model, WorkloadSpec(batch_size=4, context_length=2048, kv_cache_bits=8.0))
    assert kv_fp16 == pytest.approx(2.0 * kv_fp8)

    batch_fp16 = max_feasible_batch_size(model, hardware, DEFAULT_FORMATS["FP16"], context_length=2048)
    batch_int4 = max_feasible_batch_size(model, hardware, DEFAULT_FORMATS["INT4"], context_length=2048)
    assert batch_int4 > batch_fp16 > 0

    # 70B FP16 cannot fit even batch=1 on a 24GB GPU
    assert max_feasible_batch_size(PRESET_MODELS["llama-70b"], hardware, DEFAULT_FORMATS["FP16"]) == 0


def test_validation_errors_on_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="weight_bits"):
        QuantFormat(name="BAD", weight_bits=0.0)
    with pytest.raises(ValueError, match="dequant_overhead_factor"):
        QuantFormat(name="BAD", weight_bits=4.0, dequant_overhead_factor=0.5)
    with pytest.raises(ValueError, match="batch_size"):
        WorkloadSpec(batch_size=0)
    with pytest.raises(ValueError, match="usable_vram_fraction"):
        HardwareSpec(name="bad", vram_gb=24.0, memory_bandwidth_gbps=1000.0, fp16_tflops=100.0, usable_vram_fraction=1.5)
    with pytest.raises(ValueError, match="at least one QuantFormat"):
        evaluate_sweep(PRESET_MODELS["llama-8b"], PRESET_HARDWARE["rtx-4090-24gb"], WorkloadSpec(), formats=[])


def test_cli_demo_and_custom_args(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["--demo"])
    assert rc == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["model"]["name"] == "llama-70b"
    assert data["hardware"]["name"] == "a100-80gb"
    assert data["recommended_format"] == "INT4"
    assert len(data["results"]) == 4
    assert "max_feasible_batch_by_format" in data
    assert "roofline_crossover_by_format" in data

    # Invalid negative perplexity budget should exit cleanly with code 2
    rc_err = main(["--max-ppl-increase-pct", "-1.0"])
    assert rc_err == 2
    err_out = json.loads(capsys.readouterr().err)
    assert "error" in err_out


def test_mixed_precision_fp8_attn_int4_ffn_and_edge_protection() -> None:
    model = PRESET_MODELS["llama-70b"]
    hardware = PRESET_HARDWARE["h100-80gb"]
    workload = WorkloadSpec(batch_size=8, context_length=4096, max_ppl_increase_pct=0.70)

    sens = build_default_layer_sensitivities(model)
    assert len(sens) == model.num_layers
    # Boundary layers should have strictly higher sensitivity than middle layers
    assert sens[0].attention_sensitivity > sens[model.num_layers // 2].attention_sensitivity
    assert sens[-1].ffn_sensitivity > sens[model.num_layers // 2].ffn_sensitivity

    uniform_fp8 = evaluate_format(model, hardware, workload, DEFAULT_FORMATS["FP8"])
    uniform_int4 = evaluate_format(model, hardware, workload, DEFAULT_FORMATS["INT4"])

    plan_mixed = build_mixed_precision_plan(
        model,
        name="MIXED_FP8_ATTN_INT4_FFN",
        attention_format=DEFAULT_FORMATS["FP8"],
        ffn_format=DEFAULT_FORMATS["INT4"],
        sensitive_edge_layers=0,
    )
    mixed_metrics = evaluate_mixed_precision(model, hardware, workload, plan_mixed)

    # Weight memory and PPL delta sit strictly between uniform INT4 and uniform FP8
    assert uniform_int4.weight_memory_gb < mixed_metrics.weight_memory_gb < uniform_fp8.weight_memory_gb
    assert uniform_fp8.ppl_delta_pct < mixed_metrics.ppl_delta_pct < uniform_int4.ppl_delta_pct
    assert mixed_metrics.fp8_compute_fraction == pytest.approx(0.28)
    assert len(mixed_metrics.top_sensitive_layers) == 3

    # Protecting the 2 edge layers on each end in FP16 reduces PPL delta further
    plan_edge = build_mixed_precision_plan(
        model,
        name="MIXED_FP16_EDGE_FP8_ATTN_INT4_FFN",
        attention_format=DEFAULT_FORMATS["FP8"],
        ffn_format=DEFAULT_FORMATS["INT4"],
        sensitive_edge_layers=2,
        edge_format=DEFAULT_FORMATS["FP16"],
    )
    edge_metrics = evaluate_mixed_precision(model, hardware, workload, plan_edge)
    assert edge_metrics.ppl_delta_pct < mixed_metrics.ppl_delta_pct
    assert edge_metrics.weight_memory_gb > mixed_metrics.weight_memory_gb

    # Consistency invariant: a uniform plan in evaluate_mixed_precision matches evaluate_format PPL delta
    uniform_as_mixed = build_mixed_precision_plan(
        model,
        name="UNIFORM_INT4_CHECK",
        attention_format=DEFAULT_FORMATS["INT4"],
        ffn_format=DEFAULT_FORMATS["INT4"],
    )
    uniform_check = evaluate_mixed_precision(model, hardware, workload, uniform_as_mixed)
    assert uniform_check.ppl_delta_pct == pytest.approx(uniform_int4.ppl_delta_pct, rel=1e-9)

    # Adversarial: layer count mismatch raises ValueError
    with pytest.raises(ValueError, match="layer count"):
        evaluate_mixed_precision(PRESET_MODELS["llama-8b"], hardware, workload, plan_mixed)


def test_roofline_crossover_exact_boundary_and_kv_saturation() -> None:
    model = PRESET_MODELS["llama-8b"]
    hardware = PRESET_HARDWARE["rtx-4090-24gb"]

    crossover = compute_roofline_crossover(
        model,
        hardware,
        DEFAULT_FORMATS["FP16"],
        context_length=512,
        kv_cache_bits=16.0,
        batch_size=1,
    )
    assert not crossover.kv_bandwidth_saturated
    assert crossover.crossover_batch_size is not None
    assert crossover.crossover_batch_size_ceil is not None
    assert crossover.current_bottleneck == "memory_bandwidth"

    # Verify exact boundary: ceil(B) is compute-bound, ceil(B)-1 is memory-bandwidth bound
    b_ceil = crossover.crossover_batch_size_ceil
    at_ceil = evaluate_format(
        model, hardware, WorkloadSpec(batch_size=b_ceil, context_length=512), DEFAULT_FORMATS["FP16"]
    )
    below_ceil = evaluate_format(
        model,
        hardware,
        WorkloadSpec(batch_size=max(1, b_ceil - 1), context_length=512),
        DEFAULT_FORMATS["FP16"],
    )
    assert at_ceil.bottleneck == "compute"
    assert below_ceil.bottleneck == "memory_bandwidth"

    # Adversarial extreme context length: KV reads saturate bandwidth so no finite crossover exists
    saturated = compute_roofline_crossover(
        model,
        hardware,
        DEFAULT_FORMATS["FP16"],
        context_length=262_144,
        kv_cache_bits=16.0,
        batch_size=1,
    )
    assert saturated.kv_bandwidth_saturated
    assert saturated.crossover_batch_size is None
    assert saturated.crossover_batch_size_ceil is None
    assert not saturated.reaches_compute_before_oom
    assert saturated.effective_regime_at_max_batch == "memory_bandwidth"

    # Mixed-precision plan works seamlessly with roofline crossover
    mixed_plan = build_mixed_precision_plan(model)
    mixed_cross = compute_roofline_crossover(model, hardware, mixed_plan, context_length=1024)
    assert mixed_cross.config_name == mixed_plan.name
    assert mixed_cross.weight_memory_gb < crossover.weight_memory_gb


def test_vram_constrained_auto_selector_and_infeasible_diagnostics() -> None:
    model = PRESET_MODELS["llama-70b"]
    hardware = PRESET_HARDWARE["h100-80gb"]
    # Uniform FP8 (~70.6 GB + KV) exceeds 72 GB usable VRAM on H100; uniform INT4 (~0.71% PPL)
    # exceeds a 0.55% PPL budget; mixed FP8-attn + INT4-FFN fits VRAM and passes PPL budget.
    workload = WorkloadSpec(batch_size=8, context_length=4096, max_ppl_increase_pct=0.55)

    res_tput = auto_select_quant_config(model, hardware, workload, objective="throughput")
    assert res_tput.feasible
    assert res_tput.selected_kind == "mixed"
    assert res_tput.selected_name is not None
    assert res_tput.crossover_for_selected is not None
    assert len(res_tput.pareto_frontier) >= 2

    res_qual = auto_select_quant_config(model, hardware, workload, objective="quality")
    assert res_qual.feasible
    selected_tput = next(c for c in res_tput.candidates if c.name == res_tput.selected_name)
    selected_qual = next(c for c in res_qual.candidates if c.name == res_qual.selected_name)
    assert selected_qual.ppl_delta_pct <= selected_tput.ppl_delta_pct

    # Adversarial: impossible VRAM headroom + tight budget yields clean infeasible diagnostics
    impossible = auto_select_quant_config(
        PRESET_MODELS["llama-70b"],
        PRESET_HARDWARE["rtx-4090-24gb"],
        WorkloadSpec(batch_size=1, context_length=2048, max_ppl_increase_pct=0.1),
        vram_headroom_gb=4.0,
    )
    assert not impossible.feasible
    assert impossible.selected_name is None
    assert impossible.fallback_vram_candidate is None
    assert len(impossible.failure_reasons) >= 1

    # Invalid objective or excessive headroom raises ValueError
    with pytest.raises(ValueError, match="objective"):
        auto_select_quant_config(model, hardware, workload, objective="invalid")
    with pytest.raises(ValueError, match="VRAM budget"):
        auto_select_quant_config(model, hardware, workload, vram_headroom_gb=999.0)


def test_cli_bench_and_auto_select(capsys: pytest.CaptureFixture[str]) -> None:
    rc1 = main(["--bench"])
    assert rc1 == 0
    out1 = json.loads(capsys.readouterr().out)
    assert out1["benchmark"] == "quant_tradeoff_lab_scale_bench"
    assert out1["iterations"] == 10
    assert out1["total_evaluations"] == 10 * 3 * 4
    assert out1["elapsed_ms"] <= 200.0
    assert len(out1["sample_receipts"]) == 3

    # Determinism check: second run produces identical checksum
    out2 = run_benchmark(iterations=10)
    assert out1["deterministic_checksum"] == out2["deterministic_checksum"]

    # CLI --auto-select returns valid JSON receipt
    rc_auto = main(
        [
            "--auto-select",
            "--model",
            "llama-70b",
            "--hardware",
            "h100-80gb",
            "--batch-size",
            "8",
            "--context-length",
            "4096",
            "--max-ppl-increase-pct",
            "0.55",
            "--objective",
            "balanced",
        ]
    )
    assert rc_auto == 0
    auto_out = json.loads(capsys.readouterr().out)
    assert auto_out["feasible"] is True
    assert auto_out["selected_kind"] == "mixed"

    # Adversarial CLI: non-positive bench iterations exits 2
    rc_bad = main(["--bench", "--bench-iterations", "0"])
    assert rc_bad == 2
    assert "error" in json.loads(capsys.readouterr().err)

