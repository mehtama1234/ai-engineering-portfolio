"""On-Device Quantization & Edge NPU Deployment Simulator (Python 3.10+ stdlib only).

Deterministically models 6 quantization formats (FP16, INT8/Q8_0, AWQ-INT4,
GPTQ-INT4, GGUF Q4_K_M, Q2_K) across 5 edge hardware targets (Apple M4 Max,
iPhone 16 Pro NPU, Jetson Orin Nano, Snapdragon X Elite, Raspberry Pi 5 + AI HAT)
and 4 model sizes (1B, 3B, 8B, 14B). Computes exact model weights + KV-cache +
runtime RAM footprint (GB), perplexity delta, memory-bandwidth & NPU roofline
decode tok/s, thermal watts, battery hours, and OOM/thermal pass-fail verdicts.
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "edge_quant_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "on-device-quantization-edge-npu-lab"

QUANT_ORDER: tuple[str, ...] = (
    "fp16",
    "int8_q8_0",
    "gguf_q4_k_m",
    "awq_int4",
    "gptq_int4",
    "q2_k",
)

QUANT_CATALOG: dict[str, dict[str, Any]] = {
    "fp16": {
        "id": "fp16",
        "name": "FP16",
        "short_label": "FP16",
        "bits_per_weight": 16.0,
        "scale_overhead_bits": 0.0,
        "dequant_overhead_frac": 0.0,
        "npu_efficiency_factor": 0.86,
        "calibration_sensitivity": 0.0,
        "base_ppl_delta": 0.0,
        "group_size": 0,
        "description": "Uncompressed 16-bit floating-point reference weights. Zero accuracy loss, highest RAM and bandwidth cost.",
    },
    "int8_q8_0": {
        "id": "int8_q8_0",
        "name": "INT8/Q8_0",
        "short_label": "INT8/Q8_0",
        "bits_per_weight": 8.0,
        "scale_overhead_bits": 0.50,
        "dequant_overhead_frac": 0.05,
        "npu_efficiency_factor": 0.90,
        "calibration_sensitivity": 0.15,
        "base_ppl_delta": 0.03,
        "group_size": 32,
        "description": "8-bit integer quantization with per-32 block scales (~8.5 bits/wt). Cuts weight RAM nearly in half with minimal drift.",
    },
    "gguf_q4_k_m": {
        "id": "gguf_q4_k_m",
        "name": "GGUF Q4_K_M",
        "short_label": "Q4_K_M",
        "bits_per_weight": 4.5,
        "scale_overhead_bits": 0.35,
        "dequant_overhead_frac": 0.10,
        "npu_efficiency_factor": 0.85,
        "calibration_sensitivity": 0.20,
        "base_ppl_delta": 0.11,
        "group_size": 32,
        "description": "Mixed-precision K-quant (~4.85 bits/wt) keeping sensitive attention projections in 6-bit for strong quality without calibration.",
    },
    "awq_int4": {
        "id": "awq_int4",
        "name": "AWQ-INT4",
        "short_label": "AWQ-INT4",
        "bits_per_weight": 4.0,
        "scale_overhead_bits": 0.25,
        "dequant_overhead_frac": 0.11,
        "npu_efficiency_factor": 0.84,
        "calibration_sensitivity": 0.35,
        "base_ppl_delta": 0.14,
        "group_size": 128,
        "description": "Activation-aware 4-bit quantization (~4.25 bits/wt) that protects the top 1% salient weight channels to preserve accuracy.",
    },
    "gptq_int4": {
        "id": "gptq_int4",
        "name": "GPTQ-INT4",
        "short_label": "GPTQ-INT4",
        "bits_per_weight": 4.0,
        "scale_overhead_bits": 0.25,
        "dequant_overhead_frac": 0.13,
        "npu_efficiency_factor": 0.81,
        "calibration_sensitivity": 0.55,
        "base_ppl_delta": 0.19,
        "group_size": 128,
        "description": "Second-order Hessian 4-bit weight quantization (~4.25 bits/wt). Compact footprint with higher sensitivity to calibration data.",
    },
    "q2_k": {
        "id": "q2_k",
        "name": "Q2_K",
        "short_label": "Q2_K",
        "bits_per_weight": 2.5,
        "scale_overhead_bits": 0.50,
        "dequant_overhead_frac": 0.19,
        "npu_efficiency_factor": 0.72,
        "calibration_sensitivity": 0.85,
        "base_ppl_delta": 0.95,
        "group_size": 16,
        "description": "Extreme 2-bit mixed quantization (~3.0 bits/wt). Squeezes large models into tight RAM at a steep perplexity penalty.",
    },
}

DEVICE_ORDER: tuple[str, ...] = (
    "apple_m4_max",
    "snapdragon_x_elite",
    "jetson_orin_nano",
    "iphone_16_pro",
    "rpi5_ai_hat",
)

DEVICE_CATALOG: dict[str, dict[str, Any]] = {
    "apple_m4_max": {
        "id": "apple_m4_max",
        "name": "Apple M4 Max",
        "short_label": "M4 Max",
        "form_factor": "Workstation Laptop",
        "total_ram_gb": 64.0,
        "usable_ram_gb": 48.0,
        "mem_bw_gb_s": 546.0,
        "npu_tops": 180.0,
        "thermal_tdp_w": 58.0,
        "idle_power_w": 8.5,
        "active_power_scale_w": 44.0,
        "battery_wh": 100.0,
        "power_profile": "battery",
        "runtime_overhead_gb": 0.85,
        "description": "Unified LPDDR5X workstation silicon (546 GB/s, 48 GB wired ML budget, 100 Wh battery).",
    },
    "iphone_16_pro": {
        "id": "iphone_16_pro",
        "name": "iPhone 16 Pro NPU",
        "short_label": "iPhone 16 Pro",
        "form_factor": "Smartphone",
        "total_ram_gb": 8.0,
        "usable_ram_gb": 5.0,
        "mem_bw_gb_s": 60.0,
        "npu_tops": 35.0,
        "thermal_tdp_w": 6.2,
        "idle_power_w": 1.2,
        "active_power_scale_w": 6.2,
        "battery_wh": 13.9,
        "power_profile": "battery",
        "runtime_overhead_gb": 0.45,
        "description": "A18 Pro 16-core Neural Engine with strict 5.0 GB iOS app RAM limit and passive 6.2 W thermal ceiling.",
    },
    "jetson_orin_nano": {
        "id": "jetson_orin_nano",
        "name": "Jetson Orin Nano",
        "short_label": "Jetson Orin",
        "form_factor": "Edge Robotics Module",
        "total_ram_gb": 8.0,
        "usable_ram_gb": 6.5,
        "mem_bw_gb_s": 102.0,
        "npu_tops": 67.0,
        "thermal_tdp_w": 25.0,
        "idle_power_w": 4.0,
        "active_power_scale_w": 19.5,
        "battery_wh": 0.0,
        "power_profile": "plugged_in",
        "runtime_overhead_gb": 0.65,
        "description": "Wall-powered 25 W edge AI module (67 TOPS, 102 GB/s LPDDR5, 6.5 GB usable unified RAM).",
    },
    "snapdragon_x_elite": {
        "id": "snapdragon_x_elite",
        "name": "Snapdragon X Elite",
        "short_label": "Snapdragon X",
        "form_factor": "Thin-and-Light Laptop",
        "total_ram_gb": 16.0,
        "usable_ram_gb": 12.0,
        "mem_bw_gb_s": 135.0,
        "npu_tops": 45.0,
        "thermal_tdp_w": 28.0,
        "idle_power_w": 4.5,
        "active_power_scale_w": 22.0,
        "battery_wh": 70.0,
        "power_profile": "battery",
        "runtime_overhead_gb": 0.70,
        "description": "45 TOPS Hexagon NPU laptop platform (135 GB/s LPDDR5X, 12 GB usable RAM, 70 Wh battery).",
    },
    "rpi5_ai_hat": {
        "id": "rpi5_ai_hat",
        "name": "Raspberry Pi 5 + AI HAT",
        "short_label": "RPi 5 + HAT",
        "form_factor": "Single-Board Computer",
        "total_ram_gb": 8.0,
        "usable_ram_gb": 6.0,
        "mem_bw_gb_s": 25.6,
        "npu_tops": 26.0,
        "thermal_tdp_w": 15.0,
        "idle_power_w": 3.5,
        "active_power_scale_w": 10.5,
        "battery_wh": 0.0,
        "power_profile": "plugged_in",
        "runtime_overhead_gb": 0.50,
        "description": "Low-cost SBC paired with a 26 TOPS PCIe NPU module, heavily constrained by 25.6 GB/s memory bandwidth.",
    },
}

MODEL_CATALOG: dict[str, dict[str, Any]] = {
    "1b": {
        "id": "1b",
        "name": "1B Edge (1.24B params)",
        "short_label": "1B",
        "params_b": 1.24,
        "num_layers": 16,
        "num_kv_heads": 8,
        "head_dim": 64,
        "hidden_size": 2048,
        "base_fp16_ppl": 9.40,
        "quant_sensitivity_mult": 1.45,
        "description": "Compact 1B-class model for smartphones and SBCs; fast decode but more sensitive to low-bit rounding.",
    },
    "3b": {
        "id": "3b",
        "name": "3B Mobile (3.21B params)",
        "short_label": "3B",
        "params_b": 3.21,
        "num_layers": 28,
        "num_kv_heads": 8,
        "head_dim": 128,
        "hidden_size": 3072,
        "base_fp16_ppl": 7.60,
        "quant_sensitivity_mult": 1.20,
        "description": "Mobile sweet-spot 3B model balancing on-device summarization quality and sub-3 GB 4-bit footprint.",
    },
    "8b": {
        "id": "8b",
        "name": "8B Standard (8.03B params)",
        "short_label": "8B",
        "params_b": 8.03,
        "num_layers": 32,
        "num_kv_heads": 8,
        "head_dim": 128,
        "hidden_size": 4096,
        "base_fp16_ppl": 6.24,
        "quant_sensitivity_mult": 1.00,
        "description": "Workhorse 8B general-purpose model; fits comfortably in 12 GB laptops at 4-bit but OOMs in FP16.",
    },
    "14b": {
        "id": "14b",
        "name": "14B Pro (14.70B params)",
        "short_label": "14B",
        "params_b": 14.70,
        "num_layers": 48,
        "num_kv_heads": 8,
        "head_dim": 128,
        "hidden_size": 5120,
        "base_fp16_ppl": 5.35,
        "quant_sensitivity_mult": 0.85,
        "description": "High-reasoning 14B model; tolerates 4-bit quantization well but requires workstation-class unified RAM.",
    },
}

KV_PRECISION_CATALOG: dict[str, dict[str, Any]] = {
    "fp16": {
        "id": "fp16",
        "name": "FP16 KV-Cache (2 bytes)",
        "bytes_per_elem": 2.0,
        "ppl_penalty": 0.0,
    },
    "int8": {
        "id": "int8",
        "name": "INT8 KV-Cache (1 byte)",
        "bytes_per_elem": 1.0,
        "ppl_penalty": 0.02,
    },
    "int4": {
        "id": "int4",
        "name": "INT4 KV-Cache (0.5 bytes)",
        "bytes_per_elem": 0.5,
        "ppl_penalty": 0.07,
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "model": "8b",
    "device": "snapdragon_x_elite",
    "quant_format": "gguf_q4_k_m",
    "context_length": 4096,
    "kv_precision": "fp16",
    "batch_size": 1,
    "calibration_quality": 0.90,
    "ambient_temp_c": 25.0,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "context_length": (512, 32768),
    "batch_size": (1, 8),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "calibration_quality": (0.20, 1.00),
    "ambient_temp_c": (10.0, 55.0),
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


def list_edge_quant_catalog() -> dict[str, Any]:
    """Return deep copies of quantization formats, edge devices, models, KV precisions, and defaults."""
    return {
        "quant_formats": copy.deepcopy(QUANT_CATALOG),
        "devices": copy.deepcopy(DEVICE_CATALOG),
        "models": copy.deepcopy(MODEL_CATALOG),
        "kv_precisions": copy.deepcopy(KV_PRECISION_CATALOG),
        "quant_order": list(QUANT_ORDER),
        "device_order": list(DEVICE_ORDER),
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

    device_id = raw.get("device", DEFAULT_CONFIG["device"])
    if not isinstance(device_id, str) or device_id not in DEVICE_CATALOG:
        raise KeyError(
            f"Unknown device {device_id!r}. Valid devices: {', '.join(DEVICE_CATALOG.keys())}"
        )

    quant_id = raw.get("quant_format", DEFAULT_CONFIG["quant_format"])
    if not isinstance(quant_id, str) or quant_id not in QUANT_CATALOG:
        raise KeyError(
            f"Unknown quant_format {quant_id!r}. Valid formats: {', '.join(QUANT_CATALOG.keys())}"
        )

    kv_id = raw.get("kv_precision", DEFAULT_CONFIG["kv_precision"])
    if not isinstance(kv_id, str) or kv_id not in KV_PRECISION_CATALOG:
        raise KeyError(
            f"Unknown kv_precision {kv_id!r}. Valid KV precisions: {', '.join(KV_PRECISION_CATALOG.keys())}"
        )

    cfg: dict[str, Any] = {
        "model": model_id,
        "device": device_id,
        "quant_format": quant_id,
        "kv_precision": kv_id,
    }

    for k, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_int(k, val, lo, hi)

    for k, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_float(k, val, lo, hi)

    return cfg


def _evaluate_single(
    model: dict[str, Any],
    device: dict[str, Any],
    quant: dict[str, Any],
    kv: dict[str, Any],
    context_length: int,
    batch_size: int,
    calibration_quality: float,
    ambient_temp_c: float,
) -> dict[str, Any]:
    """Core deterministic physics calculation for a single (model, device, quant) point."""
    effective_bits = quant["bits_per_weight"] + quant["scale_overhead_bits"]
    # 1 GB = 10^9 bytes; params_b is in billions (10^9), so params_b * bits / 8 = GB
    weights_gb = (model["params_b"] * effective_bits) / 8.0
    kv_cache_gb = (
        2.0
        * model["num_layers"]
        * model["num_kv_heads"]
        * model["head_dim"]
        * context_length
        * batch_size
        * kv["bytes_per_elem"]
    ) / 1e9
    runtime_gb = device["runtime_overhead_gb"] + 0.03 * model["params_b"] * batch_size
    total_ram_gb = weights_gb + kv_cache_gb + runtime_gb
    usable_ram_gb = device["usable_ram_gb"]
    ram_utilization_pct = (total_ram_gb / usable_ram_gb) * 100.0
    ram_headroom_gb = usable_ram_gb - total_ram_gb
    oom = total_ram_gb > usable_ram_gb

    # Perplexity delta: base format rounding + calibration sensitivity + KV-cache rounding
    calib_penalty = quant["calibration_sensitivity"] * (1.0 - calibration_quality) * 1.25
    ppl_delta = (quant["base_ppl_delta"] + calib_penalty) * model["quant_sensitivity_mult"] + kv[
        "ppl_penalty"
    ]
    effective_ppl = model["base_fp16_ppl"] + ppl_delta
    ppl_increase_pct = (ppl_delta / model["base_fp16_ppl"]) * 100.0

    # Decode roofline: memory-bandwidth vs. NPU compute ceiling
    bytes_per_token_gb = weights_gb + kv_cache_gb * 0.50
    effective_bw_gb_s = (
        device["mem_bw_gb_s"]
        * quant["npu_efficiency_factor"]
        / (1.0 + quant["dequant_overhead_frac"])
    )
    bw_limited_tps = (effective_bw_gb_s / bytes_per_token_gb) * (batch_size**0.85)

    precision_compute_mult = 0.42 if quant["bits_per_weight"] >= 16.0 else 0.72
    effective_tops = device["npu_tops"] * precision_compute_mult * quant["npu_efficiency_factor"]
    compute_limited_tps = (
        (effective_tops * 1000.0)
        / (2.0 * model["params_b"] * (1.0 + quant["dequant_overhead_frac"]))
    ) * (batch_size**0.90)

    ambient_derate = max(0.70, 1.0 - max(0.0, ambient_temp_c - 25.0) * 0.012)
    raw_decode_tps = min(bw_limited_tps, compute_limited_tps) * ambient_derate
    bottleneck = "memory_bandwidth" if bw_limited_tps <= compute_limited_tps else "npu_compute"
    decode_tps = 0.0 if oom else raw_decode_tps
    ms_per_token = 0.0 if decode_tps <= 0.0 else (1000.0 / decode_tps)

    # Thermal watts & battery hours
    bw_util = min(1.0, (raw_decode_tps * bytes_per_token_gb) / max(1e-6, device["mem_bw_gb_s"]))
    compute_util = min(
        1.0, (raw_decode_tps * 2.0 * model["params_b"]) / max(1e-6, device["npu_tops"] * 1000.0)
    )
    load_factor = min(
        1.0,
        0.25 + 0.55 * bw_util + 0.35 * compute_util + 0.08 * quant["dequant_overhead_frac"],
    )
    temp_mult = 1.0 + max(0.0, ambient_temp_c - 25.0) * 0.015
    thermal_watts = device["idle_power_w"] + device["active_power_scale_w"] * load_factor * temp_mult
    # Newton's law of cooling: sustained TDP scales with (T_junction_max - T_ambient) / (85 - 25)
    effective_tdp_w = device["thermal_tdp_w"] * max(0.40, (85.0 - ambient_temp_c) / 60.0)
    thermal_headroom_w = effective_tdp_w - thermal_watts
    thermal_throttled = thermal_watts > effective_tdp_w

    if device["power_profile"] == "battery" and device["battery_wh"] > 0.0:
        battery_hours: float | None = _round2(device["battery_wh"] / thermal_watts)
    else:
        battery_hours = None

    energy_wh_per_1k_tok = (
        0.0 if decode_tps <= 0.0 else (thermal_watts / decode_tps) * (1000.0 / 3600.0)
    )

    if oom:
        verdict = "FAIL_OOM"
        verdict_label = "FAIL — Out of Memory (OOM)"
        pass_all = False
    elif thermal_throttled:
        verdict = "WARN_THERMAL"
        verdict_label = "WARN — Thermal Ceiling Exceeded"
        pass_all = False
    elif ppl_delta > 0.75:
        verdict = "WARN_QUALITY"
        verdict_label = "WARN — High Perplexity Loss"
        pass_all = True
    else:
        verdict = "PASS"
        verdict_label = "PASS — Fits RAM & Thermal Envelope"
        pass_all = True

    return {
        "quant_id": quant["id"],
        "quant_name": quant["name"],
        "quant_short": quant["short_label"],
        "device_id": device["id"],
        "device_name": device["name"],
        "device_short": device["short_label"],
        "effective_bits_per_weight": _round2(effective_bits),
        "weights_gb": _round2(weights_gb),
        "kv_cache_gb": _round2(kv_cache_gb),
        "runtime_gb": _round2(runtime_gb),
        "total_ram_gb": _round2(total_ram_gb),
        "usable_ram_gb": _round2(usable_ram_gb),
        "ram_headroom_gb": _round2(ram_headroom_gb),
        "ram_utilization_pct": _round2(ram_utilization_pct),
        "oom": oom,
        "base_fp16_ppl": _round2(model["base_fp16_ppl"]),
        "ppl_delta": _round4(ppl_delta),
        "effective_ppl": _round2(effective_ppl),
        "ppl_increase_pct": _round2(ppl_increase_pct),
        "bw_limited_tps": _round2(bw_limited_tps),
        "compute_limited_tps": _round2(compute_limited_tps),
        "theoretical_decode_tps": _round2(raw_decode_tps),
        "decode_tps": _round2(decode_tps),
        "ms_per_token": _round2(ms_per_token),
        "bottleneck": bottleneck,
        "thermal_watts": _round2(thermal_watts),
        "thermal_tdp_w": _round2(effective_tdp_w),
        "thermal_headroom_w": _round2(thermal_headroom_w),
        "thermal_throttled": thermal_throttled,
        "power_profile": device["power_profile"],
        "battery_hours": battery_hours,
        "energy_wh_per_1k_tok": _round4(energy_wh_per_1k_tok),
        "verdict": verdict,
        "verdict_label": verdict_label,
        "pass_all": pass_all,
    }


def simulate_edge_quant(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic on-device quantization & edge NPU deployment simulation."""
    cfg = _normalize_config(config)
    model = MODEL_CATALOG[cfg["model"]]
    device = DEVICE_CATALOG[cfg["device"]]
    quant = QUANT_CATALOG[cfg["quant_format"]]
    kv = KV_PRECISION_CATALOG[cfg["kv_precision"]]

    primary = _evaluate_single(
        model=model,
        device=device,
        quant=quant,
        kv=kv,
        context_length=cfg["context_length"],
        batch_size=cfg["batch_size"],
        calibration_quality=cfg["calibration_quality"],
        ambient_temp_c=cfg["ambient_temp_c"],
    )

    format_comparison = [
        _evaluate_single(
            model=model,
            device=device,
            quant=QUANT_CATALOG[qid],
            kv=kv,
            context_length=cfg["context_length"],
            batch_size=cfg["batch_size"],
            calibration_quality=cfg["calibration_quality"],
            ambient_temp_c=cfg["ambient_temp_c"],
        )
        for qid in QUANT_ORDER
    ]

    device_comparison = [
        _evaluate_single(
            model=model,
            device=DEVICE_CATALOG[did],
            quant=quant,
            kv=kv,
            context_length=cfg["context_length"],
            batch_size=cfg["batch_size"],
            calibration_quality=cfg["calibration_quality"],
            ambient_temp_c=cfg["ambient_temp_c"],
        )
        for did in DEVICE_ORDER
    ]

    return {
        "config": cfg,
        "model": copy.deepcopy(model),
        "device": copy.deepcopy(device),
        "quant_format": copy.deepcopy(quant),
        "kv_precision": copy.deepcopy(kv),
        "memory": {
            "weights_gb": primary["weights_gb"],
            "kv_cache_gb": primary["kv_cache_gb"],
            "runtime_gb": primary["runtime_gb"],
            "total_ram_gb": primary["total_ram_gb"],
            "usable_ram_gb": primary["usable_ram_gb"],
            "ram_headroom_gb": primary["ram_headroom_gb"],
            "ram_utilization_pct": primary["ram_utilization_pct"],
            "effective_bits_per_weight": primary["effective_bits_per_weight"],
            "oom": primary["oom"],
        },
        "quality": {
            "base_fp16_ppl": primary["base_fp16_ppl"],
            "ppl_delta": primary["ppl_delta"],
            "effective_ppl": primary["effective_ppl"],
            "ppl_increase_pct": primary["ppl_increase_pct"],
        },
        "performance": {
            "bw_limited_tps": primary["bw_limited_tps"],
            "compute_limited_tps": primary["compute_limited_tps"],
            "theoretical_decode_tps": primary["theoretical_decode_tps"],
            "decode_tps": primary["decode_tps"],
            "ms_per_token": primary["ms_per_token"],
            "bottleneck": primary["bottleneck"],
        },
        "thermals_power": {
            "thermal_watts": primary["thermal_watts"],
            "thermal_tdp_w": primary["thermal_tdp_w"],
            "thermal_headroom_w": primary["thermal_headroom_w"],
            "thermal_throttled": primary["thermal_throttled"],
            "power_profile": primary["power_profile"],
            "battery_hours": primary["battery_hours"],
            "energy_wh_per_1k_tok": primary["energy_wh_per_1k_tok"],
        },
        "verdict": {
            "code": primary["verdict"],
            "label": primary["verdict_label"],
            "pass_all": primary["pass_all"],
        },
        "format_comparison": format_comparison,
        "device_comparison": device_comparison,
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


def verify_edge_quant_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Benchmark edge device x quant presets, verify 8 physics invariants, and emit signed receipt."""
    default_sim = simulate_edge_quant(DEFAULT_CONFIG)

    # Benchmark matrix: 5 representative edge deployment profiles
    preset_specs = [
        ("m4_max_14b_q4km", "14b", "apple_m4_max", "gguf_q4_k_m"),
        ("snapdragon_8b_q4km", "8b", "snapdragon_x_elite", "gguf_q4_k_m"),
        ("jetson_3b_awq4", "3b", "jetson_orin_nano", "awq_int4"),
        ("iphone_3b_q4km", "3b", "iphone_16_pro", "gguf_q4_k_m"),
        ("rpi5_1b_int8", "1b", "rpi5_ai_hat", "int8_q8_0"),
        ("iphone_14b_fp16_oom", "14b", "iphone_16_pro", "fp16"),
    ]
    device_benchmarks: list[dict[str, Any]] = []
    for pid, mid, did, qid in preset_specs:
        sim = simulate_edge_quant({"model": mid, "device": did, "quant_format": qid})
        device_benchmarks.append(
            {
                "preset_id": pid,
                "model": mid,
                "model_name": sim["model"]["name"],
                "device": did,
                "device_name": sim["device"]["name"],
                "quant_format": qid,
                "quant_name": sim["quant_format"]["name"],
                "total_ram_gb": sim["memory"]["total_ram_gb"],
                "usable_ram_gb": sim["memory"]["usable_ram_gb"],
                "ppl_delta": sim["quality"]["ppl_delta"],
                "decode_tps": sim["performance"]["decode_tps"],
                "thermal_watts": sim["thermals_power"]["thermal_watts"],
                "battery_hours": sim["thermals_power"]["battery_hours"],
                "verdict": sim["verdict"]["code"],
            }
        )

    # Full 5-device x 6-format sweep on 3B model for INV-01
    sweep_3b = [
        simulate_edge_quant({"model": "3b", "device": did, "quant_format": qid})
        for did in DEVICE_ORDER
        for qid in QUANT_ORDER
    ]

    # Reference simulations for INV-02..INV-08
    m4_8b = {
        qid: simulate_edge_quant({"model": "8b", "device": "apple_m4_max", "quant_format": qid})
        for qid in QUANT_ORDER
    }
    iphone_14b_fp16 = simulate_edge_quant(
        {"model": "14b", "device": "iphone_16_pro", "quant_format": "fp16"}
    )
    iphone_1b_q4km = simulate_edge_quant(
        {"model": "1b", "device": "iphone_16_pro", "quant_format": "gguf_q4_k_m"}
    )
    ctx_2k = simulate_edge_quant({"context_length": 2048, "kv_precision": "fp16"})
    ctx_16k_fp16 = simulate_edge_quant({"context_length": 16384, "kv_precision": "fp16"})
    ctx_16k_int4 = simulate_edge_quant({"context_length": 16384, "kv_precision": "int4"})

    m4_3b = simulate_edge_quant({"model": "3b", "device": "apple_m4_max", "quant_format": "gguf_q4_k_m"})
    sd_3b = simulate_edge_quant({"model": "3b", "device": "snapdragon_x_elite", "quant_format": "gguf_q4_k_m"})
    rpi_3b = simulate_edge_quant({"model": "3b", "device": "rpi5_ai_hat", "quant_format": "gguf_q4_k_m"})

    iphone_cool = simulate_edge_quant(
        {"model": "3b", "device": "iphone_16_pro", "quant_format": "gguf_q4_k_m", "ambient_temp_c": 25.0}
    )
    iphone_hot = simulate_edge_quant(
        {"model": "3b", "device": "iphone_16_pro", "quant_format": "gguf_q4_k_m", "ambient_temp_c": 45.0}
    )

    valid_verdicts = {"PASS", "FAIL_OOM", "WARN_THERMAL", "WARN_QUALITY"}
    invariants = [
        {
            "id": "INV-01",
            "name": "all_five_devices_and_six_formats_valid",
            "passed": (
                len(sweep_3b) == 30
                and all(
                    s["memory"]["total_ram_gb"] > 0.0
                    and s["quality"]["ppl_delta"] >= 0.0
                    and s["thermals_power"]["thermal_watts"] > 0.0
                    and s["verdict"]["code"] in valid_verdicts
                    for s in sweep_3b
                )
            ),
            "detail": f"{len(sweep_3b)}/30 device x quant combinations verified with valid RAM, perplexity, power, and verdict",
        },
        {
            "id": "INV-02",
            "name": "ram_footprint_strictly_decreases_with_lower_bitwidth",
            "passed": (
                m4_8b["fp16"]["memory"]["total_ram_gb"]
                > m4_8b["int8_q8_0"]["memory"]["total_ram_gb"]
                > m4_8b["gguf_q4_k_m"]["memory"]["total_ram_gb"]
                > m4_8b["awq_int4"]["memory"]["total_ram_gb"]
                > m4_8b["q2_k"]["memory"]["total_ram_gb"]
            ),
            "detail": (
                f"8B RAM: FP16={m4_8b['fp16']['memory']['total_ram_gb']:.2f}GB > "
                f"INT8={m4_8b['int8_q8_0']['memory']['total_ram_gb']:.2f}GB > "
                f"Q4_K_M={m4_8b['gguf_q4_k_m']['memory']['total_ram_gb']:.2f}GB > "
                f"AWQ4={m4_8b['awq_int4']['memory']['total_ram_gb']:.2f}GB > "
                f"Q2_K={m4_8b['q2_k']['memory']['total_ram_gb']:.2f}GB"
            ),
        },
        {
            "id": "INV-03",
            "name": "perplexity_delta_increases_under_aggressive_quantization",
            "passed": (
                m4_8b["fp16"]["quality"]["ppl_delta"] == 0.0
                and m4_8b["fp16"]["quality"]["ppl_delta"]
                < m4_8b["int8_q8_0"]["quality"]["ppl_delta"]
                < m4_8b["gguf_q4_k_m"]["quality"]["ppl_delta"]
                < m4_8b["awq_int4"]["quality"]["ppl_delta"]
                < m4_8b["gptq_int4"]["quality"]["ppl_delta"]
                < m4_8b["q2_k"]["quality"]["ppl_delta"]
            ),
            "detail": (
                f"8B ppl delta: FP16=0.00 < INT8={m4_8b['int8_q8_0']['quality']['ppl_delta']:.4f} < "
                f"Q4_K_M={m4_8b['gguf_q4_k_m']['quality']['ppl_delta']:.4f} < "
                f"AWQ4={m4_8b['awq_int4']['quality']['ppl_delta']:.4f} < "
                f"GPTQ4={m4_8b['gptq_int4']['quality']['ppl_delta']:.4f} < "
                f"Q2_K={m4_8b['q2_k']['quality']['ppl_delta']:.4f}"
            ),
        },
        {
            "id": "INV-04",
            "name": "quantization_accelerates_memory_bound_decode",
            "passed": (
                m4_8b["awq_int4"]["performance"]["decode_tps"]
                > m4_8b["int8_q8_0"]["performance"]["decode_tps"]
                > m4_8b["fp16"]["performance"]["decode_tps"]
                > 0.0
                and m4_8b["gguf_q4_k_m"]["performance"]["decode_tps"]
                > m4_8b["fp16"]["performance"]["decode_tps"]
            ),
            "detail": (
                f"M4 Max 8B decode: FP16={m4_8b['fp16']['performance']['decode_tps']:.1f} tok/s < "
                f"INT8={m4_8b['int8_q8_0']['performance']['decode_tps']:.1f} < "
                f"Q4_K_M={m4_8b['gguf_q4_k_m']['performance']['decode_tps']:.1f}, "
                f"AWQ4={m4_8b['awq_int4']['performance']['decode_tps']:.1f} tok/s"
            ),
        },
        {
            "id": "INV-05",
            "name": "oom_verdict_triggers_when_model_exceeds_device_ram",
            "passed": (
                iphone_14b_fp16["memory"]["oom"] is True
                and iphone_14b_fp16["verdict"]["code"] == "FAIL_OOM"
                and iphone_14b_fp16["performance"]["decode_tps"] == 0.0
                and iphone_1b_q4km["memory"]["oom"] is False
                and iphone_1b_q4km["verdict"]["code"] == "PASS"
                and iphone_1b_q4km["performance"]["decode_tps"] > 0.0
            ),
            "detail": (
                f"iPhone 16 Pro (5.0 GB): 14B FP16={iphone_14b_fp16['memory']['total_ram_gb']:.2f}GB (FAIL_OOM) "
                f"vs 1B Q4_K_M={iphone_1b_q4km['memory']['total_ram_gb']:.2f}GB (PASS, {iphone_1b_q4km['performance']['decode_tps']:.1f} tok/s)"
            ),
        },
        {
            "id": "INV-06",
            "name": "longer_context_grows_kv_cache_and_int4_kv_shrinks_it",
            "passed": (
                ctx_16k_fp16["memory"]["kv_cache_gb"] > ctx_2k["memory"]["kv_cache_gb"] * 7.5
                and ctx_16k_int4["memory"]["kv_cache_gb"] < ctx_16k_fp16["memory"]["kv_cache_gb"] * 0.30
            ),
            "detail": (
                f"KV-cache: 2k FP16={ctx_2k['memory']['kv_cache_gb']:.2f}GB -> "
                f"16k FP16={ctx_16k_fp16['memory']['kv_cache_gb']:.2f}GB -> "
                f"16k INT4={ctx_16k_int4['memory']['kv_cache_gb']:.2f}GB"
            ),
        },
        {
            "id": "INV-07",
            "name": "bandwidth_ranking_orders_edge_targets_on_decode_speed",
            "passed": (
                m4_3b["performance"]["decode_tps"]
                > sd_3b["performance"]["decode_tps"]
                > rpi_3b["performance"]["decode_tps"]
                > 0.0
            ),
            "detail": (
                f"3B Q4_K_M decode: M4 Max={m4_3b['performance']['decode_tps']:.1f} > "
                f"Snapdragon X={sd_3b['performance']['decode_tps']:.1f} > "
                f"RPi 5+HAT={rpi_3b['performance']['decode_tps']:.1f} tok/s"
            ),
        },
        {
            "id": "INV-08",
            "name": "thermal_stress_raises_watts_and_reduces_battery_life",
            "passed": (
                iphone_hot["thermals_power"]["thermal_watts"]
                > iphone_cool["thermals_power"]["thermal_watts"]
                and iphone_cool["thermals_power"]["battery_hours"] is not None
                and iphone_hot["thermals_power"]["battery_hours"] is not None
                and iphone_hot["thermals_power"]["battery_hours"]
                < iphone_cool["thermals_power"]["battery_hours"]
                and iphone_cool["thermals_power"]["thermal_throttled"] is False
                and iphone_hot["thermals_power"]["thermal_throttled"] is True
                and iphone_hot["verdict"]["code"] == "WARN_THERMAL"
            ),
            "detail": (
                f"iPhone 3B Q4_K_M: 25C={iphone_cool['thermals_power']['thermal_watts']:.2f}W ({iphone_cool['thermals_power']['battery_hours']:.2f}h, PASS) "
                f"-> 45C={iphone_hot['thermals_power']['thermal_watts']:.2f}W ({iphone_hot['thermals_power']['battery_hours']:.2f}h, WARN_THERMAL)"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "quant_formats_total": len(QUANT_CATALOG),
        "devices_total": len(DEVICE_CATALOG),
        "models_total": len(MODEL_CATALOG),
        "presets_total": len(device_benchmarks),
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": default_sim,
        "device_benchmarks": device_benchmarks,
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
    return verify_edge_quant_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="On-Device Quantization & Edge NPU Deployment Simulator CLI"
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Run all edge quantization benchmarks & 8 invariants and write signed receipt",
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
        help="Print quantization formats, edge devices, models, KV precisions, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --verify-all",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_edge_quant_catalog(), indent=2))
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
        receipt = verify_edge_quant_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        print(
            f"EDGE QUANT LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
            f"{receipt['presets_total']} presets verified -> {target} "
            f"(sha256={receipt['receipt_sha256'][:16]}...)"
        )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_edge_quant(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
