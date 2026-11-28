"""Tests for serving_cost_model."""

from __future__ import annotations

import json
import math
from dataclasses import replace

import pytest

from serving_cost_model import (
    CapacityPricingTier,
    GpuClusterSpec,
    PricingComparison,
    TrafficProfile,
    __version__,
    analyze_prefix_cache_sensitivity,
    build_diurnal_curve,
    calculate_unit_economics,
    compare_clusters,
    compute_break_even_frontier,
    default_demo_scenario,
    find_break_even_rps,
    run_benchmark,
    simulate_diurnal_24h,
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


def test_diurnal_24h_simulator_lag_and_validation() -> None:
    cluster, traffic, _ = default_demo_scenario()
    curve = build_diurnal_curve(peak_hour=14, trough_to_peak_ratio=0.25)
    assert len(curve) == 24
    assert math.isclose(sum(curve) / 24.0, 1.0, rel_tol=1e-9)

    lag0 = simulate_diurnal_24h(cluster, traffic, hourly_multipliers=curve, scale_down_lag_hours=0)
    lag3 = simulate_diurnal_24h(cluster, traffic, hourly_multipliers=curve, scale_down_lag_hours=3)
    cached = simulate_diurnal_24h(
        cluster, traffic, hourly_multipliers=curve, scale_down_lag_hours=1, prefix_cache_hit_rate=0.75
    )

    assert len(lag0.hours) == 24
    # Mean RPS across 24 hours must match traffic.avg_requests_per_sec.
    mean_rps = sum(h.rps for h in lag0.hours) / 24.0
    assert math.isclose(mean_rps, traffic.avg_requests_per_sec, rel_tol=1e-9)
    # Longer scale-down stabilization lag keeps replicas warm longer -> higher or equal cost.
    assert lag3.daily_cost_usd >= lag0.daily_cost_usd
    assert lag3.avg_active_replicas >= lag0.avg_active_replicas
    assert lag3.weighted_avg_utilization <= lag0.weighted_avg_utilization + 1e-9
    assert math.isclose(
        lag0.weighted_avg_utilization + lag0.idle_cost_share, 1.0, rel_tol=1e-9
    )
    assert cached.daily_cost_usd <= lag3.daily_cost_usd

    # Cyclic midnight wrap-around: peak at hour 23 should hold capacity into hour 0 with lag=1.
    midnight_spike = [0.2] * 23 + [10.0]
    wrap_report = simulate_diurnal_24h(
        cluster, traffic, hourly_multipliers=midnight_spike, scale_down_lag_hours=1
    )
    assert wrap_report.hours[0].active_replicas == wrap_report.hours[23].active_replicas

    # Adversarial validation cases.
    with pytest.raises(ValueError, match="24 entries"):
        simulate_diurnal_24h(cluster, traffic, hourly_multipliers=[1.0] * 12)
    with pytest.raises(ValueError, match="sum to > 0"):
        simulate_diurnal_24h(cluster, traffic, hourly_multipliers=[0.0] * 24)
    with pytest.raises(ValueError, match="scale_down_lag_hours"):
        simulate_diurnal_24h(cluster, traffic, scale_down_lag_hours=24)


def test_reserved_spot_serverless_break_even_frontier() -> None:
    cluster, traffic, pricing = default_demo_scenario()
    frontier = compute_break_even_frontier(
        cluster,
        traffic,
        pricing,
        rps_grid=(0.1, 0.5, 2.0, 10.0, 40.0),
    )
    assert len(frontier.points) == 5
    # At ultra-low RPS (0.1), serverless avoids idle GPU floor and must be cheapest.
    assert frontier.points[0].cheapest_tier == "serverless"
    # At high RPS (40.0), self-hosted (spot or reserved) must beat serverless.
    assert frontier.points[-1].cheapest_tier in {"spot", "reserved"}
    assert frontier.serverless_to_spot_break_even_rps is not None
    assert frontier.serverless_to_reserved_break_even_rps is not None
    assert frontier.serverless_to_spot_break_even_rps > 0.0

    # Flat traffic with high spot interruption overhead: reserved should beat spot.
    flat_traffic = replace(traffic, peak_to_avg_ratio=1.0, autoscale_efficiency=0.0)
    harsh_spot = CapacityPricingTier(
        reserved_discount=0.45,
        spot_discount=0.40,
        spot_interruption_overhead=0.25,
        spot_fallback_on_demand_share=0.20,
    )
    flat_frontier = compute_break_even_frontier(
        cluster, flat_traffic, pricing, rps_grid=(0.1, 20.0), tier_config=harsh_spot
    )
    assert flat_frontier.points[-1].cheapest_tier == "reserved"

    with pytest.raises(ValueError, match="reserved_discount"):
        CapacityPricingTier(reserved_discount=1.0)
    with pytest.raises(ValueError, match="non-empty"):
        compute_break_even_frontier(cluster, traffic, pricing, rps_grid=())


def test_prefix_cache_sensitivity_and_edge_cases() -> None:
    cluster, base_traffic, pricing = default_demo_scenario()
    # Prefill-heavy workload (4000 input tokens, 150 output tokens) amplifies prefix-cache gains.
    prefill_heavy = replace(
        base_traffic,
        avg_requests_per_sec=20.0,
        avg_input_tokens=4000.0,
        avg_output_tokens=150.0,
    )
    report = analyze_prefix_cache_sensitivity(
        cluster,
        prefill_heavy,
        hit_rates=(0.0, 0.5, 0.9, 1.0),
        prefill_compute_discount=1.0,
        pricing=pricing,
    )
    assert len(report.points) == 4
    # Blended $/1M tokens must decrease monotonically as hit rate rises.
    blended_costs = [p.cost_per_1m_blended_tokens_usd for p in report.points]
    assert all(c is not None for c in blended_costs)
    assert blended_costs[0] >= blended_costs[1] >= blended_costs[2] >= blended_costs[3]  # type: ignore[operator]
    assert report.max_blended_cost_reduction_pct > 15.0
    assert report.points[-1].effective_prefill_tokens_per_req == 0.0

    # Zero-traffic edge case should not crash or divide by zero.
    zero_report = analyze_prefix_cache_sensitivity(
        cluster, replace(prefill_heavy, avg_requests_per_sec=0.0), hit_rates=(0.0, 0.8)
    )
    assert zero_report.baseline_blended_cost_per_1m_usd is None
    assert zero_report.max_blended_cost_reduction_pct == 0.0

    with pytest.raises(ValueError, match="hit_rates"):
        analyze_prefix_cache_sensitivity(cluster, prefill_heavy, hit_rates=(1.2,))


def test_cli_bench_and_extension_modes(capsys: pytest.CaptureFixture[str]) -> None:
    code1 = cli_main(["--bench"])
    assert code1 == 0
    receipt1 = json.loads(capsys.readouterr().out)
    assert receipt1["mode"] == "bench"
    assert receipt1["scenarios"] == 40
    assert receipt1["simulated_hours"] == 960
    assert receipt1["elapsed_ms"] <= 200.0
    assert "checksum" in receipt1

    code2 = cli_main(["--bench"])
    assert code2 == 0
    receipt2 = json.loads(capsys.readouterr().out)
    assert receipt1["checksum"] == receipt2["checksum"]

    assert cli_main(["--demo", "--diurnal"]) == 0
    diurnal_out = json.loads(capsys.readouterr().out)
    assert diurnal_out["mode"] == "diurnal"
    assert len(diurnal_out["report"]["hours"]) == 24

    assert cli_main(["--demo", "--frontier"]) == 0
    frontier_out = json.loads(capsys.readouterr().out)
    assert frontier_out["mode"] == "frontier"
    assert len(frontier_out["report"]["points"]) == 10

    assert cli_main(["--demo", "--prefix-cache"]) == 0
    pc_out = json.loads(capsys.readouterr().out)
    assert pc_out["mode"] == "prefix_cache"
    assert len(pc_out["report"]["points"]) == 5

    # Direct API sanity check for run_benchmark validation.
    with pytest.raises(ValueError, match="scenarios"):
        run_benchmark(scenarios=0)
