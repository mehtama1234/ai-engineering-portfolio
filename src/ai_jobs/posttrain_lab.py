"""Post-Training, LoRA/QLoRA & DPO/GRPO Alignment Lab (Python 3.10+ stdlib only).

Deterministic fine-tuning and RL alignment simulator across 7B, 32B, and 70B
base models and 5 post-training methods (Full SFT, LoRA, QLoRA, DPO, GRPO).
Computes exact trainable parameter counts, FP32 AdamW vs. 8-bit paged AdamW
optimizer VRAM, activation checkpointing memory, KL-divergence reward-hacking
drift curves, true win-rate vs. proxy reward tradeoff, and GPU-hour economics.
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
RECEIPT_PATH = REPO_ROOT / "experiments/results/posttrain_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "posttrain-lora-qlora-dpo-grpo-lab"
GIB = 1024.0 ** 3

MODEL_CATALOG: dict[str, dict[str, Any]] = {
    "base_7b": {
        "id": "base_7b",
        "name": "Llama / Qwen 7B",
        "params_b": 7.0,
        "layers": 32,
        "hidden_dim": 4096,
        "intermediate_dim": 14336,
        "num_heads": 32,
        "kv_heads": 8,
        "head_dim": 128,
    },
    "base_32b": {
        "id": "base_32b",
        "name": "Qwen-2.5 32B",
        "params_b": 32.0,
        "layers": 64,
        "hidden_dim": 5120,
        "intermediate_dim": 27648,
        "num_heads": 40,
        "kv_heads": 8,
        "head_dim": 128,
    },
    "base_70b": {
        "id": "base_70b",
        "name": "Llama-3 70B",
        "params_b": 70.0,
        "layers": 80,
        "hidden_dim": 8192,
        "intermediate_dim": 28672,
        "num_heads": 64,
        "kv_heads": 8,
        "head_dim": 128,
    },
}

METHOD_CATALOG: dict[str, dict[str, Any]] = {
    "sft": {
        "id": "sft",
        "label": "Full-Parameter SFT",
        "adapter_based": False,
        "base_weight_bytes": 2.0,
        "flops_per_param_token": 6.0,
        "seq_mult": 1.0,
        "step_overhead_mult": 1.00,
        "mfu": 0.42,
        "loss_start": 2.10,
        "loss_floor": 0.85,
        "base_win_rate_gain": 0.115,
        "kl_drift_rate": 0.55,
        "sweet_spot_kl": 4.5,
        "overopt_penalty_rate": 0.012,
        "proxy_gain": 0.26,
        "kl_beta_exp": 0.35,
    },
    "lora": {
        "id": "lora",
        "label": "LoRA (BF16 Base)",
        "adapter_based": True,
        "base_weight_bytes": 2.0,
        "flops_per_param_token": 4.2,
        "seq_mult": 1.0,
        "step_overhead_mult": 1.05,
        "mfu": 0.36,
        "loss_start": 2.10,
        "loss_floor": 0.90,
        "base_win_rate_gain": 0.100,
        "kl_drift_rate": 0.38,
        "sweet_spot_kl": 4.5,
        "overopt_penalty_rate": 0.009,
        "proxy_gain": 0.23,
        "kl_beta_exp": 0.35,
    },
    "qlora": {
        "id": "qlora",
        "label": "QLoRA (NF4 Base)",
        "adapter_based": True,
        "base_weight_bytes": 0.5625,
        "flops_per_param_token": 4.2,
        "seq_mult": 1.0,
        "step_overhead_mult": 1.28,
        "mfu": 0.28,
        "loss_start": 2.10,
        "loss_floor": 0.93,
        "base_win_rate_gain": 0.095,
        "kl_drift_rate": 0.35,
        "sweet_spot_kl": 4.5,
        "overopt_penalty_rate": 0.009,
        "proxy_gain": 0.22,
        "kl_beta_exp": 0.35,
    },
    "dpo": {
        "id": "dpo",
        "label": "DPO (Preference Alignment)",
        "adapter_based": True,
        "base_weight_bytes": 2.0,
        "flops_per_param_token": 4.8,
        "seq_mult": 2.0,
        "step_overhead_mult": 1.35,
        "mfu": 0.34,
        "loss_start": 0.693,
        "loss_floor": 0.24,
        "base_win_rate_gain": 0.185,
        "kl_drift_rate": 0.62,
        "sweet_spot_kl": 6.0,
        "overopt_penalty_rate": 0.014,
        "proxy_gain": 0.34,
        "kl_beta_exp": 0.72,
    },
    "grpo": {
        "id": "grpo",
        "label": "GRPO (Group RL, Critic-Free)",
        "adapter_based": True,
        "base_weight_bytes": 2.0,
        "flops_per_param_token": 4.6,
        "seq_mult": 1.0,
        "step_overhead_mult": 1.45,
        "mfu": 0.30,
        "loss_start": 1.15,
        "loss_floor": 0.32,
        "base_win_rate_gain": 0.235,
        "kl_drift_rate": 0.78,
        "sweet_spot_kl": 6.5,
        "overopt_penalty_rate": 0.016,
        "proxy_gain": 0.40,
        "kl_beta_exp": 0.72,
    },
}

OPTIMIZER_CATALOG: dict[str, dict[str, Any]] = {
    "adamw_fp32": {
        "id": "adamw_fp32",
        "label": "FP32 AdamW (Master + m + v)",
        "bytes_per_param": 12.0,
    },
    "paged_adamw_8bit": {
        "id": "paged_adamw_8bit",
        "label": "8-bit Paged AdamW (bnb)",
        "bytes_per_param": 2.25,
    },
}

GPU_CATALOG: dict[str, dict[str, Any]] = {
    "h100_80gb": {
        "id": "h100_80gb",
        "name": "H100 SXM 80GB",
        "vram_gb": 80.0,
        "bf16_tflops": 989.0,
        "hourly_usd": 3.20,
    },
    "h200_141gb": {
        "id": "h200_141gb",
        "name": "H200 SXM 141GB",
        "vram_gb": 141.0,
        "bf16_tflops": 989.0,
        "hourly_usd": 4.10,
    },
    "a100_80gb": {
        "id": "a100_80gb",
        "name": "A100 SXM 80GB",
        "vram_gb": 80.0,
        "bf16_tflops": 312.0,
        "hourly_usd": 1.90,
    },
    "l40s_48gb": {
        "id": "l40s_48gb",
        "name": "L40S 48GB",
        "vram_gb": 48.0,
        "bf16_tflops": 362.0,
        "hourly_usd": 1.15,
    },
}

TARGET_MODULES_OPTIONS: tuple[str, ...] = ("attn_only", "all_linear")

DEFAULT_CONFIG: dict[str, Any] = {
    "model": "base_32b",
    "method": "qlora",
    "optimizer": "paged_adamw_8bit",
    "gpu": "h100_80gb",
    "num_gpus": 2,
    "lora_rank": 16,
    "target_modules": "all_linear",
    "seq_len": 2048,
    "micro_batch_size": 4,
    "activation_checkpointing": True,
    "dataset_tokens_m": 20.0,
    "epochs": 2.0,
    "learning_rate_1e5": 5.0,
    "kl_beta": 0.04,
    "grpo_group_size": 8,
}

_ALLOWED_CONFIG_KEYS = frozenset(DEFAULT_CONFIG.keys())


def _round2(value: float) -> float:
    return round(float(value), 2)


def _round4(value: float) -> float:
    return round(float(value), 4)


def _validate_int(name: str, value: Any, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer between {low} and {high}")  # noqa: TRY004
    if value < low or value > high:
        raise ValueError(f"{name} must be between {low} and {high}, got {value}")
    return value


def _validate_float(
    name: str,
    value: Any,
    low: float,
    high: float,
    *,
    strict_low: bool = False,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")  # noqa: TRY004
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite, got {value!r}")
    if strict_low:
        if val <= low or val > high:
            raise ValueError(f"{name} must be in ({low}, {high}], got {val}")
    else:
        if val < low or val > high:
            raise ValueError(f"{name} must be in [{low}, {high}], got {val}")
    return val


def _validate_bool(name: str, value: Any) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a boolean, got {type(value).__name__}")  # noqa: TRY004
    return value


def list_profiles() -> dict[str, Any]:
    """Return deep copies of all model, method, optimizer, and GPU catalogs."""
    return {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "models": copy.deepcopy(MODEL_CATALOG),
        "methods": copy.deepcopy(METHOD_CATALOG),
        "optimizers": copy.deepcopy(OPTIMIZER_CATALOG),
        "gpus": copy.deepcopy(GPU_CATALOG),
        "target_modules_options": list(TARGET_MODULES_OPTIONS),
        "default_config": copy.deepcopy(DEFAULT_CONFIG),
    }


def simulate_posttrain(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic post-training VRAM, KL-drift, win-rate, and cost simulation."""
    if config is None:
        raw: dict[str, Any] = {}
    elif isinstance(config, dict):
        raw = config
    else:
        raise ValueError("config must be a dict or None")

    unknown_keys = sorted(set(raw.keys()) - _ALLOWED_CONFIG_KEYS)
    if unknown_keys:
        raise KeyError(f"Unknown config key(s): {', '.join(unknown_keys)}")

    merged = {**DEFAULT_CONFIG, **raw}

    model_key = merged["model"]
    if not isinstance(model_key, str) or model_key not in MODEL_CATALOG:
        raise KeyError(f"Unknown model: {model_key!r}")
    method_key = merged["method"]
    if not isinstance(method_key, str) or method_key not in METHOD_CATALOG:
        raise KeyError(f"Unknown method: {method_key!r}")
    opt_key = merged["optimizer"]
    if not isinstance(opt_key, str) or opt_key not in OPTIMIZER_CATALOG:
        raise KeyError(f"Unknown optimizer: {opt_key!r}")
    gpu_key = merged["gpu"]
    if not isinstance(gpu_key, str) or gpu_key not in GPU_CATALOG:
        raise KeyError(f"Unknown gpu: {gpu_key!r}")
    target_modules = merged["target_modules"]
    if not isinstance(target_modules, str) or target_modules not in TARGET_MODULES_OPTIONS:
        raise KeyError(f"Unknown target_modules: {target_modules!r}")

    num_gpus = _validate_int("num_gpus", merged["num_gpus"], 1, 64)
    lora_rank = _validate_int("lora_rank", merged["lora_rank"], 4, 256)
    seq_len = _validate_int("seq_len", merged["seq_len"], 256, 32768)
    micro_batch_size = _validate_int("micro_batch_size", merged["micro_batch_size"], 1, 64)
    activation_checkpointing = _validate_bool("activation_checkpointing", merged["activation_checkpointing"])
    dataset_tokens_m = _validate_float("dataset_tokens_m", merged["dataset_tokens_m"], 0.0, 2000.0, strict_low=True)
    epochs = _validate_float("epochs", merged["epochs"], 0.5, 8.0)
    learning_rate_1e5 = _validate_float("learning_rate_1e5", merged["learning_rate_1e5"], 0.5, 50.0)
    kl_beta = _validate_float("kl_beta", merged["kl_beta"], 0.005, 0.50)
    grpo_group_size = _validate_int("grpo_group_size", merged["grpo_group_size"], 2, 32)

    model = MODEL_CATALOG[model_key]
    method = METHOD_CATALOG[method_key]
    opt = OPTIMIZER_CATALOG[opt_key]
    gpu = GPU_CATALOG[gpu_key]

    # 1. Trainable Parameter Count
    total_params = round(model["params_b"] * 1e9)
    d = int(model["hidden_dim"])
    d_kv = int(model["kv_heads"]) * int(model["head_dim"])
    d_ff = int(model["intermediate_dim"])
    num_layers = int(model["layers"])

    if not method["adapter_based"]:
        trainable_params = total_params
    elif target_modules == "attn_only":
        trainable_params = num_layers * lora_rank * (6 * d + 2 * d_kv)
    else:
        trainable_params = num_layers * lora_rank * (9 * d + 2 * d_kv + 3 * d_ff)

    trainable_pct = (trainable_params / total_params) * 100.0
    frozen_params = total_params - trainable_params

    # 2. Memory / VRAM Breakdown (GiB)
    base_weights_gb = (total_params * method["base_weight_bytes"]) / GIB
    adapter_weights_gb = 0.0 if not method["adapter_based"] else (trainable_params * 2.0) / GIB
    gradients_gb = (trainable_params * 2.0) / GIB
    optimizer_gb = (trainable_params * opt["bytes_per_param"]) / GIB

    effective_seq_mult = (1.0 + 0.35 * grpo_group_size) if method_key == "grpo" else float(method["seq_mult"])

    if activation_checkpointing:
        act_bytes = micro_batch_size * seq_len * d * (2.0 * num_layers + 34.0) * effective_seq_mult
    else:
        act_bytes = micro_batch_size * seq_len * d * (34.0 * num_layers) * effective_seq_mult
    activations_gb = act_bytes / GIB
    activations_no_ckpt_gb = (micro_batch_size * seq_len * d * (34.0 * num_layers) * effective_seq_mult) / GIB
    ckpt_savings_gb = activations_no_ckpt_gb - activations_gb

    overhead_gb = 1.8 + 0.04 * (base_weights_gb + adapter_weights_gb)
    total_state_gb = base_weights_gb + adapter_weights_gb + gradients_gb + optimizer_gb
    shard_eff = 1.0 if num_gpus == 1 else 0.94
    sharded_state_gb_per_gpu = total_state_gb / (num_gpus * shard_eff)
    vram_per_gpu_gb = sharded_state_gb_per_gpu + activations_gb + overhead_gb
    gpu_vram_gb = float(gpu["vram_gb"])
    vram_headroom_gb = gpu_vram_gb - vram_per_gpu_gb
    vram_utilization_pct = (vram_per_gpu_gb / gpu_vram_gb) * 100.0
    oom = vram_per_gpu_gb > gpu_vram_gb

    available_for_state = gpu_vram_gb - activations_gb - overhead_gb
    if available_for_state <= 0.0:
        min_gpus_required: int | None = None
    elif total_state_gb <= available_for_state:
        min_gpus_required = 1
    else:
        min_gpus_required = max(2, math.ceil(total_state_gb / (0.94 * available_for_state)))

    # 3. KL-Divergence Reward-Hacking Drift Curve & Win-Rate vs. KL Tradeoff
    opt_scale = epochs * ((learning_rate_1e5 / 5.0) ** 0.45)
    kl_reg_factor = (0.04 / kl_beta) ** method["kl_beta_exp"]
    rank_capacity = 1.0 if not method["adapter_based"] else min(1.08, 0.86 + 0.055 * math.log2(lora_rank))
    sweet = float(method["sweet_spot_kl"])

    training_curve: list[dict[str, Any]] = []
    peak_win_rate_raw = -1.0
    peak_win_rate_kl_raw = 0.0
    final_kl_raw = 0.0
    final_loss_raw = 0.0
    final_proxy_raw = 0.0
    final_win_raw = 0.0

    for step_idx in range(13):
        u = step_idx / 12.0
        kl_nats = method["kl_drift_rate"] * opt_scale * kl_reg_factor * (u ** 1.35) * 4.5
        loss = method["loss_floor"] + (method["loss_start"] - method["loss_floor"]) * math.exp(
            -2.6 * u * (opt_scale ** 0.5)
        )
        proxy_reward = min(
            0.99,
            0.50 + method["proxy_gain"] * (1.0 - math.exp(-0.55 * kl_nats)) + 0.015 * math.sqrt(kl_nats),
        )
        gain = method["base_win_rate_gain"] * rank_capacity * (1.0 - math.exp(-kl_nats / (0.42 * sweet)))
        hack_pen = method["overopt_penalty_rate"] * (max(0.0, kl_nats - sweet) ** 1.45)
        true_win_rate = max(0.35, min(0.95, 0.50 + gain - hack_pen))

        if true_win_rate > peak_win_rate_raw:
            peak_win_rate_raw = true_win_rate
            peak_win_rate_kl_raw = kl_nats

        if step_idx == 12:
            final_kl_raw = kl_nats
            final_loss_raw = loss
            final_proxy_raw = proxy_reward
            final_win_raw = true_win_rate

        training_curve.append(
            {
                "step_idx": step_idx,
                "progress_pct": _round2(u * 100.0),
                "loss": _round4(loss),
                "kl_nats": _round2(kl_nats),
                "proxy_reward": _round4(proxy_reward),
                "true_win_rate": _round4(true_win_rate),
            }
        )

    reward_hacking_gap_raw = max(0.0, peak_win_rate_raw - final_win_raw)
    reward_hacking_detected = (final_kl_raw > sweet * 1.35) and (reward_hacking_gap_raw >= 0.015)

    # 4. Compute & GPU-Hour Economics
    total_tokens = dataset_tokens_m * 1e6 * epochs * effective_seq_mult
    ckpt_compute_mult = 1.28 if activation_checkpointing else 1.0
    total_flops = (
        method["flops_per_param_token"]
        * total_params
        * total_tokens
        * method["step_overhead_mult"]
        * ckpt_compute_mult
    )
    scale_eff = 1.0 if num_gpus == 1 else max(0.55, 1.0 - 0.04 * math.log2(num_gpus))
    cluster_tflops = gpu["bf16_tflops"] * num_gpus * method["mfu"] * scale_eff
    wall_hours = total_flops / (cluster_tflops * 1e12 * 3600.0)
    gpu_hours = wall_hours * num_gpus
    total_cost_usd = gpu_hours * gpu["hourly_usd"]
    cost_per_1m_tokens_usd = total_cost_usd / max(0.001, dataset_tokens_m * epochs)

    normalized_config = {
        "model": model_key,
        "method": method_key,
        "optimizer": opt_key,
        "gpu": gpu_key,
        "num_gpus": num_gpus,
        "lora_rank": lora_rank,
        "target_modules": target_modules,
        "seq_len": seq_len,
        "micro_batch_size": micro_batch_size,
        "activation_checkpointing": activation_checkpointing,
        "dataset_tokens_m": _round2(dataset_tokens_m),
        "epochs": _round2(epochs),
        "learning_rate_1e5": _round2(learning_rate_1e5),
        "kl_beta": _round4(kl_beta),
        "grpo_group_size": grpo_group_size,
    }

    return {
        "config": normalized_config,
        "model_info": {
            "id": model["id"],
            "name": model["name"],
            "params_b": model["params_b"],
            "layers": num_layers,
            "hidden_dim": d,
        },
        "method_info": {
            "id": method["id"],
            "label": method["label"],
            "adapter_based": bool(method["adapter_based"]),
        },
        "parameters": {
            "total_params": total_params,
            "trainable_params": trainable_params,
            "frozen_params": frozen_params,
            "trainable_pct": _round4(trainable_pct),
        },
        "memory": {
            "base_weights_gb": _round2(base_weights_gb),
            "adapter_weights_gb": _round2(adapter_weights_gb),
            "gradients_gb": _round2(gradients_gb),
            "optimizer_gb": _round2(optimizer_gb),
            "activations_gb": _round2(activations_gb),
            "activations_no_ckpt_gb": _round2(activations_no_ckpt_gb),
            "ckpt_savings_gb": _round2(ckpt_savings_gb),
            "overhead_gb": _round2(overhead_gb),
            "sharded_state_gb_per_gpu": _round2(sharded_state_gb_per_gpu),
            "vram_per_gpu_gb": _round2(vram_per_gpu_gb),
            "gpu_vram_gb": _round2(gpu_vram_gb),
            "vram_headroom_gb": _round2(vram_headroom_gb),
            "vram_utilization_pct": _round2(vram_utilization_pct),
            "oom": oom,
            "min_gpus_required": min_gpus_required,
        },
        "alignment": {
            "final_loss": _round4(final_loss_raw),
            "final_kl_nats": _round2(final_kl_raw),
            "sweet_spot_kl_nats": _round2(sweet),
            "final_win_rate": _round4(final_win_raw),
            "final_proxy_reward": _round4(final_proxy_raw),
            "peak_win_rate": _round4(peak_win_rate_raw),
            "peak_win_rate_kl_nats": _round2(peak_win_rate_kl_raw),
            "reward_hacking_gap": _round4(reward_hacking_gap_raw),
            "reward_hacking_detected": reward_hacking_detected,
        },
        "economics": {
            "wall_hours": _round2(wall_hours),
            "gpu_hours": _round2(gpu_hours),
            "total_cost_usd": _round2(total_cost_usd),
            "cost_per_1m_tokens_usd": _round2(cost_per_1m_tokens_usd),
            "cluster_tflops": _round2(cluster_tflops),
        },
        "training_curve": training_curve,
        "mode": "live_python_simulator",
    }


def sign_receipt(body: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical SHA-256 receipt_sha256 over sorted compact JSON."""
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


def verify_posttrain_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Verify all 5 post-training methods + 8 physics/alignment invariants and emit a signed receipt."""
    method_configs: dict[str, dict[str, Any]] = {
        "sft": {
            **DEFAULT_CONFIG,
            "model": "base_32b",
            "method": "sft",
            "optimizer": "paged_adamw_8bit",
            "gpu": "h100_80gb",
            "num_gpus": 4,
            "activation_checkpointing": True,
        },
        "lora": {
            **DEFAULT_CONFIG,
            "model": "base_32b",
            "method": "lora",
            "optimizer": "paged_adamw_8bit",
            "gpu": "h100_80gb",
            "num_gpus": 2,
            "activation_checkpointing": True,
        },
        "qlora": {
            **DEFAULT_CONFIG,
            "model": "base_32b",
            "method": "qlora",
            "optimizer": "paged_adamw_8bit",
            "gpu": "h100_80gb",
            "num_gpus": 1,
            "activation_checkpointing": True,
        },
        "dpo": {
            **DEFAULT_CONFIG,
            "model": "base_32b",
            "method": "dpo",
            "optimizer": "paged_adamw_8bit",
            "gpu": "h100_80gb",
            "num_gpus": 2,
            "kl_beta": 0.05,
            "epochs": 2.0,
            "activation_checkpointing": True,
        },
        "grpo": {
            **DEFAULT_CONFIG,
            "model": "base_7b",
            "method": "grpo",
            "optimizer": "paged_adamw_8bit",
            "gpu": "h100_80gb",
            "num_gpus": 2,
            "kl_beta": 0.05,
            "epochs": 2.0,
            "grpo_group_size": 8,
            "activation_checkpointing": True,
        },
    }

    method_benchmarks: list[dict[str, Any]] = []
    for method_id in METHOD_CATALOG:
        sim = simulate_posttrain(method_configs[method_id])
        method_benchmarks.append(
            {
                "method": method_id,
                "label": sim["method_info"]["label"],
                "model": sim["config"]["model"],
                "model_name": sim["model_info"]["name"],
                "optimizer": sim["config"]["optimizer"],
                "gpu": sim["config"]["gpu"],
                "num_gpus": sim["config"]["num_gpus"],
                "trainable_params": sim["parameters"]["trainable_params"],
                "trainable_pct": sim["parameters"]["trainable_pct"],
                "vram_per_gpu_gb": sim["memory"]["vram_per_gpu_gb"],
                "gpu_vram_gb": sim["memory"]["gpu_vram_gb"],
                "oom": sim["memory"]["oom"],
                "final_kl_nats": sim["alignment"]["final_kl_nats"],
                "final_win_rate": sim["alignment"]["final_win_rate"],
                "reward_hacking_detected": sim["alignment"]["reward_hacking_detected"],
                "gpu_hours": sim["economics"]["gpu_hours"],
                "total_cost_usd": sim["economics"]["total_cost_usd"],
            }
        )

    # 8 Physics & Alignment Invariants
    m_7b = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_7b", "method": "lora", "num_gpus": 2})
    m_32b = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_32b", "method": "lora", "num_gpus": 2})
    m_70b = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_70b", "method": "lora", "num_gpus": 4})

    v_qlora = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_32b", "method": "qlora", "num_gpus": 4})
    v_lora = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_32b", "method": "lora", "num_gpus": 4})
    v_sft = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_32b", "method": "sft", "num_gpus": 4})

    opt_fp32 = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_7b", "method": "sft", "optimizer": "adamw_fp32", "num_gpus": 4})
    opt_8bit = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_7b", "method": "sft", "optimizer": "paged_adamw_8bit", "num_gpus": 4})

    ckpt_on = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_32b", "method": "qlora", "activation_checkpointing": True})
    ckpt_off = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_32b", "method": "qlora", "activation_checkpointing": False})

    rank_16 = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_32b", "method": "lora", "lora_rank": 16})
    rank_64 = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_32b", "method": "lora", "lora_rank": 64})

    grpo_reg = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_7b", "method": "grpo", "kl_beta": 0.05, "epochs": 2.0})
    grpo_hack = simulate_posttrain({**DEFAULT_CONFIG, "model": "base_7b", "method": "grpo", "kl_beta": 0.005, "epochs": 5.0})

    oom_case = simulate_posttrain({
        **DEFAULT_CONFIG,
        "model": "base_70b",
        "method": "sft",
        "optimizer": "adamw_fp32",
        "gpu": "h100_80gb",
        "num_gpus": 1,
        "activation_checkpointing": True,
    })

    invariants = [
        {
            "id": "INV-01",
            "name": "five_methods_matrix_verified",
            "passed": len(method_benchmarks) == 5 and all(not b["oom"] for b in method_benchmarks),
            "detail": f"{len(method_benchmarks)}/5 post-training methods verified without OOM",
        },
        {
            "id": "INV-02",
            "name": "three_model_scales_monotonic",
            "passed": (
                m_7b["parameters"]["trainable_params"]
                < m_32b["parameters"]["trainable_params"]
                < m_70b["parameters"]["trainable_params"]
                and m_7b["memory"]["base_weights_gb"]
                < m_32b["memory"]["base_weights_gb"]
                < m_70b["memory"]["base_weights_gb"]
            ),
            "detail": (
                f"Base weights 7B {m_7b['memory']['base_weights_gb']}GB < "
                f"32B {m_32b['memory']['base_weights_gb']}GB < "
                f"70B {m_70b['memory']['base_weights_gb']}GB"
            ),
        },
        {
            "id": "INV-03",
            "name": "qlora_saves_vram_vs_lora_and_sft",
            "passed": (
                v_qlora["memory"]["vram_per_gpu_gb"]
                < v_lora["memory"]["vram_per_gpu_gb"]
                < v_sft["memory"]["vram_per_gpu_gb"]
            ),
            "detail": (
                f"32B (4xH100): QLoRA {v_qlora['memory']['vram_per_gpu_gb']}GB < "
                f"LoRA {v_lora['memory']['vram_per_gpu_gb']}GB < "
                f"SFT {v_sft['memory']['vram_per_gpu_gb']}GB"
            ),
        },
        {
            "id": "INV-04",
            "name": "paged_8bit_adamw_reduces_optimizer_vram",
            "passed": (
                opt_8bit["memory"]["optimizer_gb"] > 0.0
                and opt_fp32["memory"]["optimizer_gb"] / opt_8bit["memory"]["optimizer_gb"] > 5.0
            ),
            "detail": (
                f"7B SFT optimizer VRAM: FP32 {opt_fp32['memory']['optimizer_gb']}GB vs "
                f"8-bit paged {opt_8bit['memory']['optimizer_gb']}GB "
                f"({opt_fp32['memory']['optimizer_gb'] / opt_8bit['memory']['optimizer_gb']:.2f}x reduction)"
            ),
        },
        {
            "id": "INV-05",
            "name": "activation_checkpointing_reduces_activation_vram",
            "passed": (
                ckpt_off["memory"]["activations_gb"] / ckpt_on["memory"]["activations_gb"] > 8.0
                and ckpt_on["economics"]["wall_hours"] > ckpt_off["economics"]["wall_hours"]
            ),
            "detail": (
                f"32B activations: {ckpt_off['memory']['activations_gb']}GB -> "
                f"{ckpt_on['memory']['activations_gb']}GB "
                f"({ckpt_off['memory']['activations_gb'] / ckpt_on['memory']['activations_gb']:.1f}x reduction)"
            ),
        },
        {
            "id": "INV-06",
            "name": "lora_rank_scales_trainable_params",
            "passed": rank_64["parameters"]["trainable_params"] == 4 * rank_16["parameters"]["trainable_params"],
            "detail": (
                f"rank=16 ({rank_16['parameters']['trainable_params']:,}) * 4 == "
                f"rank=64 ({rank_64['parameters']['trainable_params']:,})"
            ),
        },
        {
            "id": "INV-07",
            "name": "low_kl_beta_triggers_reward_hacking",
            "passed": (
                grpo_hack["alignment"]["reward_hacking_detected"] is True
                and grpo_reg["alignment"]["reward_hacking_detected"] is False
                and grpo_hack["alignment"]["final_kl_nats"] > grpo_reg["alignment"]["final_kl_nats"]
                and grpo_hack["alignment"]["final_win_rate"] < grpo_reg["alignment"]["final_win_rate"]
            ),
            "detail": (
                f"GRPO KL {grpo_reg['alignment']['final_kl_nats']} -> {grpo_hack['alignment']['final_kl_nats']} nats, "
                f"win-rate {grpo_reg['alignment']['final_win_rate']:.3f} -> {grpo_hack['alignment']['final_win_rate']:.3f}"
            ),
        },
        {
            "id": "INV-08",
            "name": "oom_detected_when_vram_exceeded",
            "passed": oom_case["memory"]["oom"] is True and oom_case["memory"]["vram_headroom_gb"] < 0.0,
            "detail": (
                f"70B SFT FP32 1xH100 requires {oom_case['memory']['vram_per_gpu_gb']}GB / "
                f"{oom_case['memory']['gpu_vram_gb']}GB (min GPUs: {oom_case['memory']['min_gpus_required']})"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "models_total": len(MODEL_CATALOG),
        "methods_total": len(METHOD_CATALOG),
        "optimizers_total": len(OPTIMIZER_CATALOG),
        "gpus_total": len(GPU_CATALOG),
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": simulate_posttrain(DEFAULT_CONFIG),
        "method_benchmarks": method_benchmarks,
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
    return verify_posttrain_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Post-Training, LoRA/QLoRA & DPO/GRPO Alignment Lab CLI"
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Run all 5 method benchmarks & 8 invariants and write signed receipt",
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
        help="Print model, method, optimizer, and GPU catalogs as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --verify-all",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_profiles(), indent=2))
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
            f"(methods={data.get('methods_total')}, "
            f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
            f"sha256={data['receipt_sha256'][:16]}...)"
        )
        return 0

    if args.verify_all:
        receipt = verify_posttrain_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        print(
            f"POSTTRAIN SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
            f"{receipt['methods_total']} methods verified -> {target} "
            f"(sha256={receipt['receipt_sha256'][:16]}...)"
        )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_posttrain(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
