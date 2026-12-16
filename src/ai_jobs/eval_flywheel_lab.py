"""Continuous Eval Flywheel, LLM-as-Judge Calibration & Shadow-Traffic A/B Lab.

Python 3.10+ standard library only (zero external dependencies).
Deterministically models 5 evaluation & release-gating pipelines
(vibe_check_manual, single_llm_judge, calibrated_pairwise_panel,
golden_rubric_plus_verifiers, shadow_ab_sprt_autostop) across 4 product
surfaces (code_copilot_pr, support_rag_resolution, clinical_triage_summary,
sql_bi_analyst) and 4 judge-bias / drift scenarios (clean_baseline,
verbosity_position_bias, model_self_preference, silent_prompt_regression).

Computes statistics-grounded release-gating metrics:
  - Cohen's kappa agreement with human experts (0..1)
  - Statistical power (1 - beta, 0..100%) via two-sided normal z-approximation
  - Regression escape / false-ship rate (%)
  - Judge bias distortion (percentage points)
  - Eval cost per release ($) and time-to-verdict (hours)
  - Release-gate verdict: SHIP_READY / UNDERPOWERED / BIASED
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "eval_flywheel_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "eval-flywheel-judge-ab-lab"

PIPELINE_ORDER: tuple[str, ...] = (
    "vibe_check_manual",
    "single_llm_judge",
    "calibrated_pairwise_panel",
    "golden_rubric_plus_verifiers",
    "shadow_ab_sprt_autostop",
)

PIPELINE_CATALOG: dict[str, dict[str, Any]] = {
    "vibe_check_manual": {
        "id": "vibe_check_manual",
        "name": "Manual Vibe Check (Ad-Hoc)",
        "short_label": "Vibe Check",
        "base_kappa": 0.42,
        "kappa_anchor_gain": 0.008,
        "variance_mult": 1.15,
        "bias_resistance": 0.25,
        "verifier_bonus": 0.0,
        "cost_per_sample_usd": 0.45,
        "fixed_overhead_usd": 120.0,
        "base_hours": 18.0,
        "hours_per_1k_n": 14.0,
        "uses_sprt": False,
        "sprt_speedup_factor": 1.0,
        "description": "Ad-hoc engineer eyeball review over a small prompt set. Slow, high-variance, and prone to missing regressions outside familiar cases.",
    },
    "single_llm_judge": {
        "id": "single_llm_judge",
        "name": "Single LLM-as-Judge (Pointwise)",
        "short_label": "Single Judge",
        "base_kappa": 0.58,
        "kappa_anchor_gain": 0.009,
        "variance_mult": 0.55,
        "bias_resistance": 0.15,
        "verifier_bonus": 0.0,
        "cost_per_sample_usd": 0.012,
        "fixed_overhead_usd": 15.0,
        "base_hours": 0.6,
        "hours_per_1k_n": 0.85,
        "uses_sprt": False,
        "sprt_speedup_factor": 1.0,
        "description": "Single frontier model scoring outputs pointwise on a 1-5 scale. Fast and inexpensive, but heavily distorted by verbosity, position, and self-preference bias.",
    },
    "calibrated_pairwise_panel": {
        "id": "calibrated_pairwise_panel",
        "name": "Calibrated Pairwise Judge Panel",
        "short_label": "Pairwise Panel",
        "base_kappa": 0.76,
        "kappa_anchor_gain": 0.0075,
        "variance_mult": 0.22,
        "bias_resistance": 0.74,
        "verifier_bonus": 0.03,
        "cost_per_sample_usd": 0.038,
        "fixed_overhead_usd": 45.0,
        "base_hours": 1.2,
        "hours_per_1k_n": 1.45,
        "uses_sprt": False,
        "sprt_speedup_factor": 1.0,
        "description": "Cross-family LLM jury with randomized A/B position swapping and isotonic calibration anchored to human expert labels.",
    },
    "golden_rubric_plus_verifiers": {
        "id": "golden_rubric_plus_verifiers",
        "name": "Golden Rubric + Deterministic Verifiers",
        "short_label": "Rubric + Verifiers",
        "base_kappa": 0.84,
        "kappa_anchor_gain": 0.0055,
        "variance_mult": 0.16,
        "bias_resistance": 0.88,
        "verifier_bonus": 0.06,
        "cost_per_sample_usd": 0.026,
        "fixed_overhead_usd": 60.0,
        "base_hours": 1.0,
        "hours_per_1k_n": 1.10,
        "uses_sprt": False,
        "sprt_speedup_factor": 1.0,
        "description": "Combines programmatic checks (unit tests, SQL execution, citation grounding) with decomposed binary rubrics anchored to expert gold sets.",
    },
    "shadow_ab_sprt_autostop": {
        "id": "shadow_ab_sprt_autostop",
        "name": "Shadow-Traffic A/B + SPRT Auto-Stop",
        "short_label": "Shadow SPRT",
        "base_kappa": 0.81,
        "kappa_anchor_gain": 0.0065,
        "variance_mult": 0.20,
        "bias_resistance": 0.82,
        "verifier_bonus": 0.05,
        "cost_per_sample_usd": 0.022,
        "fixed_overhead_usd": 75.0,
        "base_hours": 0.8,
        "hours_per_1k_n": 1.80,
        "uses_sprt": True,
        "sprt_speedup_factor": 0.58,
        "description": "Mirrors live production traffic to candidate models with Sequential Probability Ratio Testing (SPRT) to halt regressions early and bound false-ship risk.",
    },
}

SURFACE_ORDER: tuple[str, ...] = (
    "code_copilot_pr",
    "support_rag_resolution",
    "clinical_triage_summary",
    "sql_bi_analyst",
)

SURFACE_CATALOG: dict[str, dict[str, Any]] = {
    "code_copilot_pr": {
        "id": "code_copilot_pr",
        "name": "Code Copilot & PR Review",
        "short_label": "Code PR",
        "baseline_pass_rate": 0.72,
        "verifier_coverage": 0.85,
        "domain_ambiguity": 0.14,
        "human_gold_cost_per_sample_usd": 1.80,
        "traffic_qps_mult": 1.0,
        "description": "Automated pull-request generation and bug fixes verified with unit tests, static analysis, and maintainability rubrics.",
    },
    "support_rag_resolution": {
        "id": "support_rag_resolution",
        "name": "Support RAG Ticket Resolution",
        "short_label": "Support RAG",
        "baseline_pass_rate": 0.78,
        "verifier_coverage": 0.55,
        "domain_ambiguity": 0.20,
        "human_gold_cost_per_sample_usd": 1.10,
        "traffic_qps_mult": 0.65,
        "description": "Customer support retrieval-augmented answers requiring grounded policy citations, accurate escalation, and tone calibration.",
    },
    "clinical_triage_summary": {
        "id": "clinical_triage_summary",
        "name": "Clinical Triage & Note Summary",
        "short_label": "Clinical Triage",
        "baseline_pass_rate": 0.84,
        "verifier_coverage": 0.40,
        "domain_ambiguity": 0.28,
        "human_gold_cost_per_sample_usd": 4.50,
        "traffic_qps_mult": 1.45,
        "description": "High-stakes clinical summarization where subtle omissions or unsupported medication claims carry serious patient safety risk.",
    },
    "sql_bi_analyst": {
        "id": "sql_bi_analyst",
        "name": "Text-to-SQL BI Analyst",
        "short_label": "SQL BI",
        "baseline_pass_rate": 0.75,
        "verifier_coverage": 0.90,
        "domain_ambiguity": 0.12,
        "human_gold_cost_per_sample_usd": 1.40,
        "traffic_qps_mult": 1.10,
        "description": "Natural-language analytics queries validated via sandbox SQL execution equivalence, schema checks, and row-count invariants.",
    },
}

BIAS_ORDER: tuple[str, ...] = (
    "clean_baseline",
    "verbosity_position_bias",
    "model_self_preference",
    "silent_prompt_regression",
)

BIAS_CATALOG: dict[str, dict[str, Any]] = {
    "clean_baseline": {
        "id": "clean_baseline",
        "name": "Clean Baseline (No Drift)",
        "short_label": "Clean",
        "raw_bias_pp": 0.8,
        "kappa_penalty": 0.0,
        "regression_hazard_pp": 1.5,
        "description": "Well-matched offline and online prompt distributions with minimal judge distortion or distribution drift.",
    },
    "verbosity_position_bias": {
        "id": "verbosity_position_bias",
        "name": "Verbosity & Position Bias",
        "short_label": "Verbosity/Pos",
        "raw_bias_pp": 9.5,
        "kappa_penalty": 0.16,
        "regression_hazard_pp": 4.5,
        "description": "Candidate generates 40% longer responses or appears in slot A, inflating uncalibrated pointwise LLM judge scores without improving accuracy.",
    },
    "model_self_preference": {
        "id": "model_self_preference",
        "name": "Model Self-Preference Bias",
        "short_label": "Self-Pref",
        "raw_bias_pp": 11.0,
        "kappa_penalty": 0.19,
        "regression_hazard_pp": 5.5,
        "description": "Same-family LLM judge systematically favors its own token probabilities and phrasing style over stronger cross-family candidates.",
    },
    "silent_prompt_regression": {
        "id": "silent_prompt_regression",
        "name": "Silent Prompt / Distribution Regression",
        "short_label": "Silent Drift",
        "raw_bias_pp": 7.5,
        "kappa_penalty": 0.14,
        "regression_hazard_pp": 8.0,
        "description": "Upstream system-prompt or retrieval schema shift degrades tail-query quality while static offline benchmarks still appear green.",
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "pipeline_id": "calibrated_pairwise_panel",
    "surface_id": "code_copilot_pr",
    "bias_scenario": "verbosity_position_bias",
    "sample_size_n": 1500,
    "min_detectable_effect_pct": 2.5,
    "human_gold_anchor_pct": 10.0,
    "significance_alpha": 0.05,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "sample_size_n": (100, 5000),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "min_detectable_effect_pct": (0.5, 5.0),
    "human_gold_anchor_pct": (0.0, 25.0),
    "significance_alpha": (0.01, 0.10),
}

_POWER_N_GRID: tuple[int, ...] = (100, 300, 600, 1000, 1500, 2500, 3500, 5000)
_POWER_MDE_GRID: tuple[float, ...] = (1.0, 2.0, 3.0, 4.0)


def _round2(value: float) -> float:
    return round(float(value), 2)


def _round4(value: float) -> float:
    return round(float(value), 4)


def _norm_cdf(x: float) -> float:
    """Standard normal cumulative distribution function Phi(x)."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_ppf(p: float) -> float:
    """Inverse standard normal CDF Phi^{-1}(p) via Acklam's rational approximation."""
    if p <= 0.0 or p >= 1.0:
        raise ValueError(f"p must be in (0, 1), got {p!r}")

    a = (
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    )
    b = (
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    )
    c = (
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    )
    d = (
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    )

    p_low = 0.02425
    p_high = 1.0 - p_low

    if p < p_low:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    if p <= p_high:
        q = p - 0.5
        r = q * q
        return (
            (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q
        ) / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)
    q = math.sqrt(-2.0 * math.log(1.0 - p))
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
        (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
    )


def _validate_float(name: str, value: Any, lo: float, hi: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite number in [{lo}, {hi}]")
    try:
        fval = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} overflows float range [{lo}, {hi}]") from exc
    if not math.isfinite(fval) or fval < lo or fval > hi:
        raise ValueError(f"{name} must be a finite number in [{lo}, {hi}], got {value!r}")
    return fval


def _validate_int(name: str, value: Any, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer in [{lo}, {hi}]")
    if value < lo or value > hi:
        raise ValueError(f"{name} must be an integer in [{lo}, {hi}], got {value!r}")
    return value


def list_eval_flywheel_catalog() -> dict[str, Any]:
    """Return deep copies of pipelines, product surfaces, bias scenarios, and defaults."""
    return {
        "pipelines": copy.deepcopy(PIPELINE_CATALOG),
        "surfaces": copy.deepcopy(SURFACE_CATALOG),
        "bias_scenarios": copy.deepcopy(BIAS_CATALOG),
        "pipeline_order": list(PIPELINE_ORDER),
        "surface_order": list(SURFACE_ORDER),
        "bias_order": list(BIAS_ORDER),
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

    pipeline_id = raw.get("pipeline_id", DEFAULT_CONFIG["pipeline_id"])
    if not isinstance(pipeline_id, str) or pipeline_id not in PIPELINE_CATALOG:
        raise KeyError(
            f"Unknown pipeline_id {pipeline_id!r}. Valid: {', '.join(PIPELINE_CATALOG.keys())}"
        )

    surface_id = raw.get("surface_id", DEFAULT_CONFIG["surface_id"])
    if not isinstance(surface_id, str) or surface_id not in SURFACE_CATALOG:
        raise KeyError(
            f"Unknown surface_id {surface_id!r}. Valid: {', '.join(SURFACE_CATALOG.keys())}"
        )

    bias_scenario = raw.get("bias_scenario", DEFAULT_CONFIG["bias_scenario"])
    if not isinstance(bias_scenario, str) or bias_scenario not in BIAS_CATALOG:
        raise KeyError(
            f"Unknown bias_scenario {bias_scenario!r}. Valid: {', '.join(BIAS_CATALOG.keys())}"
        )

    cfg: dict[str, Any] = {
        "pipeline_id": pipeline_id,
        "surface_id": surface_id,
        "bias_scenario": bias_scenario,
    }

    for k, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_int(k, val, lo, hi)

    for k, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_float(k, val, lo, hi)

    return cfg


def _evaluate_single(
    pipeline: dict[str, Any],
    surface: dict[str, Any],
    bias: dict[str, Any],
    sample_size_n: int,
    min_detectable_effect_pct: float,
    human_gold_anchor_pct: float,
    significance_alpha: float,
) -> dict[str, Any]:
    """Core deterministic statistics-grounded evaluation for a single configuration."""
    # 1. Judge bias distortion (percentage points)
    anchor_mitigation = 1.0 - (0.018 * human_gold_anchor_pct)
    effective_resistance = min(
        0.95,
        float(pipeline["bias_resistance"])
        + float(pipeline["verifier_bonus"]) * float(surface["verifier_coverage"]),
    )
    judge_bias_distortion_pp = (
        float(bias["raw_bias_pp"]) * (1.0 - effective_resistance) * anchor_mitigation
    )

    # 2. Cohen's kappa agreement with human experts (0..1)
    verifier_lift = float(pipeline["verifier_bonus"]) * float(surface["verifier_coverage"])
    ambiguity_drag = float(surface["domain_ambiguity"]) * (
        1.0 - 0.55 * float(pipeline["bias_resistance"])
    )
    bias_drag = float(bias["kappa_penalty"]) * (1.0 - float(pipeline["bias_resistance"]))
    anchor_lift = float(pipeline["kappa_anchor_gain"]) * human_gold_anchor_pct
    raw_kappa = float(pipeline["base_kappa"]) + verifier_lift - ambiguity_drag - bias_drag + anchor_lift
    cohens_kappa = max(0.05, min(0.98, raw_kappa))

    # 3. Statistical power (1 - beta, 0..100%) via two-sided normal z-approximation
    p0 = float(surface["baseline_pass_rate"])
    delta = min_detectable_effect_pct / 100.0
    effective_delta = delta * (0.55 + 0.45 * cohens_kappa)
    se = math.sqrt((2.0 * p0 * (1.0 - p0) * float(pipeline["variance_mult"])) / float(sample_size_n))
    z_crit = _norm_ppf(1.0 - (significance_alpha / 2.0))
    z_stat = effective_delta / max(se, 1e-9)
    raw_power = _norm_cdf(z_stat - z_crit) + _norm_cdf(-z_stat - z_crit)
    statistical_power_pct = max(0.0, min(100.0, raw_power * 100.0))

    # Required sample size N for 80% power at the active MDE, alpha, kappa, and pipeline variance
    z_beta_80 = _norm_ppf(0.80)
    req_n_float = (
        2.0 * p0 * (1.0 - p0) * float(pipeline["variance_mult"]) * ((z_crit + z_beta_80) ** 2)
    ) / max(effective_delta * effective_delta, 1e-9)
    required_n_for_80_power = max(100, int(math.ceil(req_n_float)))

    # 4. Regression escape / false-ship rate (%)
    type2_miss = 1.0 - (statistical_power_pct / 100.0)
    drift_exposure = 0.35 if bool(pipeline["uses_sprt"]) else 1.0
    base_hazard = float(bias["regression_hazard_pp"]) * drift_exposure
    escape_raw = (
        base_hazard * (0.35 + 0.65 * type2_miss)
        + 0.65 * judge_bias_distortion_pp
        + 4.5 * (1.0 - cohens_kappa) * type2_miss
    )
    regression_escape_rate_pct = max(0.2, min(45.0, escape_raw))

    # 5. Eval cost per release ($)
    sprt_mult = float(pipeline["sprt_speedup_factor"]) if bool(pipeline["uses_sprt"]) else 1.0
    gold_samples = float(sample_size_n) * (human_gold_anchor_pct / 100.0)
    pipeline_sample_cost = float(sample_size_n) * sprt_mult * float(pipeline["cost_per_sample_usd"])
    gold_anchor_cost = gold_samples * float(surface["human_gold_cost_per_sample_usd"])
    eval_cost_usd = float(pipeline["fixed_overhead_usd"]) + pipeline_sample_cost + gold_anchor_cost

    # 6. Time-to-verdict (hours)
    traffic_mult = float(surface["traffic_qps_mult"]) if bool(pipeline["uses_sprt"]) else 1.0
    exec_hours = (
        float(pipeline["base_hours"])
        + (float(sample_size_n) / 1000.0) * float(pipeline["hours_per_1k_n"]) * traffic_mult
    ) * sprt_mult
    anchor_hours = gold_samples / 120.0
    time_to_verdict_hours = exec_hours + anchor_hours

    # 7. Release-gate verdict: SHIP_READY / UNDERPOWERED / BIASED
    if judge_bias_distortion_pp >= 3.0 or cohens_kappa < 0.60:
        verdict_code = "BIASED"
        verdict_label = "BIASED — Judge Distortion or Low Human Agreement Blocks Release"
        pass_all = False
    elif statistical_power_pct < 80.0:
        verdict_code = "UNDERPOWERED"
        verdict_label = "UNDERPOWERED — Statistical Power Below 80% Release Threshold"
        pass_all = False
    else:
        verdict_code = "SHIP_READY"
        verdict_label = "SHIP_READY — Calibrated Judge, >=80% Power & Bounded Regression Risk"
        pass_all = True

    return {
        "pipeline_id": pipeline["id"],
        "pipeline_name": pipeline["name"],
        "pipeline_short": pipeline["short_label"],
        "surface_id": surface["id"],
        "surface_name": surface["name"],
        "surface_short": surface["short_label"],
        "bias_scenario": bias["id"],
        "bias_name": bias["name"],
        "bias_short": bias["short_label"],
        "uses_sprt": bool(pipeline["uses_sprt"]),
        "cohens_kappa": _round4(cohens_kappa),
        "statistical_power_pct": _round2(statistical_power_pct),
        "z_critical": _round4(z_crit),
        "z_statistic": _round4(z_stat),
        "standard_error_pct": _round4(se * 100.0),
        "effective_mde_pct": _round4(effective_delta * 100.0),
        "required_n_for_80_power": required_n_for_80_power,
        "regression_escape_rate_pct": _round2(regression_escape_rate_pct),
        "judge_bias_distortion_pp": _round2(judge_bias_distortion_pp),
        "eval_cost_usd": _round2(eval_cost_usd),
        "gold_anchor_cost_usd": _round2(gold_anchor_cost),
        "gold_anchor_samples": int(round(gold_samples)),
        "time_to_verdict_hours": _round2(time_to_verdict_hours),
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "pass_all": pass_all,
    }


def simulate_eval_flywheel(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic continuous eval flywheel, judge calibration, and shadow A/B simulation."""
    cfg = _normalize_config(config)
    pipeline = PIPELINE_CATALOG[cfg["pipeline_id"]]
    surface = SURFACE_CATALOG[cfg["surface_id"]]
    bias = BIAS_CATALOG[cfg["bias_scenario"]]

    primary = _evaluate_single(
        pipeline=pipeline,
        surface=surface,
        bias=bias,
        sample_size_n=cfg["sample_size_n"],
        min_detectable_effect_pct=cfg["min_detectable_effect_pct"],
        human_gold_anchor_pct=cfg["human_gold_anchor_pct"],
        significance_alpha=cfg["significance_alpha"],
    )

    pipeline_comparison = [
        _evaluate_single(
            pipeline=PIPELINE_CATALOG[pid],
            surface=surface,
            bias=bias,
            sample_size_n=cfg["sample_size_n"],
            min_detectable_effect_pct=cfg["min_detectable_effect_pct"],
            human_gold_anchor_pct=cfg["human_gold_anchor_pct"],
            significance_alpha=cfg["significance_alpha"],
        )
        for pid in PIPELINE_ORDER
    ]

    surface_comparison = [
        _evaluate_single(
            pipeline=pipeline,
            surface=SURFACE_CATALOG[sid],
            bias=bias,
            sample_size_n=cfg["sample_size_n"],
            min_detectable_effect_pct=cfg["min_detectable_effect_pct"],
            human_gold_anchor_pct=cfg["human_gold_anchor_pct"],
            significance_alpha=cfg["significance_alpha"],
        )
        for sid in SURFACE_ORDER
    ]

    bias_comparison = [
        _evaluate_single(
            pipeline=pipeline,
            surface=surface,
            bias=BIAS_CATALOG[bid],
            sample_size_n=cfg["sample_size_n"],
            min_detectable_effect_pct=cfg["min_detectable_effect_pct"],
            human_gold_anchor_pct=cfg["human_gold_anchor_pct"],
            significance_alpha=cfg["significance_alpha"],
        )
        for bid in BIAS_ORDER
    ]

    # Power curves across sample size N for 4 MDE thresholds
    power_curves: dict[str, list[dict[str, float]]] = {}
    for mde in _POWER_MDE_GRID:
        mde_key = f"{mde:.1f}"
        pts: list[dict[str, float]] = []
        for n_val in _POWER_N_GRID:
            pt = _evaluate_single(
                pipeline=pipeline,
                surface=surface,
                bias=bias,
                sample_size_n=n_val,
                min_detectable_effect_pct=mde,
                human_gold_anchor_pct=cfg["human_gold_anchor_pct"],
                significance_alpha=cfg["significance_alpha"],
            )
            pts.append(
                {
                    "n": float(n_val),
                    "power_pct": pt["statistical_power_pct"],
                    "escape_pct": pt["regression_escape_rate_pct"],
                }
            )
        power_curves[mde_key] = pts

    return {
        "config": cfg,
        "pipeline": copy.deepcopy(pipeline),
        "surface": copy.deepcopy(surface),
        "bias": copy.deepcopy(bias),
        "calibration": {
            "cohens_kappa": primary["cohens_kappa"],
            "judge_bias_distortion_pp": primary["judge_bias_distortion_pp"],
            "gold_anchor_samples": primary["gold_anchor_samples"],
            "uses_sprt": primary["uses_sprt"],
        },
        "power_stats": {
            "statistical_power_pct": primary["statistical_power_pct"],
            "z_critical": primary["z_critical"],
            "z_statistic": primary["z_statistic"],
            "standard_error_pct": primary["standard_error_pct"],
            "effective_mde_pct": primary["effective_mde_pct"],
            "required_n_for_80_power": primary["required_n_for_80_power"],
        },
        "risk": {
            "regression_escape_rate_pct": primary["regression_escape_rate_pct"],
        },
        "operations": {
            "eval_cost_usd": primary["eval_cost_usd"],
            "gold_anchor_cost_usd": primary["gold_anchor_cost_usd"],
            "time_to_verdict_hours": primary["time_to_verdict_hours"],
        },
        "verdict": {
            "code": primary["verdict_code"],
            "label": primary["verdict_label"],
            "pass_all": primary["pass_all"],
        },
        "pipeline_comparison": pipeline_comparison,
        "surface_comparison": surface_comparison,
        "bias_comparison": bias_comparison,
        "power_curves": power_curves,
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


def run_eval_flywheel_suite(
    *,
    write_receipt: bool = False,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run benchmark presets, verify all 8 mathematical invariants, and emit signed receipt."""
    default_sim = simulate_eval_flywheel(DEFAULT_CONFIG)

    preset_specs = [
        ("code_pairwise_verbosity", "calibrated_pairwise_panel", "code_copilot_pr", "verbosity_position_bias", 1500, 2.5, 10.0, 0.05),
        ("code_single_judge_biased", "single_llm_judge", "code_copilot_pr", "model_self_preference", 1500, 2.5, 5.0, 0.05),
        ("sql_rubric_verifiers", "golden_rubric_plus_verifiers", "sql_bi_analyst", "verbosity_position_bias", 1200, 2.5, 10.0, 0.05),
        ("support_shadow_sprt_drift", "shadow_ab_sprt_autostop", "support_rag_resolution", "silent_prompt_regression", 1800, 2.5, 12.0, 0.05),
        ("clinical_underpowered_n250", "calibrated_pairwise_panel", "clinical_triage_summary", "clean_baseline", 250, 2.0, 15.0, 0.05),
        ("support_vibe_check_manual", "vibe_check_manual", "support_rag_resolution", "silent_prompt_regression", 1200, 2.5, 5.0, 0.05),
    ]
    benchmarks: list[dict[str, Any]] = []
    for pid, pipe_id, surf_id, bias_id, n_val, mde, anchor, alpha in preset_specs:
        sim = simulate_eval_flywheel(
            {
                "pipeline_id": pipe_id,
                "surface_id": surf_id,
                "bias_scenario": bias_id,
                "sample_size_n": n_val,
                "min_detectable_effect_pct": mde,
                "human_gold_anchor_pct": anchor,
                "significance_alpha": alpha,
            }
        )
        benchmarks.append(
            {
                "preset_id": pid,
                "pipeline_id": pipe_id,
                "pipeline_name": sim["pipeline"]["name"],
                "surface_id": surf_id,
                "surface_name": sim["surface"]["name"],
                "bias_scenario": bias_id,
                "bias_name": sim["bias"]["name"],
                "sample_size_n": n_val,
                "min_detectable_effect_pct": mde,
                "human_gold_anchor_pct": anchor,
                "significance_alpha": alpha,
                "cohens_kappa": sim["calibration"]["cohens_kappa"],
                "statistical_power_pct": sim["power_stats"]["statistical_power_pct"],
                "regression_escape_rate_pct": sim["risk"]["regression_escape_rate_pct"],
                "judge_bias_distortion_pp": sim["calibration"]["judge_bias_distortion_pp"],
                "eval_cost_usd": sim["operations"]["eval_cost_usd"],
                "time_to_verdict_hours": sim["operations"]["time_to_verdict_hours"],
                "verdict": sim["verdict"]["code"],
            }
        )

    valid_verdicts = {"SHIP_READY", "UNDERPOWERED", "BIASED"}

    # INV-01: full pipeline x surface and surface x bias sweeps valid
    sweep_pipe_surf = [
        simulate_eval_flywheel({"pipeline_id": pid, "surface_id": sid})
        for pid in PIPELINE_ORDER
        for sid in SURFACE_ORDER
    ]
    sweep_surf_bias = [
        simulate_eval_flywheel({"surface_id": sid, "bias_scenario": bid})
        for sid in SURFACE_ORDER
        for bid in BIAS_ORDER
    ]

    # INV-02: statistical power strictly monotonic in sample_size_n
    n_grid = (200, 600, 1500, 3500)
    power_by_n = [
        simulate_eval_flywheel(
            {
                "pipeline_id": "calibrated_pairwise_panel",
                "surface_id": "code_copilot_pr",
                "bias_scenario": "clean_baseline",
                "sample_size_n": nv,
                "min_detectable_effect_pct": 2.0,
                "human_gold_anchor_pct": 10.0,
                "significance_alpha": 0.05,
            }
        )["power_stats"]["statistical_power_pct"]
        for nv in n_grid
    ]

    # INV-03: statistical power strictly monotonic in min_detectable_effect_pct
    mde_grid = (0.8, 1.5, 2.5, 4.0)
    power_by_mde = [
        simulate_eval_flywheel(
            {
                "pipeline_id": "calibrated_pairwise_panel",
                "surface_id": "support_rag_resolution",
                "bias_scenario": "clean_baseline",
                "sample_size_n": 1000,
                "min_detectable_effect_pct": mv,
                "human_gold_anchor_pct": 10.0,
                "significance_alpha": 0.05,
            }
        )["power_stats"]["statistical_power_pct"]
        for mv in mde_grid
    ]

    # INV-04: calibrated panel & golden rubric reduce judge bias distortion vs single judge
    single_verb = simulate_eval_flywheel(
        {"pipeline_id": "single_llm_judge", "bias_scenario": "verbosity_position_bias"}
    )
    panel_verb = simulate_eval_flywheel(
        {"pipeline_id": "calibrated_pairwise_panel", "bias_scenario": "verbosity_position_bias"}
    )
    rubric_verb = simulate_eval_flywheel(
        {"pipeline_id": "golden_rubric_plus_verifiers", "bias_scenario": "verbosity_position_bias"}
    )
    single_self = simulate_eval_flywheel(
        {"pipeline_id": "single_llm_judge", "bias_scenario": "model_self_preference"}
    )
    panel_self = simulate_eval_flywheel(
        {"pipeline_id": "calibrated_pairwise_panel", "bias_scenario": "model_self_preference"}
    )
    rubric_self = simulate_eval_flywheel(
        {"pipeline_id": "golden_rubric_plus_verifiers", "bias_scenario": "model_self_preference"}
    )

    # INV-05: higher human_gold_anchor_pct monotonically improves Cohen's kappa and cuts bias
    anchor_grid = (0.0, 5.0, 15.0, 25.0)
    anchor_sims = [
        simulate_eval_flywheel(
            {
                "pipeline_id": "calibrated_pairwise_panel",
                "surface_id": "clinical_triage_summary",
                "bias_scenario": "verbosity_position_bias",
                "human_gold_anchor_pct": ap,
            }
        )
        for ap in anchor_grid
    ]
    kappas_by_anchor = [s["calibration"]["cohens_kappa"] for s in anchor_sims]
    bias_by_anchor = [s["calibration"]["judge_bias_distortion_pp"] for s in anchor_sims]

    # INV-06: SPRT shadow A/B reduces time-to-verdict, escape rate, and cost vs manual vibe check
    sprt_drift = simulate_eval_flywheel(
        {
            "pipeline_id": "shadow_ab_sprt_autostop",
            "surface_id": "support_rag_resolution",
            "bias_scenario": "silent_prompt_regression",
            "sample_size_n": 1500,
            "min_detectable_effect_pct": 2.5,
            "human_gold_anchor_pct": 10.0,
        }
    )
    vibe_drift = simulate_eval_flywheel(
        {
            "pipeline_id": "vibe_check_manual",
            "surface_id": "support_rag_resolution",
            "bias_scenario": "silent_prompt_regression",
            "sample_size_n": 1500,
            "min_detectable_effect_pct": 2.5,
            "human_gold_anchor_pct": 10.0,
        }
    )

    # INV-07: stricter significance_alpha strictly lowers statistical power at fixed N
    alpha_grid = (0.10, 0.05, 0.01)
    power_by_alpha = [
        simulate_eval_flywheel(
            {
                "pipeline_id": "calibrated_pairwise_panel",
                "surface_id": "code_copilot_pr",
                "bias_scenario": "clean_baseline",
                "sample_size_n": 1000,
                "min_detectable_effect_pct": 2.0,
                "significance_alpha": al,
            }
        )["power_stats"]["statistical_power_pct"]
        for al in alpha_grid
    ]

    # INV-08: release gate cleanly separates SHIP_READY, UNDERPOWERED, and BIASED
    gate_ship = simulate_eval_flywheel(DEFAULT_CONFIG)
    gate_under = simulate_eval_flywheel(
        {
            "pipeline_id": "calibrated_pairwise_panel",
            "surface_id": "code_copilot_pr",
            "bias_scenario": "clean_baseline",
            "sample_size_n": 250,
            "min_detectable_effect_pct": 2.0,
            "human_gold_anchor_pct": 10.0,
        }
    )
    gate_biased = simulate_eval_flywheel(
        {
            "pipeline_id": "single_llm_judge",
            "surface_id": "code_copilot_pr",
            "bias_scenario": "model_self_preference",
            "sample_size_n": 2000,
            "min_detectable_effect_pct": 3.0,
            "human_gold_anchor_pct": 5.0,
        }
    )

    invariants = [
        {
            "id": "INV-01",
            "name": "all_pipelines_surfaces_biases_valid",
            "passed": (
                len(sweep_pipe_surf) == 20
                and len(sweep_surf_bias) == 16
                and all(
                    0.0 <= s["calibration"]["cohens_kappa"] <= 1.0
                    and 0.0 <= s["power_stats"]["statistical_power_pct"] <= 100.0
                    and s["risk"]["regression_escape_rate_pct"] > 0.0
                    and s["operations"]["eval_cost_usd"] > 0.0
                    and s["operations"]["time_to_verdict_hours"] > 0.0
                    and s["verdict"]["code"] in valid_verdicts
                    for s in sweep_pipe_surf + sweep_surf_bias
                )
            ),
            "detail": "20 pipeline x surface and 16 surface x bias points verified with bounded kappa, power, cost, latency, and verdicts",
        },
        {
            "id": "INV-02",
            "name": "statistical_power_strictly_monotonic_in_sample_size_n",
            "passed": power_by_n[0] < power_by_n[1] < power_by_n[2] < power_by_n[3],
            "detail": (
                f"Power across N=[200,600,1500,3500] at MDE=2.0%: "
                f"{power_by_n[0]:.1f}% < {power_by_n[1]:.1f}% < {power_by_n[2]:.1f}% < {power_by_n[3]:.1f}%"
            ),
        },
        {
            "id": "INV-03",
            "name": "statistical_power_strictly_monotonic_in_mde",
            "passed": power_by_mde[0] < power_by_mde[1] < power_by_mde[2] < power_by_mde[3],
            "detail": (
                f"Power across MDE=[0.8,1.5,2.5,4.0]% at N=1000: "
                f"{power_by_mde[0]:.1f}% < {power_by_mde[1]:.1f}% < {power_by_mde[2]:.1f}% < {power_by_mde[3]:.1f}%"
            ),
        },
        {
            "id": "INV-04",
            "name": "calibrated_panel_and_verifiers_reduce_judge_bias_vs_single_judge",
            "passed": (
                rubric_verb["calibration"]["judge_bias_distortion_pp"]
                < panel_verb["calibration"]["judge_bias_distortion_pp"]
                < single_verb["calibration"]["judge_bias_distortion_pp"]
                and rubric_self["calibration"]["judge_bias_distortion_pp"]
                < panel_self["calibration"]["judge_bias_distortion_pp"]
                < single_self["calibration"]["judge_bias_distortion_pp"]
                and single_verb["verdict"]["code"] == "BIASED"
                and single_self["verdict"]["code"] == "BIASED"
            ),
            "detail": (
                f"Verbosity bias distortion: Rubric={rubric_verb['calibration']['judge_bias_distortion_pp']:.2f}pp < "
                f"Panel={panel_verb['calibration']['judge_bias_distortion_pp']:.2f}pp < "
                f"Single={single_verb['calibration']['judge_bias_distortion_pp']:.2f}pp"
            ),
        },
        {
            "id": "INV-05",
            "name": "higher_human_gold_anchor_improves_kappa_and_cuts_bias",
            "passed": (
                kappas_by_anchor[0] < kappas_by_anchor[1] < kappas_by_anchor[2] < kappas_by_anchor[3]
                and bias_by_anchor[0] > bias_by_anchor[1] > bias_by_anchor[2] > bias_by_anchor[3]
            ),
            "detail": (
                f"Kappa across gold anchor [0,5,15,25]%: "
                f"{kappas_by_anchor[0]:.3f} < {kappas_by_anchor[1]:.3f} < {kappas_by_anchor[2]:.3f} < {kappas_by_anchor[3]:.3f}; "
                f"bias {bias_by_anchor[0]:.2f}pp -> {bias_by_anchor[3]:.2f}pp"
            ),
        },
        {
            "id": "INV-06",
            "name": "sprt_shadow_ab_faster_and_safer_than_manual_vibe_check",
            "passed": (
                sprt_drift["operations"]["time_to_verdict_hours"]
                < vibe_drift["operations"]["time_to_verdict_hours"]
                and sprt_drift["risk"]["regression_escape_rate_pct"]
                < vibe_drift["risk"]["regression_escape_rate_pct"]
                and sprt_drift["operations"]["eval_cost_usd"]
                < vibe_drift["operations"]["eval_cost_usd"]
            ),
            "detail": (
                f"Silent drift (N=1500): SPRT {sprt_drift['operations']['time_to_verdict_hours']:.1f}h / "
                f"{sprt_drift['risk']['regression_escape_rate_pct']:.2f}% escape vs Manual "
                f"{vibe_drift['operations']['time_to_verdict_hours']:.1f}h / "
                f"{vibe_drift['risk']['regression_escape_rate_pct']:.2f}% escape"
            ),
        },
        {
            "id": "INV-07",
            "name": "stricter_alpha_reduces_power_requiring_larger_n",
            "passed": power_by_alpha[0] > power_by_alpha[1] > power_by_alpha[2],
            "detail": (
                f"Power across alpha=[0.10,0.05,0.01] at N=1000 MDE=2.0%: "
                f"{power_by_alpha[0]:.1f}% > {power_by_alpha[1]:.1f}% > {power_by_alpha[2]:.1f}%"
            ),
        },
        {
            "id": "INV-08",
            "name": "release_gate_verdicts_separate_ship_ready_underpowered_and_biased",
            "passed": (
                gate_ship["verdict"]["code"] == "SHIP_READY"
                and gate_ship["verdict"]["pass_all"] is True
                and gate_under["verdict"]["code"] == "UNDERPOWERED"
                and gate_under["verdict"]["pass_all"] is False
                and gate_biased["verdict"]["code"] == "BIASED"
                and gate_biased["verdict"]["pass_all"] is False
            ),
            "detail": (
                f"Gate emits SHIP_READY (power={gate_ship['power_stats']['statistical_power_pct']:.1f}%), "
                f"UNDERPOWERED (N=250 power={gate_under['power_stats']['statistical_power_pct']:.1f}%), "
                f"and BIASED (distortion={gate_biased['calibration']['judge_bias_distortion_pp']:.2f}pp)"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "pipelines_total": len(PIPELINE_CATALOG),
        "surfaces_total": len(SURFACE_CATALOG),
        "bias_scenarios_total": len(BIAS_CATALOG),
        "presets_total": len(benchmarks),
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
    return run_eval_flywheel_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Continuous Eval Flywheel, LLM-as-Judge Calibration & Shadow-Traffic A/B Lab CLI"
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Run all benchmarks & 8 invariants and write signed receipt JSON",
    )
    parser.add_argument(
        "--verify",
        nargs="?",
        const=str(RECEIPT_PATH),
        default=None,
        help="Verify SHA-256 signature and invariants of receipt JSON (defaults to experiments/results/eval_flywheel_receipt.json)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the default simulation (or receipt when paired with --write) as JSON to stdout",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print pipelines, product surfaces, bias scenarios, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --write",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_eval_flywheel_catalog(), indent=2))
        return 0

    if args.verify is not None:
        receipt_file = Path(args.verify)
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
            print(json.dumps(data, indent=2))
        else:
            print(
                f"VERIFIED: {receipt_file} "
                f"(presets={data.get('presets_total')}, "
                f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
                f"signature={data['signature'][:16]}...)"
            )
        return 0

    if args.write:
        receipt = run_eval_flywheel_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        if args.json:
            print(json.dumps(receipt, indent=2))
        else:
            print(
                f"EVAL FLYWHEEL LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
                f"{receipt['presets_total']} presets verified -> {target} "
                f"(signature={receipt['signature'][:16]}...)"
            )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_eval_flywheel(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
