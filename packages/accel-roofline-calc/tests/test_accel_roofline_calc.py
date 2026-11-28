"""Tests for accel_roofline_calc."""

from __future__ import annotations

import json
import math
import pytest

from accel_roofline_calc import (
    HardwareSpec,
    KernelSpec,
    __version__,
    analyze_kernel,
    analyze_workload,
    attention_kernel,
    elementwise_kernel,
    gemm_kernel,
    get_hardware_preset,
    sweep_roofline_curve,
)
from accel_roofline_calc.cli import main


def test_version_and_hardware_ridge_point() -> None:
    assert __version__ == "0.1.0"
    hw = HardwareSpec(
        name="TestAccel",
        peak_tflops=500.0,
        memory_bandwidth_gbs=2000.0,
        sram_bandwidth_gbs=10000.0,
    )
    assert math.isclose(hw.ridge_point, 250.0, rel_tol=1e-9)
    assert hw.sram_ridge_point is not None
    assert math.isclose(hw.sram_ridge_point, 50.0, rel_tol=1e-9)


def test_memory_compute_and_balanced_bounds() -> None:
    hw = HardwareSpec(name="UnitGPU", peak_tflops=100.0, memory_bandwidth_gbs=1000.0)
    # Ridge point = 100 FLOPs/byte

    mem_kernel = KernelSpec(name="mem_op", flops=2e10, bytes_moved=1e9, measured_time_ms=2.0)
    mem_res = analyze_kernel(hw, mem_kernel)
    assert mem_res.bound == "memory"
    assert math.isclose(mem_res.arithmetic_intensity, 20.0, rel_tol=1e-9)
    assert math.isclose(mem_res.attainable_tflops, 20.0, rel_tol=1e-9)
    assert math.isclose(mem_res.ideal_time_ms, 1.0, rel_tol=1e-9)
    assert mem_res.achieved_tflops is not None
    assert math.isclose(mem_res.achieved_tflops, 10.0, rel_tol=1e-9)
    assert mem_res.roofline_utilization is not None
    assert math.isclose(mem_res.roofline_utilization, 0.5, rel_tol=1e-9)
    assert mem_res.headroom_factor is not None
    assert math.isclose(mem_res.headroom_factor, 2.0, rel_tol=1e-9)

    comp_kernel = KernelSpec(name="comp_op", flops=5e11, bytes_moved=1e9, measured_time_ms=10.0)
    comp_res = analyze_kernel(hw, comp_kernel)
    assert comp_res.bound == "compute"
    assert math.isclose(comp_res.attainable_tflops, 100.0, rel_tol=1e-9)
    assert math.isclose(comp_res.ideal_time_ms, 5.0, rel_tol=1e-9)
    assert comp_res.peak_compute_utilization is not None
    assert math.isclose(comp_res.peak_compute_utilization, 0.5, rel_tol=1e-9)
    assert math.isclose(comp_res.intensity_gap_to_ridge, 0.0, abs_tol=1e-12)

    bal_kernel = KernelSpec(name="bal_op", flops=1e11, bytes_moved=1e9)
    bal_res = analyze_kernel(hw, bal_kernel)
    assert bal_res.bound == "balanced"
    assert bal_res.achieved_tflops is None
    assert bal_res.roofline_utilization is None


def test_gemm_and_attention_kernel_builders_and_workload() -> None:
    hw = get_hardware_preset("h100_sxm_bf16")
    decode_gemm = gemm_kernel(m=8, n=4096, k=4096, dtype_bytes=2, measured_time_ms=0.02)
    prefill_gemm = gemm_kernel(m=4096, n=4096, k=4096, dtype_bytes=2, measured_time_ms=0.25)
    std_attn = attention_kernel(batch=2, heads=16, seq_len=2048, head_dim=128, flash=False, measured_time_ms=0.8)
    flash_attn = attention_kernel(batch=2, heads=16, seq_len=2048, head_dim=128, flash=True, measured_time_ms=0.25)

    assert flash_attn.arithmetic_intensity > std_attn.arithmetic_intensity
    assert analyze_kernel(hw, decode_gemm).bound == "memory"
    assert analyze_kernel(hw, prefill_gemm).bound == "compute"

    report = analyze_workload(hw, [decode_gemm, prefill_gemm, std_attn, flash_attn])
    payload = report.to_dict()
    assert payload["summary"]["kernel_count"] == 4
    assert payload["summary"]["memory_bound_count"] >= 1
    assert payload["summary"]["compute_bound_count"] >= 1
    assert payload["summary"]["total_measured_time_ms"] is not None
    assert payload["summary"]["aggregate_roofline_utilization"] is not None


def test_validation_and_error_cases() -> None:
    with pytest.raises(ValueError):
        HardwareSpec(name="Bad", peak_tflops=0.0, memory_bandwidth_gbs=1000.0)
    with pytest.raises(ValueError):
        HardwareSpec(name="Bad", peak_tflops=100.0, memory_bandwidth_gbs=-5.0)
    with pytest.raises(ValueError):
        KernelSpec(name="Bad", flops=float("nan"), bytes_moved=100.0)
    with pytest.raises(ValueError):
        KernelSpec(name="Bad", flops=100.0, bytes_moved=10.0, measured_time_ms=0.0)
    with pytest.raises(KeyError):
        get_hardware_preset("nonexistent_chip")
    with pytest.raises(ValueError):
        analyze_workload(get_hardware_preset("h100_sxm_bf16"), [])
    with pytest.raises(ValueError):
        sweep_roofline_curve(get_hardware_preset("h100_sxm_bf16"), [])
    with pytest.raises(ValueError):
        elementwise_kernel(num_elements=0)


def test_cli_demo_and_subcommands(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["--demo", "--preset", "a100_sxm_bf16"])
    assert rc == 0
    demo_data = json.loads(capsys.readouterr().out)
    assert demo_data["hardware"]["name"].startswith("NVIDIA A100")
    assert len(demo_data["kernels"]) == 5
    assert len(demo_data["roofline_curve"]) == 9

    rc = main(["--preset", "h100_sxm_bf16", "gemm", "-m", "2048", "-n", "2048", "-k", "2048", "--time-ms", "0.05"])
    assert rc == 0
    gemm_data = json.loads(capsys.readouterr().out)
    assert gemm_data["result"]["bound"] == "compute"
    assert gemm_data["result"]["roofline_utilization"] is not None

    rc = main(["--peak-tflops", "200", "analyze", "--flops", "1e9", "--bytes", "1e6"])
    assert rc == 2
    err_data = json.loads(capsys.readouterr().err)
    assert "error" in err_data
