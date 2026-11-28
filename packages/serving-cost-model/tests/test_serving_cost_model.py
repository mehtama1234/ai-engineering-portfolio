"""Tests for serving_cost_model."""

from __future__ import annotations

import json
import math
from dataclasses import replace

import pytest

from serving_cost_model import (
    GpuClusterSpec,
    PricingComparison,
    TrafficProfile,
    __version__,
    calculate_unit_economics,
    compare_clusters,
    default_demo_scenario,
    find_break_even_rps,
    sweep_traffic_levels,
)
from serving_cost_model.cli import main as cli_main


def test_core_unit_economics_and_token_cost_attribution() -> None:
    cluster = GpuClusterSpec(
        gpu_type="H100-80GB",
        gpus_per_replica=4,
        hourly_gpu_cost_usd=3.0,
        decode_tokens_per_sec_per_replica=1000.0,
        prefill_tokens_per_sec_per_replica=10000.0,
        fixed_overhead_usd_per_hour=0.0,
    )
    traffic = TrafficProfile(
        avg_requests_per_sec=10.0,
        peak_to_avg_ratio=2.0,
        avg_input_tokens=1000.0,
        avg_output_tokens=200.0,
        target_utilization=0.75,
        min_replicas=1,
        headroom_buffer_ratio=0.10,
        autoscale_efficiency=0.5,
        hours_per_month=730.0,
    )
    pricing = PricingComparison(
        api_input_usd_per_1m=1.0,
        api_output_usd_per_1m=3.0,
        selling_price_usd_per_1m_blended=2.0,
    )

    report = calculate_unit_economics(cluster, traffic, pricing)

    # Per request: prefill=0.1s, decode=0.2s -> 0.3 replica-sec/req.
    # At 10 RPS -> raw_avg = 3.0 replicas; peak (20 RPS) -> raw_peak = 6.0 replicas.
    assert math.isclose(report.autoscaling.raw_avg_replica_demand, 3.0, rel_tol=1e-9)
    assert math.isclose(report.autoscaling.raw_peak_replica_demand, 6.0, rel_tol=1e-9)
    assert report.autoscaling.replicas_for_peak_slo == 8
    assert report.autoscaling.recommended_peak_replicas == 9

    assert report.cost_per_1m_input_tokens_usd is not None
    assert report.cost_per_1m_output_tokens_usd is not None
    assert report.cost_per_1m_blended_tokens_usd is not None
    # Decode takes 10x longer per token than prefill here, so $/1M output should be 10x $/1M input.
    assert math.isclose(
        report.cost_per_1m_output_tokens_usd / report.cost_per_1m_input_tokens_usd,
        10.0,
        rel_tol=1e-6,
    )
    assert math.isclose(
        report.autoscaling.avg_gpu_utilization + report.autoscaling.headroom_cost_share,
        1.0,
        rel_tol=1e-9,
    )
    assert report.gross_margin_pct is not None
    assert report.gross_margin_pct > 0.0
    assert __version__ == "0.1.0"


def test_autoscaling_efficiency_and_headroom_monotonicity() -> None:
    cluster, base_traffic, pricing = default_demo_scenario()
    static_report = calculate_unit_economics(
        cluster, replace(base_traffic, autoscale_efficiency=0.0), pricing
    )
    elastic_report = calculate_unit_economics(
        cluster, replace(base_traffic, autoscale_efficiency=1.0), pricing
    )
    high_headroom_report = calculate_unit_economics(
        cluster, replace(base_traffic, headroom_buffer_ratio=0.40), pricing
    )

    assert static_report.autoscaling.effective_avg_replicas == float(
        static_report.autoscaling.recommended_peak_replicas
    )
    assert (
        elastic_report.monthly_self_hosted_cost_usd
        < static_report.monthly_self_hosted_cost_usd
    )
    assert (
        elastic_report.autoscaling.avg_gpu_utilization
        > static_report.autoscaling.avg_gpu_utilization
    )
    assert (
        high_headroom_report.autoscaling.recommended_peak_replicas
        >= static_report.autoscaling.recommended_peak_replicas
    )


def test_break_even_rps_accuracy_and_unreachable_case() -> None:
    cluster, traffic, pricing = default_demo_scenario()
    be_rps = find_break_even_rps(cluster, traffic, pricing)
    assert be_rps is not None
    assert be_rps > 0.0

    # Just above break-even, self-hosting should be <= API cost; just below, API should be cheaper.
    above = calculate_unit_economics(
        cluster, replace(traffic, avg_requests_per_sec=be_rps * 1.01), pricing
    )
    below = calculate_unit_economics(
        cluster, replace(traffic, avg_requests_per_sec=be_rps * 0.99), pricing
    )
    assert above.monthly_savings_vs_api_usd is not None
    assert below.monthly_savings_vs_api_usd is not None
    assert above.monthly_savings_vs_api_usd >= 0.0
    assert below.monthly_savings_vs_api_usd <= 0.0

    # If external API is dirt-cheap (below marginal GPU cost), break-even must be None.
    cheap_api = PricingComparison(api_input_usd_per_1m=0.001, api_output_usd_per_1m=0.002)
    assert find_break_even_rps(cluster, traffic, cheap_api) is None


def test_zero_traffic_and_validation_edge_cases() -> None:
    cluster, traffic, pricing = default_demo_scenario()
    zero_report = calculate_unit_economics(
        cluster, replace(traffic, avg_requests_per_sec=0.0), pricing
    )
    assert zero_report.monthly_total_tokens == 0.0
    assert zero_report.cost_per_1m_blended_tokens_usd is None
    assert zero_report.autoscaling.avg_gpu_utilization == 0.0
    assert zero_report.autoscaling.headroom_cost_share == 1.0
    assert zero_report.autoscaling.recommended_peak_replicas == traffic.min_replicas

    with pytest.raises(ValueError, match="gpus_per_replica"):
        GpuClusterSpec("H100", 0, 3.0, 1000.0, 5000.0)
    with pytest.raises(ValueError, match="peak_to_avg_ratio"):
        TrafficProfile(10.0, 0.8, 500.0, 100.0)
    with pytest.raises(ValueError, match="target_utilization"):
        TrafficProfile(10.0, 2.0, 500.0, 100.0, target_utilization=1.2)
    with pytest.raises(ValueError, match="At least one"):
        TrafficProfile(10.0, 2.0, 0.0, 0.0)
    with pytest.raises(ValueError, match="non-empty"):
        compare_clusters([], traffic, pricing)


def test_compare_clusters_and_sweep() -> None:
    _, traffic, pricing = default_demo_scenario()
    h100 = GpuClusterSpec("H100-80GB", 4, 3.20, 1800.0, 14000.0)
    l40s = GpuClusterSpec("L40S-48GB", 4, 1.35, 950.0, 7500.0)

    ranked = compare_clusters([h100, l40s], traffic, pricing)
    assert len(ranked) == 2
    assert ranked[0]["monthly_self_hosted_cost_usd"] <= ranked[1]["monthly_self_hosted_cost_usd"]

    sweep = sweep_traffic_levels(h100, traffic, [2.0, 10.0, 30.0], pricing)
    assert [row["avg_requests_per_sec"] for row in sweep] == [2.0, 10.0, 30.0]
    assert (
        sweep[0]["report"]["cost_per_1m_blended_tokens_usd"]
        > sweep[2]["report"]["cost_per_1m_blended_tokens_usd"]
    )


def test_cli_demo_sweep_and_error_handling(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli_main(["--demo"])
    assert exit_code == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["gpu_type"] == "H100-80GB"
    assert "autoscaling" in data
    assert data["break_even_rps"] is not None

    sweep_code = cli_main(["--demo", "--sweep", "2,10,25"])
    assert sweep_code == 0
    sweep_data = json.loads(capsys.readouterr().out)
    assert sweep_data["mode"] == "sweep"
    assert len(sweep_data["results"]) == 3

    err_code = cli_main(["--peak-to-avg", "0.5"])
    assert err_code == 2
    err_data = json.loads(capsys.readouterr().err)
    assert "error" in err_data
