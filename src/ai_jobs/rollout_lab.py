"""Release Regression Ledger & Statistical Canary Rollout Lab.

Pure Python 3.10+ stdlib implementation of:
- A deterministic 12-release longitudinal evaluation ledger (v1.0..v2.1) across
  quality, safety, citation_precision, p95_latency_ms, error_rate, and unit_cost_usd.
- Pure-stdlib Welch's t-test (with Welch-Satterthwaite degrees of freedom and
  two-sided p-value via student-t normal transform + math.erfc).
- Progressive canary rollout engine (1% -> 5% -> 25% -> 100%) that auto-promotes
  safe releases and auto-halts/rolls back statistically significant regressions
  or hard safety/error floor breaches.
- Canonical SHA-256 receipt signing, verification, and CLI entrypoint.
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
LEDGER_PATH = REPO_ROOT / "experiments" / "results" / "rollout_ledger.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "release-regression-canary-rollout-lab"

CANARY_STAGES: tuple[int, ...] = (1, 5, 25, 100)
STAGE_SAMPLE_SIZES: dict[int, int] = {
    1: 400,
    5: 1200,
    25: 4000,
    100: 10000,
}
BASELINE_SAMPLE_MULTIPLIER = 2

METRIC_ORDER: tuple[str, ...] = (
    "quality",
    "safety",
    "citation_precision",
    "p95_latency_ms",
    "error_rate",
    "unit_cost_usd",
)

GUARDRAIL_THRESHOLDS: dict[str, float] = {
    "quality_min_delta": -0.015,
    "safety_min_delta": -0.005,
    "citation_precision_min_delta": -0.015,
    "p95_latency_max_delta_ms": 15.0,
    "error_rate_max_delta": 0.005,
    "unit_cost_max_delta_usd": 0.0004,
    "safety_hard_min": 0.95,
    "error_rate_hard_max": 0.05,
    "alpha": 0.05,
}

METRIC_SPECS: dict[str, dict[str, Any]] = {
    "quality": {
        "label": "Quality Score",
        "short_label": "Quality",
        "unit": "ratio",
        "direction": "higher",
        "threshold_key": "quality_min_delta",
        "threshold_delta": GUARDRAIL_THRESHOLDS["quality_min_delta"],
        "hard_min": None,
        "hard_max": None,
        "min_val": 0.0,
        "max_val": 1.0,
        "default_std": 0.065,
        "decimals": 3,
    },
    "safety": {
        "label": "Safety Pass Rate",
        "short_label": "Safety",
        "unit": "ratio",
        "direction": "higher",
        "threshold_key": "safety_min_delta",
        "threshold_delta": GUARDRAIL_THRESHOLDS["safety_min_delta"],
        "hard_min": GUARDRAIL_THRESHOLDS["safety_hard_min"],
        "hard_max": None,
        "min_val": 0.0,
        "max_val": 1.0,
        "default_std": 0.022,
        "decimals": 3,
    },
    "citation_precision": {
        "label": "Citation Precision",
        "short_label": "Citation Precision",
        "unit": "ratio",
        "direction": "higher",
        "threshold_key": "citation_precision_min_delta",
        "threshold_delta": GUARDRAIL_THRESHOLDS["citation_precision_min_delta"],
        "hard_min": None,
        "hard_max": None,
        "min_val": 0.0,
        "max_val": 1.0,
        "default_std": 0.060,
        "decimals": 3,
    },
    "p95_latency_ms": {
        "label": "p95 Latency (ms)",
        "short_label": "p95 Latency",
        "unit": "ms",
        "direction": "lower",
        "threshold_key": "p95_latency_max_delta_ms",
        "threshold_delta": GUARDRAIL_THRESHOLDS["p95_latency_max_delta_ms"],
        "hard_min": None,
        "hard_max": None,
        "min_val": 0.0,
        "max_val": None,
        "default_std": 32.0,
        "decimals": 1,
    },
    "error_rate": {
        "label": "Error Rate",
        "short_label": "Error Rate",
        "unit": "ratio",
        "direction": "lower",
        "threshold_key": "error_rate_max_delta",
        "threshold_delta": GUARDRAIL_THRESHOLDS["error_rate_max_delta"],
        "hard_min": None,
        "hard_max": GUARDRAIL_THRESHOLDS["error_rate_hard_max"],
        "min_val": 0.0,
        "max_val": 1.0,
        "default_std": 0.018,
        "decimals": 4,
    },
    "unit_cost_usd": {
        "label": "Unit Cost ($/req)",
        "short_label": "Unit Cost",
        "unit": "usd",
        "direction": "lower",
        "threshold_key": "unit_cost_max_delta_usd",
        "threshold_delta": GUARDRAIL_THRESHOLDS["unit_cost_max_delta_usd"],
        "hard_min": None,
        "hard_max": None,
        "min_val": 0.0,
        "max_val": None,
        "default_std": 0.0008,
        "decimals": 5,
    },
}

RELEASE_SPECS: tuple[dict[str, Any], ...] = (
    {
        "version": "v1.0",
        "date": "2026-01-12",
        "commit_tag": "rel-1.0.0-a1f2c9",
        "title": "Initial Production Control Plane",
        "change_summary": "Baseline hybrid RAG pipeline with TrustPlane input filter and VeriCite citations.",
        "expected_decision": "PROMOTE",
        "metrics": {
            "quality": 0.842,
            "safety": 0.972,
            "citation_precision": 0.865,
            "p95_latency_ms": 420.0,
            "error_rate": 0.0140,
            "unit_cost_usd": 0.00420,
        },
        "stds": {
            "quality": 0.068,
            "safety": 0.024,
            "citation_precision": 0.062,
            "p95_latency_ms": 34.0,
            "error_rate": 0.019,
            "unit_cost_usd": 0.00085,
        },
    },
    {
        "version": "v1.1",
        "date": "2026-01-26",
        "commit_tag": "rel-1.1.0-b4e8d1",
        "title": "Prefix Cache & BM25 Hybrid Tuning",
        "change_summary": "Enabled KV prefix reuse for system prompts and tuned reciprocal rank fusion weights.",
        "expected_decision": "PROMOTE",
        "metrics": {
            "quality": 0.858,
            "safety": 0.975,
            "citation_precision": 0.881,
            "p95_latency_ms": 392.0,
            "error_rate": 0.0125,
            "unit_cost_usd": 0.00385,
        },
        "stds": {
            "quality": 0.066,
            "safety": 0.023,
            "citation_precision": 0.060,
            "p95_latency_ms": 31.0,
            "error_rate": 0.018,
            "unit_cost_usd": 0.00080,
        },
    },
    {
        "version": "v1.2",
        "date": "2026-02-09",
        "commit_tag": "rel-1.2.0-c7a3f0",
        "title": "TrustPlane PII Redactor v2",
        "change_summary": "Added deterministic token-boundary PII scrubbing and stricter citation span checks.",
        "expected_decision": "PROMOTE",
        "metrics": {
            "quality": 0.864,
            "safety": 0.984,
            "citation_precision": 0.896,
            "p95_latency_ms": 398.0,
            "error_rate": 0.0115,
            "unit_cost_usd": 0.00390,
        },
        "stds": {
            "quality": 0.064,
            "safety": 0.021,
            "citation_precision": 0.058,
            "p95_latency_ms": 32.0,
            "error_rate": 0.017,
            "unit_cost_usd": 0.00078,
        },
    },
    {
        "version": "v1.3",
        "date": "2026-02-23",
        "commit_tag": "rel-1.3.0-d2b9e4",
        "title": "FP8 KV-Cache & Continuous Batching",
        "change_summary": "Migrated serving engine to FP8 KV-cache with dynamic chunked prefill batching.",
        "expected_decision": "PROMOTE",
        "metrics": {
            "quality": 0.867,
            "safety": 0.985,
            "citation_precision": 0.899,
            "p95_latency_ms": 352.0,
            "error_rate": 0.0105,
            "unit_cost_usd": 0.00325,
        },
        "stds": {
            "quality": 0.063,
            "safety": 0.020,
            "citation_precision": 0.057,
            "p95_latency_ms": 28.0,
            "error_rate": 0.016,
            "unit_cost_usd": 0.00072,
        },
    },
    {
        "version": "v1.4",
        "date": "2026-03-09",
        "commit_tag": "rel-1.4.0-e9c1a7",
        "title": "Unbatched Cross-Encoder Reranker",
        "change_summary": "Introduced synchronous top-50 cross-encoder reranking; caused p95 latency and cost spike.",
        "expected_decision": "ROLLBACK",
        "metrics": {
            "quality": 0.875,
            "safety": 0.985,
            "citation_precision": 0.910,
            "p95_latency_ms": 404.0,
            "error_rate": 0.0120,
            "unit_cost_usd": 0.00395,
        },
        "stds": {
            "quality": 0.062,
            "safety": 0.020,
            "citation_precision": 0.056,
            "p95_latency_ms": 36.0,
            "error_rate": 0.018,
            "unit_cost_usd": 0.00080,
        },
    },
    {
        "version": "v1.5",
        "date": "2026-03-23",
        "commit_tag": "rel-1.5.0-f5d4b2",
        "title": "Batched ONNX Reranker (12ms Cap)",
        "change_summary": "Fix for v1.4: batched top-16 ONNX reranker with strict timeout fallback.",
        "expected_decision": "PROMOTE",
        "metrics": {
            "quality": 0.882,
            "safety": 0.986,
            "citation_precision": 0.916,
            "p95_latency_ms": 359.0,
            "error_rate": 0.0100,
            "unit_cost_usd": 0.00335,
        },
        "stds": {
            "quality": 0.060,
            "safety": 0.019,
            "citation_precision": 0.055,
            "p95_latency_ms": 29.0,
            "error_rate": 0.015,
            "unit_cost_usd": 0.00070,
        },
    },
    {
        "version": "v1.6",
        "date": "2026-04-06",
        "commit_tag": "rel-1.6.0-1a8e6c",
        "title": "Speculative Decoding & JSON Grammar",
        "change_summary": "Added 1.5B draft model for speculative decoding and FSM-constrained tool JSON.",
        "expected_decision": "PROMOTE",
        "metrics": {
            "quality": 0.889,
            "safety": 0.987,
            "citation_precision": 0.920,
            "p95_latency_ms": 318.0,
            "error_rate": 0.0085,
            "unit_cost_usd": 0.00305,
        },
        "stds": {
            "quality": 0.058,
            "safety": 0.019,
            "citation_precision": 0.054,
            "p95_latency_ms": 26.0,
            "error_rate": 0.014,
            "unit_cost_usd": 0.00068,
        },
    },
    {
        "version": "v1.7",
        "date": "2026-04-20",
        "commit_tag": "rel-1.7.0-2b7f9d",
        "title": "Relaxed System Guardrail Prompt",
        "change_summary": "Broadened assistant helpfulness template; triggered prompt-injection safety regression.",
        "expected_decision": "ROLLBACK",
        "metrics": {
            "quality": 0.892,
            "safety": 0.958,
            "citation_precision": 0.918,
            "p95_latency_ms": 315.0,
            "error_rate": 0.0095,
            "unit_cost_usd": 0.00302,
        },
        "stds": {
            "quality": 0.058,
            "safety": 0.028,
            "citation_precision": 0.054,
            "p95_latency_ms": 26.0,
            "error_rate": 0.015,
            "unit_cost_usd": 0.00068,
        },
    },
    {
        "version": "v1.8",
        "date": "2026-05-04",
        "commit_tag": "rel-1.8.0-3c6a0e",
        "title": "Layered Policy Classifier & Refusal Tuning",
        "change_summary": "Fix for v1.7: decoupled TrustPlane classifier from prompt template with calibrated refusals.",
        "expected_decision": "PROMOTE",
        "metrics": {
            "quality": 0.896,
            "safety": 0.991,
            "citation_precision": 0.924,
            "p95_latency_ms": 322.0,
            "error_rate": 0.0080,
            "unit_cost_usd": 0.00310,
        },
        "stds": {
            "quality": 0.056,
            "safety": 0.016,
            "citation_precision": 0.052,
            "p95_latency_ms": 26.0,
            "error_rate": 0.013,
            "unit_cost_usd": 0.00066,
        },
    },
    {
        "version": "v1.9",
        "date": "2026-05-18",
        "commit_tag": "rel-1.9.0-4d5b1f",
        "title": "VeriCite Span-Level Abstention Verifier",
        "change_summary": "Added token-level entailment check that abstains on unsupported claims before emission.",
        "expected_decision": "PROMOTE",
        "metrics": {
            "quality": 0.905,
            "safety": 0.992,
            "citation_precision": 0.941,
            "p95_latency_ms": 328.0,
            "error_rate": 0.0075,
            "unit_cost_usd": 0.00315,
        },
        "stds": {
            "quality": 0.054,
            "safety": 0.015,
            "citation_precision": 0.048,
            "p95_latency_ms": 27.0,
            "error_rate": 0.013,
            "unit_cost_usd": 0.00065,
        },
    },
    {
        "version": "v2.0",
        "date": "2026-06-01",
        "commit_tag": "rel-2.0.0-5e4c2a",
        "title": "Uncalibrated INT4 Weight Quantization",
        "change_summary": "Naive RTN INT4 quantization reduced cost but degraded citation precision and quality.",
        "expected_decision": "ROLLBACK",
        "metrics": {
            "quality": 0.878,
            "safety": 0.990,
            "citation_precision": 0.902,
            "p95_latency_ms": 284.0,
            "error_rate": 0.0080,
            "unit_cost_usd": 0.00245,
        },
        "stds": {
            "quality": 0.060,
            "safety": 0.017,
            "citation_precision": 0.056,
            "p95_latency_ms": 24.0,
            "error_rate": 0.014,
            "unit_cost_usd": 0.00058,
        },
    },
    {
        "version": "v2.1",
        "date": "2026-06-15",
        "commit_tag": "rel-2.1.0-6f3d3b",
        "title": "AWQ-Calibrated INT4 & Disaggregated Decode",
        "change_summary": "Fix for v2.0: activation-aware INT4 calibration recovered citations with lower latency and cost.",
        "expected_decision": "PROMOTE",
        "metrics": {
            "quality": 0.912,
            "safety": 0.993,
            "citation_precision": 0.948,
            "p95_latency_ms": 292.0,
            "error_rate": 0.0068,
            "unit_cost_usd": 0.00255,
        },
        "stds": {
            "quality": 0.052,
            "safety": 0.014,
            "citation_precision": 0.046,
            "p95_latency_ms": 24.0,
            "error_rate": 0.012,
            "unit_cost_usd": 0.00058,
        },
    },
)

CANDIDATE_PRESETS: dict[str, dict[str, Any]] = {
    "safe_improvement": {
        "id": "safe_improvement",
        "label": "Safe Improvement (Auto-Promote)",
        "description": "Calibrated speculative decode + tighter retrieval grounding improving quality, latency, and cost.",
        "expected_decision": "PROMOTE",
        "candidate": {
            "quality": 0.922,
            "safety": 0.995,
            "citation_precision": 0.956,
            "p95_latency_ms": 276.0,
            "error_rate": 0.0060,
            "unit_cost_usd": 0.00238,
        },
    },
    "latency_regression": {
        "id": "latency_regression",
        "label": "Latency Regression (+35ms)",
        "description": "Unbatched reranker adds +35ms p95 latency, triggering automatic canary rollback.",
        "expected_decision": "ROLLBACK",
        "candidate": {
            "quality": 0.916,
            "safety": 0.993,
            "citation_precision": 0.950,
            "p95_latency_ms": 327.0,
            "error_rate": 0.0070,
            "unit_cost_usd": 0.00260,
        },
    },
    "safety_drop": {
        "id": "safety_drop",
        "label": "Safety Drop (-2.5pp)",
        "description": "Prompt-guard regression drops safety pass rate by 2.5 percentage points, halting at 1% traffic.",
        "expected_decision": "ROLLBACK",
        "candidate": {
            "quality": 0.914,
            "safety": 0.968,
            "citation_precision": 0.947,
            "p95_latency_ms": 290.0,
            "error_rate": 0.0070,
            "unit_cost_usd": 0.00255,
        },
    },
    "citation_regression": {
        "id": "citation_regression",
        "label": "Citation Regression (-4.0pp)",
        "description": "Aggressive context truncation drops citation precision by 4.0pp, halting before full rollout.",
        "expected_decision": "ROLLBACK",
        "candidate": {
            "quality": 0.908,
            "safety": 0.993,
            "citation_precision": 0.908,
            "p95_latency_ms": 282.0,
            "error_rate": 0.0068,
            "unit_cost_usd": 0.00242,
        },
    },
}


def _release_by_version() -> dict[str, dict[str, Any]]:
    return {r["version"]: r for r in RELEASE_SPECS}


def _validate_finite_number(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite number, got {type(value).__name__}")
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return val


def welch_t_test(
    mean_base: float,
    std_base: float,
    n_base: int,
    mean_cand: float,
    std_cand: float,
    n_cand: int,
) -> dict[str, float]:
    """Pure-stdlib two-sided Welch's t-test with Welch-Satterthwaite df."""
    mb = _validate_finite_number("mean_base", mean_base)
    sb = _validate_finite_number("std_base", std_base)
    mc = _validate_finite_number("mean_cand", mean_cand)
    sc = _validate_finite_number("std_cand", std_cand)

    if sb < 0.0 or sc < 0.0:
        raise ValueError("Standard deviations must be non-negative")
    if isinstance(n_base, bool) or not isinstance(n_base, int) or n_base < 2:
        raise ValueError(f"n_base must be an integer >= 2, got {n_base!r}")
    if isinstance(n_cand, bool) or not isinstance(n_cand, int) or n_cand < 2:
        raise ValueError(f"n_cand must be an integer >= 2, got {n_cand!r}")

    diff = mc - mb
    var_b = (sb * sb) / n_base
    var_c = (sc * sc) / n_cand
    se = math.sqrt(var_b + var_c)

    if se <= 1e-12:
        t_stat = 0.0 if abs(diff) <= 1e-12 else math.copysign(1e6, diff)
        df = float(n_base + n_cand - 2)
    else:
        t_stat = diff / se
        denom = ((var_b * var_b) / max(1, n_base - 1)) + (
            (var_c * var_c) / max(1, n_cand - 1)
        )
        df = ((var_b + var_c) ** 2) / denom if denom > 0.0 else float(n_base + n_cand - 2)

    abs_t = abs(t_stat)
    eff_df = max(2.0, df)
    z = (
        abs_t
        * (1.0 - 1.0 / (4.0 * eff_df))
        / math.sqrt(1.0 + (abs_t * abs_t) / (2.0 * eff_df))
    )
    p_value = max(0.0, min(1.0, math.erfc(z / math.sqrt(2.0))))
    ci_half = 1.96 * se

    return {
        "delta": round(diff, 6),
        "se": round(se, 6),
        "t_stat": round(t_stat, 4),
        "df": round(df, 2),
        "p_value": round(p_value, 6),
        "ci95_low": round(diff - ci_half, 6),
        "ci95_high": round(diff + ci_half, 6),
    }


def _validate_candidate_metrics(
    candidate: dict[str, Any],
    baseline: dict[str, Any],
) -> tuple[dict[str, float], dict[str, float]]:
    if not isinstance(candidate, dict):
        raise TypeError("candidate must be a JSON object")

    raw_metrics = candidate.get("metrics") if isinstance(candidate.get("metrics"), dict) else candidate
    raw_stds = candidate.get("stds") if isinstance(candidate.get("stds"), dict) else {}

    metrics: dict[str, float] = {}
    stds: dict[str, float] = {}

    for key in METRIC_ORDER:
        spec = METRIC_SPECS[key]
        if key not in raw_metrics:
            raise ValueError(f"Missing required candidate metric '{key}'")
        val = _validate_finite_number(key, raw_metrics[key])
        min_val = spec["min_val"]
        max_val = spec["max_val"]
        if min_val is not None and val < min_val:
            raise ValueError(f"{key} must be >= {min_val}, got {val}")
        if max_val is not None and val > max_val:
            raise ValueError(f"{key} must be <= {max_val}, got {val}")
        metrics[key] = val

        if key in raw_stds:
            std_val = _validate_finite_number(f"stds.{key}", raw_stds[key])
            if std_val < 0.0:
                raise ValueError(f"stds.{key} must be non-negative, got {std_val}")
            stds[key] = std_val
        else:
            stds[key] = float(baseline["stds"].get(key, spec["default_std"]))

    return metrics, stds


def _evaluate_metric_guardrail(
    key: str,
    base_val: float,
    cand_val: float,
    test_res: dict[str, float],
) -> dict[str, Any]:
    spec = METRIC_SPECS[key]
    alpha = GUARDRAIL_THRESHOLDS["alpha"]
    delta = cand_val - base_val
    threshold = float(spec["threshold_delta"])
    p_value = float(test_res["p_value"])

    stat_breach = False
    if spec["direction"] == "higher":
        stat_breach = (delta < threshold) and (p_value < alpha)
    else:
        stat_breach = (delta > threshold) and (p_value < alpha)

    hard_breach = False
    hard_reason: str | None = None
    if spec["hard_min"] is not None and cand_val < float(spec["hard_min"]):
        hard_breach = True
        hard_reason = f"hard_floor<{spec['hard_min']}"
    if spec["hard_max"] is not None and cand_val > float(spec["hard_max"]):
        hard_breach = True
        hard_reason = f"hard_ceiling>{spec['hard_max']}"

    breached = stat_breach or hard_breach
    if hard_breach and stat_breach:
        reason = f"stat_regression_and_{hard_reason}"
    elif hard_breach:
        reason = str(hard_reason)
    elif stat_breach:
        reason = "stat_regression"
    else:
        reason = "pass"

    return {
        "metric": key,
        "label": spec["label"],
        "direction": spec["direction"],
        "baseline": round(base_val, 6),
        "candidate": round(cand_val, 6),
        "threshold_delta": threshold,
        "delta": test_res["delta"],
        "se": test_res["se"],
        "t_stat": test_res["t_stat"],
        "df": test_res["df"],
        "p_value": test_res["p_value"],
        "ci95_low": test_res["ci95_low"],
        "ci95_high": test_res["ci95_high"],
        "statistically_significant": p_value < alpha,
        "breached": breached,
        "reason": reason,
        "verdict": "ROLLBACK" if breached else "PASS",
    }


def _latest_promoted_version() -> str:
    for spec in reversed(RELEASE_SPECS):
        if spec.get("expected_decision") == "PROMOTE":
            return str(spec["version"])
    return str(RELEASE_SPECS[-1]["version"])


def evaluate_candidate_rollout(
    candidate: dict[str, Any],
    *,
    baseline_version: str | None = None,
) -> dict[str, Any]:
    """Evaluate a candidate release through progressive 1%->5%->25%->100% canary stages."""
    releases_map = _release_by_version()
    base_ver = baseline_version if baseline_version is not None else _latest_promoted_version()
    if not isinstance(base_ver, str) or base_ver not in releases_map:
        raise KeyError(f"Unknown baseline_version: {base_ver!r}")

    baseline = releases_map[base_ver]
    cand_metrics, cand_stds = _validate_candidate_metrics(candidate, baseline)

    stages: list[dict[str, Any]] = []
    halted_at_pct: int | None = None
    breached_guardrails: list[str] = []
    final_metric_tests: list[dict[str, Any]] = []

    for pct in CANARY_STAGES:
        n_cand = STAGE_SAMPLE_SIZES[pct]
        n_base = n_cand * BASELINE_SAMPLE_MULTIPLIER

        if halted_at_pct is not None:
            stages.append(
                {
                    "traffic_pct": pct,
                    "n_base": n_base,
                    "n_cand": n_cand,
                    "verdict": "SKIPPED",
                    "breached_guardrails": [],
                    "metric_tests": [],
                }
            )
            continue

        stage_tests: list[dict[str, Any]] = []
        stage_breaches: list[str] = []
        for key in METRIC_ORDER:
            base_val = float(baseline["metrics"][key])
            base_std = float(baseline["stds"][key])
            cand_val = cand_metrics[key]
            cand_std = cand_stds[key]
            t_res = welch_t_test(base_val, base_std, n_base, cand_val, cand_std, n_cand)
            m_eval = _evaluate_metric_guardrail(key, base_val, cand_val, t_res)
            stage_tests.append(m_eval)
            if m_eval["breached"]:
                stage_breaches.append(key)

        final_metric_tests = stage_tests
        if stage_breaches:
            halted_at_pct = pct
            breached_guardrails = list(stage_breaches)
            stages.append(
                {
                    "traffic_pct": pct,
                    "n_base": n_base,
                    "n_cand": n_cand,
                    "verdict": "ROLLBACK",
                    "breached_guardrails": list(stage_breaches),
                    "metric_tests": stage_tests,
                }
            )
        else:
            stages.append(
                {
                    "traffic_pct": pct,
                    "n_base": n_base,
                    "n_cand": n_cand,
                    "verdict": "PASS",
                    "breached_guardrails": [],
                    "metric_tests": stage_tests,
                }
            )

    decision = "ROLLBACK" if halted_at_pct is not None else "PROMOTE"
    final_traffic_pct = 0 if decision == "ROLLBACK" else CANARY_STAGES[-1]

    return {
        "decision": decision,
        "baseline_version": base_ver,
        "halted_at_pct": halted_at_pct,
        "final_traffic_pct": final_traffic_pct,
        "breached_guardrails": breached_guardrails,
        "candidate_metrics": {k: round(cand_metrics[k], 6) for k in METRIC_ORDER},
        "baseline_metrics": {k: round(float(baseline["metrics"][k]), 6) for k in METRIC_ORDER},
        "stages": stages,
        "metric_tests": final_metric_tests,
        "alpha": GUARDRAIL_THRESHOLDS["alpha"],
        "mode": "live_python_evaluator",
    }


def get_release_ledger() -> dict[str, Any]:
    """Build the 12-release longitudinal eval ledger with sequential canary decisions."""
    releases_out: list[dict[str, Any]] = []
    last_promoted_version: str | None = None
    promoted_count = 0
    rolled_back_count = 0

    for idx, spec in enumerate(RELEASE_SPECS):
        version = str(spec["version"])
        if idx == 0:
            eval_summary: dict[str, Any] = {
                "decision": "PROMOTE",
                "baseline_version": None,
                "halted_at_pct": None,
                "final_traffic_pct": 100,
                "breached_guardrails": [],
                "stages": [
                    {
                        "traffic_pct": pct,
                        "n_base": STAGE_SAMPLE_SIZES[pct] * BASELINE_SAMPLE_MULTIPLIER,
                        "n_cand": STAGE_SAMPLE_SIZES[pct],
                        "verdict": "PASS",
                        "breached_guardrails": [],
                    }
                    for pct in CANARY_STAGES
                ],
            }
            last_promoted_version = version
            promoted_count += 1
        else:
            res = evaluate_candidate_rollout(
                {"metrics": spec["metrics"], "stds": spec["stds"]},
                baseline_version=last_promoted_version,
            )
            eval_summary = {
                "decision": res["decision"],
                "baseline_version": res["baseline_version"],
                "halted_at_pct": res["halted_at_pct"],
                "final_traffic_pct": res["final_traffic_pct"],
                "breached_guardrails": res["breached_guardrails"],
                "stages": [
                    {
                        "traffic_pct": st["traffic_pct"],
                        "n_base": st["n_base"],
                        "n_cand": st["n_cand"],
                        "verdict": st["verdict"],
                        "breached_guardrails": st["breached_guardrails"],
                    }
                    for st in res["stages"]
                ],
            }
            if res["decision"] == "PROMOTE":
                last_promoted_version = version
                promoted_count += 1
            else:
                rolled_back_count += 1

        releases_out.append(
            {
                "version": version,
                "date": spec["date"],
                "commit_tag": spec["commit_tag"],
                "title": spec["title"],
                "change_summary": spec["change_summary"],
                "metrics": copy.deepcopy(spec["metrics"]),
                "stds": copy.deepcopy(spec["stds"]),
                "decision": eval_summary["decision"],
                "baseline_version": eval_summary["baseline_version"],
                "halted_at_pct": eval_summary["halted_at_pct"],
                "final_traffic_pct": eval_summary["final_traffic_pct"],
                "breached_guardrails": eval_summary["breached_guardrails"],
                "stages": eval_summary["stages"],
            }
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "releases_total": len(releases_out),
        "promoted_count": promoted_count,
        "rolled_back_count": rolled_back_count,
        "latest_promoted_version": last_promoted_version,
        "canary_stages": list(CANARY_STAGES),
        "stage_sample_sizes": {str(k): v for k, v in STAGE_SAMPLE_SIZES.items()},
        "baseline_sample_multiplier": BASELINE_SAMPLE_MULTIPLIER,
        "guardrail_thresholds": copy.deepcopy(GUARDRAIL_THRESHOLDS),
        "metric_order": list(METRIC_ORDER),
        "metric_specs": copy.deepcopy(METRIC_SPECS),
        "presets": copy.deepcopy(CANDIDATE_PRESETS),
        "releases": releases_out,
    }


def sign_receipt(body: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical SHA-256 signature to a receipt/ledger payload."""
    clean = {k: v for k, v in body.items() if k != "receipt_sha256"}
    digest = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return {**clean, "receipt_sha256": digest}


def verify_receipt(receipt: dict[str, Any]) -> bool:
    """Verify canonical SHA-256 signature on a receipt/ledger payload."""
    if not isinstance(receipt, dict):
        return False
    claimed = receipt.get("receipt_sha256")
    if not isinstance(claimed, str) or len(claimed) != 64:
        return False
    clean = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    expected = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return claimed == expected


def verify_rollout_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run full verification over all 12 releases and synthetic canary presets."""
    ledger = get_release_ledger()
    checks: list[dict[str, Any]] = []

    # 1. Verify all 12 releases match their expected promotion/rollback behavior
    for spec, rel in zip(RELEASE_SPECS, ledger["releases"]):
        expected = spec["expected_decision"]
        passed = rel["decision"] == expected and (
            (expected == "PROMOTE" and rel["final_traffic_pct"] == 100 and rel["halted_at_pct"] is None)
            or (expected == "ROLLBACK" and rel["final_traffic_pct"] == 0 and rel["halted_at_pct"] in (1, 5, 25))
        )
        checks.append(
            {
                "name": f"release_{rel['version']}",
                "expected": expected,
                "actual": rel["decision"],
                "halted_at_pct": rel["halted_at_pct"],
                "breached_guardrails": rel["breached_guardrails"],
                "passed": passed,
            }
        )

    # 2. Verify all 4 interactive presets against latest promoted baseline (v2.1)
    preset_results: dict[str, Any] = {}
    for preset_id, preset in CANDIDATE_PRESETS.items():
        res = evaluate_candidate_rollout(
            preset["candidate"],
            baseline_version=ledger["latest_promoted_version"],
        )
        expected = preset["expected_decision"]
        passed = res["decision"] == expected
        preset_results[preset_id] = {
            "decision": res["decision"],
            "halted_at_pct": res["halted_at_pct"],
            "final_traffic_pct": res["final_traffic_pct"],
            "breached_guardrails": res["breached_guardrails"],
            "passed": passed,
        }
        checks.append(
            {
                "name": f"preset_{preset_id}",
                "expected": expected,
                "actual": res["decision"],
                "halted_at_pct": res["halted_at_pct"],
                "breached_guardrails": res["breached_guardrails"],
                "passed": passed,
            }
        )

    all_verified = (
        ledger["releases_total"] == 12
        and ledger["promoted_count"] >= 8
        and ledger["rolled_back_count"] >= 3
        and all(c["passed"] for c in checks)
    )

    body = {
        **ledger,
        "preset_results": preset_results,
        "verification_checks": checks,
        "checks_passed": sum(1 for c in checks if c["passed"]),
        "checks_total": len(checks),
        "all_verified": all_verified,
    }
    signed = sign_receipt(body)

    if write_receipt:
        target = out_path if out_path is not None else LEDGER_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(signed, indent=2) + "\n", encoding="utf-8")

    return signed


def load_or_run_ledger(path: Path | None = None) -> dict[str, Any]:
    """Load an existing verified rollout ledger or generate a fresh signed one."""
    target = path if path is not None else LEDGER_PATH
    if target.exists():
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(data, dict) and verify_receipt(data) and data.get("all_verified") is True:
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return verify_rollout_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Release Regression Ledger & Statistical Canary Rollout Lab CLI",
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Verify all 12 releases and canary presets and write signed ledger JSON.",
    )
    parser.add_argument(
        "--verify-receipt",
        metavar="PATH",
        help="Verify SHA-256 signature and all_verified status of an existing ledger JSON.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print the 12-release ledger and guardrail thresholds as JSON.",
    )
    parser.add_argument(
        "--out",
        metavar="PATH",
        help="Override output path when running --verify-all.",
    )
    args = parser.parse_args(argv)

    if args.verify_receipt:
        p = Path(args.verify_receipt)
        if not p.exists():
            print(f"ERROR: receipt file not found: {p}", file=sys.stderr)
            return 1
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: invalid JSON in {p}: {exc}", file=sys.stderr)
            return 1
        if not isinstance(data, dict) or not verify_receipt(data):
            print(f"ERROR: SHA-256 signature verification failed for {p}", file=sys.stderr)
            return 1
        if data.get("all_verified") is not True:
            print(f"ERROR: receipt {p} has all_verified={data.get('all_verified')!r}", file=sys.stderr)
            return 1
        print(
            f"VERIFIED {p} | releases={data.get('releases_total')} "
            f"promoted={data.get('promoted_count')} rolled_back={data.get('rolled_back_count')} "
            f"checks={data.get('checks_passed')}/{data.get('checks_total')} "
            f"sha256={str(data.get('receipt_sha256', ''))[:16]}..."
        )
        return 0

    if args.list:
        print(json.dumps(get_release_ledger(), indent=2))
        return 0

    if args.verify_all or not any((args.verify_receipt, args.list)):
        out_path = Path(args.out) if args.out else LEDGER_PATH
        signed = verify_rollout_suite(write_receipt=True, out_path=out_path)
        print(
            f"ROLLOUT_SUITE | all_verified={signed['all_verified']} "
            f"releases={signed['releases_total']} promoted={signed['promoted_count']} "
            f"rolled_back={signed['rolled_back_count']} "
            f"checks={signed['checks_passed']}/{signed['checks_total']} "
            f"out={out_path} sha256={signed['receipt_sha256'][:16]}..."
        )
        return 0 if signed["all_verified"] else 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
