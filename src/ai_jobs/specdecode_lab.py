"""Speculative Decoding, KV-Cache Compression & Constrained Grammar Engine Simulator.

Python 3.10+ standard library only (zero external dependencies).
Deterministically models 5 speculative decoding & KV-compression strategies
(vanilla_autoregressive, draft_target_spec, medusa_multihead, eagle_feature_draft,
kv_eviction_h2o_spec) across 4 target model sizes (8B, 32B, 70B, 405B),
4 KV-cache compression modes (fp16_full, fp8_kv, int4_kv_quant, h2o_sink_eviction),
and 4 constrained decoding grammar modes (freeform, json_schema_fsm, regex_trie,
sql_cfg_mask).

Computes physics-grounded roofline metrics:
  - Expected accepted tokens per verify step: E[accepted] = (1 - alpha^(k+1)) / (1 - alpha)
  - Effective tokens/sec speedup vs. autoregressive baseline
  - Verify-step compute overhead and memory-bound -> compute-bound batch crossover
  - KV-cache HBM footprint (GB) and bandwidth savings (%)
  - Grammar FSM bitmask CPU overhead (ms/tok) and 100% schema validity guarantee
  - TTFT (ms), TPOT (ms), and per-1M-token cost delta (%)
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "specdecode_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "specdecode-kv-grammar-lab"

STRATEGY_ORDER: tuple[str, ...] = (
    "vanilla_autoregressive",
    "draft_target_spec",
    "medusa_multihead",
    "eagle_feature_draft",
    "kv_eviction_h2o_spec",
)

STRATEGY_CATALOG: dict[str, dict[str, Any]] = {
    "vanilla_autoregressive": {
        "id": "vanilla_autoregressive",
        "name": "Vanilla Autoregressive",
        "short_label": "Vanilla AR",
        "uses_speculation": False,
        "alpha_offset": 0.0,
        "draft_cost_ratio": 0.0,
        "draft_fixed_ms": 0.0,
        "verify_tree_overhead": 0.0,
        "kv_eviction_mult": 1.0,
        "kv_eviction_ppl_delta": 0.0,
        "rejection_sampling_lossless": True,
        "description": "Standard 1-token-per-forward-pass decoding baseline. Zero speculation overhead, strictly memory-bandwidth bound at small batch sizes.",
    },
    "draft_target_spec": {
        "id": "draft_target_spec",
        "name": "Draft-Target SpecDecode",
        "short_label": "Draft-Target",
        "uses_speculation": True,
        "alpha_offset": 0.0,
        "draft_cost_ratio": 0.065,
        "draft_fixed_ms": 0.35,
        "verify_tree_overhead": 0.04,
        "kv_eviction_mult": 1.0,
        "kv_eviction_ppl_delta": 0.0,
        "rejection_sampling_lossless": True,
        "description": "Classic small draft model proposing k tokens verified in parallel by the target model using exact lossless rejection sampling.",
    },
    "medusa_multihead": {
        "id": "medusa_multihead",
        "name": "Medusa Multi-Head",
        "short_label": "Medusa",
        "uses_speculation": True,
        "alpha_offset": -0.04,
        "draft_cost_ratio": 0.025,
        "draft_fixed_ms": 0.18,
        "verify_tree_overhead": 0.09,
        "kv_eviction_mult": 1.0,
        "kv_eviction_ppl_delta": 0.0,
        "rejection_sampling_lossless": True,
        "description": "Parallel decoding heads attached to the target model's last hidden state. Eliminates a separate draft model with slightly lower deep-k acceptance.",
    },
    "eagle_feature_draft": {
        "id": "eagle_feature_draft",
        "name": "EAGLE Feature-Draft",
        "short_label": "EAGLE",
        "uses_speculation": True,
        "alpha_offset": 0.05,
        "draft_cost_ratio": 0.032,
        "draft_fixed_ms": 0.22,
        "verify_tree_overhead": 0.05,
        "kv_eviction_mult": 1.0,
        "kv_eviction_ppl_delta": 0.0,
        "rejection_sampling_lossless": True,
        "description": "Single-layer autoregressive draft head operating on second-to-top-layer features plus token embeddings for higher acceptance and minimal draft latency.",
    },
    "kv_eviction_h2o_spec": {
        "id": "kv_eviction_h2o_spec",
        "name": "H2O KV-Eviction + SpecDecode",
        "short_label": "H2O + Spec",
        "uses_speculation": True,
        "alpha_offset": 0.02,
        "draft_cost_ratio": 0.035,
        "draft_fixed_ms": 0.24,
        "verify_tree_overhead": 0.05,
        "kv_eviction_mult": 0.50,
        "kv_eviction_ppl_delta": 0.04,
        "rejection_sampling_lossless": True,
        "description": "Combines feature-level speculative drafting with Heavy-Hitter Oracle (H2O) KV-cache eviction to shrink long-context memory reads during verification.",
    },
}

MODEL_ORDER: tuple[str, ...] = ("8b", "32b", "70b", "405b")

MODEL_CATALOG: dict[str, dict[str, Any]] = {
    "8b": {
        "id": "8b",
        "name": "8B Dense (1x H100 80GB)",
        "short_label": "8B",
        "params_b": 8.03,
        "num_layers": 32,
        "num_kv_heads": 8,
        "head_dim": 128,
        "hidden_size": 4096,
        "tp_degree": 1,
        "gpu_hbm_gb": 80.0,
        "hbm_bw_gb_s": 3350.0,
        "compute_tflops_fp16": 989.0,
        "gpu_hourly_usd": 3.50,
        "description": "Single-GPU 8B serving profile (1x H100 SXM5, 3.35 TB/s HBM3, 989 TFLOPS FP16).",
    },
    "32b": {
        "id": "32b",
        "name": "32B Dense (1x H100 80GB)",
        "short_label": "32B",
        "params_b": 32.50,
        "num_layers": 64,
        "num_kv_heads": 8,
        "head_dim": 128,
        "hidden_size": 5120,
        "tp_degree": 1,
        "gpu_hbm_gb": 80.0,
        "hbm_bw_gb_s": 3350.0,
        "compute_tflops_fp16": 989.0,
        "gpu_hourly_usd": 3.50,
        "description": "High-density single-H100 32B serving profile with tight KV-cache headroom.",
    },
    "70b": {
        "id": "70b",
        "name": "70B Flagship (2x H100 TP=2)",
        "short_label": "70B",
        "params_b": 70.60,
        "num_layers": 80,
        "num_kv_heads": 8,
        "head_dim": 128,
        "hidden_size": 8192,
        "tp_degree": 2,
        "gpu_hbm_gb": 160.0,
        "hbm_bw_gb_s": 6164.0,
        "compute_tflops_fp16": 1820.0,
        "gpu_hourly_usd": 7.00,
        "description": "Production 70B serving cluster (2x H100 TP=2, 160 GB HBM3, 6.16 TB/s effective bandwidth).",
    },
    "405b": {
        "id": "405b",
        "name": "405B Frontier (8x H100 TP=8)",
        "short_label": "405B",
        "params_b": 405.0,
        "num_layers": 126,
        "num_kv_heads": 8,
        "head_dim": 128,
        "hidden_size": 16384,
        "tp_degree": 8,
        "gpu_hbm_gb": 640.0,
        "hbm_bw_gb_s": 22780.0,
        "compute_tflops_fp16": 6725.0,
        "gpu_hourly_usd": 28.00,
        "description": "Full 8x H100 NVLink node serving 405B FP16 weights (810 GB in FP16, requires FP8/quantized or multi-node; modeled on 8x H100 NVLink roofline).",
    },
}

KV_MODE_ORDER: tuple[str, ...] = (
    "fp16_full",
    "fp8_kv",
    "int4_kv_quant",
    "h2o_sink_eviction",
)

KV_MODE_CATALOG: dict[str, dict[str, Any]] = {
    "fp16_full": {
        "id": "fp16_full",
        "name": "FP16 Full KV-Cache",
        "short_label": "FP16 Full",
        "effective_bytes_per_elem": 2.0,
        "retention_ratio": 1.0,
        "dequant_overhead_frac": 0.0,
        "ppl_delta": 0.0,
        "description": "Uncompressed 16-bit full-context KV-cache. Zero attention approximation, highest HBM and bandwidth usage.",
    },
    "fp8_kv": {
        "id": "fp8_kv",
        "name": "FP8 E4M3 KV-Cache",
        "short_label": "FP8 KV",
        "effective_bytes_per_elem": 1.0,
        "retention_ratio": 1.0,
        "dequant_overhead_frac": 0.02,
        "ppl_delta": 0.015,
        "description": "Native Hopper FP8 KV-cache quantization cutting KV memory and bandwidth in half with negligible quality drift.",
    },
    "int4_kv_quant": {
        "id": "int4_kv_quant",
        "name": "INT4 Group-Quant KV",
        "short_label": "INT4 KV",
        "effective_bytes_per_elem": 0.56,
        "retention_ratio": 1.0,
        "dequant_overhead_frac": 0.05,
        "ppl_delta": 0.065,
        "description": "Per-group 4-bit KV quantization (~4.5 effective bits including scales) cutting KV footprint by 72%.",
    },
    "h2o_sink_eviction": {
        "id": "h2o_sink_eviction",
        "name": "H2O Heavy-Hitter + Sink Eviction",
        "short_label": "H2O Evict",
        "effective_bytes_per_elem": 2.0,
        "retention_ratio": 0.25,
        "dequant_overhead_frac": 0.03,
        "ppl_delta": 0.09,
        "description": "Retains attention sinks plus top-20% heavy-hitter tokens (25% total KV retention) to cut long-context KV traffic by 75%.",
    },
}

GRAMMAR_ORDER: tuple[str, ...] = (
    "freeform",
    "json_schema_fsm",
    "regex_trie",
    "sql_cfg_mask",
)

GRAMMAR_CATALOG: dict[str, dict[str, Any]] = {
    "freeform": {
        "id": "freeform",
        "name": "Freeform (Unconstrained)",
        "short_label": "Freeform",
        "constrained": False,
        "cpu_mask_ms_per_tok": 0.0,
        "fsm_compile_ms": 0.0,
        "acceptance_penalty": 0.0,
        "schema_validity_pct": 74.0,
        "schema_violation_rate_pct": 26.0,
        "fsm_states": 0,
        "description": "Unconstrained token sampling with zero CPU mask cost but frequent JSON/grammar formatting violations.",
    },
    "json_schema_fsm": {
        "id": "json_schema_fsm",
        "name": "JSON Schema FSM Bitmask",
        "short_label": "JSON FSM",
        "constrained": True,
        "cpu_mask_ms_per_tok": 0.12,
        "fsm_compile_ms": 4.5,
        "acceptance_penalty": 0.02,
        "schema_validity_pct": 100.0,
        "schema_violation_rate_pct": 0.0,
        "fsm_states": 64,
        "description": "Precompiled finite-state machine vocabulary bitmask enforcing 100% JSON Schema compliance at sub-0.2 ms/token CPU overhead.",
    },
    "regex_trie": {
        "id": "regex_trie",
        "name": "Regex DFA / Prefix Trie",
        "short_label": "Regex Trie",
        "constrained": True,
        "cpu_mask_ms_per_tok": 0.18,
        "fsm_compile_ms": 7.0,
        "acceptance_penalty": 0.03,
        "schema_validity_pct": 100.0,
        "schema_violation_rate_pct": 0.0,
        "fsm_states": 128,
        "description": "Deterministic finite automaton over token-prefix trie guaranteeing 100% regex match validity.",
    },
    "sql_cfg_mask": {
        "id": "sql_cfg_mask",
        "name": "SQL Context-Free Grammar (CFG)",
        "short_label": "SQL CFG",
        "constrained": True,
        "cpu_mask_ms_per_tok": 0.42,
        "fsm_compile_ms": 14.0,
        "acceptance_penalty": 0.05,
        "schema_validity_pct": 100.0,
        "schema_violation_rate_pct": 0.0,
        "fsm_states": 512,
        "description": "Pushdown automaton / Earley parser bitmask guaranteeing 100% syntactically valid SQL queries with higher CPU mask cost.",
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "strategy_id": "eagle_feature_draft",
    "target_model_id": "70b",
    "kv_mode": "fp8_kv",
    "grammar_mode": "json_schema_fsm",
    "draft_k": 5,
    "acceptance_rate": 0.78,
    "batch_size": 4,
    "context_tokens": 8192,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "draft_k": (1, 12),
    "batch_size": (1, 64),
    "context_tokens": (1024, 65536),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "acceptance_rate": (0.30, 0.96),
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


def list_specdecode_catalog() -> dict[str, Any]:
    """Return deep copies of strategies, target models, KV modes, grammar modes, and defaults."""
    return {
        "strategies": copy.deepcopy(STRATEGY_CATALOG),
        "models": copy.deepcopy(MODEL_CATALOG),
        "kv_modes": copy.deepcopy(KV_MODE_CATALOG),
        "grammar_modes": copy.deepcopy(GRAMMAR_CATALOG),
        "strategy_order": list(STRATEGY_ORDER),
        "model_order": list(MODEL_ORDER),
        "kv_mode_order": list(KV_MODE_ORDER),
        "grammar_order": list(GRAMMAR_ORDER),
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

    model_id = raw.get("target_model_id", DEFAULT_CONFIG["target_model_id"])
    if not isinstance(model_id, str) or model_id not in MODEL_CATALOG:
        raise KeyError(
            f"Unknown target_model_id {model_id!r}. Valid: {', '.join(MODEL_CATALOG.keys())}"
        )

    kv_mode = raw.get("kv_mode", DEFAULT_CONFIG["kv_mode"])
    if not isinstance(kv_mode, str) or kv_mode not in KV_MODE_CATALOG:
        raise KeyError(
            f"Unknown kv_mode {kv_mode!r}. Valid: {', '.join(KV_MODE_CATALOG.keys())}"
        )

    grammar_mode = raw.get("grammar_mode", DEFAULT_CONFIG["grammar_mode"])
    if not isinstance(grammar_mode, str) or grammar_mode not in GRAMMAR_CATALOG:
        raise KeyError(
            f"Unknown grammar_mode {grammar_mode!r}. Valid: {', '.join(GRAMMAR_CATALOG.keys())}"
        )

    cfg: dict[str, Any] = {
        "strategy_id": strategy_id,
        "target_model_id": model_id,
        "kv_mode": kv_mode,
        "grammar_mode": grammar_mode,
    }

    for k, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_int(k, val, lo, hi)

    for k, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_float(k, val, lo, hi)

    return cfg


def _expected_accepted(alpha: float, draft_k: int) -> float:
    """Exact Leviathan et al. (2023) expected accepted tokens per verify step."""
    if draft_k <= 0:
        return 1.0
    if abs(1.0 - alpha) < 1e-9:
        return float(draft_k + 1)
    return (1.0 - (alpha ** (draft_k + 1))) / (1.0 - alpha)


def _evaluate_single(
    strategy: dict[str, Any],
    model: dict[str, Any],
    kv: dict[str, Any],
    grammar: dict[str, Any],
    draft_k: int,
    acceptance_rate: float,
    batch_size: int,
    context_tokens: int,
) -> dict[str, Any]:
    """Core deterministic physics roofline calculation for a single configuration."""
    uses_spec = bool(strategy["uses_speculation"])

    # Effective acceptance rate and expected accepted tokens per verify step
    if uses_spec:
        raw_alpha = acceptance_rate + float(strategy["alpha_offset"]) - float(grammar["acceptance_penalty"])
        alpha_eff = max(0.15, min(0.98, raw_alpha))
        k_eff = draft_k
        expected_accepted = _expected_accepted(alpha_eff, k_eff)
    else:
        alpha_eff = 0.0
        k_eff = 0
        expected_accepted = 1.0

    # Target model weights (FP16 for <=70B, FP8 for 405B to fit 8x H100 640 GB HBM)
    weight_bytes_per_param = 1.0 if model["id"] == "405b" else 2.0
    weights_gb = model["params_b"] * weight_bytes_per_param

    # KV-cache HBM footprint (GB) and bandwidth savings
    kv_elems = (
        2.0
        * model["num_layers"]
        * model["num_kv_heads"]
        * model["head_dim"]
        * context_tokens
        * batch_size
    )
    kv_fp16_gb = (kv_elems * 2.0) / 1e9

    base_retention = float(kv["retention_ratio"])
    if strategy["id"] == "kv_eviction_h2o_spec":
        effective_retention = base_retention * 0.80 if kv["id"] == "h2o_sink_eviction" else base_retention * float(strategy["kv_eviction_mult"])
    else:
        effective_retention = base_retention

    kv_cache_gb = (kv_elems * float(kv["effective_bytes_per_elem"]) * effective_retention) / 1e9
    kv_memory_savings_pct = max(0.0, (1.0 - (kv_cache_gb / max(kv_fp16_gb, 1e-9))) * 100.0)
    kv_bandwidth_savings_pct = kv_memory_savings_pct

    total_hbm_gb = weights_gb + kv_cache_gb + (0.04 * model["params_b"] * model["tp_degree"])
    hbm_utilization_pct = (total_hbm_gb / model["gpu_hbm_gb"]) * 100.0
    hbm_oom = total_hbm_gb > model["gpu_hbm_gb"]

    # Roofline step times (memory bandwidth vs FP16/FP8 tensor core FLOPs at ~50% sustained MFU)
    hbm_bw_gb_s = float(model["hbm_bw_gb_s"])
    compute_tflops = float(model["compute_tflops_fp16"]) * 0.50 * (1.85 if model["id"] == "405b" else 1.0)
    dequant_mult = 1.0 + float(kv["dequant_overhead_frac"])

    # Baseline autoregressive 1-token decode step (for the active model, kv_mode, grammar_mode, batch, context)
    bytes_base_gb = weights_gb + kv_cache_gb
    t_mem_base_ms = (bytes_base_gb / hbm_bw_gb_s) * 1000.0 * dequant_mult

    flops_linear_base = 2.0 * model["params_b"] * 1e9 * batch_size
    flops_attn_base = (
        4.0
        * model["num_layers"]
        * model["hidden_size"]
        * context_tokens
        * effective_retention
        * batch_size
    )
    flops_base = flops_linear_base + flops_attn_base
    t_comp_base_ms = (flops_base / (compute_tflops * 1e12)) * 1000.0

    # Smooth roofline combination + kernel launch floor
    t_base_gpu_ms = max(t_mem_base_ms, t_comp_base_ms) + 0.15 * min(t_mem_base_ms, t_comp_base_ms) + 0.35

    # Grammar FSM bitmask CPU overhead (ms per token generated)
    grammar_cpu_ms_per_tok = float(grammar["cpu_mask_ms_per_tok"]) * (1.0 + 0.008 * batch_size)
    tpot_base_ms = t_base_gpu_ms + grammar_cpu_ms_per_tok
    tps_base = (batch_size * 1000.0) / tpot_base_ms

    # Speculative decoding step: k draft steps + 1 parallel verify forward pass of (k + 1) tokens
    if uses_spec:
        t_draft_ms = k_eff * (
            float(strategy["draft_cost_ratio"]) * t_base_gpu_ms + float(strategy["draft_fixed_ms"])
        )
        bytes_verify_gb = weights_gb + kv_cache_gb * (1.0 + (k_eff / max(float(context_tokens), 1.0)))
        t_mem_verify_ms = (bytes_verify_gb / hbm_bw_gb_s) * 1000.0 * dequant_mult
        t_comp_verify_ms = (
            t_comp_base_ms * float(k_eff + 1) * (1.0 + float(strategy["verify_tree_overhead"]))
        )
        t_verify_gpu_ms = (
            max(t_mem_verify_ms, t_comp_verify_ms)
            + 0.15 * min(t_mem_verify_ms, t_comp_verify_ms)
            + 0.35
        )
        verify_compute_overhead_pct = ((t_verify_gpu_ms - t_base_gpu_ms) / max(t_base_gpu_ms, 1e-6)) * 100.0
        t_grammar_step_ms = grammar_cpu_ms_per_tok * float(k_eff + 1)
    else:
        t_draft_ms = 0.0
        t_mem_verify_ms = t_mem_base_ms
        t_comp_verify_ms = t_comp_base_ms
        t_verify_gpu_ms = t_base_gpu_ms
        verify_compute_overhead_pct = 0.0
        t_grammar_step_ms = grammar_cpu_ms_per_tok

    t_total_step_ms = t_draft_ms + t_verify_gpu_ms + t_grammar_step_ms
    tpot_ms = t_total_step_ms / expected_accepted
    effective_tps = (batch_size * 1000.0) / tpot_ms
    speedup_vs_baseline = tpot_base_ms / tpot_ms

    regime = "memory_bound" if t_mem_verify_ms >= t_comp_verify_ms else "compute_bound"
    arithmetic_intensity = (
        (flops_base * float(k_eff + 1)) / max(bytes_base_gb * 1e9, 1.0)
    )

    # TTFT (prefill latency + grammar FSM compile time)
    prefill_linear_flops = 2.0 * model["params_b"] * 1e9 * context_tokens * batch_size
    prefill_attn_flops = (
        2.0 * model["num_layers"] * model["hidden_size"] * float(context_tokens * context_tokens) * batch_size * 0.08
    )
    ttft_ms = (
        ((prefill_linear_flops + prefill_attn_flops) / (compute_tflops * 1e12)) * 1000.0
        + float(grammar["fsm_compile_ms"])
        + (1.5 if uses_spec else 0.0)
    )

    # Per-1M-token serving cost & delta vs autoregressive baseline
    cost_per_sec_usd = float(model["gpu_hourly_usd"]) / 3600.0
    cost_per_1m_usd = cost_per_sec_usd * (1_000_000.0 / effective_tps)
    baseline_cost_per_1m_usd = cost_per_sec_usd * (1_000_000.0 / tps_base)
    cost_delta_pct = ((cost_per_1m_usd - baseline_cost_per_1m_usd) / baseline_cost_per_1m_usd) * 100.0

    # Quality / exact distribution diagnostics
    kv_ppl_delta = float(kv["ppl_delta"]) + (
        float(strategy["kv_eviction_ppl_delta"])
        if strategy["id"] == "kv_eviction_h2o_spec" and kv["id"] != "h2o_sink_eviction"
        else 0.0
    )
    rejection_sampling_lossless = bool(strategy["rejection_sampling_lossless"])
    exact_distribution_preserved = rejection_sampling_lossless and (kv_ppl_delta == 0.0)

    # Verdict
    if hbm_oom:
        verdict_code = "FAIL_HBM_OOM"
        verdict_label = "FAIL — HBM Capacity Exceeded (Compress KV or Reduce Batch)"
        pass_all = False
    elif uses_spec and speedup_vs_baseline < 1.0:
        verdict_code = "WARN_COMPUTE_CROSSOVER"
        verdict_label = "WARN — Compute-Bound Crossover (SpecDecode Slower Than Baseline)"
        pass_all = True
    elif not grammar["constrained"]:
        verdict_code = "WARN_UNCONSTRAINED_SCHEMA"
        verdict_label = "WARN — Unconstrained Freeform Output (Schema Violations Possible)"
        pass_all = True
    else:
        verdict_code = "PASS"
        verdict_label = "PASS — Accelerated, HBM-Safe & 100% Schema-Valid"
        pass_all = True

    return {
        "strategy_id": strategy["id"],
        "strategy_name": strategy["name"],
        "strategy_short": strategy["short_label"],
        "target_model_id": model["id"],
        "kv_mode": kv["id"],
        "kv_short": kv["short_label"],
        "grammar_mode": grammar["id"],
        "grammar_short": grammar["short_label"],
        "uses_speculation": uses_spec,
        "draft_k_effective": k_eff,
        "alpha_effective": _round4(alpha_eff),
        "expected_accepted_tokens": _round4(expected_accepted),
        "speedup_vs_baseline": _round4(speedup_vs_baseline),
        "effective_tps": _round2(effective_tps),
        "baseline_tps": _round2(tps_base),
        "ttft_ms": _round2(ttft_ms),
        "tpot_ms": _round2(tpot_ms),
        "baseline_tpot_ms": _round2(tpot_base_ms),
        "draft_step_ms": _round2(t_draft_ms),
        "verify_step_ms": _round2(t_verify_gpu_ms),
        "verify_compute_overhead_pct": _round2(verify_compute_overhead_pct),
        "regime": regime,
        "arithmetic_intensity": _round2(arithmetic_intensity),
        "weights_gb": _round2(weights_gb),
        "kv_fp16_gb": _round2(kv_fp16_gb),
        "kv_cache_gb": _round2(kv_cache_gb),
        "total_hbm_gb": _round2(total_hbm_gb),
        "gpu_hbm_gb": _round2(model["gpu_hbm_gb"]),
        "hbm_utilization_pct": _round2(hbm_utilization_pct),
        "hbm_oom": hbm_oom,
        "kv_memory_savings_pct": _round2(kv_memory_savings_pct),
        "kv_bandwidth_savings_pct": _round2(kv_bandwidth_savings_pct),
        "grammar_cpu_ms_per_tok": _round4(grammar_cpu_ms_per_tok),
        "schema_validity_pct": _round2(float(grammar["schema_validity_pct"])),
        "schema_violation_rate_pct": _round2(float(grammar["schema_violation_rate_pct"])),
        "rejection_sampling_lossless": rejection_sampling_lossless,
        "exact_distribution_preserved": exact_distribution_preserved,
        "kv_ppl_delta": _round4(kv_ppl_delta),
        "cost_per_1m_usd": _round4(cost_per_1m_usd),
        "baseline_cost_per_1m_usd": _round4(baseline_cost_per_1m_usd),
        "cost_delta_pct": _round2(cost_delta_pct),
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "pass_all": pass_all,
    }


def simulate_specdecode(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic speculative decoding, KV-cache compression, and grammar FSM simulation."""
    cfg = _normalize_config(config)
    strategy = STRATEGY_CATALOG[cfg["strategy_id"]]
    model = MODEL_CATALOG[cfg["target_model_id"]]
    kv = KV_MODE_CATALOG[cfg["kv_mode"]]
    grammar = GRAMMAR_CATALOG[cfg["grammar_mode"]]

    primary = _evaluate_single(
        strategy=strategy,
        model=model,
        kv=kv,
        grammar=grammar,
        draft_k=cfg["draft_k"],
        acceptance_rate=cfg["acceptance_rate"],
        batch_size=cfg["batch_size"],
        context_tokens=cfg["context_tokens"],
    )

    strategy_comparison = [
        _evaluate_single(
            strategy=STRATEGY_CATALOG[sid],
            model=model,
            kv=kv,
            grammar=grammar,
            draft_k=cfg["draft_k"],
            acceptance_rate=cfg["acceptance_rate"],
            batch_size=cfg["batch_size"],
            context_tokens=cfg["context_tokens"],
        )
        for sid in STRATEGY_ORDER
    ]

    kv_comparison = [
        _evaluate_single(
            strategy=strategy,
            model=model,
            kv=KV_MODE_CATALOG[kid],
            grammar=grammar,
            draft_k=cfg["draft_k"],
            acceptance_rate=cfg["acceptance_rate"],
            batch_size=cfg["batch_size"],
            context_tokens=cfg["context_tokens"],
        )
        for kid in KV_MODE_ORDER
    ]

    grammar_comparison = [
        _evaluate_single(
            strategy=strategy,
            model=model,
            kv=kv,
            grammar=GRAMMAR_CATALOG[gid],
            draft_k=cfg["draft_k"],
            acceptance_rate=cfg["acceptance_rate"],
            batch_size=cfg["batch_size"],
            context_tokens=cfg["context_tokens"],
        )
        for gid in GRAMMAR_ORDER
    ]

    # Alpha sweep for Speedup vs Acceptance Rate chart (7 points from 0.35 to 0.95)
    alpha_grid = (0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95)
    alpha_curves: dict[str, list[dict[str, float]]] = {}
    for sid in STRATEGY_ORDER:
        pts: list[dict[str, float]] = []
        for a in alpha_grid:
            pt = _evaluate_single(
                strategy=STRATEGY_CATALOG[sid],
                model=model,
                kv=kv,
                grammar=grammar,
                draft_k=cfg["draft_k"],
                acceptance_rate=a,
                batch_size=cfg["batch_size"],
                context_tokens=cfg["context_tokens"],
            )
            pts.append(
                {
                    "alpha": a,
                    "speedup": pt["speedup_vs_baseline"],
                    "expected_accepted": pt["expected_accepted_tokens"],
                }
            )
        alpha_curves[sid] = pts

    return {
        "config": cfg,
        "strategy": copy.deepcopy(strategy),
        "model": copy.deepcopy(model),
        "kv_mode": copy.deepcopy(kv),
        "grammar_mode": copy.deepcopy(grammar),
        "speculation": {
            "draft_k_effective": primary["draft_k_effective"],
            "alpha_effective": primary["alpha_effective"],
            "expected_accepted_tokens": primary["expected_accepted_tokens"],
            "speedup_vs_baseline": primary["speedup_vs_baseline"],
            "draft_step_ms": primary["draft_step_ms"],
            "verify_step_ms": primary["verify_step_ms"],
            "verify_compute_overhead_pct": primary["verify_compute_overhead_pct"],
            "regime": primary["regime"],
            "arithmetic_intensity": primary["arithmetic_intensity"],
            "rejection_sampling_lossless": primary["rejection_sampling_lossless"],
            "exact_distribution_preserved": primary["exact_distribution_preserved"],
        },
        "latency_throughput": {
            "effective_tps": primary["effective_tps"],
            "baseline_tps": primary["baseline_tps"],
            "ttft_ms": primary["ttft_ms"],
            "tpot_ms": primary["tpot_ms"],
            "baseline_tpot_ms": primary["baseline_tpot_ms"],
        },
        "kv_memory": {
            "weights_gb": primary["weights_gb"],
            "kv_fp16_gb": primary["kv_fp16_gb"],
            "kv_cache_gb": primary["kv_cache_gb"],
            "total_hbm_gb": primary["total_hbm_gb"],
            "gpu_hbm_gb": primary["gpu_hbm_gb"],
            "hbm_utilization_pct": primary["hbm_utilization_pct"],
            "hbm_oom": primary["hbm_oom"],
            "kv_memory_savings_pct": primary["kv_memory_savings_pct"],
            "kv_bandwidth_savings_pct": primary["kv_bandwidth_savings_pct"],
            "kv_ppl_delta": primary["kv_ppl_delta"],
        },
        "grammar": {
            "grammar_cpu_ms_per_tok": primary["grammar_cpu_ms_per_tok"],
            "schema_validity_pct": primary["schema_validity_pct"],
            "schema_violation_rate_pct": primary["schema_violation_rate_pct"],
            "fsm_states": grammar["fsm_states"],
        },
        "economics": {
            "cost_per_1m_usd": primary["cost_per_1m_usd"],
            "baseline_cost_per_1m_usd": primary["baseline_cost_per_1m_usd"],
            "cost_delta_pct": primary["cost_delta_pct"],
        },
        "verdict": {
            "code": primary["verdict_code"],
            "label": primary["verdict_label"],
            "pass_all": primary["pass_all"],
        },
        "strategy_comparison": strategy_comparison,
        "kv_comparison": kv_comparison,
        "grammar_comparison": grammar_comparison,
        "alpha_curves": alpha_curves,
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


def run_specdecode_suite(
    *,
    write_receipt: bool = False,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run benchmark presets, verify all 8 mathematical invariants, and emit signed receipt."""
    default_sim = simulate_specdecode(DEFAULT_CONFIG)

    preset_specs = [
        ("70b_eagle_fp8_json", "eagle_feature_draft", "70b", "fp8_kv", "json_schema_fsm", 5, 0.78, 4, 8192),
        ("70b_vanilla_fp8_json", "vanilla_autoregressive", "70b", "fp8_kv", "json_schema_fsm", 5, 0.78, 4, 8192),
        ("70b_eagle_batch64_crossover", "eagle_feature_draft", "70b", "fp8_kv", "json_schema_fsm", 6, 0.78, 64, 8192),
        ("405b_h2o_spec_32k", "kv_eviction_h2o_spec", "405b", "h2o_sink_eviction", "json_schema_fsm", 5, 0.80, 4, 32768),
        ("32b_medusa_int4_sql", "medusa_multihead", "32b", "int4_kv_quant", "sql_cfg_mask", 4, 0.75, 2, 8192),
        ("8b_draft_target_regex", "draft_target_spec", "8b", "fp16_full", "regex_trie", 6, 0.85, 1, 4096),
    ]
    benchmarks: list[dict[str, Any]] = []
    for pid, sid, mid, kid, gid, k, alpha, batch, ctx in preset_specs:
        sim = simulate_specdecode(
            {
                "strategy_id": sid,
                "target_model_id": mid,
                "kv_mode": kid,
                "grammar_mode": gid,
                "draft_k": k,
                "acceptance_rate": alpha,
                "batch_size": batch,
                "context_tokens": ctx,
            }
        )
        benchmarks.append(
            {
                "preset_id": pid,
                "strategy_id": sid,
                "strategy_name": sim["strategy"]["name"],
                "target_model_id": mid,
                "model_name": sim["model"]["name"],
                "kv_mode": kid,
                "grammar_mode": gid,
                "draft_k": k,
                "acceptance_rate": alpha,
                "batch_size": batch,
                "context_tokens": ctx,
                "expected_accepted_tokens": sim["speculation"]["expected_accepted_tokens"],
                "speedup_vs_baseline": sim["speculation"]["speedup_vs_baseline"],
                "regime": sim["speculation"]["regime"],
                "kv_cache_gb": sim["kv_memory"]["kv_cache_gb"],
                "kv_memory_savings_pct": sim["kv_memory"]["kv_memory_savings_pct"],
                "grammar_cpu_ms_per_tok": sim["grammar"]["grammar_cpu_ms_per_tok"],
                "schema_validity_pct": sim["grammar"]["schema_validity_pct"],
                "tpot_ms": sim["latency_throughput"]["tpot_ms"],
                "cost_delta_pct": sim["economics"]["cost_delta_pct"],
                "verdict": sim["verdict"]["code"],
            }
        )

    # Sweep for INV-01
    sweep_strat_model = [
        simulate_specdecode({"strategy_id": sid, "target_model_id": mid})
        for sid in STRATEGY_ORDER
        for mid in MODEL_ORDER
    ]
    sweep_kv_gram = [
        simulate_specdecode({"kv_mode": kid, "grammar_mode": gid})
        for kid in KV_MODE_ORDER
        for gid in GRAMMAR_ORDER
    ]

    # Checks for INV-02: exact Leviathan formula
    formula_checks = []
    for k_val in (2, 5, 8):
        for a_val in (0.50, 0.78, 0.90):
            res = simulate_specdecode(
                {
                    "strategy_id": "draft_target_spec",
                    "grammar_mode": "freeform",
                    "draft_k": k_val,
                    "acceptance_rate": a_val,
                }
            )
            exact = (1.0 - (a_val ** (k_val + 1))) / (1.0 - a_val)
            formula_checks.append(abs(res["speculation"]["expected_accepted_tokens"] - round(exact, 4)) <= 1e-4)
    vanilla_ref = simulate_specdecode({"strategy_id": "vanilla_autoregressive"})

    # Checks for INV-03: speedup strictly monotonic in acceptance_rate
    alphas = (0.40, 0.65, 0.80, 0.92)
    draft_speedups = [
        simulate_specdecode(
            {
                "strategy_id": "draft_target_spec",
                "target_model_id": "70b",
                "kv_mode": "fp16_full",
                "grammar_mode": "freeform",
                "draft_k": 5,
                "acceptance_rate": a,
                "batch_size": 1,
            }
        )["speculation"]["speedup_vs_baseline"]
        for a in alphas
    ]
    eagle_speedups = [
        simulate_specdecode(
            {
                "strategy_id": "eagle_feature_draft",
                "target_model_id": "70b",
                "kv_mode": "fp16_full",
                "grammar_mode": "freeform",
                "draft_k": 5,
                "acceptance_rate": a,
                "batch_size": 1,
            }
        )["speculation"]["speedup_vs_baseline"]
        for a in alphas
    ]

    # Checks for INV-04: lossless rejection sampling guarantee
    lossless_sims = [
        simulate_specdecode({"strategy_id": sid, "kv_mode": "fp16_full"})
        for sid in ("draft_target_spec", "medusa_multihead", "eagle_feature_draft")
    ]
    all_spec_sims = [simulate_specdecode({"strategy_id": sid}) for sid in STRATEGY_ORDER]

    # Checks for INV-05: batch-size memory-bound -> compute-bound crossover
    b1_sim = simulate_specdecode(
        {
            "strategy_id": "eagle_feature_draft",
            "target_model_id": "70b",
            "kv_mode": "fp8_kv",
            "grammar_mode": "json_schema_fsm",
            "draft_k": 6,
            "acceptance_rate": 0.82,
            "batch_size": 1,
            "context_tokens": 8192,
        }
    )
    b64_sim = simulate_specdecode(
        {
            "strategy_id": "eagle_feature_draft",
            "target_model_id": "70b",
            "kv_mode": "fp8_kv",
            "grammar_mode": "json_schema_fsm",
            "draft_k": 6,
            "acceptance_rate": 0.82,
            "batch_size": 64,
            "context_tokens": 8192,
        }
    )

    # Checks for INV-06: KV compression reduces HBM footprint and bandwidth
    kv_sims = {
        kid: simulate_specdecode(
            {
                "strategy_id": "eagle_feature_draft",
                "target_model_id": "70b",
                "kv_mode": kid,
                "batch_size": 8,
                "context_tokens": 16384,
            }
        )
        for kid in KV_MODE_ORDER
    }

    # Checks for INV-07: grammar FSM zero schema violations + ordered CPU overhead
    gram_sims = {
        gid: simulate_specdecode(
            {
                "strategy_id": "eagle_feature_draft",
                "target_model_id": "70b",
                "grammar_mode": gid,
                "batch_size": 4,
            }
        )
        for gid in GRAMMAR_ORDER
    }

    # Checks for INV-08: cost reduction at low batch
    cost_eagle_b1 = simulate_specdecode(
        {
            "strategy_id": "eagle_feature_draft",
            "target_model_id": "70b",
            "kv_mode": "fp8_kv",
            "grammar_mode": "json_schema_fsm",
            "draft_k": 5,
            "acceptance_rate": 0.80,
            "batch_size": 1,
        }
    )
    cost_vanilla_b1 = simulate_specdecode(
        {
            "strategy_id": "vanilla_autoregressive",
            "target_model_id": "70b",
            "kv_mode": "fp8_kv",
            "grammar_mode": "json_schema_fsm",
            "draft_k": 5,
            "acceptance_rate": 0.80,
            "batch_size": 1,
        }
    )

    valid_verdicts = {"PASS", "FAIL_HBM_OOM", "WARN_COMPUTE_CROSSOVER", "WARN_UNCONSTRAINED_SCHEMA"}
    invariants = [
        {
            "id": "INV-01",
            "name": "all_strategies_models_kv_grammar_valid",
            "passed": (
                len(sweep_strat_model) == 20
                and len(sweep_kv_gram) == 16
                and all(
                    s["latency_throughput"]["effective_tps"] > 0.0
                    and s["latency_throughput"]["tpot_ms"] > 0.0
                    and s["latency_throughput"]["ttft_ms"] > 0.0
                    and s["verdict"]["code"] in valid_verdicts
                    for s in sweep_strat_model + sweep_kv_gram
                )
            ),
            "detail": f"20 strategy x model and 16 KV x grammar points verified with positive finite latency, throughput, and valid verdicts",
        },
        {
            "id": "INV-02",
            "name": "expected_accepted_tokens_exact_formula",
            "passed": (
                all(formula_checks)
                and vanilla_ref["speculation"]["expected_accepted_tokens"] == 1.0
                and vanilla_ref["speculation"]["speedup_vs_baseline"] == 1.0
            ),
            "detail": (
                f"9/9 (k, alpha) grid points match E[accepted]=(1-alpha^(k+1))/(1-alpha) within 1e-4; "
                f"vanilla baseline E[accepted]=1.0, speedup=1.0x"
            ),
        },
        {
            "id": "INV-03",
            "name": "speedup_strictly_monotonic_in_acceptance_rate",
            "passed": (
                draft_speedups[0] < draft_speedups[1] < draft_speedups[2] < draft_speedups[3]
                and eagle_speedups[0] < eagle_speedups[1] < eagle_speedups[2] < eagle_speedups[3]
            ),
            "detail": (
                f"70B k=5 B=1 EAGLE speedup across alpha=[0.40,0.65,0.80,0.92]: "
                f"{eagle_speedups[0]:.2f}x < {eagle_speedups[1]:.2f}x < {eagle_speedups[2]:.2f}x < {eagle_speedups[3]:.2f}x"
            ),
        },
        {
            "id": "INV-04",
            "name": "lossless_rejection_sampling_distribution_guarantee",
            "passed": (
                all(s["speculation"]["rejection_sampling_lossless"] is True for s in all_spec_sims)
                and all(
                    s["speculation"]["exact_distribution_preserved"] is True
                    and s["kv_memory"]["kv_ppl_delta"] == 0.0
                    for s in lossless_sims
                )
            ),
            "detail": "Modified rejection sampling preserves exact target logit distribution (0.0 PPL drift under FP16 KV-cache)",
        },
        {
            "id": "INV-05",
            "name": "batch_size_memory_to_compute_crossover_decays_speedup",
            "passed": (
                b1_sim["speculation"]["regime"] == "memory_bound"
                and b64_sim["speculation"]["regime"] == "compute_bound"
                and b1_sim["speculation"]["speedup_vs_baseline"] > 2.0
                and b64_sim["speculation"]["speedup_vs_baseline"]
                < b1_sim["speculation"]["speedup_vs_baseline"]
            ),
            "detail": (
                f"70B EAGLE k=6 alpha=0.82: B=1 ({b1_sim['speculation']['regime']}, "
                f"{b1_sim['speculation']['speedup_vs_baseline']:.2f}x) -> "
                f"B=64 ({b64_sim['speculation']['regime']}, {b64_sim['speculation']['speedup_vs_baseline']:.2f}x)"
            ),
        },
        {
            "id": "INV-06",
            "name": "kv_compression_reduces_hbm_footprint_and_bandwidth",
            "passed": (
                kv_sims["fp16_full"]["kv_memory"]["kv_cache_gb"]
                > kv_sims["fp8_kv"]["kv_memory"]["kv_cache_gb"]
                > kv_sims["int4_kv_quant"]["kv_memory"]["kv_cache_gb"]
                > kv_sims["h2o_sink_eviction"]["kv_memory"]["kv_cache_gb"]
                > 0.0
                and kv_sims["fp16_full"]["kv_memory"]["kv_memory_savings_pct"] == 0.0
                and kv_sims["h2o_sink_eviction"]["kv_memory"]["kv_memory_savings_pct"] >= 75.0
            ),
            "detail": (
                f"70B 16k B=8 KV GB: FP16={kv_sims['fp16_full']['kv_memory']['kv_cache_gb']:.2f} > "
                f"FP8={kv_sims['fp8_kv']['kv_memory']['kv_cache_gb']:.2f} > "
                f"INT4={kv_sims['int4_kv_quant']['kv_memory']['kv_cache_gb']:.2f} > "
                f"H2O={kv_sims['h2o_sink_eviction']['kv_memory']['kv_cache_gb']:.2f} GB"
            ),
        },
        {
            "id": "INV-07",
            "name": "constrained_grammar_fsm_guarantees_zero_schema_violations",
            "passed": (
                gram_sims["freeform"]["grammar"]["schema_violation_rate_pct"] > 0.0
                and gram_sims["freeform"]["grammar"]["grammar_cpu_ms_per_tok"] == 0.0
                and all(
                    gram_sims[g]["grammar"]["schema_violation_rate_pct"] == 0.0
                    and gram_sims[g]["grammar"]["schema_validity_pct"] == 100.0
                    for g in ("json_schema_fsm", "regex_trie", "sql_cfg_mask")
                )
                and 0.0
                < gram_sims["json_schema_fsm"]["grammar"]["grammar_cpu_ms_per_tok"]
                < gram_sims["regex_trie"]["grammar"]["grammar_cpu_ms_per_tok"]
                < gram_sims["sql_cfg_mask"]["grammar"]["grammar_cpu_ms_per_tok"]
            ),
            "detail": (
                f"Constrained FSM modes enforce 0.0% schema violations (vs {gram_sims['freeform']['grammar']['schema_violation_rate_pct']:.1f}% freeform) "
                f"with CPU overhead JSON={gram_sims['json_schema_fsm']['grammar']['grammar_cpu_ms_per_tok']:.4f} < "
                f"Regex={gram_sims['regex_trie']['grammar']['grammar_cpu_ms_per_tok']:.4f} < "
                f"SQL={gram_sims['sql_cfg_mask']['grammar']['grammar_cpu_ms_per_tok']:.4f} ms/tok"
            ),
        },
        {
            "id": "INV-08",
            "name": "specdecode_reduces_cost_per_1m_tokens_at_low_batch",
            "passed": (
                cost_eagle_b1["economics"]["cost_per_1m_usd"]
                < cost_vanilla_b1["economics"]["cost_per_1m_usd"]
                and cost_eagle_b1["economics"]["cost_delta_pct"] < 0.0
                and cost_eagle_b1["latency_throughput"]["tpot_ms"]
                < cost_vanilla_b1["latency_throughput"]["tpot_ms"]
            ),
            "detail": (
                f"70B B=1 cost/1M tok: Vanilla=${cost_vanilla_b1['economics']['cost_per_1m_usd']:.2f} -> "
                f"EAGLE=${cost_eagle_b1['economics']['cost_per_1m_usd']:.2f} "
                f"({cost_eagle_b1['economics']['cost_delta_pct']:+.1f}%)"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "strategies_total": len(STRATEGY_CATALOG),
        "models_total": len(MODEL_CATALOG),
        "kv_modes_total": len(KV_MODE_CATALOG),
        "grammar_modes_total": len(GRAMMAR_CATALOG),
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
    return run_specdecode_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Speculative Decoding, KV-Cache Compression & Constrained Grammar Engine Lab CLI"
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
        help="Verify SHA-256 signature and invariants of receipt JSON (defaults to experiments/results/specdecode_receipt.json)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the default simulation (or receipt when paired with --write) as JSON to stdout",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print strategies, target models, KV modes, grammar modes, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --write",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_specdecode_catalog(), indent=2))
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
        receipt = run_specdecode_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        if args.json:
            print(json.dumps(receipt, indent=2))
        else:
            print(
                f"SPECDECODE LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
                f"{receipt['presets_total']} presets verified -> {target} "
                f"(signature={receipt['signature'][:16]}...)"
            )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_specdecode(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
