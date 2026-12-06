"""Staff AI System Design Simulator (Track 2).

Deterministic physics and economics simulator for 6 Staff/Principal AI system
design challenges (DS-01 through DS-06):
  - DS-01: 10K QPS Multi-Tenant RAG
  - DS-02: Sub-300ms Voice Agent
  - DS-03: Air-Gapped Clinical Copilot
  - DS-04: 1M-Doc Legal Citation Engine
  - DS-05: Autonomous Code-Review Fleet
  - DS-06: Edge Robotics VLA Controller

Computes VRAM & KV-cache memory ceilings, p50/p99 latency with M/M/1 queueing,
GPU count & utilization, $/1M requests, and hard SLA/compliance pass/fail gates.
Python 3.10+ stdlib only (zero external runtime dependencies).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RECEIPT_PATH = REPO_ROOT / "experiments/results/design_studio_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "staff-ai-system-design-simulator"

GPU_CATALOG: dict[str, dict[str, Any]] = {
    "h100_80gb": {
        "label": "H100 SXM 80GB",
        "vram_gb": 80.0,
        "bw_gbps": 3350.0,
        "tflops_fp8": 1979.0,
        "hourly_usd": 3.20,
        "tdp_w": 700.0,
        "edge": False,
        "base_overhead_gb": 2.4,
    },
    "a100_80gb": {
        "label": "A100 SXM 80GB",
        "vram_gb": 80.0,
        "bw_gbps": 2039.0,
        "tflops_fp8": 624.0,
        "hourly_usd": 1.90,
        "tdp_w": 400.0,
        "edge": False,
        "base_overhead_gb": 2.2,
    },
    "l40s_48gb": {
        "label": "L40S 48GB",
        "vram_gb": 48.0,
        "bw_gbps": 864.0,
        "tflops_fp8": 733.0,
        "hourly_usd": 1.15,
        "tdp_w": 350.0,
        "edge": False,
        "base_overhead_gb": 1.8,
    },
    "l4_24gb": {
        "label": "L4 24GB",
        "vram_gb": 24.0,
        "bw_gbps": 300.0,
        "tflops_fp8": 242.0,
        "hourly_usd": 0.65,
        "tdp_w": 72.0,
        "edge": False,
        "base_overhead_gb": 1.4,
    },
    "orin_agx_64gb": {
        "label": "Jetson Orin AGX 64GB",
        "vram_gb": 64.0,
        "bw_gbps": 204.0,
        "tflops_fp8": 138.0,
        "hourly_usd": 0.18,
        "tdp_w": 60.0,
        "edge": True,
        "base_overhead_gb": 1.2,
    },
    "orin_nx_16gb": {
        "label": "Jetson Orin NX 16GB",
        "vram_gb": 16.0,
        "bw_gbps": 102.0,
        "tflops_fp8": 50.0,
        "hourly_usd": 0.08,
        "tdp_w": 25.0,
        "edge": True,
        "base_overhead_gb": 0.9,
    },
}

MODEL_CATALOG: dict[str, dict[str, Any]] = {
    "vla_3b": {
        "label": "3B Edge VLA",
        "params_b": 3.0,
        "layers": 24,
        "kv_heads": 4,
        "head_dim": 128,
    },
    "llama_8b": {
        "label": "8B Dense (GQA)",
        "params_b": 8.0,
        "layers": 32,
        "kv_heads": 8,
        "head_dim": 128,
    },
    "qwen_14b": {
        "label": "14B Dense (GQA)",
        "params_b": 14.0,
        "layers": 40,
        "kv_heads": 8,
        "head_dim": 128,
    },
    "coder_32b": {
        "label": "32B Reasoning/Code",
        "params_b": 32.0,
        "layers": 64,
        "kv_heads": 8,
        "head_dim": 128,
    },
    "llama_70b": {
        "label": "70B Frontier Dense",
        "params_b": 70.0,
        "layers": 80,
        "kv_heads": 8,
        "head_dim": 128,
    },
}

PRECISION_CATALOG: dict[str, dict[str, Any]] = {
    "fp16": {
        "label": "FP16 (2.0 B/param)",
        "weight_bytes": 2.0,
        "compute_mult": 0.50,
    },
    "fp8": {
        "label": "FP8 (1.0 B/param)",
        "weight_bytes": 1.0,
        "compute_mult": 1.00,
    },
    "int8": {
        "label": "INT8 (1.0 B/param)",
        "weight_bytes": 1.0,
        "compute_mult": 0.92,
    },
    "int4": {
        "label": "INT4 AWQ (0.55 B/param)",
        "weight_bytes": 0.55,
        "compute_mult": 0.88,
    },
}

CHALLENGES: list[dict[str, Any]] = [
    {
        "id": "DS-01",
        "title": "10K QPS Multi-Tenant RAG",
        "domain": "High-Throughput Multi-Tenant Retrieval",
        "scenario_brief": (
            "Serve 10,000 QPS of enterprise RAG queries across 400 isolated tenants "
            "with 2,048 prompt tokens and 180 output tokens under a strict 450 ms p99 "
            "and $180/1M requests budget."
        ),
        "workload": {
            "target_qps": 10000.0,
            "prompt_tokens": 2048,
            "output_tokens": 180,
            "cache_bypass_factor": 0.50,
            "infra_fixed_hourly_usd": 18.0,
            "base_pipeline_ms": 18.0,
            "tail_jitter_ms": 18.0,
        },
        "sla_targets": {
            "max_p99_ms": 450.0,
            "max_vram_ratio": 0.85,
            "max_util_pct": 85.0,
            "max_cost_per_1m_usd": 180.0,
            "min_cache_hit_pct": 35.0,
            "require_tenant_isolation": True,
        },
        "controls": [
            {"key": "gpu", "label": "GPU Hardware", "type": "select", "options": ["h100_80gb", "a100_80gb", "l40s_48gb", "l4_24gb"]},
            {"key": "model", "label": "Model Family", "type": "select", "options": ["llama_8b", "qwen_14b", "coder_32b", "llama_70b"]},
            {"key": "precision", "label": "Weight Precision", "type": "select", "options": ["fp16", "fp8", "int8", "int4"]},
            {"key": "kv_bytes", "label": "KV-Cache Precision", "type": "select_num", "options": [{"value": 2.0, "label": "FP16 (2 B)"}, {"value": 1.0, "label": "FP8 (1 B)"}]},
            {"key": "tp_degree", "label": "Tensor Parallel (TP)", "type": "range", "min": 1, "max": 8, "step": 1},
            {"key": "batch_size", "label": "Max Batch Size", "type": "range", "min": 1, "max": 64, "step": 1},
            {"key": "cache_hit_pct", "label": "Prefix/Semantic Cache Hit %", "type": "range", "min": 0, "max": 80, "step": 5},
            {"key": "target_util_pct", "label": "Target Fleet Utilization %", "type": "range", "min": 50, "max": 95, "step": 1},
            {"key": "continuous_batching", "label": "Continuous Batching", "type": "checkbox"},
            {"key": "speculative_decoding", "label": "Speculative Decoding", "type": "checkbox"},
            {"key": "tenant_isolation", "label": "Per-Tenant Vector & KV Isolation", "type": "checkbox"},
        ],
        "broken_config": {
            "gpu": "a100_80gb",
            "model": "llama_70b",
            "precision": "fp16",
            "kv_bytes": 2.0,
            "tp_degree": 1,
            "batch_size": 32,
            "cache_hit_pct": 0,
            "target_util_pct": 92,
            "continuous_batching": False,
            "speculative_decoding": False,
            "tenant_isolation": False,
        },
        "reference_config": {
            "gpu": "h100_80gb",
            "model": "llama_8b",
            "precision": "int4",
            "kv_bytes": 1.0,
            "tp_degree": 2,
            "batch_size": 12,
            "cache_hit_pct": 50,
            "target_util_pct": 72,
            "continuous_batching": True,
            "speculative_decoding": True,
            "tenant_isolation": True,
        },
        "architecture_notes": (
            "Quantized 8B INT4 sharded at TP=2 on H100 with FP8 KV-cache and batch=12 "
            "halves per-GPU decode bandwidth pressure, while 50% semantic/prefix caching "
            "and speculative decoding hold p99 well under 450 ms with strict per-tenant isolation."
        ),
    },
    {
        "id": "DS-02",
        "title": "Sub-300ms Voice Agent",
        "domain": "Real-Time Full-Duplex Voice",
        "scenario_brief": (
            "Deliver a 400 QPS conversational voice agent (512 prompt / 48 output tokens) "
            "meeting human turn-taking cadence: p50 <= 180 ms, p99 <= 300 ms, streaming "
            "ASR/TTS pipeline, and barge-in interruption support."
        ),
        "workload": {
            "target_qps": 400.0,
            "prompt_tokens": 512,
            "output_tokens": 48,
            "cache_bypass_factor": 0.0,
            "infra_fixed_hourly_usd": 8.0,
            "base_pipeline_ms": 0.0,
            "tail_jitter_ms": 14.0,
        },
        "sla_targets": {
            "max_p50_ms": 180.0,
            "max_p99_ms": 300.0,
            "max_vram_ratio": 0.85,
            "max_util_pct": 80.0,
            "max_cost_per_1m_usd": 120.0,
            "require_streaming_asr_tts": True,
            "require_barge_in_enabled": True,
        },
        "controls": [
            {"key": "gpu", "label": "GPU Hardware", "type": "select", "options": ["h100_80gb", "a100_80gb", "l40s_48gb", "l4_24gb"]},
            {"key": "model", "label": "Model Family", "type": "select", "options": ["llama_8b", "qwen_14b", "llama_70b"]},
            {"key": "precision", "label": "Weight Precision", "type": "select", "options": ["fp16", "fp8", "int8", "int4"]},
            {"key": "kv_bytes", "label": "KV-Cache Precision", "type": "select_num", "options": [{"value": 2.0, "label": "FP16 (2 B)"}, {"value": 1.0, "label": "FP8 (1 B)"}]},
            {"key": "tp_degree", "label": "Tensor Parallel (TP)", "type": "range", "min": 1, "max": 4, "step": 1},
            {"key": "batch_size", "label": "Max Batch Size", "type": "range", "min": 1, "max": 32, "step": 1},
            {"key": "cache_hit_pct", "label": "System Prompt Prefix Cache %", "type": "range", "min": 0, "max": 80, "step": 5},
            {"key": "target_util_pct", "label": "Target Fleet Utilization %", "type": "range", "min": 50, "max": 95, "step": 1},
            {"key": "continuous_batching", "label": "Continuous Batching", "type": "checkbox"},
            {"key": "speculative_decoding", "label": "Speculative Decoding", "type": "checkbox"},
            {"key": "streaming_asr_tts", "label": "Streaming ASR + Chunked TTS", "type": "checkbox"},
            {"key": "barge_in_enabled", "label": "VAD Barge-In Interrupt", "type": "checkbox"},
        ],
        "broken_config": {
            "gpu": "a100_80gb",
            "model": "llama_70b",
            "precision": "fp16",
            "kv_bytes": 2.0,
            "tp_degree": 1,
            "batch_size": 16,
            "cache_hit_pct": 0,
            "target_util_pct": 90,
            "continuous_batching": False,
            "speculative_decoding": False,
            "streaming_asr_tts": False,
            "barge_in_enabled": False,
        },
        "reference_config": {
            "gpu": "h100_80gb",
            "model": "llama_8b",
            "precision": "int4",
            "kv_bytes": 1.0,
            "tp_degree": 1,
            "batch_size": 8,
            "cache_hit_pct": 40,
            "target_util_pct": 70,
            "continuous_batching": True,
            "speculative_decoding": True,
            "streaming_asr_tts": True,
            "barge_in_enabled": True,
        },
        "architecture_notes": (
            "Streaming ASR+TTS eliminates the 260 ms batch transcription stall; "
            "8B INT4 on H100 with batch size 8, speculative decoding, and 70% utilization "
            "headroom achieves ~130 ms p50 and ~225 ms p99 with VAD barge-in enabled."
        ),
    },
    {
        "id": "DS-03",
        "title": "Air-Gapped Clinical Copilot",
        "domain": "Regulated On-Prem Healthcare",
        "scenario_brief": (
            "Deploy an 80 QPS clinical documentation copilot (4,096 prompt / 256 output tokens) "
            "inside a hospital air-gapped enclave: zero external egress, immutable HIPAA audit "
            "chain, mandatory clinician sign-off gate, and p99 <= 1,200 ms."
        ),
        "workload": {
            "target_qps": 80.0,
            "prompt_tokens": 4096,
            "output_tokens": 256,
            "cache_bypass_factor": 0.0,
            "infra_fixed_hourly_usd": 12.0,
            "base_pipeline_ms": 20.0,
            "tail_jitter_ms": 30.0,
        },
        "sla_targets": {
            "max_p99_ms": 1200.0,
            "max_vram_ratio": 0.85,
            "max_util_pct": 80.0,
            "max_cost_per_1m_usd": 650.0,
            "require_air_gapped_local_only": True,
            "require_hipaa_audit_chain": True,
            "require_clinician_signoff_gate": True,
        },
        "controls": [
            {"key": "gpu", "label": "On-Prem GPU Hardware", "type": "select", "options": ["h100_80gb", "a100_80gb", "l40s_48gb"]},
            {"key": "model", "label": "Clinical Model Family", "type": "select", "options": ["qwen_14b", "coder_32b", "llama_70b"]},
            {"key": "precision", "label": "Weight Precision", "type": "select", "options": ["fp16", "fp8", "int8", "int4"]},
            {"key": "kv_bytes", "label": "KV-Cache Precision", "type": "select_num", "options": [{"value": 2.0, "label": "FP16 (2 B)"}, {"value": 1.0, "label": "FP8 (1 B)"}]},
            {"key": "tp_degree", "label": "Tensor Parallel (TP)", "type": "range", "min": 1, "max": 4, "step": 1},
            {"key": "batch_size", "label": "Max Batch Size", "type": "range", "min": 1, "max": 32, "step": 1},
            {"key": "cache_hit_pct", "label": "EHR Template Prefix Cache %", "type": "range", "min": 0, "max": 70, "step": 5},
            {"key": "target_util_pct", "label": "Target Fleet Utilization %", "type": "range", "min": 50, "max": 95, "step": 1},
            {"key": "continuous_batching", "label": "Continuous Batching", "type": "checkbox"},
            {"key": "speculative_decoding", "label": "Speculative Decoding", "type": "checkbox"},
            {"key": "air_gapped_local_only", "label": "Air-Gapped Local Weights Only", "type": "checkbox"},
            {"key": "hipaa_audit_chain", "label": "SHA-256 HIPAA Audit Chain", "type": "checkbox"},
            {"key": "clinician_signoff_gate", "label": "Clinician Sign-Off Gate", "type": "checkbox"},
        ],
        "broken_config": {
            "gpu": "l40s_48gb",
            "model": "llama_70b",
            "precision": "fp16",
            "kv_bytes": 2.0,
            "tp_degree": 1,
            "batch_size": 16,
            "cache_hit_pct": 0,
            "target_util_pct": 90,
            "continuous_batching": False,
            "speculative_decoding": False,
            "air_gapped_local_only": False,
            "hipaa_audit_chain": False,
            "clinician_signoff_gate": False,
        },
        "reference_config": {
            "gpu": "h100_80gb",
            "model": "qwen_14b",
            "precision": "fp8",
            "kv_bytes": 1.0,
            "tp_degree": 2,
            "batch_size": 12,
            "cache_hit_pct": 35,
            "target_util_pct": 72,
            "continuous_batching": True,
            "speculative_decoding": True,
            "air_gapped_local_only": True,
            "hipaa_audit_chain": True,
            "clinician_signoff_gate": True,
        },
        "architecture_notes": (
            "On-prem H100 TP=2 serving 14B FP8 with FP8 KV-cache stays well below the "
            "85% VRAM cap while satisfying zero-egress air-gap policy, immutable HIPAA "
            "audit hashing, clinician sign-off gating, and sub-1200 ms p99."
        ),
    },
    {
        "id": "DS-04",
        "title": "1M-Doc Legal Citation Engine",
        "domain": "Long-Context Grounded Retrieval",
        "scenario_brief": (
            "Operate a 250 QPS legal research engine over 1M case filings with 16,384-token "
            "contexts and 320-token cited briefs: prevent KV-cache OOM, enforce cross-encoder "
            "reranking and citation abstention, and keep p99 <= 1,800 ms."
        ),
        "workload": {
            "target_qps": 250.0,
            "prompt_tokens": 16384,
            "output_tokens": 320,
            "cache_bypass_factor": 0.20,
            "infra_fixed_hourly_usd": 24.0,
            "base_pipeline_ms": 25.0,
            "tail_jitter_ms": 40.0,
        },
        "sla_targets": {
            "max_p99_ms": 1800.0,
            "max_vram_ratio": 0.85,
            "max_util_pct": 85.0,
            "max_cost_per_1m_usd": 900.0,
            "max_kv_bytes": 1.0,
            "require_reranker_enabled": True,
            "require_citation_abstention_gate": True,
        },
        "controls": [
            {"key": "gpu", "label": "GPU Hardware", "type": "select", "options": ["h100_80gb", "a100_80gb", "l40s_48gb"]},
            {"key": "model", "label": "Model Family", "type": "select", "options": ["llama_8b", "qwen_14b", "coder_32b", "llama_70b"]},
            {"key": "precision", "label": "Weight Precision", "type": "select", "options": ["fp16", "fp8", "int8", "int4"]},
            {"key": "kv_bytes", "label": "KV-Cache Precision", "type": "select_num", "options": [{"value": 2.0, "label": "FP16 (2 B)"}, {"value": 1.0, "label": "FP8 (1 B)"}]},
            {"key": "tp_degree", "label": "Tensor Parallel (TP)", "type": "range", "min": 1, "max": 8, "step": 1},
            {"key": "batch_size", "label": "Max Batch Size", "type": "range", "min": 1, "max": 32, "step": 1},
            {"key": "cache_hit_pct", "label": "Case-Corpus Prefix Cache %", "type": "range", "min": 0, "max": 75, "step": 5},
            {"key": "target_util_pct", "label": "Target Fleet Utilization %", "type": "range", "min": 50, "max": 95, "step": 1},
            {"key": "continuous_batching", "label": "Continuous Batching", "type": "checkbox"},
            {"key": "speculative_decoding", "label": "Speculative Decoding", "type": "checkbox"},
            {"key": "reranker_enabled", "label": "Cross-Encoder Reranker", "type": "checkbox"},
            {"key": "citation_abstention_gate", "label": "Citation Abstention Verifier", "type": "checkbox"},
        ],
        "broken_config": {
            "gpu": "a100_80gb",
            "model": "llama_70b",
            "precision": "fp16",
            "kv_bytes": 2.0,
            "tp_degree": 1,
            "batch_size": 32,
            "cache_hit_pct": 0,
            "target_util_pct": 92,
            "continuous_batching": False,
            "speculative_decoding": False,
            "reranker_enabled": False,
            "citation_abstention_gate": False,
        },
        "reference_config": {
            "gpu": "h100_80gb",
            "model": "qwen_14b",
            "precision": "fp8",
            "kv_bytes": 1.0,
            "tp_degree": 2,
            "batch_size": 10,
            "cache_hit_pct": 45,
            "target_util_pct": 76,
            "continuous_batching": True,
            "speculative_decoding": True,
            "reranker_enabled": True,
            "citation_abstention_gate": True,
        },
        "architecture_notes": (
            "At 16K context, FP16 KV-cache with batch=32 exhausts 80 GB GPUs. "
            "Switching to FP8 KV-cache on TP=2 H100 with bounded batch=10 cuts KV memory "
            "below 7 GB/GPU while funding cross-encoder reranking and citation abstention."
        ),
    },
    {
        "id": "DS-05",
        "title": "Autonomous Code-Review Fleet",
        "domain": "Sandboxed Agentic Engineering",
        "scenario_brief": (
            "Run a 150 QPS autonomous PR review fleet (8,192 prompt / 400 output tokens) "
            "that enforces AST diff prefiltering, bounded agent step loops (<= 6 steps), "
            "isolated execution sandboxes, p99 <= 2,500 ms, and <= $800/1M reviews."
        ),
        "workload": {
            "target_qps": 150.0,
            "prompt_tokens": 8192,
            "output_tokens": 400,
            "cache_bypass_factor": 0.20,
            "infra_fixed_hourly_usd": 14.0,
            "base_pipeline_ms": 20.0,
            "tail_jitter_ms": 45.0,
        },
        "sla_targets": {
            "max_p99_ms": 2500.0,
            "max_vram_ratio": 0.85,
            "max_util_pct": 85.0,
            "max_cost_per_1m_usd": 800.0,
            "max_agent_steps": 6,
            "require_sandbox_isolation": True,
            "require_diff_ast_prefilter": True,
        },
        "controls": [
            {"key": "gpu", "label": "GPU Hardware", "type": "select", "options": ["h100_80gb", "a100_80gb", "l40s_48gb"]},
            {"key": "model", "label": "Code Model Family", "type": "select", "options": ["qwen_14b", "coder_32b", "llama_70b"]},
            {"key": "precision", "label": "Weight Precision", "type": "select", "options": ["fp16", "fp8", "int8", "int4"]},
            {"key": "kv_bytes", "label": "KV-Cache Precision", "type": "select_num", "options": [{"value": 2.0, "label": "FP16 (2 B)"}, {"value": 1.0, "label": "FP8 (1 B)"}]},
            {"key": "tp_degree", "label": "Tensor Parallel (TP)", "type": "range", "min": 1, "max": 4, "step": 1},
            {"key": "batch_size", "label": "Max Batch Size", "type": "range", "min": 1, "max": 32, "step": 1},
            {"key": "cache_hit_pct", "label": "Repo Prefix Cache %", "type": "range", "min": 0, "max": 75, "step": 5},
            {"key": "max_agent_steps", "label": "Max Agent Loop Steps", "type": "range", "min": 1, "max": 20, "step": 1},
            {"key": "target_util_pct", "label": "Target Fleet Utilization %", "type": "range", "min": 50, "max": 95, "step": 1},
            {"key": "continuous_batching", "label": "Continuous Batching", "type": "checkbox"},
            {"key": "speculative_decoding", "label": "Speculative Decoding", "type": "checkbox"},
            {"key": "sandbox_isolation", "label": "MicroVM Sandbox Isolation", "type": "checkbox"},
            {"key": "diff_ast_prefilter", "label": "AST Diff Prefilter", "type": "checkbox"},
        ],
        "broken_config": {
            "gpu": "a100_80gb",
            "model": "llama_70b",
            "precision": "fp16",
            "kv_bytes": 2.0,
            "tp_degree": 1,
            "batch_size": 32,
            "cache_hit_pct": 0,
            "max_agent_steps": 20,
            "target_util_pct": 92,
            "continuous_batching": False,
            "speculative_decoding": False,
            "sandbox_isolation": False,
            "diff_ast_prefilter": False,
        },
        "reference_config": {
            "gpu": "h100_80gb",
            "model": "coder_32b",
            "precision": "int4",
            "kv_bytes": 1.0,
            "tp_degree": 4,
            "batch_size": 10,
            "cache_hit_pct": 45,
            "max_agent_steps": 3,
            "target_util_pct": 74,
            "continuous_batching": True,
            "speculative_decoding": True,
            "sandbox_isolation": True,
            "diff_ast_prefilter": True,
        },
        "architecture_notes": (
            "Bounding agent loops to 3 steps and pruning unchanged files via AST diff "
            "prefiltering prevents runaway token amplification; 32B INT4 on TP=4 H100 "
            "meets sandbox isolation, sub-2500 ms p99, and cost ceilings simultaneously."
        ),
    },
    {
        "id": "DS-06",
        "title": "Edge Robotics VLA Controller",
        "domain": "Hard Real-Time Embodied Edge AI",
        "scenario_brief": (
            "Close a 20 Hz on-robot Vision-Language-Action control loop (256 prompt / "
            "16 action tokens) within a 50 ms frame budget and 60 W thermal envelope on "
            "edge silicon, enforcing hardware watchdog abort and <= 25 ms sensor freshness."
        ),
        "workload": {
            "target_qps": 20.0,
            "prompt_tokens": 256,
            "output_tokens": 16,
            "cache_bypass_factor": 0.0,
            "infra_fixed_hourly_usd": 0.05,
            "base_pipeline_ms": 2.5,
            "tail_jitter_ms": 3.0,
        },
        "sla_targets": {
            "max_p99_ms": 50.0,
            "max_vram_ratio": 0.80,
            "max_util_pct": 80.0,
            "max_cost_per_1m_usd": 20.0,
            "max_power_w": 60.0,
            "require_edge_hardware_only": True,
            "require_watchdog_safe_abort": True,
            "max_sensor_stale_ms": 25.0,
        },
        "controls": [
            {"key": "gpu", "label": "Compute Module", "type": "select", "options": ["orin_agx_64gb", "orin_nx_16gb", "l4_24gb", "h100_80gb"]},
            {"key": "model", "label": "VLA Policy Model", "type": "select", "options": ["vla_3b", "llama_8b"]},
            {"key": "precision", "label": "Weight Precision", "type": "select", "options": ["fp16", "fp8", "int8", "int4"]},
            {"key": "kv_bytes", "label": "KV-Cache Precision", "type": "select_num", "options": [{"value": 2.0, "label": "FP16 (2 B)"}, {"value": 1.0, "label": "FP8 (1 B)"}]},
            {"key": "tp_degree", "label": "Module Count (TP)", "type": "range", "min": 1, "max": 2, "step": 1},
            {"key": "batch_size", "label": "Control Batch Size", "type": "range", "min": 1, "max": 8, "step": 1},
            {"key": "cache_hit_pct", "label": "Static Prompt Prefix Cache %", "type": "range", "min": 0, "max": 60, "step": 5},
            {"key": "max_sensor_stale_ms", "label": "Max Sensor Staleness (ms)", "type": "range", "min": 5, "max": 120, "step": 5},
            {"key": "target_util_pct", "label": "Target Compute Utilization %", "type": "range", "min": 50, "max": 95, "step": 1},
            {"key": "action_chunk_head", "label": "Parallel Action-Chunk Head", "type": "checkbox"},
            {"key": "watchdog_safe_abort", "label": "Hardware Watchdog Safe-Abort", "type": "checkbox"},
        ],
        "broken_config": {
            "gpu": "h100_80gb",
            "model": "llama_8b",
            "precision": "fp16",
            "kv_bytes": 2.0,
            "tp_degree": 1,
            "batch_size": 4,
            "cache_hit_pct": 0,
            "max_sensor_stale_ms": 120,
            "target_util_pct": 92,
            "continuous_batching": False,
            "speculative_decoding": False,
            "action_chunk_head": False,
            "watchdog_safe_abort": False,
        },
        "reference_config": {
            "gpu": "orin_agx_64gb",
            "model": "vla_3b",
            "precision": "int4",
            "kv_bytes": 1.0,
            "tp_degree": 1,
            "batch_size": 1,
            "cache_hit_pct": 30,
            "max_sensor_stale_ms": 15,
            "target_util_pct": 68,
            "continuous_batching": True,
            "speculative_decoding": False,
            "action_chunk_head": True,
            "watchdog_safe_abort": True,
        },
        "architecture_notes": (
            "Jetson Orin AGX (60 W edge TDP) running a 3B INT4 VLA with a parallel "
            "action-chunk head closes the 20 Hz loop in ~38 ms p99 while enforcing "
            "15 ms sensor freshness and hardware watchdog safe-abort."
        ),
    },
]

_CHALLENGE_BY_ID: dict[str, dict[str, Any]] = {ch["id"]: ch for ch in CHALLENGES}


def list_challenges() -> list[dict[str, Any]]:
    """Return deep-copied metadata for all 6 Staff/Principal design challenges."""
    return json.loads(json.dumps(CHALLENGES))


def _check_entry(
    name: str,
    passed: bool,
    actual: str,
    target: str,
    detail: str,
) -> dict[str, Any]:
    return {
        "name": name,
        "passed": bool(passed),
        "actual": actual,
        "target": target,
        "detail": detail,
    }


def simulate_design(challenge_id: str, config: dict[str, Any]) -> dict[str, Any]:
    """Deterministically simulate physics, economics, and SLA gates for a challenge.

    The exact same equations are mirrored in scripts/design_studio_page.py for
    zero-drift parity between live Python API and static GitHub Pages mode.
    """
    if challenge_id not in _CHALLENGE_BY_ID:
        raise KeyError(f"Unknown challenge_id: {challenge_id!r}")
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")

    ch = _CHALLENGE_BY_ID[challenge_id]
    merged: dict[str, Any] = {**ch["broken_config"], **config}

    gpu_id = str(merged.get("gpu", ch["broken_config"]["gpu"]))
    if gpu_id not in GPU_CATALOG:
        raise ValueError(f"Unknown GPU id: {gpu_id!r}")
    model_id = str(merged.get("model", ch["broken_config"]["model"]))
    if model_id not in MODEL_CATALOG:
        raise ValueError(f"Unknown model id: {model_id!r}")
    prec_id = str(merged.get("precision", ch["broken_config"]["precision"]))
    if prec_id not in PRECISION_CATALOG:
        raise ValueError(f"Unknown precision id: {prec_id!r}")

    gpu = GPU_CATALOG[gpu_id]
    model = MODEL_CATALOG[model_id]
    prec = PRECISION_CATALOG[prec_id]
    workload = ch["workload"]
    sla = ch["sla_targets"]

    tp_degree = max(1, min(8, int(merged.get("tp_degree", 1))))
    batch_size = max(1, min(128, int(merged.get("batch_size", 1))))
    kv_bytes = float(merged.get("kv_bytes", 2.0))
    if not math.isfinite(kv_bytes) or kv_bytes <= 0:
        raise ValueError("kv_bytes must be a finite number > 0")
    raw_cache_hit_pct = float(merged.get("cache_hit_pct", 0.0))
    if not math.isfinite(raw_cache_hit_pct):
        raise ValueError("cache_hit_pct must be a finite number")
    cache_hit_pct = max(0.0, min(90.0, raw_cache_hit_pct))
    cache_hit_ratio = cache_hit_pct / 100.0
    raw_target_util_pct = float(merged.get("target_util_pct", 75.0))
    if not math.isfinite(raw_target_util_pct):
        raise ValueError("target_util_pct must be a finite number")
    target_util_pct = max(35.0, min(98.0, raw_target_util_pct))
    target_util = target_util_pct / 100.0
    if "max_sensor_stale_ms" in merged:
        raw_sensor_stale_ms = float(merged["max_sensor_stale_ms"])
        if not math.isfinite(raw_sensor_stale_ms) or raw_sensor_stale_ms <= 0:
            raise ValueError("max_sensor_stale_ms must be a finite number > 0")
    continuous_batching = bool(merged.get("continuous_batching", True))
    speculative_decoding = bool(merged.get("speculative_decoding", False))

    prompt_tokens = int(merged.get("prompt_tokens", workload["prompt_tokens"]))
    output_tokens = int(merged.get("output_tokens", workload["output_tokens"]))
    seq_len = int(merged.get("seq_len", prompt_tokens + output_tokens))
    if prompt_tokens <= 0 or output_tokens <= 0 or seq_len <= 0:
        raise ValueError("prompt_tokens, output_tokens, and seq_len must be > 0")

    # 1. VRAM & KV-cache memory model (per GPU)
    weights_gb_per_gpu = (model["params_b"] * prec["weight_bytes"]) / tp_degree
    kv_bytes_total = (
        2.0
        * model["layers"]
        * model["kv_heads"]
        * model["head_dim"]
        * seq_len
        * kv_bytes
        * batch_size
    )
    kv_cache_gb = (kv_bytes_total / (1024.0 ** 3)) / tp_degree
    overhead_gb = gpu["base_overhead_gb"] + 0.08 * weights_gb_per_gpu
    vram_used_gb = weights_gb_per_gpu + kv_cache_gb + overhead_gb
    vram_limit_gb = gpu["vram_gb"] * sla["max_vram_ratio"]

    # 2. Compute (prefill) & memory-bandwidth (decode) latency
    tp_eff = 1.0 if tp_degree == 1 else (tp_degree * (1.0 - 0.06 * math.log2(tp_degree)))

    eff_prompt_tokens = prompt_tokens * (1.0 - 0.75 * cache_hit_ratio)
    if challenge_id == "DS-05" and bool(merged.get("diff_ast_prefilter", False)):
        eff_prompt_tokens *= 0.55

    eff_tflops = gpu["tflops_fp8"] * prec["compute_mult"] * tp_eff
    prefill_ms = ((2.0 * model["params_b"] * eff_prompt_tokens) / (eff_tflops * 0.55)) * (
        1.0 + 0.025 * (batch_size - 1)
    )

    bytes_read_gb_per_step = weights_gb_per_gpu + 0.5 * kv_cache_gb
    step_ms = (bytes_read_gb_per_step / (gpu["bw_gbps"] * 0.72)) * 1000.0
    batch_step_mult = 1.0 + (0.012 if continuous_batching else 0.045) * (batch_size - 1)
    spec_divisor = 1.35 if speculative_decoding else 1.0

    decode_steps = float(output_tokens)
    if challenge_id == "DS-06" and bool(merged.get("action_chunk_head", False)):
        decode_steps = 1.0

    decode_ms = (decode_steps * step_ms * batch_step_mult) / spec_divisor

    # 3. Domain pipeline hops & agentic amplification
    pipeline_ms = float(workload["base_pipeline_ms"])
    tail_jitter_ms = float(workload["tail_jitter_ms"])
    extra_hourly_usd = 0.0

    if challenge_id == "DS-01":
        if bool(merged.get("tenant_isolation", False)):
            pipeline_ms += 6.0
    elif challenge_id == "DS-02":
        pipeline_ms += 45.0 if bool(merged.get("streaming_asr_tts", False)) else 260.0
        if bool(merged.get("barge_in_enabled", False)):
            pipeline_ms += 4.0
    elif challenge_id == "DS-03":
        if bool(merged.get("air_gapped_local_only", False)):
            pipeline_ms += 18.0
        if bool(merged.get("hipaa_audit_chain", False)):
            pipeline_ms += 8.0
        if bool(merged.get("clinician_signoff_gate", False)):
            pipeline_ms += 5.0
    elif challenge_id == "DS-04":
        if bool(merged.get("reranker_enabled", False)):
            pipeline_ms += 45.0
        if bool(merged.get("citation_abstention_gate", False)):
            pipeline_ms += 35.0
    elif challenge_id == "DS-05":
        agent_steps = max(1, int(merged.get("max_agent_steps", 4)))
        step_scale = 1.0 + 0.10 * (agent_steps - 1)
        prefill_ms *= step_scale
        decode_ms *= step_scale
        pipeline_ms += 25.0 * agent_steps
        if bool(merged.get("sandbox_isolation", False)):
            pipeline_ms += 30.0
            extra_hourly_usd += 10.0
        if bool(merged.get("diff_ast_prefilter", False)):
            pipeline_ms += 15.0
    elif challenge_id == "DS-06":
        sensor_stale_ms = max(1.0, float(merged.get("max_sensor_stale_ms", 15.0)))
        tail_jitter_ms += 0.15 * sensor_stale_ms
        if bool(merged.get("watchdog_safe_abort", False)):
            pipeline_ms += 1.5

    llm_ms = prefill_ms + decode_ms
    service_ms = llm_ms + pipeline_ms

    # 4. Capacity, GPU fleet sizing & utilization
    target_qps = float(workload["target_qps"])
    bypass_ratio = float(workload["cache_bypass_factor"]) * cache_hit_ratio
    effective_llm_qps = target_qps * (1.0 - bypass_ratio)
    batch_eff = 1.0 if continuous_batching else 0.65
    replica_qps = (batch_size * batch_eff) / max(0.001, llm_ms / 1000.0)

    replicas = max(1, math.ceil(effective_llm_qps / max(0.001, replica_qps * target_util)))
    gpu_count = replicas * tp_degree
    gpu_utilization_pct = min(99.9, (effective_llm_qps / max(0.001, replicas * replica_qps)) * 100.0)
    util_ratio = gpu_utilization_pct / 100.0

    # 5. M/M/1 queueing latency & p50 / p99
    queue_scale = 1.0 if challenge_id != "DS-06" else 0.12
    queue_p50_ms = 6.0 * queue_scale * (util_ratio / max(0.04, 1.0 - util_ratio))
    queue_p99_ms = 24.0 * queue_scale * (util_ratio / max(0.04, 1.0 - util_ratio))

    p50_ms = (1.0 - bypass_ratio) * (service_ms + queue_p50_ms) + bypass_ratio * 14.0
    p99_ms = service_ms * 1.10 + queue_p99_ms + tail_jitter_ms

    # 6. Economics & power
    hourly_cost_usd = gpu_count * gpu["hourly_usd"] + float(workload["infra_fixed_hourly_usd"]) + extra_hourly_usd
    requests_per_hour = target_qps * 3600.0
    cost_per_1m_usd = (hourly_cost_usd / requests_per_hour) * 1_000_000.0
    power_w_per_node = gpu["tdp_w"] * tp_degree

    metrics = {
        "p50_ms": round(p50_ms, 2),
        "p99_ms": round(p99_ms, 2),
        "vram_used_gb": round(vram_used_gb, 2),
        "vram_limit_gb": round(vram_limit_gb, 2),
        "gpu_vram_gb": round(gpu["vram_gb"], 2),
        "kv_cache_gb": round(kv_cache_gb, 2),
        "weights_gb_per_gpu": round(weights_gb_per_gpu, 2),
        "gpu_count": int(gpu_count),
        "replicas": int(replicas),
        "gpu_utilization_pct": round(gpu_utilization_pct, 2),
        "cost_per_1m_usd": round(cost_per_1m_usd, 2),
        "power_w_per_node": round(power_w_per_node, 2),
    }

    # 7. Hard SLA & compliance gates
    checks: list[dict[str, Any]] = []

    vram_ok = metrics["vram_used_gb"] <= metrics["vram_limit_gb"]
    vram_status = "Within safety envelope" if vram_ok else (
        "HARD OOM: exceeds physical GPU VRAM" if metrics["vram_used_gb"] > gpu["vram_gb"]
        else "Exceeds VRAM safety cap"
    )
    checks.append(_check_entry(
        "vram_ceiling",
        vram_ok,
        f'{metrics["vram_used_gb"]:.2f} GB',
        f'<= {metrics["vram_limit_gb"]:.2f} GB ({int(sla["max_vram_ratio"] * 100)}% of {int(gpu["vram_gb"])} GB)',
        f'{vram_status} (weights {metrics["weights_gb_per_gpu"]:.2f} GB + KV {metrics["kv_cache_gb"]:.2f} GB).',
    ))

    if "max_p50_ms" in sla:
        p50_ok = metrics["p50_ms"] <= sla["max_p50_ms"]
        checks.append(_check_entry(
            "p50_latency",
            p50_ok,
            f'{metrics["p50_ms"]:.2f} ms',
            f'<= {sla["max_p50_ms"]:.0f} ms',
            "Median turn-taking latency within budget." if p50_ok else "Median latency exceeds interactive target.",
        ))

    p99_ok = metrics["p99_ms"] <= sla["max_p99_ms"]
    checks.append(_check_entry(
        "p99_latency",
        p99_ok,
        f'{metrics["p99_ms"]:.2f} ms',
        f'<= {sla["max_p99_ms"]:.0f} ms',
        "Tail latency within SLA." if p99_ok else "p99 latency breaches SLA ceiling.",
    ))

    util_ok = metrics["gpu_utilization_pct"] <= sla["max_util_pct"]
    checks.append(_check_entry(
        "gpu_utilization",
        util_ok,
        f'{metrics["gpu_utilization_pct"]:.2f}%',
        f'<= {sla["max_util_pct"]:.0f}%',
        "Fleet utilization preserves queueing headroom." if util_ok else "Fleet saturation risks queueing collapse.",
    ))

    cost_ok = metrics["cost_per_1m_usd"] <= sla["max_cost_per_1m_usd"]
    checks.append(_check_entry(
        "cost_per_1m",
        cost_ok,
        f'${metrics["cost_per_1m_usd"]:.2f}',
        f'<= ${sla["max_cost_per_1m_usd"]:.0f}',
        "Unit economics within target budget." if cost_ok else "Cost per 1M requests exceeds budget.",
    ))

    if "min_cache_hit_pct" in sla:
        cache_ok = cache_hit_pct >= sla["min_cache_hit_pct"]
        checks.append(_check_entry(
            "prefix_cache_hit",
            cache_ok,
            f"{cache_hit_pct:.0f}%",
            f'>= {sla["min_cache_hit_pct"]:.0f}%',
            "Prefix/semantic cache offload active." if cache_ok else "Insufficient cache hit rate for 10K QPS.",
        ))

    if sla.get("require_tenant_isolation"):
        ok = bool(merged.get("tenant_isolation", False))
        checks.append(_check_entry(
            "tenant_isolation",
            ok,
            "Enabled" if ok else "Disabled",
            "Enabled",
            "Per-tenant vector namespaces and KV isolation active." if ok else "Cross-tenant retrieval/KV leakage risk.",
        ))

    if sla.get("require_streaming_asr_tts"):
        ok = bool(merged.get("streaming_asr_tts", False))
        checks.append(_check_entry(
            "streaming_asr_tts",
            ok,
            "Streaming" if ok else "Batch",
            "Streaming",
            "Incremental ASR + chunked TTS active." if ok else "Batch ASR/TTS adds 260 ms blocking stall.",
        ))

    if sla.get("require_barge_in_enabled"):
        ok = bool(merged.get("barge_in_enabled", False))
        checks.append(_check_entry(
            "barge_in_enabled",
            ok,
            "Enabled" if ok else "Disabled",
            "Enabled",
            "VAD barge-in cancellation enabled." if ok else "User interruption cannot cancel audio playback.",
        ))

    if sla.get("require_air_gapped_local_only"):
        ok = bool(merged.get("air_gapped_local_only", False))
        checks.append(_check_entry(
            "air_gapped_local_only",
            ok,
            "Local Only" if ok else "External Egress",
            "Local Only",
            "Weights and inference stay inside air-gapped enclave." if ok else "PHI egress outside hospital enclave violates policy.",
        ))

    if sla.get("require_hipaa_audit_chain"):
        ok = bool(merged.get("hipaa_audit_chain", False))
        checks.append(_check_entry(
            "hipaa_audit_chain",
            ok,
            "Active" if ok else "Missing",
            "Active",
            "Hash-chained HIPAA audit log verified." if ok else "Missing immutable HIPAA audit trail.",
        ))

    if sla.get("require_clinician_signoff_gate"):
        ok = bool(merged.get("clinician_signoff_gate", False))
        checks.append(_check_entry(
            "clinician_signoff_gate",
            ok,
            "Enforced" if ok else "Bypassed",
            "Enforced",
            "Clinician sign-off gate enforced before EHR write." if ok else "Unreviewed notes can reach EHR.",
        ))

    if "max_kv_bytes" in sla:
        ok = kv_bytes <= sla["max_kv_bytes"]
        checks.append(_check_entry(
            "kv_quantization",
            ok,
            f"{kv_bytes:.1f} B/elem",
            f'<= {sla["max_kv_bytes"]:.1f} B/elem',
            "Quantized FP8 KV-cache protects 16K context envelope." if ok else "FP16 KV-cache bloats 16K context footprint.",
        ))

    if sla.get("require_reranker_enabled"):
        ok = bool(merged.get("reranker_enabled", False))
        checks.append(_check_entry(
            "reranker_enabled",
            ok,
            "Enabled" if ok else "Disabled",
            "Enabled",
            "Cross-encoder reranker filters top-k filings." if ok else "Bi-encoder retrieval alone misses controlling precedent.",
        ))

    if sla.get("require_citation_abstention_gate"):
        ok = bool(merged.get("citation_abstention_gate", False))
        checks.append(_check_entry(
            "citation_abstention_gate",
            ok,
            "Enforced" if ok else "Disabled",
            "Enforced",
            "Unsupported legal claims trigger abstention." if ok else "Uncited legal claims can hallucinate case law.",
        ))

    if "max_agent_steps" in sla:
        agent_steps = max(1, int(merged.get("max_agent_steps", 4)))
        ok = agent_steps <= sla["max_agent_steps"]
        checks.append(_check_entry(
            "max_agent_steps",
            ok,
            f"{agent_steps} steps",
            f'<= {sla["max_agent_steps"]} steps',
            "Agent loop budget is bounded." if ok else "Unbounded agent loop risks runaway latency and spend.",
        ))

    if sla.get("require_sandbox_isolation"):
        ok = bool(merged.get("sandbox_isolation", False))
        checks.append(_check_entry(
            "sandbox_isolation",
            ok,
            "Isolated" if ok else "Unsandboxed",
            "Isolated",
            "PR code executes inside isolated microVM." if ok else "Untrusted PR code runs without sandbox isolation.",
        ))

    if sla.get("require_diff_ast_prefilter"):
        ok = bool(merged.get("diff_ast_prefilter", False))
        checks.append(_check_entry(
            "diff_ast_prefilter",
            ok,
            "Enabled" if ok else "Disabled",
            "Enabled",
            "AST prefilter prunes unchanged files before LLM context." if ok else "Full-repo prompts waste tokens and latency.",
        ))

    if "max_power_w" in sla:
        ok = metrics["power_w_per_node"] <= sla["max_power_w"]
        checks.append(_check_entry(
            "thermal_power_budget",
            ok,
            f'{metrics["power_w_per_node"]:.0f} W',
            f'<= {sla["max_power_w"]:.0f} W',
            "Compute module fits robot thermal/power envelope." if ok else "Exceeds 60 W on-robot power and thermal envelope.",
        ))

    if sla.get("require_edge_hardware_only"):
        ok = bool(gpu["edge"])
        checks.append(_check_entry(
            "edge_hardware_only",
            ok,
            gpu["label"],
            "Edge Silicon",
            "On-device edge accelerator selected." if ok else "Datacenter GPU cannot mount on edge robot chassis.",
        ))

    if sla.get("require_watchdog_safe_abort"):
        ok = bool(merged.get("watchdog_safe_abort", False))
        checks.append(_check_entry(
            "watchdog_safe_abort",
            ok,
            "Armed" if ok else "Disabled",
            "Armed",
            "Hardware E-stop watchdog armed for deadline miss." if ok else "No safe-abort watchdog if inference stalls.",
        ))

    if "max_sensor_stale_ms" in sla:
        sensor_stale_ms = float(merged.get("max_sensor_stale_ms", 15.0))
        ok = 0 < sensor_stale_ms <= sla["max_sensor_stale_ms"]
        checks.append(_check_entry(
            "sensor_freshness",
            ok,
            f"{sensor_stale_ms:.0f} ms",
            f'<= {sla["max_sensor_stale_ms"]:.0f} ms',
            "Sensor frame staleness within control margin." if ok else "Stale camera/proprioception frames destabilize control.",
        ))

    checks_passed = sum(1 for c in checks if c["passed"])
    checks_total = len(checks)
    passed = checks_passed == checks_total
    score = math.floor((checks_passed / checks_total) * 100.0 + 0.5) if checks_total else 0

    return {
        "challenge_id": ch["id"],
        "title": ch["title"],
        "passed": passed,
        "score": int(score),
        "checks_passed": checks_passed,
        "checks_total": checks_total,
        "metrics": metrics,
        "checks": checks,
        "config": merged,
        "mode": "live_python_simulator",
    }


def grade_design(
    challenge_id: str,
    config: dict[str, Any] | None = None,
    *,
    preset: str | None = None,
) -> dict[str, Any]:
    """Grade an explicit config or named preset ('broken' or 'reference')."""
    if challenge_id not in _CHALLENGE_BY_ID:
        raise KeyError(f"Unknown challenge_id: {challenge_id!r}")
    ch = _CHALLENGE_BY_ID[challenge_id]
    if preset is not None:
        if preset == "broken":
            selected = dict(ch["broken_config"])
        elif preset == "reference":
            selected = dict(ch["reference_config"])
        else:
            raise ValueError(f"Unknown preset: {preset!r} (expected 'broken' or 'reference')")
        if config:
            selected.update(config)
        return simulate_design(challenge_id, selected)
    return simulate_design(challenge_id, config if config is not None else dict(ch["broken_config"]))


def sign_receipt(receipt_body: dict[str, Any]) -> dict[str, Any]:
    """Compute canonical SHA-256 digest over receipt_body excluding receipt_sha256."""
    clean = {k: v for k, v in receipt_body.items() if k != "receipt_sha256"}
    digest = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return {**clean, "receipt_sha256": digest}


def verify_receipt(receipt: dict[str, Any]) -> bool:
    """Verify canonical SHA-256 signature of a design studio receipt."""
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


def verify_design_studio_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Verify all 6 broken baselines fail (0/6) and all 6 references pass (6/6)."""
    rows: list[dict[str, Any]] = []
    broken_passed = 0
    reference_passed = 0

    for ch in CHALLENGES:
        cid = ch["id"]
        broken_res = grade_design(cid, preset="broken")
        ref_res = grade_design(cid, preset="reference")

        if broken_res["passed"]:
            broken_passed += 1
        if ref_res["passed"]:
            reference_passed += 1

        broken_failed_as_expected = not broken_res["passed"]
        ref_ok = bool(ref_res["passed"])
        rows.append({
            "challenge_id": cid,
            "title": ch["title"],
            "broken_passed": broken_res["passed"],
            "broken_failed_as_expected": broken_failed_as_expected,
            "broken_failed_checks": [c["name"] for c in broken_res["checks"] if not c["passed"]],
            "reference_passed": ref_ok,
            "reference_score": ref_res["score"],
            "reference_metrics": ref_res["metrics"],
            "verified": broken_failed_as_expected and ref_ok,
        })

    all_verified = (
        broken_passed == 0
        and reference_passed == len(CHALLENGES)
        and all(r["verified"] for r in rows)
    )

    body = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "challenges_total": len(CHALLENGES),
        "broken_passed": broken_passed,
        "reference_passed": reference_passed,
        "all_verified": all_verified,
        "challenges": rows,
    }
    signed = sign_receipt(body)

    if write_receipt:
        target = out_path or RECEIPT_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(signed, indent=2) + "\n", encoding="utf-8")

    return signed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Staff AI System Design Simulator CLI")
    parser.add_argument("--verify-all", action="store_true", help="Verify all 6 challenges (broken 0/6, reference 6/6) and emit signed receipt")
    parser.add_argument("--list", action="store_true", help="Print JSON catalog of all 6 challenges")
    parser.add_argument("--verify-receipt", metavar="PATH", help="Verify SHA-256 signature and status of a receipt JSON file")
    parser.add_argument("--out", metavar="PATH", help="Optional output path for --verify-all receipt")
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps({"challenges": list_challenges(), "gpu_catalog": GPU_CATALOG}, indent=2))
        return 0

    if args.verify_receipt:
        p = Path(args.verify_receipt)
        if not p.exists():
            print(f"Design Studio Receipt FAIL: file not found: {p}")
            return 1
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(f"Design Studio Receipt FAIL: invalid JSON ({type(exc).__name__}): {p}")
            return 1
        if not isinstance(data, dict):
            print(f"Design Studio Receipt FAIL: expected JSON object: {p}")
            return 1
        sig_ok = verify_receipt(data)
        verified_ok = bool(data.get("all_verified"))
        if sig_ok and verified_ok:
            print(
                f"Design Studio Receipt PASS: {data.get('broken_passed')}/{data.get('challenges_total')} broken pass, "
                f"{data.get('reference_passed')}/{data.get('challenges_total')} reference pass | "
                f"receipt={data['receipt_sha256'][:16]}"
            )
            return 0
        print(f"Design Studio Receipt FAIL: sig_ok={sig_ok}, all_verified={verified_ok}")
        return 1

    if args.verify_all:
        out_path = Path(args.out) if args.out else None
        receipt = verify_design_studio_suite(write_receipt=True, out_path=out_path)
        status = "PASS" if receipt["all_verified"] else "FAIL"
        print(
            f"Design Studio Verify {status}: "
            f"{receipt['broken_passed']}/{receipt['challenges_total']} broken pass, "
            f"{receipt['reference_passed']}/{receipt['challenges_total']} reference pass | "
            f"receipt={receipt['receipt_sha256'][:16]}"
        )
        return 0 if receipt["all_verified"] else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
