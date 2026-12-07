"""3D Distributed Training & Cluster Goodput Simulator (Python 3.10+ stdlib only).

Deterministically models 3D/4D parallelism (DP, TP, PP, EP, FSDP/ZeRO-3) and
GPU cluster failure-recovery dynamics (Young-Daly checkpointing & rollback)
across 70B/405B dense and 671B MoE models over 64..4,096 GPUs (H100 SXM, B200)
with tunable NVLink vs. InfiniBand bandwidth, checkpoint interval, and hardware MTBF.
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "cluster_lab_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "3d-distributed-training-cluster-goodput-lab"

SCALE_POINTS: tuple[int, ...] = (64, 128, 256, 512, 1024, 2048, 4096)

MODEL_CATALOG: dict[str, dict[str, Any]] = {
    "dense_70b": {
        "id": "dense_70b",
        "name": "70B Dense (Llama-class)",
        "architecture": "dense",
        "description": "70.6B dense decoder transformer with 80 layers, GQA, and 8k training context.",
        "total_params_b": 70.6,
        "active_params_b": 70.6,
        "num_layers": 80,
        "hidden_size": 8192,
        "num_experts": 1,
        "top_k": 1,
        "seq_len": 8192,
        "kernel_efficiency": 0.62,
        "checkpoint_gb_per_param_b": 16.0,
        "default_tp": 8,
        "default_pp": 2,
        "default_ep": 1,
        "default_training_tokens_t": 15.0,
    },
    "dense_405b": {
        "id": "dense_405b",
        "name": "405B Dense (Frontier)",
        "architecture": "dense",
        "description": "405B frontier dense transformer requiring deep 3D parallelism (TP=8, PP=8, FSDP).",
        "total_params_b": 405.0,
        "active_params_b": 405.0,
        "num_layers": 126,
        "hidden_size": 16384,
        "num_experts": 1,
        "top_k": 1,
        "seq_len": 8192,
        "kernel_efficiency": 0.60,
        "checkpoint_gb_per_param_b": 16.0,
        "default_tp": 8,
        "default_pp": 8,
        "default_ep": 1,
        "default_training_tokens_t": 15.0,
    },
    "moe_671b_37b": {
        "id": "moe_671b_37b",
        "name": "671B MoE (37B Active)",
        "architecture": "moe",
        "description": "256-expert Mixture-of-Experts (top-8 routing, 37B active params) with Expert Parallel All-to-All.",
        "total_params_b": 671.0,
        "active_params_b": 37.0,
        "num_layers": 61,
        "hidden_size": 7168,
        "num_experts": 256,
        "top_k": 8,
        "seq_len": 8192,
        "kernel_efficiency": 0.56,
        "checkpoint_gb_per_param_b": 16.0,
        "default_tp": 4,
        "default_pp": 4,
        "default_ep": 8,
        "default_training_tokens_t": 14.8,
    },
}

GPU_CATALOG: dict[str, dict[str, Any]] = {
    "h100_sxm": {
        "id": "h100_sxm",
        "name": "H100 SXM (80GB)",
        "peak_bf16_tflops": 989.0,
        "hbm_gb": 80.0,
        "hbm_bw_tb_s": 3.35,
        "gpus_per_node": 8,
        "default_nvlink_bw_gb_s": 900.0,
        "default_ib_bw_gb_s": 50.0,
        "default_gpu_mtbf_hours": 24000.0,
        "gpu_hourly_usd": 3.20,
    },
    "b200": {
        "id": "b200",
        "name": "B200 SXM (192GB)",
        "peak_bf16_tflops": 2250.0,
        "hbm_gb": 192.0,
        "hbm_bw_tb_s": 8.0,
        "gpus_per_node": 8,
        "default_nvlink_bw_gb_s": 1800.0,
        "default_ib_bw_gb_s": 100.0,
        "default_gpu_mtbf_hours": 26000.0,
        "gpu_hourly_usd": 5.50,
    },
}

SHARDING_MODES: dict[str, dict[str, Any]] = {
    "fsdp_zero3": {
        "id": "fsdp_zero3",
        "name": "FSDP / ZeRO-3",
        "description": "Shards parameters, gradients, and optimizer states across DP ranks (All-Gather + Reduce-Scatter).",
        "dp_comm_factor": 3.0,
        "dp_exposed_fraction": 0.22,
    },
    "ddp": {
        "id": "ddp",
        "name": "DDP (Replicated Weights)",
        "description": "Replicates model weights per DP rank and synchronizes gradients via All-Reduce.",
        "dp_comm_factor": 2.0,
        "dp_exposed_fraction": 0.30,
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "model": "dense_70b",
    "gpu": "h100_sxm",
    "num_gpus": 1024,
    "tp": 8,
    "pp": 2,
    "ep": 1,
    "sharding": "fsdp_zero3",
    "global_batch_tokens_m": 16.0,
    "nvlink_bw_gb_s": 900.0,
    "ib_bw_gb_s": 50.0,
    "checkpoint_interval_min": 60.0,
    "gpu_mtbf_hours": 24000.0,
    "recovery_time_min": 12.0,
    "training_tokens_t": 15.0,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "num_gpus": (64, 4096),
    "tp": (1, 8),
    "pp": (1, 16),
    "ep": (1, 64),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "global_batch_tokens_m": (1.0, 128.0),
    "nvlink_bw_gb_s": (100.0, 3600.0),
    "ib_bw_gb_s": (10.0, 400.0),
    "checkpoint_interval_min": (5.0, 360.0),
    "gpu_mtbf_hours": (1000.0, 100000.0),
    "recovery_time_min": (1.0, 60.0),
    "training_tokens_t": (0.5, 50.0),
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


def list_cluster_catalog() -> dict[str, Any]:
    """Return deep copies of models, GPUs, sharding modes, scale points, and defaults."""
    return {
        "models": copy.deepcopy(MODEL_CATALOG),
        "gpus": copy.deepcopy(GPU_CATALOG),
        "sharding_modes": copy.deepcopy(SHARDING_MODES),
        "scale_points": list(SCALE_POINTS),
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

    model_id = raw.get("model", DEFAULT_CONFIG["model"])
    if not isinstance(model_id, str) or model_id not in MODEL_CATALOG:
        raise KeyError(
            f"Unknown model {model_id!r}. Valid models: {', '.join(MODEL_CATALOG.keys())}"
        )
    model = MODEL_CATALOG[model_id]

    gpu_id = raw.get("gpu", DEFAULT_CONFIG["gpu"])
    if not isinstance(gpu_id, str) or gpu_id not in GPU_CATALOG:
        raise KeyError(
            f"Unknown gpu {gpu_id!r}. Valid GPUs: {', '.join(GPU_CATALOG.keys())}"
        )
    gpu = GPU_CATALOG[gpu_id]

    sharding_id = raw.get("sharding", DEFAULT_CONFIG["sharding"])
    if not isinstance(sharding_id, str) or sharding_id not in SHARDING_MODES:
        raise KeyError(
            f"Unknown sharding mode {sharding_id!r}. Valid modes: {', '.join(SHARDING_MODES.keys())}"
        )

    base: dict[str, Any] = {
        "model": model_id,
        "gpu": gpu_id,
        "num_gpus": DEFAULT_CONFIG["num_gpus"],
        "tp": model["default_tp"],
        "pp": model["default_pp"],
        "ep": model["default_ep"],
        "sharding": sharding_id,
        "global_batch_tokens_m": DEFAULT_CONFIG["global_batch_tokens_m"],
        "nvlink_bw_gb_s": gpu["default_nvlink_bw_gb_s"],
        "ib_bw_gb_s": gpu["default_ib_bw_gb_s"],
        "checkpoint_interval_min": DEFAULT_CONFIG["checkpoint_interval_min"],
        "gpu_mtbf_hours": gpu["default_gpu_mtbf_hours"],
        "recovery_time_min": DEFAULT_CONFIG["recovery_time_min"],
        "training_tokens_t": model["default_training_tokens_t"],
    }

    for k, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(k, base[k])
        base[k] = _validate_int(k, val, lo, hi)

    for k, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(k, base[k])
        base[k] = _validate_float(k, val, lo, hi)

    num_gpus = base["num_gpus"]
    tp = base["tp"]
    pp = base["pp"]
    ep = base["ep"]

    if tp * pp > num_gpus or num_gpus % (tp * pp) != 0:
        raise ValueError(
            f"tp * pp ({tp} * {pp} = {tp * pp}) must evenly divide num_gpus ({num_gpus})"
        )

    dp = num_gpus // (tp * pp)
    if model["architecture"] == "dense" and ep != 1:
        raise ValueError(f"ep must be 1 for dense model {model_id!r}, got {ep}")
    if ep > dp or dp % ep != 0:
        raise ValueError(
            f"ep ({ep}) must evenly divide dp ({dp} = num_gpus / (tp * pp))"
        )

    return base


def _simulate_point(
    model: dict[str, Any],
    gpu: dict[str, Any],
    sharding: dict[str, Any],
    num_gpus: int,
    tp: int,
    pp: int,
    ep: int,
    global_batch_tokens_m: float,
    nvlink_bw_gb_s: float,
    ib_bw_gb_s: float,
    checkpoint_interval_min: float,
    gpu_mtbf_hours: float,
    recovery_time_min: float,
    training_tokens_t: float,
) -> dict[str, Any]:
    dp = num_gpus // (tp * pp)
    seq_len = float(model["seq_len"])
    num_layers = float(model["num_layers"])
    hidden_size = float(model["hidden_size"])
    active_params_b = float(model["active_params_b"])
    total_params_b = float(model["total_params_b"])
    kernel_eff = float(model["kernel_efficiency"])
    gpus_per_node = int(gpu["gpus_per_node"])

    # 1. Compute FLOPs per token & ideal step time
    flops_per_token = (
        6.0 * active_params_b * 1e9 + 12.0 * num_layers * hidden_size * seq_len
    )
    batch_tokens = global_batch_tokens_m * 1e6
    step_flops = flops_per_token * batch_tokens
    cluster_peak_flops_s = num_gpus * float(gpu["peak_bf16_tflops"]) * 1e12

    t_ideal_s = step_flops / cluster_peak_flops_s
    t_compute_s = t_ideal_s / kernel_eff
    t_kernel_loss_s = t_compute_s - t_ideal_s

    # 2. Pipeline Parallelism 1F1B bubble & P2P activation transfer
    tokens_per_dp = batch_tokens / float(dp)
    num_microbatches = max(1, math.floor(tokens_per_dp / seq_len + 0.5))
    t_pp_bubble_s = (
        0.0 if pp == 1 else t_compute_s * ((pp - 1.0) / float(num_microbatches))
    )
    pp_comm_bytes = 0.0 if pp == 1 else 2.0 * tokens_per_dp * hidden_size * 2.0
    t_pp_comm_s = 0.35 * (pp_comm_bytes / (ib_bw_gb_s * 1e9))

    # 3. Tensor Parallelism All-Reduce over NVLink
    layers_per_stage = num_layers / float(pp)
    tp_bytes = (
        0.0
        if tp == 1
        else layers_per_stage
        * 8.0
        * ((tp - 1.0) / float(tp))
        * tokens_per_dp
        * hidden_size
        * 2.0
    )
    t_tp_comm_s = 0.45 * (tp_bytes / (nvlink_bw_gb_s * 0.78 * 1e9))

    # 4. Expert Parallelism All-to-All (MoE only)
    if model["architecture"] == "moe" and ep > 1:
        ep_bytes = (
            layers_per_stage
            * 4.0
            * float(model["top_k"])
            * ((ep - 1.0) / float(ep))
            * tokens_per_dp
            * hidden_size
            * 2.0
        )
        ep_bw_gb_s = (
            nvlink_bw_gb_s * 0.70 if (tp * ep <= gpus_per_node) else ib_bw_gb_s * 0.80
        )
        t_ep_comm_s = 0.60 * (ep_bytes / (ep_bw_gb_s * 1e9))
    else:
        t_ep_comm_s = 0.0

    # 5. Data Parallel / FSDP (ZeRO-3) over InfiniBand
    stage_params = (total_params_b * 1e9) / float(tp * pp)
    dp_bytes = (
        0.0
        if dp <= 1
        else float(sharding["dp_comm_factor"])
        * ((dp - 1.0) / float(dp))
        * stage_params
        * 2.0
    )
    dp_sync_s = (
        0.0
        if dp <= 1
        else 0.004 * math.log2(float(dp)) * (1.0 + 0.00018 * float(num_gpus))
    )
    t_dp_comm_s = (
        float(sharding["dp_exposed_fraction"]) * (dp_bytes / (ib_bw_gb_s * 0.82 * 1e9))
        + dp_sync_s
    )

    t_comm_s = t_tp_comm_s + t_pp_comm_s + t_ep_comm_s + t_dp_comm_s
    t_step_s = t_compute_s + t_pp_bubble_s + t_comm_s

    mfu_pct = 100.0 * (t_ideal_s / t_step_s)
    kernel_overhead_pct = 100.0 * (t_kernel_loss_s / t_step_s)
    pp_bubble_pct = 100.0 * (t_pp_bubble_s / t_step_s)
    tp_comm_pct = 100.0 * (t_tp_comm_s / t_step_s)
    dp_comm_pct = 100.0 * (t_dp_comm_s / t_step_s)
    ep_pp_comm_pct = 100.0 * ((t_ep_comm_s + t_pp_comm_s) / t_step_s)
    comm_overhead_pct = 100.0 * (t_comm_s / t_step_s)
    bubble_and_comm_pct = 100.0 * ((t_pp_bubble_s + t_comm_s) / t_step_s)

    # 6. Cluster Failure-Recovery & Young-Daly Checkpoint Goodput
    cluster_mtbf_hours = gpu_mtbf_hours / float(num_gpus)
    ckpt_gb = total_params_b * float(model["checkpoint_gb_per_param_b"])
    storage_bw_gb_s = min(800.0, (float(num_gpus) / float(gpus_per_node)) * 12.0)
    ckpt_write_min = max(0.3, (ckpt_gb / storage_bw_gb_s * 0.35) / 60.0)

    ckpt_overhead_ratio = ckpt_write_min / checkpoint_interval_min
    rollback_ratio = (0.5 * checkpoint_interval_min) / (cluster_mtbf_hours * 60.0)
    recovery_ratio = recovery_time_min / (cluster_mtbf_hours * 60.0)
    denom = 1.0 + ckpt_overhead_ratio + rollback_ratio + recovery_ratio

    goodput_efficiency_pct = 100.0 / denom
    checkpoint_overhead_pct = 100.0 * (ckpt_overhead_ratio / denom)
    failure_rollback_pct = 100.0 * (rollback_ratio / denom)
    recovery_downtime_pct = 100.0 * (recovery_ratio / denom)

    effective_goodput_pct = mfu_pct * (goodput_efficiency_pct / 100.0)
    daly_optimal_ckpt_min = math.sqrt(2.0 * ckpt_write_min * cluster_mtbf_hours * 60.0)

    raw_tokens_per_sec = batch_tokens / t_step_s
    effective_tokens_per_sec = raw_tokens_per_sec * (goodput_efficiency_pct / 100.0)

    # 7. Training Run Duration & Economics
    total_wall_seconds = (training_tokens_t * 1e12) / effective_tokens_per_sec
    training_days = total_wall_seconds / 86400.0
    total_gpu_hours = (total_wall_seconds / 3600.0) * float(num_gpus)
    total_cost_usd_m = (total_gpu_hours * float(gpu["gpu_hourly_usd"])) / 1e6
    cost_per_trillion_tokens_usd_m = total_cost_usd_m / training_tokens_t
    expected_failures_per_run = (total_wall_seconds / 3600.0) / cluster_mtbf_hours

    return {
        "dp": dp,
        "tp": tp,
        "pp": pp,
        "ep": ep,
        "num_gpus": num_gpus,
        "num_microbatches": num_microbatches,
        "step_time_s": _round4(t_step_s),
        "ideal_compute_s": _round4(t_ideal_s),
        "mfu_pct": _round2(mfu_pct),
        "kernel_overhead_pct": _round2(kernel_overhead_pct),
        "pp_bubble_pct": _round2(pp_bubble_pct),
        "tp_comm_pct": _round2(tp_comm_pct),
        "dp_comm_pct": _round2(dp_comm_pct),
        "ep_pp_comm_pct": _round2(ep_pp_comm_pct),
        "comm_overhead_pct": _round2(comm_overhead_pct),
        "bubble_and_comm_pct": _round2(bubble_and_comm_pct),
        "cluster_mtbf_hours": _round2(cluster_mtbf_hours),
        "ckpt_size_gb": _round2(ckpt_gb),
        "ckpt_write_min": _round2(ckpt_write_min),
        "daly_optimal_ckpt_min": _round2(daly_optimal_ckpt_min),
        "goodput_efficiency_pct": _round2(goodput_efficiency_pct),
        "checkpoint_overhead_pct": _round2(checkpoint_overhead_pct),
        "failure_rollback_pct": _round2(failure_rollback_pct),
        "recovery_downtime_pct": _round2(recovery_downtime_pct),
        "effective_goodput_pct": _round2(effective_goodput_pct),
        "raw_tokens_per_sec": _round2(raw_tokens_per_sec),
        "effective_tokens_per_sec": _round2(effective_tokens_per_sec),
        "training_days": _round2(training_days),
        "total_gpu_hours": _round2(total_gpu_hours),
        "total_cost_usd_m": _round4(total_cost_usd_m),
        "cost_per_trillion_tokens_usd_m": _round4(cost_per_trillion_tokens_usd_m),
        "expected_failures_per_run": _round2(expected_failures_per_run),
    }


def _largest_divisor_at_most(dividend: int, limit: int) -> int:
    best = 1
    d = 1
    while d <= min(dividend, limit):
        if dividend % d == 0:
            best = d
        d += 1
    return best


def simulate_cluster(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic 3D parallelism & cluster goodput simulation plus 64..4,096 scaling curve."""
    cfg = _normalize_config(config)
    model = MODEL_CATALOG[cfg["model"]]
    gpu = GPU_CATALOG[cfg["gpu"]]
    sharding = SHARDING_MODES[cfg["sharding"]]

    pt = _simulate_point(
        model=model,
        gpu=gpu,
        sharding=sharding,
        num_gpus=cfg["num_gpus"],
        tp=cfg["tp"],
        pp=cfg["pp"],
        ep=cfg["ep"],
        global_batch_tokens_m=cfg["global_batch_tokens_m"],
        nvlink_bw_gb_s=cfg["nvlink_bw_gb_s"],
        ib_bw_gb_s=cfg["ib_bw_gb_s"],
        checkpoint_interval_min=cfg["checkpoint_interval_min"],
        gpu_mtbf_hours=cfg["gpu_mtbf_hours"],
        recovery_time_min=cfg["recovery_time_min"],
        training_tokens_t=cfg["training_tokens_t"],
    )

    scaling_curve: list[dict[str, Any]] = []
    for n_gpus in SCALE_POINTS:
        s_tp = _largest_divisor_at_most(n_gpus, cfg["tp"])
        s_pp = _largest_divisor_at_most(n_gpus // s_tp, cfg["pp"])
        s_dp = n_gpus // (s_tp * s_pp)
        s_ep = (
            1
            if model["architecture"] == "dense"
            else _largest_divisor_at_most(s_dp, cfg["ep"])
        )
        sp = _simulate_point(
            model=model,
            gpu=gpu,
            sharding=sharding,
            num_gpus=n_gpus,
            tp=s_tp,
            pp=s_pp,
            ep=s_ep,
            global_batch_tokens_m=cfg["global_batch_tokens_m"],
            nvlink_bw_gb_s=cfg["nvlink_bw_gb_s"],
            ib_bw_gb_s=cfg["ib_bw_gb_s"],
            checkpoint_interval_min=cfg["checkpoint_interval_min"],
            gpu_mtbf_hours=cfg["gpu_mtbf_hours"],
            recovery_time_min=cfg["recovery_time_min"],
            training_tokens_t=cfg["training_tokens_t"],
        )
        scaling_curve.append(
            {
                "num_gpus": n_gpus,
                "dp": sp["dp"],
                "tp": sp["tp"],
                "pp": sp["pp"],
                "ep": sp["ep"],
                "mfu_pct": sp["mfu_pct"],
                "goodput_efficiency_pct": sp["goodput_efficiency_pct"],
                "effective_goodput_pct": sp["effective_goodput_pct"],
                "cluster_mtbf_hours": sp["cluster_mtbf_hours"],
                "effective_tokens_per_sec": sp["effective_tokens_per_sec"],
                "training_days": sp["training_days"],
                "total_cost_usd_m": sp["total_cost_usd_m"],
            }
        )

    bottleneck_candidates = {
        "kernel_overhead_pct": ("Kernel & HBM Overhead", pt["kernel_overhead_pct"]),
        "pp_bubble_pct": ("Pipeline Bubble (1F1B)", pt["pp_bubble_pct"]),
        "tp_comm_pct": ("Tensor Parallel NVLink", pt["tp_comm_pct"]),
        "dp_comm_pct": ("Data Parallel / FSDP IB", pt["dp_comm_pct"]),
        "ep_pp_comm_pct": ("Expert All-to-All & PP P2P", pt["ep_pp_comm_pct"]),
    }
    dominant_key = max(
        bottleneck_candidates, key=lambda k: bottleneck_candidates[k][1]
    )
    dominant_label = bottleneck_candidates[dominant_key][0]

    return {
        "config": cfg,
        "model": {
            "id": model["id"],
            "name": model["name"],
            "architecture": model["architecture"],
            "total_params_b": model["total_params_b"],
            "active_params_b": model["active_params_b"],
        },
        "gpu": {
            "id": gpu["id"],
            "name": gpu["name"],
            "peak_bf16_tflops": gpu["peak_bf16_tflops"],
            "gpu_hourly_usd": gpu["gpu_hourly_usd"],
        },
        "parallelism": {
            "num_gpus": pt["num_gpus"],
            "dp": pt["dp"],
            "tp": pt["tp"],
            "pp": pt["pp"],
            "ep": pt["ep"],
            "sharding": cfg["sharding"],
            "sharding_name": sharding["name"],
            "num_microbatches": pt["num_microbatches"],
        },
        "mfu_breakdown": {
            "mfu_pct": pt["mfu_pct"],
            "kernel_overhead_pct": pt["kernel_overhead_pct"],
            "pp_bubble_pct": pt["pp_bubble_pct"],
            "tp_comm_pct": pt["tp_comm_pct"],
            "dp_comm_pct": pt["dp_comm_pct"],
            "ep_pp_comm_pct": pt["ep_pp_comm_pct"],
            "comm_overhead_pct": pt["comm_overhead_pct"],
            "bubble_and_comm_pct": pt["bubble_and_comm_pct"],
            "step_time_s": pt["step_time_s"],
            "ideal_compute_s": pt["ideal_compute_s"],
            "dominant_loss_key": dominant_key,
            "dominant_loss_label": dominant_label,
        },
        "reliability": {
            "cluster_mtbf_hours": pt["cluster_mtbf_hours"],
            "ckpt_size_gb": pt["ckpt_size_gb"],
            "ckpt_write_min": pt["ckpt_write_min"],
            "daly_optimal_ckpt_min": pt["daly_optimal_ckpt_min"],
            "goodput_efficiency_pct": pt["goodput_efficiency_pct"],
            "checkpoint_overhead_pct": pt["checkpoint_overhead_pct"],
            "failure_rollback_pct": pt["failure_rollback_pct"],
            "recovery_downtime_pct": pt["recovery_downtime_pct"],
            "effective_goodput_pct": pt["effective_goodput_pct"],
            "expected_failures_per_run": pt["expected_failures_per_run"],
        },
        "economics": {
            "raw_tokens_per_sec": pt["raw_tokens_per_sec"],
            "effective_tokens_per_sec": pt["effective_tokens_per_sec"],
            "training_days": pt["training_days"],
            "total_gpu_hours": pt["total_gpu_hours"],
            "total_cost_usd_m": pt["total_cost_usd_m"],
            "cost_per_trillion_tokens_usd_m": pt["cost_per_trillion_tokens_usd_m"],
        },
        "scaling_curve": scaling_curve,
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


def verify_cluster_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Benchmark all 6 model x GPU presets, verify 8 physics invariants, and emit signed receipt."""
    preset_benchmarks: list[dict[str, Any]] = []
    by_key: dict[tuple[str, str], dict[str, Any]] = {}

    for model_id in MODEL_CATALOG:
        for gpu_id in GPU_CATALOG:
            sim = simulate_cluster({"model": model_id, "gpu": gpu_id, "num_gpus": 1024})
            by_key[(model_id, gpu_id)] = sim
            preset_benchmarks.append(
                {
                    "preset_id": f"{model_id}_{gpu_id}",
                    "model": model_id,
                    "model_name": sim["model"]["name"],
                    "architecture": sim["model"]["architecture"],
                    "gpu": gpu_id,
                    "gpu_name": sim["gpu"]["name"],
                    "num_gpus": sim["parallelism"]["num_gpus"],
                    "parallelism_label": (
                        f"DP={sim['parallelism']['dp']} / TP={sim['parallelism']['tp']} "
                        f"/ PP={sim['parallelism']['pp']} / EP={sim['parallelism']['ep']}"
                    ),
                    "mfu_pct": sim["mfu_breakdown"]["mfu_pct"],
                    "bubble_and_comm_pct": sim["mfu_breakdown"]["bubble_and_comm_pct"],
                    "goodput_efficiency_pct": sim["reliability"]["goodput_efficiency_pct"],
                    "effective_goodput_pct": sim["reliability"]["effective_goodput_pct"],
                    "cluster_mtbf_hours": sim["reliability"]["cluster_mtbf_hours"],
                    "effective_tokens_per_sec": sim["economics"]["effective_tokens_per_sec"],
                    "training_days": sim["economics"]["training_days"],
                    "total_cost_usd_m": sim["economics"]["total_cost_usd_m"],
                }
            )

    default_sim = by_key[("dense_70b", "h100_sxm")]
    b200_70b = by_key[("dense_70b", "b200")]
    scale_64 = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 64})
    scale_4096 = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 4096})
    pp1 = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024, "pp": 1})
    pp8 = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024, "pp": 8})
    low_nvlink = simulate_cluster(
        {"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024, "nvlink_bw_gb_s": 300.0}
    )
    low_ib = simulate_cluster(
        {"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024, "ib_bw_gb_s": 12.5}
    )
    low_mtbf = simulate_cluster(
        {"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024, "gpu_mtbf_hours": 4000.0}
    )

    curve = default_sim["scaling_curve"]
    curve_gpus = [pt["num_gpus"] for pt in curve]
    curve_tps = [pt["effective_tokens_per_sec"] for pt in curve]

    invariants = [
        {
            "id": "INV-01",
            "name": "all_six_presets_simulated_valid",
            "passed": (
                len(preset_benchmarks) == 6
                and all(
                    0.0 < b["effective_goodput_pct"] < b["mfu_pct"] < 100.0
                    and b["training_days"] > 0.0
                    and b["total_cost_usd_m"] > 0.0
                    for b in preset_benchmarks
                )
            ),
            "detail": f"{len(preset_benchmarks)}/6 model x GPU presets verified with bounded MFU, goodput, duration, and cost",
        },
        {
            "id": "INV-02",
            "name": "effective_goodput_strictly_below_raw_mfu",
            "passed": all(
                b["effective_goodput_pct"] < b["mfu_pct"]
                and b["goodput_efficiency_pct"] < 100.0
                for b in preset_benchmarks
            ),
            "detail": (
                f"70B H100 MFU={default_sim['mfu_breakdown']['mfu_pct']:.2f}% > "
                f"Effective Goodput={default_sim['reliability']['effective_goodput_pct']:.2f}%"
            ),
        },
        {
            "id": "INV-03",
            "name": "b200_beats_h100_on_throughput_and_wall_time",
            "passed": (
                b200_70b["economics"]["effective_tokens_per_sec"]
                > default_sim["economics"]["effective_tokens_per_sec"]
                and b200_70b["economics"]["training_days"]
                < default_sim["economics"]["training_days"]
            ),
            "detail": (
                f"B200 {b200_70b['economics']['effective_tokens_per_sec']:.0f} tok/s ({b200_70b['economics']['training_days']:.1f}d) "
                f"vs H100 {default_sim['economics']['effective_tokens_per_sec']:.0f} tok/s ({default_sim['economics']['training_days']:.1f}d)"
            ),
        },
        {
            "id": "INV-04",
            "name": "cluster_mtbf_and_goodput_efficiency_degrade_at_4096_gpus",
            "passed": (
                scale_4096["reliability"]["cluster_mtbf_hours"]
                < scale_64["reliability"]["cluster_mtbf_hours"]
                and scale_4096["reliability"]["goodput_efficiency_pct"]
                < scale_64["reliability"]["goodput_efficiency_pct"]
            ),
            "detail": (
                f"64 GPUs MTBF={scale_64['reliability']['cluster_mtbf_hours']:.2f}h ({scale_64['reliability']['goodput_efficiency_pct']:.2f}% eff) "
                f"-> 4096 GPUs MTBF={scale_4096['reliability']['cluster_mtbf_hours']:.2f}h ({scale_4096['reliability']['goodput_efficiency_pct']:.2f}% eff)"
            ),
        },
        {
            "id": "INV-05",
            "name": "pipeline_parallelism_increases_bubble_fraction",
            "passed": (
                pp1["mfu_breakdown"]["pp_bubble_pct"] == 0.0
                and pp8["mfu_breakdown"]["pp_bubble_pct"] > default_sim["mfu_breakdown"]["pp_bubble_pct"] > 0.0
            ),
            "detail": (
                f"PP=1 bubble={pp1['mfu_breakdown']['pp_bubble_pct']:.2f}% < "
                f"PP=2 bubble={default_sim['mfu_breakdown']['pp_bubble_pct']:.2f}% < "
                f"PP=8 bubble={pp8['mfu_breakdown']['pp_bubble_pct']:.2f}%"
            ),
        },
        {
            "id": "INV-06",
            "name": "bandwidth_throttle_degrades_mfu",
            "passed": (
                low_nvlink["mfu_breakdown"]["mfu_pct"] < default_sim["mfu_breakdown"]["mfu_pct"]
                and low_ib["mfu_breakdown"]["mfu_pct"] < default_sim["mfu_breakdown"]["mfu_pct"]
                and low_nvlink["mfu_breakdown"]["comm_overhead_pct"] > default_sim["mfu_breakdown"]["comm_overhead_pct"]
                and low_ib["mfu_breakdown"]["comm_overhead_pct"] > default_sim["mfu_breakdown"]["comm_overhead_pct"]
            ),
            "detail": (
                f"Baseline MFU={default_sim['mfu_breakdown']['mfu_pct']:.2f}% vs "
                f"NVLink 300GB/s={low_nvlink['mfu_breakdown']['mfu_pct']:.2f}%, "
                f"IB 12.5GB/s={low_ib['mfu_breakdown']['mfu_pct']:.2f}%"
            ),
        },
        {
            "id": "INV-07",
            "name": "lower_mtbf_reduces_goodput_and_raises_cost",
            "passed": (
                low_mtbf["reliability"]["effective_goodput_pct"]
                < default_sim["reliability"]["effective_goodput_pct"]
                and low_mtbf["economics"]["total_cost_usd_m"]
                > default_sim["economics"]["total_cost_usd_m"]
            ),
            "detail": (
                f"MTBF 24000h: goodput={default_sim['reliability']['effective_goodput_pct']:.2f}%, cost=${default_sim['economics']['total_cost_usd_m']:.2f}M -> "
                f"MTBF 4000h: goodput={low_mtbf['reliability']['effective_goodput_pct']:.2f}%, cost=${low_mtbf['economics']['total_cost_usd_m']:.2f}M"
            ),
        },
        {
            "id": "INV-08",
            "name": "scaling_curve_spans_64_to_4096_gpus_monotonically",
            "passed": (
                curve_gpus == list(SCALE_POINTS)
                and all(curve_tps[i] < curve_tps[i + 1] for i in range(len(curve_tps) - 1))
            ),
            "detail": (
                f"Scaling curve covers {curve_gpus[0]}..{curve_gpus[-1]} GPUs: "
                f"{curve_tps[0]:.0f} -> {curve_tps[-1]:.0f} eff tok/s"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "models_total": len(MODEL_CATALOG),
        "gpus_total": len(GPU_CATALOG),
        "presets_total": len(preset_benchmarks),
        "scale_points": list(SCALE_POINTS),
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": default_sim,
        "preset_benchmarks": preset_benchmarks,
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
    return verify_cluster_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="3D Distributed Training & Cluster Goodput Simulator CLI"
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Run all 6 model x GPU benchmarks & 8 invariants and write signed receipt",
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
        help="Print model catalog, GPU catalog, sharding modes, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --verify-all",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_cluster_catalog(), indent=2))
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
            f"(presets={data.get('presets_total')}, "
            f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
            f"sha256={data['receipt_sha256'][:16]}...)"
        )
        return 0

    if args.verify_all:
        receipt = verify_cluster_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        print(
            f"CLUSTER LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
            f"{receipt['presets_total']} presets verified -> {target} "
            f"(sha256={receipt['receipt_sha256'][:16]}...)"
        )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_cluster(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
