"""Multi-Region Active-Active AI Routing, Prefix-Cache Affinity & Fairness Lab.

Python 3.10+ stdlib only (zero external dependencies).
Deterministically models 5 global AI traffic routing policies across 5 global
GPU regions and 4 failure/load scenarios. Computes physics-grounded TTFT
percentiles (p50/p95/p99), prefix-cache hit rate & prefill compute savings,
Jain's fairness index across whale vs. standard tenants, EU GDPR data
residency compliance, regional GPU saturation, 429 shed rate, and $/1M-token
effective serving cost.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "multiregion_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "multi-region-active-active-ai-routing-lab"

REGION_ORDER: tuple[str, ...] = (
    "us_east_va",
    "us_west_or",
    "eu_central_fra",
    "ap_northeast_tyo",
    "ap_south_mum",
)

REGION_CATALOG: dict[str, dict[str, Any]] = {
    "us_east_va": {
        "id": "us_east_va",
        "name": "US-East (Virginia)",
        "short_label": "US-East",
        "is_eu": False,
        "capacity_rps": 480.0,
        "demand_share": 0.32,
        "gpu_cost_per_hr": 3.20,
        "kv_cache_gb": 2560,
        "description": "Primary North America hub with largest H100/B200 pool and highest baseline demand.",
    },
    "us_west_or": {
        "id": "us_west_or",
        "name": "US-West (Oregon)",
        "short_label": "US-West",
        "is_eu": False,
        "capacity_rps": 340.0,
        "demand_share": 0.20,
        "gpu_cost_per_hr": 3.10,
        "kv_cache_gb": 1920,
        "description": "Hydro-powered US failover peer with low fiber RTT to US-East and Trans-Pacific routes.",
    },
    "eu_central_fra": {
        "id": "eu_central_fra",
        "name": "EU-Central (Frankfurt)",
        "short_label": "EU-Central",
        "is_eu": True,
        "capacity_rps": 380.0,
        "demand_share": 0.24,
        "gpu_cost_per_hr": 3.55,
        "kv_cache_gb": 2048,
        "description": "GDPR-fenced European GPU region anchoring regulated EU prompt and KV-cache residency.",
    },
    "ap_northeast_tyo": {
        "id": "ap_northeast_tyo",
        "name": "AP-Northeast (Tokyo)",
        "short_label": "AP-Tokyo",
        "is_eu": False,
        "capacity_rps": 280.0,
        "demand_share": 0.14,
        "gpu_cost_per_hr": 3.45,
        "kv_cache_gb": 1536,
        "description": "East Asia GPU cluster serving low-latency Pacific traffic and US-West overflow.",
    },
    "ap_south_mum": {
        "id": "ap_south_mum",
        "name": "AP-South (Mumbai)",
        "short_label": "AP-Mumbai",
        "is_eu": False,
        "capacity_rps": 220.0,
        "demand_share": 0.10,
        "gpu_cost_per_hr": 2.85,
        "kv_cache_gb": 1280,
        "description": "Cost-efficient South Asia cluster with strong connectivity to Europe and East Asia.",
    },
}

RTT_MS: dict[str, dict[str, float]] = {
    "us_east_va": {
        "us_east_va": 14.0,
        "us_west_or": 68.0,
        "eu_central_fra": 92.0,
        "ap_northeast_tyo": 168.0,
        "ap_south_mum": 212.0,
    },
    "us_west_or": {
        "us_east_va": 68.0,
        "us_west_or": 14.0,
        "eu_central_fra": 144.0,
        "ap_northeast_tyo": 108.0,
        "ap_south_mum": 236.0,
    },
    "eu_central_fra": {
        "us_east_va": 92.0,
        "us_west_or": 144.0,
        "eu_central_fra": 14.0,
        "ap_northeast_tyo": 224.0,
        "ap_south_mum": 128.0,
    },
    "ap_northeast_tyo": {
        "us_east_va": 168.0,
        "us_west_or": 108.0,
        "eu_central_fra": 224.0,
        "ap_northeast_tyo": 14.0,
        "ap_south_mum": 134.0,
    },
    "ap_south_mum": {
        "us_east_va": 212.0,
        "us_west_or": 236.0,
        "eu_central_fra": 128.0,
        "ap_northeast_tyo": 134.0,
        "ap_south_mum": 14.0,
    },
}

POLICY_ORDER: tuple[str, ...] = (
    "nearest_geo",
    "round_robin_active",
    "prefix_cache_affinity",
    "latency_slo_hedged",
    "drf_tenant_fair_affinity",
)

POLICY_CATALOG: dict[str, dict[str, Any]] = {
    "nearest_geo": {
        "id": "nearest_geo",
        "name": "Nearest-Geo DNS",
        "short_label": "Nearest-Geo",
        "prefix_locality_factor": 0.52,
        "respects_eu_sovereignty": True,
        "fairness_protection": 0.10,
        "hedging_overhead": 0.00,
        "tail_dampening": 1.00,
        "failover_spill_efficiency": 0.15,
        "description": "Pins users to the closest region with minimal overflow spillover and FIFO queues.",
    },
    "round_robin_active": {
        "id": "round_robin_active",
        "name": "Global Active-Active Round Robin",
        "short_label": "Round-Robin",
        "prefix_locality_factor": 0.18,
        "respects_eu_sovereignty": False,
        "fairness_protection": 0.20,
        "hedging_overhead": 0.00,
        "tail_dampening": 0.96,
        "failover_spill_efficiency": 0.85,
        "description": "Spreads global requests across all 5 GPU regions by capacity, breaking prefix locality and EU residency.",
    },
    "prefix_cache_affinity": {
        "id": "prefix_cache_affinity",
        "name": "Prefix-Cache Consistent-Hash Affinity",
        "short_label": "Prefix-Affinity",
        "prefix_locality_factor": 0.94,
        "respects_eu_sovereignty": True,
        "fairness_protection": 0.35,
        "hedging_overhead": 0.00,
        "tail_dampening": 0.90,
        "failover_spill_efficiency": 0.82,
        "description": "Hashes prompt prefixes to warm regional KV-cache pools with headroom-aware failover and EU fencing.",
    },
    "latency_slo_hedged": {
        "id": "latency_slo_hedged",
        "name": "Latency-SLO Hedged Routing",
        "short_label": "SLO-Hedged",
        "prefix_locality_factor": 0.72,
        "respects_eu_sovereignty": True,
        "fairness_protection": 0.45,
        "hedging_overhead": 0.08,
        "tail_dampening": 0.52,
        "failover_spill_efficiency": 0.92,
        "description": "Dispatches speculative backup requests for slow tails to compress p99 TTFT at an 8% compute premium.",
    },
    "drf_tenant_fair_affinity": {
        "id": "drf_tenant_fair_affinity",
        "name": "DRF Tenant-Fair Prefix Affinity",
        "short_label": "DRF-Fair Affinity",
        "prefix_locality_factor": 0.88,
        "respects_eu_sovereignty": True,
        "fairness_protection": 0.94,
        "hedging_overhead": 0.03,
        "tail_dampening": 0.82,
        "failover_spill_efficiency": 0.88,
        "description": "Combines Dominant Resource Fairness tenant isolation with prefix-cache affinity, EU fencing, and brownout spillover.",
    },
}

SCENARIO_ORDER: tuple[str, ...] = (
    "steady_global",
    "us_east_brownout",
    "eu_sovereignty_lock",
    "whale_tenant_burst",
)

SCENARIO_CATALOG: dict[str, dict[str, Any]] = {
    "steady_global": {
        "id": "steady_global",
        "name": "Steady Global Traffic",
        "short_label": "Steady Global",
        "capacity_mults": {
            "us_east_va": 1.0,
            "us_west_or": 1.0,
            "eu_central_fra": 1.0,
            "ap_northeast_tyo": 1.0,
            "ap_south_mum": 1.0,
        },
        "demand_mults": {
            "us_east_va": 1.0,
            "us_west_or": 1.0,
            "eu_central_fra": 1.0,
            "ap_northeast_tyo": 1.0,
            "ap_south_mum": 1.0,
        },
        "eu_sovereignty_enforced": False,
        "whale_burst_mult": 1.0,
        "description": "Nominal 5-region GPU availability with balanced diurnal demand across Americas, Europe, and APAC.",
    },
    "us_east_brownout": {
        "id": "us_east_brownout",
        "name": "US-East GPU Brownout (60% Loss)",
        "short_label": "US-East Brownout",
        "capacity_mults": {
            "us_east_va": 0.40,
            "us_west_or": 1.0,
            "eu_central_fra": 1.0,
            "ap_northeast_tyo": 1.0,
            "ap_south_mum": 1.0,
        },
        "demand_mults": {
            "us_east_va": 1.0,
            "us_west_or": 1.0,
            "eu_central_fra": 1.0,
            "ap_northeast_tyo": 1.0,
            "ap_south_mum": 1.0,
        },
        "eu_sovereignty_enforced": True,
        "whale_burst_mult": 1.0,
        "description": "US-East loses 60% of GPU capacity while EU GDPR residency remains locked; tests clean brownout failover.",
    },
    "eu_sovereignty_lock": {
        "id": "eu_sovereignty_lock",
        "name": "EU GDPR Sovereignty Lock + Surge",
        "short_label": "EU Sovereignty Lock",
        "capacity_mults": {
            "us_east_va": 1.0,
            "us_west_or": 1.0,
            "eu_central_fra": 1.0,
            "ap_northeast_tyo": 1.0,
            "ap_south_mum": 1.0,
        },
        "demand_mults": {
            "us_east_va": 1.0,
            "us_west_or": 1.0,
            "eu_central_fra": 1.45,
            "ap_northeast_tyo": 1.0,
            "ap_south_mum": 1.0,
        },
        "eu_sovereignty_enforced": True,
        "whale_burst_mult": 1.0,
        "description": "Strict GDPR data-residency fencing during a 1.45x European traffic surge; zero EU prompts may exit Frankfurt.",
    },
    "whale_tenant_burst": {
        "id": "whale_tenant_burst",
        "name": "Whale Tenant 2.2x Burst",
        "short_label": "Whale Burst",
        "capacity_mults": {
            "us_east_va": 1.0,
            "us_west_or": 1.0,
            "eu_central_fra": 1.0,
            "ap_northeast_tyo": 1.0,
            "ap_south_mum": 1.0,
        },
        "demand_mults": {
            "us_east_va": 1.25,
            "us_west_or": 1.15,
            "eu_central_fra": 1.0,
            "ap_northeast_tyo": 1.0,
            "ap_south_mum": 1.0,
        },
        "eu_sovereignty_enforced": False,
        "whale_burst_mult": 2.2,
        "description": "Single enterprise tenant launches a batch backfill burst, threatening to starve standard tenants without DRF.",
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "policy_id": "drf_tenant_fair_affinity",
    "scenario_id": "steady_global",
    "total_rps": 1200,
    "shared_prefix_ratio": 0.65,
    "whale_traffic_share": 0.25,
    "ttft_slo_ms": 500,
    "failover_headroom_pct": 25,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "total_rps": (50.0, 4000.0),
    "shared_prefix_ratio": (0.0, 0.95),
    "whale_traffic_share": (0.05, 0.85),
    "ttft_slo_ms": (150.0, 1500.0),
    "failover_headroom_pct": (10.0, 50.0),
}


def _round2(value: float) -> float:
    return round(float(value), 2)


def _round4(value: float) -> float:
    return round(float(value), 4)


def _validate_num(name: str, value: Any, lo: float, hi: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite number in [{lo}, {hi}]")
    try:
        fval = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} overflows float range [{lo}, {hi}]") from exc
    if not math.isfinite(fval) or fval < lo or fval > hi:
        raise ValueError(f"{name} must be a finite number in [{lo}, {hi}], got {value!r}")
    return fval


def list_multiregion_catalog() -> dict[str, Any]:
    """Return deep copies of routing policies, GPU regions, scenarios, RTT matrix, and defaults."""
    return {
        "policies": copy.deepcopy(POLICY_CATALOG),
        "regions": copy.deepcopy(REGION_CATALOG),
        "scenarios": copy.deepcopy(SCENARIO_CATALOG),
        "rtt_ms": copy.deepcopy(RTT_MS),
        "policy_order": list(POLICY_ORDER),
        "region_order": list(REGION_ORDER),
        "scenario_order": list(SCENARIO_ORDER),
        "default_config": copy.deepcopy(DEFAULT_CONFIG),
    }


def _normalize_config(config: dict[str, Any] | None) -> dict[str, Any]:
    if config is None:
        raw: dict[str, Any] = {}
    elif isinstance(config, dict):
        raw = config
    else:
        raise ValueError(f"config must be a dict or None, got {type(config).__name__}")

    unknown = sorted(set(raw.keys()) - _ALLOWED_KEYS)
    if unknown:
        raise KeyError(f"Unknown config key(s): {', '.join(unknown)}")

    policy_id = raw.get("policy_id", DEFAULT_CONFIG["policy_id"])
    if not isinstance(policy_id, str) or policy_id not in POLICY_CATALOG:
        raise KeyError(
            f"Unknown policy_id {policy_id!r}. Valid policies: {', '.join(POLICY_ORDER)}"
        )

    scenario_id = raw.get("scenario_id", DEFAULT_CONFIG["scenario_id"])
    if not isinstance(scenario_id, str) or scenario_id not in SCENARIO_CATALOG:
        raise KeyError(
            f"Unknown scenario_id {scenario_id!r}. Valid scenarios: {', '.join(SCENARIO_ORDER)}"
        )

    cfg: dict[str, Any] = {
        "policy_id": policy_id,
        "scenario_id": scenario_id,
    }
    for key, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(key, DEFAULT_CONFIG[key])
        fval = _validate_num(key, val, lo, hi)
        if key in ("total_rps", "ttft_slo_ms", "failover_headroom_pct"):
            cfg[key] = int(round(fval)) if isinstance(val, int) else _round2(fval)
        else:
            cfg[key] = _round4(fval)

    return cfg


def _evaluate_policy(
    policy: dict[str, Any],
    scenario: dict[str, Any],
    total_rps: float,
    shared_prefix_ratio: float,
    whale_traffic_share: float,
    ttft_slo_ms: float,
    failover_headroom_pct: float,
) -> dict[str, Any]:
    """Deterministic multi-region routing, prefix-cache, fairness, and GDPR physics engine."""
    raw_demand: dict[str, float] = {
        rid: total_rps * REGION_CATALOG[rid]["demand_share"] * scenario["demand_mults"][rid]
        for rid in REGION_ORDER
    }
    effective_total_rps = sum(raw_demand.values())

    # Preliminary prefix-cache hit estimate increases effective prefill capacity
    prelim_hit = min(0.95, shared_prefix_ratio * policy["prefix_locality_factor"] * 0.95)
    cap_gain = 1.0 + 0.45 * prelim_hit
    hedge_div = 1.0 + policy["hedging_overhead"]

    eff_cap: dict[str, float] = {
        rid: REGION_CATALOG[rid]["capacity_rps"] * scenario["capacity_mults"][rid] * cap_gain / hedge_div
        for rid in REGION_ORDER
    }
    soft_mult = max(0.50, min(0.90, 1.0 - failover_headroom_pct / 100.0))
    soft_cap: dict[str, float] = {rid: eff_cap[rid] * soft_mult for rid in REGION_ORDER}

    # Flow matrix: flow[src][dst] in RPS
    flow: dict[str, dict[str, float]] = {
        src: {dst: 0.0 for dst in REGION_ORDER} for src in REGION_ORDER
    }

    eu_locked = bool(scenario["eu_sovereignty_enforced"])
    respects_eu = bool(policy["respects_eu_sovereignty"])

    if policy["id"] == "round_robin_active":
        total_eff_cap = max(1e-6, sum(eff_cap.values()))
        for src in REGION_ORDER:
            dem = raw_demand[src]
            for dst in REGION_ORDER:
                flow[src][dst] = dem * (eff_cap[dst] / total_eff_cap)
    else:
        # Phase 1: local placement up to soft_cap (or full eff_cap if EU-locked)
        region_load: dict[str, float] = {rid: 0.0 for rid in REGION_ORDER}
        overflow: dict[str, float] = {rid: 0.0 for rid in REGION_ORDER}
        for src in REGION_ORDER:
            dem = raw_demand[src]
            is_eu_src = bool(REGION_CATALOG[src]["is_eu"])
            if is_eu_src and eu_locked and respects_eu:
                # Strictly fence EU traffic inside EU-Central
                flow[src][src] = dem
                region_load[src] += dem
                overflow[src] = 0.0
            else:
                local_limit = eff_cap[src] if policy["id"] == "nearest_geo" else soft_cap[src]
                placed = min(dem, local_limit)
                flow[src][src] = placed
                region_load[src] += placed
                overflow[src] = max(0.0, dem - placed)

        # Phase 2: spillover excess to lowest-RTT peer regions with remaining capacity
        spill_eff = float(policy["failover_spill_efficiency"])
        for src in REGION_ORDER:
            rem_total = overflow[src]
            if rem_total <= 0.0:
                continue
            spillable = rem_total * spill_eff
            unspillable = rem_total - spillable

            peers = [dst for dst in REGION_ORDER if dst != src]
            peers.sort(key=lambda d: RTT_MS[src][d])
            for dst in peers:
                if spillable <= 0.0:
                    break
                # Keep EU cluster clean during EU lock if non-EU overflows
                if eu_locked and respects_eu and REGION_CATALOG[dst]["is_eu"] and not REGION_CATALOG[src]["is_eu"]:
                    continue
                avail = max(0.0, eff_cap[dst] - region_load[dst])
                if avail <= 0.0:
                    continue
                moved = min(spillable, avail)
                flow[src][dst] += moved
                region_load[dst] += moved
                spillable -= moved

            # Any remaining overflow stays on home region (causes saturation / 429 shedding)
            leftover = spillable + unspillable
            if leftover > 0.0:
                flow[src][src] += leftover
                region_load[src] += leftover

    # Per-region saturation, shedding, and failover breakdown
    routed_in: dict[str, float] = {
        dst: sum(flow[src][dst] for src in REGION_ORDER) for dst in REGION_ORDER
    }
    served_rps: dict[str, float] = {}
    shed_rps: dict[str, float] = {}
    raw_util: dict[str, float] = {}
    q_ms: dict[str, float] = {}

    for rid in REGION_ORDER:
        rin = routed_in[rid]
        cap = max(1e-6, eff_cap[rid])
        u_raw = rin / cap
        raw_util[rid] = u_raw
        served_rps[rid] = min(rin, cap)
        shed_rps[rid] = max(0.0, rin - cap)
        u_q = min(0.96, u_raw)
        q_ms[rid] = 28.0 * (u_q / (1.0 - u_q))

    total_served_rps = sum(served_rps.values())
    total_shed_rps = sum(shed_rps.values())
    shed_429_rate_pct = (total_shed_rps / max(1e-6, effective_total_rps)) * 100.0

    # Local vs. cross-region traffic & weighted RTT
    local_rps = sum(flow[r][r] for r in REGION_ORDER)
    local_frac = local_rps / max(1e-6, effective_total_rps)
    cross_frac = max(0.0, 1.0 - local_frac)

    avg_rtt_ms = (
        sum(flow[s][d] * RTT_MS[s][d] for s in REGION_ORDER for d in REGION_ORDER)
        / max(1e-6, effective_total_rps)
    )

    # EU GDPR data residency compliance
    eu_origin_rps = raw_demand["eu_central_fra"]
    eu_outside_rps = sum(
        flow["eu_central_fra"][dst]
        for dst in REGION_ORDER
        if not REGION_CATALOG[dst]["is_eu"]
    )
    eu_gdpr_violations = int(round(eu_outside_rps))
    eu_gdpr_compliance_pct = max(
        0.0, min(100.0, 100.0 * (1.0 - eu_outside_rps / max(1e-6, eu_origin_rps)))
    )

    # Prefix-cache hit rate & prefill compute savings
    avg_sat_frac = sum(min(1.0, raw_util[r]) for r in REGION_ORDER) / len(REGION_ORDER)
    eviction_factor = max(0.72, 1.0 - 0.18 * avg_sat_frac)
    cache_hit_rate = min(
        0.95,
        max(
            0.0,
            shared_prefix_ratio
            * policy["prefix_locality_factor"]
            * (0.35 + 0.65 * local_frac)
            * eviction_factor,
        ),
    )
    prefix_cache_hit_rate_pct = cache_hit_rate * 100.0
    prefill_compute_savings_pct = cache_hit_rate * 82.0

    # Global TTFT percentiles (ms): RTT + prefill compute + M/M/1 queueing + HoL jitter
    prefill_ms = 195.0 * (1.0 - prefill_compute_savings_pct / 100.0)
    avg_q_ms = sum(routed_in[r] * q_ms[r] for r in REGION_ORDER) / max(1e-6, effective_total_rps)
    max_q_ms = max(q_ms.values())

    eff_whale = min(0.92, whale_traffic_share * scenario["whale_burst_mult"])
    hol_jitter_ms = 140.0 * eff_whale * (1.0 - policy["fairness_protection"])

    rtt_p50_ms = avg_rtt_ms
    rtt_p95_ms = avg_rtt_ms + cross_frac * 58.0 + 8.0
    rtt_p99_ms = avg_rtt_ms + cross_frac * 105.0 + 18.0

    p50_ttft_ms = rtt_p50_ms + prefill_ms + avg_q_ms * 0.65
    p95_ttft_ms = max(
        p50_ttft_ms + 15.0,
        rtt_p95_ms
        + prefill_ms * 1.18
        + (avg_q_ms * 1.35 + max_q_ms * 0.25 + hol_jitter_ms * 0.65) * policy["tail_dampening"],
    )
    p99_ttft_ms = max(
        p95_ttft_ms + 20.0,
        rtt_p99_ms
        + prefill_ms * 1.32
        + (avg_q_ms * 1.95 + max_q_ms * 0.55 + hol_jitter_ms * 1.30) * policy["tail_dampening"],
    )

    # Jain's Fairness Index across 1 Whale/Enterprise cohort + 3 Standard tenant cohorts
    global_util = min(1.2, effective_total_rps / max(1e-6, sum(eff_cap.values())))
    contention = min(1.0, 0.35 + 0.65 * global_util)
    unfair_skew = eff_whale * contention * (1.0 - policy["fairness_protection"])
    x_whale = 1.0 + 0.85 * unfair_skew
    x_std = max(0.12, 1.0 - 0.78 * unfair_skew)
    cohorts = (x_whale, x_std, x_std, x_std)
    sum_x = sum(cohorts)
    sum_x2 = sum(x * x for x in cohorts)
    jains_fairness_index = (sum_x * sum_x) / (len(cohorts) * sum_x2)

    # Effective serving cost ($/1M tokens)
    weighted_gpu_hr = (
        sum(served_rps[r] * REGION_CATALOG[r]["gpu_cost_per_hr"] for r in REGION_ORDER)
        / max(1e-6, total_served_rps)
    )
    gpu_cost_mult = weighted_gpu_hr / 3.25
    compute_mult = 1.0 - 0.55 * (prefill_compute_savings_pct / 100.0)
    cost_per_1m_tokens_usd = (
        1.85 * gpu_cost_mult * compute_mult * (1.0 + policy["hedging_overhead"])
        + 0.18 * cross_frac
    )

    # Per-region metrics payload
    region_metrics: list[dict[str, Any]] = []
    for rid in REGION_ORDER:
        reg = REGION_CATALOG[rid]
        r_local_frac = flow[rid][rid] / max(1e-6, routed_in[rid]) if routed_in[rid] > 0.0 else 1.0
        r_hit_pct = min(
            95.0,
            shared_prefix_ratio
            * policy["prefix_locality_factor"]
            * (0.35 + 0.65 * r_local_frac)
            * max(0.72, 1.0 - 0.18 * min(1.0, raw_util[rid]))
            * 100.0,
        )
        failover_out_rps = sum(flow[rid][dst] for dst in REGION_ORDER if dst != rid)
        failover_in_rps = sum(flow[src][rid] for src in REGION_ORDER if src != rid)
        region_metrics.append(
            {
                "region_id": rid,
                "region_name": reg["name"],
                "region_short": reg["short_label"],
                "is_eu": reg["is_eu"],
                "origin_demand_rps": _round2(raw_demand[rid]),
                "routed_in_rps": _round2(routed_in[rid]),
                "served_rps": _round2(served_rps[rid]),
                "shed_rps": _round2(shed_rps[rid]),
                "effective_capacity_rps": _round2(eff_cap[rid]),
                "saturation_pct": _round2(min(100.0, raw_util[rid] * 100.0)),
                "offered_load_pct": _round2(raw_util[rid] * 100.0),
                "prefix_hit_rate_pct": _round2(r_hit_pct),
                "failover_out_rps": _round2(failover_out_rps),
                "failover_in_rps": _round2(failover_in_rps),
                "queue_delay_ms": _round2(q_ms[rid]),
            }
        )

    # Verdict
    if eu_gdpr_violations > 0 and eu_locked:
        verdict_code = "FAIL_GDPR"
        verdict_label = "FAIL — EU Data Sovereignty Violation"
        pass_all = False
    elif shed_429_rate_pct > 5.0:
        verdict_code = "FAIL_SHEDDING"
        verdict_label = "FAIL — Regional Overload & 429 Shedding"
        pass_all = False
    elif jains_fairness_index < 0.85:
        verdict_code = "WARN_FAIRNESS"
        verdict_label = "WARN — Whale Tenant Starvation"
        pass_all = False
    elif p95_ttft_ms > ttft_slo_ms:
        verdict_code = "WARN_SLO"
        verdict_label = "WARN — p95 TTFT Exceeds SLO"
        pass_all = False
    else:
        verdict_code = "PASS"
        verdict_label = "PASS — SLO, Fairness & Sovereignty Met"
        pass_all = True

    max_sat_pct = max(rm["saturation_pct"] for rm in region_metrics)
    avg_sat_pct = sum(rm["saturation_pct"] for rm in region_metrics) / len(region_metrics)

    return {
        "policy_id": policy["id"],
        "policy_name": policy["name"],
        "policy_short": policy["short_label"],
        "scenario_id": scenario["id"],
        "scenario_name": scenario["name"],
        "effective_total_rps": _round2(effective_total_rps),
        "served_total_rps": _round2(total_served_rps),
        "p50_ttft_ms": _round2(p50_ttft_ms),
        "p95_ttft_ms": _round2(p95_ttft_ms),
        "p99_ttft_ms": _round2(p99_ttft_ms),
        "avg_rtt_ms": _round2(avg_rtt_ms),
        "prefill_ms": _round2(prefill_ms),
        "prefix_cache_hit_rate_pct": _round2(prefix_cache_hit_rate_pct),
        "prefill_compute_savings_pct": _round2(prefill_compute_savings_pct),
        "jains_fairness_index": _round4(jains_fairness_index),
        "whale_service_ratio": _round2(x_whale),
        "standard_service_ratio": _round2(x_std),
        "eu_gdpr_compliance_pct": _round2(eu_gdpr_compliance_pct),
        "eu_gdpr_violations": eu_gdpr_violations,
        "max_region_saturation_pct": _round2(max_sat_pct),
        "avg_region_saturation_pct": _round2(avg_sat_pct),
        "shed_429_rate_pct": _round2(shed_429_rate_pct),
        "cross_region_traffic_pct": _round2(cross_frac * 100.0),
        "cost_per_1m_tokens_usd": _round4(cost_per_1m_tokens_usd),
        "slo_met": p95_ttft_ms <= ttft_slo_ms,
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "pass_all": pass_all,
        "regions": region_metrics,
    }


def simulate_multiregion(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic multi-region active-active AI routing simulation."""
    cfg = _normalize_config(config)
    policy = POLICY_CATALOG[cfg["policy_id"]]
    scenario = SCENARIO_CATALOG[cfg["scenario_id"]]

    primary = _evaluate_policy(
        policy=policy,
        scenario=scenario,
        total_rps=float(cfg["total_rps"]),
        shared_prefix_ratio=float(cfg["shared_prefix_ratio"]),
        whale_traffic_share=float(cfg["whale_traffic_share"]),
        ttft_slo_ms=float(cfg["ttft_slo_ms"]),
        failover_headroom_pct=float(cfg["failover_headroom_pct"]),
    )

    policy_comparison = [
        _evaluate_policy(
            policy=POLICY_CATALOG[pid],
            scenario=scenario,
            total_rps=float(cfg["total_rps"]),
            shared_prefix_ratio=float(cfg["shared_prefix_ratio"]),
            whale_traffic_share=float(cfg["whale_traffic_share"]),
            ttft_slo_ms=float(cfg["ttft_slo_ms"]),
            failover_headroom_pct=float(cfg["failover_headroom_pct"]),
        )
        for pid in POLICY_ORDER
    ]

    return {
        "config": cfg,
        "policy": copy.deepcopy(policy),
        "scenario": copy.deepcopy(scenario),
        "latency": {
            "p50_ttft_ms": primary["p50_ttft_ms"],
            "p95_ttft_ms": primary["p95_ttft_ms"],
            "p99_ttft_ms": primary["p99_ttft_ms"],
            "avg_rtt_ms": primary["avg_rtt_ms"],
            "prefill_ms": primary["prefill_ms"],
            "ttft_slo_ms": float(cfg["ttft_slo_ms"]),
            "slo_met": primary["slo_met"],
        },
        "cache": {
            "prefix_cache_hit_rate_pct": primary["prefix_cache_hit_rate_pct"],
            "prefill_compute_savings_pct": primary["prefill_compute_savings_pct"],
            "cross_region_traffic_pct": primary["cross_region_traffic_pct"],
        },
        "fairness": {
            "jains_fairness_index": primary["jains_fairness_index"],
            "whale_service_ratio": primary["whale_service_ratio"],
            "standard_service_ratio": primary["standard_service_ratio"],
        },
        "sovereignty": {
            "eu_gdpr_compliance_pct": primary["eu_gdpr_compliance_pct"],
            "eu_gdpr_violations": primary["eu_gdpr_violations"],
            "eu_sovereignty_enforced": bool(scenario["eu_sovereignty_enforced"]),
        },
        "capacity_cost": {
            "effective_total_rps": primary["effective_total_rps"],
            "served_total_rps": primary["served_total_rps"],
            "max_region_saturation_pct": primary["max_region_saturation_pct"],
            "avg_region_saturation_pct": primary["avg_region_saturation_pct"],
            "shed_429_rate_pct": primary["shed_429_rate_pct"],
            "cost_per_1m_tokens_usd": primary["cost_per_1m_tokens_usd"],
        },
        "verdict": {
            "code": primary["verdict_code"],
            "label": primary["verdict_label"],
            "pass_all": primary["pass_all"],
        },
        "regions": primary["regions"],
        "policy_comparison": [
            {k: v for k, v in row.items() if k != "regions"} for row in policy_comparison
        ],
        "mode": "live_python_simulator",
    }


def sign_receipt(body: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical timestamp-free SHA-256 signature over sorted compact JSON."""
    clean = {k: v for k, v in body.items() if k != "signature"}
    digest = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return {**clean, "signature": digest}


def verify_receipt(receipt: dict[str, Any]) -> bool:
    """Verify canonical SHA-256 signature on a receipt dict."""
    if not isinstance(receipt, dict):
        return False
    claimed = receipt.get("signature")
    if not isinstance(claimed, str) or len(claimed) != 64:
        return False
    clean = {k: v for k, v in receipt.items() if k != "signature"}
    expected = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return claimed == expected


def run_multiregion_suite(
    *,
    write_receipt: bool = False,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run all 5 policies x 4 scenarios, verify 8 physics invariants, and emit signed receipt."""
    default_sim = simulate_multiregion(DEFAULT_CONFIG)

    sweep = [
        simulate_multiregion({"policy_id": pid, "scenario_id": sid})
        for sid in SCENARIO_ORDER
        for pid in POLICY_ORDER
    ]

    # Reference benchmark presets
    preset_specs = [
        ("steady_drf", "drf_tenant_fair_affinity", "steady_global", 1200, 0.65, 0.25),
        ("steady_prefix", "prefix_cache_affinity", "steady_global", 1200, 0.70, 0.25),
        ("steady_round_robin", "round_robin_active", "steady_global", 1200, 0.70, 0.25),
        ("brownout_drf", "drf_tenant_fair_affinity", "us_east_brownout", 1200, 0.65, 0.25),
        ("brownout_nearest", "nearest_geo", "us_east_brownout", 1200, 0.65, 0.25),
        ("eu_lock_drf", "drf_tenant_fair_affinity", "eu_sovereignty_lock", 1200, 0.65, 0.25),
        ("eu_lock_rr_fail", "round_robin_active", "eu_sovereignty_lock", 1200, 0.65, 0.25),
        ("whale_burst_drf", "drf_tenant_fair_affinity", "whale_tenant_burst", 1200, 0.65, 0.50),
    ]
    benchmarks: list[dict[str, Any]] = []
    for bid, pid, sid, rps, pr, wh in preset_specs:
        sim = simulate_multiregion(
            {
                "policy_id": pid,
                "scenario_id": sid,
                "total_rps": rps,
                "shared_prefix_ratio": pr,
                "whale_traffic_share": wh,
            }
        )
        benchmarks.append(
            {
                "benchmark_id": bid,
                "policy_id": pid,
                "policy_name": sim["policy"]["name"],
                "scenario_id": sid,
                "scenario_name": sim["scenario"]["name"],
                "p50_ttft_ms": sim["latency"]["p50_ttft_ms"],
                "p95_ttft_ms": sim["latency"]["p95_ttft_ms"],
                "p99_ttft_ms": sim["latency"]["p99_ttft_ms"],
                "prefix_cache_hit_rate_pct": sim["cache"]["prefix_cache_hit_rate_pct"],
                "jains_fairness_index": sim["fairness"]["jains_fairness_index"],
                "eu_gdpr_compliance_pct": sim["sovereignty"]["eu_gdpr_compliance_pct"],
                "shed_429_rate_pct": sim["capacity_cost"]["shed_429_rate_pct"],
                "cost_per_1m_tokens_usd": sim["capacity_cost"]["cost_per_1m_tokens_usd"],
                "verdict": sim["verdict"]["code"],
            }
        )

    # Targeted simulations for invariants INV-03..INV-08
    steady_prefix = simulate_multiregion(
        {"policy_id": "prefix_cache_affinity", "scenario_id": "steady_global", "shared_prefix_ratio": 0.70}
    )
    steady_rr = simulate_multiregion(
        {"policy_id": "round_robin_active", "scenario_id": "steady_global", "shared_prefix_ratio": 0.70}
    )

    whale_drf = simulate_multiregion(
        {"policy_id": "drf_tenant_fair_affinity", "scenario_id": "whale_tenant_burst", "whale_traffic_share": 0.50}
    )
    whale_geo = simulate_multiregion(
        {"policy_id": "nearest_geo", "scenario_id": "whale_tenant_burst", "whale_traffic_share": 0.50}
    )
    whale_prefix = simulate_multiregion(
        {"policy_id": "prefix_cache_affinity", "scenario_id": "whale_tenant_burst", "whale_traffic_share": 0.50}
    )

    eu_drf = simulate_multiregion(
        {"policy_id": "drf_tenant_fair_affinity", "scenario_id": "eu_sovereignty_lock"}
    )
    eu_prefix = simulate_multiregion(
        {"policy_id": "prefix_cache_affinity", "scenario_id": "eu_sovereignty_lock"}
    )
    eu_rr = simulate_multiregion(
        {"policy_id": "round_robin_active", "scenario_id": "eu_sovereignty_lock"}
    )

    brownout_drf = simulate_multiregion(
        {"policy_id": "drf_tenant_fair_affinity", "scenario_id": "us_east_brownout", "total_rps": 1200}
    )
    brownout_hedged = simulate_multiregion(
        {"policy_id": "latency_slo_hedged", "scenario_id": "us_east_brownout", "total_rps": 1200}
    )
    brownout_geo = simulate_multiregion(
        {"policy_id": "nearest_geo", "scenario_id": "us_east_brownout", "total_rps": 1200}
    )

    load_hedged = simulate_multiregion(
        {"policy_id": "latency_slo_hedged", "scenario_id": "steady_global", "total_rps": 1400}
    )
    load_geo = simulate_multiregion(
        {"policy_id": "nearest_geo", "scenario_id": "steady_global", "total_rps": 1400}
    )
    load_rr = simulate_multiregion(
        {"policy_id": "round_robin_active", "scenario_id": "steady_global", "total_rps": 1400}
    )
    load_prefix = simulate_multiregion(
        {"policy_id": "prefix_cache_affinity", "scenario_id": "steady_global", "total_rps": 1400}
    )

    pr_00 = simulate_multiregion({"policy_id": "prefix_cache_affinity", "shared_prefix_ratio": 0.0})
    pr_45 = simulate_multiregion({"policy_id": "prefix_cache_affinity", "shared_prefix_ratio": 0.45})
    pr_90 = simulate_multiregion({"policy_id": "prefix_cache_affinity", "shared_prefix_ratio": 0.90})

    valid_verdicts = {"PASS", "FAIL_GDPR", "FAIL_SHEDDING", "WARN_FAIRNESS", "WARN_SLO"}
    invariants = [
        {
            "id": "INV-01",
            "name": "all_five_policies_and_four_scenarios_valid",
            "passed": (
                len(sweep) == 20
                and all(
                    s["latency"]["p50_ttft_ms"] > 0.0
                    and 0.0 < s["fairness"]["jains_fairness_index"] <= 1.0
                    and 0.0 <= s["sovereignty"]["eu_gdpr_compliance_pct"] <= 100.0
                    and s["capacity_cost"]["cost_per_1m_tokens_usd"] > 0.0
                    and s["verdict"]["code"] in valid_verdicts
                    and len(s["regions"]) == 5
                    for s in sweep
                )
            ),
            "detail": f"{len(sweep)}/20 policy x scenario runs produced valid latency, fairness, GDPR, cost, and 5-region telemetry",
        },
        {
            "id": "INV-02",
            "name": "percentile_ordering_p99_ge_p95_ge_p50",
            "passed": all(
                s["latency"]["p99_ttft_ms"] >= s["latency"]["p95_ttft_ms"] >= s["latency"]["p50_ttft_ms"] > 0.0
                for s in sweep
            ),
            "detail": (
                f"All 20 runs satisfy p99 >= p95 >= p50 (default DRF: "
                f"p50={default_sim['latency']['p50_ttft_ms']:.1f}ms <= "
                f"p95={default_sim['latency']['p95_ttft_ms']:.1f}ms <= "
                f"p99={default_sim['latency']['p99_ttft_ms']:.1f}ms)"
            ),
        },
        {
            "id": "INV-03",
            "name": "prefix_affinity_beats_round_robin_on_cache_and_ttft",
            "passed": (
                steady_prefix["cache"]["prefix_cache_hit_rate_pct"]
                > steady_rr["cache"]["prefix_cache_hit_rate_pct"] * 3.0
                and steady_prefix["latency"]["p95_ttft_ms"] < steady_rr["latency"]["p95_ttft_ms"]
                and steady_prefix["latency"]["p50_ttft_ms"] < steady_rr["latency"]["p50_ttft_ms"]
                and steady_prefix["capacity_cost"]["cost_per_1m_tokens_usd"]
                < steady_rr["capacity_cost"]["cost_per_1m_tokens_usd"]
            ),
            "detail": (
                f"At 70% shared prefix: Prefix-Affinity hit={steady_prefix['cache']['prefix_cache_hit_rate_pct']:.1f}% "
                f"(p95={steady_prefix['latency']['p95_ttft_ms']:.1f}ms, ${steady_prefix['capacity_cost']['cost_per_1m_tokens_usd']:.3f}/1M) "
                f"vs Round-Robin hit={steady_rr['cache']['prefix_cache_hit_rate_pct']:.1f}% "
                f"(p95={steady_rr['latency']['p95_ttft_ms']:.1f}ms, ${steady_rr['capacity_cost']['cost_per_1m_tokens_usd']:.3f}/1M)"
            ),
        },
        {
            "id": "INV-04",
            "name": "drf_beats_unguarded_on_jains_fairness_under_whale_burst",
            "passed": (
                whale_drf["fairness"]["jains_fairness_index"] >= 0.95
                and whale_drf["fairness"]["jains_fairness_index"]
                > whale_prefix["fairness"]["jains_fairness_index"]
                > whale_geo["fairness"]["jains_fairness_index"]
            ),
            "detail": (
                f"Whale burst Jain's index: DRF={whale_drf['fairness']['jains_fairness_index']:.4f} > "
                f"Prefix-Affinity={whale_prefix['fairness']['jains_fairness_index']:.4f} > "
                f"Nearest-Geo={whale_geo['fairness']['jains_fairness_index']:.4f}"
            ),
        },
        {
            "id": "INV-05",
            "name": "eu_sovereignty_lock_blocks_gdpr_violations_for_sovereign_policies",
            "passed": (
                eu_drf["sovereignty"]["eu_gdpr_compliance_pct"] == 100.0
                and eu_drf["sovereignty"]["eu_gdpr_violations"] == 0
                and eu_prefix["sovereignty"]["eu_gdpr_compliance_pct"] == 100.0
                and eu_prefix["sovereignty"]["eu_gdpr_violations"] == 0
                and eu_rr["sovereignty"]["eu_gdpr_violations"] > 0
                and eu_rr["verdict"]["code"] == "FAIL_GDPR"
            ),
            "detail": (
                f"EU Lock: DRF & Prefix-Affinity=100.0% (0 violations) vs "
                f"Round-Robin={eu_rr['sovereignty']['eu_gdpr_compliance_pct']:.1f}% "
                f"({eu_rr['sovereignty']['eu_gdpr_violations']} RPS violations, FAIL_GDPR)"
            ),
        },
        {
            "id": "INV-06",
            "name": "us_east_brownout_failover_cuts_shedding_without_eu_violations",
            "passed": (
                brownout_drf["capacity_cost"]["shed_429_rate_pct"]
                < brownout_geo["capacity_cost"]["shed_429_rate_pct"]
                and brownout_hedged["capacity_cost"]["shed_429_rate_pct"]
                < brownout_geo["capacity_cost"]["shed_429_rate_pct"]
                and brownout_drf["sovereignty"]["eu_gdpr_violations"] == 0
                and brownout_hedged["sovereignty"]["eu_gdpr_violations"] == 0
            ),
            "detail": (
                f"US-East brownout shed rate: DRF={brownout_drf['capacity_cost']['shed_429_rate_pct']:.2f}%, "
                f"SLO-Hedged={brownout_hedged['capacity_cost']['shed_429_rate_pct']:.2f}% < "
                f"Nearest-Geo={brownout_geo['capacity_cost']['shed_429_rate_pct']:.2f}% (EU violations=0)"
            ),
        },
        {
            "id": "INV-07",
            "name": "hedged_routing_reduces_p99_tail_at_compute_cost_tradeoff",
            "passed": (
                load_hedged["latency"]["p99_ttft_ms"] < load_geo["latency"]["p99_ttft_ms"]
                and load_hedged["latency"]["p99_ttft_ms"] < load_rr["latency"]["p99_ttft_ms"]
                and load_hedged["capacity_cost"]["cost_per_1m_tokens_usd"]
                > load_prefix["capacity_cost"]["cost_per_1m_tokens_usd"]
            ),
            "detail": (
                f"1400 RPS p99 TTFT: SLO-Hedged={load_hedged['latency']['p99_ttft_ms']:.1f}ms < "
                f"Nearest-Geo={load_geo['latency']['p99_ttft_ms']:.1f}ms & Round-Robin={load_rr['latency']['p99_ttft_ms']:.1f}ms; "
                f"cost ${load_hedged['capacity_cost']['cost_per_1m_tokens_usd']:.3f} > "
                f"Prefix-Affinity ${load_prefix['capacity_cost']['cost_per_1m_tokens_usd']:.3f}/1M"
            ),
        },
        {
            "id": "INV-08",
            "name": "higher_shared_prefix_ratio_monotonically_improves_savings_and_cost",
            "passed": (
                pr_00["cache"]["prefix_cache_hit_rate_pct"]
                < pr_45["cache"]["prefix_cache_hit_rate_pct"]
                < pr_90["cache"]["prefix_cache_hit_rate_pct"]
                and pr_00["cache"]["prefill_compute_savings_pct"]
                < pr_45["cache"]["prefill_compute_savings_pct"]
                < pr_90["cache"]["prefill_compute_savings_pct"]
                and pr_00["latency"]["p50_ttft_ms"]
                > pr_45["latency"]["p50_ttft_ms"]
                > pr_90["latency"]["p50_ttft_ms"]
                and pr_00["capacity_cost"]["cost_per_1m_tokens_usd"]
                > pr_45["capacity_cost"]["cost_per_1m_tokens_usd"]
                > pr_90["capacity_cost"]["cost_per_1m_tokens_usd"]
            ),
            "detail": (
                f"Prefix ratio 0%->45%->90%: hit {pr_00['cache']['prefix_cache_hit_rate_pct']:.1f}% -> "
                f"{pr_45['cache']['prefix_cache_hit_rate_pct']:.1f}% -> {pr_90['cache']['prefix_cache_hit_rate_pct']:.1f}%; "
                f"cost ${pr_00['capacity_cost']['cost_per_1m_tokens_usd']:.3f} -> "
                f"${pr_45['capacity_cost']['cost_per_1m_tokens_usd']:.3f} -> "
                f"${pr_90['capacity_cost']['cost_per_1m_tokens_usd']:.3f}/1M"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "policies_total": len(POLICY_CATALOG),
        "regions_total": len(REGION_CATALOG),
        "scenarios_total": len(SCENARIO_CATALOG),
        "benchmarks_total": len(benchmarks),
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": default_sim,
        "benchmarks": benchmarks,
        "invariants": invariants,
    }
    signed = sign_receipt(body)

    if write_receipt:
        target = out_path if out_path is not None else RECEIPT_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(signed, indent=2) + "\n", encoding="utf-8")

    return signed


def load_or_run_receipt(path: Path | None = None) -> dict[str, Any]:
    """Load an existing verified receipt from disk or compute a fresh one."""
    target = path if path is not None else RECEIPT_PATH
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8"))
            if (
                isinstance(loaded, dict)
                and verify_receipt(loaded)
                and loaded.get("all_verified") is True
            ):
                return loaded
        except (OSError, json.JSONDecodeError):
            pass
    return run_multiregion_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Multi-Region Active-Active AI Routing, Prefix-Cache Affinity & Fairness Lab CLI"
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Run full multi-region suite & 8 invariants and write signed receipt JSON",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify SHA-256 signature and invariants of receipt JSON on disk",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print routing policies, GPU regions, scenarios, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override receipt file path for --write or --verify",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_multiregion_catalog(), indent=2))
        return 0

    if args.verify:
        receipt_file: Path = args.out if args.out is not None else RECEIPT_PATH
        if not receipt_file.exists():
            print(f"ERROR: receipt file not found: {receipt_file}", file=sys.stderr)
            return 1
        try:
            data = json.loads(receipt_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: failed to read receipt JSON: {exc}", file=sys.stderr)
            return 1
        if not isinstance(data, dict) or not verify_receipt(data):
            print("ERROR: receipt SHA-256 signature verification failed", file=sys.stderr)
            return 1
        if data.get("all_verified") is not True:
            print("ERROR: receipt all_verified is not True", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps({"verified": True, "path": str(receipt_file), "signature": data["signature"]}, indent=2))
        else:
            print(
                f"VERIFIED: {receipt_file} "
                f"(benchmarks={data.get('benchmarks_total')}, "
                f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
                f"signature={data['signature'][:16]}...)"
            )
        return 0

    if args.write:
        receipt = run_multiregion_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        if args.json:
            print(json.dumps(receipt, indent=2))
        else:
            print(
                f"MULTI-REGION LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
                f"{receipt['benchmarks_total']} benchmarks verified -> {target} "
                f"(signature={receipt['signature'][:16]}...)"
            )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_multiregion(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
