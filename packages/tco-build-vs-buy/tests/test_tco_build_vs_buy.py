"""Tests for tco_build_vs_buy."""

from __future__ import annotations

import json
import pytest

from tco_build_vs_buy import (
    FinetunedOpenConfig,
    HostedApiConfig,
    SelfHostedGpuConfig,
    WorkloadProfile,
    compare_tco,
    default_configs,
    default_workload,
)
from tco_build_vs_buy.cli import main


def test_low_volume_favors_hosted_api() -> None:
    workload = WorkloadProfile(
        monthly_requests=250_000,
        avg_input_tokens=800,
        avg_output_tokens=200,
        monthly_growth_rate=0.02,
    )
    report = compare_tco(workload)
    assert report.recommended_option == "hosted_api"
    assert report.savings_vs_runner_up > 0
    assert len(report.options) == 3
    for opt in report.options:
        assert len(opt.monthly_breakdown) == 12
        assert opt.total_cost == opt.monthly_breakdown[-1].cumulative_cost


def test_high_volume_favors_self_hosted_gpu_with_capacity_scaling() -> None:
    workload = WorkloadProfile(
        monthly_requests=35_000_000,
        avg_input_tokens=1_500,
        avg_output_tokens=400,
        monthly_growth_rate=0.08,
        peak_to_average_ratio=3.0,
    )
    report = compare_tco(workload)
    assert report.recommended_option == "self_hosted_gpu"
    self_hosted_opt = next(o for o in report.options if o.option_id == "self_hosted_gpu")
    assert self_hosted_opt.peak_gpus_required > 2
    # GPU requirements must be non-decreasing under positive traffic growth.
    gpu_series = [pt.gpus_required for pt in self_hosted_opt.monthly_breakdown]
    assert gpu_series == sorted(gpu_series)
    # Crossover against hosted_api should happen within the 12-month horizon.
    api_vs_gpu = next(
        c
        for c in report.crossovers
        if c.baseline_option == "hosted_api" and c.challenger_option == "self_hosted_gpu"
    )
    assert api_vs_gpu.cumulative_crossover_month is not None
    assert 1 <= api_vs_gpu.cumulative_crossover_month <= 12
    assert api_vs_gpu.horizon_savings > 0


def test_capex_amortization_and_retrain_schedule() -> None:
    workload = WorkloadProfile(
        monthly_requests=2_000_000,
        avg_input_tokens=1_000,
        avg_output_tokens=250,
        monthly_growth_rate=0.0,
        horizon_months=12,
    )
    finetuned_cfg = FinetunedOpenConfig(
        upfront_data_and_training_cost=20_000.0,
        retrain_cadence_months=4,
        retrain_cost_per_cycle=5_000.0,
    )
    gpu_cfg = SelfHostedGpuConfig(
        gpu_hourly_rate=0.0,
        gpu_capex_per_unit=36_000.0,
        capex_amortization_months=36,
        monthly_power_and_colo_per_gpu=200.0,
        min_gpus=2,
    )
    report = compare_tco(workload, finetuned=finetuned_cfg, self_hosted=gpu_cfg)
    ft_opt = next(o for o in report.options if o.option_id == "finetuned_open")
    # Retrain fires on months 5 and 9 (every 4 months after month 1).
    retrain_months = [
        pt.month for pt in ft_opt.monthly_breakdown if pt.month > 1 and pt.one_time_or_retrain_cost > 0
    ]
    assert retrain_months == [5, 9]

    gpu_opt = next(o for o in report.options if o.option_id == "self_hosted_gpu")
    # 36,000 / 36 + 200 = 1,200 per GPU per month; with min_gpus=2 -> 2,400/mo variable cost.
    assert gpu_opt.monthly_breakdown[0].variable_cost == 2400.0


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="monthly_requests"):
        WorkloadProfile(monthly_requests=0, avg_input_tokens=100, avg_output_tokens=50)
    with pytest.raises(ValueError, match="peak_to_average_ratio"):
        WorkloadProfile(
            monthly_requests=1000,
            avg_input_tokens=100,
            avg_output_tokens=50,
            peak_to_average_ratio=0.5,
        )
    with pytest.raises(ValueError, match="cache_hit_rate"):
        HostedApiConfig(cache_hit_rate=1.5)
    with pytest.raises(ValueError, match="target_utilization"):
        SelfHostedGpuConfig(target_utilization=0.0)


def test_sensitivity_sweep_orders_totals_deterministically() -> None:
    workload = default_workload()
    hosted, finetuned, self_hosted = default_configs()
    report_a = compare_tco(workload, hosted, finetuned, self_hosted)
    report_b = compare_tco(workload, hosted, finetuned, self_hosted)
    assert report_a.to_dict() == report_b.to_dict()
    assert len(report_a.sensitivity) == 5
    # Higher traffic multipliers must produce strictly higher hosted API costs.
    api_costs = [pt.option_totals["hosted_api"] for pt in report_a.sensitivity]
    assert api_costs == sorted(api_costs)
    assert api_costs[0] < api_costs[-1]


def test_cli_demo_and_error_handling(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--demo", "--compact"])
    assert exit_code == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["horizon_months"] == 12
    assert data["recommended_option"] in {"hosted_api", "finetuned_open", "self_hosted_gpu"}
    assert "monthly_breakdown" not in data["options"][0]

    bad_exit = main(["--monthly-requests", "-10"])
    assert bad_exit == 2
    err_captured = capsys.readouterr()
    err_data = json.loads(err_captured.err)
    assert "error" in err_data
