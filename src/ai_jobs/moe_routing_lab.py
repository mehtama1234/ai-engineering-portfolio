"""Mixture-of-Experts (MoE) Routing, All-to-All Dispatch & Expert Load-Balancing Lab.

Python 3.10+ standard library only (zero external dependencies).
Deterministically models 5 MoE routing & parallelism strategies
(dense_baseline, top2_aux_loss_ep, aux_loss_free_bias_ep,
expert_choice_routing, shared_plus_routed_deepseek_ep) across 4 cluster
interconnects (nvlink5_b200_72, nvlink4_h100_8, infiniband_ndr_400g,
roce_v2_200g) and 4 workload skew profiles (balanced_pretrain,
domain_skew_code_math, multilingual_tail_burst, hot_expert_collapse).

Computes deterministic physics-grounded metrics:
  - Active vs. total parameter FLOPs ratio
  - All-to-All dispatch/combine network latency (ms) and payload volume (MB)
  - Max/mean expert load imbalance ratio (>= 1.0)
  - Dropped-token rate (%) as a function of skew and capacity factor
  - Communication-to-compute overlap (%)
  - Effective Model FLOPs Utilization (MFU %)
  - Token throughput (tok/s/GPU) across a 32-layer MoE reference stack
  - Verdict (PASS / WARN / FAIL)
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "moe_routing_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "moe-routing-alltoall-load-balance-lab"

HIDDEN_DIM = 4096
EXPERT_D_FF = 2048
BYTES_PER_ACTIVATION = 2.0  # BF16 activation dispatch/combine
SHARED_EXPERTS_COUNT = 2
REF_MOE_LAYERS = 32

STRATEGY_ORDER: tuple[str, ...] = (
    "dense_baseline",
    "top2_aux_loss_ep",
    "aux_loss_free_bias_ep",
    "expert_choice_routing",
    "shared_plus_routed_deepseek_ep",
)

STRATEGY_CATALOG: dict[str, dict[str, Any]] = {
    "dense_baseline": {
        "id": "dense_baseline",
        "name": "Dense FFN Baseline (All Params Active)",
        "short_label": "Dense FFN",
        "is_dense": True,
        "is_expert_choice": False,
        "has_shared_experts": False,
        "imbalance_damping": 0.0,
        "drop_sensitivity": 0.0,
        "comm_traffic_mult": 0.0,
        "max_overlap_cap": 0.0,
        "gemm_eff": 0.64,
        "description": "Dense SwiGLU baseline activating 100% of total FFN parameters on every token. Zero routing skew, zero token drops, and zero All-to-All network overhead, at the cost of full dense FLOPs per token.",
    },
    "top2_aux_loss_ep": {
        "id": "top2_aux_loss_ep",
        "name": "Top-2 Gating + Aux Loss (Classic EP)",
        "short_label": "Top-2 AuxLoss",
        "is_dense": False,
        "is_expert_choice": False,
        "has_shared_experts": False,
        "imbalance_damping": 0.85,
        "drop_sensitivity": 0.78,
        "comm_traffic_mult": 1.0,
        "max_overlap_cap": 0.45,
        "gemm_eff": 0.48,
        "description": "Standard GShard/Mixtral-style token-choice Top-K routing regularized by an auxiliary load-balancing loss. Prone to straggler skew and buffer overflow drops under sharp domain skew or routing collapse.",
    },
    "aux_loss_free_bias_ep": {
        "id": "aux_loss_free_bias_ep",
        "name": "Aux-Loss-Free Dynamic Bias EP",
        "short_label": "Aux-Free Bias",
        "is_dense": False,
        "is_expert_choice": False,
        "has_shared_experts": False,
        "imbalance_damping": 0.22,
        "drop_sensitivity": 0.42,
        "comm_traffic_mult": 0.94,
        "max_overlap_cap": 0.70,
        "gemm_eff": 0.52,
        "description": "Per-expert dynamic routing bias updated outside gradient descent to keep expert loads balanced without interfering with language-modeling gradients. Slashes load imbalance and token drops.",
    },
    "expert_choice_routing": {
        "id": "expert_choice_routing",
        "name": "Expert-Choice Routing (Top-C Tokens/Expert)",
        "short_label": "Expert-Choice",
        "is_dense": False,
        "is_expert_choice": True,
        "has_shared_experts": False,
        "imbalance_damping": 0.02,
        "drop_sensitivity": 0.12,
        "comm_traffic_mult": 0.96,
        "max_overlap_cap": 0.65,
        "gemm_eff": 0.54,
        "description": "Inverts dispatch so each expert selects its top-C highest-affinity tokens. Guarantees near-1.0x load balance across EP ranks while trading a small unchosen-token tail at tight capacity factors.",
    },
    "shared_plus_routed_deepseek_ep": {
        "id": "shared_plus_routed_deepseek_ep",
        "name": "Shared + Routed Experts + DualPipe EP",
        "short_label": "Shared+DualPipe",
        "is_dense": False,
        "is_expert_choice": False,
        "has_shared_experts": True,
        "imbalance_damping": 0.16,
        "drop_sensitivity": 0.34,
        "comm_traffic_mult": 0.78,
        "max_overlap_cap": 0.88,
        "gemm_eff": 0.56,
        "description": "Always-on local shared experts absorb common syntax while aux-loss-free node-limited routing dispatches fine-grained experts and overlaps All-to-All communication with DualPipe compute.",
    },
}

INTERCONNECT_ORDER: tuple[str, ...] = (
    "nvlink5_b200_72",
    "nvlink4_h100_8",
    "infiniband_ndr_400g",
    "roce_v2_200g",
)

INTERCONNECT_CATALOG: dict[str, dict[str, Any]] = {
    "nvlink5_b200_72": {
        "id": "nvlink5_b200_72",
        "name": "NVLink 5.0 GB200 NVL72 (900 GB/s Unidir)",
        "short_label": "NVLink5 NVL72",
        "intra_bw_gb_s": 900.0,
        "inter_bw_gb_s": 100.0,
        "nvlink_domain_gpus": 72,
        "base_latency_us": 0.8,
        "congestion_alpha": 0.03,
        "gpu_peak_tflops_bf16": 2250.0,
        "description": "Rack-scale 72-GPU NVLink 5.0 switch fabric (900 GB/s per-direction per GPU) keeping EP up to 64 inside a single low-latency NVLink domain.",
    },
    "nvlink4_h100_8": {
        "id": "nvlink4_h100_8",
        "name": "NVLink 4.0 H100 8-GPU Node (450 GB/s + IB)",
        "short_label": "NVLink4 8xH100",
        "intra_bw_gb_s": 450.0,
        "inter_bw_gb_s": 50.0,
        "nvlink_domain_gpus": 8,
        "base_latency_us": 1.2,
        "congestion_alpha": 0.06,
        "gpu_peak_tflops_bf16": 989.0,
        "description": "8-GPU Hopper NVLink 4.0 node (450 GB/s intra-node) that spills across 400G InfiniBand (50 GB/s) when EP degree exceeds 8 GPUs.",
    },
    "infiniband_ndr_400g": {
        "id": "infiniband_ndr_400g",
        "name": "InfiniBand NDR 400G RDMA (50 GB/s)",
        "short_label": "IB NDR 400G",
        "intra_bw_gb_s": 50.0,
        "inter_bw_gb_s": 50.0,
        "nvlink_domain_gpus": 1,
        "base_latency_us": 3.5,
        "congestion_alpha": 0.10,
        "gpu_peak_tflops_bf16": 989.0,
        "description": "Cluster-wide 400 Gb/s InfiniBand NDR RDMA fabric with hardware adaptive routing, 50 GB/s unidirectional NIC bandwidth per GPU.",
    },
    "roce_v2_200g": {
        "id": "roce_v2_200g",
        "name": "RoCEv2 200G Ethernet (25 GB/s)",
        "short_label": "RoCEv2 200G",
        "intra_bw_gb_s": 25.0,
        "inter_bw_gb_s": 25.0,
        "nvlink_domain_gpus": 1,
        "base_latency_us": 9.0,
        "congestion_alpha": 0.16,
        "gpu_peak_tflops_bf16": 989.0,
        "description": "Lossless 200 Gb/s RoCEv2 Ethernet fabric (25 GB/s per GPU) where PFC pauses and incast congestion amplify All-to-All tail latency at high EP degree.",
    },
}

SKEW_ORDER: tuple[str, ...] = (
    "balanced_pretrain",
    "domain_skew_code_math",
    "multilingual_tail_burst",
    "hot_expert_collapse",
)

SKEW_CATALOG: dict[str, dict[str, Any]] = {
    "balanced_pretrain": {
        "id": "balanced_pretrain",
        "name": "Balanced Pretrain Corpus",
        "short_label": "Balanced",
        "base_imbalance": 1.08,
        "tail_drop_factor": 0.4,
        "description": "Well-shuffled web and book pretraining batches with mild natural Zipf variation across experts.",
    },
    "domain_skew_code_math": {
        "id": "domain_skew_code_math",
        "name": "Domain Skew (Code & Math Heavy)",
        "short_label": "Code/Math Skew",
        "base_imbalance": 1.55,
        "tail_drop_factor": 1.2,
        "description": "STEM-heavy batches where syntax, symbolic math, and code experts receive ~1.5x average routing demand.",
    },
    "multilingual_tail_burst": {
        "id": "multilingual_tail_burst",
        "name": "Multilingual Long-Tail Burst",
        "short_label": "Multilingual Burst",
        "base_imbalance": 2.05,
        "tail_drop_factor": 2.1,
        "description": "Bursty non-English script batches spiking localized language experts while leaving other ranks lightly loaded.",
    },
    "hot_expert_collapse": {
        "id": "hot_expert_collapse",
        "name": "Hot-Expert Routing Collapse",
        "short_label": "Hot Collapse",
        "base_imbalance": 3.20,
        "tail_drop_factor": 3.8,
        "description": "Pathological rich-get-richer router collapse where a handful of hot experts attract >3x mean tokens, causing severe straggler stalls and token drops.",
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "strategy_id": "shared_plus_routed_deepseek_ep",
    "interconnect_id": "nvlink5_b200_72",
    "skew_profile": "domain_skew_code_math",
    "num_experts": 64,
    "active_experts_k": 2,
    "capacity_factor": 1.25,
    "ep_degree": 8,
    "tokens_per_batch": 32768,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "num_experts": (8, 256),
    "active_experts_k": (1, 8),
    "ep_degree": (1, 64),
    "tokens_per_batch": (4096, 131072),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "capacity_factor": (1.0, 2.0),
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


def list_moe_routing_catalog() -> dict[str, Any]:
    """Return deep copies of strategies, interconnects, skew profiles, orders, and defaults."""
    return {
        "strategies": copy.deepcopy(STRATEGY_CATALOG),
        "interconnects": copy.deepcopy(INTERCONNECT_CATALOG),
        "skew_profiles": copy.deepcopy(SKEW_CATALOG),
        "strategy_order": list(STRATEGY_ORDER),
        "interconnect_order": list(INTERCONNECT_ORDER),
        "skew_order": list(SKEW_ORDER),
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

    interconnect_id = raw.get("interconnect_id", DEFAULT_CONFIG["interconnect_id"])
    if not isinstance(interconnect_id, str) or interconnect_id not in INTERCONNECT_CATALOG:
        raise KeyError(
            f"Unknown interconnect_id {interconnect_id!r}. Valid: {', '.join(INTERCONNECT_CATALOG.keys())}"
        )

    skew_profile = raw.get("skew_profile", DEFAULT_CONFIG["skew_profile"])
    if not isinstance(skew_profile, str) or skew_profile not in SKEW_CATALOG:
        raise KeyError(
            f"Unknown skew_profile {skew_profile!r}. Valid: {', '.join(SKEW_CATALOG.keys())}"
        )

    cfg: dict[str, Any] = {
        "strategy_id": strategy_id,
        "interconnect_id": interconnect_id,
        "skew_profile": skew_profile,
    }

    for k, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_int(k, val, lo, hi)

    for k, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_float(k, val, lo, hi)

    return cfg


def _evaluate_single(
    strategy: dict[str, Any],
    interconnect: dict[str, Any],
    skew: dict[str, Any],
    num_experts: int,
    active_experts_k: int,
    capacity_factor: float,
    ep_degree: int,
    tokens_per_batch: int,
) -> dict[str, Any]:
    """Core deterministic physics model for one MoE FFN layer across an EP group."""
    e = float(num_experts)
    k = float(active_experts_k)
    cf = float(capacity_factor)
    ep = float(ep_degree)
    toks = float(tokens_per_batch)
    is_dense = bool(strategy["is_dense"])
    is_expert_choice = bool(strategy["is_expert_choice"])
    has_shared = bool(strategy["has_shared_experts"])

    # 1. Active vs Total Parameter FLOPs ratio
    if is_dense:
        active_flops_ratio = 1.0
        active_experts_equiv = e
    elif has_shared:
        active_flops_ratio = (k + float(SHARED_EXPERTS_COUNT)) / (e + float(SHARED_EXPERTS_COUNT))
        active_experts_equiv = k + float(SHARED_EXPERTS_COUNT)
    else:
        active_flops_ratio = k / e
        active_experts_equiv = k

    # SwiGLU FFN FLOPs per token per active expert = 6 * d_model * d_ff_expert
    active_ffn_flops_per_token = 6.0 * float(HIDDEN_DIM) * float(EXPERT_D_FF) * active_experts_equiv

    # 2. Max/mean expert load imbalance ratio (>= 1.0)
    if is_dense:
        load_imbalance_ratio = 1.0
    else:
        expert_scale = 1.0 + 0.08 * math.log2(max(e / 8.0, 1.0))
        excess = (float(skew["base_imbalance"]) - 1.0) * float(strategy["imbalance_damping"]) * expert_scale
        load_imbalance_ratio = max(1.0, 1.0 + excess)

    # 3. Dropped-token rate (%) — monotonically non-increasing in capacity_factor
    if is_dense:
        dropped_token_pct = 0.0
    elif is_expert_choice:
        # Experts never overflow, but a small unchosen-token tail shrinks as capacity_factor grows
        dropped_token_pct = min(
            25.0,
            float(skew["tail_drop_factor"]) * 0.42 * math.exp(-3.2 * (cf - 1.0)),
        )
    else:
        overflow_pct = (
            max(0.0, (load_imbalance_ratio - cf) / max(load_imbalance_ratio, 1e-9))
            * 100.0
            * float(strategy["drop_sensitivity"])
        )
        tail_pct = (
            float(skew["tail_drop_factor"])
            * float(strategy["imbalance_damping"])
            * 2.2
            * math.exp(-4.0 * (cf - 1.0))
        )
        dropped_token_pct = min(65.0, overflow_pct + tail_pct)

    # 4. All-to-All dispatch + combine network latency (ms)
    if is_dense or ep_degree <= 1:
        all_to_all_bytes_mb = 0.0
        eff_bw_gb_s = float(interconnect["intra_bw_gb_s"])
        all_to_all_ms = 0.0
    else:
        remote_frac = (ep - 1.0) / ep
        # Dispatch + combine = 2 All-to-All collectives per layer
        payload_bytes = (
            2.0
            * toks
            * k
            * float(HIDDEN_DIM)
            * float(BYTES_PER_ACTIVATION)
            * remote_frac
            * float(strategy["comm_traffic_mult"])
        )
        all_to_all_bytes_mb = payload_bytes / 1e6

        domain_gpus = float(interconnect["nvlink_domain_gpus"])
        if ep <= domain_gpus:
            intra_frac = 1.0
        elif domain_gpus <= 1.0:
            intra_frac = 0.0
        else:
            intra_frac = (domain_gpus - 1.0) / (ep - 1.0)
        inter_frac = 1.0 - intra_frac
        eff_bw_gb_s = 1.0 / (
            (intra_frac / float(interconnect["intra_bw_gb_s"]))
            + (inter_frac / float(interconnect["inter_bw_gb_s"]))
        )

        congestion_mult = 1.0 + float(interconnect["congestion_alpha"]) * math.log2(ep)
        imbalance_net_mult = 0.65 + 0.35 * load_imbalance_ratio
        bw_time_ms = (payload_bytes / (eff_bw_gb_s * 1e9)) * 1000.0 * congestion_mult * imbalance_net_mult
        startup_ms = 2.0 * (float(interconnect["base_latency_us"]) / 1000.0) * (1.0 + 0.35 * math.log2(ep))
        all_to_all_ms = bw_time_ms + startup_ms

    # 5. Compute latency, comm-compute overlap, effective MFU, and token throughput
    peak_tflops = float(interconnect["gpu_peak_tflops_bf16"])
    if is_dense:
        straggler_mult = 1.0
        router_ms = 0.0
    elif is_expert_choice:
        straggler_mult = cf
        router_ms = 0.04 + 0.0005 * e
    else:
        straggler_mult = min(cf, load_imbalance_ratio)
        router_ms = 0.04 + 0.0005 * e

    total_active_flops = toks * active_ffn_flops_per_token
    raw_compute_ms = (
        (total_active_flops * straggler_mult)
        / (peak_tflops * float(strategy["gemm_eff"]) * 1e12)
        * 1000.0
    )

    if all_to_all_ms <= 0.0:
        overlapped_ms = 0.0
        comm_overlap_pct = 0.0
    else:
        max_cap = float(strategy["max_overlap_cap"])
        overlapped_ms = min(all_to_all_ms * max_cap, raw_compute_ms * max_cap)
        comm_overlap_pct = min(100.0, (overlapped_ms / all_to_all_ms) * 100.0)

    exposed_comm_ms = max(0.0, all_to_all_ms - overlapped_ms)
    step_latency_ms = raw_compute_ms + exposed_comm_ms + router_ms

    useful_frac = max(0.01, 1.0 - dropped_token_pct / 100.0)
    useful_flops = total_active_flops * useful_frac
    achieved_tflops = (useful_flops / (step_latency_ms / 1000.0)) / 1e12
    effective_mfu_pct = min(100.0, (achieved_tflops / peak_tflops) * 100.0)

    useful_tokens = toks * useful_frac
    token_throughput_tps_gpu = useful_tokens / ((step_latency_ms * float(REF_MOE_LAYERS)) / 1000.0)

    # 6. Verdict (PASS / WARN / FAIL)
    if dropped_token_pct >= 10.0:
        verdict = "FAIL"
        verdict_code = "FAIL_TOKEN_DROP_COLLAPSE"
        verdict_label = "FAIL — Severe Token Drop Collapse (Switch to Aux-Loss-Free / Expert-Choice or Raise Capacity Factor)"
        pass_all = False
    elif effective_mfu_pct < 15.0:
        verdict = "FAIL"
        verdict_code = "FAIL_COMM_BOTTLENECK"
        verdict_label = "FAIL — All-to-All Network Bottleneck Crushing MFU (Reduce EP Degree or Use NVLink/DualPipe)"
        pass_all = False
    elif load_imbalance_ratio >= 2.5:
        verdict = "FAIL"
        verdict_code = "FAIL_EXPERT_COLLAPSE"
        verdict_label = "FAIL — Hot-Expert Load Collapse (Enable Aux-Loss-Free Bias or Expert-Choice Routing)"
        pass_all = False
    elif dropped_token_pct >= 2.0:
        verdict = "WARN"
        verdict_code = "WARN_ELEVATED_TOKEN_DROP"
        verdict_label = "WARN — Elevated Token Drop Rate (Raise Capacity Factor or Improve Load Balancing)"
        pass_all = True
    elif load_imbalance_ratio >= 1.5:
        verdict = "WARN"
        verdict_code = "WARN_LOAD_IMBALANCE"
        verdict_label = "WARN — Moderate Expert Load Imbalance Causing Straggler Stalls"
        pass_all = True
    elif effective_mfu_pct < 30.0:
        verdict = "WARN"
        verdict_code = "WARN_LOW_MFU_COMM_TAX"
        verdict_label = "WARN — High All-to-All Communication Tax Lowering Effective MFU"
        pass_all = True
    else:
        verdict = "PASS"
        verdict_code = "PASS"
        verdict_label = "PASS — Balanced Routing, Low Token Drops & High Effective MFU"
        pass_all = True

    return {
        "strategy_id": strategy["id"],
        "strategy_name": strategy["name"],
        "strategy_short": strategy["short_label"],
        "interconnect_id": interconnect["id"],
        "interconnect_short": interconnect["short_label"],
        "skew_profile": skew["id"],
        "skew_short": skew["short_label"],
        "active_flops_ratio": _round4(active_flops_ratio),
        "active_flops_pct": _round2(active_flops_ratio * 100.0),
        "all_to_all_ms": _round4(all_to_all_ms),
        "all_to_all_bytes_mb": _round2(all_to_all_bytes_mb),
        "eff_bw_gb_s": _round2(eff_bw_gb_s),
        "load_imbalance_ratio": _round4(load_imbalance_ratio),
        "dropped_token_pct": _round2(dropped_token_pct),
        "comm_overlap_pct": _round2(comm_overlap_pct),
        "raw_compute_ms": _round4(raw_compute_ms),
        "exposed_comm_ms": _round4(exposed_comm_ms),
        "step_latency_ms": _round4(step_latency_ms),
        "peak_tflops": _round2(peak_tflops),
        "achieved_tflops": _round2(achieved_tflops),
        "effective_mfu_pct": _round2(effective_mfu_pct),
        "token_throughput_tps_gpu": _round2(token_throughput_tps_gpu),
        "verdict": verdict,
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "pass_all": pass_all,
    }


def simulate_moe_routing(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic MoE Routing, All-to-All Dispatch & Load-Balancing simulation."""
    cfg = _normalize_config(config)
    strategy = STRATEGY_CATALOG[cfg["strategy_id"]]
    interconnect = INTERCONNECT_CATALOG[cfg["interconnect_id"]]
    skew = SKEW_CATALOG[cfg["skew_profile"]]

    primary = _evaluate_single(
        strategy=strategy,
        interconnect=interconnect,
        skew=skew,
        num_experts=cfg["num_experts"],
        active_experts_k=cfg["active_experts_k"],
        capacity_factor=cfg["capacity_factor"],
        ep_degree=cfg["ep_degree"],
        tokens_per_batch=cfg["tokens_per_batch"],
    )

    strategy_comparison = [
        _evaluate_single(
            strategy=STRATEGY_CATALOG[sid],
            interconnect=interconnect,
            skew=skew,
            num_experts=cfg["num_experts"],
            active_experts_k=cfg["active_experts_k"],
            capacity_factor=cfg["capacity_factor"],
            ep_degree=cfg["ep_degree"],
            tokens_per_batch=cfg["tokens_per_batch"],
        )
        for sid in STRATEGY_ORDER
    ]

    interconnect_comparison = [
        _evaluate_single(
            strategy=strategy,
            interconnect=INTERCONNECT_CATALOG[iid],
            skew=skew,
            num_experts=cfg["num_experts"],
            active_experts_k=cfg["active_experts_k"],
            capacity_factor=cfg["capacity_factor"],
            ep_degree=cfg["ep_degree"],
            tokens_per_batch=cfg["tokens_per_batch"],
        )
        for iid in INTERCONNECT_ORDER
    ]

    skew_comparison = [
        _evaluate_single(
            strategy=strategy,
            interconnect=interconnect,
            skew=SKEW_CATALOG[skid],
            num_experts=cfg["num_experts"],
            active_experts_k=cfg["active_experts_k"],
            capacity_factor=cfg["capacity_factor"],
            ep_degree=cfg["ep_degree"],
            tokens_per_batch=cfg["tokens_per_batch"],
        )
        for skid in SKEW_ORDER
    ]

    # EP degree sweep (1..64) for All-to-All Latency & Effective MFU chart
    ep_grid = (1, 2, 4, 8, 16, 32, 64)
    ep_curves: dict[str, list[dict[str, float]]] = {}
    for iid in INTERCONNECT_ORDER:
        pts: list[dict[str, float]] = []
        for ep_d in ep_grid:
            pt = _evaluate_single(
                strategy=strategy,
                interconnect=INTERCONNECT_CATALOG[iid],
                skew=skew,
                num_experts=cfg["num_experts"],
                active_experts_k=cfg["active_experts_k"],
                capacity_factor=cfg["capacity_factor"],
                ep_degree=ep_d,
                tokens_per_batch=cfg["tokens_per_batch"],
            )
            pts.append(
                {
                    "ep_degree": ep_d,
                    "all_to_all_ms": pt["all_to_all_ms"],
                    "effective_mfu_pct": pt["effective_mfu_pct"],
                    "token_throughput_tps_gpu": pt["token_throughput_tps_gpu"],
                }
            )
        ep_curves[iid] = pts

    return {
        "config": cfg,
        "strategy": copy.deepcopy(strategy),
        "interconnect": copy.deepcopy(interconnect),
        "skew": copy.deepcopy(skew),
        "routing_metrics": {
            "active_flops_ratio": primary["active_flops_ratio"],
            "active_flops_pct": primary["active_flops_pct"],
            "load_imbalance_ratio": primary["load_imbalance_ratio"],
            "dropped_token_pct": primary["dropped_token_pct"],
            "comm_overlap_pct": primary["comm_overlap_pct"],
        },
        "perf_metrics": {
            "all_to_all_ms": primary["all_to_all_ms"],
            "all_to_all_bytes_mb": primary["all_to_all_bytes_mb"],
            "eff_bw_gb_s": primary["eff_bw_gb_s"],
            "raw_compute_ms": primary["raw_compute_ms"],
            "exposed_comm_ms": primary["exposed_comm_ms"],
            "step_latency_ms": primary["step_latency_ms"],
            "peak_tflops": primary["peak_tflops"],
            "achieved_tflops": primary["achieved_tflops"],
            "effective_mfu_pct": primary["effective_mfu_pct"],
            "token_throughput_tps_gpu": primary["token_throughput_tps_gpu"],
        },
        "verdict": {
            "status": primary["verdict"],
            "code": primary["verdict_code"],
            "label": primary["verdict_label"],
            "pass_all": primary["pass_all"],
        },
        "strategy_comparison": strategy_comparison,
        "interconnect_comparison": interconnect_comparison,
        "skew_comparison": skew_comparison,
        "ep_curves": ep_curves,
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


def run_moe_routing_suite(
    *,
    write_receipt: bool = False,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run benchmark presets, verify all 8 mathematical invariants, and emit signed receipt."""
    default_sim = simulate_moe_routing(DEFAULT_CONFIG)

    preset_specs = [
        ("nvl72_deepseek_ep8_code", "shared_plus_routed_deepseek_ep", "nvlink5_b200_72", "domain_skew_code_math", 64, 2, 1.25, 8, 32768),
        ("nvl72_dense_baseline", "dense_baseline", "nvlink5_b200_72", "balanced_pretrain", 64, 2, 1.25, 8, 32768),
        ("h100_top2_ep8_skew", "top2_aux_loss_ep", "nvlink4_h100_8", "domain_skew_code_math", 64, 2, 1.25, 8, 32768),
        ("ib_aux_free_ep16_multi", "aux_loss_free_bias_ep", "infiniband_ndr_400g", "multilingual_tail_burst", 64, 2, 1.25, 16, 32768),
        ("nvl72_expert_choice_collapse", "expert_choice_routing", "nvlink5_b200_72", "hot_expert_collapse", 128, 4, 1.25, 32, 32768),
        ("roce_top2_ep32_collapse", "top2_aux_loss_ep", "roce_v2_200g", "hot_expert_collapse", 64, 2, 1.25, 32, 32768),
    ]
    benchmarks: list[dict[str, Any]] = []
    for pid, sid, iid, skid, ne, k, cf, ep, toks in preset_specs:
        sim = simulate_moe_routing(
            {
                "strategy_id": sid,
                "interconnect_id": iid,
                "skew_profile": skid,
                "num_experts": ne,
                "active_experts_k": k,
                "capacity_factor": cf,
                "ep_degree": ep,
                "tokens_per_batch": toks,
            }
        )
        benchmarks.append(
            {
                "preset_id": pid,
                "strategy_id": sid,
                "strategy_name": sim["strategy"]["name"],
                "interconnect_id": iid,
                "interconnect_name": sim["interconnect"]["short_label"],
                "skew_profile": skid,
                "skew_name": sim["skew"]["short_label"],
                "num_experts": ne,
                "active_experts_k": k,
                "capacity_factor": cf,
                "ep_degree": ep,
                "active_flops_ratio": sim["routing_metrics"]["active_flops_ratio"],
                "all_to_all_ms": sim["perf_metrics"]["all_to_all_ms"],
                "load_imbalance_ratio": sim["routing_metrics"]["load_imbalance_ratio"],
                "dropped_token_pct": sim["routing_metrics"]["dropped_token_pct"],
                "comm_overlap_pct": sim["routing_metrics"]["comm_overlap_pct"],
                "effective_mfu_pct": sim["perf_metrics"]["effective_mfu_pct"],
                "token_throughput_tps_gpu": sim["perf_metrics"]["token_throughput_tps_gpu"],
                "verdict": sim["verdict"]["status"],
                "verdict_code": sim["verdict"]["code"],
            }
        )

    # INV-01: All 5 strategies x 4 interconnects and 5 strategies x 4 skew profiles simulate cleanly
    sweep_strat_ic = [
        simulate_moe_routing({"strategy_id": sid, "interconnect_id": iid})
        for sid in STRATEGY_ORDER
        for iid in INTERCONNECT_ORDER
    ]
    sweep_strat_skew = [
        simulate_moe_routing({"strategy_id": sid, "skew_profile": skid})
        for sid in STRATEGY_ORDER
        for skid in SKEW_ORDER
    ]
    valid_statuses = {"PASS", "WARN", "FAIL"}

    # INV-02: Sparse MoE slashes active FLOPs ratio and boosts token throughput > 4x vs dense baseline
    dense_ref = simulate_moe_routing({"strategy_id": "dense_baseline", "interconnect_id": "nvlink5_b200_72", "num_experts": 64, "active_experts_k": 2, "ep_degree": 8})
    sparse_refs = [
        simulate_moe_routing({"strategy_id": sid, "interconnect_id": "nvlink5_b200_72", "num_experts": 64, "active_experts_k": 2, "ep_degree": 8})
        for sid in STRATEGY_ORDER
        if sid != "dense_baseline"
    ]
    min_sparse_speedup = min(
        s["perf_metrics"]["token_throughput_tps_gpu"] / max(dense_ref["perf_metrics"]["token_throughput_tps_gpu"], 1e-9)
        for s in sparse_refs
    )

    # INV-03: All-to-All latency is 0 at EP=1 and strictly monotonic in EP degree (1..64) across interconnects
    ep_steps = (1, 4, 8, 16, 32, 64)
    ep_mono_ok = True
    for iid in INTERCONNECT_ORDER:
        lats = [
            simulate_moe_routing(
                {
                    "strategy_id": "shared_plus_routed_deepseek_ep",
                    "interconnect_id": iid,
                    "ep_degree": ep_d,
                }
            )["perf_metrics"]["all_to_all_ms"]
            for ep_d in ep_steps
        ]
        if lats[0] != 0.0 or not all(lats[i] < lats[i + 1] for i in range(len(lats) - 1)):
            ep_mono_ok = False

    # INV-04: Interconnect ordering at EP=64: NVLink5 < NVLink4 < IB NDR < RoCEv2 in All-to-All latency
    ic_ep64 = {
        iid: simulate_moe_routing(
            {
                "strategy_id": "aux_loss_free_bias_ep",
                "interconnect_id": iid,
                "ep_degree": 64,
            }
        )
        for iid in INTERCONNECT_ORDER
    }

    # INV-05: Capacity factor monotonically reduces dropped-token rate under skew & collapse
    cf_steps = (1.0, 1.25, 1.5, 1.75, 2.0)
    cf_mono_ok = True
    for sid in ("top2_aux_loss_ep", "aux_loss_free_bias_ep", "shared_plus_routed_deepseek_ep"):
        drops = [
            simulate_moe_routing(
                {
                    "strategy_id": sid,
                    "skew_profile": "hot_expert_collapse",
                    "capacity_factor": cf,
                }
            )["routing_metrics"]["dropped_token_pct"]
            for cf in cf_steps
        ]
        if not all(drops[i] >= drops[i + 1] for i in range(len(drops) - 1)) or not (drops[0] > drops[-1]):
            cf_mono_ok = False

    # INV-06: Under hot_expert_collapse, Expert-Choice, Shared+DualPipe, and Aux-Loss-Free beat Top-2 AuxLoss
    collapse_sims = {
        sid: simulate_moe_routing(
            {
                "strategy_id": sid,
                "interconnect_id": "nvlink5_b200_72",
                "skew_profile": "hot_expert_collapse",
                "capacity_factor": 1.25,
                "ep_degree": 16,
            }
        )
        for sid in STRATEGY_ORDER
    }

    # INV-07: Shared+Routed DualPipe achieves highest comm-to-compute overlap and higher MFU than Top-2 on IB NDR EP=16
    ib_deepseek = simulate_moe_routing(
        {
            "strategy_id": "shared_plus_routed_deepseek_ep",
            "interconnect_id": "infiniband_ndr_400g",
            "skew_profile": "domain_skew_code_math",
            "ep_degree": 16,
        }
    )
    ib_top2 = simulate_moe_routing(
        {
            "strategy_id": "top2_aux_loss_ep",
            "interconnect_id": "infiniband_ndr_400g",
            "skew_profile": "domain_skew_code_math",
            "ep_degree": 16,
        }
    )

    # INV-08: Severe collapse on RoCEv2 triggers FAIL while balanced NVLink5 DeepSeek EP yields PASS
    fail_case = simulate_moe_routing(
        {
            "strategy_id": "top2_aux_loss_ep",
            "interconnect_id": "roce_v2_200g",
            "skew_profile": "hot_expert_collapse",
            "ep_degree": 32,
            "capacity_factor": 1.25,
        }
    )
    pass_case = simulate_moe_routing(
        {
            "strategy_id": "shared_plus_routed_deepseek_ep",
            "interconnect_id": "nvlink5_b200_72",
            "skew_profile": "balanced_pretrain",
            "ep_degree": 8,
            "capacity_factor": 1.25,
        }
    )

    invariants = [
        {
            "id": "INV-01",
            "name": "all_strategies_interconnects_skews_valid",
            "passed": (
                len(sweep_strat_ic) == 20
                and len(sweep_strat_skew) == 20
                and all(
                    0.0 < s["routing_metrics"]["active_flops_ratio"] <= 1.0
                    and s["routing_metrics"]["load_imbalance_ratio"] >= 1.0
                    and 0.0 <= s["routing_metrics"]["dropped_token_pct"] <= 100.0
                    and 0.0 <= s["routing_metrics"]["comm_overlap_pct"] <= 100.0
                    and 0.0 < s["perf_metrics"]["effective_mfu_pct"] <= 100.0
                    and s["perf_metrics"]["token_throughput_tps_gpu"] > 0.0
                    and s["verdict"]["status"] in valid_statuses
                    for s in sweep_strat_ic + sweep_strat_skew
                )
            ),
            "detail": "20 strategy x interconnect and 20 strategy x skew points verified with valid ratios, latency, MFU, throughput, and verdicts",
        },
        {
            "id": "INV-02",
            "name": "sparse_moe_slashes_active_flops_and_boosts_throughput",
            "passed": (
                dense_ref["routing_metrics"]["active_flops_ratio"] == 1.0
                and all(s["routing_metrics"]["active_flops_ratio"] < 0.15 for s in sparse_refs)
                and min_sparse_speedup > 4.0
            ),
            "detail": (
                f"Dense active FLOPs=100% ({dense_ref['perf_metrics']['token_throughput_tps_gpu']:.0f} tok/s/GPU) vs "
                f"sparse MoE <= {max(s['routing_metrics']['active_flops_pct'] for s in sparse_refs):.2f}% active FLOPs (min speedup {min_sparse_speedup:.1f}x)"
            ),
        },
        {
            "id": "INV-03",
            "name": "all_to_all_latency_monotonic_in_ep_degree",
            "passed": ep_mono_ok,
            "detail": "All-to-All latency is 0.0 ms at EP=1 and strictly increasing across EP=1, 4, 8, 16, 32, 64 on all 4 interconnects",
        },
        {
            "id": "INV-04",
            "name": "interconnect_bandwidth_ordering_at_ep64",
            "passed": (
                ic_ep64["nvlink5_b200_72"]["perf_metrics"]["all_to_all_ms"]
                < ic_ep64["nvlink4_h100_8"]["perf_metrics"]["all_to_all_ms"]
                < ic_ep64["infiniband_ndr_400g"]["perf_metrics"]["all_to_all_ms"]
                < ic_ep64["roce_v2_200g"]["perf_metrics"]["all_to_all_ms"]
                and ic_ep64["nvlink5_b200_72"]["perf_metrics"]["effective_mfu_pct"]
                > ic_ep64["roce_v2_200g"]["perf_metrics"]["effective_mfu_pct"]
            ),
            "detail": (
                f"EP=64 All-to-All ms: NVLink5 {ic_ep64['nvlink5_b200_72']['perf_metrics']['all_to_all_ms']:.2f} < "
                f"NVLink4 {ic_ep64['nvlink4_h100_8']['perf_metrics']['all_to_all_ms']:.2f} < "
                f"IB NDR {ic_ep64['infiniband_ndr_400g']['perf_metrics']['all_to_all_ms']:.2f} < "
                f"RoCEv2 {ic_ep64['roce_v2_200g']['perf_metrics']['all_to_all_ms']:.2f}"
            ),
        },
        {
            "id": "INV-05",
            "name": "capacity_factor_reduces_dropped_tokens_monotonically",
            "passed": cf_mono_ok,
            "detail": "Increasing capacity_factor from 1.0 to 2.0 monotonically reduces dropped-token rate under hot-expert collapse across all token-choice strategies",
        },
        {
            "id": "INV-06",
            "name": "modern_balancing_beats_top2_under_collapse",
            "passed": (
                collapse_sims["expert_choice_routing"]["routing_metrics"]["load_imbalance_ratio"]
                < collapse_sims["shared_plus_routed_deepseek_ep"]["routing_metrics"]["load_imbalance_ratio"]
                < collapse_sims["aux_loss_free_bias_ep"]["routing_metrics"]["load_imbalance_ratio"]
                < collapse_sims["top2_aux_loss_ep"]["routing_metrics"]["load_imbalance_ratio"]
                and collapse_sims["expert_choice_routing"]["routing_metrics"]["dropped_token_pct"]
                < collapse_sims["top2_aux_loss_ep"]["routing_metrics"]["dropped_token_pct"]
                and collapse_sims["shared_plus_routed_deepseek_ep"]["routing_metrics"]["dropped_token_pct"]
                < collapse_sims["top2_aux_loss_ep"]["routing_metrics"]["dropped_token_pct"]
            ),
            "detail": (
                f"Collapse imbalance: Expert-Choice {collapse_sims['expert_choice_routing']['routing_metrics']['load_imbalance_ratio']:.2f}x < "
                f"Shared+DualPipe {collapse_sims['shared_plus_routed_deepseek_ep']['routing_metrics']['load_imbalance_ratio']:.2f}x < "
                f"Aux-Free {collapse_sims['aux_loss_free_bias_ep']['routing_metrics']['load_imbalance_ratio']:.2f}x < "
                f"Top-2 {collapse_sims['top2_aux_loss_ep']['routing_metrics']['load_imbalance_ratio']:.2f}x"
            ),
        },
        {
            "id": "INV-07",
            "name": "dualpipe_shared_routed_maximizes_overlap_and_mfu",
            "passed": (
                ib_deepseek["routing_metrics"]["comm_overlap_pct"] > ib_top2["routing_metrics"]["comm_overlap_pct"]
                and ib_deepseek["perf_metrics"]["effective_mfu_pct"] > ib_top2["perf_metrics"]["effective_mfu_pct"]
            ),
            "detail": (
                f"IB NDR EP=16: Shared+DualPipe overlap={ib_deepseek['routing_metrics']['comm_overlap_pct']:.1f}% "
                f"({ib_deepseek['perf_metrics']['effective_mfu_pct']:.1f}% MFU) vs Top-2 overlap={ib_top2['routing_metrics']['comm_overlap_pct']:.1f}% "
                f"({ib_top2['perf_metrics']['effective_mfu_pct']:.1f}% MFU)"
            ),
        },
        {
            "id": "INV-08",
            "name": "collapse_triggers_fail_and_balanced_deepseek_passes",
            "passed": (
                fail_case["verdict"]["status"] == "FAIL"
                and fail_case["verdict"]["pass_all"] is False
                and pass_case["verdict"]["status"] == "PASS"
                and pass_case["verdict"]["pass_all"] is True
            ),
            "detail": (
                f"RoCEv2 EP=32 Top-2 collapse -> {fail_case['verdict']['code']} "
                f"(drop={fail_case['routing_metrics']['dropped_token_pct']:.1f}%, MFU={fail_case['perf_metrics']['effective_mfu_pct']:.1f}%) vs "
                f"NVLink5 EP=8 Shared+DualPipe balanced -> PASS (MFU={pass_case['perf_metrics']['effective_mfu_pct']:.1f}%)"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "strategies_total": len(STRATEGY_CATALOG),
        "interconnects_total": len(INTERCONNECT_CATALOG),
        "skew_profiles_total": len(SKEW_CATALOG),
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
    return run_moe_routing_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mixture-of-Experts (MoE) Routing, All-to-All Dispatch & Expert Load-Balancing Lab CLI"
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
        help="Verify SHA-256 signature and invariants of receipt JSON (defaults to experiments/results/moe_routing_receipt.json)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the default simulation (or receipt when paired with --write) as JSON to stdout",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print strategies, interconnects, skew profiles, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --write",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_moe_routing_catalog(), indent=2))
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
        receipt = run_moe_routing_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        if args.json:
            print(json.dumps(receipt, indent=2))
        else:
            print(
                f"MOE ROUTING LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
                f"{receipt['presets_total']} presets verified -> {target} "
                f"(signature={receipt['signature'][:16]}...)"
            )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_moe_routing(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
