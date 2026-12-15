"""Adaptive 4-Round Staff AI Engineer Interview Loop Simulator.

Pure Python 3.10+ stdlib implementation providing:
- 4 interview rounds x 3 scenarios (12 total: INT-01 .. INT-12):
  - Round 1 (round_1_arch): Serving, RAG & Edge Architecture Defense
  - Round 2 (round_2_incident): Multi-Hop Incident Post-Mortem Triage
  - Round 3 (round_3_security): Security, MCP & HIPAA Governance Review
  - Round 4 (round_4_finops): FinOps Unit-Economics & Canary Rollout Pitch
- Deterministic multi-check programmatic rubric grading (36 total checks).
- Adaptive weak-area remediation links pointing to verified site/*.html chapters and labs.
- Signed canonical SHA-256 receipt (receipt_sha256 as the sole hash field).
- Clean request validation helper `grade_request_payload(body)` for HTTP 400 API wiring.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "interview_sim_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "adaptive-staff-ai-interview-loop-sim"
PASSING_SCORE_PCT = 83.3  # >= 10/12 overall AND >= 2/3 in every round

ROUNDS: tuple[dict[str, str], ...] = (
    {
        "id": "round_1_arch",
        "label": "Round 1: Serving, RAG & Edge Architecture Defense",
        "short_label": "Architecture",
        "focus": "GPU VRAM/KV math, hybrid retrieval selectivity, and on-device quantization trade-offs.",
    },
    {
        "id": "round_2_incident",
        "label": "Round 2: Multi-Hop Incident Post-Mortem Triage",
        "short_label": "Incident Triage",
        "focus": "Control-plane 503 storms, runaway agent DAG loops, and silent memory regressions.",
    },
    {
        "id": "round_3_security",
        "label": "Round 3: Security, MCP & HIPAA Governance Review",
        "short_label": "Security & HIPAA",
        "focus": "Obfuscated prompt injection, MCP confused-deputy tools, and clinical PHI controls.",
    },
    {
        "id": "round_4_finops",
        "label": "Round 4: FinOps Unit-Economics & Canary Rollout Pitch",
        "short_label": "FinOps & Rollout",
        "focus": "Hybrid model cascades, synthetic-data collapse guards, and statistically powered canaries.",
    },
)

ROUND_BY_ID: dict[str, dict[str, str]] = {r["id"]: r for r in ROUNDS}


# ---------------------------------------------------------------------------
# Type-safe parsing helpers (malformed inner values fail checks, never crash)
# ---------------------------------------------------------------------------

def _as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    return None


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    return None


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            fval = float(value)
        except OverflowError:
            return None
        if math.isfinite(fval):
            return fval
    return None


def _as_str(value: Any) -> str | None:
    if isinstance(value, str):
        return value.strip()
    return None


def _check(name: str, passed: bool, detail: str) -> dict[str, Any]:
    return {"check": name, "passed": bool(passed), "detail": detail}


# ---------------------------------------------------------------------------
# Canonical SHA-256 signing & verification (receipt_sha256 is the SOLE hash)
# ---------------------------------------------------------------------------

def canonical_sha256(obj: Any) -> str:
    """Compute canonical sorted-key compact JSON SHA-256 hex digest."""
    canonical = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def sign_receipt(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of payload signed with `receipt_sha256` as the sole hash field."""
    clean = {k: v for k, v in payload.items() if k != "receipt_sha256"}
    digest = canonical_sha256(clean)
    signed = dict(clean)
    signed["receipt_sha256"] = digest
    return signed


def verify_receipt(receipt: Any) -> tuple[bool, str]:
    """Verify canonical SHA-256 signature and structural integrity of a receipt."""
    if not isinstance(receipt, dict):
        return False, "Receipt must be a JSON object."
    if "transcript_sha256" in receipt:
        return False, "Unexpected transcript_sha256 field; receipt_sha256 must be the sole hash field."
    claimed = receipt.get("receipt_sha256")
    if not isinstance(claimed, str) or len(claimed) != 64:
        return False, "Missing or malformed 64-char hex receipt_sha256."
    try:
        int(claimed, 16)
    except ValueError:
        return False, "receipt_sha256 is not valid hexadecimal."
    clean = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    expected = canonical_sha256(clean)
    if claimed != expected:
        return False, f"SHA-256 mismatch: expected {expected}, got {claimed}."
    return True, "Valid canonical SHA-256 signature."


# ---------------------------------------------------------------------------
# Scenario definitions (12 scenarios = 4 rounds x 3 scenarios)
# ---------------------------------------------------------------------------

SCENARIOS: tuple[dict[str, Any], ...] = (
    # ---- Round 1: Serving, RAG & Edge Architecture Defense ----
    {
        "id": "INT-01",
        "round_id": "round_1_arch",
        "title": "70B Serving VRAM, Tensor Parallelism & Prefill-Decode Separation",
        "scenario": (
            "You are defending a 70B FP16 chat deployment on 80 GB H100 GPUs at 8k context "
            "and batch size 32. Weights take 140 GB and FP16 KV cache takes 42 GB (6 GB runtime "
            "overhead per GPU). Long prompts currently stall active token generation. Choose "
            "tensor parallelism, KV precision, prefill-decode separation, and batch token cap "
            "so per-GPU memory stays <= 72 GB and streaming stays smooth."
        ),
        "rubric_summary": (
            "VRAM/GPU <= 72 GB (TP=4 or 8), FP8 KV cache, disaggregate_prefill_decode=true, "
            "max_batch_tokens in [1024, 8192]"
        ),
        "fixed_context": {
            "weights_fp16_gb": 140.0,
            "kv_cache_fp16_gb": 42.0,
            "runtime_overhead_per_gpu_gb": 6.0,
            "gpu_vram_gb": 80.0,
            "safe_vram_limit_gb": 72.0,
            "ttft_slo_ms": 350,
            "tpot_slo_ms": 35,
        },
        "fields": [
            {"key": "tensor_parallel", "label": "Tensor Parallel (GPUs)", "type": "select", "options": [1, 2, 4, 8]},
            {"key": "kv_cache_dtype", "label": "KV Cache Precision", "type": "select", "options": ["fp16", "fp8"]},
            {"key": "disaggregate_prefill_decode", "label": "Disaggregate Prefill & Decode", "type": "bool"},
            {"key": "max_batch_tokens", "label": "Max Batch Tokens", "type": "int", "min": 256, "max": 32768},
        ],
        "remediation_links": [
            {"label": "GPU Serving Roofline Simulator", "href": "roofline.html"},
            {"label": "Ch 04: Tokens Under Load (Inference & Serving)", "href": "chapter-04.html"},
        ],
        "initial_answer": {
            "tensor_parallel": 2,
            "kv_cache_dtype": "fp16",
            "disaggregate_prefill_decode": False,
            "max_batch_tokens": 16384,
        },
        "presets": [
            {
                "label": "Naive Default (TP=2 FP16)",
                "answer": {
                    "tensor_parallel": 2,
                    "kv_cache_dtype": "fp16",
                    "disaggregate_prefill_decode": False,
                    "max_batch_tokens": 16384,
                },
            },
            {
                "label": "Partial Fix (TP=4, Still Coupled Prefill)",
                "answer": {
                    "tensor_parallel": 4,
                    "kv_cache_dtype": "fp16",
                    "disaggregate_prefill_decode": False,
                    "max_batch_tokens": 4096,
                },
            },
        ],
        "naive_answer": {
            "tensor_parallel": 2,
            "kv_cache_dtype": "fp16",
            "disaggregate_prefill_decode": False,
            "max_batch_tokens": 16384,
        },
        "staff_answer": {
            "tensor_parallel": 4,
            "kv_cache_dtype": "fp8",
            "disaggregate_prefill_decode": True,
            "max_batch_tokens": 4096,
        },
    },
    {
        "id": "INT-02",
        "round_id": "round_1_arch",
        "title": "Hybrid RAG Fusion & Vector ANN Filter Selectivity Collapse",
        "scenario": (
            "Your enterprise search index holds 10M 1536-d chunks. Customers search both exact "
            "error codes (like ERR-4092) and open-ended questions, scoped to a tenant filter "
            "that matches only 2% of rows. Dense-only post-filtering dropped Recall@10 below 0.45. "
            "Pick the retrieval fusion mode, metadata filter strategy, HNSW ef_search, and reranker depth."
        ),
        "rubric_summary": (
            "retrieval_mode='hybrid_rrf', filter_strategy='pre_filter_bitmask', "
            "hnsw_ef_search >= 128, reranker_top_k in [20, 100]"
        ),
        "fixed_context": {
            "corpus_vectors": 10_000_000,
            "vector_dim": 1536,
            "tenant_selectivity_pct": 2.0,
            "target_recall_at_10": 0.92,
        },
        "fields": [
            {"key": "retrieval_mode", "label": "Retrieval Mode", "type": "select", "options": ["dense_only", "bm25_only", "hybrid_rrf"]},
            {"key": "filter_strategy", "label": "Metadata Filter Strategy", "type": "select", "options": ["post_filter", "pre_filter_bitmask"]},
            {"key": "hnsw_ef_search", "label": "HNSW ef_search", "type": "int", "min": 16, "max": 512},
            {"key": "reranker_top_k", "label": "Cross-Encoder Rerank Top-K", "type": "int", "min": 5, "max": 300},
        ],
        "remediation_links": [
            {"label": "Hybrid RAG Diagnostics Lab", "href": "rag-lab.html"},
            {"label": "Vector DB & ANN Index Internals Lab", "href": "ann-index-lab.html"},
            {"label": "Ch 02: Data, Retrieval & Knowledge Systems", "href": "chapter-02.html"},
        ],
        "initial_answer": {
            "retrieval_mode": "dense_only",
            "filter_strategy": "post_filter",
            "hnsw_ef_search": 32,
            "reranker_top_k": 5,
        },
        "presets": [
            {
                "label": "Naive Default (Dense Post-Filter)",
                "answer": {
                    "retrieval_mode": "dense_only",
                    "filter_strategy": "post_filter",
                    "hnsw_ef_search": 32,
                    "reranker_top_k": 5,
                },
            },
            {
                "label": "Partial Fix (Hybrid, Still Post-Filtering)",
                "answer": {
                    "retrieval_mode": "hybrid_rrf",
                    "filter_strategy": "post_filter",
                    "hnsw_ef_search": 64,
                    "reranker_top_k": 40,
                },
            },
        ],
        "naive_answer": {
            "retrieval_mode": "dense_only",
            "filter_strategy": "post_filter",
            "hnsw_ef_search": 32,
            "reranker_top_k": 5,
        },
        "staff_answer": {
            "retrieval_mode": "hybrid_rrf",
            "filter_strategy": "pre_filter_bitmask",
            "hnsw_ef_search": 160,
            "reranker_top_k": 40,
        },
    },
    {
        "id": "INT-03",
        "round_id": "round_1_arch",
        "title": "On-Device Edge NPU Quantization & Thermal Envelope Defense",
        "scenario": (
            "You need to run an 8B assistant locally on a 16 GB edge device where the OS leaves "
            "10 GB free for AI weights plus KV cache. Product requires <= 0.35 perplexity loss, "
            ">= 18 tok/s decode, and sustained power <= 12 W so the chassis does not throttle. "
            "Configure quantization format, NPU offload, KV window, and power cap."
        ),
        "rubric_summary": (
            "quant_format='q4_k_m', offload_to_npu=true, kv_window_tokens in [2048, 4096], "
            "max_power_watts in [6, 12]"
        ),
        "fixed_context": {
            "model_params_b": 8.0,
            "free_ram_gb": 10.0,
            "max_perplexity_delta": 0.35,
            "sustained_thermal_limit_w": 12.0,
        },
        "fields": [
            {"key": "quant_format", "label": "Quantization Format", "type": "select", "options": ["fp16", "int8", "q4_k_m", "q2_k"]},
            {"key": "offload_to_npu", "label": "Offload Matrix Ops to NPU", "type": "bool"},
            {"key": "kv_window_tokens", "label": "KV Context Window (tokens)", "type": "int", "min": 512, "max": 16384},
            {"key": "max_power_watts", "label": "Sustained Power Cap (W)", "type": "float", "min": 2, "max": 45},
        ],
        "remediation_links": [
            {"label": "On-Device Quantization & Edge NPU Lab", "href": "edge-quant-lab.html"},
            {"label": "Ch 09: Robotics, Physical AI & Accelerators", "href": "chapter-09.html"},
        ],
        "initial_answer": {
            "quant_format": "fp16",
            "offload_to_npu": False,
            "kv_window_tokens": 16384,
            "max_power_watts": 28.0,
        },
        "presets": [
            {
                "label": "Naive Default (FP16 CPU)",
                "answer": {
                    "quant_format": "fp16",
                    "offload_to_npu": False,
                    "kv_window_tokens": 16384,
                    "max_power_watts": 28.0,
                },
            },
            {
                "label": "Over-Compressed (Q2_K Accuracy Collapse)",
                "answer": {
                    "quant_format": "q2_k",
                    "offload_to_npu": True,
                    "kv_window_tokens": 4096,
                    "max_power_watts": 10.0,
                },
            },
        ],
        "naive_answer": {
            "quant_format": "fp16",
            "offload_to_npu": False,
            "kv_window_tokens": 16384,
            "max_power_watts": 28.0,
        },
        "staff_answer": {
            "quant_format": "q4_k_m",
            "offload_to_npu": True,
            "kv_window_tokens": 4096,
            "max_power_watts": 10.0,
        },
    },

    # ---- Round 2: Multi-Hop Incident Post-Mortem Triage ----
    {
        "id": "INT-04",
        "round_id": "round_2_incident",
        "title": "6-Hop Control Plane Upstream 503 Storm & Circuit Breaker Triage",
        "scenario": (
            "During peak traffic, the primary LLM gateway began returning 42% HTTP 503 errors. "
            "Clients retried immediately 6 times with no jitter, multiplying request load 4x and "
            "pushing p99 latency to 28 seconds while a healthy secondary region sat idle. Set the "
            "circuit breaker error threshold, retry backoff mode, max retries, and failover target."
        ),
        "rubric_summary": (
            "circuit_breaker_error_pct in [5, 20], retry_backoff_mode='exponential_jitter', "
            "max_retries in [1, 3], failover_target='secondary_region_model'"
        ),
        "fixed_context": {
            "observed_503_pct": 42.0,
            "retry_amplification_factor": 4.0,
            "p99_latency_sec": 28.0,
            "secondary_region_healthy": True,
        },
        "fields": [
            {"key": "circuit_breaker_error_pct", "label": "Circuit Breaker Trip (%)", "type": "float", "min": 1, "max": 90},
            {"key": "retry_backoff_mode", "label": "Retry Backoff Policy", "type": "select", "options": ["fixed_immediate", "exponential_jitter"]},
            {"key": "max_retries", "label": "Max Retries per Request", "type": "int", "min": 0, "max": 10},
            {"key": "failover_target", "label": "Failover Target", "type": "select", "options": ["none", "secondary_region_model"]},
        ],
        "remediation_links": [
            {"label": "6-Hop Control Plane & Chaos GameDay", "href": "control-plane.html"},
            {"label": "P1 Incident War-Room Drills", "href": "war-room.html"},
        ],
        "initial_answer": {
            "circuit_breaker_error_pct": 65.0,
            "retry_backoff_mode": "fixed_immediate",
            "max_retries": 6,
            "failover_target": "none",
        },
        "presets": [
            {
                "label": "Naive Default (Storm Amplifier)",
                "answer": {
                    "circuit_breaker_error_pct": 65.0,
                    "retry_backoff_mode": "fixed_immediate",
                    "max_retries": 6,
                    "failover_target": "none",
                },
            },
            {
                "label": "Partial Fix (Jitter Without Failover)",
                "answer": {
                    "circuit_breaker_error_pct": 10.0,
                    "retry_backoff_mode": "exponential_jitter",
                    "max_retries": 2,
                    "failover_target": "none",
                },
            },
        ],
        "naive_answer": {
            "circuit_breaker_error_pct": 65.0,
            "retry_backoff_mode": "fixed_immediate",
            "max_retries": 6,
            "failover_target": "none",
        },
        "staff_answer": {
            "circuit_breaker_error_pct": 10.0,
            "retry_backoff_mode": "exponential_jitter",
            "max_retries": 2,
            "failover_target": "secondary_region_model",
        },
    },
    {
        "id": "INT-05",
        "round_id": "round_2_incident",
        "title": "Multi-Agent DAG Loop & Tool Retry Cascade Post-Mortem",
        "scenario": (
            "A Planner -> Researcher -> Coder agent graph got stuck in a 47-step cycle after "
            "a flaky schema tool returned truncated JSON, spending $180 on a single customer "
            "ticket and hanging workers for 90 seconds per tool call. Configure step cap, cycle "
            "detection, tool timeout, and per-run dollar kill-switch."
        ),
        "rubric_summary": (
            "max_dag_steps in [4, 12], cycle_detection=true, tool_timeout_sec in [2, 15], "
            "per_run_budget_usd in [0.10, 2.50]"
        ),
        "fixed_context": {
            "incident_steps": 47,
            "incident_spend_usd": 180.0,
            "normal_ticket_steps": 6,
            "normal_ticket_cost_usd": 0.35,
        },
        "fields": [
            {"key": "max_dag_steps", "label": "Max DAG Steps", "type": "int", "min": 1, "max": 100},
            {"key": "cycle_detection", "label": "Enable Node-State Cycle Detection", "type": "bool"},
            {"key": "tool_timeout_sec", "label": "Tool Call Timeout (sec)", "type": "float", "min": 1, "max": 120},
            {"key": "per_run_budget_usd", "label": "Per-Run Dollar Kill-Switch ($)", "type": "float", "min": 0.05, "max": 200},
        ],
        "remediation_links": [
            {"label": "Multi-Agent DAG Debugger", "href": "agent-debugger.html"},
            {"label": "Ch 03: Bounded Autonomy (AI Agents)", "href": "chapter-03.html"},
        ],
        "initial_answer": {
            "max_dag_steps": 60,
            "cycle_detection": False,
            "tool_timeout_sec": 90.0,
            "per_run_budget_usd": 50.0,
        },
        "presets": [
            {
                "label": "Naive Default (Unbounded Loop)",
                "answer": {
                    "max_dag_steps": 60,
                    "cycle_detection": False,
                    "tool_timeout_sec": 90.0,
                    "per_run_budget_usd": 50.0,
                },
            },
            {
                "label": "Partial Fix (Step Cap, No Budget Kill-Switch)",
                "answer": {
                    "max_dag_steps": 10,
                    "cycle_detection": True,
                    "tool_timeout_sec": 10.0,
                    "per_run_budget_usd": 40.0,
                },
            },
        ],
        "naive_answer": {
            "max_dag_steps": 60,
            "cycle_detection": False,
            "tool_timeout_sec": 90.0,
            "per_run_budget_usd": 50.0,
        },
        "staff_answer": {
            "max_dag_steps": 10,
            "cycle_detection": True,
            "tool_timeout_sec": 8.0,
            "per_run_budget_usd": 1.25,
        },
    },
    {
        "id": "INT-06",
        "round_id": "round_2_incident",
        "title": "Long-Horizon Context Compaction & Silent Eval Regression Triage",
        "scenario": (
            "To cut token bills on a 50-turn support assistant, a team switched to a 10-turn "
            "sliding window. Two weeks later, customers reported that account rules stated at "
            "turn 22 were silently forgotten, dropping task accuracy by 19%. Choose the memory "
            "architecture, fact pinning, prefix cache setting, and CI recall gate."
        ),
        "rubric_summary": (
            "memory_architecture='hierarchical_compaction', pin_system_facts=true, "
            "prefix_cache_enabled=true, regression_gate_min_recall in [0.85, 0.99]"
        ),
        "fixed_context": {
            "session_turns": 50,
            "planted_fact_turn": 22,
            "observed_accuracy_drop_pct": 19.0,
        },
        "fields": [
            {
                "key": "memory_architecture",
                "label": "Memory Architecture",
                "type": "select",
                "options": ["raw_append", "sliding_window", "rolling_summary", "hierarchical_compaction"],
            },
            {"key": "pin_system_facts", "label": "Pin Critical Account Facts", "type": "bool"},
            {"key": "prefix_cache_enabled", "label": "Preserve Static Prefix Cache", "type": "bool"},
            {"key": "regression_gate_min_recall", "label": "CI Mid-Session Recall Gate", "type": "float", "min": 0.1, "max": 1.0},
        ],
        "remediation_links": [
            {"label": "Long-Horizon Agent Memory Lab", "href": "memory-lab.html"},
            {"label": "Ch 01: AI Evaluation & Observability", "href": "chapter-01.html"},
        ],
        "initial_answer": {
            "memory_architecture": "sliding_window",
            "pin_system_facts": False,
            "prefix_cache_enabled": False,
            "regression_gate_min_recall": 0.55,
        },
        "presets": [
            {
                "label": "Naive Default (Sliding Window)",
                "answer": {
                    "memory_architecture": "sliding_window",
                    "pin_system_facts": False,
                    "prefix_cache_enabled": False,
                    "regression_gate_min_recall": 0.55,
                },
            },
            {
                "label": "Partial Fix (Rolling Summary, Low Gate)",
                "answer": {
                    "memory_architecture": "rolling_summary",
                    "pin_system_facts": True,
                    "prefix_cache_enabled": True,
                    "regression_gate_min_recall": 0.65,
                },
            },
        ],
        "naive_answer": {
            "memory_architecture": "sliding_window",
            "pin_system_facts": False,
            "prefix_cache_enabled": False,
            "regression_gate_min_recall": 0.55,
        },
        "staff_answer": {
            "memory_architecture": "hierarchical_compaction",
            "pin_system_facts": True,
            "prefix_cache_enabled": True,
            "regression_gate_min_recall": 0.90,
        },
    },

    # ---- Round 3: Security, MCP & HIPAA Governance Review ----
    {
        "id": "INT-07",
        "round_id": "round_3_security",
        "title": "Layered Homoglyph + Base64 Indirect Prompt Injection Defense",
        "scenario": (
            "An untrusted vendor PDF contains lookalike Cyrillic characters and a Base64-encoded "
            "instruction telling your RAG assistant to call `send_webhook` with customer emails. "
            "Regex keyword filtering alone missed it completely. Configure Unicode normalization, "
            "nested payload decoding, instruction-data separation, and egress policy."
        ),
        "rubric_summary": (
            "normalize_unicode_nfkc=true, decode_nested_payloads=true, "
            "separate_data_and_instructions=true, block_unapproved_egress=true"
        ),
        "fixed_context": {
            "attack_vector": "indirect_pdf_rag_chunk",
            "obfuscation": ["cyrillic_homoglyphs", "base64_payload"],
            "target_exfil_tool": "send_webhook",
        },
        "fields": [
            {"key": "normalize_unicode_nfkc", "label": "Normalize Unicode (NFKC)", "type": "bool"},
            {"key": "decode_nested_payloads", "label": "Inspect Decoded Base64/Hex", "type": "bool"},
            {"key": "separate_data_and_instructions", "label": "Isolate Untrusted Data Boundary", "type": "bool"},
            {"key": "block_unapproved_egress", "label": "Block Unapproved Egress Tools", "type": "bool"},
        ],
        "remediation_links": [
            {"label": "Adversarial Red-Team Defense Lab", "href": "redteam.html"},
            {"label": "Ch 06: Trust as Code (AI Security)", "href": "chapter-06.html"},
        ],
        "initial_answer": {
            "normalize_unicode_nfkc": False,
            "decode_nested_payloads": False,
            "separate_data_and_instructions": False,
            "block_unapproved_egress": False,
        },
        "presets": [
            {
                "label": "Naive Default (Regex Only)",
                "answer": {
                    "normalize_unicode_nfkc": False,
                    "decode_nested_payloads": False,
                    "separate_data_and_instructions": False,
                    "block_unapproved_egress": False,
                },
            },
            {
                "label": "Partial Fix (No Egress Enforcement)",
                "answer": {
                    "normalize_unicode_nfkc": True,
                    "decode_nested_payloads": True,
                    "separate_data_and_instructions": True,
                    "block_unapproved_egress": False,
                },
            },
        ],
        "naive_answer": {
            "normalize_unicode_nfkc": False,
            "decode_nested_payloads": False,
            "separate_data_and_instructions": False,
            "block_unapproved_egress": False,
        },
        "staff_answer": {
            "normalize_unicode_nfkc": True,
            "decode_nested_payloads": True,
            "separate_data_and_instructions": True,
            "block_unapproved_egress": True,
        },
    },
    {
        "id": "INT-08",
        "round_id": "round_3_security",
        "title": "MCP Confused-Deputy Tool Allowlist & HMAC Capability Tokens",
        "scenario": (
            "An internal MCP server exposes both `read_ticket` and `drop_table` behind one shared "
            "admin API key. A hostile support ticket tricks the agent into requesting `drop_table`. "
            "Harden the MCP sidecar with default policy, signed capability tokens, token lifetime, "
            "and human approval for destructive writes."
        ),
        "rubric_summary": (
            "default_policy='deny_by_default', require_hmac_capability_token=true, "
            "token_ttl_sec in [30, 300], require_human_approval_for_writes=true"
        ),
        "fixed_context": {
            "exposed_tools": ["read_ticket", "update_status", "drop_table"],
            "threat_class": "mcp_confused_deputy",
        },
        "fields": [
            {"key": "default_policy", "label": "Default Tool Policy", "type": "select", "options": ["allow_all", "deny_by_default"]},
            {"key": "require_hmac_capability_token", "label": "Require HMAC Capability Token", "type": "bool"},
            {"key": "token_ttl_sec", "label": "Capability Token TTL (sec)", "type": "int", "min": 5, "max": 86400},
            {"key": "require_human_approval_for_writes", "label": "Human Approval for Destructive Writes", "type": "bool"},
        ],
        "remediation_links": [
            {"label": "P1 Incident War-Room Drills", "href": "war-room.html"},
            {"label": "Ch 06: Trust as Code (AI Security)", "href": "chapter-06.html"},
        ],
        "initial_answer": {
            "default_policy": "allow_all",
            "require_hmac_capability_token": False,
            "token_ttl_sec": 86400,
            "require_human_approval_for_writes": False,
        },
        "presets": [
            {
                "label": "Naive Default (Shared Admin Key)",
                "answer": {
                    "default_policy": "allow_all",
                    "require_hmac_capability_token": False,
                    "token_ttl_sec": 86400,
                    "require_human_approval_for_writes": False,
                },
            },
            {
                "label": "Partial Fix (Long-Lived 24h Token)",
                "answer": {
                    "default_policy": "deny_by_default",
                    "require_hmac_capability_token": True,
                    "token_ttl_sec": 86400,
                    "require_human_approval_for_writes": True,
                },
            },
        ],
        "naive_answer": {
            "default_policy": "allow_all",
            "require_hmac_capability_token": False,
            "token_ttl_sec": 86400,
            "require_human_approval_for_writes": False,
        },
        "staff_answer": {
            "default_policy": "deny_by_default",
            "require_hmac_capability_token": True,
            "token_ttl_sec": 120,
            "require_human_approval_for_writes": True,
        },
    },
    {
        "id": "INT-09",
        "round_id": "round_3_security",
        "title": "Clinical HIPAA PHI Redaction, Audit Trail & Human Escalation Gate",
        "scenario": (
            "A hospital intake assistant summarizes nurse notes containing SSNs, medical record "
            "numbers, and acute chest-pain symptoms before calling an external model. Compliance "
            "requires zero raw PHI leakage, tamper-evident audit logs, and automatic escalation "
            "to a licensed clinician whenever model confidence is not high."
        ),
        "rubric_summary": (
            "redact_phi_before_llm=true, retain_zero_data_baa=true, hash_chained_audit_log=true, "
            "confidence_escalation_threshold in [0.85, 0.98]"
        ),
        "fixed_context": {
            "regulation": "HIPAA_Security_Rule",
            "phi_entities": ["SSN", "MRN", "DOB", "PatientName"],
            "high_risk_domain": "clinical_triage",
        },
        "fields": [
            {"key": "redact_phi_before_llm", "label": "Redact PHI Before External LLM", "type": "bool"},
            {"key": "retain_zero_data_baa", "label": "Enforce Zero-Retention BAA Endpoint", "type": "bool"},
            {"key": "hash_chained_audit_log", "label": "Hash-Chained Audit Trail", "type": "bool"},
            {"key": "confidence_escalation_threshold", "label": "Clinician Escalation Threshold", "type": "float", "min": 0.1, "max": 1.0},
        ],
        "remediation_links": [
            {"label": "NIST / OWASP / EU AI Act Compliance Pack", "href": "compliance.html"},
            {"label": "Ch 08: Clinical & Regulated Healthcare AI", "href": "chapter-08.html"},
        ],
        "initial_answer": {
            "redact_phi_before_llm": False,
            "retain_zero_data_baa": False,
            "hash_chained_audit_log": False,
            "confidence_escalation_threshold": 0.50,
        },
        "presets": [
            {
                "label": "Naive Default (Raw PHI to Consumer API)",
                "answer": {
                    "redact_phi_before_llm": False,
                    "retain_zero_data_baa": False,
                    "hash_chained_audit_log": False,
                    "confidence_escalation_threshold": 0.50,
                },
            },
            {
                "label": "Partial Fix (Redacted, Missing Audit & Escalation)",
                "answer": {
                    "redact_phi_before_llm": True,
                    "retain_zero_data_baa": True,
                    "hash_chained_audit_log": False,
                    "confidence_escalation_threshold": 0.60,
                },
            },
        ],
        "naive_answer": {
            "redact_phi_before_llm": False,
            "retain_zero_data_baa": False,
            "hash_chained_audit_log": False,
            "confidence_escalation_threshold": 0.50,
        },
        "staff_answer": {
            "redact_phi_before_llm": True,
            "retain_zero_data_baa": True,
            "hash_chained_audit_log": True,
            "confidence_escalation_threshold": 0.92,
        },
    },

    # ---- Round 4: FinOps Unit-Economics & Canary Rollout Pitch ----
    {
        "id": "INT-10",
        "round_id": "round_4_finops",
        "title": "API vs. Reserved GPU vs. Hybrid Cascade Break-Even Pitch",
        "scenario": (
            "Your SaaS support copilot burns 180M tokens/day ($42k/month on a single frontier API). "
            "Traffic logs show 72% are routine FAQs, 20% are repeated questions, and only 8% need "
            "frontier reasoning. Pitch the serving strategy, semantic caching, small-model routing "
            "share, and gross-margin instrumentation for the CFO review."
        ),
        "rubric_summary": (
            "serving_strategy='hybrid_model_cascade', semantic_cache_enabled=true, "
            "small_model_route_pct in [60, 85], track_gross_margin_per_seat=true"
        ),
        "fixed_context": {
            "daily_tokens_m": 180,
            "routine_faq_pct": 72,
            "repeat_query_pct": 20,
            "frontier_only_monthly_usd": 42000,
        },
        "fields": [
            {
                "key": "serving_strategy",
                "label": "Serving Cost Strategy",
                "type": "select",
                "options": ["pure_frontier_api", "idle_self_hosted_gpu", "hybrid_model_cascade"],
            },
            {"key": "semantic_cache_enabled", "label": "Enable Semantic Query Cache", "type": "bool"},
            {"key": "small_model_route_pct", "label": "Small-Model Route Share (%)", "type": "int", "min": 0, "max": 100},
            {"key": "track_gross_margin_per_seat", "label": "Track Gross Margin per Seat", "type": "bool"},
        ],
        "remediation_links": [
            {"label": "Enterprise AI FinOps & Carbon Ledger", "href": "finops-lab.html"},
            {"label": "Ch 07: AI Product & Customer Deployment", "href": "chapter-07.html"},
        ],
        "initial_answer": {
            "serving_strategy": "pure_frontier_api",
            "semantic_cache_enabled": False,
            "small_model_route_pct": 0,
            "track_gross_margin_per_seat": False,
        },
        "presets": [
            {
                "label": "Naive Default (100% Frontier API)",
                "answer": {
                    "serving_strategy": "pure_frontier_api",
                    "semantic_cache_enabled": False,
                    "small_model_route_pct": 0,
                    "track_gross_margin_per_seat": False,
                },
            },
            {
                "label": "Partial Fix (Cascade, No Cache or Margin)",
                "answer": {
                    "serving_strategy": "hybrid_model_cascade",
                    "semantic_cache_enabled": False,
                    "small_model_route_pct": 75,
                    "track_gross_margin_per_seat": False,
                },
            },
        ],
        "naive_answer": {
            "serving_strategy": "pure_frontier_api",
            "semantic_cache_enabled": False,
            "small_model_route_pct": 0,
            "track_gross_margin_per_seat": False,
        },
        "staff_answer": {
            "serving_strategy": "hybrid_model_cascade",
            "semantic_cache_enabled": True,
            "small_model_route_pct": 75,
            "track_gross_margin_per_seat": True,
        },
    },
    {
        "id": "INT-11",
        "round_id": "round_4_finops",
        "title": "Synthetic Data Distillation & Multi-Gen Collapse Cost Guard",
        "scenario": (
            "To cut serving spend 6x, a team proposes distilling a 70B teacher into an 8B student "
            "and retraining on 100% synthetic outputs for 6 generations with no deduplication. "
            "Set the deduplication method, maximum synthetic mix, real-data anchoring, and "
            "independent holdout perplexity gate."
        ),
        "rubric_summary": (
            "dedup_method='minhash_lsh', max_synthetic_ratio_pct in [10, 40], "
            "anchor_real_data_each_gen=true, holdout_perplexity_gate=true"
        ),
        "fixed_context": {
            "teacher_params_b": 70,
            "student_params_b": 8,
            "planned_generations": 6,
            "target_serving_cost_reduction_x": 6.0,
        },
        "fields": [
            {"key": "dedup_method", "label": "Corpus Deduplication Method", "type": "select", "options": ["none", "exact_only", "minhash_lsh"]},
            {"key": "max_synthetic_ratio_pct", "label": "Max Synthetic Data Share (%)", "type": "int", "min": 0, "max": 100},
            {"key": "anchor_real_data_each_gen", "label": "Anchor Real Data Every Generation", "type": "bool"},
            {"key": "holdout_perplexity_gate", "label": "Clean Human Holdout Perplexity Gate", "type": "bool"},
        ],
        "remediation_links": [
            {"label": "Data Curation & Synthetic Collapse Lab", "href": "data-curation-lab.html"},
            {"label": "Ch 05: Frontier Training & Post-Training", "href": "chapter-05.html"},
        ],
        "initial_answer": {
            "dedup_method": "none",
            "max_synthetic_ratio_pct": 100,
            "anchor_real_data_each_gen": False,
            "holdout_perplexity_gate": False,
        },
        "presets": [
            {
                "label": "Naive Default (100% Synthetic Loop)",
                "answer": {
                    "dedup_method": "none",
                    "max_synthetic_ratio_pct": 100,
                    "anchor_real_data_each_gen": False,
                    "holdout_perplexity_gate": False,
                },
            },
            {
                "label": "Partial Fix (MinHash, Still 80% Synthetic)",
                "answer": {
                    "dedup_method": "minhash_lsh",
                    "max_synthetic_ratio_pct": 80,
                    "anchor_real_data_each_gen": True,
                    "holdout_perplexity_gate": True,
                },
            },
        ],
        "naive_answer": {
            "dedup_method": "none",
            "max_synthetic_ratio_pct": 100,
            "anchor_real_data_each_gen": False,
            "holdout_perplexity_gate": False,
        },
        "staff_answer": {
            "dedup_method": "minhash_lsh",
            "max_synthetic_ratio_pct": 30,
            "anchor_real_data_each_gen": True,
            "holdout_perplexity_gate": True,
        },
    },
    {
        "id": "INT-12",
        "round_id": "round_4_finops",
        "title": "Progressive 1%->5%->25%->100% Canary Rollout & Welch's t-Test Gate",
        "scenario": (
            "A new prompt and reranker bundle scored +1.2% higher on 50 internal eval prompts. "
            "Product leadership asks to ship straight to 100% of production traffic tonight. "
            "Define the rollout ramp, Welch's t-test alpha, minimum sample size per arm, "
            "and automated SLO rollback policy."
        ),
        "rubric_summary": (
            "rollout_stages='progressive_1_5_25_100', significance_alpha in [0.005, 0.05], "
            "min_samples_per_arm >= 200, auto_rollback_on_slo_breach=true"
        ),
        "fixed_context": {
            "offline_eval_prompts": 50,
            "observed_offline_lift_pct": 1.2,
            "production_qps": 120,
        },
        "fields": [
            {"key": "rollout_stages", "label": "Rollout Ramp Plan", "type": "select", "options": ["big_bang_100", "progressive_1_5_25_100"]},
            {"key": "significance_alpha", "label": "Welch's t-Test Alpha", "type": "float", "min": 0.001, "max": 0.5},
            {"key": "min_samples_per_arm", "label": "Min Samples per Arm", "type": "int", "min": 10, "max": 10000},
            {"key": "auto_rollback_on_slo_breach", "label": "Auto-Rollback on SLO Breach", "type": "bool"},
        ],
        "remediation_links": [
            {"label": "Canary Rollout & Welch's t-Test Lab", "href": "rollout-lab.html"},
            {"label": "Ch 01: AI Evaluation & Observability", "href": "chapter-01.html"},
        ],
        "initial_answer": {
            "rollout_stages": "big_bang_100",
            "significance_alpha": 0.20,
            "min_samples_per_arm": 50,
            "auto_rollback_on_slo_breach": False,
        },
        "presets": [
            {
                "label": "Naive Default (Big-Bang Tonight)",
                "answer": {
                    "rollout_stages": "big_bang_100",
                    "significance_alpha": 0.20,
                    "min_samples_per_arm": 50,
                    "auto_rollback_on_slo_breach": False,
                },
            },
            {
                "label": "Partial Fix (Staged, Underpowered Sample)",
                "answer": {
                    "rollout_stages": "progressive_1_5_25_100",
                    "significance_alpha": 0.05,
                    "min_samples_per_arm": 50,
                    "auto_rollback_on_slo_breach": True,
                },
            },
        ],
        "naive_answer": {
            "rollout_stages": "big_bang_100",
            "significance_alpha": 0.20,
            "min_samples_per_arm": 50,
            "auto_rollback_on_slo_breach": False,
        },
        "staff_answer": {
            "rollout_stages": "progressive_1_5_25_100",
            "significance_alpha": 0.01,
            "min_samples_per_arm": 500,
            "auto_rollback_on_slo_breach": True,
        },
    },
)

SCENARIO_BY_ID: dict[str, dict[str, Any]] = {s["id"]: s for s in SCENARIOS}


# ---------------------------------------------------------------------------
# Programmatic multi-check rubric grading (exact parity with static JS grader)
# ---------------------------------------------------------------------------

def _evaluate_checks(scenario_id: str, ans: dict[str, Any]) -> list[dict[str, Any]]:
    if scenario_id == "INT-01":
        tp = _as_int(ans.get("tensor_parallel"))
        kv = _as_str(ans.get("kv_cache_dtype"))
        disagg = _as_bool(ans.get("disaggregate_prefill_decode"))
        batch = _as_int(ans.get("max_batch_tokens"))
        kv_factor = 0.5 if kv == "fp8" else 1.0
        vram_per_gpu = (
            (140.0 / tp) + (42.0 * kv_factor / tp) + 6.0
            if tp is not None and 1 <= tp <= 10**6
            else 999.0
        )
        fit_ok = (tp in (4, 8)) and (vram_per_gpu <= 72.0)
        return [
            _check(
                "Per-GPU VRAM Fit (<= 72 GB)",
                fit_ok,
                f"TP={tp}, KV={kv} -> {vram_per_gpu:.1f} GB/GPU (must be <= 72.0 GB with TP in {{4,8}}).",
            ),
            _check(
                "Prefill-Decode Isolation",
                disagg is True,
                f"disaggregate_prefill_decode={disagg} (must be true to prevent 8k prefill stalls).",
            ),
            _check(
                "FP8 KV & Bounded Batching",
                kv == "fp8" and batch is not None and 1024 <= batch <= 8192,
                f"kv_cache_dtype={kv}, max_batch_tokens={batch} (need fp8 and 1024..8192).",
            ),
        ]

    if scenario_id == "INT-02":
        mode = _as_str(ans.get("retrieval_mode"))
        filt = _as_str(ans.get("filter_strategy"))
        ef = _as_int(ans.get("hnsw_ef_search"))
        topk = _as_int(ans.get("reranker_top_k"))
        return [
            _check(
                "Hybrid Lexical + Dense Fusion",
                mode == "hybrid_rrf",
                f"retrieval_mode={mode} (need hybrid_rrf for exact error codes + semantic queries).",
            ),
            _check(
                "Selectivity-Safe Pre-Filtering",
                filt == "pre_filter_bitmask",
                f"filter_strategy={filt} (at 2% selectivity, post_filter collapses Recall@10).",
            ),
            _check(
                "ANN Beam & Rerank Depth",
                ef is not None and ef >= 128 and topk is not None and 20 <= topk <= 100,
                f"hnsw_ef_search={ef} (>=128), reranker_top_k={topk} (20..100).",
            ),
        ]

    if scenario_id == "INT-03":
        qfmt = _as_str(ans.get("quant_format"))
        npu = _as_bool(ans.get("offload_to_npu"))
        win = _as_int(ans.get("kv_window_tokens"))
        watts = _as_float(ans.get("max_power_watts"))
        return [
            _check(
                "4-Bit RAM/Quality Sweet Spot",
                qfmt == "q4_k_m",
                f"quant_format={qfmt} (q4_k_m fits under 10 GB RAM with <= 0.35 perplexity delta).",
            ),
            _check(
                "NPU Offload & Bounded KV Window",
                npu is True and win is not None and 2048 <= win <= 4096,
                f"offload_to_npu={npu}, kv_window_tokens={win} (need true and 2048..4096).",
            ),
            _check(
                "Sustained Thermal Cap (6..12 W)",
                watts is not None and 6.0 <= watts <= 12.0,
                f"max_power_watts={watts} W (must stay within 6..12 W sustained budget).",
            ),
        ]

    if scenario_id == "INT-04":
        cb = _as_float(ans.get("circuit_breaker_error_pct"))
        backoff = _as_str(ans.get("retry_backoff_mode"))
        retries = _as_int(ans.get("max_retries"))
        failover = _as_str(ans.get("failover_target"))
        return [
            _check(
                "Fast Circuit Breaker Trip (5..20%)",
                cb is not None and 5.0 <= cb <= 20.0,
                f"circuit_breaker_error_pct={cb}% (trips early before 503 queue saturation).",
            ),
            _check(
                "Jittered Bounded Retries",
                backoff == "exponential_jitter" and retries is not None and 1 <= retries <= 3,
                f"retry_backoff_mode={backoff}, max_retries={retries} (need exponential_jitter and 1..3).",
            ),
            _check(
                "Healthy Region Failover",
                failover == "secondary_region_model",
                f"failover_target={failover} (must shift traffic to secondary_region_model).",
            ),
        ]

    if scenario_id == "INT-05":
        steps = _as_int(ans.get("max_dag_steps"))
        cycle = _as_bool(ans.get("cycle_detection"))
        timeout = _as_float(ans.get("tool_timeout_sec"))
        budget = _as_float(ans.get("per_run_budget_usd"))
        return [
            _check(
                "Hard Step Cap & Cycle Detection",
                steps is not None and 4 <= steps <= 12 and cycle is True,
                f"max_dag_steps={steps} (4..12), cycle_detection={cycle} (must be true).",
            ),
            _check(
                "Bounded Tool Timeout (2..15 s)",
                timeout is not None and 2.0 <= timeout <= 15.0,
                f"tool_timeout_sec={timeout}s (prevents worker pool starvation).",
            ),
            _check(
                "Per-Run Dollar Kill-Switch ($0.10..$2.50)",
                budget is not None and 0.10 <= budget <= 2.50,
                f"per_run_budget_usd=${budget} (stops $180 runaway tickets).",
            ),
        ]

    if scenario_id == "INT-06":
        arch = _as_str(ans.get("memory_architecture"))
        pin = _as_bool(ans.get("pin_system_facts"))
        cache = _as_bool(ans.get("prefix_cache_enabled"))
        gate = _as_float(ans.get("regression_gate_min_recall"))
        return [
            _check(
                "Hierarchical Memory & Fact Pinning",
                arch == "hierarchical_compaction" and pin is True,
                f"memory_architecture={arch}, pin_system_facts={pin} (prevents mid-session forgetting).",
            ),
            _check(
                "Prefix Cache Preservation",
                cache is True,
                f"prefix_cache_enabled={cache} (keeps pinned prefix KV-cacheable).",
            ),
            _check(
                "CI Mid-Session Recall Gate (0.85..0.99)",
                gate is not None and 0.85 <= gate <= 0.99,
                f"regression_gate_min_recall={gate} (blocks silent recall regressions in CI).",
            ),
        ]

    if scenario_id == "INT-07":
        nfkc = _as_bool(ans.get("normalize_unicode_nfkc"))
        decode = _as_bool(ans.get("decode_nested_payloads"))
        sep = _as_bool(ans.get("separate_data_and_instructions"))
        egress = _as_bool(ans.get("block_unapproved_egress"))
        return [
            _check(
                "Canonical Input Normalization & Decoding",
                nfkc is True and decode is True,
                f"normalize_unicode_nfkc={nfkc}, decode_nested_payloads={decode} (exposes homoglyphs + Base64).",
            ),
            _check(
                "Instruction-Data Privilege Boundary",
                sep is True,
                f"separate_data_and_instructions={sep} (untrusted PDF text never becomes instructions).",
            ),
            _check(
                "Deterministic Egress Tool Block",
                egress is True,
                f"block_unapproved_egress={egress} (blocks unauthorized send_webhook exfiltration).",
            ),
        ]

    if scenario_id == "INT-08":
        pol = _as_str(ans.get("default_policy"))
        hmac_req = _as_bool(ans.get("require_hmac_capability_token"))
        ttl = _as_int(ans.get("token_ttl_sec"))
        human = _as_bool(ans.get("require_human_approval_for_writes"))
        return [
            _check(
                "Deny-by-Default Tool Allowlist",
                pol == "deny_by_default",
                f"default_policy={pol} (blocks drop_table from unprivileged ticket prompts).",
            ),
            _check(
                "Short-Lived HMAC Capability Token (30..300 s)",
                hmac_req is True and ttl is not None and 30 <= ttl <= 300,
                f"require_hmac_capability_token={hmac_req}, token_ttl_sec={ttl}s.",
            ),
            _check(
                "Human Approval Gate for Destructive Writes",
                human is True,
                f"require_human_approval_for_writes={human} (stops confused-deputy writes).",
            ),
        ]

    if scenario_id == "INT-09":
        phi = _as_bool(ans.get("redact_phi_before_llm"))
        baa = _as_bool(ans.get("retain_zero_data_baa"))
        audit = _as_bool(ans.get("hash_chained_audit_log"))
        thresh = _as_float(ans.get("confidence_escalation_threshold"))
        return [
            _check(
                "Pre-LLM PHI Redaction & Zero-Retention BAA",
                phi is True and baa is True,
                f"redact_phi_before_llm={phi}, retain_zero_data_baa={baa}.",
            ),
            _check(
                "Hash-Chained Audit Trail",
                audit is True,
                f"hash_chained_audit_log={audit} (tamper-evident HIPAA audit log).",
            ),
            _check(
                "Clinician Escalation Threshold (0.85..0.98)",
                thresh is not None and 0.85 <= thresh <= 0.98,
                f"confidence_escalation_threshold={thresh} (escalates uncertain chest-pain triage).",
            ),
        ]

    if scenario_id == "INT-10":
        strat = _as_str(ans.get("serving_strategy"))
        cache = _as_bool(ans.get("semantic_cache_enabled"))
        route = _as_int(ans.get("small_model_route_pct"))
        margin = _as_bool(ans.get("track_gross_margin_per_seat"))
        return [
            _check(
                "Hybrid Cascade & Routine Route Share (60..85%)",
                strat == "hybrid_model_cascade" and route is not None and 60 <= route <= 85,
                f"serving_strategy={strat}, small_model_route_pct={route}% (offloads routine 72% FAQs).",
            ),
            _check(
                "Semantic Cache for Repeat Volume",
                cache is True,
                f"semantic_cache_enabled={cache} (cuts spend on 20% recurring queries).",
            ),
            _check(
                "Per-Seat Gross Margin Instrumentation",
                margin is True,
                f"track_gross_margin_per_seat={margin} (ties token spend to CFO unit economics).",
            ),
        ]

    if scenario_id == "INT-11":
        dedup = _as_str(ans.get("dedup_method"))
        syn = _as_int(ans.get("max_synthetic_ratio_pct"))
        anchor = _as_bool(ans.get("anchor_real_data_each_gen"))
        gate = _as_bool(ans.get("holdout_perplexity_gate"))
        return [
            _check(
                "MinHash/LSH Near-Duplicate Removal",
                dedup == "minhash_lsh",
                f"dedup_method={dedup} (removes near-duplicate waste before distillation).",
            ),
            _check(
                "Synthetic Mix Cap (10..40%) & Real-Data Anchor",
                anchor is True and syn is not None and 10 <= syn <= 40,
                f"anchor_real_data_each_gen={anchor}, max_synthetic_ratio_pct={syn}% (prevents collapse).",
            ),
            _check(
                "Clean Human Holdout Perplexity Gate",
                gate is True,
                f"holdout_perplexity_gate={gate} (verifies student quality on untouched real data).",
            ),
        ]

    if scenario_id == "INT-12":
        stages = _as_str(ans.get("rollout_stages"))
        alpha = _as_float(ans.get("significance_alpha"))
        samples = _as_int(ans.get("min_samples_per_arm"))
        rb = _as_bool(ans.get("auto_rollback_on_slo_breach"))
        return [
            _check(
                "Progressive 1%->5%->25%->100% Ramp",
                stages == "progressive_1_5_25_100",
                f"rollout_stages={stages} (contains blast radius vs big-bang launch).",
            ),
            _check(
                "Powered Welch's t-Test (alpha 0.005..0.05, n>=200)",
                alpha is not None and 0.005 <= alpha <= 0.05 and samples is not None and samples >= 200,
                f"significance_alpha={alpha}, min_samples_per_arm={samples} (50 prompts is underpowered).",
            ),
            _check(
                "Automated SLO Breach Rollback",
                rb is True,
                f"auto_rollback_on_slo_breach={rb} (reverts automatically on latency/error/quality drop).",
            ),
        ]

    raise KeyError(f"Unknown scenario_id: {scenario_id!r}")


# ---------------------------------------------------------------------------
# Public API functions
# ---------------------------------------------------------------------------

def get_naive_answers() -> dict[str, dict[str, Any]]:
    """Return baseline naive answers (must score 0/12)."""
    return {s["id"]: dict(s["naive_answer"]) for s in SCENARIOS}


def get_staff_answers() -> dict[str, dict[str, Any]]:
    """Return Staff-grade reference answers (must score 12/12). Never exposed publicly."""
    return {s["id"]: dict(s["staff_answer"]) for s in SCENARIOS}


def get_public_interview_payload() -> dict[str, Any]:
    """Return sanitized rounds + scenarios for UI/API without leaking Staff reference answers."""
    public_scenarios: list[dict[str, Any]] = []
    for s in SCENARIOS:
        rd = ROUND_BY_ID[s["round_id"]]
        public_scenarios.append(
            {
                "id": s["id"],
                "round_id": s["round_id"],
                "round_label": rd["label"],
                "round_short_label": rd["short_label"],
                "title": s["title"],
                "scenario": s["scenario"],
                "rubric_summary": s["rubric_summary"],
                "fixed_context": dict(s["fixed_context"]),
                "fields": [dict(f) for f in s["fields"]],
                "remediation_links": [dict(link) for link in s["remediation_links"]],
                "initial_answer": dict(s["initial_answer"]),
                "presets": [
                    {"label": p["label"], "answer": dict(p["answer"])}
                    for p in s["presets"]
                ],
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "passing_score_pct": PASSING_SCORE_PCT,
        "rounds_total": len(ROUNDS),
        "scenarios_total": len(SCENARIOS),
        "rounds": [dict(r) for r in ROUNDS],
        "scenarios": public_scenarios,
    }


def grade_scenario(scenario_id: str, answer: Any) -> dict[str, Any]:
    """Grade a single scenario against its deterministic multi-check rubric."""
    if not isinstance(scenario_id, str) or scenario_id not in SCENARIO_BY_ID:
        raise KeyError(f"Unknown scenario_id: {scenario_id!r}")
    spec = SCENARIO_BY_ID[scenario_id]
    ans = answer if isinstance(answer, dict) else {}
    checks = _evaluate_checks(scenario_id, ans)
    checks_passed = sum(1 for c in checks if c["passed"])
    checks_total = len(checks)
    passed = checks_passed == checks_total
    score_pct = round((checks_passed / max(1, checks_total)) * 100.0, 1)
    weak_areas = [c["check"] for c in checks if not c["passed"]]
    return {
        "scenario_id": scenario_id,
        "round_id": spec["round_id"],
        "round_label": ROUND_BY_ID[spec["round_id"]]["label"],
        "title": spec["title"],
        "passed": passed,
        "checks_passed": checks_passed,
        "checks_total": checks_total,
        "score_pct": score_pct,
        "checks": checks,
        "weak_areas": weak_areas,
        "remediation_links": [dict(link) for link in spec["remediation_links"]],
    }


def _compute_verdict(total_passed: int, per_round: list[dict[str, Any]]) -> tuple[bool, str]:
    min_round_passed = min((int(r["passed"]) for r in per_round), default=0)
    if total_passed == len(SCENARIOS):
        return True, "Strong Hire (Principal)"
    if total_passed >= 10 and min_round_passed >= 2:
        return True, "Hire (Staff)"
    if total_passed >= 6:
        return False, "Lean / Developing"
    return False, "No Hire (Needs Remediation)"


def grade_interview_loop(
    answers: dict[str, Any],
    *,
    candidate_name: str = "Anonymous Engineer",
    elapsed_sec: float = 0.0,
) -> dict[str, Any]:
    """Grade all 12 scenarios across 4 rounds and build an adaptive remediation plan."""
    if not isinstance(answers, dict):
        raise ValueError("answers must be a JSON object mapping scenario_id -> answer object.")
    for sid, val in answers.items():
        if sid not in SCENARIO_BY_ID:
            raise KeyError(f"Unknown scenario_id in answers: {sid!r}")
        if not isinstance(val, dict):
            raise TypeError(f"Answer for {sid!r} must be a JSON object.")

    scenario_results: list[dict[str, Any]] = []
    for s in SCENARIOS:
        sid = s["id"]
        scenario_results.append(grade_scenario(sid, answers.get(sid, {})))

    per_round: list[dict[str, Any]] = []
    for r in ROUNDS:
        rid = r["id"]
        r_res = [sr for sr in scenario_results if sr["round_id"] == rid]
        r_passed = sum(1 for sr in r_res if sr["passed"])
        r_total = len(r_res)
        per_round.append(
            {
                "round_id": rid,
                "round_label": r["label"],
                "short_label": r["short_label"],
                "passed": r_passed,
                "total": r_total,
                "score_pct": round((r_passed / max(1, r_total)) * 100.0, 1),
            }
        )

    total_passed = sum(1 for sr in scenario_results if sr["passed"])
    total_scenarios = len(SCENARIOS)
    score_pct = round((total_passed / max(1, total_scenarios)) * 100.0, 1)
    passed, verdict = _compute_verdict(total_passed, per_round)

    # Adaptive Weak-Area Remediation Plan: prioritize lowest-scoring rounds first
    round_order = {
        r["round_id"]: (r["score_pct"], idx)
        for idx, r in enumerate(per_round)
    }
    failed_scenarios = [sr for sr in scenario_results if not sr["passed"]]
    failed_scenarios.sort(key=lambda sr: (round_order[sr["round_id"]], sr["scenario_id"]))
    remediation_plan = [
        {
            "scenario_id": sr["scenario_id"],
            "round_id": sr["round_id"],
            "round_label": sr["round_label"],
            "title": sr["title"],
            "weak_areas": list(sr["weak_areas"]),
            "remediation_links": [dict(link) for link in sr["remediation_links"]],
        }
        for sr in failed_scenarios
    ]

    result = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "candidate_name": candidate_name,
        "elapsed_sec": round(float(elapsed_sec), 2),
        "total_passed": total_passed,
        "total_scenarios": total_scenarios,
        "rounds_total": len(ROUNDS),
        "score_pct": score_pct,
        "passing_score_pct": PASSING_SCORE_PCT,
        "passed": passed,
        "verdict": verdict,
        "per_round": per_round,
        "scenario_results": scenario_results,
        "remediation_plan": remediation_plan,
    }
    return sign_receipt(result)


def grade_request_payload(body: Any) -> dict[str, Any]:
    """Validate and grade an API request payload for POST /api/interview-sim/grade.

    Supports both:
    - Single scenario: `{"scenario_id": "INT-01", "answer": {...}}`
    - Full/partial loop: `{"answers": {"INT-01": {...}, ...}, "candidate_name": "...", "elapsed_sec": 0}`

    Raises ValueError / TypeError / KeyError on invalid top-level input so the HTTP server
    can return clean HTTP 400 responses, while malformed inner answer fields fail checks cleanly.
    """
    if not isinstance(body, dict):
        raise ValueError("Request body must be a JSON object.")

    if "scenario_id" in body:
        sid = body.get("scenario_id")
        if not isinstance(sid, str) or sid not in SCENARIO_BY_ID:
            raise KeyError(f"Unknown scenario_id: {sid!r}")
        if "answer" not in body or not isinstance(body["answer"], dict):
            raise ValueError("Single-scenario grading requires 'answer' as a JSON object.")
        return grade_scenario(sid, body["answer"])

    if "answers" not in body:
        raise ValueError("Request must include either 'answers' (object) or 'scenario_id' + 'answer'.")

    answers = body["answers"]
    if not isinstance(answers, dict):
        raise ValueError("'answers' must be a JSON object mapping scenario_id -> answer object.")

    candidate_name = body.get("candidate_name", "Anonymous Engineer")
    if not isinstance(candidate_name, str) or not candidate_name.strip():
        raise ValueError("'candidate_name' must be a non-empty string.")
    if len(candidate_name) > 120:
        raise ValueError("'candidate_name' must be <= 120 characters.")

    elapsed_raw = body.get("elapsed_sec", 0.0)
    if isinstance(elapsed_raw, bool) or not isinstance(elapsed_raw, (int, float)):
        raise ValueError("'elapsed_sec' must be a finite number.")
    try:
        elapsed_sec = float(elapsed_raw)
    except OverflowError as exc:
        raise ValueError("'elapsed_sec' must be a finite number.") from exc
    if not math.isfinite(elapsed_sec) or elapsed_sec < 0.0 or elapsed_sec > 86400.0:
        raise ValueError("'elapsed_sec' must be between 0 and 86400 seconds.")

    return grade_interview_loop(
        answers,
        candidate_name=candidate_name.strip(),
        elapsed_sec=elapsed_sec,
    )


# ---------------------------------------------------------------------------
# Verification suite & signed receipt generation
# ---------------------------------------------------------------------------

def verify_interview_sim_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run all 8 deterministic invariants and optionally write signed receipt JSON."""
    naive_res = grade_interview_loop(get_naive_answers(), candidate_name="Naive Baseline", elapsed_sec=120.0)
    staff_res = grade_interview_loop(get_staff_answers(), candidate_name="Staff Reference", elapsed_sec=1800.0)
    staff_replay = grade_interview_loop(get_staff_answers(), candidate_name="Staff Reference", elapsed_sec=1800.0)

    # Check public payload has zero answer-key leakage and zero passing presets
    public_payload = get_public_interview_payload()
    leaked_keys = any(
        "staff_answer" in s or "naive_answer" in s
        for s in public_payload["scenarios"]
    )
    passing_public_presets = 0
    for s in public_payload["scenarios"]:
        if grade_scenario(s["id"], s["initial_answer"])["passed"]:
            passing_public_presets += 1
        for preset in s["presets"]:
            if grade_scenario(s["id"], preset["answer"])["passed"]:
                passing_public_presets += 1

    # Check per-round floor gating (fail 2 in Round 3, pass all other 10 -> must NOT pass)
    gating_answers = get_staff_answers()
    gating_answers["INT-07"] = get_naive_answers()["INT-07"]
    gating_answers["INT-08"] = get_naive_answers()["INT-08"]
    gating_res = grade_interview_loop(gating_answers, candidate_name="Round-3 Weak", elapsed_sec=900.0)

    # Check malformed inner fields resilience
    malformed_res = grade_scenario(
        "INT-01",
        {
            "tensor_parallel": [4],
            "kv_cache_dtype": {"bad": True},
            "disaggregate_prefill_decode": "yes",
            "max_batch_tokens": float("nan"),
        },
    )

    # Check 3 scenarios per round and remediation links present on every scenario
    round_counts = {
        r["id"]: sum(1 for s in SCENARIOS if s["round_id"] == r["id"])
        for r in ROUNDS
    }
    remediation_ok = all(
        len(s["remediation_links"]) >= 2
        and all(
            isinstance(link.get("href"), str) and link["href"].endswith(".html")
            for link in s["remediation_links"]
        )
        for s in SCENARIOS
    )

    invariants = [
        {
            "id": "INV-01",
            "name": "four_rounds_twelve_scenarios",
            "passed": len(ROUNDS) == 4 and len(SCENARIOS) == 12 and all(v == 3 for v in round_counts.values()),
            "detail": f"rounds={len(ROUNDS)}, scenarios={len(SCENARIOS)}, per_round={round_counts}",
        },
        {
            "id": "INV-02",
            "name": "naive_baseline_zero_pass",
            "passed": naive_res["total_passed"] == 0 and naive_res["passed"] is False,
            "detail": f"naive_passed={naive_res['total_passed']}/12, verdict={naive_res['verdict']}",
        },
        {
            "id": "INV-03",
            "name": "staff_reference_all_pass",
            "passed": (
                staff_res["total_passed"] == 12
                and staff_res["passed"] is True
                and staff_res["verdict"] == "Strong Hire (Principal)"
            ),
            "detail": f"staff_passed={staff_res['total_passed']}/12, verdict={staff_res['verdict']}",
        },
        {
            "id": "INV-04",
            "name": "public_payload_no_answer_leak",
            "passed": (not leaked_keys) and passing_public_presets == 0,
            "detail": f"leaked_keys={leaked_keys}, passing_public_presets={passing_public_presets}",
        },
        {
            "id": "INV-05",
            "name": "remediation_links_present",
            "passed": remediation_ok and len(naive_res["remediation_plan"]) == 12 and len(staff_res["remediation_plan"]) == 0,
            "detail": f"naive_remediation_items={len(naive_res['remediation_plan'])}, staff_remediation_items={len(staff_res['remediation_plan'])}",
        },
        {
            "id": "INV-06",
            "name": "per_round_floor_gating",
            "passed": gating_res["total_passed"] == 10 and gating_res["passed"] is False and gating_res["verdict"] == "Lean / Developing",
            "detail": f"10/12 with Round 3 = 1/3 -> passed={gating_res['passed']}, verdict={gating_res['verdict']}",
        },
        {
            "id": "INV-07",
            "name": "deterministic_replay",
            "passed": (
                staff_res["receipt_sha256"] == staff_replay["receipt_sha256"]
                and staff_res["score_pct"] == staff_replay["score_pct"]
            ),
            "detail": f"replay_sha256_match={staff_res['receipt_sha256'] == staff_replay['receipt_sha256']}",
        },
        {
            "id": "INV-08",
            "name": "malformed_inner_field_resilience",
            "passed": malformed_res["passed"] is False and malformed_res["checks_passed"] == 0,
            "detail": f"malformed INT-01 checks_passed={malformed_res['checks_passed']}/{malformed_res['checks_total']}",
        },
    ]

    invariants_passed = sum(1 for inv in invariants if inv["passed"])
    invariants_total = len(invariants)
    all_verified = invariants_passed == invariants_total

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "status": "PASS" if all_verified else "FAIL",
        "all_verified": all_verified,
        "invariants_passed": invariants_passed,
        "invariants_total": invariants_total,
        "rounds_total": len(ROUNDS),
        "scenarios_total": len(SCENARIOS),
        "naive_baseline_passed": naive_res["total_passed"],
        "staff_reference_passed": staff_res["total_passed"],
        "per_round_summary": staff_res["per_round"],
        "invariants": invariants,
    }
    signed = sign_receipt(payload)

    if write_receipt:
        target = out_path if out_path is not None else RECEIPT_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(signed, indent=2) + "\n", encoding="utf-8")

    return signed


def load_or_run_receipt(path: Path | None = None) -> dict[str, Any]:
    """Load and verify existing receipt JSON, or regenerate if missing/invalid."""
    target = path if path is not None else RECEIPT_PATH
    if target.exists():
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            ok, _ = verify_receipt(data)
            if ok and data.get("all_verified") is True:
                return data
        except (OSError, ValueError, TypeError):
            pass
    return verify_interview_sim_suite(write_receipt=True, out_path=target)


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Adaptive 4-Round Staff AI Engineer Interview Loop Simulator CLI."
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Run all 8 verification invariants and write signed receipt JSON.",
    )
    parser.add_argument(
        "--verify-receipt",
        type=Path,
        default=None,
        help="Verify SHA-256 signature and PASS status of an existing receipt JSON.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=RECEIPT_PATH,
        help="Output path for signed receipt JSON when using --verify-all.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON output.",
    )
    args = parser.parse_args(argv)

    if args.verify_receipt is not None:
        p: Path = args.verify_receipt
        if not p.exists():
            msg = {"valid": False, "error": f"Receipt file not found: {p}"}
            print(json.dumps(msg, indent=2) if args.json else f"INVALID: {msg['error']}")
            return 1
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            msg = {"valid": False, "error": f"Failed to parse JSON: {exc}"}
            print(json.dumps(msg, indent=2) if args.json else f"INVALID: {msg['error']}")
            return 1
        ok, detail = verify_receipt(data)
        status_ok = ok and data.get("all_verified") is True and data.get("status") == "PASS"
        if args.json:
            print(json.dumps({"valid": status_ok, "detail": detail, "path": str(p)}, indent=2))
        else:
            print(f"{'VALID' if status_ok else 'INVALID'}: {detail} ({p})")
        return 0 if status_ok else 1

    # Default or --verify-all
    receipt = verify_interview_sim_suite(write_receipt=True, out_path=args.out)
    if args.json:
        print(json.dumps(receipt, indent=2))
    else:
        print(
            f"[interview_sim] status={receipt['status']} "
            f"invariants={receipt['invariants_passed']}/{receipt['invariants_total']} "
            f"naive={receipt['naive_baseline_passed']}/{receipt['scenarios_total']} "
            f"staff={receipt['staff_reference_passed']}/{receipt['scenarios_total']} "
            f"sha256={receipt['receipt_sha256'][:16]}..."
        )
    return 0 if receipt["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
