"""Extended serving economics: 24-hour diurnal simulation, capacity tier frontiers,
prefix-cache sensitivity, and deterministic benchmarking.
"""

from __future__ import annotations

import hashlib
import math
import time
from dataclasses import dataclass, replace
from typing import Any, Sequence

from serving_cost_model.core import (
    SECONDS_PER_HOUR,
    GpuClusterSpec,
    PricingComparison,
    TrafficProfile,
    _api_cost_per_request,
    _compute_autoscaling,
    _monthly_self_hosted_cost,
    _replica_seconds_per_request,
    _safe_ceil,
    calculate_unit_economics,
    default_demo_scenario,
)


def build_diurnal_curve(
    peak_hour: int = 14,
    trough_to_peak_ratio: float = 0.30,
    secondary_peak_hour: int | None = 20,
    secondary_weight: float = 0.20,
) -> tuple[float, ...]:
    """Generate a normalized 24-hour diurnal traffic multiplier curve (mean == 1.0)."""
    if not (0 <= peak_hour <= 23):
        raise ValueError("peak_hour must be in [0, 23].")
    if not (0.0 < trough_to_peak_ratio <= 1.0):
        raise ValueError("trough_to_peak_ratio must be in (0, 1].")
    if secondary_peak_hour is not None and not (0 <= secondary_peak_hour <= 23):
        raise ValueError("secondary_peak_hour must be in [0, 23].")
    if not (0.0 <= secondary_weight <= 1.0):
        raise ValueError("secondary_weight must be in [0, 1].")

    raw: list[float] = []
    for hour in range(24):
        primary = 0.5 * (1.0 + math.cos(2.0 * math.pi * (hour - peak_hour) / 24.0))
        if secondary_peak_hour is not None and secondary_weight > 0.0:
            secondary = 0.5 * (
                1.0 + math.cos(2.0 * math.pi * (hour - secondary_peak_hour) / 24.0)
            )
            wave = (1.0 - secondary_weight) * primary + secondary_weight * secondary
        else:
            wave = primary
        val = trough_to_peak_ratio + (1.0 - trough_to_peak_ratio) * wave
        raw.append(val)

    mean_val = sum(raw) / len(raw)
    return tuple(v / mean_val for v in raw)


@dataclass(frozen=True)
class HourlySimulationPoint:
    """Simulated serving metrics for a single hour of the 24-hour diurnal cycle."""

    hour: int
    rps: float
    raw_replica_demand: float
    active_replicas: int
    gpu_utilization: float
    hourly_cost_usd: float
    hourly_tokens: float
    cost_per_1m_tokens_usd: float | None
    slo_breached: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "hour": self.hour,
            "rps": round(self.rps, 4),
            "raw_replica_demand": round(self.raw_replica_demand, 4),
            "active_replicas": self.active_replicas,
            "gpu_utilization": round(self.gpu_utilization, 4),
            "hourly_cost_usd": round(self.hourly_cost_usd, 4),
            "hourly_tokens": round(self.hourly_tokens, 2),
            "cost_per_1m_tokens_usd": (
                None
                if self.cost_per_1m_tokens_usd is None
                else round(self.cost_per_1m_tokens_usd, 4)
            ),
            "slo_breached": self.slo_breached,
        }


@dataclass(frozen=True)
class DiurnalSimulationReport:
    """Aggregated 24-hour diurnal traffic simulation report."""

    hours: tuple[HourlySimulationPoint, ...]
    daily_cost_usd: float
    monthly_projected_cost_usd: float
    daily_total_tokens: float
    blended_cost_per_1m_tokens_usd: float | None
    avg_active_replicas: float
    peak_active_replicas: int
    min_active_replicas: int
    weighted_avg_utilization: float
    idle_cost_share: float
    scale_down_lag_hours: int
    slo_breach_hours: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "hours": [h.to_dict() for h in self.hours],
            "daily_cost_usd": round(self.daily_cost_usd, 2),
            "monthly_projected_cost_usd": round(self.monthly_projected_cost_usd, 2),
            "daily_total_tokens": round(self.daily_total_tokens, 2),
            "blended_cost_per_1m_tokens_usd": (
                None
                if self.blended_cost_per_1m_tokens_usd is None
                else round(self.blended_cost_per_1m_tokens_usd, 4)
            ),
            "avg_active_replicas": round(self.avg_active_replicas, 4),
            "peak_active_replicas": self.peak_active_replicas,
            "min_active_replicas": self.min_active_replicas,
            "weighted_avg_utilization": round(self.weighted_avg_utilization, 4),
            "idle_cost_share": round(self.idle_cost_share, 4),
            "scale_down_lag_hours": self.scale_down_lag_hours,
            "slo_breach_hours": self.slo_breach_hours,
        }


def simulate_diurnal_24h(
    cluster: GpuClusterSpec,
    traffic: TrafficProfile,
    hourly_multipliers: Sequence[float] | None = None,
    scale_down_lag_hours: int = 1,
    prefix_cache_hit_rate: float = 0.0,
    prefix_cache_compute_discount: float = 0.90,
) -> DiurnalSimulationReport:
    """Simulate a 24-hour diurnal cycle with autoscaling stabilization lag.

    Hourly multipliers are normalized to mean 1.0 so the 24-hour average RPS matches
    ``traffic.avg_requests_per_sec``. ``scale_down_lag_hours`` models HPA scale-down
    cooldown windows across the cyclic 24-hour boundary.
    """
    if scale_down_lag_hours < 0 or scale_down_lag_hours > 23:
        raise ValueError("scale_down_lag_hours must be in [0, 23].")
    if not (0.0 <= prefix_cache_hit_rate <= 1.0):
        raise ValueError("prefix_cache_hit_rate must be in [0, 1].")
    if not (0.0 <= prefix_cache_compute_discount <= 1.0):
        raise ValueError("prefix_cache_compute_discount must be in [0, 1].")

    if hourly_multipliers is None:
        multipliers = build_diurnal_curve()
    else:
        if len(hourly_multipliers) != 24:
            raise ValueError("hourly_multipliers must have exactly 24 entries.")
        if any(m < 0.0 for m in hourly_multipliers):
            raise ValueError("hourly_multipliers entries must be >= 0.")
        total_weight = sum(hourly_multipliers)
        if total_weight <= 0.0:
            raise ValueError("hourly_multipliers must sum to > 0.")
        mean_weight = total_weight / 24.0
        multipliers = tuple(m / mean_weight for m in hourly_multipliers)

    prefill_sec, decode_sec, _ = _replica_seconds_per_request(cluster, traffic)
    eff_prefill_sec = prefill_sec * (1.0 - prefix_cache_hit_rate * prefix_cache_compute_discount)
    replica_sec_per_req = eff_prefill_sec + decode_sec

    hourly_rps: list[float] = []
    hourly_demand: list[float] = []
    target_replicas: list[int] = []
    for mult in multipliers:
        rps = traffic.avg_requests_per_sec * mult
        demand = rps * replica_sec_per_req
        if demand > 0.0:
            buffered = (demand / traffic.target_utilization) * (
                1.0 + traffic.headroom_buffer_ratio
            )
            needed = max(traffic.min_replicas, _safe_ceil(buffered))
        else:
            needed = traffic.min_replicas
        hourly_rps.append(rps)
        hourly_demand.append(demand)
        target_replicas.append(needed)

    points: list[HourlySimulationPoint] = []
    total_cost = 0.0
    total_tokens = 0.0
    total_demand_replica_hours = 0.0
    total_provisioned_replica_hours = 0.0
    slo_breaches = 0
    tokens_per_req = traffic.avg_input_tokens + traffic.avg_output_tokens

    for hour in range(24):
        active = max(
            target_replicas[(hour - lag) % 24] for lag in range(scale_down_lag_hours + 1)
        )
        demand = hourly_demand[hour]
        util = min(1.0, demand / active) if active > 0 else 0.0
        slo_breached = (demand / active) > (traffic.target_utilization + 1e-9) if active > 0 else False
        if slo_breached:
            slo_breaches += 1

        hourly_cost = (
            active * cluster.replica_hourly_cost_usd + cluster.fixed_overhead_usd_per_hour
        )
        hourly_toks = hourly_rps[hour] * SECONDS_PER_HOUR * tokens_per_req
        c_per_1m = (hourly_cost / (hourly_toks / 1_000_000.0)) if hourly_toks > 0.0 else None

        total_cost += hourly_cost
        total_tokens += hourly_toks
        total_demand_replica_hours += min(demand, float(active))
        total_provisioned_replica_hours += float(active)

        points.append(
            HourlySimulationPoint(
                hour=hour,
                rps=hourly_rps[hour],
                raw_replica_demand=demand,
                active_replicas=active,
                gpu_utilization=util,
                hourly_cost_usd=hourly_cost,
                hourly_tokens=hourly_toks,
                cost_per_1m_tokens_usd=c_per_1m,
                slo_breached=slo_breached,
            )
        )

    weighted_util = (
        min(1.0, total_demand_replica_hours / total_provisioned_replica_hours)
        if total_provisioned_replica_hours > 0.0
        else 0.0
    )
    blended_per_1m = (
        total_cost / (total_tokens / 1_000_000.0) if total_tokens > 0.0 else None
    )
    monthly_projected = total_cost * (traffic.hours_per_month / 24.0)
    active_counts = [p.active_replicas for p in points]

    return DiurnalSimulationReport(
        hours=tuple(points),
        daily_cost_usd=total_cost,
        monthly_projected_cost_usd=monthly_projected,
        daily_total_tokens=total_tokens,
        blended_cost_per_1m_tokens_usd=blended_per_1m,
        avg_active_replicas=sum(active_counts) / 24.0,
        peak_active_replicas=max(active_counts),
        min_active_replicas=min(active_counts),
        weighted_avg_utilization=weighted_util,
        idle_cost_share=max(0.0, 1.0 - weighted_util),
        scale_down_lag_hours=scale_down_lag_hours,
        slo_breach_hours=slo_breaches,
    )


@dataclass(frozen=True)
class CapacityPricingTier:
    """Discount and operational overhead parameters for reserved vs spot tiers."""

    reserved_discount: float = 0.40
    spot_discount: float = 0.65
    spot_interruption_overhead: float = 0.12
    spot_fallback_on_demand_share: float = 0.10

    def __post_init__(self) -> None:
        if not (0.0 <= self.reserved_discount < 1.0):
            raise ValueError("reserved_discount must be in [0, 1).")
        if not (0.0 <= self.spot_discount < 1.0):
            raise ValueError("spot_discount must be in [0, 1).")
        if self.spot_interruption_overhead < 0.0:
            raise ValueError("spot_interruption_overhead must be >= 0.")
        if not (0.0 <= self.spot_fallback_on_demand_share <= 1.0):
            raise ValueError("spot_fallback_on_demand_share must be in [0, 1].")

    def reserved_hourly_gpu_cost(self, on_demand_hourly_gpu_cost: float) -> float:
        return on_demand_hourly_gpu_cost * (1.0 - self.reserved_discount)

    def spot_effective_hourly_gpu_cost(self, on_demand_hourly_gpu_cost: float) -> float:
        blended_rate = (
            (1.0 - self.spot_fallback_on_demand_share) * (1.0 - self.spot_discount)
            + self.spot_fallback_on_demand_share
        )
        return on_demand_hourly_gpu_cost * blended_rate * (1.0 + self.spot_interruption_overhead)


@dataclass(frozen=True)
class FrontierPoint:
    """Monthly and per-1M-token costs across reserved, spot, and serverless at one RPS."""

    avg_requests_per_sec: float
    monthly_total_tokens: float
    reserved_monthly_cost_usd: float
    spot_monthly_cost_usd: float
    serverless_monthly_cost_usd: float
    reserved_cost_per_1m_usd: float | None
    spot_cost_per_1m_usd: float | None
    serverless_cost_per_1m_usd: float | None
    cheapest_tier: str

    def to_dict(self) -> dict[str, Any]:
        def _opt_round(val: float | None, digits: int = 4) -> float | None:
            return None if val is None else round(val, digits)

        return {
            "avg_requests_per_sec": round(self.avg_requests_per_sec, 4),
            "monthly_total_tokens": round(self.monthly_total_tokens, 2),
            "reserved_monthly_cost_usd": round(self.reserved_monthly_cost_usd, 2),
            "spot_monthly_cost_usd": round(self.spot_monthly_cost_usd, 2),
            "serverless_monthly_cost_usd": round(self.serverless_monthly_cost_usd, 2),
            "reserved_cost_per_1m_usd": _opt_round(self.reserved_cost_per_1m_usd, 4),
            "spot_cost_per_1m_usd": _opt_round(self.spot_cost_per_1m_usd, 4),
            "serverless_cost_per_1m_usd": _opt_round(self.serverless_cost_per_1m_usd, 4),
            "cheapest_tier": self.cheapest_tier,
        }


@dataclass(frozen=True)
class BreakEvenFrontierReport:
    """Reserved vs spot vs serverless cost frontier and crossover RPS thresholds."""

    points: tuple[FrontierPoint, ...]
    serverless_to_spot_break_even_rps: float | None
    serverless_to_reserved_break_even_rps: float | None
    spot_to_reserved_break_even_rps: float | None
    dominant_tiers: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        def _opt_round(val: float | None, digits: int = 4) -> float | None:
            return None if val is None else round(val, digits)

        return {
            "points": [p.to_dict() for p in self.points],
            "serverless_to_spot_break_even_rps": _opt_round(
                self.serverless_to_spot_break_even_rps, 4
            ),
            "serverless_to_reserved_break_even_rps": _opt_round(
                self.serverless_to_reserved_break_even_rps, 4
            ),
            "spot_to_reserved_break_even_rps": _opt_round(
                self.spot_to_reserved_break_even_rps, 4
            ),
            "dominant_tiers": list(self.dominant_tiers),
        }


def _tier_monthly_costs(
    cluster: GpuClusterSpec,
    traffic: TrafficProfile,
    pricing: PricingComparison,
    tier_config: CapacityPricingTier,
    rps: float,
) -> tuple[float, float, float, float]:
    """Return (reserved_cost, spot_cost, serverless_cost, monthly_tokens) at given RPS."""
    probe = replace(traffic, avg_requests_per_sec=rps)
    seconds_per_month = probe.hours_per_month * SECONDS_PER_HOUR
    monthly_requests = rps * seconds_per_month
    monthly_tokens = monthly_requests * (probe.avg_input_tokens + probe.avg_output_tokens)

    # Reserved: 24/7 static commitment sized for peak SLO + headroom at reserved discount.
    reserved_cluster = replace(
        cluster,
        hourly_gpu_cost_usd=tier_config.reserved_hourly_gpu_cost(cluster.hourly_gpu_cost_usd),
    )
    reserved_probe = replace(probe, autoscale_efficiency=0.0)
    reserved_auto = _compute_autoscaling(reserved_cluster, reserved_probe)
    reserved_cost = _monthly_self_hosted_cost(
        reserved_cluster, reserved_probe, reserved_auto.effective_avg_replicas
    )

    # Spot: elastic autoscaling with spot discount + interruption & fallback overhead.
    spot_cluster = replace(
        cluster,
        hourly_gpu_cost_usd=tier_config.spot_effective_hourly_gpu_cost(
            cluster.hourly_gpu_cost_usd
        ),
    )
    spot_auto = _compute_autoscaling(spot_cluster, probe)
    spot_cost = _monthly_self_hosted_cost(spot_cluster, probe, spot_auto.effective_avg_replicas)

    # Serverless: pure per-token API pricing.
    serverless_cost = monthly_requests * _api_cost_per_request(probe, pricing)
    return reserved_cost, spot_cost, serverless_cost, monthly_tokens


def _bisect_crossover_rps(
    diff_fn: Any,
    start_rps: float = 1.0,
    max_search_rps: float = 1_000_000.0,
) -> float | None:
    """Find lowest RPS where diff_fn(rps) >= 0, assuming diff_fn(0) < 0."""
    if diff_fn(0.0) >= 0.0:
        return 0.0
    lo = 0.0
    hi = max(1.0, start_rps)
    while diff_fn(hi) < 0.0:
        hi *= 2.0
        if hi > max_search_rps:
            return None
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if diff_fn(mid) >= 0.0:
            hi = mid
        else:
            lo = mid
    return hi


def compute_break_even_frontier(
    cluster: GpuClusterSpec,
    traffic: TrafficProfile,
    pricing: PricingComparison,
    rps_grid: Sequence[float] | None = None,
    tier_config: CapacityPricingTier | None = None,
    max_search_rps: float = 1_000_000.0,
) -> BreakEvenFrontierReport:
    """Compare reserved, spot, and serverless economics across an RPS frontier."""
    cfg = tier_config if tier_config is not None else CapacityPricingTier()
    grid = (
        tuple(rps_grid)
        if rps_grid is not None
        else (0.5, 1.0, 2.0, 4.0, 8.0, 12.0, 20.0, 35.0, 50.0, 100.0)
    )
    if not grid:
        raise ValueError("rps_grid must be non-empty.")
    if any(r < 0.0 for r in grid):
        raise ValueError("rps_grid values must be >= 0.")

    points: list[FrontierPoint] = []
    dominant: list[str] = []
    for rps in grid:
        res_cost, spot_cost, sls_cost, monthly_toks = _tier_monthly_costs(
            cluster, traffic, pricing, cfg, rps
        )
        costs = {
            "serverless": sls_cost,
            "spot": spot_cost,
            "reserved": res_cost,
        }
        cheapest = min(costs, key=lambda k: costs[k])
        if not dominant or dominant[-1] != cheapest:
            if cheapest not in dominant:
                dominant.append(cheapest)

        denom = monthly_toks / 1_000_000.0
        points.append(
            FrontierPoint(
                avg_requests_per_sec=rps,
                monthly_total_tokens=monthly_toks,
                reserved_monthly_cost_usd=res_cost,
                spot_monthly_cost_usd=spot_cost,
                serverless_monthly_cost_usd=sls_cost,
                reserved_cost_per_1m_usd=(res_cost / denom) if denom > 0.0 else None,
                spot_cost_per_1m_usd=(spot_cost / denom) if denom > 0.0 else None,
                serverless_cost_per_1m_usd=(sls_cost / denom) if denom > 0.0 else None,
                cheapest_tier=cheapest,
            )
        )

    start_rps = max(1.0, traffic.avg_requests_per_sec)
    sls_to_spot = _bisect_crossover_rps(
        lambda r: (
            (lambda c: c[2] - c[1])(_tier_monthly_costs(cluster, traffic, pricing, cfg, r))
        ),
        start_rps=start_rps,
        max_search_rps=max_search_rps,
    )
    sls_to_res = _bisect_crossover_rps(
        lambda r: (
            (lambda c: c[2] - c[0])(_tier_monthly_costs(cluster, traffic, pricing, cfg, r))
        ),
        start_rps=start_rps,
        max_search_rps=max_search_rps,
    )
    spot_to_res = _bisect_crossover_rps(
        lambda r: (
            (lambda c: c[1] - c[0])(_tier_monthly_costs(cluster, traffic, pricing, cfg, r))
        ),
        start_rps=start_rps,
        max_search_rps=max_search_rps,
    )

    return BreakEvenFrontierReport(
        points=tuple(points),
        serverless_to_spot_break_even_rps=sls_to_spot,
        serverless_to_reserved_break_even_rps=sls_to_res,
        spot_to_reserved_break_even_rps=spot_to_res,
        dominant_tiers=tuple(dominant),
    )


@dataclass(frozen=True)
class PrefixCacheSensitivityPoint:
    """Unit-economics impact at a specific prefix-cache hit rate."""

    hit_rate: float
    effective_prefill_tokens_per_req: float
    prefill_compute_reduction_pct: float
    effective_avg_replicas: float
    monthly_self_hosted_cost_usd: float
    cost_per_1m_input_tokens_usd: float | None
    cost_per_1m_output_tokens_usd: float | None
    cost_per_1m_blended_tokens_usd: float | None
    blended_cost_reduction_pct: float
    monthly_savings_vs_no_cache_usd: float

    def to_dict(self) -> dict[str, Any]:
        def _opt_round(val: float | None, digits: int = 4) -> float | None:
            return None if val is None else round(val, digits)

        return {
            "hit_rate": round(self.hit_rate, 4),
            "effective_prefill_tokens_per_req": round(self.effective_prefill_tokens_per_req, 2),
            "prefill_compute_reduction_pct": round(self.prefill_compute_reduction_pct, 2),
            "effective_avg_replicas": round(self.effective_avg_replicas, 4),
            "monthly_self_hosted_cost_usd": round(self.monthly_self_hosted_cost_usd, 2),
            "cost_per_1m_input_tokens_usd": _opt_round(self.cost_per_1m_input_tokens_usd, 4),
            "cost_per_1m_output_tokens_usd": _opt_round(self.cost_per_1m_output_tokens_usd, 4),
            "cost_per_1m_blended_tokens_usd": _opt_round(self.cost_per_1m_blended_tokens_usd, 4),
            "blended_cost_reduction_pct": round(self.blended_cost_reduction_pct, 2),
            "monthly_savings_vs_no_cache_usd": round(self.monthly_savings_vs_no_cache_usd, 2),
        }


@dataclass(frozen=True)
class PrefixCacheSensitivityReport:
    """Sweep of $/1M token sensitivity across prefix-cache hit rates."""

    baseline_blended_cost_per_1m_usd: float | None
    prefill_compute_discount: float
    kv_cache_overhead_ratio: float
    points: tuple[PrefixCacheSensitivityPoint, ...]
    max_blended_cost_reduction_pct: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "baseline_blended_cost_per_1m_usd": (
                None
                if self.baseline_blended_cost_per_1m_usd is None
                else round(self.baseline_blended_cost_per_1m_usd, 4)
            ),
            "prefill_compute_discount": round(self.prefill_compute_discount, 4),
            "kv_cache_overhead_ratio": round(self.kv_cache_overhead_ratio, 4),
            "points": [p.to_dict() for p in self.points],
            "max_blended_cost_reduction_pct": round(self.max_blended_cost_reduction_pct, 2),
        }


def analyze_prefix_cache_sensitivity(
    cluster: GpuClusterSpec,
    traffic: TrafficProfile,
    hit_rates: Sequence[float] = (0.0, 0.25, 0.50, 0.75, 0.90),
    prefill_compute_discount: float = 0.90,
    kv_cache_overhead_ratio: float = 0.0,
    pricing: PricingComparison | None = None,
) -> PrefixCacheSensitivityReport:
    """Measure $/1M token sensitivity to KV prefix-cache hit rate.

    Cached prefix tokens still count toward served input tokens while reducing prefill
    compute by ``hit_rate * prefill_compute_discount``. Optional ``kv_cache_overhead_ratio``
    models extra GPU headroom reserved for KV cache residency when caching is enabled.
    """
    if not hit_rates:
        raise ValueError("hit_rates must be non-empty.")
    if any(not (0.0 <= hr <= 1.0) for hr in hit_rates):
        raise ValueError("All hit_rates must be in [0, 1].")
    if not (0.0 <= prefill_compute_discount <= 1.0):
        raise ValueError("prefill_compute_discount must be in [0, 1].")
    if kv_cache_overhead_ratio < 0.0:
        raise ValueError("kv_cache_overhead_ratio must be >= 0.")

    baseline_report = calculate_unit_economics(cluster, traffic, pricing)
    baseline_cost = baseline_report.monthly_self_hosted_cost_usd
    baseline_blended = baseline_report.cost_per_1m_blended_tokens_usd

    points: list[PrefixCacheSensitivityPoint] = []
    max_reduction = 0.0

    for hr in hit_rates:
        reduction_frac = hr * prefill_compute_discount
        residual_prefill_frac = max(1e-6, 1.0 - reduction_frac)
        eff_prefill_tps = cluster.prefill_tokens_per_sec_per_replica / residual_prefill_frac
        eff_cluster = replace(cluster, prefill_tokens_per_sec_per_replica=eff_prefill_tps)
        eff_traffic = (
            replace(
                traffic,
                headroom_buffer_ratio=traffic.headroom_buffer_ratio + kv_cache_overhead_ratio,
            )
            if hr > 0.0 and kv_cache_overhead_ratio > 0.0
            else traffic
        )

        rep = calculate_unit_economics(eff_cluster, eff_traffic, pricing)
        blended = rep.cost_per_1m_blended_tokens_usd
        if baseline_blended is not None and baseline_blended > 0.0 and blended is not None:
            blended_red_pct = (baseline_blended - blended) / baseline_blended * 100.0
        else:
            blended_red_pct = 0.0
        if blended_red_pct > max_reduction:
            max_reduction = blended_red_pct

        points.append(
            PrefixCacheSensitivityPoint(
                hit_rate=hr,
                effective_prefill_tokens_per_req=traffic.avg_input_tokens * (1.0 - reduction_frac),
                prefill_compute_reduction_pct=reduction_frac * 100.0,
                effective_avg_replicas=rep.autoscaling.effective_avg_replicas,
                monthly_self_hosted_cost_usd=rep.monthly_self_hosted_cost_usd,
                cost_per_1m_input_tokens_usd=rep.cost_per_1m_input_tokens_usd,
                cost_per_1m_output_tokens_usd=rep.cost_per_1m_output_tokens_usd,
                cost_per_1m_blended_tokens_usd=blended,
                blended_cost_reduction_pct=blended_red_pct,
                monthly_savings_vs_no_cache_usd=baseline_cost - rep.monthly_self_hosted_cost_usd,
            )
        )

    return PrefixCacheSensitivityReport(
        baseline_blended_cost_per_1m_usd=baseline_blended,
        prefill_compute_discount=prefill_compute_discount,
        kv_cache_overhead_ratio=kv_cache_overhead_ratio,
        points=tuple(points),
        max_blended_cost_reduction_pct=max_reduction,
    )


def run_benchmark(scenarios: int = 40) -> dict[str, Any]:
    """Run a fast deterministic stress benchmark across all serving-cost engines."""
    if scenarios < 1:
        raise ValueError("scenarios must be >= 1.")

    base_cluster, base_traffic, base_pricing = default_demo_scenario()
    t0 = time.perf_counter()

    acc = 0.0
    for i in range(scenarios):
        scale = 0.5 + (i % 10) * 0.45
        peak_ratio = 1.5 + (i % 5) * 0.4
        cluster = replace(
            base_cluster,
            hourly_gpu_cost_usd=base_cluster.hourly_gpu_cost_usd * (0.85 + (i % 4) * 0.1),
        )
        traffic = replace(
            base_traffic,
            avg_requests_per_sec=base_traffic.avg_requests_per_sec * scale,
            peak_to_avg_ratio=peak_ratio,
        )
        rep = calculate_unit_economics(cluster, traffic, base_pricing)
        diurnal = simulate_diurnal_24h(
            cluster,
            traffic,
            scale_down_lag_hours=i % 3,
            prefix_cache_hit_rate=(i % 5) * 0.2,
        )
        acc += rep.monthly_self_hosted_cost_usd + diurnal.monthly_projected_cost_usd

    frontier = compute_break_even_frontier(
        base_cluster,
        base_traffic,
        base_pricing,
        rps_grid=(0.5, 1.0, 2.0, 4.0, 8.0, 12.0, 20.0, 35.0, 50.0, 80.0, 120.0, 200.0),
    )
    prefix_report = analyze_prefix_cache_sensitivity(
        base_cluster,
        base_traffic,
        hit_rates=(0.0, 0.2, 0.4, 0.6, 0.8, 0.95),
        pricing=base_pricing,
    )
    acc += sum(p.spot_monthly_cost_usd for p in frontier.points)
    acc += sum(p.monthly_self_hosted_cost_usd for p in prefix_report.points)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    checksum = hashlib.sha256(f"{scenarios}:{acc:.4f}".encode("utf-8")).hexdigest()[:16]

    return {
        "mode": "bench",
        "scenarios": scenarios,
        "simulated_hours": scenarios * 24,
        "frontier_points": len(frontier.points),
        "prefix_cache_points": len(prefix_report.points),
        "elapsed_ms": round(elapsed_ms, 3),
        "throughput_scenarios_per_sec": round(
            scenarios / max(elapsed_ms / 1000.0, 1e-6), 1
        ),
        "checksum": checksum,
        "sample_receipt": {
            "serverless_to_spot_break_even_rps": (
                None
                if frontier.serverless_to_spot_break_even_rps is None
                else round(frontier.serverless_to_spot_break_even_rps, 4)
            ),
            "serverless_to_reserved_break_even_rps": (
                None
                if frontier.serverless_to_reserved_break_even_rps is None
                else round(frontier.serverless_to_reserved_break_even_rps, 4)
            ),
            "dominant_tiers": list(frontier.dominant_tiers),
            "max_prefix_cache_blended_reduction_pct": round(
                prefix_report.max_blended_cost_reduction_pct, 2
            ),
        },
    }
