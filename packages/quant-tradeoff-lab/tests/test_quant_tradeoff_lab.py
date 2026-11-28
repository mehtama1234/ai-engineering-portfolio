"""Unit and CLI tests for quant_tradeoff_lab."""

from __future__ import annotations

import json
import pytest

from quant_tradeoff_lab import (
    DEFAULT_FORMATS,
    PRESET_HARDWARE,
    PRESET_MODELS,
    HardwareSpec,
    ModelSpec,
    QuantFormat,
    WorkloadSpec,
    compute_pareto_frontier,
    estimate_kv_cache_gb,
    estimate_perplexity_delta_pct,
    evaluate_format,
    evaluate_sweep,
    max_feasible_batch_size,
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

    # Invalid negative perplexity budget should exit cleanly with code 2
    rc_err = main(["--max-ppl-increase-pct", "-1.0"])
    assert rc_err == 2
    err_out = json.loads(capsys.readouterr().err)
    assert "error" in err_out
