"""Tests for tco_build_vs_buy."""

from __future__ import annotations

import json
import pytest

from tco_build_vs_buy import (
    DataLabelingPlan,
    EvalMaintenancePlan,
    Extended36mConfig,
    ExtendedOptionConfig,
    FinetunedOpenConfig,
    GpuDepreciationSchedule,
    HostedApiConfig,
    SelfHostedGpuConfig,
    StaffingPlan,
    StaffingRole,
    WorkloadProfile,
    compare_36m_tco,
    compare_tco,
    default_36m_workload,
    default_configs,
    default_self_hosted_ops,
    default_workload,
    find_crossover_volumes,
    run_benchmark,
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


def test_36m_engine_staffing_depreciation_labeling_and_evals() -> None:
    workload = default_36m_workload()
    report = compare_36m_tco(workload, Extended36mConfig())
    assert report.horizon_months == 36
    assert len(report.options) == 3

    for opt in report.options:
        assert len(opt.monthly_breakdown) == 36
        assert opt.total_staffing_cost > 0
        assert opt.total_data_labeling_cost > 0
        assert opt.total_eval_maintenance_cost > 0
        # NPV under positive discount rate must be strictly lower than nominal net TCO.
        assert 0 < opt.npv_cost < opt.net_tco
        # Year-3 staffing cost must exceed Year-1 due to 4% annual inflation.
        assert opt.monthly_breakdown[24].staffing_cost > opt.monthly_breakdown[0].staffing_cost

    gpu_opt = next(o for o in report.options if o.option_id == "self_hosted_gpu")
    assert gpu_opt.total_gpu_depreciation_cost > 0
    assert gpu_opt.salvage_value_credit > 0
    assert gpu_opt.net_tco == round(gpu_opt.total_cost - gpu_opt.salvage_value_credit, 2)

    # All three depreciation methods must sum exactly to depreciable base (capex - salvage).
    for method in ("straight_line", "double_declining", "sum_of_years_digits"):
        sched = GpuDepreciationSchedule(
            unit_capex_usd=40_000.0,
            useful_life_months=36,
            salvage_value_ratio=0.10,
            method=method,
        )
        curve = sched.unit_depreciation_curve()
        assert len(curve) == 36
        assert abs(sum(curve) - 36_000.0) < 1e-6
        if method in ("double_declining", "sum_of_years_digits"):
            assert curve[0] > curve[-1]


def test_crossover_volume_finder_matches_actual_tco_transitions() -> None:
    template = WorkloadProfile(
        monthly_requests=5_000_000,
        avg_input_tokens=1_200,
        avg_output_tokens=350,
        monthly_growth_rate=0.03,
        peak_to_average_ratio=2.5,
        horizon_months=36,
    )
    cfg = Extended36mConfig()
    cross_report = find_crossover_volumes(
        template_workload=template,
        config=cfg,
        min_monthly_requests=50_000,
        max_monthly_requests=120_000_000,
    )
    assert len(cross_report.crossovers) == 3
    assert len(cross_report.winning_bands) >= 2
    # Low volume should favor hosted_api; highest band should favor self_hosted_gpu.
    assert cross_report.winning_bands[0].recommended_option == "hosted_api"
    assert cross_report.winning_bands[-1].recommended_option == "self_hosted_gpu"

    for c in cross_report.crossovers:
        if c.crossover_monthly_requests is not None:
            assert c.challenger_cost_at_crossover is not None
            assert c.baseline_cost_at_crossover is not None
            assert c.challenger_cost_at_crossover <= c.baseline_cost_at_crossover
            # At one request below the crossover, baseline must still be strictly cheaper.
            below_wl = WorkloadProfile(
                monthly_requests=max(1, c.crossover_monthly_requests - 1),
                avg_input_tokens=template.avg_input_tokens,
                avg_output_tokens=template.avg_output_tokens,
                monthly_growth_rate=template.monthly_growth_rate,
                peak_to_average_ratio=template.peak_to_average_ratio,
                horizon_months=template.horizon_months,
            )
            below_report = compare_36m_tco(below_wl, cfg)
            by_id = {o.option_id: o.net_tco for o in below_report.options}
            assert by_id[c.baseline_option] < by_id[c.challenger_option]


def test_36m_edge_and_adversarial_inputs() -> None:
    with pytest.raises(ValueError, match="title"):
        StaffingRole(title="   ", fte=1.0, annual_fully_loaded_usd=200_000.0)
    with pytest.raises(ValueError, match="unsupported depreciation method"):
        GpuDepreciationSchedule(method="invalid_method")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="salvage_value_ratio"):
        GpuDepreciationSchedule(salvage_value_ratio=1.2)
    with pytest.raises(ValueError, match="sampled_request_rate"):
        DataLabelingPlan(sampled_request_rate=-0.01)
    with pytest.raises(ValueError, match="drift_audit_cadence_months"):
        EvalMaintenancePlan(drift_audit_cadence_months=-1)
    with pytest.raises(ValueError, match="max_monthly_requests"):
        find_crossover_volumes(
            default_36m_workload(),
            min_monthly_requests=100_000,
            max_monthly_requests=50_000,
        )

    # Zero-capex cloud fallback GPU schedule with salvage disabled should produce 0 depreciation and 0 salvage.
    self_ops = default_self_hosted_ops()
    cloud_only_cfg = Extended36mConfig(
        self_hosted_ops=ExtendedOptionConfig(
            staffing=StaffingPlan(roles=self_ops.staffing.roles),
            data_labeling=self_ops.data_labeling,
            eval_maintenance=self_ops.eval_maintenance,
            gpu_depreciation=GpuDepreciationSchedule(
                unit_capex_usd=0.0,
                cloud_fallback_hourly_rate=3.50,
                monthly_power_and_colo_per_gpu=0.0,
            ),
        ),
        include_salvage_credit=False,
        annual_discount_rate=0.0,
    )
    report = compare_36m_tco(default_36m_workload(), cloud_only_cfg)
    gpu_opt = next(o for o in report.options if o.option_id == "self_hosted_gpu")
    assert gpu_opt.total_gpu_depreciation_cost == 0.0
    assert gpu_opt.salvage_value_credit == 0.0
    assert gpu_opt.npv_cost == gpu_opt.net_tco


def test_cli_bench_and_mode_36m(capsys: pytest.CaptureFixture[str]) -> None:
    rc1 = main(["--bench"])
    assert rc1 == 0
    out1 = json.loads(capsys.readouterr().out)

    rc2 = main(["--bench"])
    assert rc2 == 0
    out2 = json.loads(capsys.readouterr().out)

    assert out1["benchmark"] == "tco_build_vs_buy_36m_engine"
    assert out1["scenarios_evaluated"] > 0
    assert out1["crossover_searches_completed"] >= 1
    assert out1["elapsed_ms"] < 200.0
    assert out1["deterministic_checksum"] == out2["deterministic_checksum"]

    rc3 = main(["--mode-36m", "--demo", "--compact"])
    assert rc3 == 0
    out3 = json.loads(capsys.readouterr().out)
    assert out3["horizon_months"] == 36
    assert "crossover_volumes" in out3
    assert "monthly_breakdown" not in out3["options"][0]
    assert run_benchmark(iterations=1)["scenarios_evaluated"] == 12
