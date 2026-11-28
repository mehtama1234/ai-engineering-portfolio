"""Tests for accel_roofline_calc."""

from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ET
import pytest

from accel_roofline_calc import (
    HardwareSpec,
    HierarchyTraffic,
    KernelSpec,
    MemoryHierarchySpec,
    MemoryTierSpec,
    __version__,
    analyze_kernel,
    analyze_memory_hierarchy,
    analyze_workload,
    attention_kernel,
    build_operator_suite,
    elementwise_kernel,
    flash_attention_operator,
    gemm_kernel,
    gemm_operator,
    get_hardware_preset,
    get_hierarchy_preset,
    moe_operator,
    render_roofline_svg,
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


def test_operator_library_flash_gemm_and_moe() -> None:
    fa_causal = flash_attention_operator(
        batch=2, heads=32, kv_heads=8, seq_len=2048, head_dim=128, causal=True
    )
    fa_full = flash_attention_operator(
        batch=2, heads=32, kv_heads=8, seq_len=2048, head_dim=128, causal=False
    )
    assert math.isclose(fa_full.kernel.flops, 2.0 * fa_causal.kernel.flops, rel_tol=1e-9)
    assert fa_causal.traffic.sram_bytes > fa_causal.traffic.hbm_bytes

    gemm_std = gemm_operator(m=1024, n=4096, k=4096, split_k=1)
    gemm_sk = gemm_operator(m=1024, n=4096, k=4096, split_k=4)
    assert gemm_sk.traffic.hbm_bytes > gemm_std.traffic.hbm_bytes
    assert math.isclose(gemm_sk.kernel.flops, gemm_std.kernel.flops, rel_tol=1e-9)

    moe_decode = moe_operator(
        tokens=4, hidden_dim=4096, ffn_dim=14336, num_experts=8, top_k=2
    )
    moe_prefill = moe_operator(
        tokens=2048, hidden_dim=4096, ffn_dim=14336, num_experts=8, top_k=2, ep_size=4
    )
    assert moe_prefill.kernel.arithmetic_intensity > moe_decode.kernel.arithmetic_intensity
    assert moe_decode.metadata["expected_active_experts"] < moe_prefill.metadata["expected_active_experts"]


def test_memory_hierarchy_hbm_l2_sram_and_adversarial_validation() -> None:
    hierarchy = get_hierarchy_preset("h100_sxm_bf16")
    assert hierarchy.hbm_ridge_point > hierarchy.l2_ridge_point > hierarchy.sram_ridge_point

    # Decode GEMM is HBM-bound; large prefill GEMM is compute-bound.
    decode_res = analyze_memory_hierarchy(
        hierarchy, gemm_operator(m=8, n=4096, k=4096, name="decode")
    )
    prefill_res = analyze_memory_hierarchy(
        hierarchy, gemm_operator(m=4096, n=4096, k=4096, name="prefill")
    )
    assert decode_res.bottleneck == "hbm"
    assert prefill_res.bottleneck == "compute"
    assert len(decode_res.tiers) == 3

    # Explicit traffic that saturates SRAM while HBM and L2 are light.
    sram_kernel = KernelSpec(name="sram_heavy", flops=1e11, bytes_moved=1e7, measured_time_ms=0.2)
    sram_res = analyze_memory_hierarchy(
        hierarchy,
        sram_kernel,
        traffic=HierarchyTraffic(hbm_bytes=1e7, l2_bytes=2e7, sram_bytes=5e9),
        working_set_bytes=2e6,
    )
    assert sram_res.bottleneck == "sram"
    assert sram_res.roofline_utilization is not None
    assert sram_res.tiers[2].working_set_fits is True

    # Adversarial / invalid inputs
    with pytest.raises(ValueError):
        flash_attention_operator(batch=1, heads=32, kv_heads=5, seq_len=128, head_dim=64)
    with pytest.raises(ValueError):
        moe_operator(tokens=8, hidden_dim=1024, ffn_dim=4096, num_experts=4, top_k=5)
    with pytest.raises(ValueError):
        HierarchyTraffic(hbm_bytes=0.0, l2_bytes=0.0, sram_bytes=0.0)
    with pytest.raises(ValueError):
        MemoryHierarchySpec(
            hardware=get_hardware_preset("h100_sxm_bf16"),
            hbm=MemoryTierSpec("hbm", bandwidth_gbs=4000.0, capacity_mb=80_000.0),
            l2=MemoryTierSpec("l2", bandwidth_gbs=2000.0, capacity_mb=50.0),
            sram=MemoryTierSpec("sram", bandwidth_gbs=12_000.0, capacity_mb=33.0),
        )


def test_roofline_svg_plot_generation_and_xml_escaping() -> None:
    hierarchy = get_hierarchy_preset("h100_sxm_bf16")
    suite = build_operator_suite()
    results = [analyze_memory_hierarchy(hierarchy, op) for op in suite]
    # Add an adversarial kernel name containing XML special characters.
    evil_kernel = KernelSpec(name='<bad>&"kernel"', flops=5e11, bytes_moved=1e9)
    results.append(analyze_memory_hierarchy(hierarchy, evil_kernel))

    svg = render_roofline_svg(hierarchy, results, title="Test <Roofline> & Tiers")
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert "&lt;bad&gt;&amp;&quot;kernel&quot;" in svg
    assert "HBM ridge" in svg

    with pytest.raises(ValueError):
        render_roofline_svg(hierarchy, results, width=100, height=100)


def test_cli_bench_hierarchy_and_svg(capsys: pytest.CaptureFixture[str]) -> None:
    rc1 = main(["--bench", "--preset", "h100_sxm_bf16", "--bench-iterations", "20"])
    assert rc1 == 0
    receipt1 = json.loads(capsys.readouterr().out)
    assert receipt1["total_analyses"] == 20 * len(build_operator_suite())
    assert receipt1["elapsed_ms"] < 200.0
    assert receipt1["svg_valid"] is True
    assert receipt1["svg_bytes"] > 1000

    rc2 = main(["--bench", "--preset", "h100_sxm_bf16", "--bench-iterations", "20"])
    assert rc2 == 0
    receipt2 = json.loads(capsys.readouterr().out)
    assert receipt1["deterministic_digest"] == receipt2["deterministic_digest"]

    rc_hier = main(["--preset", "a100_sxm_bf16", "hierarchy"])
    assert rc_hier == 0
    hier_data = json.loads(capsys.readouterr().out)
    assert len(hier_data["results"]) == len(build_operator_suite())

    rc_svg = main(["--preset", "h100_sxm_bf16", "svg"])
    assert rc_svg == 0
    svg_out = capsys.readouterr().out
    assert ET.fromstring(svg_out).tag.endswith("svg")

