"""GPU Roofline & 24-Hour Diurnal Autoscaling Simulator (Python 3.10+ stdlib only).

Models hardware-to-cloud LLM inference across 6 accelerator profiles
(H100 SXM, H200 SXM, B200 SXM, A100 80GB, L40S 48GB, Apple M3 Ultra),
FP16/FP8/INT4 quantization, continuous batching, speculative decoding,
prefix cache hit rate, and disaggregated prefill/decode pools.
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
RECEIPT_PATH = REPO_ROOT / "experiments/results/roofline_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "gpu-roofline-diurnal-simulator"

ACCELERATOR_CATALOG: dict[str, dict[str, Any]] = {
    "h100_sxm": {
        "id": "h100_sxm",
        "name": "H100 SXM 80GB",
        "vendor": "NVIDIA Hopper",
        "vram_gb": 80.0,
        "hbm_bw_gbps": 3350.0,
        "fp16_tflops": 989.0,
        "fp8_tflops": 1979.0,
        "int4_tops": 1979.0,
        "hourly_usd": 3.20,
        "tdp_w": 700.0,
        "base_overhead_gb": 2.4,
    },
    "h200_sxm": {
        "id": "h200_sxm",
        "name": "H200 SXM 141GB",
        "vendor": "NVIDIA Hopper HBM3e",
        "vram_gb": 141.0,
        "hbm_bw_gbps": 4800.0,
        "fp16_tflops": 989.0,
        "fp8_tflops": 1979.0,
        "int4_tops": 1979.0,
        "hourly_usd": 4.10,
        "tdp_w": 700.0,
        "base_overhead_gb": 2.8,
    },
    "b200_sxm": {
        "id": "b200_sxm",
        "name": "B200 SXM 192GB",
        "vendor": "NVIDIA Blackwell",
        "vram_gb": 192.0,
        "hbm_bw_gbps": 8000.0,
        "fp16_tflops": 2250.0,
        "fp8_tflops": 4500.0,
        "int4_tops": 9000.0,
        "hourly_usd": 6.50,
        "tdp_w": 1000.0,
        "base_overhead_gb": 3.5,
    },
    "a100_80gb": {
        "id": "a100_80gb",
        "name": "A100 SXM 80GB",
        "vendor": "NVIDIA Ampere",
        "vram_gb": 80.0,
        "hbm_bw_gbps": 2039.0,
        "fp16_tflops": 312.0,
        "fp8_tflops": 312.0,
        "int4_tops": 624.0,
        "hourly_usd": 1.90,
        "tdp_w": 400.0,
        "base_overhead_gb": 2.2,
    },
    "l40s_48gb": {
        "id": "l40s_48gb",
        "name": "L40S 48GB",
        "vendor": "NVIDIA Ada Lovelace",
        "vram_gb": 48.0,
        "hbm_bw_gbps": 864.0,
        "fp16_tflops": 362.0,
        "fp8_tflops": 733.0,
        "int4_tops": 733.0,
        "hourly_usd": 1.15,
        "tdp_w": 350.0,
        "base_overhead_gb": 1.8,
    },
    "m3_ultra": {
        "id": "m3_ultra",
        "name": "Apple M3 Ultra 192GB",
        "vendor": "Apple Silicon Unified",
        "vram_gb": 192.0,
        "hbm_bw_gbps": 800.0,
        "fp16_tflops": 54.0,
        "fp8_tflops": 54.0,
        "int4_tops": 108.0,
        "hourly_usd": 0.45,
        "tdp_w": 140.0,
        "base_overhead_gb": 4.0,
    },
}

QUANT_CATALOG: dict[str, dict[str, Any]] = {
    "fp16": {
        "id": "fp16",
        "label": "FP16 / BF16",
        "weight_bytes": 2.0,
        "kv_bytes": 2.0,
        "tflops_key": "fp16_tflops",
        "compute_eff": 0.62,
        "bw_eff": 0.78,
    },
    "fp8": {
        "id": "fp8",
        "label": "FP8 (E4M3)",
        "weight_bytes": 1.0,
        "kv_bytes": 1.0,
        "tflops_key": "fp8_tflops",
        "compute_eff": 0.58,
        "bw_eff": 0.76,
    },
    "int4": {
        "id": "int4",
        "label": "INT4 (AWQ/GPTQ)",
        "weight_bytes": 0.55,
        "kv_bytes": 1.0,
        "tflops_key": "int4_tops",
        "compute_eff": 0.50,
        "bw_eff": 0.72,
    },
}

MODEL_CATALOG: dict[str, dict[str, Any]] = {
    "llama_8b": {
        "id": "llama_8b",
        "name": "Llama-3 8B",
        "params_b": 8.0,
        "layers": 32,
        "kv_heads": 8,
        "head_dim": 128,
    },
    "qwen_14b": {
        "id": "qwen_14b",
        "name": "Qwen-2.5 14B",
        "params_b": 14.0,
        "layers": 40,
        "kv_heads": 8,
        "head_dim": 128,
    },
    "coder_32b": {
        "id": "coder_32b",
        "name": "Qwen-2.5 Coder 32B",
        "params_b": 32.0,
        "layers": 64,
        "kv_heads": 8,
        "head_dim": 128,
    },
    "llama_70b": {
        "id": "llama_70b",
        "name": "Llama-3 70B",
        "params_b": 70.0,
        "layers": 80,
        "kv_heads": 8,
        "head_dim": 128,
    },
}

# 24-hour UTC diurnal traffic multiplier (00:00..23:00):
# Night trough 0.28x (03:00-05:00), morning ramp, business peak 1.00x (14:00-17:00), evening taper.
DIURNAL_CURVE_24H: tuple[float, ...] = (
    0.42, 0.36, 0.31, 0.28, 0.28, 0.30,
    0.38, 0.52, 0.68, 0.82, 0.90, 0.94,
    0.96, 0.98, 1.00, 1.00, 0.99, 0.95,
    0.88, 0.78, 0.68, 0.58, 0.50, 0.45,
)

DEFAULT_CONFIG: dict[str, Any] = {
    "accelerator": "h100_sxm",
    "model": "llama_70b",
    "quantization": "fp8",
    "tp_degree": 2,
    "batch_size": 16,
    "prompt_tokens": 2048,
    "output_tokens": 512,
    "prefix_cache_hit_rate": 0.35,
    "peak_qps": 40.0,
    "target_util": 0.75,
    "continuous_batching": True,
    "speculative_decoding": False,
    "disaggregated_prefill_decode": True,
}

_ALLOWED_CONFIG_KEYS = frozenset(DEFAULT_CONFIG.keys())
_ROOFLINE_SAMPLE_AIS: tuple[float, ...] = (
    0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0,
    128.0, 256.0, 512.0, 1024.0, 2048.0, 4096.0,
)


def _round2(value: float) -> float:
    return round(float(value), 2)


def _validate_int(name: str, value: Any, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer between {low} and {high}")  # noqa: TRY004
    if value < low or value > high:
        raise ValueError(f"{name} must be between {low} and {high}, got {value}")
    return value


def _validate_float(name: str, value: Any, low: float, high: float, *, strict_low: bool = False) -> float:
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
    """Return deep copies of all accelerator, model, quantization, and diurnal catalogs."""
    return {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "accelerators": copy.deepcopy(ACCELERATOR_CATALOG),
        "models": copy.deepcopy(MODEL_CATALOG),
        "quantizations": copy.deepcopy(QUANT_CATALOG),
        "diurnal_curve_24h": list(DIURNAL_CURVE_24H),
        "default_config": copy.deepcopy(DEFAULT_CONFIG),
    }


def simulate_roofline(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic roofline, VRAM/KV-cache, latency, and 24h diurnal autoscaling physics."""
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

    accel_key = merged["accelerator"]
    if not isinstance(accel_key, str) or accel_key not in ACCELERATOR_CATALOG:
        raise KeyError(f"Unknown accelerator: {accel_key!r}")
    model_key = merged["model"]
    if not isinstance(model_key, str) or model_key not in MODEL_CATALOG:
        raise KeyError(f"Unknown model: {model_key!r}")
    quant_key = merged["quantization"]
    if not isinstance(quant_key, str) or quant_key not in QUANT_CATALOG:
        raise KeyError(f"Unknown quantization: {quant_key!r}")

    tp_degree = _validate_int("tp_degree", merged["tp_degree"], 1, 8)
    batch_size = _validate_int("batch_size", merged["batch_size"], 1, 256)
    prompt_tokens = _validate_int("prompt_tokens", merged["prompt_tokens"], 1, 131072)
    output_tokens = _validate_int("output_tokens", merged["output_tokens"], 1, 32768)
    prefix_cache_hit_rate = _validate_float("prefix_cache_hit_rate", merged["prefix_cache_hit_rate"], 0.0, 0.95)
    peak_qps = _validate_float("peak_qps", merged["peak_qps"], 0.0, 100000.0, strict_low=True)
    target_util = _validate_float("target_util", merged["target_util"], 0.10, 0.99)
    continuous_batching = _validate_bool("continuous_batching", merged["continuous_batching"])
    speculative_decoding = _validate_bool("speculative_decoding", merged["speculative_decoding"])
    disaggregated = _validate_bool("disaggregated_prefill_decode", merged["disaggregated_prefill_decode"])

    accel = ACCELERATOR_CATALOG[accel_key]
    model = MODEL_CATALOG[model_key]
    quant = QUANT_CATALOG[quant_key]

    # 1. Hardware roofline ridge point
    peak_tflops = float(accel[quant["tflops_key"]])
    hbm_bw_gbps = float(accel["hbm_bw_gbps"])
    ridge_point = (peak_tflops * 1000.0) / hbm_bw_gbps

    # 2. Memory & KV-cache ceiling (per GPU)
    weights_gb_per_gpu = (model["params_b"] * quant["weight_bytes"]) / tp_degree
    seq_len = prompt_tokens + output_tokens
    kv_bytes_per_token = 2.0 * model["layers"] * model["kv_heads"] * model["head_dim"] * quant["kv_bytes"]
    kv_cache_gb_per_gpu = (kv_bytes_per_token * seq_len * batch_size / (1024.0 ** 3)) / tp_degree
    overhead_gb_per_gpu = accel["base_overhead_gb"] + 0.08 * weights_gb_per_gpu
    vram_used_gb = weights_gb_per_gpu + kv_cache_gb_per_gpu + overhead_gb_per_gpu
    vram_gb = float(accel["vram_gb"])
    vram_headroom_gb = vram_gb - vram_used_gb
    vram_utilization_pct = (vram_used_gb / vram_gb) * 100.0
    oom = vram_used_gb > vram_gb

    # 3. Arithmetic intensity (FLOPs/byte) — Prefill vs Decode
    eff_prompt_tokens = prompt_tokens * (1.0 - 0.80 * prefix_cache_hit_rate)
    prefill_flops = 2.0 * model["params_b"] * 1e9 * eff_prompt_tokens * batch_size
    prefill_bytes = (weights_gb_per_gpu * tp_degree + kv_cache_gb_per_gpu * tp_degree * 0.5) * 1e9
    prefill_ai = prefill_flops / max(1.0, prefill_bytes)
    prefill_regime = "compute_bound" if prefill_ai >= ridge_point else "memory_bandwidth_bound"
    attainable_prefill_tflops = min(peak_tflops, (prefill_ai * hbm_bw_gbps) / 1000.0)

    decode_flops_per_step = 2.0 * model["params_b"] * 1e9 * batch_size
    decode_bytes_per_step = (weights_gb_per_gpu * tp_degree + 0.5 * kv_cache_gb_per_gpu * tp_degree) * 1e9
    decode_ai = decode_flops_per_step / max(1.0, decode_bytes_per_step)
    decode_regime = "compute_bound" if decode_ai >= ridge_point else "memory_bandwidth_bound"
    attainable_decode_tflops = min(peak_tflops, (decode_ai * hbm_bw_gbps) / 1000.0)

    # 4. TTFT & ITL (ms/token) + per-replica throughput
    tp_eff = 1.0 if tp_degree == 1 else tp_degree * (1.0 - 0.06 * math.log2(tp_degree))

    prefill_compute_s = prefill_flops / (peak_tflops * 1e12 * quant["compute_eff"] * tp_eff)
    prefill_bw_s = prefill_bytes / (hbm_bw_gbps * 1e9 * quant["bw_eff"] * tp_eff)
    ttft_ms = max(prefill_compute_s, prefill_bw_s) * 1000.0 * (0.85 if disaggregated else 1.0)

    decode_compute_s = decode_flops_per_step / (peak_tflops * 1e12 * quant["compute_eff"] * tp_eff)
    decode_bw_s = decode_bytes_per_step / (hbm_bw_gbps * 1e9 * quant["bw_eff"] * tp_eff)
    itl_base_ms = max(decode_compute_s, decode_bw_s) * 1000.0
    batch_factor = 1.0 + (0.012 if continuous_batching else 0.045) * (batch_size - 1)
    spec_speedup = 1.45 if speculative_decoding else 1.0
    disagg_itl_factor = 1.0 if disaggregated else 1.18
    itl_ms = (itl_base_ms * batch_factor * disagg_itl_factor) / spec_speedup

    e2e_ms = ttft_ms + itl_ms * output_tokens
    tokens_per_sec_per_replica = (batch_size * (1.0 if continuous_batching else 0.65)) / max(0.0001, itl_ms / 1000.0)
    prefill_req_per_sec_per_replica = (batch_size * (1.0 if continuous_batching else 0.70)) / max(0.001, ttft_ms / 1000.0)

    # 5. 24-hour diurnal autoscaling vs static peak provisioning
    raw_hours: list[dict[str, Any]] = []
    static_peak_gpus = 0
    for hour, mult in enumerate(DIURNAL_CURVE_24H):
        qps_h = peak_qps * mult
        req_tok_per_s = qps_h * output_tokens
        if disaggregated:
            prefill_replicas_h = max(1, math.ceil(qps_h / max(0.1, prefill_req_per_sec_per_replica * target_util)))
            decode_replicas_h = max(1, math.ceil(req_tok_per_s / max(1.0, tokens_per_sec_per_replica * target_util)))
            autoscale_replicas_h = prefill_replicas_h + decode_replicas_h
        else:
            prefill_replicas_h = 0
            decode_replicas_h = max(1, math.ceil(req_tok_per_s / max(1.0, tokens_per_sec_per_replica * target_util)))
            autoscale_replicas_h = decode_replicas_h
        autoscale_gpus_h = autoscale_replicas_h * tp_degree
        static_peak_gpus = max(static_peak_gpus, autoscale_gpus_h)
        raw_hours.append(
            {
                "hour": hour,
                "load_multiplier": mult,
                "qps": qps_h,
                "prefill_replicas": prefill_replicas_h,
                "decode_replicas": decode_replicas_h,
                "autoscale_replicas": autoscale_replicas_h,
                "autoscale_gpus": autoscale_gpus_h,
            }
        )

    hourly_usd_rate = float(accel["hourly_usd"])
    static_hourly_usd = static_peak_gpus * hourly_usd_rate
    diurnal_24h: list[dict[str, Any]] = []
    daily_autoscale_usd = 0.0
    daily_static_usd = 0.0
    daily_output_tokens = 0.0
    total_autoscale_gpu_hours = 0

    for row in raw_hours:
        auto_usd = row["autoscale_gpus"] * hourly_usd_rate
        savings_usd = static_hourly_usd - auto_usd
        daily_autoscale_usd += auto_usd
        daily_static_usd += static_hourly_usd
        daily_output_tokens += row["qps"] * output_tokens * 3600.0
        total_autoscale_gpu_hours += row["autoscale_gpus"]
        diurnal_24h.append(
            {
                "hour": row["hour"],
                "load_multiplier": _round2(row["load_multiplier"]),
                "qps": _round2(row["qps"]),
                "prefill_replicas": row["prefill_replicas"],
                "decode_replicas": row["decode_replicas"],
                "autoscale_replicas": row["autoscale_replicas"],
                "autoscale_gpus": row["autoscale_gpus"],
                "static_gpus": static_peak_gpus,
                "autoscale_hourly_usd": _round2(auto_usd),
                "static_hourly_usd": _round2(static_hourly_usd),
                "hourly_savings_usd": _round2(savings_usd),
            }
        )

    daily_savings_usd = daily_static_usd - daily_autoscale_usd
    daily_savings_pct = (daily_savings_usd / daily_static_usd * 100.0) if daily_static_usd > 0.0 else 0.0
    cost_per_1m_output_tokens_usd = (
        (daily_autoscale_usd / (daily_output_tokens / 1e6)) if daily_output_tokens > 0.0 else 0.0
    )
    static_cost_per_1m_output_tokens_usd = (
        (daily_static_usd / (daily_output_tokens / 1e6)) if daily_output_tokens > 0.0 else 0.0
    )
    avg_autoscale_gpus = total_autoscale_gpu_hours / 24.0
    min_gpus = min(r["autoscale_gpus"] for r in diurnal_24h)
    daily_energy_kwh = (total_autoscale_gpu_hours * float(accel["tdp_w"])) / 1000.0

    # Roofline curve sample points (log-spaced AI + exact ridge point)
    ai_points = sorted(set(_ROOFLINE_SAMPLE_AIS) | {ridge_point})
    roofline_curve_points = [
        {
            "ai_flops_per_byte": _round2(ai),
            "attainable_tflops": _round2(min(peak_tflops, (ai * hbm_bw_gbps) / 1000.0)),
        }
        for ai in ai_points
    ]

    return {
        "config": {
            "accelerator": accel_key,
            "model": model_key,
            "quantization": quant_key,
            "tp_degree": tp_degree,
            "batch_size": batch_size,
            "prompt_tokens": prompt_tokens,
            "output_tokens": output_tokens,
            "prefix_cache_hit_rate": _round2(prefix_cache_hit_rate),
            "peak_qps": _round2(peak_qps),
            "target_util": _round2(target_util),
            "continuous_batching": continuous_batching,
            "speculative_decoding": speculative_decoding,
            "disaggregated_prefill_decode": disaggregated,
        },
        "hardware": {
            "id": accel["id"],
            "name": accel["name"],
            "vendor": accel["vendor"],
            "vram_gb": _round2(vram_gb),
            "hbm_bw_gbps": _round2(hbm_bw_gbps),
            "peak_tflops": _round2(peak_tflops),
            "hourly_usd": _round2(hourly_usd_rate),
            "tdp_w": _round2(accel["tdp_w"]),
        },
        "roofline": {
            "ridge_point_flops_per_byte": _round2(ridge_point),
            "prefill_ai_flops_per_byte": _round2(prefill_ai),
            "prefill_regime": prefill_regime,
            "attainable_prefill_tflops": _round2(attainable_prefill_tflops),
            "decode_ai_flops_per_byte": _round2(decode_ai),
            "decode_regime": decode_regime,
            "attainable_decode_tflops": _round2(attainable_decode_tflops),
        },
        "memory": {
            "weights_gb_per_gpu": _round2(weights_gb_per_gpu),
            "kv_cache_gb_per_gpu": _round2(kv_cache_gb_per_gpu),
            "overhead_gb_per_gpu": _round2(overhead_gb_per_gpu),
            "vram_used_gb": _round2(vram_used_gb),
            "vram_gb": _round2(vram_gb),
            "vram_headroom_gb": _round2(vram_headroom_gb),
            "vram_utilization_pct": _round2(vram_utilization_pct),
            "oom": oom,
        },
        "latency": {
            "ttft_ms": _round2(ttft_ms),
            "itl_ms": _round2(itl_ms),
            "e2e_ms": _round2(e2e_ms),
            "tokens_per_sec_per_replica": _round2(tokens_per_sec_per_replica),
            "prefill_req_per_sec_per_replica": _round2(prefill_req_per_sec_per_replica),
        },
        "economics": {
            "daily_autoscale_usd": _round2(daily_autoscale_usd),
            "daily_static_usd": _round2(daily_static_usd),
            "daily_savings_usd": _round2(daily_savings_usd),
            "daily_savings_pct": _round2(daily_savings_pct),
            "cost_per_1m_output_tokens_usd": _round2(cost_per_1m_output_tokens_usd),
            "static_cost_per_1m_output_tokens_usd": _round2(static_cost_per_1m_output_tokens_usd),
            "peak_gpus": static_peak_gpus,
            "min_gpus": min_gpus,
            "avg_autoscale_gpus": _round2(avg_autoscale_gpus),
            "daily_energy_kwh": _round2(daily_energy_kwh),
        },
        "diurnal_24h": diurnal_24h,
        "roofline_curve_points": roofline_curve_points,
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


def verify_roofline_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Verify all 6 accelerators + physics/economics invariants and emit a signed receipt."""
    # Reference benchmark per accelerator (fits comfortably in VRAM for each profile)
    profile_configs: dict[str, dict[str, Any]] = {
        "h100_sxm": {**DEFAULT_CONFIG, "accelerator": "h100_sxm", "model": "llama_70b", "quantization": "fp8", "tp_degree": 2},
        "h200_sxm": {**DEFAULT_CONFIG, "accelerator": "h200_sxm", "model": "llama_70b", "quantization": "fp8", "tp_degree": 1},
        "b200_sxm": {**DEFAULT_CONFIG, "accelerator": "b200_sxm", "model": "llama_70b", "quantization": "fp8", "tp_degree": 1},
        "a100_80gb": {**DEFAULT_CONFIG, "accelerator": "a100_80gb", "model": "llama_70b", "quantization": "int4", "tp_degree": 2},
        "l40s_48gb": {**DEFAULT_CONFIG, "accelerator": "l40s_48gb", "model": "coder_32b", "quantization": "fp8", "tp_degree": 2},
        "m3_ultra": {**DEFAULT_CONFIG, "accelerator": "m3_ultra", "model": "coder_32b", "quantization": "int4", "tp_degree": 1, "peak_qps": 4.0},
    }

    accelerator_benchmarks: list[dict[str, Any]] = []
    for accel_id in ACCELERATOR_CATALOG:
        sim = simulate_roofline(profile_configs[accel_id])
        accelerator_benchmarks.append(
            {
                "accelerator": accel_id,
                "name": sim["hardware"]["name"],
                "model": sim["config"]["model"],
                "quantization": sim["config"]["quantization"],
                "tp_degree": sim["config"]["tp_degree"],
                "ridge_point_flops_per_byte": sim["roofline"]["ridge_point_flops_per_byte"],
                "prefill_ai_flops_per_byte": sim["roofline"]["prefill_ai_flops_per_byte"],
                "decode_ai_flops_per_byte": sim["roofline"]["decode_ai_flops_per_byte"],
                "decode_regime": sim["roofline"]["decode_regime"],
                "ttft_ms": sim["latency"]["ttft_ms"],
                "itl_ms": sim["latency"]["itl_ms"],
                "vram_used_gb": sim["memory"]["vram_used_gb"],
                "vram_gb": sim["memory"]["vram_gb"],
                "oom": sim["memory"]["oom"],
                "daily_autoscale_usd": sim["economics"]["daily_autoscale_usd"],
                "daily_static_usd": sim["economics"]["daily_static_usd"],
                "daily_savings_pct": sim["economics"]["daily_savings_pct"],
                "cost_per_1m_output_tokens_usd": sim["economics"]["cost_per_1m_output_tokens_usd"],
                "peak_gpus": sim["economics"]["peak_gpus"],
            }
        )

    # Physics & economics invariant checks
    b1 = simulate_roofline({**DEFAULT_CONFIG, "batch_size": 1})
    b32 = simulate_roofline({**DEFAULT_CONFIG, "batch_size": 32})
    q_fp16 = simulate_roofline({**DEFAULT_CONFIG, "quantization": "fp16", "tp_degree": 4})
    q_fp8 = simulate_roofline({**DEFAULT_CONFIG, "quantization": "fp8", "tp_degree": 4})
    q_int4 = simulate_roofline({**DEFAULT_CONFIG, "quantization": "int4", "tp_degree": 4})
    no_spec = simulate_roofline({**DEFAULT_CONFIG, "speculative_decoding": False})
    with_spec = simulate_roofline({**DEFAULT_CONFIG, "speculative_decoding": True})
    no_cache = simulate_roofline({**DEFAULT_CONFIG, "prefix_cache_hit_rate": 0.0})
    hi_cache = simulate_roofline({**DEFAULT_CONFIG, "prefix_cache_hit_rate": 0.75})
    colocated = simulate_roofline({**DEFAULT_CONFIG, "disaggregated_prefill_decode": False})
    disagg = simulate_roofline({**DEFAULT_CONFIG, "disaggregated_prefill_decode": True})
    oom_case = simulate_roofline({
        **DEFAULT_CONFIG,
        "accelerator": "l40s_48gb",
        "model": "llama_70b",
        "quantization": "fp16",
        "tp_degree": 1,
    })

    invariants = [
        {
            "id": "INV-01",
            "name": "six_accelerators_valid_no_oom",
            "passed": len(accelerator_benchmarks) == 6 and all(not b["oom"] for b in accelerator_benchmarks),
            "detail": f"{len(accelerator_benchmarks)}/6 profiles verified without OOM",
        },
        {
            "id": "INV-02",
            "name": "batching_increases_decode_ai_and_kv",
            "passed": (
                b32["roofline"]["decode_ai_flops_per_byte"] > b1["roofline"]["decode_ai_flops_per_byte"]
                and b32["memory"]["kv_cache_gb_per_gpu"] > b1["memory"]["kv_cache_gb_per_gpu"]
            ),
            "detail": (
                f"decode AI {b1['roofline']['decode_ai_flops_per_byte']} -> "
                f"{b32['roofline']['decode_ai_flops_per_byte']} FLOPs/B"
            ),
        },
        {
            "id": "INV-03",
            "name": "quantization_reduces_vram",
            "passed": (
                q_int4["memory"]["vram_used_gb"]
                < q_fp8["memory"]["vram_used_gb"]
                < q_fp16["memory"]["vram_used_gb"]
            ),
            "detail": (
                f"INT4 {q_int4['memory']['vram_used_gb']}GB < FP8 {q_fp8['memory']['vram_used_gb']}GB "
                f"< FP16 {q_fp16['memory']['vram_used_gb']}GB"
            ),
        },
        {
            "id": "INV-04",
            "name": "speculative_decoding_lowers_itl",
            "passed": with_spec["latency"]["itl_ms"] < no_spec["latency"]["itl_ms"],
            "detail": f"ITL {no_spec['latency']['itl_ms']}ms -> {with_spec['latency']['itl_ms']}ms",
        },
        {
            "id": "INV-05",
            "name": "prefix_cache_lowers_ttft",
            "passed": hi_cache["latency"]["ttft_ms"] < no_cache["latency"]["ttft_ms"],
            "detail": f"TTFT {no_cache['latency']['ttft_ms']}ms -> {hi_cache['latency']['ttft_ms']}ms",
        },
        {
            "id": "INV-06",
            "name": "disaggregated_pools_reduce_itl_and_split_replicas",
            "passed": (
                disagg["latency"]["itl_ms"] < colocated["latency"]["itl_ms"]
                and all(h["prefill_replicas"] >= 1 and h["decode_replicas"] >= 1 for h in disagg["diurnal_24h"])
            ),
            "detail": f"ITL {colocated['latency']['itl_ms']}ms -> {disagg['latency']['itl_ms']}ms",
        },
        {
            "id": "INV-07",
            "name": "oom_detected_when_vram_exceeded",
            "passed": oom_case["memory"]["oom"] is True and oom_case["memory"]["vram_headroom_gb"] < 0.0,
            "detail": f"L40S 70B FP16 TP1 uses {oom_case['memory']['vram_used_gb']}GB / {oom_case['memory']['vram_gb']}GB",
        },
        {
            "id": "INV-08",
            "name": "diurnal_autoscaling_saves_vs_static_peak",
            "passed": all(
                b["daily_autoscale_usd"] < b["daily_static_usd"] and b["daily_savings_pct"] > 0.0
                for b in accelerator_benchmarks
            ),
            "detail": "All 6 profiles achieve positive 24h diurnal autoscaling cost savings",
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "accelerators_total": len(ACCELERATOR_CATALOG),
        "models_total": len(MODEL_CATALOG),
        "quantizations_total": len(QUANT_CATALOG),
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": simulate_roofline(DEFAULT_CONFIG),
        "accelerator_benchmarks": accelerator_benchmarks,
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
    return verify_roofline_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="GPU Roofline & 24-Hour Diurnal Autoscaling Simulator CLI"
    )
    parser.add_argument("--verify-all", action="store_true", help="Run all 6 accelerator benchmarks & invariants and write signed receipt")
    parser.add_argument("--verify-receipt", type=Path, default=None, help="Verify SHA-256 signature and invariants of an existing receipt JSON")
    parser.add_argument("--list", action="store_true", help="Print accelerator, model, quantization, and diurnal catalogs as JSON")
    parser.add_argument("--out", type=Path, default=None, help="Override output receipt path for --verify-all")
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
            f"(accelerators={data.get('accelerators_total')}, "
            f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
            f"sha256={data['receipt_sha256'][:16]}...)"
        )
        return 0

    if args.verify_all:
        receipt = verify_roofline_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        print(
            f"ROOFLINE SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
            f"{receipt['accelerators_total']} accelerators verified -> {target} "
            f"(sha256={receipt['receipt_sha256'][:16]}...)"
        )
        return 0 if receipt["all_verified"] else 1

    # Default action: print default simulation JSON
    print(json.dumps(simulate_roofline(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
