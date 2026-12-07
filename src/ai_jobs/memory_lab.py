"""Long-Horizon Agent Memory & Context-Compaction Lab (Python 3.10+ stdlib only).

Deterministically benchmarks 4 multi-session agent memory architectures across
a 50-turn horizon with planted Early/Mid/Late facts:
  - raw_append (Raw Append)
  - sliding_window (Sliding Window)
  - rolling_summary (Rolling Summary)
  - hierarchical_compaction (Hierarchical Episodic+Semantic Compaction)

Measures Lost-in-the-Middle Needle Recall (Early/Mid/Late & overall),
Context Drift, Prefix Cache Hit Rate, and 50-Turn Token Cost (including
per-turn cumulative cost trajectories).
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "memory_lab_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "long-horizon-agent-memory-compaction-lab"

SYSTEM_PROMPT_TOKENS = 600
SEMANTIC_TOKENS_PER_FACT = 35
MIN_MID_RECALL_TARGET = 0.80
MAX_DRIFT_TARGET = 0.15
MIN_CACHE_HIT_TARGET = 0.65

ARCHITECTURE_CATALOG: dict[str, dict[str, Any]] = {
    "raw_append": {
        "id": "raw_append",
        "name": "Raw Append",
        "tier_model": "single_flat_transcript",
        "description": (
            "Appends every turn verbatim into a single flat prompt until hitting the context cap, "
            "causing Lost-in-the-Middle attention decay, high token spend, and cache thrash on overflow."
        ),
    },
    "sliding_window": {
        "id": "sliding_window",
        "name": "Sliding Window",
        "tier_model": "fifo_turn_buffer",
        "description": (
            "Retains only the most recent N turns in a FIFO buffer. Bounds per-turn prompt tokens "
            "but evicts Early/Mid facts and shifts the prefix on every turn, collapsing KV cache reuse."
        ),
    },
    "rolling_summary": {
        "id": "rolling_summary",
        "name": "Rolling Summary",
        "tier_model": "iterative_resummarization",
        "description": (
            "Periodically folds older turns into one rewritten summary block plus recent turns. "
            "Cuts prompt growth vs. Raw Append but introduces telephone-game drift and resets prefix cache."
        ),
    },
    "hierarchical_compaction": {
        "id": "hierarchical_compaction",
        "name": "Hierarchical Episodic+Semantic",
        "tier_model": "three_tier_append_only",
        "description": (
            "Separates an append-only semantic fact ledger, immutable episodic session summaries, "
            "and an active working window to preserve Early/Mid/Late recall, KV cache hits, and low cost."
        ),
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "architecture": "hierarchical_compaction",
    "total_turns": 50,
    "sessions": 5,
    "tokens_per_turn": 450,
    "max_context_tokens": 16000,
    "window_turns": 16,
    "compaction_interval": 10,
    "planted_facts": 12,
    "input_price_per_1m_usd": 3.0,
    "cached_input_discount": 0.75,
    "output_price_per_1m_usd": 15.0,
    "output_tokens_per_turn": 180,
    "semantic_pinning": True,
    "prefix_cache_enabled": True,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "total_turns": (12, 100),
    "sessions": (1, 10),
    "tokens_per_turn": (100, 2000),
    "max_context_tokens": (2000, 128000),
    "window_turns": (2, 40),
    "compaction_interval": (2, 25),
    "planted_facts": (3, 30),
    "output_tokens_per_turn": (40, 1000),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "input_price_per_1m_usd": (0.1, 30.0),
    "cached_input_discount": (0.0, 0.95),
    "output_price_per_1m_usd": (0.5, 90.0),
}

_BOOL_FIELDS = (
    "semantic_pinning",
    "prefix_cache_enabled",
)


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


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
        raise TypeError(f"{name} must be a finite number in [{lo}, {hi}]")
    try:
        fval = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} is out of float range: {value!r}") from exc
    if not math.isfinite(fval) or fval < lo or fval > hi:
        raise ValueError(f"{name} must be a finite number in [{lo}, {hi}], got {value!r}")
    return fval


def _validate_bool(name: str, value: Any) -> bool:
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be a boolean, got {type(value).__name__}")
    return value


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

    arch_id = raw.get("architecture", DEFAULT_CONFIG["architecture"])
    if not isinstance(arch_id, str) or arch_id not in ARCHITECTURE_CATALOG:
        raise KeyError(f"Unknown architecture: {arch_id!r}")

    merged: dict[str, Any] = dict(DEFAULT_CONFIG)
    for key, val in raw.items():
        merged[key] = val

    normalized: dict[str, Any] = {"architecture": arch_id}
    for field, (lo, hi) in _INT_BOUNDS.items():
        normalized[field] = _validate_int(field, merged[field], lo, hi)
    for field, (lo, hi) in _FLOAT_BOUNDS.items():
        normalized[field] = _validate_float(field, merged[field], lo, hi)
    for field in _BOOL_FIELDS:
        normalized[field] = _validate_bool(field, merged[field])
    return normalized


def list_memory_catalog() -> dict[str, Any]:
    """Return deep copies of the 4 memory architectures, defaults, and targets."""
    return {
        "architectures": copy.deepcopy(ARCHITECTURE_CATALOG),
        "default_config": copy.deepcopy(DEFAULT_CONFIG),
        "targets": {
            "min_mid_recall": MIN_MID_RECALL_TARGET,
            "max_context_drift": MAX_DRIFT_TARGET,
            "min_cache_hit_rate": MIN_CACHE_HIT_TARGET,
        },
    }


def _planted_fact_positions(total_turns: int, planted_facts: int) -> list[tuple[str, int]]:
    """Deterministically place facts across Early, Mid, and Late turn buckets."""
    early_end = max(1, total_turns // 3)
    mid_end = max(early_end + 1, (2 * total_turns) // 3)

    early_n = planted_facts // 3
    mid_n = planted_facts // 3
    late_n = planted_facts - early_n - mid_n

    specs = (
        ("early", 1, early_end, early_n),
        ("mid", early_end + 1, mid_end, mid_n),
        ("late", mid_end + 1, total_turns, late_n),
    )

    facts: list[tuple[str, int]] = []
    for bucket, start_t, end_t, count in specs:
        span = max(0, end_t - start_t)
        for idx in range(count):
            frac = (idx + 0.5) / max(1, count)
            turn = start_t + math.floor(frac * (span + 1))
            turn = max(start_t, min(end_t, turn))
            facts.append((bucket, turn))
    return facts


def _fact_recall_at_turn(
    arch_id: str,
    plant_turn: int,
    cfg: dict[str, Any],
    final_prompt_tokens: int,
) -> float:
    """Compute end-of-horizon needle recall probability for a fact planted at plant_turn."""
    total_turns = int(cfg["total_turns"])
    tokens_per_turn = int(cfg["tokens_per_turn"])
    max_ctx = int(cfg["max_context_tokens"])
    window_turns = int(cfg["window_turns"])
    compaction_interval = int(cfg["compaction_interval"])
    semantic_pinning = bool(cfg["semantic_pinning"])

    if arch_id == "raw_append":
        fit_turns = max(1, (max_ctx - SYSTEM_PROMPT_TOKENS) // tokens_per_turn)
        evicted_before = max(0, total_turns - fit_turns)
        if plant_turn <= evicted_before:
            return 0.05
        surviving = max(1, total_turns - evicted_before)
        rel_pos = (plant_turn - evicted_before) / surviving
        mid_dip = 4.0 * rel_pos * (1.0 - rel_pos)
        fill_ratio = min(1.0, final_prompt_tokens / max_ctx)
        context_load = min(1.0, final_prompt_tokens / 16000.0)
        return _clamp(0.96 - (0.36 * context_load + 0.14 * fill_ratio) * mid_dip - 0.05 * context_load, 0.08, 0.98)

    if arch_id == "sliding_window":
        cutoff = total_turns - window_turns
        if plant_turn <= cutoff:
            return 0.04
        rel_pos = (plant_turn - cutoff) / max(1, window_turns)
        mid_dip = 4.0 * rel_pos * (1.0 - rel_pos)
        return _clamp(0.96 - 0.08 * mid_dip, 0.84, 0.98)

    if arch_id == "rolling_summary":
        cycles = max(0, (total_turns - plant_turn) // compaction_interval)
        if cycles == 0:
            return 0.93
        return _clamp(0.90 * (0.78 ** cycles), 0.18, 0.93)

    # hierarchical_compaction
    cycles = max(0, (total_turns - plant_turn) // compaction_interval)
    context_load = min(1.0, final_prompt_tokens / max_ctx)
    if semantic_pinning:
        return _clamp(0.97 - 0.015 * cycles - 0.04 * context_load, 0.78, 0.98)
    return _clamp(0.92 * (0.86 ** cycles) - 0.03 * context_load, 0.32, 0.94)


def _simulate_single_architecture(arch_id: str, cfg: dict[str, Any]) -> dict[str, Any]:
    """Run deterministic turn-by-turn simulation for a single memory architecture."""
    total_turns = int(cfg["total_turns"])
    sessions = int(cfg["sessions"])
    tokens_per_turn = int(cfg["tokens_per_turn"])
    max_ctx = int(cfg["max_context_tokens"])
    window_turns = int(cfg["window_turns"])
    compaction_interval = int(cfg["compaction_interval"])
    planted_facts = int(cfg["planted_facts"])
    in_price = float(cfg["input_price_per_1m_usd"])
    cache_discount = float(cfg["cached_input_discount"])
    out_price = float(cfg["output_price_per_1m_usd"])
    out_per_turn = int(cfg["output_tokens_per_turn"])
    semantic_pinning = bool(cfg["semantic_pinning"])
    prefix_cache_enabled = bool(cfg["prefix_cache_enabled"])

    cached_in_price = in_price * (1.0 - cache_discount)

    prev_prompt = 0
    summary_tokens = 0
    semantic_tokens = 0
    episodic_tokens = 0
    prev_stable_prefix = SYSTEM_PROMPT_TOKENS

    peak_prompt = 0
    overflow_turns = 0
    compaction_events = 0

    total_input_tokens = 0
    total_cached_tokens = 0
    total_output_tokens = 0
    compaction_overhead_tokens = 0
    cumulative_cost = 0.0
    cumulative_tokens = 0
    uncached_baseline_cost = 0.0

    turn_series: list[dict[str, Any]] = []
    facts_per_turn_rate = planted_facts / total_turns

    for t in range(1, total_turns + 1):
        compacted_this_turn = False
        comp_in = 0
        comp_out = 0

        if arch_id == "raw_append":
            raw_prompt = SYSTEM_PROMPT_TOKENS + t * tokens_per_turn
            overflow = raw_prompt > max_ctx
            if overflow:
                overflow_turns += 1
            prompt_tokens = min(max_ctx, raw_prompt)
            if prefix_cache_enabled and t > 1:
                cached_tokens = SYSTEM_PROMPT_TOKENS if overflow else min(prev_prompt, prompt_tokens)
            else:
                cached_tokens = 0

        elif arch_id == "sliding_window":
            kept = min(t, window_turns)
            raw_prompt = SYSTEM_PROMPT_TOKENS + kept * tokens_per_turn
            if raw_prompt > max_ctx:
                overflow_turns += 1
            prompt_tokens = min(max_ctx, raw_prompt)
            if prefix_cache_enabled and t > 1:
                if t <= window_turns and raw_prompt <= max_ctx:
                    cached_tokens = min(prev_prompt, prompt_tokens)
                else:
                    cached_tokens = SYSTEM_PROMPT_TOKENS
            else:
                cached_tokens = 0

        elif arch_id == "rolling_summary":
            if t > 1 and (t - 1) % compaction_interval == 0:
                compacted_this_turn = True
                compaction_events += 1
                summary_cap = max(400, int(max_ctx * 0.25))
                added_summary = int(compaction_interval * tokens_per_turn * 0.18)
                summary_tokens = min(summary_cap, summary_tokens + added_summary)
                comp_in = prev_prompt
                comp_out = int(summary_tokens * 0.65)
            recent = ((t - 1) % compaction_interval) + 1
            raw_prompt = SYSTEM_PROMPT_TOKENS + summary_tokens + recent * tokens_per_turn
            if raw_prompt > max_ctx:
                overflow_turns += 1
            prompt_tokens = min(max_ctx, raw_prompt)
            if prefix_cache_enabled and t > 1:
                if compacted_this_turn or raw_prompt > max_ctx:
                    cached_tokens = SYSTEM_PROMPT_TOKENS
                else:
                    cached_tokens = min(prev_prompt, prompt_tokens)
            else:
                cached_tokens = 0

        else:
            # hierarchical_compaction
            if semantic_pinning:
                facts_so_far = min(planted_facts, math.ceil(t * facts_per_turn_rate))
                target_sem = facts_so_far * SEMANTIC_TOKENS_PER_FACT
                semantic_tokens = max(semantic_tokens, target_sem)

            if t > 1 and (t - 1) % compaction_interval == 0:
                compacted_this_turn = True
                compaction_events += 1
                episodic_cap = max(600, int(max_ctx * 0.30))
                chunk_tokens = int(compaction_interval * tokens_per_turn * 0.14)
                episodic_tokens = min(episodic_cap, episodic_tokens + chunk_tokens)
                comp_in = compaction_interval * tokens_per_turn + 200
                comp_out = chunk_tokens + (40 if semantic_pinning else 0)

            recent = min(window_turns, ((t - 1) % compaction_interval) + 1)
            stable_prefix = SYSTEM_PROMPT_TOKENS + semantic_tokens + episodic_tokens
            raw_prompt = stable_prefix + recent * tokens_per_turn
            if raw_prompt > max_ctx:
                overflow_turns += 1
            prompt_tokens = min(max_ctx, raw_prompt)

            if prefix_cache_enabled and t > 1:
                if raw_prompt > max_ctx:
                    cached_tokens = min(SYSTEM_PROMPT_TOKENS + semantic_tokens, prompt_tokens)
                elif compacted_this_turn:
                    cached_tokens = min(prev_stable_prefix, prompt_tokens)
                else:
                    cached_tokens = min(prev_prompt, prompt_tokens)
            else:
                cached_tokens = 0

            prev_stable_prefix = stable_prefix

        cached_tokens = max(0, min(prompt_tokens, cached_tokens))
        uncached_tokens = prompt_tokens - cached_tokens

        turn_in_cost = (
            (uncached_tokens / 1_000_000.0) * in_price
            + (cached_tokens / 1_000_000.0) * cached_in_price
            + (comp_in / 1_000_000.0) * in_price
        )
        turn_out_cost = ((out_per_turn + comp_out) / 1_000_000.0) * out_price
        turn_cost = turn_in_cost + turn_out_cost

        uncached_baseline_cost += (
            ((prompt_tokens + comp_in) / 1_000_000.0) * in_price
            + ((out_per_turn + comp_out) / 1_000_000.0) * out_price
        )

        cumulative_cost += turn_cost
        total_input_tokens += prompt_tokens + comp_in
        total_cached_tokens += cached_tokens
        total_output_tokens += out_per_turn + comp_out
        compaction_overhead_tokens += comp_in + comp_out
        cumulative_tokens += prompt_tokens + comp_in + out_per_turn + comp_out
        peak_prompt = max(peak_prompt, prompt_tokens)
        prev_prompt = prompt_tokens

        turn_series.append(
            {
                "turn": t,
                "prompt_tokens": prompt_tokens,
                "cached_tokens": cached_tokens,
                "cumulative_cost_usd": _round4(cumulative_cost),
                "cumulative_tokens": cumulative_tokens,
            }
        )

    final_prompt_tokens = prev_prompt

    # Evaluate planted facts across Early / Mid / Late buckets
    facts = _planted_fact_positions(total_turns, planted_facts)
    bucket_scores: dict[str, list[float]] = {"early": [], "mid": [], "late": []}
    for bucket, plant_t in facts:
        bucket_scores[bucket].append(_fact_recall_at_turn(arch_id, plant_t, cfg, final_prompt_tokens))

    early_recall = sum(bucket_scores["early"]) / max(1, len(bucket_scores["early"]))
    mid_recall = sum(bucket_scores["mid"]) / max(1, len(bucket_scores["mid"]))
    late_recall = sum(bucket_scores["late"]) / max(1, len(bucket_scores["late"]))
    all_scores = bucket_scores["early"] + bucket_scores["mid"] + bucket_scores["late"]
    overall_recall = sum(all_scores) / max(1, len(all_scores))

    # 5-point recall curve for U-shape visualization (10%, 30%, 50%, 70%, 90% of horizon)
    curve_specs = (
        (10, "Early"),
        (30, "Early-Mid"),
        (50, "Mid"),
        (70, "Mid-Late"),
        (90, "Late"),
    )
    curve_points: list[dict[str, Any]] = []
    for pct, label in curve_specs:
        sample_turn = max(1, min(total_turns, math.floor((pct / 100.0) * total_turns + 0.5)))
        r_val = _fact_recall_at_turn(arch_id, sample_turn, cfg, final_prompt_tokens)
        curve_points.append(
            {
                "position_pct": pct,
                "bucket": label,
                "recall": _round4(r_val),
            }
        )

    # Context Drift: combines forgotten facts + compaction rewrite loss + session handoff friction
    session_factor = (sessions - 1) * 0.008
    if arch_id == "raw_append":
        overflow_frac = overflow_turns / total_turns
        context_drift = _clamp((1.0 - overall_recall) * 0.65 + overflow_frac * 0.22 + session_factor, 0.02, 0.95)
    elif arch_id == "sliding_window":
        context_drift = _clamp((1.0 - overall_recall) * 0.88 + session_factor * 1.4, 0.05, 0.95)
    elif arch_id == "rolling_summary":
        context_drift = _clamp(
            (1.0 - overall_recall) * 0.68 + compaction_events * 0.024 + session_factor,
            0.04,
            0.92,
        )
    else:
        if semantic_pinning:
            context_drift = _clamp((1.0 - overall_recall) * 0.55 + session_factor * 0.45, 0.02, 0.45)
        else:
            context_drift = _clamp(
                (1.0 - overall_recall) * 0.68 + compaction_events * 0.015 + session_factor,
                0.04,
                0.75,
            )

    prompt_token_sum = sum(pt["prompt_tokens"] for pt in turn_series)
    prefix_cache_hit_rate = total_cached_tokens / max(1, prompt_token_sum)
    cache_savings_usd = max(0.0, uncached_baseline_cost - cumulative_cost)
    recall_per_dollar = overall_recall / max(0.0001, cumulative_cost)

    return {
        "architecture": copy.deepcopy(ARCHITECTURE_CATALOG[arch_id]),
        "recall": {
            "early": _round4(early_recall),
            "mid": _round4(mid_recall),
            "late": _round4(late_recall),
            "overall": _round4(overall_recall),
            "meets_mid_target": mid_recall >= MIN_MID_RECALL_TARGET,
            "curve_points": curve_points,
        },
        "memory_health": {
            "context_drift": _round4(context_drift),
            "drift_within_target": context_drift <= MAX_DRIFT_TARGET,
            "prefix_cache_hit_rate": _round4(prefix_cache_hit_rate),
            "cache_within_target": prefix_cache_hit_rate >= MIN_CACHE_HIT_TARGET,
            "peak_prompt_tokens": peak_prompt,
            "final_prompt_tokens": final_prompt_tokens,
            "context_overflow_turns": overflow_turns,
            "compaction_events": compaction_events,
        },
        "cost": {
            "total_input_tokens": total_input_tokens,
            "total_cached_tokens": total_cached_tokens,
            "total_output_tokens": total_output_tokens,
            "compaction_overhead_tokens": compaction_overhead_tokens,
            "total_cost_usd": _round4(cumulative_cost),
            "cost_per_turn_usd": _round4(cumulative_cost / total_turns),
            "cache_savings_usd": _round4(cache_savings_usd),
            "recall_per_dollar": _round2(recall_per_dollar),
        },
        "turn_series": turn_series,
    }


def simulate_memory(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run the 50-turn multi-session agent memory benchmark for the selected architecture + all 4 baselines."""
    cfg = _normalize_config(config)
    selected_id = cfg["architecture"]

    all_runs: dict[str, dict[str, Any]] = {}
    comparison: list[dict[str, Any]] = []
    for arch_id in ARCHITECTURE_CATALOG:
        run = _simulate_single_architecture(arch_id, cfg)
        all_runs[arch_id] = run
        comparison.append(
            {
                "architecture": arch_id,
                "name": run["architecture"]["name"],
                "early_recall": run["recall"]["early"],
                "mid_recall": run["recall"]["mid"],
                "late_recall": run["recall"]["late"],
                "overall_recall": run["recall"]["overall"],
                "curve_points": run["recall"]["curve_points"],
                "context_drift": run["memory_health"]["context_drift"],
                "prefix_cache_hit_rate": run["memory_health"]["prefix_cache_hit_rate"],
                "total_cost_usd": run["cost"]["total_cost_usd"],
                "recall_per_dollar": run["cost"]["recall_per_dollar"],
                "final_prompt_tokens": run["memory_health"]["final_prompt_tokens"],
                "cumulative_cost_series": [pt["cumulative_cost_usd"] for pt in run["turn_series"]],
            }
        )

    active = all_runs[selected_id]
    return {
        "architecture": active["architecture"],
        "config": cfg,
        "recall": active["recall"],
        "memory_health": active["memory_health"],
        "cost": active["cost"],
        "turn_series": active["turn_series"],
        "comparison": comparison,
        "targets": {
            "min_mid_recall": MIN_MID_RECALL_TARGET,
            "max_context_drift": MAX_DRIFT_TARGET,
            "min_cache_hit_rate": MIN_CACHE_HIT_TARGET,
        },
        "mode": "live_python_simulator",
    }


def sign_receipt(body: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical timestamp-free SHA-256 receipt_sha256 over sorted compact JSON."""
    clean = {k: v for k, v in body.items() if k != "receipt_sha256"}
    digest = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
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
        json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return claimed == expected


def verify_memory_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Benchmark all 4 memory architectures, check 8 invariants, and emit a signed receipt."""
    default_sim = simulate_memory(DEFAULT_CONFIG)
    by_arch: dict[str, dict[str, Any]] = {}
    architecture_benchmarks: list[dict[str, Any]] = []

    for arch_id in ARCHITECTURE_CATALOG:
        sim = simulate_memory({"architecture": arch_id})
        by_arch[arch_id] = sim
        architecture_benchmarks.append(
            {
                "architecture": arch_id,
                "name": sim["architecture"]["name"],
                "tier_model": sim["architecture"]["tier_model"],
                "early_recall": sim["recall"]["early"],
                "mid_recall": sim["recall"]["mid"],
                "late_recall": sim["recall"]["late"],
                "overall_recall": sim["recall"]["overall"],
                "meets_mid_target": sim["recall"]["meets_mid_target"],
                "context_drift": sim["memory_health"]["context_drift"],
                "drift_within_target": sim["memory_health"]["drift_within_target"],
                "prefix_cache_hit_rate": sim["memory_health"]["prefix_cache_hit_rate"],
                "cache_within_target": sim["memory_health"]["cache_within_target"],
                "peak_prompt_tokens": sim["memory_health"]["peak_prompt_tokens"],
                "total_cost_usd": sim["cost"]["total_cost_usd"],
                "recall_per_dollar": sim["cost"]["recall_per_dollar"],
            }
        )

    raw = by_arch["raw_append"]
    slide = by_arch["sliding_window"]
    rolling = by_arch["rolling_summary"]
    hier = by_arch["hierarchical_compaction"]

    raw_wide = simulate_memory({"architecture": "raw_append", "max_context_tokens": 32000})
    hier_no_cache = simulate_memory({"architecture": "hierarchical_compaction", "prefix_cache_enabled": False})
    hier_no_pin = simulate_memory({"architecture": "hierarchical_compaction", "semantic_pinning": False})

    invariants = [
        {
            "id": "INV-01",
            "name": "four_architectures_simulated",
            "passed": (
                len(architecture_benchmarks) == 4
                and all(
                    len(by_arch[a]["turn_series"]) == DEFAULT_CONFIG["total_turns"]
                    and 0.0 <= by_arch[a]["recall"]["overall"] <= 1.0
                    and 0.0 <= by_arch[a]["memory_health"]["context_drift"] <= 1.0
                    and 0.0 <= by_arch[a]["memory_health"]["prefix_cache_hit_rate"] <= 1.0
                    and by_arch[a]["cost"]["total_cost_usd"] > 0.0
                    for a in ARCHITECTURE_CATALOG
                )
            ),
            "detail": f"{len(architecture_benchmarks)}/4 memory architectures simulated across 50 turns",
        },
        {
            "id": "INV-02",
            "name": "hierarchical_beats_baselines_on_mid_recall",
            "passed": (
                hier["recall"]["mid"] >= MIN_MID_RECALL_TARGET
                and hier["recall"]["mid"] > raw["recall"]["mid"]
                and hier["recall"]["mid"] > slide["recall"]["mid"]
                and hier["recall"]["mid"] > rolling["recall"]["mid"]
            ),
            "detail": (
                f"mid recall hier={hier['recall']['mid']:.2f} > rolling={rolling['recall']['mid']:.2f}, "
                f"raw={raw['recall']['mid']:.2f}, sliding={slide['recall']['mid']:.2f}"
            ),
        },
        {
            "id": "INV-03",
            "name": "hierarchical_beats_raw_append_on_cost_efficiency",
            "passed": (
                hier["cost"]["total_cost_usd"] < raw["cost"]["total_cost_usd"] * 0.55
                and hier["cost"]["total_cost_usd"] < slide["cost"]["total_cost_usd"]
                and hier["cost"]["total_cost_usd"] < rolling["cost"]["total_cost_usd"]
                and hier["cost"]["recall_per_dollar"] > raw["cost"]["recall_per_dollar"]
                and hier["cost"]["recall_per_dollar"] > rolling["cost"]["recall_per_dollar"]
            ),
            "detail": (
                f"50-turn cost hier=${hier['cost']['total_cost_usd']:.4f} vs "
                f"raw=${raw['cost']['total_cost_usd']:.4f}, rolling=${rolling['cost']['total_cost_usd']:.4f}, "
                f"sliding=${slide['cost']['total_cost_usd']:.4f}"
            ),
        },
        {
            "id": "INV-04",
            "name": "sliding_window_forgets_early_and_mid_facts",
            "passed": (
                slide["recall"]["late"] >= 0.85
                and slide["recall"]["early"] < 0.15
                and slide["recall"]["mid"] < 0.15
            ),
            "detail": (
                f"sliding early={slide['recall']['early']:.2f}, mid={slide['recall']['mid']:.2f}, "
                f"late={slide['recall']['late']:.2f}"
            ),
        },
        {
            "id": "INV-05",
            "name": "raw_append_exhibits_lost_in_the_middle_valley",
            "passed": (
                raw_wide["recall"]["mid"] < raw_wide["recall"]["early"]
                and raw_wide["recall"]["mid"] < raw_wide["recall"]["late"]
            ),
            "detail": (
                f"raw_append(32k) early={raw_wide['recall']['early']:.2f} > "
                f"mid={raw_wide['recall']['mid']:.2f} < late={raw_wide['recall']['late']:.2f}"
            ),
        },
        {
            "id": "INV-06",
            "name": "hierarchical_minimizes_context_drift",
            "passed": (
                hier["memory_health"]["context_drift"] <= MAX_DRIFT_TARGET
                and hier["memory_health"]["context_drift"] < rolling["memory_health"]["context_drift"]
                and hier["memory_health"]["context_drift"] < raw["memory_health"]["context_drift"]
                and hier["memory_health"]["context_drift"] < slide["memory_health"]["context_drift"]
            ),
            "detail": (
                f"drift hier={hier['memory_health']['context_drift']:.3f} < "
                f"rolling={rolling['memory_health']['context_drift']:.3f}, "
                f"raw={raw['memory_health']['context_drift']:.3f}, "
                f"sliding={slide['memory_health']['context_drift']:.3f}"
            ),
        },
        {
            "id": "INV-07",
            "name": "prefix_cache_reduces_cost_and_hierarchical_maximizes_hit_rate",
            "passed": (
                hier["memory_health"]["prefix_cache_hit_rate"] >= MIN_CACHE_HIT_TARGET
                and hier["memory_health"]["prefix_cache_hit_rate"] > slide["memory_health"]["prefix_cache_hit_rate"]
                and hier_no_cache["cost"]["total_cost_usd"] > hier["cost"]["total_cost_usd"]
            ),
            "detail": (
                f"cache hit hier={hier['memory_health']['prefix_cache_hit_rate']:.2f} vs "
                f"sliding={slide['memory_health']['prefix_cache_hit_rate']:.2f}; "
                f"cost cached=${hier['cost']['total_cost_usd']:.4f} vs uncached=${hier_no_cache['cost']['total_cost_usd']:.4f}"
            ),
        },
        {
            "id": "INV-08",
            "name": "semantic_pinning_improves_hierarchical_recall_and_drift",
            "passed": (
                hier["recall"]["overall"] > hier_no_pin["recall"]["overall"]
                and hier["memory_health"]["context_drift"] < hier_no_pin["memory_health"]["context_drift"]
            ),
            "detail": (
                f"pinned recall={hier['recall']['overall']:.3f} (drift={hier['memory_health']['context_drift']:.3f}) "
                f"vs unpinned recall={hier_no_pin['recall']['overall']:.3f} "
                f"(drift={hier_no_pin['memory_health']['context_drift']:.3f})"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "architectures_total": len(ARCHITECTURE_CATALOG),
        "horizon_turns": DEFAULT_CONFIG["total_turns"],
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": default_sim,
        "architecture_benchmarks": architecture_benchmarks,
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
    return verify_memory_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Long-Horizon Agent Memory & Context-Compaction Lab CLI"
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Run all 4 memory architecture benchmarks & 8 invariants and write signed receipt",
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
        help="Print the 4 memory architectures, defaults, and targets as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --verify-all",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_memory_catalog(), indent=2))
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
            f"(architectures={data.get('architectures_total')}, "
            f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
            f"sha256={data['receipt_sha256'][:16]}...)"
        )
        return 0

    if args.verify_all:
        receipt = verify_memory_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        print(
            f"MEMORY LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
            f"{receipt['architectures_total']} architectures verified -> {target} "
            f"(sha256={receipt['receipt_sha256'][:16]}...)"
        )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_memory(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
