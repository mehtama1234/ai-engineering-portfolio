"""36-month TCO engine with staffing, GPU depreciation, data-labeling, eval-maintenance, and crossover-volume finder."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
import time
from typing import Any, Literal

from .core import (
    HOURS_PER_MONTH,
    SECONDS_PER_MONTH,
    FinetunedOpenConfig,
    HostedApiConfig,
    SelfHostedGpuConfig,
    WorkloadProfile,
    _round2,
    _round4,
    _validate_non_negative,
    _validate_positive,
    _validate_unit_interval,
)

DepreciationMethod = Literal["straight_line", "double_declining", "sum_of_years_digits"]
OptionId = Literal["hosted_api", "finetuned_open", "self_hosted_gpu"]


@dataclass(frozen=True)
class StaffingRole:
    """Single engineering or operations role contributing to monthly staffing TCO."""

    title: str
    fte: float
    annual_fully_loaded_usd: float
    annual_inflation_rate: float = 0.04
    start_month: int = 1
    extra_fte_per_n_gpus: int = 0
    extra_fte_step: float = 0.0

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("title must be non-empty")
        _validate_non_negative("fte", self.fte)
        _validate_non_negative("annual_fully_loaded_usd", self.annual_fully_loaded_usd)
        if not math.isfinite(self.annual_inflation_rate) or self.annual_inflation_rate <= -1.0:
            raise ValueError("annual_inflation_rate must be > -1.0")
        if self.start_month < 1:
            raise ValueError("start_month must be >= 1")
        if self.extra_fte_per_n_gpus < 0:
            raise ValueError("extra_fte_per_n_gpus must be >= 0")
        _validate_non_negative("extra_fte_step", self.extra_fte_step)

    def active_fte(self, month: int, active_gpus: int = 0) -> float:
        if month < self.start_month:
            return 0.0
        scaled = 0.0
        if self.extra_fte_per_n_gpus > 0 and self.extra_fte_step > 0.0 and active_gpus > 0:
            scaled = (active_gpus // self.extra_fte_per_n_gpus) * self.extra_fte_step
        return self.fte + scaled

    def monthly_cost(self, month: int, active_gpus: int = 0) -> float:
        fte_now = self.active_fte(month, active_gpus=active_gpus)
        if fte_now <= 0.0:
            return 0.0
        year_index = (month - 1) // 12
        annual_comp = self.annual_fully_loaded_usd * ((1.0 + self.annual_inflation_rate) ** year_index)
        return (annual_comp / 12.0) * fte_now


@dataclass(frozen=True)
class StaffingPlan:
    """Team staffing allocation over the evaluation horizon."""

    roles: tuple[StaffingRole, ...] = ()

    def monthly_cost_and_fte(self, month: int, active_gpus: int = 0) -> tuple[float, float]:
        total_cost = 0.0
        total_fte = 0.0
        for role in self.roles:
            total_fte += role.active_fte(month, active_gpus=active_gpus)
            total_cost += role.monthly_cost(month, active_gpus=active_gpus)
        return total_cost, total_fte


@dataclass(frozen=True)
class GpuDepreciationSchedule:
    """Hardware GPU depreciation, colocation, warranty, and salvage model."""

    unit_capex_usd: float = 32_000.0
    useful_life_months: int = 36
    salvage_value_ratio: float = 0.15
    method: DepreciationMethod = "double_declining"
    monthly_power_and_colo_per_gpu: float = 380.0
    annual_warranty_and_spares_rate: float = 0.08
    cloud_fallback_hourly_rate: float = 0.0

    def __post_init__(self) -> None:
        _validate_non_negative("unit_capex_usd", self.unit_capex_usd)
        if self.useful_life_months < 1:
            raise ValueError("useful_life_months must be >= 1")
        _validate_unit_interval("salvage_value_ratio", self.salvage_value_ratio)
        if self.method not in ("straight_line", "double_declining", "sum_of_years_digits"):
            raise ValueError(f"unsupported depreciation method: {self.method!r}")
        _validate_non_negative("monthly_power_and_colo_per_gpu", self.monthly_power_and_colo_per_gpu)
        _validate_non_negative("annual_warranty_and_spares_rate", self.annual_warranty_and_spares_rate)
        _validate_non_negative("cloud_fallback_hourly_rate", self.cloud_fallback_hourly_rate)

    def unit_salvage_value(self) -> float:
        return self.unit_capex_usd * self.salvage_value_ratio

    def unit_depreciation_curve(self) -> list[float]:
        """Return monthly depreciation expense for 1 GPU over useful_life_months."""
        n = self.useful_life_months
        if self.unit_capex_usd <= 0.0:
            return [0.0] * n
        salvage = self.unit_salvage_value()
        depreciable = max(0.0, self.unit_capex_usd - salvage)
        if depreciable == 0.0:
            return [0.0] * n

        if self.method == "straight_line":
            per_month = depreciable / n
            return [per_month] * n

        if self.method == "sum_of_years_digits":
            denom = n * (n + 1) / 2.0
            return [depreciable * ((n - idx) / denom) for idx in range(n)]

        # Double-declining balance with switch to straight-line so book value reaches salvage cleanly.
        book = self.unit_capex_usd
        rate = 2.0 / n
        curve: list[float] = []
        for idx in range(n):
            remaining_months = n - idx
            remaining_dep = max(0.0, book - salvage)
            if remaining_dep <= 0.0:
                curve.append(0.0)
                continue
            ddb = book * rate
            sl = remaining_dep / remaining_months
            dep = max(ddb, sl)
            dep = min(dep, remaining_dep)
            book -= dep
            curve.append(dep)
        return curve

    def monthly_operating_overhead_per_gpu(self) -> float:
        """Power, colocation, warranty/spares, or cloud rental if capex is 0."""
        if self.unit_capex_usd <= 0.0:
            return (
                self.cloud_fallback_hourly_rate * HOURS_PER_MONTH
                + self.monthly_power_and_colo_per_gpu
            )
        warranty = (self.unit_capex_usd * self.annual_warranty_and_spares_rate) / 12.0
        return self.monthly_power_and_colo_per_gpu + warranty


@dataclass(frozen=True)
class DataLabelingPlan:
    """Initial dataset curation and continuous human/active-learning labeling costs."""

    initial_examples: int = 10_000
    cost_per_example_usd: float = 1.25
    monthly_base_examples: int = 1_500
    sampled_request_rate: float = 0.0001
    monthly_max_examples: int = 25_000
    qa_review_overhead_ratio: float = 0.20

    def __post_init__(self) -> None:
        if self.initial_examples < 0:
            raise ValueError("initial_examples must be >= 0")
        _validate_non_negative("cost_per_example_usd", self.cost_per_example_usd)
        if self.monthly_base_examples < 0:
            raise ValueError("monthly_base_examples must be >= 0")
        _validate_unit_interval("sampled_request_rate", self.sampled_request_rate)
        if self.monthly_max_examples < 0:
            raise ValueError("monthly_max_examples must be >= 0")
        _validate_non_negative("qa_review_overhead_ratio", self.qa_review_overhead_ratio)

    def monthly_cost(self, month: int, monthly_requests: int) -> float:
        qa_mult = 1.0 + self.qa_review_overhead_ratio
        cost = 0.0
        if month == 1 and self.initial_examples > 0:
            cost += self.initial_examples * self.cost_per_example_usd * qa_mult
        sampled = int(round(monthly_requests * self.sampled_request_rate))
        ongoing_examples = self.monthly_base_examples + sampled
        if self.monthly_max_examples > 0:
            ongoing_examples = min(ongoing_examples, self.monthly_max_examples)
        cost += ongoing_examples * self.cost_per_example_usd * qa_mult
        return cost


@dataclass(frozen=True)
class EvalMaintenancePlan:
    """Continuous evaluation harness, LLM-judge/human grading, drift audits, and model upgrades."""

    monthly_eval_runs: int = 4
    eval_examples_per_run: int = 2_000
    cost_per_1k_eval_examples_usd: float = 18.0
    monthly_harness_infra_usd: float = 1_200.0
    drift_audit_cadence_months: int = 3
    drift_audit_cost_usd: float = 3_500.0
    upgrade_cadence_months: int = 12
    upgrade_migration_cost_usd: float = 8_000.0

    def __post_init__(self) -> None:
        if self.monthly_eval_runs < 0:
            raise ValueError("monthly_eval_runs must be >= 0")
        if self.eval_examples_per_run < 0:
            raise ValueError("eval_examples_per_run must be >= 0")
        _validate_non_negative("cost_per_1k_eval_examples_usd", self.cost_per_1k_eval_examples_usd)
        _validate_non_negative("monthly_harness_infra_usd", self.monthly_harness_infra_usd)
        if self.drift_audit_cadence_months < 0:
            raise ValueError("drift_audit_cadence_months must be >= 0")
        _validate_non_negative("drift_audit_cost_usd", self.drift_audit_cost_usd)
        if self.upgrade_cadence_months < 0:
            raise ValueError("upgrade_cadence_months must be >= 0")
        _validate_non_negative("upgrade_migration_cost_usd", self.upgrade_migration_cost_usd)

    def monthly_cost(self, month: int) -> float:
        eval_volume = self.monthly_eval_runs * self.eval_examples_per_run
        recurring = (
            (eval_volume / 1_000.0) * self.cost_per_1k_eval_examples_usd
            + self.monthly_harness_infra_usd
        )
        periodic = 0.0
        if (
            self.drift_audit_cadence_months > 0
            and month > 1
            and (month - 1) % self.drift_audit_cadence_months == 0
        ):
            periodic += self.drift_audit_cost_usd
        if (
            self.upgrade_cadence_months > 0
            and month > 1
            and (month - 1) % self.upgrade_cadence_months == 0
        ):
            periodic += self.upgrade_migration_cost_usd
        return recurring + periodic


@dataclass(frozen=True)
class ExtendedOptionConfig:
    """Bundled 36-month operational configuration for a single deployment option."""

    staffing: StaffingPlan
    data_labeling: DataLabelingPlan
    eval_maintenance: EvalMaintenancePlan
    gpu_depreciation: GpuDepreciationSchedule | None = None


@dataclass(frozen=True)
class Extended36mConfig:
    """Complete 36-month TCO configuration across all three deployment options."""

    hosted_api: HostedApiConfig = field(default_factory=HostedApiConfig)
    finetuned_open: FinetunedOpenConfig = field(default_factory=FinetunedOpenConfig)
    self_hosted_gpu: SelfHostedGpuConfig = field(default_factory=SelfHostedGpuConfig)
    hosted_ops: ExtendedOptionConfig = field(default_factory=lambda: default_hosted_ops())
    finetuned_ops: ExtendedOptionConfig = field(default_factory=lambda: default_finetuned_ops())
    self_hosted_ops: ExtendedOptionConfig = field(default_factory=lambda: default_self_hosted_ops())
    annual_discount_rate: float = 0.08
    include_salvage_credit: bool = True

    def __post_init__(self) -> None:
        if not math.isfinite(self.annual_discount_rate) or self.annual_discount_rate < 0.0:
            raise ValueError("annual_discount_rate must be finite and >= 0.0")


def default_hosted_ops() -> ExtendedOptionConfig:
    return ExtendedOptionConfig(
        staffing=StaffingPlan(
            roles=(
                StaffingRole(
                    title="Applied AI Engineer",
                    fte=0.35,
                    annual_fully_loaded_usd=215_000.0,
                ),
            )
        ),
        data_labeling=DataLabelingPlan(
            initial_examples=1_000,
            cost_per_example_usd=1.00,
            monthly_base_examples=250,
            sampled_request_rate=0.0,
            monthly_max_examples=2_000,
            qa_review_overhead_ratio=0.15,
        ),
        eval_maintenance=EvalMaintenancePlan(
            monthly_eval_runs=4,
            eval_examples_per_run=1_000,
            cost_per_1k_eval_examples_usd=14.0,
            monthly_harness_infra_usd=600.0,
            drift_audit_cadence_months=3,
            drift_audit_cost_usd=2_000.0,
            upgrade_cadence_months=12,
            upgrade_migration_cost_usd=6_000.0,
        ),
    )


def default_finetuned_ops() -> ExtendedOptionConfig:
    return ExtendedOptionConfig(
        staffing=StaffingPlan(
            roles=(
                StaffingRole(
                    title="ML Engineer (Training & Eval)",
                    fte=0.75,
                    annual_fully_loaded_usd=230_000.0,
                ),
                StaffingRole(
                    title="Data / Evaluation Engineer",
                    fte=0.35,
                    annual_fully_loaded_usd=185_000.0,
                ),
            )
        ),
        data_labeling=DataLabelingPlan(
            initial_examples=15_000,
            cost_per_example_usd=1.30,
            monthly_base_examples=1_500,
            sampled_request_rate=0.00005,
            monthly_max_examples=12_000,
            qa_review_overhead_ratio=0.20,
        ),
        eval_maintenance=EvalMaintenancePlan(
            monthly_eval_runs=6,
            eval_examples_per_run=2_000,
            cost_per_1k_eval_examples_usd=16.0,
            monthly_harness_infra_usd=1_500.0,
            drift_audit_cadence_months=3,
            drift_audit_cost_usd=4_000.0,
            upgrade_cadence_months=12,
            upgrade_migration_cost_usd=12_000.0,
        ),
    )


def default_self_hosted_ops() -> ExtendedOptionConfig:
    return ExtendedOptionConfig(
        staffing=StaffingPlan(
            roles=(
                StaffingRole(
                    title="ML Systems / Inference Engineer",
                    fte=1.25,
                    annual_fully_loaded_usd=245_000.0,
                    extra_fte_per_n_gpus=16,
                    extra_fte_step=0.25,
                ),
                StaffingRole(
                    title="SRE / GPU Platform Engineer",
                    fte=0.75,
                    annual_fully_loaded_usd=220_000.0,
                    extra_fte_per_n_gpus=16,
                    extra_fte_step=0.25,
                ),
            )
        ),
        data_labeling=DataLabelingPlan(
            initial_examples=12_000,
            cost_per_example_usd=1.25,
            monthly_base_examples=1_000,
            sampled_request_rate=0.00003,
            monthly_max_examples=10_000,
            qa_review_overhead_ratio=0.20,
        ),
        eval_maintenance=EvalMaintenancePlan(
            monthly_eval_runs=6,
            eval_examples_per_run=2_000,
            cost_per_1k_eval_examples_usd=15.0,
            monthly_harness_infra_usd=1_800.0,
            drift_audit_cadence_months=3,
            drift_audit_cost_usd=4_500.0,
            upgrade_cadence_months=12,
            upgrade_migration_cost_usd=15_000.0,
        ),
        gpu_depreciation=GpuDepreciationSchedule(
            unit_capex_usd=32_000.0,
            useful_life_months=36,
            salvage_value_ratio=0.15,
            method="double_declining",
            monthly_power_and_colo_per_gpu=380.0,
            annual_warranty_and_spares_rate=0.08,
        ),
    )


def default_36m_workload() -> WorkloadProfile:
    """Return a representative 36-month enterprise production workload."""
    return WorkloadProfile(
        monthly_requests=6_000_000,
        avg_input_tokens=1_200,
        avg_output_tokens=350,
        monthly_growth_rate=0.04,
        peak_to_average_ratio=2.5,
        horizon_months=36,
    )


@dataclass(frozen=True)
class DetailedMonthlyCostPoint:
    """Single-month itemized cost breakdown for the 36-month TCO engine."""

    month: int
    requests: int
    total_tokens: int
    compute_or_token_cost: float
    staffing_cost: float
    gpu_depreciation_cost: float
    data_labeling_cost: float
    eval_maintenance_cost: float
    infra_and_retrain_cost: float
    total_cost: float
    cumulative_cost: float
    discounted_cumulative_cost: float
    gpus_active: int
    gpus_added: int
    active_fte: float


@dataclass(frozen=True)
class ExtendedOptionSummary:
    """36-month (or custom horizon) itemized TCO rollup for one option."""

    option_id: OptionId
    label: str
    horizon_months: int
    total_cost: float
    salvage_value_credit: float
    net_tco: float
    npv_cost: float
    total_compute_or_token_cost: float
    total_staffing_cost: float
    total_gpu_depreciation_cost: float
    total_data_labeling_cost: float
    total_eval_maintenance_cost: float
    total_infra_and_retrain_cost: float
    total_requests: int
    total_tokens: int
    effective_cost_per_million_tokens: float
    effective_cost_per_1k_requests: float
    peak_gpus: int
    peak_fte: float
    monthly_breakdown: list[DetailedMonthlyCostPoint]


@dataclass(frozen=True)
class VolumeCrossoverPoint:
    """Pairwise monthly-request crossover volume over the full evaluation horizon."""

    baseline_option: OptionId
    challenger_option: OptionId
    crossover_monthly_requests: int | None
    baseline_cost_at_crossover: float | None
    challenger_cost_at_crossover: float | None
    always_cheaper: OptionId | None


@dataclass(frozen=True)
class VolumeBand:
    """Contiguous month-1 request volume band where a single option minimizes TCO."""

    min_monthly_requests: int
    max_monthly_requests: int | None
    recommended_option: OptionId


@dataclass(frozen=True)
class CrossoverVolumeReport:
    """Pairwise crossover volumes and winning volume bands across all three options."""

    horizon_months: int
    avg_input_tokens: int
    avg_output_tokens: int
    monthly_growth_rate: float
    crossovers: list[VolumeCrossoverPoint]
    winning_bands: list[VolumeBand]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Extended36mReport:
    """Full 36-month TCO comparison report with staffing, depreciation, labeling, evals, and crossovers."""

    horizon_months: int
    recommended_option: OptionId
    savings_vs_runner_up: float
    savings_vs_most_expensive: float
    annual_discount_rate: float
    workload: dict[str, Any]
    options: list[ExtendedOptionSummary]
    crossover_volumes: CrossoverVolumeReport

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _discount_factor(annual_rate: float, month: int) -> float:
    if annual_rate <= 0.0:
        return 1.0
    monthly_rate = (1.0 + annual_rate) ** (1.0 / 12.0) - 1.0
    return 1.0 / ((1.0 + monthly_rate) ** (month - 1))


def _evaluate_option_36m(
    option_id: OptionId,
    workload: WorkloadProfile,
    cfg: Extended36mConfig,
    include_breakdown: bool = True,
) -> ExtendedOptionSummary:
    horizon = workload.horizon_months
    points: list[DetailedMonthlyCostPoint] = []
    cumulative = 0.0
    npv_cumulative = 0.0

    tot_compute = 0.0
    tot_staff = 0.0
    tot_dep = 0.0
    tot_label = 0.0
    tot_eval = 0.0
    tot_infra = 0.0
    tot_reqs = 0
    tot_toks = 0
    peak_gpus = 0
    peak_fte = 0.0
    salvage_credit = 0.0

    # Track GPU purchase cohorts for self-hosted depreciation: list of (purchase_month, count).
    gpu_cohorts: list[tuple[int, int]] = []
    unit_dep_curve: list[float] = []
    gpu_sched: GpuDepreciationSchedule | None = None
    if option_id == "self_hosted_gpu":
        gpu_sched = cfg.self_hosted_ops.gpu_depreciation or GpuDepreciationSchedule()
        unit_dep_curve = gpu_sched.unit_depreciation_curve()

    ops_map: dict[OptionId, ExtendedOptionConfig] = {
        "hosted_api": cfg.hosted_ops,
        "finetuned_open": cfg.finetuned_ops,
        "self_hosted_gpu": cfg.self_hosted_ops,
    }
    label_map: dict[OptionId, str] = {
        "hosted_api": "Hosted Frontier API",
        "finetuned_open": "Fine-Tuned Open Model",
        "self_hosted_gpu": "Self-Hosted GPU Cluster",
    }
    ops = ops_map[option_id]

    eff_input_rate = cfg.hosted_api.effective_input_rate()
    active_gpus = 0

    for month in range(1, horizon + 1):
        reqs = workload.requests_in_month(month)
        in_toks = reqs * workload.avg_input_tokens
        out_toks = reqs * workload.avg_output_tokens
        month_toks = in_toks + out_toks
        gpus_added = 0
        dep_cost = 0.0

        if option_id == "hosted_api":
            compute_cost = (in_toks / 1_000_000.0) * eff_input_rate + (
                out_toks / 1_000_000.0
            ) * cfg.hosted_api.output_cost_per_million
            infra_cost = cfg.hosted_api.monthly_platform_fee + (
                cfg.hosted_api.upfront_integration_cost if month == 1 else 0.0
            )
            active_gpus = 0
        elif option_id == "finetuned_open":
            compute_cost = (in_toks / 1_000_000.0) * cfg.finetuned_open.input_cost_per_million + (
                out_toks / 1_000_000.0
            ) * cfg.finetuned_open.output_cost_per_million
            infra_cost = cfg.finetuned_open.monthly_eval_and_tooling_cost
            if month == 1:
                infra_cost += cfg.finetuned_open.upfront_data_and_training_cost
            elif (
                cfg.finetuned_open.retrain_cadence_months > 0
                and (month - 1) % cfg.finetuned_open.retrain_cadence_months == 0
            ):
                infra_cost += cfg.finetuned_open.retrain_cost_per_cycle
            active_gpus = 0
        else:
            assert gpu_sched is not None
            needed_gpus = cfg.self_hosted_gpu.required_gpus(
                month_toks, workload.peak_to_average_ratio
            )
            # Owned hardware fleets scale monotonically up; cloud-only fleets can right-size.
            if gpu_sched.unit_capex_usd > 0.0:
                if needed_gpus > active_gpus:
                    gpus_added = needed_gpus - active_gpus
                    gpu_cohorts.append((month, gpus_added))
                    active_gpus = needed_gpus
                for cohort_month, cohort_count in gpu_cohorts:
                    age_idx = month - cohort_month
                    if 0 <= age_idx < len(unit_dep_curve):
                        dep_cost += cohort_count * unit_dep_curve[age_idx]
            else:
                active_gpus = needed_gpus

            compute_cost = active_gpus * gpu_sched.monthly_operating_overhead_per_gpu()
            infra_cost = cfg.self_hosted_gpu.monthly_infra_overhead_cost + (
                cfg.self_hosted_gpu.upfront_cluster_setup_cost if month == 1 else 0.0
            )

        staff_cost, fte_now = ops.staffing.monthly_cost_and_fte(month, active_gpus=active_gpus)
        label_cost = ops.data_labeling.monthly_cost(month, reqs)
        eval_cost = ops.eval_maintenance.monthly_cost(month)

        month_total = compute_cost + staff_cost + dep_cost + label_cost + eval_cost + infra_cost
        cumulative += month_total
        npv_cumulative += month_total * _discount_factor(cfg.annual_discount_rate, month)

        tot_compute += compute_cost
        tot_staff += staff_cost
        tot_dep += dep_cost
        tot_label += label_cost
        tot_eval += eval_cost
        tot_infra += infra_cost
        tot_reqs += reqs
        tot_toks += month_toks
        peak_gpus = max(peak_gpus, active_gpus)
        peak_fte = max(peak_fte, fte_now)

        if include_breakdown:
            points.append(
                DetailedMonthlyCostPoint(
                    month=month,
                    requests=reqs,
                    total_tokens=month_toks,
                    compute_or_token_cost=_round2(compute_cost),
                    staffing_cost=_round2(staff_cost),
                    gpu_depreciation_cost=_round2(dep_cost),
                    data_labeling_cost=_round2(label_cost),
                    eval_maintenance_cost=_round2(eval_cost),
                    infra_and_retrain_cost=_round2(infra_cost),
                    total_cost=_round2(month_total),
                    cumulative_cost=_round2(cumulative),
                    discounted_cumulative_cost=_round2(npv_cumulative),
                    gpus_active=active_gpus,
                    gpus_added=gpus_added,
                    active_fte=_round4(fte_now),
                )
            )

    if option_id == "self_hosted_gpu" and gpu_sched is not None and gpu_sched.unit_capex_usd > 0.0:
        if cfg.include_salvage_credit:
            for cohort_month, cohort_count in gpu_cohorts:
                months_elapsed = horizon - cohort_month + 1
                if months_elapsed >= gpu_sched.useful_life_months:
                    salvage_credit += cohort_count * gpu_sched.unit_salvage_value()
                else:
                    depreciated = sum(unit_dep_curve[:months_elapsed])
                    book_remaining = max(gpu_sched.unit_salvage_value(), gpu_sched.unit_capex_usd - depreciated)
                    salvage_credit += cohort_count * (book_remaining * gpu_sched.salvage_value_ratio)

    net_tco = max(0.0, cumulative - salvage_credit)
    npv_net = max(
        0.0,
        npv_cumulative - salvage_credit * _discount_factor(cfg.annual_discount_rate, horizon),
    )

    return ExtendedOptionSummary(
        option_id=option_id,
        label=label_map[option_id],
        horizon_months=horizon,
        total_cost=_round2(cumulative),
        salvage_value_credit=_round2(salvage_credit),
        net_tco=_round2(net_tco),
        npv_cost=_round2(npv_net),
        total_compute_or_token_cost=_round2(tot_compute),
        total_staffing_cost=_round2(tot_staff),
        total_gpu_depreciation_cost=_round2(tot_dep),
        total_data_labeling_cost=_round2(tot_label),
        total_eval_maintenance_cost=_round2(tot_eval),
        total_infra_and_retrain_cost=_round2(tot_infra),
        total_requests=tot_reqs,
        total_tokens=tot_toks,
        effective_cost_per_million_tokens=_round4(net_tco / (tot_toks / 1_000_000.0)),
        effective_cost_per_1k_requests=_round4(net_tco / (tot_reqs / 1_000.0)),
        peak_gpus=peak_gpus,
        peak_fte=_round4(peak_fte),
        monthly_breakdown=points,
    )


def _horizon_net_cost_at_volume(
    option_id: OptionId,
    monthly_requests: int,
    template_workload: WorkloadProfile,
    cfg: Extended36mConfig,
) -> float:
    wl = WorkloadProfile(
        monthly_requests=max(1, int(monthly_requests)),
        avg_input_tokens=template_workload.avg_input_tokens,
        avg_output_tokens=template_workload.avg_output_tokens,
        monthly_growth_rate=template_workload.monthly_growth_rate,
        peak_to_average_ratio=template_workload.peak_to_average_ratio,
        horizon_months=template_workload.horizon_months,
    )
    return _evaluate_option_36m(option_id, wl, cfg, include_breakdown=False).net_tco


def find_crossover_volumes(
    template_workload: WorkloadProfile,
    config: Extended36mConfig | None = None,
    min_monthly_requests: int = 10_000,
    max_monthly_requests: int = 250_000_000,
    grid_points: int = 20,
) -> CrossoverVolumeReport:
    """Find pairwise 36-month crossover volumes and winning volume bands across all three options."""
    if min_monthly_requests < 1:
        raise ValueError("min_monthly_requests must be >= 1")
    if max_monthly_requests <= min_monthly_requests:
        raise ValueError("max_monthly_requests must be > min_monthly_requests")
    if grid_points < 4:
        raise ValueError("grid_points must be >= 4")

    cfg = config or Extended36mConfig()
    pairs: list[tuple[OptionId, OptionId]] = [
        ("hosted_api", "finetuned_open"),
        ("hosted_api", "self_hosted_gpu"),
        ("finetuned_open", "self_hosted_gpu"),
    ]

    # Log-spaced probe grid catches step-function crossovers cleanly.
    log_min = math.log10(min_monthly_requests)
    log_max = math.log10(max_monthly_requests)
    probes = sorted(
        {
            max(
                min_monthly_requests,
                min(
                    max_monthly_requests,
                    int(round(10.0 ** (log_min + (log_max - log_min) * i / (grid_points - 1)))),
                ),
            )
            for i in range(grid_points)
        }
    )

    cache: dict[tuple[OptionId, int], float] = {}

    def cost_of(opt: OptionId, vol: int) -> float:
        key = (opt, vol)
        if key not in cache:
            cache[key] = _horizon_net_cost_at_volume(opt, vol, template_workload, cfg)
        return cache[key]

    crossovers: list[VolumeCrossoverPoint] = []
    for base_id, chal_id in pairs:
        diffs = [cost_of(chal_id, v) - cost_of(base_id, v) for v in probes]
        bracket: tuple[int, int] | None = None
        for idx in range(len(probes) - 1):
            if diffs[idx] > 0.0 and diffs[idx + 1] <= 0.0:
                bracket = (probes[idx], probes[idx + 1])
                break
        if bracket is None:
            if all(d <= 0.0 for d in diffs):
                crossovers.append(
                    VolumeCrossoverPoint(
                        baseline_option=base_id,
                        challenger_option=chal_id,
                        crossover_monthly_requests=None,
                        baseline_cost_at_crossover=None,
                        challenger_cost_at_crossover=None,
                        always_cheaper=chal_id,
                    )
                )
            elif all(d > 0.0 for d in diffs):
                crossovers.append(
                    VolumeCrossoverPoint(
                        baseline_option=base_id,
                        challenger_option=chal_id,
                        crossover_monthly_requests=None,
                        baseline_cost_at_crossover=None,
                        challenger_cost_at_crossover=None,
                        always_cheaper=base_id,
                    )
                )
            else:
                crossovers.append(
                    VolumeCrossoverPoint(
                        baseline_option=base_id,
                        challenger_option=chal_id,
                        crossover_monthly_requests=None,
                        baseline_cost_at_crossover=None,
                        challenger_cost_at_crossover=None,
                        always_cheaper=None,
                    )
                )
            continue

        lo, hi = bracket
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if cost_of(chal_id, mid) - cost_of(base_id, mid) <= 0.0:
                hi = mid
            else:
                lo = mid
        crossovers.append(
            VolumeCrossoverPoint(
                baseline_option=base_id,
                challenger_option=chal_id,
                crossover_monthly_requests=hi,
                baseline_cost_at_crossover=_round2(cost_of(base_id, hi)),
                challenger_cost_at_crossover=_round2(cost_of(chal_id, hi)),
                always_cheaper=None,
            )
        )

    # Build contiguous winning bands from probe points + exact crossover boundaries.
    boundary_vols = sorted(
        set(probes)
        | {c.crossover_monthly_requests for c in crossovers if c.crossover_monthly_requests is not None}
    )
    options_all: tuple[OptionId, ...] = ("hosted_api", "finetuned_open", "self_hosted_gpu")

    def winner_at(vol: int) -> OptionId:
        return min(options_all, key=lambda o: cost_of(o, vol))

    winning_bands: list[VolumeBand] = []
    current_winner = winner_at(boundary_vols[0])
    band_start = boundary_vols[0]
    for vol in boundary_vols[1:]:
        w = winner_at(vol)
        if w != current_winner:
            winning_bands.append(
                VolumeBand(
                    min_monthly_requests=band_start,
                    max_monthly_requests=vol - 1,
                    recommended_option=current_winner,
                )
            )
            current_winner = w
            band_start = vol
    winning_bands.append(
        VolumeBand(
            min_monthly_requests=band_start,
            max_monthly_requests=None,
            recommended_option=current_winner,
        )
    )

    return CrossoverVolumeReport(
        horizon_months=template_workload.horizon_months,
        avg_input_tokens=template_workload.avg_input_tokens,
        avg_output_tokens=template_workload.avg_output_tokens,
        monthly_growth_rate=template_workload.monthly_growth_rate,
        crossovers=crossovers,
        winning_bands=winning_bands,
    )


def compare_36m_tco(
    workload: WorkloadProfile | None = None,
    config: Extended36mConfig | None = None,
    min_crossover_requests: int = 10_000,
    max_crossover_requests: int = 250_000_000,
) -> Extended36mReport:
    """Run the 36-month staffing + GPU depreciation + labeling + eval TCO engine with crossover finder."""
    wl = workload or default_36m_workload()
    cfg = config or Extended36mConfig()

    options = [
        _evaluate_option_36m("hosted_api", wl, cfg),
        _evaluate_option_36m("finetuned_open", wl, cfg),
        _evaluate_option_36m("self_hosted_gpu", wl, cfg),
    ]
    ranked = sorted(options, key=lambda o: o.net_tco)
    best, runner_up, worst = ranked[0], ranked[1], ranked[2]

    crossovers = find_crossover_volumes(
        template_workload=wl,
        config=cfg,
        min_monthly_requests=min_crossover_requests,
        max_monthly_requests=max_crossover_requests,
    )

    return Extended36mReport(
        horizon_months=wl.horizon_months,
        recommended_option=best.option_id,
        savings_vs_runner_up=_round2(runner_up.net_tco - best.net_tco),
        savings_vs_most_expensive=_round2(worst.net_tco - best.net_tco),
        annual_discount_rate=cfg.annual_discount_rate,
        workload=asdict(wl),
        options=options,
        crossover_volumes=crossovers,
    )


def run_benchmark(iterations: int = 1) -> dict[str, Any]:
    """Run a fast, deterministic 36-month TCO scale & crossover benchmark (<= 200ms)."""
    if iterations < 1:
        raise ValueError("iterations must be >= 1")

    t0 = time.perf_counter()
    depreciation_methods: tuple[DepreciationMethod, ...] = (
        "straight_line",
        "double_declining",
        "sum_of_years_digits",
    )
    volumes = (250_000, 2_000_000, 8_000_000, 30_000_000)

    scenarios_evaluated = 0
    crossover_searches = 0
    receipt_rows: list[dict[str, Any]] = []
    last_cross: CrossoverVolumeReport | None = None

    default_cfg = Extended36mConfig()
    base_wl = default_36m_workload()

    for it in range(iterations):
        for method in depreciation_methods:
            self_ops = default_self_hosted_ops()
            assert self_ops.gpu_depreciation is not None
            updated_sched = GpuDepreciationSchedule(
                unit_capex_usd=self_ops.gpu_depreciation.unit_capex_usd,
                useful_life_months=self_ops.gpu_depreciation.useful_life_months,
                salvage_value_ratio=self_ops.gpu_depreciation.salvage_value_ratio,
                method=method,
                monthly_power_and_colo_per_gpu=self_ops.gpu_depreciation.monthly_power_and_colo_per_gpu,
                annual_warranty_and_spares_rate=self_ops.gpu_depreciation.annual_warranty_and_spares_rate,
            )
            cfg = Extended36mConfig(
                self_hosted_ops=ExtendedOptionConfig(
                    staffing=self_ops.staffing,
                    data_labeling=self_ops.data_labeling,
                    eval_maintenance=self_ops.eval_maintenance,
                    gpu_depreciation=updated_sched,
                )
            )
            for vol in volumes:
                wl = WorkloadProfile(
                    monthly_requests=vol,
                    avg_input_tokens=1_200,
                    avg_output_tokens=350,
                    monthly_growth_rate=0.04,
                    peak_to_average_ratio=2.5,
                    horizon_months=36,
                )
                opts = [
                    _evaluate_option_36m("hosted_api", wl, cfg, include_breakdown=False),
                    _evaluate_option_36m("finetuned_open", wl, cfg, include_breakdown=False),
                    _evaluate_option_36m("self_hosted_gpu", wl, cfg, include_breakdown=False),
                ]
                winner = min(opts, key=lambda o: o.net_tco)
                scenarios_evaluated += 1
                if it == 0:
                    receipt_rows.append(
                        {
                            "method": method,
                            "month1_requests": vol,
                            "winner": winner.option_id,
                            "net_tco": winner.net_tco,
                        }
                    )

        last_cross = find_crossover_volumes(
            template_workload=base_wl,
            config=default_cfg,
            grid_points=14,
        )
        crossover_searches += 1

    base_opts = sorted(
        [
            _evaluate_option_36m("hosted_api", base_wl, default_cfg, include_breakdown=False),
            _evaluate_option_36m("finetuned_open", base_wl, default_cfg, include_breakdown=False),
            _evaluate_option_36m("self_hosted_gpu", base_wl, default_cfg, include_breakdown=False),
        ],
        key=lambda o: o.net_tco,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert last_cross is not None

    canonical = json.dumps(
        {
            "rows": receipt_rows,
            "sample_winner": base_opts[0].option_id,
            "crossovers": last_cross.to_dict(),
        },
        sort_keys=True,
    )
    checksum = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]

    return {
        "benchmark": "tco_build_vs_buy_36m_engine",
        "iterations": iterations,
        "scenarios_evaluated": scenarios_evaluated,
        "crossover_searches_completed": crossover_searches,
        "elapsed_ms": _round2(elapsed_ms),
        "throughput_scenarios_per_sec": _round2(
            scenarios_evaluated / max(elapsed_ms / 1000.0, 1e-6)
        ),
        "sample_36m_winner": base_opts[0].option_id,
        "sample_36m_savings_vs_runner_up": _round2(base_opts[1].net_tco - base_opts[0].net_tco),
        "sample_crossovers": [asdict(c) for c in last_cross.crossovers],
        "winning_bands": [asdict(b) for b in last_cross.winning_bands],
        "deterministic_checksum": checksum,
    }
