"""Core unit-economics engine for GPU inference serving.

Models prefill/decode compute separation, diurnal peak-to-average scaling,
autoscaling headroom overhead, $/1M token unit costs, and break-even traffic
against external token-priced APIs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any


SECONDS_PER_HOUR = 3600.0


@dataclass(frozen=True)
class GpuClusterSpec:
    """Hardware and throughput specification for a single model replica."""

    gpu_type: str
    gpus_per_replica: int
    hourly_gpu_cost_usd: float
    decode_tokens_per_sec_per_replica: float
    prefill_tokens_per_sec_per_replica: float
    fixed_overhead_usd_per_hour: float = 0.0
    cold_start_seconds: float = 60.0

    def __post_init__(self) -> None:
        if not self.gpu_type or not self.gpu_type.strip():
            raise ValueError("gpu_type must be a non-empty string.")
        if self.gpus_per_replica < 1:
            raise ValueError("gpus_per_replica must be >= 1.")
        if self.hourly_gpu_cost_usd <= 0:
            raise ValueError("hourly_gpu_cost_usd must be > 0.")
        if self.decode_tokens_per_sec_per_replica <= 0:
            raise ValueError("decode_tokens_per_sec_per_replica must be > 0.")
        if self.prefill_tokens_per_sec_per_replica <= 0:
            raise ValueError("prefill_tokens_per_sec_per_replica must be > 0.")
        if self.fixed_overhead_usd_per_hour < 0:
            raise ValueError("fixed_overhead_usd_per_hour must be >= 0.")
        if self.cold_start_seconds < 0:
            raise ValueError("cold_start_seconds must be >= 0.")

    @property
    def replica_hourly_cost_usd(self) -> float:
        """Total hourly GPU cost for one model replica."""
        return self.gpus_per_replica * self.hourly_gpu_cost_usd


@dataclass(frozen=True)
class TrafficProfile:
    """Workload volume, token shape, and autoscaling policy."""

    avg_requests_per_sec: float
    peak_to_avg_ratio: float
    avg_input_tokens: float
    avg_output_tokens: float
    target_utilization: float = 0.70
    min_replicas: int = 1
    headroom_buffer_ratio: float = 0.15
    autoscale_efficiency: float = 0.65
    hours_per_month: float = 730.0

    def __post_init__(self) -> None:
        if self.avg_requests_per_sec < 0:
            raise ValueError("avg_requests_per_sec must be >= 0.")
        if self.peak_to_avg_ratio < 1.0:
            raise ValueError("peak_to_avg_ratio must be >= 1.0.")
        if self.avg_input_tokens < 0 or self.avg_output_tokens < 0:
            raise ValueError("Token counts must be >= 0.")
        if self.avg_input_tokens == 0 and self.avg_output_tokens == 0:
            raise ValueError("At least one of avg_input_tokens or avg_output_tokens must be > 0.")
        if not (0.0 < self.target_utilization <= 1.0):
            raise ValueError("target_utilization must be in (0, 1].")
        if self.min_replicas < 1:
            raise ValueError("min_replicas must be >= 1.")
        if self.headroom_buffer_ratio < 0:
            raise ValueError("headroom_buffer_ratio must be >= 0.")
        if not (0.0 <= self.autoscale_efficiency <= 1.0):
            raise ValueError("autoscale_efficiency must be in [0, 1].")
        if self.hours_per_month <= 0:
            raise ValueError("hours_per_month must be > 0.")


@dataclass(frozen=True)
class PricingComparison:
    """External token-priced API benchmark and optional selling price."""

    api_input_usd_per_1m: float
    api_output_usd_per_1m: float
    selling_price_usd_per_1m_blended: float | None = None

    def __post_init__(self) -> None:
        if self.api_input_usd_per_1m < 0:
            raise ValueError("api_input_usd_per_1m must be >= 0.")
        if self.api_output_usd_per_1m < 0:
            raise ValueError("api_output_usd_per_1m must be >= 0.")
        if (
            self.selling_price_usd_per_1m_blended is not None
            and self.selling_price_usd_per_1m_blended < 0
        ):
            raise ValueError("selling_price_usd_per_1m_blended must be >= 0.")


@dataclass(frozen=True)
class AutoscalingAnalysis:
    """Capacity sizing, utilization, and headroom breakdown."""

    raw_avg_replica_demand: float
    raw_peak_replica_demand: float
    min_replicas_for_avg: int
    replicas_for_peak_slo: int
    recommended_peak_replicas: int
    effective_avg_replicas: float
    avg_gpu_utilization: float
    peak_gpu_utilization: float
    headroom_cost_share: float
    cold_start_burst_tokens: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw_avg_replica_demand": round(self.raw_avg_replica_demand, 4),
            "raw_peak_replica_demand": round(self.raw_peak_replica_demand, 4),
            "min_replicas_for_avg": self.min_replicas_for_avg,
            "replicas_for_peak_slo": self.replicas_for_peak_slo,
            "recommended_peak_replicas": self.recommended_peak_replicas,
            "effective_avg_replicas": round(self.effective_avg_replicas, 4),
            "avg_gpu_utilization": round(self.avg_gpu_utilization, 4),
            "peak_gpu_utilization": round(self.peak_gpu_utilization, 4),
            "headroom_cost_share": round(self.headroom_cost_share, 4),
            "cold_start_burst_tokens": round(self.cold_start_burst_tokens, 2),
        }


@dataclass(frozen=True)
class UnitEconomicsReport:
    """Complete unit-economics output for a cluster and traffic scenario."""

    gpu_type: str
    replica_hourly_cost_usd: float
    monthly_input_tokens: float
    monthly_output_tokens: float
    monthly_total_tokens: float
    monthly_self_hosted_cost_usd: float
    cost_per_1m_input_tokens_usd: float | None
    cost_per_1m_output_tokens_usd: float | None
    cost_per_1m_blended_tokens_usd: float | None
    cost_per_1k_requests_usd: float | None
    monthly_api_cost_usd: float | None
    monthly_savings_vs_api_usd: float | None
    break_even_rps: float | None
    break_even_monthly_tokens: float | None
    break_even_utilization: float | None
    gross_margin_pct: float | None
    autoscaling: AutoscalingAnalysis

    def to_dict(self) -> dict[str, Any]:
        def _opt_round(val: float | None, digits: int = 4) -> float | None:
            return None if val is None else round(val, digits)

        return {
            "gpu_type": self.gpu_type,
            "replica_hourly_cost_usd": round(self.replica_hourly_cost_usd, 4),
            "monthly_input_tokens": round(self.monthly_input_tokens, 2),
            "monthly_output_tokens": round(self.monthly_output_tokens, 2),
            "monthly_total_tokens": round(self.monthly_total_tokens, 2),
            "monthly_self_hosted_cost_usd": round(self.monthly_self_hosted_cost_usd, 2),
            "cost_per_1m_input_tokens_usd": _opt_round(self.cost_per_1m_input_tokens_usd, 4),
            "cost_per_1m_output_tokens_usd": _opt_round(self.cost_per_1m_output_tokens_usd, 4),
            "cost_per_1m_blended_tokens_usd": _opt_round(self.cost_per_1m_blended_tokens_usd, 4),
            "cost_per_1k_requests_usd": _opt_round(self.cost_per_1k_requests_usd, 4),
            "monthly_api_cost_usd": _opt_round(self.monthly_api_cost_usd, 2),
            "monthly_savings_vs_api_usd": _opt_round(self.monthly_savings_vs_api_usd, 2),
            "break_even_rps": _opt_round(self.break_even_rps, 4),
            "break_even_monthly_tokens": _opt_round(self.break_even_monthly_tokens, 2),
            "break_even_utilization": _opt_round(self.break_even_utilization, 4),
            "gross_margin_pct": _opt_round(self.gross_margin_pct, 2),
            "autoscaling": self.autoscaling.to_dict(),
        }


def _replica_seconds_per_request(
    cluster: GpuClusterSpec, traffic: TrafficProfile
) -> tuple[float, float, float]:
    """Return (prefill_sec, decode_sec, total_replica_sec) consumed per request."""
    prefill_sec = traffic.avg_input_tokens / cluster.prefill_tokens_per_sec_per_replica
    decode_sec = traffic.avg_output_tokens / cluster.decode_tokens_per_sec_per_replica
    return prefill_sec, decode_sec, prefill_sec + decode_sec


def _safe_ceil(value: float, tol: float = 1e-12) -> int:
    """Ceiling that avoids bumping exact integers upward due to float representation noise."""
    nearest = round(value)
    if abs(value - nearest) <= tol:
        return int(nearest)
    return math.ceil(value)


def _compute_autoscaling(
    cluster: GpuClusterSpec, traffic: TrafficProfile
) -> AutoscalingAnalysis:
    """Compute replica sizing, utilization, and headroom metrics."""
    _, _, replica_sec_per_req = _replica_seconds_per_request(cluster, traffic)
    raw_avg = traffic.avg_requests_per_sec * replica_sec_per_req
    raw_peak = (traffic.avg_requests_per_sec * traffic.peak_to_avg_ratio) * replica_sec_per_req

    min_for_avg = max(
        traffic.min_replicas,
        _safe_ceil(raw_avg / traffic.target_utilization) if raw_avg > 0 else traffic.min_replicas,
    )
    replicas_peak_slo = max(
        traffic.min_replicas,
        _safe_ceil(raw_peak / traffic.target_utilization) if raw_peak > 0 else traffic.min_replicas,
    )
    buffered_peak_continuous = (raw_peak / traffic.target_utilization) * (
        1.0 + traffic.headroom_buffer_ratio
    )
    recommended_peak = max(
        traffic.min_replicas,
        _safe_ceil(buffered_peak_continuous) if buffered_peak_continuous > 0 else traffic.min_replicas,
    )

    buffered_avg_continuous = (raw_avg / traffic.target_utilization) * (
        1.0 + traffic.headroom_buffer_ratio
    )
    ideal_avg_replicas = min(
        float(recommended_peak),
        max(float(traffic.min_replicas), buffered_avg_continuous),
    )
    effective_avg_replicas = recommended_peak - traffic.autoscale_efficiency * (
        recommended_peak - ideal_avg_replicas
    )

    avg_util = min(1.0, raw_avg / effective_avg_replicas) if effective_avg_replicas > 0 else 0.0
    peak_util = min(1.0, raw_peak / recommended_peak) if recommended_peak > 0 else 0.0
    headroom_share = max(0.0, 1.0 - avg_util)

    peak_delta_rps = traffic.avg_requests_per_sec * (traffic.peak_to_avg_ratio - 1.0)
    cold_start_burst_tokens = (
        peak_delta_rps
        * cluster.cold_start_seconds
        * (traffic.avg_input_tokens + traffic.avg_output_tokens)
    )

    return AutoscalingAnalysis(
        raw_avg_replica_demand=raw_avg,
        raw_peak_replica_demand=raw_peak,
        min_replicas_for_avg=min_for_avg,
        replicas_for_peak_slo=replicas_peak_slo,
        recommended_peak_replicas=recommended_peak,
        effective_avg_replicas=effective_avg_replicas,
        avg_gpu_utilization=avg_util,
        peak_gpu_utilization=peak_util,
        headroom_cost_share=headroom_share,
        cold_start_burst_tokens=cold_start_burst_tokens,
    )


def _monthly_self_hosted_cost(
    cluster: GpuClusterSpec, traffic: TrafficProfile, effective_avg_replicas: float
) -> float:
    hourly_total = (
        effective_avg_replicas * cluster.replica_hourly_cost_usd
        + cluster.fixed_overhead_usd_per_hour
    )
    return hourly_total * traffic.hours_per_month


def _api_cost_per_request(traffic: TrafficProfile, pricing: PricingComparison) -> float:
    return (
        (traffic.avg_input_tokens / 1_000_000.0) * pricing.api_input_usd_per_1m
        + (traffic.avg_output_tokens / 1_000_000.0) * pricing.api_output_usd_per_1m
    )


def find_break_even_rps(
    cluster: GpuClusterSpec,
    traffic: TrafficProfile,
    pricing: PricingComparison,
    max_search_rps: float = 1_000_000.0,
) -> float | None:
    """Find the lowest average RPS where self-hosting monthly cost <= API monthly cost.

    Returns None if the external API is cheaper even at asymptotic scale.
    """
    api_per_req = _api_cost_per_request(traffic, pricing)
    if api_per_req <= 0:
        return None

    _, _, replica_sec_per_req = _replica_seconds_per_request(cluster, traffic)
    scaling_multiplier = (
        (1.0 + traffic.headroom_buffer_ratio)
        / traffic.target_utilization
        * (
            traffic.peak_to_avg_ratio
            - traffic.autoscale_efficiency * (traffic.peak_to_avg_ratio - 1.0)
        )
    )
    marginal_self_hosted_per_req = (
        replica_sec_per_req
        * scaling_multiplier
        * (cluster.replica_hourly_cost_usd / SECONDS_PER_HOUR)
    )
    if api_per_req <= marginal_self_hosted_per_req:
        return None

    seconds_per_month = traffic.hours_per_month * SECONDS_PER_HOUR

    def _net_savings(rps: float) -> float:
        probe = replace(traffic, avg_requests_per_sec=rps)
        autoscaling = _compute_autoscaling(cluster, probe)
        self_cost = _monthly_self_hosted_cost(cluster, probe, autoscaling.effective_avg_replicas)
        api_cost = rps * seconds_per_month * api_per_req
        return api_cost - self_cost

    lo = 0.0
    hi = max(1.0, traffic.avg_requests_per_sec)
    while _net_savings(hi) < 0:
        hi *= 2.0
        if hi > max_search_rps:
            return None

    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if _net_savings(mid) >= 0:
            hi = mid
        else:
            lo = mid

    return hi


def calculate_unit_economics(
    cluster: GpuClusterSpec,
    traffic: TrafficProfile,
    pricing: PricingComparison | None = None,
) -> UnitEconomicsReport:
    """Calculate GPU utilization, $/1M tokens, autoscaling headroom, and break-even traffic."""
    prefill_sec, decode_sec, total_sec = _replica_seconds_per_request(cluster, traffic)
    autoscaling = _compute_autoscaling(cluster, traffic)

    seconds_per_month = traffic.hours_per_month * SECONDS_PER_HOUR
    monthly_requests = traffic.avg_requests_per_sec * seconds_per_month
    monthly_input_tokens = monthly_requests * traffic.avg_input_tokens
    monthly_output_tokens = monthly_requests * traffic.avg_output_tokens
    monthly_total_tokens = monthly_input_tokens + monthly_output_tokens

    monthly_self_cost = _monthly_self_hosted_cost(
        cluster, traffic, autoscaling.effective_avg_replicas
    )

    prefill_share = prefill_sec / total_sec
    decode_share = decode_sec / total_sec

    cost_per_1m_input: float | None = None
    if monthly_input_tokens > 0:
        cost_per_1m_input = (monthly_self_cost * prefill_share) / (
            monthly_input_tokens / 1_000_000.0
        )

    cost_per_1m_output: float | None = None
    if monthly_output_tokens > 0:
        cost_per_1m_output = (monthly_self_cost * decode_share) / (
            monthly_output_tokens / 1_000_000.0
        )

    cost_per_1m_blended: float | None = None
    if monthly_total_tokens > 0:
        cost_per_1m_blended = monthly_self_cost / (monthly_total_tokens / 1_000_000.0)

    cost_per_1k_requests: float | None = None
    if monthly_requests > 0:
        cost_per_1k_requests = monthly_self_cost / (monthly_requests / 1_000.0)

    monthly_api_cost: float | None = None
    monthly_savings: float | None = None
    break_even_rps: float | None = None
    break_even_monthly_tokens: float | None = None
    break_even_utilization: float | None = None
    gross_margin_pct: float | None = None

    if pricing is not None:
        api_per_req = _api_cost_per_request(traffic, pricing)
        monthly_api_cost = monthly_requests * api_per_req
        monthly_savings = monthly_api_cost - monthly_self_cost

        break_even_rps = find_break_even_rps(cluster, traffic, pricing)
        if break_even_rps is not None:
            break_even_monthly_tokens = (
                break_even_rps
                * seconds_per_month
                * (traffic.avg_input_tokens + traffic.avg_output_tokens)
            )
            be_profile = replace(traffic, avg_requests_per_sec=break_even_rps)
            break_even_utilization = _compute_autoscaling(cluster, be_profile).avg_gpu_utilization

        if (
            pricing.selling_price_usd_per_1m_blended is not None
            and pricing.selling_price_usd_per_1m_blended > 0
            and cost_per_1m_blended is not None
        ):
            gross_margin_pct = (
                (pricing.selling_price_usd_per_1m_blended - cost_per_1m_blended)
                / pricing.selling_price_usd_per_1m_blended
                * 100.0
            )

    return UnitEconomicsReport(
        gpu_type=cluster.gpu_type,
        replica_hourly_cost_usd=cluster.replica_hourly_cost_usd,
        monthly_input_tokens=monthly_input_tokens,
        monthly_output_tokens=monthly_output_tokens,
        monthly_total_tokens=monthly_total_tokens,
        monthly_self_hosted_cost_usd=monthly_self_cost,
        cost_per_1m_input_tokens_usd=cost_per_1m_input,
        cost_per_1m_output_tokens_usd=cost_per_1m_output,
        cost_per_1m_blended_tokens_usd=cost_per_1m_blended,
        cost_per_1k_requests_usd=cost_per_1k_requests,
        monthly_api_cost_usd=monthly_api_cost,
        monthly_savings_vs_api_usd=monthly_savings,
        break_even_rps=break_even_rps,
        break_even_monthly_tokens=break_even_monthly_tokens,
        break_even_utilization=break_even_utilization,
        gross_margin_pct=gross_margin_pct,
        autoscaling=autoscaling,
    )


def sweep_traffic_levels(
    cluster: GpuClusterSpec,
    base_traffic: TrafficProfile,
    rps_values: list[float],
    pricing: PricingComparison | None = None,
) -> list[dict[str, Any]]:
    """Evaluate unit economics across a list of average RPS values."""
    results: list[dict[str, Any]] = []
    for rps in rps_values:
        scenario = replace(base_traffic, avg_requests_per_sec=rps)
        report = calculate_unit_economics(cluster, scenario, pricing)
        results.append(
            {
                "avg_requests_per_sec": rps,
                "report": report.to_dict(),
            }
        )
    return results


def compare_clusters(
    clusters: list[GpuClusterSpec],
    traffic: TrafficProfile,
    pricing: PricingComparison | None = None,
) -> list[dict[str, Any]]:
    """Compare multiple GPU cluster specs on the same traffic profile, sorted by monthly cost."""
    if not clusters:
        raise ValueError("clusters must be a non-empty list.")
    reports = [calculate_unit_economics(c, traffic, pricing) for c in clusters]
    reports.sort(key=lambda r: r.monthly_self_hosted_cost_usd)
    return [r.to_dict() for r in reports]


def default_demo_scenario() -> tuple[GpuClusterSpec, TrafficProfile, PricingComparison]:
    """Return a realistic 70B-class inference serving scenario for CLI demos."""
    cluster = GpuClusterSpec(
        gpu_type="H100-80GB",
        gpus_per_replica=4,
        hourly_gpu_cost_usd=3.20,
        decode_tokens_per_sec_per_replica=1800.0,
        prefill_tokens_per_sec_per_replica=14000.0,
        fixed_overhead_usd_per_hour=1.50,
        cold_start_seconds=90.0,
    )
    traffic = TrafficProfile(
        avg_requests_per_sec=12.0,
        peak_to_avg_ratio=2.5,
        avg_input_tokens=1200.0,
        avg_output_tokens=300.0,
        target_utilization=0.70,
        min_replicas=2,
        headroom_buffer_ratio=0.15,
        autoscale_efficiency=0.65,
    )
    pricing = PricingComparison(
        api_input_usd_per_1m=1.50,
        api_output_usd_per_1m=4.50,
        selling_price_usd_per_1m_blended=2.50,
    )
    return cluster, traffic, pricing
