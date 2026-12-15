"""Synthetic Data, Deduplication & Distillation Collapse Lab (Python 3.10+ stdlib only).

Deterministically models:
- MinHash LSH / SimHash / Exact-Hash deduplication ratios and unique information density
- Toxicity & PII filtering yield, false-positive retention loss, and clean token yield
- Teacher -> Student distillation scaling laws (70B -> 8B/3B, 405B -> 8B)
- Multi-generation recursive synthetic model-collapse perplexity & tail-variance curves
  across Generations 1..8 (Real-only vs. Mixed vs. Pure-synthetic loops).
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "data_curation_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "synthetic-data-dedup-distillation-collapse-lab"

MAX_GENERATIONS: int = 8

CORPUS_CATALOG: dict[str, dict[str, Any]] = {
    "web_crawl_common": {
        "id": "web_crawl_common",
        "name": "Common Web Crawl",
        "description": "Broad web snapshots with heavy boilerplate repetition, moderate toxicity, and scattered PII.",
        "default_raw_tokens_t": 10.0,
        "exact_dup_rate": 0.24,
        "near_dup_rate": 0.34,
        "toxic_rate": 0.065,
        "pii_rate": 0.032,
        "base_quality": 0.58,
        "base_perplexity": 16.5,
    },
    "code_repositories": {
        "id": "code_repositories",
        "name": "Public Code Repositories",
        "description": "Source repositories with high fork/vendored duplication, low toxicity, and elevated secrets/email PII.",
        "default_raw_tokens_t": 4.0,
        "exact_dup_rate": 0.36,
        "near_dup_rate": 0.28,
        "toxic_rate": 0.012,
        "pii_rate": 0.048,
        "base_quality": 0.76,
        "base_perplexity": 9.8,
    },
    "scientific_papers": {
        "id": "scientific_papers",
        "name": "Scientific & Technical Papers",
        "description": "Peer-reviewed preprints and technical monographs with low duplication and high baseline density.",
        "default_raw_tokens_t": 1.8,
        "exact_dup_rate": 0.08,
        "near_dup_rate": 0.14,
        "toxic_rate": 0.005,
        "pii_rate": 0.015,
        "base_quality": 0.88,
        "base_perplexity": 11.4,
    },
    "enterprise_mixed": {
        "id": "enterprise_mixed",
        "name": "Enterprise Mixed (Web + Code + Docs)",
        "description": "Balanced enterprise pretraining mix combining web crawl, internal documentation, and code with elevated PII.",
        "default_raw_tokens_t": 6.0,
        "exact_dup_rate": 0.18,
        "near_dup_rate": 0.26,
        "toxic_rate": 0.035,
        "pii_rate": 0.055,
        "base_quality": 0.72,
        "base_perplexity": 13.2,
    },
}

DEDUP_METHOD_CATALOG: dict[str, dict[str, Any]] = {
    "exact_hash": {
        "id": "exact_hash",
        "name": "Exact SHA-256 Hash",
        "description": "Removes bit-identical documents and lines only; misses templated boilerplate and minor edits.",
        "exact_capture": 0.98,
        "near_dup_capture": 0.12,
        "false_positive_loss": 0.002,
        "compute_cost_per_t_usd": 180.0,
        "info_density_lift": 0.06,
    },
    "simhash_64": {
        "id": "simhash_64",
        "name": "SimHash 64-Bit (Hamming)",
        "description": "Locality-sensitive 64-bit fingerprint catching boilerplate pages and small edits at low memory cost.",
        "exact_capture": 0.99,
        "near_dup_capture": 0.68,
        "false_positive_loss": 0.015,
        "compute_cost_per_t_usd": 420.0,
        "info_density_lift": 0.16,
    },
    "minhash_lsh": {
        "id": "minhash_lsh",
        "name": "MinHash LSH (Jaccard)",
        "description": "Shingle-based MinHash with LSH banding removing fuzzy near-duplicates across Jaccard thresholds.",
        "exact_capture": 1.00,
        "near_dup_capture": 0.92,
        "false_positive_loss": 0.022,
        "compute_cost_per_t_usd": 780.0,
        "info_density_lift": 0.25,
    },
}

DISTILLATION_CATALOG: dict[str, dict[str, Any]] = {
    "teacher_70b_to_8b": {
        "id": "teacher_70b_to_8b",
        "name": "70B Teacher -> 8B Student",
        "description": "Standard production distillation pairing a 70B reasoning teacher with an 8B serving student.",
        "teacher_params_b": 70.0,
        "student_params_b": 8.0,
        "teacher_score": 84.5,
        "base_student_score": 64.0,
        "capacity_ceiling": 80.2,
        "teacher_gen_usd_per_b_tok": 145.0,
        "student_train_usd_per_b_tok": 28.0,
        "scaling_alpha": 0.32,
    },
    "teacher_70b_to_3b": {
        "id": "teacher_70b_to_3b",
        "name": "70B Teacher -> 3B Student",
        "description": "Compact distillation targeting edge/low-latency 3B models with a tighter parameter capacity ceiling.",
        "teacher_params_b": 70.0,
        "student_params_b": 3.0,
        "teacher_score": 84.5,
        "base_student_score": 52.5,
        "capacity_ceiling": 73.5,
        "teacher_gen_usd_per_b_tok": 145.0,
        "student_train_usd_per_b_tok": 12.0,
        "scaling_alpha": 0.28,
    },
    "teacher_405b_to_8b": {
        "id": "teacher_405b_to_8b",
        "name": "405B Teacher -> 8B Student",
        "description": "Frontier-teacher distillation trading higher synthetic generation cost for stronger student headroom.",
        "teacher_params_b": 405.0,
        "student_params_b": 8.0,
        "teacher_score": 89.2,
        "base_student_score": 64.0,
        "capacity_ceiling": 82.8,
        "teacher_gen_usd_per_b_tok": 520.0,
        "student_train_usd_per_b_tok": 28.0,
        "scaling_alpha": 0.35,
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "corpus": "web_crawl_common",
    "dedup_method": "minhash_lsh",
    "distillation_pair": "teacher_70b_to_8b",
    "raw_tokens_t": 10.0,
    "jaccard_threshold": 0.80,
    "toxicity_strictness": 0.65,
    "pii_strictness": 0.80,
    "synthetic_ratio_pct": 30.0,
    "distillation_temp": 1.6,
    "student_token_budget_b": 500.0,
    "generations": 8,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "generations": (2, MAX_GENERATIONS),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "raw_tokens_t": (0.5, 50.0),
    "jaccard_threshold": (0.50, 0.98),
    "toxicity_strictness": (0.0, 1.0),
    "pii_strictness": (0.0, 1.0),
    "synthetic_ratio_pct": (0.0, 100.0),
    "distillation_temp": (0.5, 3.0),
    "student_token_budget_b": (50.0, 4000.0),
}


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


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


def list_data_curation_catalog() -> dict[str, Any]:
    """Return deep copies of corpora, dedup methods, distillation pairs, and default config."""
    return {
        "corpora": copy.deepcopy(CORPUS_CATALOG),
        "dedup_methods": copy.deepcopy(DEDUP_METHOD_CATALOG),
        "distillation_pairs": copy.deepcopy(DISTILLATION_CATALOG),
        "max_generations": MAX_GENERATIONS,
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

    corpus_id = raw.get("corpus", DEFAULT_CONFIG["corpus"])
    if not isinstance(corpus_id, str) or corpus_id not in CORPUS_CATALOG:
        raise KeyError(
            f"Unknown corpus {corpus_id!r}. Valid corpora: {', '.join(CORPUS_CATALOG.keys())}"
        )
    corpus = CORPUS_CATALOG[corpus_id]

    dedup_id = raw.get("dedup_method", DEFAULT_CONFIG["dedup_method"])
    if not isinstance(dedup_id, str) or dedup_id not in DEDUP_METHOD_CATALOG:
        raise KeyError(
            f"Unknown dedup_method {dedup_id!r}. Valid methods: {', '.join(DEDUP_METHOD_CATALOG.keys())}"
        )

    pair_id = raw.get("distillation_pair", DEFAULT_CONFIG["distillation_pair"])
    if not isinstance(pair_id, str) or pair_id not in DISTILLATION_CATALOG:
        raise KeyError(
            f"Unknown distillation_pair {pair_id!r}. Valid pairs: {', '.join(DISTILLATION_CATALOG.keys())}"
        )

    base: dict[str, Any] = {
        "corpus": corpus_id,
        "dedup_method": dedup_id,
        "distillation_pair": pair_id,
        "raw_tokens_t": corpus["default_raw_tokens_t"],
        "jaccard_threshold": DEFAULT_CONFIG["jaccard_threshold"],
        "toxicity_strictness": DEFAULT_CONFIG["toxicity_strictness"],
        "pii_strictness": DEFAULT_CONFIG["pii_strictness"],
        "synthetic_ratio_pct": DEFAULT_CONFIG["synthetic_ratio_pct"],
        "distillation_temp": DEFAULT_CONFIG["distillation_temp"],
        "student_token_budget_b": DEFAULT_CONFIG["student_token_budget_b"],
        "generations": DEFAULT_CONFIG["generations"],
    }

    for key, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(key, base[key])
        base[key] = _validate_int(key, val, lo, hi)

    for key, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(key, base[key])
        base[key] = _validate_float(key, val, lo, hi)

    return base


def _loop_metrics(
    base_ppl_curated: float,
    syn_frac: float,
    pure_rate: float,
    step: int,
) -> tuple[float, float]:
    """Compute (perplexity, tail_variance_pct) at recursive generation step (0-indexed)."""
    if step == 0:
        return base_ppl_curated, 100.0
    eff_rate = (syn_frac ** 1.65) * pure_rate
    tail_var_pct = 100.0 * math.exp(-(0.003 + eff_rate * 1.15) * step)
    ppl = base_ppl_curated * math.exp(0.004 * step + eff_rate * 0.92 * (step ** 1.18))
    return ppl, tail_var_pct


def simulate_data_curation(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic deduplication, toxicity/PII filtering, distillation, and collapse simulation."""
    cfg = _normalize_config(config)
    corpus = CORPUS_CATALOG[cfg["corpus"]]
    method = DEDUP_METHOD_CATALOG[cfg["dedup_method"]]
    pair = DISTILLATION_CATALOG[cfg["distillation_pair"]]

    raw_tokens_t = float(cfg["raw_tokens_t"])
    jaccard_threshold = float(cfg["jaccard_threshold"])
    tox_strict = float(cfg["toxicity_strictness"])
    pii_strict = float(cfg["pii_strictness"])
    syn_ratio_pct = float(cfg["synthetic_ratio_pct"])
    syn_frac = syn_ratio_pct / 100.0
    real_frac = 1.0 - syn_frac
    temp = float(cfg["distillation_temp"])
    budget_b = float(cfg["student_token_budget_b"])
    generations = int(cfg["generations"])

    # 1. Deduplication stage (Exact + MinHash/SimHash near-duplicate removal)
    aggressiveness = _clamp((1.0 - jaccard_threshold) / 0.50, 0.04, 1.0)
    exact_removed_frac = corpus["exact_dup_rate"] * method["exact_capture"]
    near_capture = method["near_dup_capture"] * (0.45 + 0.55 * aggressiveness)
    near_removed_frac = (1.0 - exact_removed_frac) * corpus["near_dup_rate"] * near_capture
    dedup_fp_loss = (
        (1.0 - exact_removed_frac - near_removed_frac)
        * method["false_positive_loss"]
        * (aggressiveness ** 1.4)
    )
    after_dedup_frac = _clamp(
        1.0 - exact_removed_frac - near_removed_frac - dedup_fp_loss,
        0.15,
        0.98,
    )
    after_dedup_tokens_t = raw_tokens_t * after_dedup_frac
    dedup_removal_pct = (1.0 - after_dedup_frac) * 100.0
    unique_info_density = _clamp(
        corpus["base_quality"] * 100.0
        + (exact_removed_frac + near_removed_frac) * 32.0
        + method["info_density_lift"] * 22.0
        - dedup_fp_loss * 65.0,
        20.0,
        99.0,
    )

    # 2. Toxicity & PII filtering stage
    tox_recall = 1.0 - math.exp(-3.4 * tox_strict)
    tox_removed_frac = corpus["toxic_rate"] * tox_recall
    tox_fp_loss = 0.065 * (tox_strict ** 2.2)
    residual_toxicity_pct = corpus["toxic_rate"] * (1.0 - tox_recall) * 100.0

    pii_recall = 1.0 - math.exp(-3.8 * pii_strict)
    pii_removed_frac = corpus["pii_rate"] * pii_recall
    pii_fp_loss = 0.035 * (pii_strict ** 2.0)
    residual_pii_pct = corpus["pii_rate"] * (1.0 - pii_recall) * 100.0

    filter_retention_frac = _clamp(
        1.0 - tox_removed_frac - tox_fp_loss - pii_removed_frac - pii_fp_loss,
        0.35,
        1.0,
    )
    clean_real_tokens_t = after_dedup_tokens_t * filter_retention_frac
    overall_clean_yield_pct = (clean_real_tokens_t / raw_tokens_t) * 100.0
    false_positive_loss_pct = (
        dedup_fp_loss + after_dedup_frac * (tox_fp_loss + pii_fp_loss)
    ) * 100.0

    # 3. Teacher -> Student Distillation Scaling Laws
    real_budget_b = budget_b * real_frac
    synth_budget_b = budget_b * syn_frac
    curated_mix_tokens_t = clean_real_tokens_t + (synth_budget_b / 1000.0)

    temp_quality = math.exp(-0.5 * ((temp - 1.6) / 0.95) ** 2)
    clean_quality = _clamp(
        (unique_info_density / 100.0) * (1.0 - (residual_toxicity_pct / 100.0) * 0.6),
        0.35,
        1.0,
    )
    distill_boost = (1.0 - math.exp(-3.2 * syn_frac)) * temp_quality
    diversity_penalty = (max(0.0, syn_frac - 0.50) ** 1.8) * 14.0

    budget_scale = 1.0 - math.exp(-pair["scaling_alpha"] * (budget_b / 100.0))
    budget_scale_ref = 1.0 - math.exp(-pair["scaling_alpha"] * 5.0)
    budget_scale_norm = _clamp(budget_scale / budget_scale_ref, 0.45, 1.18)

    headroom = pair["capacity_ceiling"] - pair["base_student_score"]
    raw_gain = (
        headroom * (0.42 * clean_quality + 0.58 * distill_boost) * budget_scale_norm
        - diversity_penalty
    )
    student_score = _clamp(
        pair["base_student_score"] + raw_gain,
        35.0,
        pair["capacity_ceiling"],
    )
    teacher_retention_pct = (student_score / pair["teacher_score"]) * 100.0
    student_loss = _clamp(
        1.35 + 2.4 * (((100.0 - student_score) / 65.0) ** 1.35),
        1.10,
        4.50,
    )

    dedup_cost_usd = raw_tokens_t * method["compute_cost_per_t_usd"]
    filter_cost_usd = after_dedup_tokens_t * (120.0 + 180.0 * (tox_strict + pii_strict) / 2.0)
    teacher_synth_cost_usd = synth_budget_b * pair["teacher_gen_usd_per_b_tok"]
    student_train_cost_usd = budget_b * pair["student_train_usd_per_b_tok"]
    total_pipeline_cost_usd = (
        dedup_cost_usd + filter_cost_usd + teacher_synth_cost_usd + student_train_cost_usd
    )

    # 4. Multi-generation recursive synthetic model-collapse perplexity curves
    quality_lift = (unique_info_density - corpus["base_quality"] * 100.0) / 45.0
    base_ppl_curated = corpus["base_perplexity"] * _clamp(1.0 - 0.08 * quality_lift, 0.86, 1.05)
    pure_rate = (0.28 + 0.14 * (1.0 - temp_quality)) * (1.0 - 0.18 * (unique_info_density / 100.0))

    collapse_curve: list[dict[str, Any]] = []
    for gen in range(1, generations + 1):
        step = gen - 1
        real_ppl, real_var = _loop_metrics(base_ppl_curated, 0.0, pure_rate, step)
        mixed_ppl, mixed_var = _loop_metrics(base_ppl_curated, syn_frac, pure_rate, step)
        pure_ppl, pure_var = _loop_metrics(base_ppl_curated, 1.0, pure_rate, step)
        collapse_curve.append(
            {
                "generation": gen,
                "real_only_ppl": _round2(real_ppl),
                "mixed_ppl": _round2(mixed_ppl),
                "pure_synthetic_ppl": _round2(pure_ppl),
                "real_only_tail_var_pct": _round2(real_var),
                "mixed_tail_var_pct": _round2(mixed_var),
                "pure_synthetic_tail_var_pct": _round2(pure_var),
            }
        )

    final_gen = collapse_curve[-1]
    gen1_ppl = collapse_curve[0]["real_only_ppl"]
    mixed_collapse_ratio = final_gen["mixed_ppl"] / max(0.01, gen1_ppl)
    pure_collapse_ratio = final_gen["pure_synthetic_ppl"] / max(0.01, gen1_ppl)

    if mixed_collapse_ratio <= 1.45 and residual_toxicity_pct <= 1.2 and residual_pii_pct <= 1.0:
        collapse_verdict = "STABLE_CURATED_MIX"
        verdict_label = "Stable Curated Mix"
    elif mixed_collapse_ratio <= 2.2:
        collapse_verdict = "MODERATE_TAIL_DRIFT"
        verdict_label = "Moderate Tail Drift"
    else:
        collapse_verdict = "MODEL_COLLAPSE_RISK"
        verdict_label = "Model Collapse Risk"

    funnel_stages: list[dict[str, Any]] = [
        {
            "id": "raw_corpus",
            "label": "Raw Corpus",
            "tokens_t": _round4(raw_tokens_t),
            "pct_of_raw": 100.0,
            "note": f"{corpus['name']} ingest",
        },
        {
            "id": "after_dedup",
            "label": "After Dedup",
            "tokens_t": _round4(after_dedup_tokens_t),
            "pct_of_raw": _round2(after_dedup_frac * 100.0),
            "note": f"{method['name']} (J={jaccard_threshold:.2f})",
        },
        {
            "id": "after_filters",
            "label": "Toxicity & PII Clean",
            "tokens_t": _round4(clean_real_tokens_t),
            "pct_of_raw": _round2(overall_clean_yield_pct),
            "note": f"Tox {residual_toxicity_pct:.2f}% / PII {residual_pii_pct:.2f}% residual",
        },
        {
            "id": "curated_mix",
            "label": "Curated Mix (+Synth)",
            "tokens_t": _round4(curated_mix_tokens_t),
            "pct_of_raw": _round2((curated_mix_tokens_t / raw_tokens_t) * 100.0),
            "note": f"{syn_ratio_pct:.0f}% synthetic teacher blend",
        },
        {
            "id": "student_budget",
            "label": "Student Token Budget",
            "tokens_t": _round4(budget_b / 1000.0),
            "pct_of_raw": _round2(((budget_b / 1000.0) / raw_tokens_t) * 100.0),
            "note": f"{pair['name']} ({student_score:.1f} score)",
        },
    ]

    return {
        "config": cfg,
        "corpus": {
            "id": corpus["id"],
            "name": corpus["name"],
            "description": corpus["description"],
        },
        "dedup_method": {
            "id": method["id"],
            "name": method["name"],
            "description": method["description"],
        },
        "distillation_pair": {
            "id": pair["id"],
            "name": pair["name"],
            "teacher_params_b": pair["teacher_params_b"],
            "student_params_b": pair["student_params_b"],
            "teacher_score": pair["teacher_score"],
        },
        "dedup": {
            "raw_tokens_t": _round4(raw_tokens_t),
            "after_dedup_tokens_t": _round4(after_dedup_tokens_t),
            "exact_removed_pct": _round2(exact_removed_frac * 100.0),
            "near_dup_removed_pct": _round2(near_removed_frac * 100.0),
            "total_dedup_removal_pct": _round2(dedup_removal_pct),
            "unique_info_density": _round2(unique_info_density),
        },
        "filtering": {
            "clean_real_tokens_t": _round4(clean_real_tokens_t),
            "overall_clean_yield_pct": _round2(overall_clean_yield_pct),
            "false_positive_loss_pct": _round2(false_positive_loss_pct),
            "residual_toxicity_pct": _round2(residual_toxicity_pct),
            "residual_pii_pct": _round2(residual_pii_pct),
        },
        "distillation": {
            "real_budget_b": _round2(real_budget_b),
            "synth_budget_b": _round2(synth_budget_b),
            "temp_quality_factor": _round4(temp_quality),
            "student_score": _round2(student_score),
            "teacher_retention_pct": _round2(teacher_retention_pct),
            "student_loss": _round4(student_loss),
            "dedup_cost_usd": _round2(dedup_cost_usd),
            "filter_cost_usd": _round2(filter_cost_usd),
            "teacher_synth_cost_usd": _round2(teacher_synth_cost_usd),
            "student_train_cost_usd": _round2(student_train_cost_usd),
            "total_pipeline_cost_usd": _round2(total_pipeline_cost_usd),
        },
        "collapse_summary": {
            "generations": generations,
            "gen1_base_ppl": _round2(gen1_ppl),
            "final_real_only_ppl": final_gen["real_only_ppl"],
            "final_mixed_ppl": final_gen["mixed_ppl"],
            "final_pure_synthetic_ppl": final_gen["pure_synthetic_ppl"],
            "final_real_tail_var_pct": final_gen["real_only_tail_var_pct"],
            "final_mixed_tail_var_pct": final_gen["mixed_tail_var_pct"],
            "final_pure_tail_var_pct": final_gen["pure_synthetic_tail_var_pct"],
            "mixed_collapse_ratio": _round2(mixed_collapse_ratio),
            "pure_collapse_ratio": _round2(pure_collapse_ratio),
            "verdict": collapse_verdict,
            "verdict_label": verdict_label,
        },
        "collapse_curve": collapse_curve,
        "funnel_stages": funnel_stages,
        "mode": "live_python_simulator",
    }


def sign_receipt(body: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of body with canonical timestamp-free SHA-256 receipt_sha256."""
    clean = {k: v for k, v in body.items() if k != "receipt_sha256"}
    digest = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return {**clean, "receipt_sha256": digest}


def verify_receipt(receipt: dict[str, Any]) -> bool:
    """Verify canonical SHA-256 signature on a receipt dict."""
    if not isinstance(receipt, dict):
        return False
    expected = receipt.get("receipt_sha256")
    if not isinstance(expected, str) or len(expected) != 64:
        return False
    clean = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    actual = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return actual == expected


def verify_data_curation_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run all 8 deterministic data-curation & collapse invariants and emit a signed receipt."""
    default_sim = simulate_data_curation(DEFAULT_CONFIG)

    # INV-01: MinHash LSH removes strictly more duplicates and yields higher info density than Exact Hash
    exact_sim = simulate_data_curation({"corpus": "web_crawl_common", "dedup_method": "exact_hash"})
    minhash_sim = simulate_data_curation({"corpus": "web_crawl_common", "dedup_method": "minhash_lsh"})
    inv01_pass = (
        minhash_sim["dedup"]["total_dedup_removal_pct"]
        > exact_sim["dedup"]["total_dedup_removal_pct"]
        and minhash_sim["dedup"]["unique_info_density"]
        > exact_sim["dedup"]["unique_info_density"]
    )

    # INV-02: Lower Jaccard threshold increases dedup removal aggressiveness
    loose_j = simulate_data_curation({"corpus": "web_crawl_common", "jaccard_threshold": 0.95})
    tight_j = simulate_data_curation({"corpus": "web_crawl_common", "jaccard_threshold": 0.60})
    inv02_pass = (
        tight_j["dedup"]["total_dedup_removal_pct"] > loose_j["dedup"]["total_dedup_removal_pct"]
        and tight_j["dedup"]["after_dedup_tokens_t"] < loose_j["dedup"]["after_dedup_tokens_t"]
    )

    # INV-03: Stricter toxicity & PII filtering lowers residuals and lowers clean yield
    lax_f = simulate_data_curation({"toxicity_strictness": 0.10, "pii_strictness": 0.10})
    strict_f = simulate_data_curation({"toxicity_strictness": 0.95, "pii_strictness": 0.95})
    inv03_pass = (
        strict_f["filtering"]["residual_toxicity_pct"] < lax_f["filtering"]["residual_toxicity_pct"]
        and strict_f["filtering"]["residual_pii_pct"] < lax_f["filtering"]["residual_pii_pct"]
        and strict_f["filtering"]["overall_clean_yield_pct"]
        < lax_f["filtering"]["overall_clean_yield_pct"]
    )

    # INV-04: 70B->8B distillation outperforms 70B->3B student on score & loss, while 3B costs less to train
    s8b = simulate_data_curation({"distillation_pair": "teacher_70b_to_8b"})
    s3b = simulate_data_curation({"distillation_pair": "teacher_70b_to_3b"})
    inv04_pass = (
        s8b["distillation"]["student_score"] > s3b["distillation"]["student_score"]
        and s8b["distillation"]["student_loss"] < s3b["distillation"]["student_loss"]
        and s3b["distillation"]["student_train_cost_usd"]
        < s8b["distillation"]["student_train_cost_usd"]
    )

    # INV-05: Larger student token budget improves distillation score and lowers loss
    small_b = simulate_data_curation({"student_token_budget_b": 100.0})
    large_b = simulate_data_curation({"student_token_budget_b": 2000.0})
    inv05_pass = (
        large_b["distillation"]["student_score"] > small_b["distillation"]["student_score"]
        and large_b["distillation"]["student_loss"] < small_b["distillation"]["student_loss"]
    )

    # INV-06: Pure-synthetic recursion triggers exponential model collapse (>4x Gen-1 ppl, <25% tail variance)
    cs = default_sim["collapse_summary"]
    inv06_pass = (
        cs["pure_collapse_ratio"] > 4.0
        and cs["final_pure_synthetic_ppl"] > cs["final_mixed_ppl"]
        and cs["final_pure_tail_var_pct"] < 25.0
    )

    # INV-07: Real-only anchor prevents collapse (<10% drift, >90% tail var) and Mixed sits strictly between
    inv07_pass = (
        (cs["final_real_only_ppl"] / cs["gen1_base_ppl"]) < 1.10
        and cs["final_real_tail_var_pct"] > 90.0
        and cs["final_real_only_ppl"] < cs["final_mixed_ppl"] < cs["final_pure_synthetic_ppl"]
    )

    # INV-08: Curation funnel conservation across all corpora + bit-identical determinism
    funnel_ok = True
    corpus_benchmarks: list[dict[str, Any]] = []
    for cid in CORPUS_CATALOG:
        sim_c = simulate_data_curation({"corpus": cid})
        raw_t = sim_c["dedup"]["raw_tokens_t"]
        dedup_t = sim_c["dedup"]["after_dedup_tokens_t"]
        clean_t = sim_c["filtering"]["clean_real_tokens_t"]
        if not (raw_t >= dedup_t >= clean_t > 0.0):
            funnel_ok = False
        corpus_benchmarks.append(
            {
                "corpus": cid,
                "name": sim_c["corpus"]["name"],
                "raw_tokens_t": raw_t,
                "after_dedup_tokens_t": dedup_t,
                "clean_real_tokens_t": clean_t,
                "overall_clean_yield_pct": sim_c["filtering"]["overall_clean_yield_pct"],
                "unique_info_density": sim_c["dedup"]["unique_info_density"],
                "student_score": sim_c["distillation"]["student_score"],
                "final_mixed_ppl": sim_c["collapse_summary"]["final_mixed_ppl"],
                "final_pure_synthetic_ppl": sim_c["collapse_summary"]["final_pure_synthetic_ppl"],
                "verdict_label": sim_c["collapse_summary"]["verdict_label"],
            }
        )
    det_check = simulate_data_curation(DEFAULT_CONFIG) == default_sim
    inv08_pass = funnel_ok and det_check

    invariants: list[dict[str, Any]] = [
        {
            "id": "INV-01",
            "name": "minhash_removes_more_duplicates_than_exact_hash",
            "passed": bool(inv01_pass),
            "detail": (
                f"MinHash removal {minhash_sim['dedup']['total_dedup_removal_pct']:.1f}% "
                f"(density {minhash_sim['dedup']['unique_info_density']:.1f}) vs. "
                f"Exact Hash {exact_sim['dedup']['total_dedup_removal_pct']:.1f}% "
                f"(density {exact_sim['dedup']['unique_info_density']:.1f})"
            ),
        },
        {
            "id": "INV-02",
            "name": "lower_jaccard_threshold_increases_dedup_aggressiveness",
            "passed": bool(inv02_pass),
            "detail": (
                f"J=0.60 removes {tight_j['dedup']['total_dedup_removal_pct']:.1f}% "
                f"({tight_j['dedup']['after_dedup_tokens_t']:.2f}T kept) vs. "
                f"J=0.95 {loose_j['dedup']['total_dedup_removal_pct']:.1f}% "
                f"({loose_j['dedup']['after_dedup_tokens_t']:.2f}T kept)"
            ),
        },
        {
            "id": "INV-03",
            "name": "stricter_toxicity_and_pii_filters_reduce_residuals_and_yield",
            "passed": bool(inv03_pass),
            "detail": (
                f"Strict 0.95 -> tox {strict_f['filtering']['residual_toxicity_pct']:.2f}%, "
                f"PII {strict_f['filtering']['residual_pii_pct']:.2f}%, "
                f"yield {strict_f['filtering']['overall_clean_yield_pct']:.1f}% vs. "
                f"Lax 0.10 -> tox {lax_f['filtering']['residual_toxicity_pct']:.2f}%, "
                f"yield {lax_f['filtering']['overall_clean_yield_pct']:.1f}%"
            ),
        },
        {
            "id": "INV-04",
            "name": "distillation_70b_to_8b_outperforms_70b_to_3b_student",
            "passed": bool(inv04_pass),
            "detail": (
                f"70B->8B score {s8b['distillation']['student_score']:.1f} "
                f"(loss {s8b['distillation']['student_loss']:.3f}) vs. "
                f"70B->3B score {s3b['distillation']['student_score']:.1f} "
                f"(loss {s3b['distillation']['student_loss']:.3f})"
            ),
        },
        {
            "id": "INV-05",
            "name": "larger_student_token_budget_improves_distillation_score",
            "passed": bool(inv05_pass),
            "detail": (
                f"2000B budget score {large_b['distillation']['student_score']:.1f} "
                f"(loss {large_b['distillation']['student_loss']:.3f}) vs. "
                f"100B budget {small_b['distillation']['student_score']:.1f} "
                f"(loss {small_b['distillation']['student_loss']:.3f})"
            ),
        },
        {
            "id": "INV-06",
            "name": "pure_synthetic_recursion_triggers_exponential_model_collapse",
            "passed": bool(inv06_pass),
            "detail": (
                f"Gen-8 pure-synthetic PPL {cs['final_pure_synthetic_ppl']:.1f} "
                f"({cs['pure_collapse_ratio']:.2f}x Gen-1), "
                f"tail variance {cs['final_pure_tail_var_pct']:.1f}%"
            ),
        },
        {
            "id": "INV-07",
            "name": "real_anchor_prevents_collapse_and_bounds_mixed_drift",
            "passed": bool(inv07_pass),
            "detail": (
                f"Gen-8 Real {cs['final_real_only_ppl']:.2f} "
                f"(tail {cs['final_real_tail_var_pct']:.1f}%) < "
                f"Mixed {cs['final_mixed_ppl']:.2f} < "
                f"Pure {cs['final_pure_synthetic_ppl']:.2f}"
            ),
        },
        {
            "id": "INV-08",
            "name": "curation_funnel_conservation_and_determinism",
            "passed": bool(inv08_pass),
            "detail": (
                f"All {len(CORPUS_CATALOG)} corpora obey raw >= dedup >= clean > 0 "
                f"and deterministic replay is exact"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "corpora_total": len(CORPUS_CATALOG),
        "dedup_methods_total": len(DEDUP_METHOD_CATALOG),
        "distillation_pairs_total": len(DISTILLATION_CATALOG),
        "max_generations": MAX_GENERATIONS,
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": passed_count == len(invariants),
        "default_simulation": default_sim,
        "corpus_benchmarks": corpus_benchmarks,
        "invariants": invariants,
    }
    signed = sign_receipt(body)

    if write_receipt:
        target = out_path if out_path is not None else RECEIPT_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(signed, indent=2) + "\n", encoding="utf-8")

    return signed


def load_or_run_receipt(path: Path | None = None) -> dict[str, Any]:
    """Load and cryptographically verify an existing receipt, or run the suite in memory."""
    target = path if path is not None else RECEIPT_PATH
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and verify_receipt(loaded) and loaded.get("all_verified") is True:
                return loaded
        except (OSError, ValueError):
            pass
    return verify_data_curation_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Synthetic Data, Deduplication & Distillation Collapse Lab CLI"
    )
    parser.add_argument("--list", action="store_true", help="Print catalog JSON and exit.")
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Run all 8 curation & collapse invariants and write signed receipt.",
    )
    parser.add_argument(
        "--verify-receipt",
        type=Path,
        default=None,
        help="Verify the SHA-256 signature and status of a receipt JSON file.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional output path when running --verify-all.",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_data_curation_catalog(), indent=2))
        return 0

    if args.verify_receipt is not None:
        receipt_path: Path = args.verify_receipt
        if not receipt_path.exists():
            print(f"ERROR: receipt not found: {receipt_path}", file=sys.stderr)
            return 1
        try:
            data = json.loads(receipt_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"ERROR: invalid JSON in {receipt_path}: {exc}", file=sys.stderr)
            return 1
        if not isinstance(data, dict) or not verify_receipt(data):
            print(f"ERROR: SHA-256 signature mismatch in {receipt_path}", file=sys.stderr)
            return 1
        if data.get("all_verified") is not True:
            print(f"ERROR: receipt all_verified is not true in {receipt_path}", file=sys.stderr)
            return 1
        print(
            f"VERIFIED: {receipt_path} "
            f"({data.get('invariants_passed')}/{data.get('invariants_total')} invariants, "
            f"sha256={data['receipt_sha256'][:16]}...)"
        )
        return 0

    if args.verify_all:
        receipt = verify_data_curation_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        print(
            f"DATA CURATION LAB VERIFIED: {receipt['invariants_passed']}/{receipt['invariants_total']} "
            f"invariants | sha256={receipt['receipt_sha256'][:16]}... | wrote {target}"
        )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_data_curation(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
