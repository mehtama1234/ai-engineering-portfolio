"""Test-Time Compute Scaling, Verification Trees & Reasoning Budget Lab.

Python 3.10+ standard library only (zero external dependencies).
Deterministically models 5 inference-time compute strategies
(greedy_single_pass, best_of_n_orm, majority_vote_sc, prm_beam_tree_search,
adaptive_budget_forcing_r1) across 4 reasoning benchmarks
(math_olympiad_aime, swe_repo_patch, formal_proof_lean, arc_grid_synthesis)
and 4 verifier tiers (no_verifier, weak_orm_7b, calibrated_prm_32b,
executable_unit_test_oracle).

Computes deterministic scaling and unit-economics metrics:
  - Scaled solve accuracy (%) and accuracy gain over greedy baseline (pp)
  - Verifier reward-hacking saturation gap (pp)
  - Total reasoning tokens spent (prompt + thinking + verifier overhead)
  - Wall-clock latency (sec) under batched parallel decoding
  - Cost per solved problem ($)
  - Iso-FLOP small-model+search vs. 10x-larger 1-shot winner flag
  - Operational verdict (PASS / WARN / FAIL)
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "testtime_scaling_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "testtime-compute-verification-lab"

DECODE_TOK_PER_SEC = 85.0
PREFILL_TOK_PER_SEC = 4000.0
BATCH_PARALLELISM = 8.0

STRATEGY_ORDER: tuple[str, ...] = (
    "greedy_single_pass",
    "best_of_n_orm",
    "majority_vote_sc",
    "prm_beam_tree_search",
    "adaptive_budget_forcing_r1",
)

STRATEGY_CATALOG: dict[str, dict[str, Any]] = {
    "greedy_single_pass": {
        "id": "greedy_single_pass",
        "name": "Greedy Single Pass (1-Shot Baseline)",
        "short_label": "Greedy 1-Shot",
        "uses_samples": False,
        "uses_verifier": False,
        "uses_majority_vote": False,
        "uses_tree_pruning": False,
        "uses_budget_forcing": False,
        "budget_sensitivity": 0.06,
        "thinking_budget_mult": 0.15,
        "description": "Single deterministic decode at temperature 0. Serves as the unscaled baseline with zero parallel sampling or external verification.",
    },
    "best_of_n_orm": {
        "id": "best_of_n_orm",
        "name": "Best-of-N + Outcome Reward Model",
        "short_label": "Best-of-N",
        "uses_samples": True,
        "uses_verifier": True,
        "uses_majority_vote": False,
        "uses_tree_pruning": False,
        "uses_budget_forcing": False,
        "budget_sensitivity": 0.14,
        "thinking_budget_mult": 0.60,
        "description": "Generates N independent reasoning trajectories and selects the top-scoring final answer using the configured verifier tier.",
    },
    "majority_vote_sc": {
        "id": "majority_vote_sc",
        "name": "Self-Consistency Majority Vote",
        "short_label": "Majority Vote",
        "uses_samples": True,
        "uses_verifier": False,
        "uses_majority_vote": True,
        "uses_tree_pruning": False,
        "uses_budget_forcing": False,
        "budget_sensitivity": 0.15,
        "thinking_budget_mult": 0.60,
        "description": "Samples N diverse reasoning chains and aggregates final answers via unweighted or verifier-weighted majority consensus.",
    },
    "prm_beam_tree_search": {
        "id": "prm_beam_tree_search",
        "name": "PRM Beam & Verification Tree Search",
        "short_label": "PRM Tree Search",
        "uses_samples": True,
        "uses_verifier": True,
        "uses_majority_vote": False,
        "uses_tree_pruning": True,
        "uses_budget_forcing": False,
        "budget_sensitivity": 0.22,
        "thinking_budget_mult": 0.52,
        "description": "Scores intermediate reasoning steps with a Process Reward Model or oracle to prune dead branches early and expand promising subtrees.",
    },
    "adaptive_budget_forcing_r1": {
        "id": "adaptive_budget_forcing_r1",
        "name": "Adaptive Budget Forcing (R1 / s1 Style)",
        "short_label": "Budget Force R1",
        "uses_samples": True,
        "uses_verifier": True,
        "uses_majority_vote": False,
        "uses_tree_pruning": False,
        "uses_budget_forcing": True,
        "budget_sensitivity": 0.42,
        "thinking_budget_mult": 0.95,
        "description": "Extends sequential thinking chains with self-verification wait loops and adaptive early-stopping across parallel rollouts.",
    },
}

BENCHMARK_ORDER: tuple[str, ...] = (
    "math_olympiad_aime",
    "swe_repo_patch",
    "formal_proof_lean",
    "arc_grid_synthesis",
)

BENCHMARK_CATALOG: dict[str, dict[str, Any]] = {
    "math_olympiad_aime": {
        "id": "math_olympiad_aime",
        "name": "Math Olympiad (AIME / FrontierMath)",
        "short_label": "Math AIME",
        "difficulty_factor": 1.00,
        "prompt_tokens": 450,
        "base_output_tokens": 900,
        "step_branching_gain": 1.15,
        "consensus_coherence": 0.92,
        "large_10x_1shot_gain_pp": 18.0,
        "description": "Competition-level integer-answer math problems where scalar consensus is sharp and step-level PRMs catch algebra slips early.",
    },
    "swe_repo_patch": {
        "id": "swe_repo_patch",
        "name": "SWE-bench Verified Repo Patch",
        "short_label": "SWE Patch",
        "difficulty_factor": 0.92,
        "prompt_tokens": 6500,
        "base_output_tokens": 1400,
        "step_branching_gain": 1.10,
        "consensus_coherence": 0.55,
        "large_10x_1shot_gain_pp": 16.0,
        "description": "Multi-file GitHub issue resolution where executable unit tests act as an exact oracle while string majority voting fragments across valid patches.",
    },
    "formal_proof_lean": {
        "id": "formal_proof_lean",
        "name": "Formal Theorem Proving (Lean 4)",
        "short_label": "Lean 4 Proof",
        "difficulty_factor": 0.85,
        "prompt_tokens": 1800,
        "base_output_tokens": 1100,
        "step_branching_gain": 1.18,
        "consensus_coherence": 0.65,
        "large_10x_1shot_gain_pp": 14.0,
        "description": "Tactic-by-tactic formal proofs where tree search paired with the Lean kernel verifier eliminates false positives completely.",
    },
    "arc_grid_synthesis": {
        "id": "arc_grid_synthesis",
        "name": "ARC-AGI Program & Grid Synthesis",
        "short_label": "ARC Grid",
        "difficulty_factor": 0.88,
        "prompt_tokens": 2200,
        "base_output_tokens": 800,
        "step_branching_gain": 1.08,
        "consensus_coherence": 0.80,
        "large_10x_1shot_gain_pp": 17.0,
        "description": "Abstract visual grid-transformation synthesis where candidate Python transforms can be tested directly against demonstration pairs.",
    },
}

VERIFIER_ORDER: tuple[str, ...] = (
    "no_verifier",
    "weak_orm_7b",
    "calibrated_prm_32b",
    "executable_unit_test_oracle",
)

VERIFIER_CATALOG: dict[str, dict[str, Any]] = {
    "no_verifier": {
        "id": "no_verifier",
        "name": "No Verifier (Unranked / Self-Only)",
        "short_label": "No Verifier",
        "selection_precision": 0.0,
        "reward_hack_rate": 0.0,
        "verifier_cost_overhead": 0.0,
        "verifier_latency_ms_per_sample": 0.0,
        "step_level": False,
        "description": "No external scorer. Best-of-N picks blindly; only majority voting or internal R1 self-checks extract signal from extra samples.",
    },
    "weak_orm_7b": {
        "id": "weak_orm_7b",
        "name": "Weak Outcome RM (7B Uncalibrated)",
        "short_label": "Weak ORM 7B",
        "selection_precision": 0.58,
        "reward_hack_rate": 0.26,
        "verifier_cost_overhead": 0.08,
        "verifier_latency_ms_per_sample": 35.0,
        "step_level": False,
        "description": "Fast 7B outcome scorer that helps at N=4..8 but suffers Goodhart reward hacking at N=32..64 by favoring verbose plausible-sounding errors.",
    },
    "calibrated_prm_32b": {
        "id": "calibrated_prm_32b",
        "name": "Calibrated Process RM (32B Step-Level)",
        "short_label": "Calibrated PRM 32B",
        "selection_precision": 0.86,
        "reward_hack_rate": 0.015,
        "verifier_cost_overhead": 0.22,
        "verifier_latency_ms_per_sample": 95.0,
        "step_level": True,
        "description": "Calibrated 32B step-level Process Reward Model enabling beam pruning with minimal reward-hacking drift up to N=64.",
    },
    "executable_unit_test_oracle": {
        "id": "executable_unit_test_oracle",
        "name": "Executable Unit-Test / Proof Oracle",
        "short_label": "Exec Oracle",
        "selection_precision": 0.99,
        "reward_hack_rate": 0.0,
        "verifier_cost_overhead": 0.05,
        "verifier_latency_ms_per_sample": 140.0,
        "step_level": True,
        "description": "Deterministic code sandbox, Lean 4 kernel, or symbolic checker with zero reward hacking and near-ideal pass@N conversion.",
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "strategy_id": "prm_beam_tree_search",
    "benchmark_id": "math_olympiad_aime",
    "verifier_tier": "calibrated_prm_32b",
    "thinking_budget_tokens": 4096,
    "samples_n": 16,
    "base_pass1_pct": 32.0,
    "cost_per_1m_tokens_usd": 3.0,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "thinking_budget_tokens": (512, 32768),
    "samples_n": (1, 64),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "base_pass1_pct": (5.0, 75.0),
    "cost_per_1m_tokens_usd": (0.5, 15.0),
}


def _round2(value: float) -> float:
    return round(float(value), 2)


def _round4(value: float) -> float:
    return round(float(value), 4)


def _validate_int(name: str, value: Any, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer in [{lo}, {hi}]")
    if value < lo or value > hi:
        raise ValueError(f"{name} must be an integer in [{lo}, {hi}], got {value!r}")
    return value


def _validate_float(name: str, value: Any, lo: float, hi: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number in [{lo}, {hi}]")
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"{name} must be finite, got {value!r}")
    if fval < lo or fval > hi:
        raise ValueError(f"{name} must be in [{lo}, {hi}], got {value!r}")
    return fval


def list_testtime_scaling_catalog() -> dict[str, Any]:
    """Return deep copies of strategies, benchmarks, verifiers, orders, and defaults."""
    return {
        "strategies": copy.deepcopy(STRATEGY_CATALOG),
        "benchmarks": copy.deepcopy(BENCHMARK_CATALOG),
        "verifiers": copy.deepcopy(VERIFIER_CATALOG),
        "strategy_order": list(STRATEGY_ORDER),
        "benchmark_order": list(BENCHMARK_ORDER),
        "verifier_order": list(VERIFIER_ORDER),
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

    strategy_id = raw.get("strategy_id", DEFAULT_CONFIG["strategy_id"])
    if not isinstance(strategy_id, str) or strategy_id not in STRATEGY_CATALOG:
        raise KeyError(
            f"Unknown strategy_id {strategy_id!r}. Valid: {', '.join(STRATEGY_CATALOG.keys())}"
        )

    benchmark_id = raw.get("benchmark_id", DEFAULT_CONFIG["benchmark_id"])
    if not isinstance(benchmark_id, str) or benchmark_id not in BENCHMARK_CATALOG:
        raise KeyError(
            f"Unknown benchmark_id {benchmark_id!r}. Valid: {', '.join(BENCHMARK_CATALOG.keys())}"
        )

    verifier_tier = raw.get("verifier_tier", DEFAULT_CONFIG["verifier_tier"])
    if not isinstance(verifier_tier, str) or verifier_tier not in VERIFIER_CATALOG:
        raise KeyError(
            f"Unknown verifier_tier {verifier_tier!r}. Valid: {', '.join(VERIFIER_CATALOG.keys())}"
        )

    cfg: dict[str, Any] = {
        "strategy_id": strategy_id,
        "benchmark_id": benchmark_id,
        "verifier_tier": verifier_tier,
    }

    for k, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_int(k, val, lo, hi)

    for k, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_float(k, val, lo, hi)

    return cfg


def _chain_pass1(
    strategy: dict[str, Any],
    bench: dict[str, Any],
    thinking_budget_tokens: int,
    base_pass1_pct: float,
) -> float:
    """Single-chain solve probability after thinking-budget scaling."""
    p0 = base_pass1_pct / 100.0
    b_norm = math.log2(float(thinking_budget_tokens) / 512.0) / 6.0
    budget_gain = float(strategy["budget_sensitivity"]) * (1.0 - math.exp(-2.4 * b_norm))
    p_chain = p0 + (0.96 - p0) * budget_gain * float(bench["difficulty_factor"])
    return max(0.01, min(0.985, p_chain))


def _evaluate_single(
    strategy: dict[str, Any],
    bench: dict[str, Any],
    verifier: dict[str, Any],
    thinking_budget_tokens: int,
    samples_n: int,
    base_pass1_pct: float,
    cost_per_1m_tokens_usd: float,
) -> dict[str, Any]:
    """Core deterministic test-time compute scaling and verification-tree model."""
    greedy_spec = STRATEGY_CATALOG["greedy_single_pass"]
    greedy_p = _chain_pass1(greedy_spec, bench, thinking_budget_tokens, base_pass1_pct)
    greedy_acc_pct = greedy_p * 100.0

    p_chain = _chain_pass1(strategy, bench, thinking_budget_tokens, base_pass1_pct)
    n_req = float(samples_n)
    q = float(verifier["selection_precision"])
    h = float(verifier["reward_hack_rate"])
    log_ratio = math.log(n_req) / math.log(64.0) if samples_n > 1 else 0.0

    if not strategy["uses_samples"]:
        effective_n_spent = 1.0
        p_oracle = p_chain
        p_scaled = p_chain
    else:
        n_ind = 1.0 + ((n_req - 1.0) ** 0.82)
        if strategy["uses_tree_pruning"]:
            tree_boost = float(bench["step_branching_gain"]) if verifier["step_level"] else (1.02 if q > 0.0 else 0.90)
            n_tree = 1.0 + ((n_req - 1.0) ** 0.78) * tree_boost
            p_oracle = min(0.992, 1.0 - ((1.0 - p_chain) ** n_tree))
            if q <= 0.0:
                eff_sel = 0.06
            else:
                step_bonus = 0.03 if verifier["step_level"] else 0.0
                hack_damp = 0.0 if verifier["step_level"] else 0.65
                eff_sel = max(0.0, min(0.995, (q + step_bonus) - hack_damp * h * (log_ratio ** 1.15)))
            p_scaled = p_chain + (p_oracle - p_chain) * eff_sel
            effective_n_spent = n_req
        elif strategy["uses_majority_vote"]:
            p_oracle = min(0.985, 1.0 - ((1.0 - p_chain) ** n_ind))
            sc_base = 0.60 * float(bench["consensus_coherence"]) * (1.0 - 0.14 / math.sqrt(n_req))
            if q > 0.0:
                ver_sel = max(0.0, q - 0.55 * h * (log_ratio ** 1.15))
                eff_sel = max(sc_base, sc_base + 0.55 * (ver_sel - sc_base))
            else:
                eff_sel = sc_base
            p_scaled = p_chain + (p_oracle - p_chain) * eff_sel
            effective_n_spent = n_req
        elif strategy["uses_budget_forcing"]:
            p_oracle = min(0.985, 1.0 - ((1.0 - p_chain) ** n_ind))
            internal_floor = 0.42
            if q > 0.0:
                ver_sel = max(0.0, q - 0.45 * h * (log_ratio ** 1.15))
                eff_sel = max(internal_floor, ver_sel)
            else:
                eff_sel = internal_floor
            p_scaled = p_chain + (p_oracle - p_chain) * eff_sel
            effective_n_spent = 1.0 + (n_req - 1.0) * (0.55 + 0.45 / math.sqrt(n_req))
        else:
            # best_of_n_orm
            p_oracle = min(0.985, 1.0 - ((1.0 - p_chain) ** n_ind))
            if q <= 0.0:
                eff_sel = 0.0
            else:
                eff_sel = max(0.0, q - h * (log_ratio ** 1.15))
            p_scaled = p_chain + (p_oracle - p_chain) * eff_sel
            effective_n_spent = n_req

    scaled_accuracy_pct = max(0.0, min(98.5, p_scaled * 100.0))
    oracle_ceiling_pct = max(0.0, min(98.5, p_oracle * 100.0))
    accuracy_gain_over_greedy_pp = scaled_accuracy_pct - greedy_acc_pct
    saturation_gap_pp = max(0.0, oracle_ceiling_pct - scaled_accuracy_pct)

    # Token accounting (with 75% KV-cache prefix reuse across parallel samples)
    thinking_tokens_per_sample = (
        float(bench["base_output_tokens"])
        + float(strategy["thinking_budget_mult"]) * float(thinking_budget_tokens)
    )
    prompt_total_tokens = float(bench["prompt_tokens"]) * (1.0 + 0.25 * (effective_n_spent - 1.0))
    gen_total_tokens = effective_n_spent * thinking_tokens_per_sample
    verifier_overhead_tokens = (
        gen_total_tokens * float(verifier["verifier_cost_overhead"])
        if strategy["uses_samples"]
        else 0.0
    )
    total_reasoning_tokens = int(round(prompt_total_tokens + gen_total_tokens + verifier_overhead_tokens))

    # Wall-clock latency (sec) under batched parallel decoding
    prefill_sec = float(bench["prompt_tokens"]) / PREFILL_TOK_PER_SEC
    batch_slowdown = 1.0 + 0.18 * math.log2(max(1.0, effective_n_spent))
    serial_waves = max(1.0, effective_n_spent / BATCH_PARALLELISM)
    decode_sec = (
        (thinking_tokens_per_sample / DECODE_TOK_PER_SEC)
        * batch_slowdown
        * (1.0 + 0.35 * (serial_waves - 1.0))
    )
    verifier_sec = (
        (effective_n_spent * float(verifier["verifier_latency_ms_per_sample"])) / 1000.0
        if strategy["uses_samples"]
        else 0.0
    )
    wall_clock_latency_sec = prefill_sec + decode_sec + verifier_sec

    # Cost per problem & cost per solved problem ($)
    cost_per_problem_usd = (float(total_reasoning_tokens) / 1_000_000.0) * float(cost_per_1m_tokens_usd)
    cost_per_solved_problem_usd = cost_per_problem_usd / max(scaled_accuracy_pct / 100.0, 0.01)

    # Iso-FLOP comparison vs. 10x-larger model running 1-shot greedy
    greedy_tokens_1x = (
        float(bench["prompt_tokens"])
        + float(bench["base_output_tokens"])
        + float(greedy_spec["thinking_budget_mult"]) * float(thinking_budget_tokens)
    )
    large_10x_iso_flop_tokens = 10.0 * greedy_tokens_1x
    large_10x_1shot_acc_pct = min(96.0, base_pass1_pct + float(bench["large_10x_1shot_gain_pp"]))
    large_10x_cost_per_problem_usd = (large_10x_iso_flop_tokens / 1_000_000.0) * float(cost_per_1m_tokens_usd)
    large_10x_cost_per_solved_usd = large_10x_cost_per_problem_usd / max(large_10x_1shot_acc_pct / 100.0, 0.01)
    iso_flop_budget_ratio = float(total_reasoning_tokens) / max(large_10x_iso_flop_tokens, 1.0)
    iso_flop_small_beats_10x = (
        scaled_accuracy_pct > large_10x_1shot_acc_pct
        and cost_per_solved_problem_usd < large_10x_cost_per_solved_usd
    )

    # Operational verdict (PASS / WARN / FAIL)
    if strategy["uses_verifier"] and not strategy["uses_budget_forcing"] and q <= 0.0 and samples_n >= 4:
        verdict_status = "FAIL"
        verdict_code = "FAIL_UNVERIFIED_SEARCH_WASTE"
        verdict_label = "FAIL — Unverified Search Waste (Sampling N>=4 Without a Verifier or Majority Vote)"
        pass_all = False
    elif cost_per_solved_problem_usd > 1.50 or scaled_accuracy_pct < 20.0:
        verdict_status = "FAIL"
        verdict_code = "FAIL_COST_OR_ACCURACY_FLOOR"
        verdict_label = "FAIL — Cost per Solved Problem Exceeds $1.50 or Accuracy Below 20% Floor"
        pass_all = False
    elif saturation_gap_pp >= 15.0:
        verdict_status = "WARN"
        verdict_code = "WARN_REWARD_HACKING_SATURATION"
        verdict_label = "WARN — Verifier Reward-Hacking Saturation Gap >= 15 pp (Upgrade Verifier or Cap N)"
        pass_all = True
    elif not strategy["uses_samples"]:
        verdict_status = "WARN"
        verdict_code = "WARN_GREEDY_BASELINE_ONLY"
        verdict_label = "WARN — Greedy 1-Shot Baseline (No Test-Time Compute Scaling Applied)"
        pass_all = True
    else:
        verdict_status = "PASS"
        verdict_code = "PASS"
        verdict_label = "PASS — High-Leverage Test-Time Compute Scaling Within Budget"
        pass_all = True

    return {
        "strategy_id": strategy["id"],
        "strategy_name": strategy["name"],
        "strategy_short": strategy["short_label"],
        "benchmark_id": bench["id"],
        "benchmark_short": bench["short_label"],
        "verifier_tier": verifier["id"],
        "verifier_short": verifier["short_label"],
        "effective_n_spent": _round2(effective_n_spent),
        "greedy_baseline_acc_pct": _round2(greedy_acc_pct),
        "oracle_ceiling_pct": _round2(oracle_ceiling_pct),
        "scaled_accuracy_pct": _round2(scaled_accuracy_pct),
        "accuracy_gain_over_greedy_pp": _round2(accuracy_gain_over_greedy_pp),
        "saturation_gap_pp": _round2(saturation_gap_pp),
        "total_reasoning_tokens": total_reasoning_tokens,
        "wall_clock_latency_sec": _round2(wall_clock_latency_sec),
        "cost_per_problem_usd": _round4(cost_per_problem_usd),
        "cost_per_solved_problem_usd": _round4(cost_per_solved_problem_usd),
        "large_10x_1shot_acc_pct": _round2(large_10x_1shot_acc_pct),
        "large_10x_cost_per_solved_usd": _round4(large_10x_cost_per_solved_usd),
        "iso_flop_budget_ratio": _round2(iso_flop_budget_ratio),
        "iso_flop_small_beats_10x": iso_flop_small_beats_10x,
        "verdict_status": verdict_status,
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "pass_all": pass_all,
    }


def simulate_testtime_scaling(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic Test-Time Compute Scaling, Verification Trees & Reasoning Budget simulation."""
    cfg = _normalize_config(config)
    strategy = STRATEGY_CATALOG[cfg["strategy_id"]]
    bench = BENCHMARK_CATALOG[cfg["benchmark_id"]]
    verifier = VERIFIER_CATALOG[cfg["verifier_tier"]]

    primary = _evaluate_single(
        strategy=strategy,
        bench=bench,
        verifier=verifier,
        thinking_budget_tokens=cfg["thinking_budget_tokens"],
        samples_n=cfg["samples_n"],
        base_pass1_pct=cfg["base_pass1_pct"],
        cost_per_1m_tokens_usd=cfg["cost_per_1m_tokens_usd"],
    )

    strategy_comparison = [
        _evaluate_single(
            strategy=STRATEGY_CATALOG[sid],
            bench=bench,
            verifier=verifier,
            thinking_budget_tokens=cfg["thinking_budget_tokens"],
            samples_n=cfg["samples_n"],
            base_pass1_pct=cfg["base_pass1_pct"],
            cost_per_1m_tokens_usd=cfg["cost_per_1m_tokens_usd"],
        )
        for sid in STRATEGY_ORDER
    ]

    verifier_comparison = [
        _evaluate_single(
            strategy=strategy,
            bench=bench,
            verifier=VERIFIER_CATALOG[vid],
            thinking_budget_tokens=cfg["thinking_budget_tokens"],
            samples_n=cfg["samples_n"],
            base_pass1_pct=cfg["base_pass1_pct"],
            cost_per_1m_tokens_usd=cfg["cost_per_1m_tokens_usd"],
        )
        for vid in VERIFIER_ORDER
    ]

    # Sample scaling sweep (N = 1, 2, 4, 8, 16, 32, 64) across all 5 strategies
    n_grid = (1, 2, 4, 8, 16, 32, 64)
    sample_curves: dict[str, list[dict[str, float]]] = {}
    for sid in STRATEGY_ORDER:
        pts: list[dict[str, float]] = []
        for n_val in n_grid:
            pt = _evaluate_single(
                strategy=STRATEGY_CATALOG[sid],
                bench=bench,
                verifier=verifier,
                thinking_budget_tokens=cfg["thinking_budget_tokens"],
                samples_n=n_val,
                base_pass1_pct=cfg["base_pass1_pct"],
                cost_per_1m_tokens_usd=cfg["cost_per_1m_tokens_usd"],
            )
            pts.append(
                {
                    "samples_n": n_val,
                    "scaled_accuracy_pct": pt["scaled_accuracy_pct"],
                    "cost_per_solved_problem_usd": pt["cost_per_solved_problem_usd"],
                    "saturation_gap_pp": pt["saturation_gap_pp"],
                }
            )
        sample_curves[sid] = pts

    # Reference weak-ORM vs executable-oracle Best-of-N curves for saturation overlay
    reference_curves: dict[str, list[dict[str, float]]] = {}
    for ref_key, ref_vid in (
        ("weak_orm_7b_bon", "weak_orm_7b"),
        ("executable_oracle_bon", "executable_unit_test_oracle"),
    ):
        pts = []
        for n_val in n_grid:
            pt = _evaluate_single(
                strategy=STRATEGY_CATALOG["best_of_n_orm"],
                bench=bench,
                verifier=VERIFIER_CATALOG[ref_vid],
                thinking_budget_tokens=cfg["thinking_budget_tokens"],
                samples_n=n_val,
                base_pass1_pct=cfg["base_pass1_pct"],
                cost_per_1m_tokens_usd=cfg["cost_per_1m_tokens_usd"],
            )
            pts.append(
                {
                    "samples_n": n_val,
                    "scaled_accuracy_pct": pt["scaled_accuracy_pct"],
                    "cost_per_solved_problem_usd": pt["cost_per_solved_problem_usd"],
                }
            )
        reference_curves[ref_key] = pts

    return {
        "config": cfg,
        "strategy": copy.deepcopy(strategy),
        "benchmark": copy.deepcopy(bench),
        "verifier": copy.deepcopy(verifier),
        "accuracy_metrics": {
            "greedy_baseline_acc_pct": primary["greedy_baseline_acc_pct"],
            "oracle_ceiling_pct": primary["oracle_ceiling_pct"],
            "scaled_accuracy_pct": primary["scaled_accuracy_pct"],
            "accuracy_gain_over_greedy_pp": primary["accuracy_gain_over_greedy_pp"],
            "saturation_gap_pp": primary["saturation_gap_pp"],
        },
        "compute_economics": {
            "effective_n_spent": primary["effective_n_spent"],
            "total_reasoning_tokens": primary["total_reasoning_tokens"],
            "wall_clock_latency_sec": primary["wall_clock_latency_sec"],
            "cost_per_problem_usd": primary["cost_per_problem_usd"],
            "cost_per_solved_problem_usd": primary["cost_per_solved_problem_usd"],
            "large_10x_1shot_acc_pct": primary["large_10x_1shot_acc_pct"],
            "large_10x_cost_per_solved_usd": primary["large_10x_cost_per_solved_usd"],
            "iso_flop_budget_ratio": primary["iso_flop_budget_ratio"],
            "iso_flop_small_beats_10x": primary["iso_flop_small_beats_10x"],
        },
        "verdict": {
            "status": primary["verdict_status"],
            "code": primary["verdict_code"],
            "label": primary["verdict_label"],
            "pass_all": primary["pass_all"],
        },
        "strategy_comparison": strategy_comparison,
        "verifier_comparison": verifier_comparison,
        "sample_curves": sample_curves,
        "reference_curves": reference_curves,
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


def run_testtime_scaling_suite(
    *,
    write_receipt: bool = False,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run benchmark presets, verify all 8 mathematical invariants, and emit signed receipt."""
    default_sim = simulate_testtime_scaling(DEFAULT_CONFIG)

    preset_specs = [
        ("aime_prm_tree_n16", "prm_beam_tree_search", "math_olympiad_aime", "calibrated_prm_32b", 4096, 16, 32.0, 3.0),
        ("aime_weak_orm_n64_hack", "best_of_n_orm", "math_olympiad_aime", "weak_orm_7b", 4096, 64, 32.0, 3.0),
        ("swe_exec_oracle_n16", "best_of_n_orm", "swe_repo_patch", "executable_unit_test_oracle", 4096, 16, 28.0, 3.0),
        ("lean_prm_oracle_n32", "prm_beam_tree_search", "formal_proof_lean", "executable_unit_test_oracle", 8192, 32, 22.0, 3.0),
        ("aime_r1_budget_16k_n8", "adaptive_budget_forcing_r1", "math_olympiad_aime", "calibrated_prm_32b", 16384, 8, 32.0, 3.0),
        ("arc_majority_vote_n16", "majority_vote_sc", "arc_grid_synthesis", "no_verifier", 4096, 16, 30.0, 2.5),
    ]
    benchmarks: list[dict[str, Any]] = []
    for pid, sid, bid, vid, budget, n_val, pass1, cost_m in preset_specs:
        sim = simulate_testtime_scaling(
            {
                "strategy_id": sid,
                "benchmark_id": bid,
                "verifier_tier": vid,
                "thinking_budget_tokens": budget,
                "samples_n": n_val,
                "base_pass1_pct": pass1,
                "cost_per_1m_tokens_usd": cost_m,
            }
        )
        benchmarks.append(
            {
                "preset_id": pid,
                "strategy_id": sid,
                "strategy_name": sim["strategy"]["name"],
                "benchmark_id": bid,
                "benchmark_name": sim["benchmark"]["short_label"],
                "verifier_tier": vid,
                "verifier_name": sim["verifier"]["short_label"],
                "thinking_budget_tokens": budget,
                "samples_n": n_val,
                "scaled_accuracy_pct": sim["accuracy_metrics"]["scaled_accuracy_pct"],
                "accuracy_gain_over_greedy_pp": sim["accuracy_metrics"]["accuracy_gain_over_greedy_pp"],
                "saturation_gap_pp": sim["accuracy_metrics"]["saturation_gap_pp"],
                "total_reasoning_tokens": sim["compute_economics"]["total_reasoning_tokens"],
                "wall_clock_latency_sec": sim["compute_economics"]["wall_clock_latency_sec"],
                "cost_per_solved_problem_usd": sim["compute_economics"]["cost_per_solved_problem_usd"],
                "iso_flop_small_beats_10x": sim["compute_economics"]["iso_flop_small_beats_10x"],
                "verdict_status": sim["verdict"]["status"],
                "verdict": sim["verdict"]["code"],
            }
        )

    # INV-01: All 5 strategies x 4 benchmarks and 5 strategies x 4 verifiers simulate cleanly
    sweep_strat_bench = [
        simulate_testtime_scaling({"strategy_id": sid, "benchmark_id": bid})
        for sid in STRATEGY_ORDER
        for bid in BENCHMARK_ORDER
    ]
    sweep_strat_ver = [
        simulate_testtime_scaling({"strategy_id": sid, "verifier_tier": vid})
        for sid in STRATEGY_ORDER
        for vid in VERIFIER_ORDER
    ]
    valid_statuses = {"PASS", "WARN", "FAIL"}

    # INV-02: Verifier tier ordering on Best-of-N (N=16): no_verifier < weak_orm_7b < calibrated_prm_32b < executable_unit_test_oracle
    bon_tiers = [
        simulate_testtime_scaling(
            {"strategy_id": "best_of_n_orm", "verifier_tier": vid, "samples_n": 16, "base_pass1_pct": 30.0}
        )
        for vid in VERIFIER_ORDER
    ]
    bon_accs = [s["accuracy_metrics"]["scaled_accuracy_pct"] for s in bon_tiers]

    # INV-03: Weak ORM 7B exhibits >= 15 pp reward-hacking saturation gap at N=64 vs < 2 pp for executable oracle
    weak_n64 = simulate_testtime_scaling(
        {"strategy_id": "best_of_n_orm", "verifier_tier": "weak_orm_7b", "samples_n": 64, "base_pass1_pct": 32.0}
    )
    oracle_n64 = simulate_testtime_scaling(
        {"strategy_id": "best_of_n_orm", "verifier_tier": "executable_unit_test_oracle", "samples_n": 64, "base_pass1_pct": 32.0}
    )

    # INV-04: Sample scaling monotonicity for oracle Best-of-N and PRM tree search across N=(1, 4, 16, 64)
    n_steps = (1, 4, 16, 64)
    oracle_mono = [
        simulate_testtime_scaling(
            {"strategy_id": "best_of_n_orm", "verifier_tier": "executable_unit_test_oracle", "samples_n": n, "base_pass1_pct": 25.0}
        )
        for n in n_steps
    ]
    prm_mono = [
        simulate_testtime_scaling(
            {"strategy_id": "prm_beam_tree_search", "verifier_tier": "calibrated_prm_32b", "samples_n": n, "base_pass1_pct": 20.0}
        )
        for n in n_steps
    ]

    # INV-05: Adaptive budget forcing R1 strictly scales accuracy & tokens with thinking_budget_tokens
    budgets = (512, 2048, 8192, 32768)
    r1_budget_mono = [
        simulate_testtime_scaling(
            {"strategy_id": "adaptive_budget_forcing_r1", "verifier_tier": "calibrated_prm_32b", "thinking_budget_tokens": b, "samples_n": 4, "base_pass1_pct": 28.0}
        )
        for b in budgets
    ]

    # INV-06: Iso-FLOP small model + search beats 10x-larger 1-shot on accuracy & cost/solved
    iso_prm = simulate_testtime_scaling(
        {"strategy_id": "prm_beam_tree_search", "benchmark_id": "math_olympiad_aime", "verifier_tier": "calibrated_prm_32b", "thinking_budget_tokens": 2048, "samples_n": 4, "base_pass1_pct": 32.0}
    )
    iso_swe = simulate_testtime_scaling(
        {"strategy_id": "best_of_n_orm", "benchmark_id": "swe_repo_patch", "verifier_tier": "executable_unit_test_oracle", "thinking_budget_tokens": 2048, "samples_n": 8, "base_pass1_pct": 28.0}
    )

    # INV-07: Majority vote beats unverified Best-of-N at N=16, while unverified Best-of-N fails cleanly
    mv_nover = simulate_testtime_scaling(
        {"strategy_id": "majority_vote_sc", "verifier_tier": "no_verifier", "samples_n": 16, "base_pass1_pct": 32.0}
    )
    bon_nover = simulate_testtime_scaling(
        {"strategy_id": "best_of_n_orm", "verifier_tier": "no_verifier", "samples_n": 16, "base_pass1_pct": 32.0}
    )

    # INV-08: Tokens & latency strictly increase with N; cost/solved scales linearly with cost_per_1m_tokens_usd
    cost_lo = simulate_testtime_scaling({"cost_per_1m_tokens_usd": 2.0})
    cost_hi = simulate_testtime_scaling({"cost_per_1m_tokens_usd": 6.0})
    cost_ratio = cost_hi["compute_economics"]["cost_per_solved_problem_usd"] / max(
        cost_lo["compute_economics"]["cost_per_solved_problem_usd"], 1e-9
    )

    invariants = [
        {
            "id": "INV-01",
            "name": "all_strategies_benchmarks_verifiers_valid",
            "passed": (
                len(sweep_strat_bench) == 20
                and len(sweep_strat_ver) == 20
                and all(
                    0.0 < s["accuracy_metrics"]["scaled_accuracy_pct"] <= 100.0
                    and s["compute_economics"]["total_reasoning_tokens"] > 0
                    and s["compute_economics"]["wall_clock_latency_sec"] > 0.0
                    and s["compute_economics"]["cost_per_solved_problem_usd"] > 0.0
                    and s["verdict"]["status"] in valid_statuses
                    for s in sweep_strat_bench + sweep_strat_ver
                )
            ),
            "detail": "20 strategy x benchmark and 20 strategy x verifier points verified with bounded accuracy, positive tokens/latency/cost, and valid verdicts",
        },
        {
            "id": "INV-02",
            "name": "verifier_tier_ordering_on_best_of_n",
            "passed": bon_accs[0] < bon_accs[1] < bon_accs[2] < bon_accs[3],
            "detail": (
                f"Best-of-N (N=16) accuracy by verifier tier: "
                f"no_verifier ({bon_accs[0]:.1f}%) < weak_orm_7b ({bon_accs[1]:.1f}%) < "
                f"calibrated_prm_32b ({bon_accs[2]:.1f}%) < executable_oracle ({bon_accs[3]:.1f}%)"
            ),
        },
        {
            "id": "INV-03",
            "name": "weak_orm_reward_hacking_saturation_vs_oracle",
            "passed": (
                weak_n64["accuracy_metrics"]["saturation_gap_pp"] >= 15.0
                and oracle_n64["accuracy_metrics"]["saturation_gap_pp"] < 2.0
                and weak_n64["verdict"]["code"] == "WARN_REWARD_HACKING_SATURATION"
            ),
            "detail": (
                f"At N=64: weak_orm_7b saturation gap={weak_n64['accuracy_metrics']['saturation_gap_pp']:.1f} pp "
                f"(verdict={weak_n64['verdict']['code']}) vs executable_oracle gap={oracle_n64['accuracy_metrics']['saturation_gap_pp']:.2f} pp"
            ),
        },
        {
            "id": "INV-04",
            "name": "oracle_and_prm_sample_scaling_monotonic",
            "passed": (
                all(
                    oracle_mono[i]["accuracy_metrics"]["scaled_accuracy_pct"]
                    < oracle_mono[i + 1]["accuracy_metrics"]["scaled_accuracy_pct"]
                    for i in range(len(n_steps) - 1)
                )
                and all(
                    prm_mono[i]["accuracy_metrics"]["scaled_accuracy_pct"]
                    < prm_mono[i + 1]["accuracy_metrics"]["scaled_accuracy_pct"]
                    for i in range(len(n_steps) - 1)
                )
            ),
            "detail": (
                "Oracle Best-of-N across N=1..64: "
                + " < ".join(f"{s['accuracy_metrics']['scaled_accuracy_pct']:.1f}%" for s in oracle_mono)
                + "; PRM Tree Search: "
                + " < ".join(f"{s['accuracy_metrics']['scaled_accuracy_pct']:.1f}%" for s in prm_mono)
            ),
        },
        {
            "id": "INV-05",
            "name": "adaptive_budget_forcing_monotonic_in_thinking_tokens",
            "passed": all(
                r1_budget_mono[i]["accuracy_metrics"]["scaled_accuracy_pct"]
                < r1_budget_mono[i + 1]["accuracy_metrics"]["scaled_accuracy_pct"]
                and r1_budget_mono[i]["compute_economics"]["total_reasoning_tokens"]
                < r1_budget_mono[i + 1]["compute_economics"]["total_reasoning_tokens"]
                for i in range(len(budgets) - 1)
            ),
            "detail": (
                "Adaptive Budget Forcing R1 across 512..32768 thinking tokens: "
                + " < ".join(f"{s['accuracy_metrics']['scaled_accuracy_pct']:.1f}%" for s in r1_budget_mono)
            ),
        },
        {
            "id": "INV-06",
            "name": "iso_flop_small_plus_search_beats_10x_1shot",
            "passed": (
                iso_prm["compute_economics"]["iso_flop_small_beats_10x"] is True
                and iso_swe["compute_economics"]["iso_flop_small_beats_10x"] is True
            ),
            "detail": (
                f"AIME PRM N=4 ({iso_prm['accuracy_metrics']['scaled_accuracy_pct']:.1f}%, ${iso_prm['compute_economics']['cost_per_solved_problem_usd']:.4f}) "
                f"beats 10x 1-shot ({iso_prm['compute_economics']['large_10x_1shot_acc_pct']:.1f}%, ${iso_prm['compute_economics']['large_10x_cost_per_solved_usd']:.4f}); "
                f"SWE Oracle N=8 also wins iso-FLOP"
            ),
        },
        {
            "id": "INV-07",
            "name": "majority_vote_outperforms_unverified_best_of_n",
            "passed": (
                mv_nover["accuracy_metrics"]["scaled_accuracy_pct"]
                > bon_nover["accuracy_metrics"]["scaled_accuracy_pct"] + 15.0
                and bon_nover["verdict"]["status"] == "FAIL"
                and bon_nover["verdict"]["code"] == "FAIL_UNVERIFIED_SEARCH_WASTE"
            ),
            "detail": (
                f"At N=16 with no_verifier: majority_vote_sc={mv_nover['accuracy_metrics']['scaled_accuracy_pct']:.1f}% "
                f"vs best_of_n_orm={bon_nover['accuracy_metrics']['scaled_accuracy_pct']:.1f}% (FAIL_UNVERIFIED_SEARCH_WASTE)"
            ),
        },
        {
            "id": "INV-08",
            "name": "cost_per_solved_problem_and_latency_physics",
            "passed": (
                all(
                    oracle_mono[i]["compute_economics"]["total_reasoning_tokens"]
                    < oracle_mono[i + 1]["compute_economics"]["total_reasoning_tokens"]
                    and oracle_mono[i]["compute_economics"]["wall_clock_latency_sec"]
                    < oracle_mono[i + 1]["compute_economics"]["wall_clock_latency_sec"]
                    for i in range(len(n_steps) - 1)
                )
                and abs(cost_ratio - 3.0) <= 0.02
            ),
            "detail": (
                f"Tokens and wall-clock latency strictly increase from N=1 to N=64; "
                f"3x token price increase yields {cost_ratio:.2f}x cost per solved problem"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "strategies_total": len(STRATEGY_CATALOG),
        "benchmarks_total": len(BENCHMARK_CATALOG),
        "verifiers_total": len(VERIFIER_CATALOG),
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
    return run_testtime_scaling_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Test-Time Compute Scaling, Verification Trees & Reasoning Budget Lab CLI"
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
        help="Verify SHA-256 signature and invariants of receipt JSON (defaults to experiments/results/testtime_scaling_receipt.json)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the default simulation (or receipt when paired with --write) as JSON to stdout",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print strategies, benchmarks, verifiers, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --write",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_testtime_scaling_catalog(), indent=2))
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
        receipt = run_testtime_scaling_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        if args.json:
            print(json.dumps(receipt, indent=2))
        else:
            print(
                f"TEST-TIME SCALING LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
                f"{receipt['presets_total']} presets verified -> {target} "
                f"(signature={receipt['signature'][:16]}...)"
            )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_testtime_scaling(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
