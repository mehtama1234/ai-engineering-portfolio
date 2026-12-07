"""Enterprise AI FinOps, API-vs-GPU Break-Even & Carbon Ledger (Python 3.10+ stdlib only).

Deterministically models 12-month enterprise AI unit economics, API vs. Reserved
Self-Hosted GPU vs. Hybrid Model-Cascading break-even QPS crossover, gross-margin
impact, semantic-cache and routing savings, and electricity/carbon intensity
(kWh and gCO2e per 1M tokens) across 4 workloads and 4 US/EU grid regions:
  - Workloads: support_copilot, code_assistant, document_rag, voice_concierge
  - Grids: us_virginia, us_oregon, eu_frankfurt, eu_stockholm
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "finops_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "enterprise-ai-finops-carbon-ledger"

HOURS_PER_MONTH = 730.0
SECONDS_PER_MONTH = HOURS_PER_MONTH * 3600.0
FORECAST_MONTHS = 12
GPU_POWER_KW = 0.70
CACHE_LOOKUP_USD_PER_1M_REQ = 6.0
CACHE_LOOKUP_WH_PER_1M_TOK = 4.0
ROUTER_USD_PER_1M_IN_TOK = 0.10
HYBRID_OPS_FRACTION = 0.20
MIN_HA_GPUS = 2

WORKLOAD_CATALOG: dict[str, dict[str, Any]] = {
    "support_copilot": {
        "id": "support_copilot",
        "name": "Support Copilot",
        "description": "High-volume customer support assistant with repetitive policy queries and strong cache/cascade leverage.",
        "avg_input_tokens": 1200,
        "avg_output_tokens": 320,
        "default_qps": 1.8,
        "default_monthly_growth_pct": 12.0,
        "default_semantic_cache_hit_pct": 32.0,
        "default_cascade_small_pct": 68.0,
        "default_revenue_per_1k_requests_usd": 18.0,
        "frontier_input_usd_per_1m": 3.00,
        "frontier_output_usd_per_1m": 15.00,
        "small_input_usd_per_1m": 0.25,
        "small_output_usd_per_1m": 1.00,
        "gpu_tokens_per_sec_per_gpu": 1850.0,
        "gpu_energy_wh_per_1m_tokens": 340.0,
        "api_energy_wh_per_1m_tokens": 420.0,
        "hybrid_energy_wh_per_1m_tokens": 190.0,
    },
    "code_assistant": {
        "id": "code_assistant",
        "name": "Code Assistant",
        "description": "Repository-aware IDE coding copilot with deep prompt context, long generations, and high per-seat revenue.",
        "avg_input_tokens": 3600,
        "avg_output_tokens": 680,
        "default_qps": 3.5,
        "default_monthly_growth_pct": 10.0,
        "default_semantic_cache_hit_pct": 18.0,
        "default_cascade_small_pct": 52.0,
        "default_revenue_per_1k_requests_usd": 42.0,
        "frontier_input_usd_per_1m": 3.00,
        "frontier_output_usd_per_1m": 15.00,
        "small_input_usd_per_1m": 0.30,
        "small_output_usd_per_1m": 1.20,
        "gpu_tokens_per_sec_per_gpu": 1550.0,
        "gpu_energy_wh_per_1m_tokens": 410.0,
        "api_energy_wh_per_1m_tokens": 510.0,
        "hybrid_energy_wh_per_1m_tokens": 275.0,
    },
    "document_rag": {
        "id": "document_rag",
        "name": "Document RAG",
        "description": "Enterprise retrieval-augmented knowledge synthesis with heavy prefill context and concise grounded answers.",
        "avg_input_tokens": 5200,
        "avg_output_tokens": 420,
        "default_qps": 2.5,
        "default_monthly_growth_pct": 9.0,
        "default_semantic_cache_hit_pct": 26.0,
        "default_cascade_small_pct": 62.0,
        "default_revenue_per_1k_requests_usd": 38.0,
        "frontier_input_usd_per_1m": 3.00,
        "frontier_output_usd_per_1m": 15.00,
        "small_input_usd_per_1m": 0.25,
        "small_output_usd_per_1m": 1.00,
        "gpu_tokens_per_sec_per_gpu": 2100.0,
        "gpu_energy_wh_per_1m_tokens": 320.0,
        "api_energy_wh_per_1m_tokens": 390.0,
        "hybrid_energy_wh_per_1m_tokens": 210.0,
    },
    "voice_concierge": {
        "id": "voice_concierge",
        "name": "Voice Concierge",
        "description": "Real-time conversational voice agent with short turns, elevated QPS concurrency, and low semantic cache reuse.",
        "avg_input_tokens": 680,
        "avg_output_tokens": 190,
        "default_qps": 8.0,
        "default_monthly_growth_pct": 8.0,
        "default_semantic_cache_hit_pct": 14.0,
        "default_cascade_small_pct": 64.0,
        "default_revenue_per_1k_requests_usd": 14.0,
        "frontier_input_usd_per_1m": 3.50,
        "frontier_output_usd_per_1m": 16.00,
        "small_input_usd_per_1m": 0.25,
        "small_output_usd_per_1m": 1.00,
        "gpu_tokens_per_sec_per_gpu": 1650.0,
        "gpu_energy_wh_per_1m_tokens": 370.0,
        "api_energy_wh_per_1m_tokens": 460.0,
        "hybrid_energy_wh_per_1m_tokens": 235.0,
    },
}

GRID_REGION_CATALOG: dict[str, dict[str, Any]] = {
    "us_virginia": {
        "id": "us_virginia",
        "name": "US-Virginia (PJM)",
        "region_group": "US",
        "gco2e_per_kwh": 368.0,
        "pue": 1.24,
        "power_usd_per_kwh": 0.085,
        "renewable_pct": 22.0,
    },
    "us_oregon": {
        "id": "us_oregon",
        "name": "US-Oregon (Hydro)",
        "region_group": "US",
        "gco2e_per_kwh": 112.0,
        "pue": 1.16,
        "power_usd_per_kwh": 0.068,
        "renewable_pct": 78.0,
    },
    "eu_frankfurt": {
        "id": "eu_frankfurt",
        "name": "EU-Frankfurt (DE)",
        "region_group": "EU",
        "gco2e_per_kwh": 318.0,
        "pue": 1.22,
        "power_usd_per_kwh": 0.145,
        "renewable_pct": 48.0,
    },
    "eu_stockholm": {
        "id": "eu_stockholm",
        "name": "EU-Stockholm (Nordics)",
        "region_group": "EU",
        "gco2e_per_kwh": 28.0,
        "pue": 1.12,
        "power_usd_per_kwh": 0.072,
        "renewable_pct": 94.0,
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "workload": "support_copilot",
    "grid_region": "us_virginia",
    "base_qps": 1.8,
    "monthly_growth_pct": 12.0,
    "semantic_cache_hit_pct": 32.0,
    "cascade_small_pct": 68.0,
    "gpu_hourly_rate_usd": 3.20,
    "gpu_target_utilization_pct": 62.0,
    "platform_ops_monthly_usd": 28000.0,
    "revenue_per_1k_requests_usd": 18.0,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_WORKLOAD_DEFAULT_MAP: tuple[tuple[str, str], ...] = (
    ("base_qps", "default_qps"),
    ("monthly_growth_pct", "default_monthly_growth_pct"),
    ("semantic_cache_hit_pct", "default_semantic_cache_hit_pct"),
    ("cascade_small_pct", "default_cascade_small_pct"),
    ("revenue_per_1k_requests_usd", "default_revenue_per_1k_requests_usd"),
)

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "base_qps": (0.5, 500.0),
    "monthly_growth_pct": (0.0, 35.0),
    "semantic_cache_hit_pct": (0.0, 80.0),
    "cascade_small_pct": (0.0, 90.0),
    "gpu_hourly_rate_usd": (1.0, 12.0),
    "gpu_target_utilization_pct": (20.0, 90.0),
    "platform_ops_monthly_usd": (2000.0, 150000.0),
    "revenue_per_1k_requests_usd": (1.0, 250.0),
}


def _round2(value: float) -> float:
    return round(float(value), 2)


def _round4(value: float) -> float:
    return round(float(value), 4)


def _validate_float(name: str, value: Any, lo: float, hi: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite number in [{lo}, {hi}]")
    try:
        fval = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} overflows IEEE-754 float range [{lo}, {hi}]") from exc
    if not math.isfinite(fval) or fval < lo or fval > hi:
        raise ValueError(f"{name} must be a finite number in [{lo}, {hi}], got {value!r}")
    return fval


def _normalize_config(config: dict[str, Any] | None) -> dict[str, Any]:
    if config is None:
        raw: dict[str, Any] = {}
    elif isinstance(config, dict):
        raw = config
    else:
        raise ValueError("config must be a dict or None")

    unknown = sorted(set(raw.keys()) - _ALLOWED_KEYS)
    if unknown:
        raise KeyError(f"Unknown configuration keys: {', '.join(unknown)}")

    workload_id = raw.get("workload", DEFAULT_CONFIG["workload"])
    if not isinstance(workload_id, str) or workload_id not in WORKLOAD_CATALOG:
        raise KeyError(f"Unknown workload: {workload_id!r}")

    grid_id = raw.get("grid_region", DEFAULT_CONFIG["grid_region"])
    if not isinstance(grid_id, str) or grid_id not in GRID_REGION_CATALOG:
        raise KeyError(f"Unknown grid_region: {grid_id!r}")

    workload = WORKLOAD_CATALOG[workload_id]
    merged: dict[str, Any] = dict(DEFAULT_CONFIG)
    merged["workload"] = workload_id
    merged["grid_region"] = grid_id
    for cfg_key, wl_key in _WORKLOAD_DEFAULT_MAP:
        merged[cfg_key] = workload[wl_key]
    for key, val in raw.items():
        merged[key] = val

    normalized: dict[str, Any] = {
        "workload": workload_id,
        "grid_region": grid_id,
    }
    for field, (lo, hi) in _FLOAT_BOUNDS.items():
        normalized[field] = _validate_float(field, merged[field], lo, hi)
    return normalized


def list_finops_catalog() -> dict[str, Any]:
    """Return deep copies of workloads, US/EU grid regions, defaults, and bounds."""
    return {
        "workloads": copy.deepcopy(WORKLOAD_CATALOG),
        "grid_regions": copy.deepcopy(GRID_REGION_CATALOG),
        "default_config": copy.deepcopy(DEFAULT_CONFIG),
        "bounds": {k: [lo, hi] for k, (lo, hi) in _FLOAT_BOUNDS.items()},
        "constants": {
            "forecast_months": FORECAST_MONTHS,
            "hours_per_month": HOURS_PER_MONTH,
            "min_ha_gpus": MIN_HA_GPUS,
        },
    }


def _grid_carbon_metrics(
    workload: dict[str, Any],
    grid: dict[str, Any],
    cache_hit_pct: float,
    cascade_small_pct: float,
    total_tokens_12m: float,
) -> dict[str, Any]:
    cache_miss = 1.0 - (cache_hit_pct / 100.0)
    cache_hit = cache_hit_pct / 100.0
    small_frac = cascade_small_pct / 100.0
    pue = float(grid["pue"])
    intensity = float(grid["gco2e_per_kwh"])

    api_wh = workload["api_energy_wh_per_1m_tokens"] * cache_miss + CACHE_LOOKUP_WH_PER_1M_TOK * cache_hit
    gpu_wh = workload["gpu_energy_wh_per_1m_tokens"] * cache_miss + CACHE_LOOKUP_WH_PER_1M_TOK * cache_hit
    hybrid_compute_wh = (
        workload["api_energy_wh_per_1m_tokens"] * (1.0 - small_frac)
        + workload["hybrid_energy_wh_per_1m_tokens"] * small_frac
    )
    hybrid_wh = hybrid_compute_wh * cache_miss + CACHE_LOOKUP_WH_PER_1M_TOK * cache_hit

    api_kwh_1m = (api_wh * pue) / 1000.0
    gpu_kwh_1m = (gpu_wh * pue) / 1000.0
    hybrid_kwh_1m = (hybrid_wh * pue) / 1000.0

    api_gco2_1m = api_kwh_1m * intensity
    gpu_gco2_1m = gpu_kwh_1m * intensity
    hybrid_gco2_1m = hybrid_kwh_1m * intensity

    millions_12m = total_tokens_12m / 1_000_000.0
    api_mwh_12m = (api_kwh_1m * millions_12m) / 1000.0
    gpu_mwh_12m = (gpu_kwh_1m * millions_12m) / 1000.0
    hybrid_mwh_12m = (hybrid_kwh_1m * millions_12m) / 1000.0

    api_tco2e_12m = (api_gco2_1m * millions_12m) / 1_000_000.0
    gpu_tco2e_12m = (gpu_gco2_1m * millions_12m) / 1_000_000.0
    hybrid_tco2e_12m = (hybrid_gco2_1m * millions_12m) / 1_000_000.0

    return {
        "grid_region": grid["id"],
        "name": grid["name"],
        "region_group": grid["region_group"],
        "gco2e_per_kwh": _round2(intensity),
        "pue": _round2(pue),
        "renewable_pct": _round2(float(grid["renewable_pct"])),
        "api_kwh_per_1m_tokens": _round4(api_kwh_1m),
        "gpu_kwh_per_1m_tokens": _round4(gpu_kwh_1m),
        "hybrid_kwh_per_1m_tokens": _round4(hybrid_kwh_1m),
        "api_gco2e_per_1m_tokens": _round2(api_gco2_1m),
        "gpu_gco2e_per_1m_tokens": _round2(gpu_gco2_1m),
        "hybrid_gco2e_per_1m_tokens": _round2(hybrid_gco2_1m),
        "api_mwh_12m": _round2(api_mwh_12m),
        "gpu_mwh_12m": _round2(gpu_mwh_12m),
        "hybrid_mwh_12m": _round2(hybrid_mwh_12m),
        "api_tco2e_12m": _round2(api_tco2e_12m),
        "gpu_tco2e_12m": _round2(gpu_tco2e_12m),
        "hybrid_tco2e_12m": _round2(hybrid_tco2e_12m),
    }


def forecast_finops(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic 12-month enterprise AI FinOps, break-even, and carbon forecast."""
    cfg = _normalize_config(config)
    workload = WORKLOAD_CATALOG[cfg["workload"]]
    grid = GRID_REGION_CATALOG[cfg["grid_region"]]

    avg_in = float(workload["avg_input_tokens"])
    avg_out = float(workload["avg_output_tokens"])
    tokens_per_req = avg_in + avg_out

    base_qps = cfg["base_qps"]
    growth_rate = cfg["monthly_growth_pct"] / 100.0
    cache_hit_pct = cfg["semantic_cache_hit_pct"]
    cache_miss = 1.0 - (cache_hit_pct / 100.0)
    cascade_small_pct = cfg["cascade_small_pct"]
    small_frac = cascade_small_pct / 100.0
    gpu_hourly = cfg["gpu_hourly_rate_usd"]
    gpu_util = cfg["gpu_target_utilization_pct"] / 100.0
    ops_monthly = cfg["platform_ops_monthly_usd"]
    rev_per_1k = cfg["revenue_per_1k_requests_usd"]

    usable_tps_per_gpu = float(workload["gpu_tokens_per_sec_per_gpu"]) * gpu_util
    gpu_power_kwh_per_gpu_mo = GPU_POWER_KW * HOURS_PER_MONTH * float(grid["pue"])
    gpu_monthly_unit_cost = (
        gpu_hourly * HOURS_PER_MONTH + gpu_power_kwh_per_gpu_mo * float(grid["power_usd_per_kwh"])
    )

    monthly_trajectory: list[dict[str, Any]] = []
    cum_api = 0.0
    cum_gpu = 0.0
    cum_hybrid = 0.0
    cum_api_uncached = 0.0
    cum_revenue = 0.0
    total_requests_12m = 0.0
    total_tokens_12m = 0.0
    max_gpus_needed = MIN_HA_GPUS
    crossover_month_gpu: int | None = None
    crossover_month_hybrid: int | None = None

    for month in range(1, FORECAST_MONTHS + 1):
        qps_m = base_qps * ((1.0 + growth_rate) ** (month - 1))
        req_m = qps_m * SECONDS_PER_MONTH
        in_tok_m = req_m * avg_in
        out_tok_m = req_m * avg_out
        tot_tok_m = in_tok_m + out_tok_m

        cache_lookup_usd = (
            (req_m / 1_000_000.0) * CACHE_LOOKUP_USD_PER_1M_REQ if cache_hit_pct > 0.0 else 0.0
        )

        api_uncached_m = (
            (in_tok_m / 1_000_000.0) * float(workload["frontier_input_usd_per_1m"])
            + (out_tok_m / 1_000_000.0) * float(workload["frontier_output_usd_per_1m"])
        )
        api_cost_m = api_uncached_m * cache_miss + cache_lookup_usd

        eff_tps_m = qps_m * tokens_per_req * cache_miss
        gpus_needed_m = max(MIN_HA_GPUS, math.ceil(eff_tps_m / usable_tps_per_gpu))
        max_gpus_needed = max(max_gpus_needed, gpus_needed_m)
        gpu_cost_m = ops_monthly + gpus_needed_m * gpu_monthly_unit_cost + cache_lookup_usd

        small_token_cost_m = (
            (
                (in_tok_m / 1_000_000.0) * float(workload["small_input_usd_per_1m"])
                + (out_tok_m / 1_000_000.0) * float(workload["small_output_usd_per_1m"])
            )
            * cache_miss
            * small_frac
        )
        frontier_escalation_m = api_uncached_m * cache_miss * (1.0 - small_frac)
        router_overhead_m = (
            (in_tok_m / 1_000_000.0) * ROUTER_USD_PER_1M_IN_TOK * cache_miss
            + ops_monthly * HYBRID_OPS_FRACTION
        )
        hybrid_cost_m = small_token_cost_m + frontier_escalation_m + router_overhead_m + cache_lookup_usd

        rev_m = (req_m / 1000.0) * rev_per_1k

        cum_api += api_cost_m
        cum_gpu += gpu_cost_m
        cum_hybrid += hybrid_cost_m
        cum_api_uncached += api_uncached_m
        cum_revenue += rev_m
        total_requests_12m += req_m
        total_tokens_12m += tot_tok_m

        if crossover_month_gpu is None and cum_gpu <= cum_api:
            crossover_month_gpu = month
        if crossover_month_hybrid is None and cum_hybrid <= cum_api:
            crossover_month_hybrid = month

        monthly_trajectory.append(
            {
                "month": month,
                "qps": _round2(qps_m),
                "gpus_needed": gpus_needed_m,
                "tokens_billions": _round4(tot_tok_m / 1_000_000_000.0),
                "api_monthly_usd": _round2(api_cost_m),
                "gpu_monthly_usd": _round2(gpu_cost_m),
                "hybrid_monthly_usd": _round2(hybrid_cost_m),
                "api_cumulative_usd": _round2(cum_api),
                "gpu_cumulative_usd": _round2(cum_gpu),
                "hybrid_cumulative_usd": _round2(cum_hybrid),
                "revenue_monthly_usd": _round2(rev_m),
            }
        )

    # Analytical break-even QPS crossover points (monthly steady-state)
    api_per_qps = (
        (SECONDS_PER_MONTH / 1_000_000.0)
        * (
            avg_in * float(workload["frontier_input_usd_per_1m"])
            + avg_out * float(workload["frontier_output_usd_per_1m"])
        )
        * cache_miss
    )
    gpus_per_qps = (tokens_per_req * cache_miss) / usable_tps_per_gpu
    gpu_var_per_qps = gpus_per_qps * gpu_monthly_unit_cost

    if api_per_qps > gpu_var_per_qps:
        floor_qps = (ops_monthly + MIN_HA_GPUS * gpu_monthly_unit_cost) / api_per_qps
        if floor_qps * gpus_per_qps <= float(MIN_HA_GPUS):
            be_qps_gpu: float | None = _round2(floor_qps)
        else:
            be_qps_gpu = _round2(ops_monthly / (api_per_qps - gpu_var_per_qps))
    else:
        be_qps_gpu = None

    small_per_qps = (
        (SECONDS_PER_MONTH / 1_000_000.0)
        * (
            avg_in * float(workload["small_input_usd_per_1m"])
            + avg_out * float(workload["small_output_usd_per_1m"])
        )
        * cache_miss
    )
    router_var_per_qps = (
        (SECONDS_PER_MONTH / 1_000_000.0) * avg_in * ROUTER_USD_PER_1M_IN_TOK * cache_miss
    )
    hybrid_var_per_qps = api_per_qps * (1.0 - small_frac) + small_per_qps * small_frac + router_var_per_qps
    if api_per_qps > hybrid_var_per_qps:
        be_qps_hybrid: float | None = _round2((ops_monthly * HYBRID_OPS_FRACTION) / (api_per_qps - hybrid_var_per_qps))
    else:
        be_qps_hybrid = None

    # Savings & Gross-Margin Impact
    cache_savings_12m = max(0.0, cum_api_uncached - cum_api)
    cascade_savings_vs_api_12m = cum_api - cum_hybrid
    gpu_savings_vs_api_12m = cum_api - cum_gpu

    gm_api_pct = ((cum_revenue - cum_api) / cum_revenue) * 100.0
    gm_gpu_pct = ((cum_revenue - cum_gpu) / cum_revenue) * 100.0
    gm_hybrid_pct = ((cum_revenue - cum_hybrid) / cum_revenue) * 100.0

    mode_totals = {
        "api": cum_api,
        "reserved_gpu": cum_gpu,
        "hybrid_cascade": cum_hybrid,
    }
    recommended_mode = min(mode_totals, key=lambda k: mode_totals[k])
    mode_labels = {
        "api": "Frontier API",
        "reserved_gpu": "Reserved Self-Hosted GPU",
        "hybrid_cascade": "Hybrid Model-Cascading",
    }

    millions_12m = total_tokens_12m / 1_000_000.0
    grid_comparison = [
        _grid_carbon_metrics(workload, g, cache_hit_pct, cascade_small_pct, total_tokens_12m)
        for g in GRID_REGION_CATALOG.values()
    ]
    active_carbon = next(item for item in grid_comparison if item["grid_region"] == grid["id"])
    cleanest_grid = min(grid_comparison, key=lambda x: x["hybrid_gco2e_per_1m_tokens"])
    dirtiest_grid = max(grid_comparison, key=lambda x: x["hybrid_gco2e_per_1m_tokens"])
    max_carbon_reduction_pct = (
        ((dirtiest_grid["hybrid_gco2e_per_1m_tokens"] - cleanest_grid["hybrid_gco2e_per_1m_tokens"])
         / dirtiest_grid["hybrid_gco2e_per_1m_tokens"])
        * 100.0
    )

    return {
        "workload": {
            "id": workload["id"],
            "name": workload["name"],
            "description": workload["description"],
            "avg_input_tokens": workload["avg_input_tokens"],
            "avg_output_tokens": workload["avg_output_tokens"],
        },
        "grid_region": {
            "id": grid["id"],
            "name": grid["name"],
            "region_group": grid["region_group"],
            "gco2e_per_kwh": grid["gco2e_per_kwh"],
            "pue": grid["pue"],
            "renewable_pct": grid["renewable_pct"],
        },
        "config": cfg,
        "summary": {
            "recommended_mode": recommended_mode,
            "recommended_label": mode_labels[recommended_mode],
            "total_requests_12m_millions": _round2(total_requests_12m / 1_000_000.0),
            "total_tokens_12m_billions": _round2(total_tokens_12m / 1_000_000_000.0),
            "peak_gpus_needed": max_gpus_needed,
            "api_total_12m_usd": _round2(cum_api),
            "gpu_total_12m_usd": _round2(cum_gpu),
            "hybrid_total_12m_usd": _round2(cum_hybrid),
            "api_usd_per_1m_tokens": _round4(cum_api / millions_12m),
            "gpu_usd_per_1m_tokens": _round4(cum_gpu / millions_12m),
            "hybrid_usd_per_1m_tokens": _round4(cum_hybrid / millions_12m),
            "break_even_qps_api_vs_gpu": be_qps_gpu,
            "break_even_qps_api_vs_hybrid": be_qps_hybrid,
            "crossover_month_gpu": crossover_month_gpu,
            "crossover_month_hybrid": crossover_month_hybrid,
        },
        "savings": {
            "api_uncached_12m_usd": _round2(cum_api_uncached),
            "semantic_cache_savings_12m_usd": _round2(cache_savings_12m),
            "cascade_savings_vs_api_12m_usd": _round2(cascade_savings_vs_api_12m),
            "gpu_savings_vs_api_12m_usd": _round2(gpu_savings_vs_api_12m),
            "hybrid_cost_reduction_pct": _round2((cascade_savings_vs_api_12m / cum_api) * 100.0),
            "gpu_cost_reduction_pct": _round2((gpu_savings_vs_api_12m / cum_api) * 100.0),
        },
        "margins": {
            "total_revenue_12m_usd": _round2(cum_revenue),
            "api_gross_margin_pct": _round2(gm_api_pct),
            "gpu_gross_margin_pct": _round2(gm_gpu_pct),
            "hybrid_gross_margin_pct": _round2(gm_hybrid_pct),
            "hybrid_margin_lift_pp": _round2(gm_hybrid_pct - gm_api_pct),
            "gpu_margin_lift_pp": _round2(gm_gpu_pct - gm_api_pct),
        },
        "carbon": {
            **active_carbon,
            "cleanest_grid": cleanest_grid["grid_region"],
            "dirtiest_grid": dirtiest_grid["grid_region"],
            "max_grid_shift_reduction_pct": _round2(max_carbon_reduction_pct),
        },
        "grid_comparison": grid_comparison,
        "monthly_trajectory": monthly_trajectory,
        "mode": "live_python_simulator",
    }


def sign_receipt(body: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical timestamp-free SHA-256 receipt_sha256 over sorted compact JSON."""
    clean = {k: v for k, v in body.items() if k != "receipt_sha256"}
    digest = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return {**clean, "receipt_sha256": digest}


def verify_receipt(receipt: dict[str, Any]) -> bool:
    """Verify canonical SHA-256 signature on a receipt dict."""
    if not isinstance(receipt, dict):
        return False
    claimed = receipt.get("receipt_sha256")
    if not isinstance(claimed, str) or len(claimed) != 64:
        return False
    clean = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    expected = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return claimed == expected


def verify_finops_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Benchmark all 4 workloads & 4 US/EU grids, check 8 invariants, and emit signed receipt."""
    workload_benchmarks: list[dict[str, Any]] = []
    by_workload: dict[str, dict[str, Any]] = {}

    for wl_id in WORKLOAD_CATALOG:
        sim = forecast_finops({"workload": wl_id})
        by_workload[wl_id] = sim
        workload_benchmarks.append(
            {
                "workload": wl_id,
                "name": sim["workload"]["name"],
                "base_qps": sim["config"]["base_qps"],
                "recommended_mode": sim["summary"]["recommended_mode"],
                "recommended_label": sim["summary"]["recommended_label"],
                "api_total_12m_usd": sim["summary"]["api_total_12m_usd"],
                "gpu_total_12m_usd": sim["summary"]["gpu_total_12m_usd"],
                "hybrid_total_12m_usd": sim["summary"]["hybrid_total_12m_usd"],
                "break_even_qps_api_vs_gpu": sim["summary"]["break_even_qps_api_vs_gpu"],
                "api_gross_margin_pct": sim["margins"]["api_gross_margin_pct"],
                "hybrid_gross_margin_pct": sim["margins"]["hybrid_gross_margin_pct"],
                "hybrid_gco2e_per_1m_tokens": sim["carbon"]["hybrid_gco2e_per_1m_tokens"],
            }
        )

    default_sim = by_workload["support_copilot"]

    low_qps_sim = forecast_finops(
        {"workload": "support_copilot", "base_qps": 1.5, "monthly_growth_pct": 0.0}
    )
    high_qps_sim = forecast_finops(
        {"workload": "support_copilot", "base_qps": 120.0, "monthly_growth_pct": 5.0}
    )
    no_cache_sim = forecast_finops({"workload": "support_copilot", "semantic_cache_hit_pct": 0.0})
    high_cache_sim = forecast_finops({"workload": "support_copilot", "semantic_cache_hit_pct": 40.0})
    zero_growth_sim = forecast_finops({"workload": "support_copilot", "monthly_growth_pct": 0.0})
    fast_growth_sim = forecast_finops({"workload": "support_copilot", "monthly_growth_pct": 15.0})

    grid_by_id = {g["grid_region"]: g for g in default_sim["grid_comparison"]}
    be_gpu = default_sim["summary"]["break_even_qps_api_vs_gpu"]

    def _is_strictly_increasing(traj: list[dict[str, Any]], key: str) -> bool:
        return all(traj[i][key] > traj[i - 1][key] for i in range(1, len(traj)))

    trajectories_ok = all(
        len(sim["monthly_trajectory"]) == FORECAST_MONTHS
        and _is_strictly_increasing(sim["monthly_trajectory"], "api_cumulative_usd")
        and _is_strictly_increasing(sim["monthly_trajectory"], "gpu_cumulative_usd")
        and _is_strictly_increasing(sim["monthly_trajectory"], "hybrid_cumulative_usd")
        and sim["monthly_trajectory"][-1]["api_cumulative_usd"] == sim["summary"]["api_total_12m_usd"]
        and sim["monthly_trajectory"][-1]["gpu_cumulative_usd"] == sim["summary"]["gpu_total_12m_usd"]
        and sim["monthly_trajectory"][-1]["hybrid_cumulative_usd"] == sim["summary"]["hybrid_total_12m_usd"]
        for sim in by_workload.values()
    )

    va_co2 = grid_by_id["us_virginia"]["hybrid_gco2e_per_1m_tokens"]
    fr_co2 = grid_by_id["eu_frankfurt"]["hybrid_gco2e_per_1m_tokens"]
    or_co2 = grid_by_id["us_oregon"]["hybrid_gco2e_per_1m_tokens"]
    st_co2 = grid_by_id["eu_stockholm"]["hybrid_gco2e_per_1m_tokens"]
    nordic_reduction_pct = ((va_co2 - st_co2) / va_co2) * 100.0

    invariants = [
        {
            "id": "INV-01",
            "name": "four_workloads_and_four_grids_verified",
            "passed": (
                len(workload_benchmarks) == 4
                and len(default_sim["grid_comparison"]) == 4
                and all(
                    b["api_total_12m_usd"] > 0.0
                    and b["gpu_total_12m_usd"] > 0.0
                    and b["hybrid_total_12m_usd"] > 0.0
                    and b["hybrid_gco2e_per_1m_tokens"] > 0.0
                    for b in workload_benchmarks
                )
            ),
            "detail": (
                f"{len(workload_benchmarks)}/4 workloads and {len(default_sim['grid_comparison'])}/4 US/EU grids "
                "simulated with positive 12-month spend and carbon intensity"
            ),
        },
        {
            "id": "INV-02",
            "name": "api_beats_reserved_gpu_at_low_qps",
            "passed": (
                low_qps_sim["summary"]["api_total_12m_usd"]
                < low_qps_sim["summary"]["gpu_total_12m_usd"]
            ),
            "detail": (
                f"at 1.5 QPS: API=${low_qps_sim['summary']['api_total_12m_usd']:,.2f} "
                f"< GPU=${low_qps_sim['summary']['gpu_total_12m_usd']:,.2f}"
            ),
        },
        {
            "id": "INV-03",
            "name": "reserved_gpu_beats_api_at_high_qps",
            "passed": (
                high_qps_sim["summary"]["gpu_total_12m_usd"]
                < high_qps_sim["summary"]["api_total_12m_usd"]
                and be_gpu is not None
                and 1.5 < be_gpu < 120.0
            ),
            "detail": (
                f"at 120 QPS: GPU=${high_qps_sim['summary']['gpu_total_12m_usd']:,.2f} "
                f"< API=${high_qps_sim['summary']['api_total_12m_usd']:,.2f}; "
                f"break-even={be_gpu} QPS"
            ),
        },
        {
            "id": "INV-04",
            "name": "hybrid_cascade_reduces_cost_and_lifts_margin",
            "passed": (
                default_sim["summary"]["hybrid_total_12m_usd"]
                < default_sim["summary"]["api_total_12m_usd"]
                and default_sim["margins"]["hybrid_gross_margin_pct"]
                > default_sim["margins"]["api_gross_margin_pct"]
            ),
            "detail": (
                f"hybrid=${default_sim['summary']['hybrid_total_12m_usd']:,.2f} "
                f"vs api=${default_sim['summary']['api_total_12m_usd']:,.2f}; "
                f"margin lift=+{default_sim['margins']['hybrid_margin_lift_pp']:.2f}pp"
            ),
        },
        {
            "id": "INV-05",
            "name": "semantic_cache_reduces_cost_and_energy",
            "passed": (
                high_cache_sim["summary"]["api_total_12m_usd"]
                < no_cache_sim["summary"]["api_total_12m_usd"]
                and high_cache_sim["summary"]["hybrid_total_12m_usd"]
                < no_cache_sim["summary"]["hybrid_total_12m_usd"]
                and high_cache_sim["carbon"]["api_kwh_per_1m_tokens"]
                < no_cache_sim["carbon"]["api_kwh_per_1m_tokens"]
            ),
            "detail": (
                f"40% cache cuts API 12m cost from ${no_cache_sim['summary']['api_total_12m_usd']:,.2f} "
                f"to ${high_cache_sim['summary']['api_total_12m_usd']:,.2f} and energy from "
                f"{no_cache_sim['carbon']['api_kwh_per_1m_tokens']} to "
                f"{high_cache_sim['carbon']['api_kwh_per_1m_tokens']} kWh/1M"
            ),
        },
        {
            "id": "INV-06",
            "name": "monotonic_12_month_cumulative_trajectories",
            "passed": trajectories_ok,
            "detail": "all 4 workloads have strictly increasing 12-month cumulative API, GPU, and Hybrid curves",
        },
        {
            "id": "INV-07",
            "name": "clean_grid_carbon_ordering_us_eu",
            "passed": (
                st_co2 < or_co2 < fr_co2 < va_co2
                and nordic_reduction_pct > 85.0
            ),
            "detail": (
                f"gCO2e/1M tokens: Stockholm={st_co2} < Oregon={or_co2} < Frankfurt={fr_co2} "
                f"< Virginia={va_co2} ({_round2(nordic_reduction_pct)}% Nordic reduction)"
            ),
        },
        {
            "id": "INV-08",
            "name": "growth_accelerates_volume_cost_and_emissions",
            "passed": (
                fast_growth_sim["summary"]["total_tokens_12m_billions"]
                > zero_growth_sim["summary"]["total_tokens_12m_billions"]
                and fast_growth_sim["summary"]["api_total_12m_usd"]
                > zero_growth_sim["summary"]["api_total_12m_usd"]
                and fast_growth_sim["carbon"]["api_tco2e_12m"]
                > zero_growth_sim["carbon"]["api_tco2e_12m"]
            ),
            "detail": (
                f"15% vs 0% MoM growth: tokens {zero_growth_sim['summary']['total_tokens_12m_billions']}B "
                f"-> {fast_growth_sim['summary']['total_tokens_12m_billions']}B, "
                f"emissions {zero_growth_sim['carbon']['api_tco2e_12m']} -> "
                f"{fast_growth_sim['carbon']['api_tco2e_12m']} tCO2e"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "workloads_total": len(WORKLOAD_CATALOG),
        "grid_regions_total": len(GRID_REGION_CATALOG),
        "forecast_months": FORECAST_MONTHS,
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": default_sim,
        "workload_benchmarks": workload_benchmarks,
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
            if isinstance(loaded, dict) and verify_receipt(loaded) and loaded.get("all_verified") is True:
                return loaded
        except (OSError, json.JSONDecodeError):
            pass
    return verify_finops_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Enterprise AI FinOps, API-vs-GPU Break-Even & Carbon Ledger CLI"
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Run all 4 workload benchmarks, 4 US/EU grids & 8 invariants and write signed receipt",
    )
    parser.add_argument(
        "--verify-receipt",
        type=Path,
        default=None,
        help="Verify SHA-256 signature and invariants of an existing receipt JSON",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print the 4 workloads, 4 US/EU grid regions, defaults, and bounds as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --verify-all",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_finops_catalog(), indent=2))
        return 0

    if args.verify_receipt is not None:
        receipt_file: Path = args.verify_receipt
        if not receipt_file.exists():
            print(f"ERROR: receipt file not found: {receipt_file}", file=sys.stderr)
            return 1
        try:
            data = json.loads(receipt_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: failed to read receipt JSON: {exc}", file=sys.stderr)
            return 1
        if not isinstance(data, dict) or not verify_receipt(data):
            print("ERROR: receipt SHA-256 verification failed", file=sys.stderr)
            return 1
        if data.get("all_verified") is not True:
            print("ERROR: receipt all_verified is not True", file=sys.stderr)
            return 1
        print(
            f"VERIFIED: {receipt_file} "
            f"(workloads={data.get('workloads_total')}, "
            f"grids={data.get('grid_regions_total')}, "
            f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
            f"sha256={data['receipt_sha256'][:16]}...)"
        )
        return 0

    if args.verify_all:
        receipt = verify_finops_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        print(
            f"FINOPS LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
            f"{receipt['workloads_total']} workloads & {receipt['grid_regions_total']} grids verified -> {target} "
            f"(sha256={receipt['receipt_sha256'][:16]}...)"
        )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(forecast_finops(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
