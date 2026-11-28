"""Core 12-month TCO modeling for hosted APIs, fine-tuned open models, and self-hosted GPUs."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Any

HOURS_PER_MONTH = 730.0
SECONDS_PER_MONTH = HOURS_PER_MONTH * 3600.0


def _round2(value: float) -> float:
    return round(float(value), 2)


def _round4(value: float) -> float:
    return round(float(value), 4)


def _validate_non_negative(name: str, value: float) -> None:
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and >= 0, got {value!r}")


def _validate_positive(name: str, value: float) -> None:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and > 0, got {value!r}")


def _validate_unit_interval(name: str, value: float) -> None:
    if not math.isfinite(value) or value < 0.0 or value > 1.0:
        raise ValueError(f"{name} must be within [0.0, 1.0], got {value!r}")


@dataclass(frozen=True)
class WorkloadProfile:
    """Traffic and token shape over the evaluation horizon."""

    monthly_requests: int
    avg_input_tokens: int
    avg_output_tokens: int
    monthly_growth_rate: float = 0.06
    peak_to_average_ratio: float = 2.5
    horizon_months: int = 12

    def __post_init__(self) -> None:
        if self.monthly_requests <= 0:
            raise ValueError("monthly_requests must be > 0")
        if self.avg_input_tokens <= 0:
            raise ValueError("avg_input_tokens must be > 0")
        if self.avg_output_tokens < 0:
            raise ValueError("avg_output_tokens must be >= 0")
        if not math.isfinite(self.monthly_growth_rate) or self.monthly_growth_rate <= -1.0:
            raise ValueError("monthly_growth_rate must be > -1.0")
        if not math.isfinite(self.peak_to_average_ratio) or self.peak_to_average_ratio < 1.0:
            raise ValueError("peak_to_average_ratio must be >= 1.0")
        if self.horizon_months < 1 or self.horizon_months > 60:
            raise ValueError("horizon_months must be between 1 and 60")

    def requests_in_month(self, month_index: int) -> int:
        """Return projected request count for 1-indexed month."""
        if month_index < 1 or month_index > self.horizon_months:
            raise ValueError(f"month_index out of range: {month_index}")
        factor = (1.0 + self.monthly_growth_rate) ** (month_index - 1)
        return max(1, int(round(self.monthly_requests * factor)))


@dataclass(frozen=True)
class HostedApiConfig:
    """Cost parameters for a commercial hosted LLM API."""

    input_cost_per_million: float = 2.50
    output_cost_per_million: float = 10.00
    cache_hit_rate: float = 0.25
    cached_input_discount: float = 0.50
    monthly_platform_fee: float = 1000.0
    upfront_integration_cost: float = 8000.0
    monthly_engineering_cost: float = 3500.0

    def __post_init__(self) -> None:
        _validate_non_negative("input_cost_per_million", self.input_cost_per_million)
        _validate_non_negative("output_cost_per_million", self.output_cost_per_million)
        _validate_unit_interval("cache_hit_rate", self.cache_hit_rate)
        _validate_unit_interval("cached_input_discount", self.cached_input_discount)
        _validate_non_negative("monthly_platform_fee", self.monthly_platform_fee)
        _validate_non_negative("upfront_integration_cost", self.upfront_integration_cost)
        _validate_non_negative("monthly_engineering_cost", self.monthly_engineering_cost)

    def effective_input_rate(self) -> float:
        """Effective input $/1M tokens after prompt-cache discount."""
        discount_factor = 1.0 - (self.cache_hit_rate * self.cached_input_discount)
        return self.input_cost_per_million * discount_factor


@dataclass(frozen=True)
class FinetunedOpenConfig:
    """Cost parameters for a fine-tuned open-weight model on managed inference."""

    input_cost_per_million: float = 0.45
    output_cost_per_million: float = 1.20
    upfront_data_and_training_cost: float = 35000.0
    retrain_cadence_months: int = 3
    retrain_cost_per_cycle: float = 6500.0
    monthly_eval_and_tooling_cost: float = 2000.0
    monthly_engineering_cost: float = 12000.0

    def __post_init__(self) -> None:
        _validate_non_negative("input_cost_per_million", self.input_cost_per_million)
        _validate_non_negative("output_cost_per_million", self.output_cost_per_million)
        _validate_non_negative("upfront_data_and_training_cost", self.upfront_data_and_training_cost)
        if self.retrain_cadence_months < 0:
            raise ValueError("retrain_cadence_months must be >= 0 (0 disables periodic retraining)")
        _validate_non_negative("retrain_cost_per_cycle", self.retrain_cost_per_cycle)
        _validate_non_negative("monthly_eval_and_tooling_cost", self.monthly_eval_and_tooling_cost)
        _validate_non_negative("monthly_engineering_cost", self.monthly_engineering_cost)


@dataclass(frozen=True)
class SelfHostedGpuConfig:
    """Cost and capacity parameters for self-hosted GPU inference clusters."""

    gpu_hourly_rate: float = 3.20
    gpu_tokens_per_second: float = 12000.0
    target_utilization: float = 0.65
    redundancy_factor: float = 1.25
    min_gpus: int = 2
    upfront_cluster_setup_cost: float = 45000.0
    monthly_engineering_cost: float = 24000.0
    monthly_infra_overhead_cost: float = 4500.0
    gpu_capex_per_unit: float = 0.0
    capex_amortization_months: int = 36
    monthly_power_and_colo_per_gpu: float = 0.0

    def __post_init__(self) -> None:
        _validate_non_negative("gpu_hourly_rate", self.gpu_hourly_rate)
        _validate_positive("gpu_tokens_per_second", self.gpu_tokens_per_second)
        if not math.isfinite(self.target_utilization) or not (0.0 < self.target_utilization <= 1.0):
            raise ValueError("target_utilization must be in (0.0, 1.0]")
        if not math.isfinite(self.redundancy_factor) or self.redundancy_factor < 1.0:
            raise ValueError("redundancy_factor must be >= 1.0")
        if self.min_gpus < 1:
            raise ValueError("min_gpus must be >= 1")
        _validate_non_negative("upfront_cluster_setup_cost", self.upfront_cluster_setup_cost)
        _validate_non_negative("monthly_engineering_cost", self.monthly_engineering_cost)
        _validate_non_negative("monthly_infra_overhead_cost", self.monthly_infra_overhead_cost)
        _validate_non_negative("gpu_capex_per_unit", self.gpu_capex_per_unit)
        if self.capex_amortization_months < 1:
            raise ValueError("capex_amortization_months must be >= 1")
        _validate_non_negative("monthly_power_and_colo_per_gpu", self.monthly_power_and_colo_per_gpu)

    def monthly_cost_per_gpu(self) -> float:
        """Return effective monthly cost for one GPU (cloud rental or amortized capex + colo)."""
        if self.gpu_capex_per_unit > 0:
            return (self.gpu_capex_per_unit / self.capex_amortization_months) + self.monthly_power_and_colo_per_gpu
        return self.gpu_hourly_rate * HOURS_PER_MONTH + self.monthly_power_and_colo_per_gpu

    def required_gpus(self, total_monthly_tokens: float, peak_to_average_ratio: float) -> int:
        """Compute integer GPU count required to serve peak token throughput with redundancy."""
        avg_tokens_per_sec = total_monthly_tokens / SECONDS_PER_MONTH
        peak_tokens_per_sec = avg_tokens_per_sec * peak_to_average_ratio
        usable_tps_per_gpu = self.gpu_tokens_per_second * self.target_utilization
        raw_gpus = (peak_tokens_per_sec / usable_tps_per_gpu) * self.redundancy_factor
        return max(self.min_gpus, int(math.ceil(raw_gpus)))


@dataclass(frozen=True)
class MonthlyCostPoint:
    """Single month cost record for an architecture option."""

    month: int
    requests: int
    input_tokens: int
    output_tokens: int
    variable_cost: float
    fixed_and_ops_cost: float
    one_time_or_retrain_cost: float
    total_cost: float
    cumulative_cost: float
    gpus_required: int


@dataclass(frozen=True)
class OptionTcoSummary:
    """Horizon-level TCO rollup for a single deployment option."""

    option_id: str
    label: str
    total_cost: float
    upfront_and_retrain_cost: float
    variable_cost: float
    fixed_and_ops_cost: float
    total_requests: int
    total_tokens: int
    effective_cost_per_million_tokens: float
    effective_cost_per_1k_requests: float
    peak_monthly_cost: float
    peak_gpus_required: int
    monthly_breakdown: list[MonthlyCostPoint]


@dataclass(frozen=True)
class CrossoverAnalysis:
    """Break-even comparison between two deployment options."""

    baseline_option: str
    challenger_option: str
    cumulative_crossover_month: int | None
    steady_state_breakeven_monthly_requests: int | None
    horizon_savings: float


@dataclass(frozen=True)
class SensitivityPoint:
    """Winner and totals under a scaled traffic multiplier."""

    volume_multiplier: float
    month1_requests: int
    recommended_option: str
    option_totals: dict[str, float]


@dataclass(frozen=True)
class ComparisonReport:
    """Complete deterministic TCO comparison output."""

    horizon_months: int
    recommended_option: str
    savings_vs_runner_up: float
    savings_vs_most_expensive: float
    workload: dict[str, Any]
    options: list[OptionTcoSummary]
    crossovers: list[CrossoverAnalysis]
    sensitivity: list[SensitivityPoint]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _evaluate_hosted_api(workload: WorkloadProfile, config: HostedApiConfig) -> OptionTcoSummary:
    points: list[MonthlyCostPoint] = []
    cumulative = 0.0
    total_variable = 0.0
    total_fixed = 0.0
    total_one_time = 0.0
    total_requests = 0
    total_tokens = 0
    eff_input_rate = config.effective_input_rate()

    for month in range(1, workload.horizon_months + 1):
        reqs = workload.requests_in_month(month)
        in_toks = reqs * workload.avg_input_tokens
        out_toks = reqs * workload.avg_output_tokens
        var_cost = (in_toks / 1_000_000.0) * eff_input_rate + (
            out_toks / 1_000_000.0
        ) * config.output_cost_per_million
        fixed_cost = config.monthly_platform_fee + config.monthly_engineering_cost
        one_time = config.upfront_integration_cost if month == 1 else 0.0
        month_total = var_cost + fixed_cost + one_time
        cumulative += month_total

        total_variable += var_cost
        total_fixed += fixed_cost
        total_one_time += one_time
        total_requests += reqs
        total_tokens += in_toks + out_toks

        points.append(
            MonthlyCostPoint(
                month=month,
                requests=reqs,
                input_tokens=in_toks,
                output_tokens=out_toks,
                variable_cost=_round2(var_cost),
                fixed_and_ops_cost=_round2(fixed_cost),
                one_time_or_retrain_cost=_round2(one_time),
                total_cost=_round2(month_total),
                cumulative_cost=_round2(cumulative),
                gpus_required=0,
            )
        )

    return OptionTcoSummary(
        option_id="hosted_api",
        label="Hosted Frontier API",
        total_cost=_round2(cumulative),
        upfront_and_retrain_cost=_round2(total_one_time),
        variable_cost=_round2(total_variable),
        fixed_and_ops_cost=_round2(total_fixed),
        total_requests=total_requests,
        total_tokens=total_tokens,
        effective_cost_per_million_tokens=_round4(cumulative / (total_tokens / 1_000_000.0)),
        effective_cost_per_1k_requests=_round4(cumulative / (total_requests / 1_000.0)),
        peak_monthly_cost=_round2(max(p.total_cost for p in points)),
        peak_gpus_required=0,
        monthly_breakdown=points,
    )


def _evaluate_finetuned_open(
    workload: WorkloadProfile, config: FinetunedOpenConfig
) -> OptionTcoSummary:
    points: list[MonthlyCostPoint] = []
    cumulative = 0.0
    total_variable = 0.0
    total_fixed = 0.0
    total_one_time = 0.0
    total_requests = 0
    total_tokens = 0

    for month in range(1, workload.horizon_months + 1):
        reqs = workload.requests_in_month(month)
        in_toks = reqs * workload.avg_input_tokens
        out_toks = reqs * workload.avg_output_tokens
        var_cost = (in_toks / 1_000_000.0) * config.input_cost_per_million + (
            out_toks / 1_000_000.0
        ) * config.output_cost_per_million
        fixed_cost = config.monthly_eval_and_tooling_cost + config.monthly_engineering_cost

        one_time = config.upfront_data_and_training_cost if month == 1 else 0.0
        if (
            month > 1
            and config.retrain_cadence_months > 0
            and (month - 1) % config.retrain_cadence_months == 0
        ):
            one_time += config.retrain_cost_per_cycle

        month_total = var_cost + fixed_cost + one_time
        cumulative += month_total

        total_variable += var_cost
        total_fixed += fixed_cost
        total_one_time += one_time
        total_requests += reqs
        total_tokens += in_toks + out_toks

        points.append(
            MonthlyCostPoint(
                month=month,
                requests=reqs,
                input_tokens=in_toks,
                output_tokens=out_toks,
                variable_cost=_round2(var_cost),
                fixed_and_ops_cost=_round2(fixed_cost),
                one_time_or_retrain_cost=_round2(one_time),
                total_cost=_round2(month_total),
                cumulative_cost=_round2(cumulative),
                gpus_required=0,
            )
        )

    return OptionTcoSummary(
        option_id="finetuned_open",
        label="Fine-Tuned Open Model",
        total_cost=_round2(cumulative),
        upfront_and_retrain_cost=_round2(total_one_time),
        variable_cost=_round2(total_variable),
        fixed_and_ops_cost=_round2(total_fixed),
        total_requests=total_requests,
        total_tokens=total_tokens,
        effective_cost_per_million_tokens=_round4(cumulative / (total_tokens / 1_000_000.0)),
        effective_cost_per_1k_requests=_round4(cumulative / (total_requests / 1_000.0)),
        peak_monthly_cost=_round2(max(p.total_cost for p in points)),
        peak_gpus_required=0,
        monthly_breakdown=points,
    )


def _evaluate_self_hosted_gpu(
    workload: WorkloadProfile, config: SelfHostedGpuConfig
) -> OptionTcoSummary:
    points: list[MonthlyCostPoint] = []
    cumulative = 0.0
    total_variable = 0.0
    total_fixed = 0.0
    total_one_time = 0.0
    total_requests = 0
    total_tokens = 0
    peak_gpus = 0
    cost_per_gpu = config.monthly_cost_per_gpu()

    for month in range(1, workload.horizon_months + 1):
        reqs = workload.requests_in_month(month)
        in_toks = reqs * workload.avg_input_tokens
        out_toks = reqs * workload.avg_output_tokens
        month_tokens = in_toks + out_toks
        gpus = config.required_gpus(month_tokens, workload.peak_to_average_ratio)
        peak_gpus = max(peak_gpus, gpus)

        var_cost = gpus * cost_per_gpu
        fixed_cost = config.monthly_engineering_cost + config.monthly_infra_overhead_cost
        one_time = config.upfront_cluster_setup_cost if month == 1 else 0.0
        month_total = var_cost + fixed_cost + one_time
        cumulative += month_total

        total_variable += var_cost
        total_fixed += fixed_cost
        total_one_time += one_time
        total_requests += reqs
        total_tokens += month_tokens

        points.append(
            MonthlyCostPoint(
                month=month,
                requests=reqs,
                input_tokens=in_toks,
                output_tokens=out_toks,
                variable_cost=_round2(var_cost),
                fixed_and_ops_cost=_round2(fixed_cost),
                one_time_or_retrain_cost=_round2(one_time),
                total_cost=_round2(month_total),
                cumulative_cost=_round2(cumulative),
                gpus_required=gpus,
            )
        )

    return OptionTcoSummary(
        option_id="self_hosted_gpu",
        label="Self-Hosted GPU Cluster",
        total_cost=_round2(cumulative),
        upfront_and_retrain_cost=_round2(total_one_time),
        variable_cost=_round2(total_variable),
        fixed_and_ops_cost=_round2(total_fixed),
        total_requests=total_requests,
        total_tokens=total_tokens,
        effective_cost_per_million_tokens=_round4(cumulative / (total_tokens / 1_000_000.0)),
        effective_cost_per_1k_requests=_round4(cumulative / (total_requests / 1_000.0)),
        peak_monthly_cost=_round2(max(p.total_cost for p in points)),
        peak_gpus_required=peak_gpus,
        monthly_breakdown=points,
    )


def _find_cumulative_crossover(
    baseline: OptionTcoSummary, challenger: OptionTcoSummary
) -> int | None:
    """Return first month where challenger cumulative cost <= baseline cumulative cost."""
    for b_pt, c_pt in zip(baseline.monthly_breakdown, challenger.monthly_breakdown):
        if c_pt.cumulative_cost <= b_pt.cumulative_cost:
            return b_pt.month
    return None


def _steady_state_breakeven_requests(
    workload: WorkloadProfile,
    hosted: HostedApiConfig,
    finetuned: FinetunedOpenConfig,
    self_hosted: SelfHostedGpuConfig,
    baseline_id: str,
    challenger_id: str,
) -> int | None:
    """Estimate steady-state monthly requests where challenger beats baseline (amortizing upfront over horizon)."""
    horizon = workload.horizon_months

    def monthly_cost_at(option_id: str, monthly_requests: float) -> float:
        in_toks = monthly_requests * workload.avg_input_tokens
        out_toks = monthly_requests * workload.avg_output_tokens
        if option_id == "hosted_api":
            var = (in_toks / 1e6) * hosted.effective_input_rate() + (
                out_toks / 1e6
            ) * hosted.output_cost_per_million
            fixed = (
                hosted.monthly_platform_fee
                + hosted.monthly_engineering_cost
                + hosted.upfront_integration_cost / horizon
            )
            return var + fixed
        if option_id == "finetuned_open":
            var = (in_toks / 1e6) * finetuned.input_cost_per_million + (
                out_toks / 1e6
            ) * finetuned.output_cost_per_million
            retrain_events = (
                (horizon - 1) // finetuned.retrain_cadence_months
                if finetuned.retrain_cadence_months > 0
                else 0
            )
            amortized_retrain = (
                finetuned.upfront_data_and_training_cost
                + retrain_events * finetuned.retrain_cost_per_cycle
            ) / horizon
            fixed = (
                finetuned.monthly_eval_and_tooling_cost
                + finetuned.monthly_engineering_cost
                + amortized_retrain
            )
            return var + fixed
        gpus = self_hosted.required_gpus(in_toks + out_toks, workload.peak_to_average_ratio)
        var = gpus * self_hosted.monthly_cost_per_gpu()
        fixed = (
            self_hosted.monthly_engineering_cost
            + self_hosted.monthly_infra_overhead_cost
            + self_hosted.upfront_cluster_setup_cost / horizon
        )
        return var + fixed

    def diff(reqs: float) -> float:
        return monthly_cost_at(challenger_id, reqs) - monthly_cost_at(baseline_id, reqs)

    if diff(1.0) <= 0:
        return 1

    low = 1.0
    high = float(max(workload.monthly_requests, 100_000))
    max_cap = 1e10
    while diff(high) > 0 and high < max_cap:
        high *= 2.0
    if diff(high) > 0:
        return None

    for _ in range(48):
        mid = (low + high) / 2.0
        if diff(mid) <= 0:
            high = mid
        else:
            low = mid
    return int(math.ceil(high))


def run_sensitivity_sweep(
    workload: WorkloadProfile,
    hosted: HostedApiConfig,
    finetuned: FinetunedOpenConfig,
    self_hosted: SelfHostedGpuConfig,
    multipliers: tuple[float, ...] = (0.25, 0.5, 1.0, 2.0, 4.0),
) -> list[SensitivityPoint]:
    """Evaluate how the lowest-TCO option changes across request-volume multipliers."""
    results: list[SensitivityPoint] = []
    for mult in multipliers:
        _validate_positive("volume_multiplier", mult)
        scaled_reqs = max(1, int(round(workload.monthly_requests * mult)))
        scaled_workload = WorkloadProfile(
            monthly_requests=scaled_reqs,
            avg_input_tokens=workload.avg_input_tokens,
            avg_output_tokens=workload.avg_output_tokens,
            monthly_growth_rate=workload.monthly_growth_rate,
            peak_to_average_ratio=workload.peak_to_average_ratio,
            horizon_months=workload.horizon_months,
        )
        summaries = [
            _evaluate_hosted_api(scaled_workload, hosted),
            _evaluate_finetuned_open(scaled_workload, finetuned),
            _evaluate_self_hosted_gpu(scaled_workload, self_hosted),
        ]
        winner = min(summaries, key=lambda s: s.total_cost)
        results.append(
            SensitivityPoint(
                volume_multiplier=mult,
                month1_requests=scaled_reqs,
                recommended_option=winner.option_id,
                option_totals={s.option_id: s.total_cost for s in summaries},
            )
        )
    return results


def compare_tco(
    workload: WorkloadProfile,
    hosted: HostedApiConfig | None = None,
    finetuned: FinetunedOpenConfig | None = None,
    self_hosted: SelfHostedGpuConfig | None = None,
    sensitivity_multipliers: tuple[float, ...] = (0.25, 0.5, 1.0, 2.0, 4.0),
) -> ComparisonReport:
    """Compare 12-month (or custom horizon) TCO across hosted API, fine-tuned open, and self-hosted GPUs."""
    hosted_cfg = hosted or HostedApiConfig()
    finetuned_cfg = finetuned or FinetunedOpenConfig()
    self_hosted_cfg = self_hosted or SelfHostedGpuConfig()

    hosted_summary = _evaluate_hosted_api(workload, hosted_cfg)
    finetuned_summary = _evaluate_finetuned_open(workload, finetuned_cfg)
    self_hosted_summary = _evaluate_self_hosted_gpu(workload, self_hosted_cfg)

    options = [hosted_summary, finetuned_summary, self_hosted_summary]
    ranked = sorted(options, key=lambda o: o.total_cost)
    best = ranked[0]
    runner_up = ranked[1]
    worst = ranked[-1]

    by_id = {opt.option_id: opt for opt in options}
    pairs = [
        ("hosted_api", "finetuned_open"),
        ("hosted_api", "self_hosted_gpu"),
        ("finetuned_open", "self_hosted_gpu"),
    ]
    crossovers: list[CrossoverAnalysis] = []
    for base_id, chal_id in pairs:
        base_opt = by_id[base_id]
        chal_opt = by_id[chal_id]
        crossovers.append(
            CrossoverAnalysis(
                baseline_option=base_id,
                challenger_option=chal_id,
                cumulative_crossover_month=_find_cumulative_crossover(base_opt, chal_opt),
                steady_state_breakeven_monthly_requests=_steady_state_breakeven_requests(
                    workload,
                    hosted_cfg,
                    finetuned_cfg,
                    self_hosted_cfg,
                    base_id,
                    chal_id,
                ),
                horizon_savings=_round2(base_opt.total_cost - chal_opt.total_cost),
            )
        )

    sensitivity = run_sensitivity_sweep(
        workload,
        hosted_cfg,
        finetuned_cfg,
        self_hosted_cfg,
        multipliers=sensitivity_multipliers,
    )

    return ComparisonReport(
        horizon_months=workload.horizon_months,
        recommended_option=best.option_id,
        savings_vs_runner_up=_round2(runner_up.total_cost - best.total_cost),
        savings_vs_most_expensive=_round2(worst.total_cost - best.total_cost),
        workload=asdict(workload),
        options=options,
        crossovers=crossovers,
        sensitivity=sensitivity,
    )


def default_workload() -> WorkloadProfile:
    """Return a representative mid-scale production LLM workload."""
    return WorkloadProfile(
        monthly_requests=4_000_000,
        avg_input_tokens=1_200,
        avg_output_tokens=350,
        monthly_growth_rate=0.07,
        peak_to_average_ratio=2.5,
        horizon_months=12,
    )


def default_configs() -> tuple[HostedApiConfig, FinetunedOpenConfig, SelfHostedGpuConfig]:
    """Return realistic default cost structures for all three deployment paths."""
    return (HostedApiConfig(), FinetunedOpenConfig(), SelfHostedGpuConfig())
