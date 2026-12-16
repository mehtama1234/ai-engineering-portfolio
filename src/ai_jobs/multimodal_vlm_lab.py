"""Multimodal Vision-Language Tokenization, Dynamic Resolution & Video-Stream Serving Lab.

Python 3.10+ standard library only (zero external dependencies).
Deterministically models 5 vision-language encoding & token-compression pipelines
(fixed_crop_vit_336, anyres_tiled_llava, native_dynamic_rope_qwen2vl,
perceiver_resampler_64tok, temporal_pooling_video_stream) across 4 multimodal
workloads (dense_ocr_document, ui_screenshot_agent, medical_radiology_4k,
live_video_30fps_qa) and 4 GPU serving profiles (h100_80gb_vllm, l40s_48gb_trt,
a100_80gb_sglang, edge_orin_64gb).

Computes physics-grounded multimodal serving metrics:
  - Raw visual patches vs. compressed visual tokens & compression ratio
  - ViT encoder latency (ms), LLM prefill TTFT (ms), and total multimodal TTFT (ms)
  - Visual KV-cache HBM footprint (GB), total GPU HBM (GB), and OOM status
  - OCR / fine-detail retention score (%)
  - Effective video frames/sec throughput & $/1K multimodal requests
  - Verdict (PASS / WARN / FAIL) and 8/8 mathematical invariants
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "multimodal_vlm_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "multimodal-vlm-tokenization-video-lab"

# Reference 72B-class VLM KV cache (80 layers, 8 GQA KV heads, 128 head_dim, BF16=2B)
# at 8x concurrent serving batch on a single replica: 2 * 80 * 8 * 128 * 2 * 8 = 2,621,440 B/tok
KV_BYTES_PER_TOKEN_BATCH = 2_621_440.0
CUDA_RUNTIME_OVERHEAD_GB = 1.8

PIPELINE_ORDER: tuple[str, ...] = (
    "fixed_crop_vit_336",
    "anyres_tiled_llava",
    "native_dynamic_rope_qwen2vl",
    "perceiver_resampler_64tok",
    "temporal_pooling_video_stream",
)

PIPELINE_CATALOG: dict[str, dict[str, Any]] = {
    "fixed_crop_vit_336": {
        "id": "fixed_crop_vit_336",
        "name": "Fixed-Crop ViT-336 (CLIP/SigLIP)",
        "short_label": "Fixed ViT-336",
        "strategy": "fixed_crop",
        "crop_px": 336,
        "max_tiles": 1,
        "base_spatial_merge": 1.0,
        "temporal_pool_max": 1.0,
        "latent_queries": 0,
        "arch_fidelity": 0.92,
        "vit_attn_cost_mult": 1.0,
        "connector_overhead_ms": 1.2,
        "description": "Resizes every image or frame into a single 336x336 square crop. Ultra-fast prefill and minimal KV footprint, but destroys small text on dense documents and 4K scans.",
    },
    "anyres_tiled_llava": {
        "id": "anyres_tiled_llava",
        "name": "AnyRes Tiled Grid (LLaVA-NeXT)",
        "short_label": "AnyRes Tiled",
        "strategy": "anyres_tiled",
        "crop_px": 336,
        "max_tiles": 12,
        "base_spatial_merge": 1.5,
        "temporal_pool_max": 1.0,
        "latent_queries": 0,
        "arch_fidelity": 0.94,
        "vit_attn_cost_mult": 1.15,
        "connector_overhead_ms": 2.8,
        "description": "Splits high-resolution frames into up to 12 non-overlapping 336x336 tiles plus a global thumbnail. Restores document legibility at the cost of higher visual token budgets.",
    },
    "native_dynamic_rope_qwen2vl": {
        "id": "native_dynamic_rope_qwen2vl",
        "name": "Native Dynamic-Res + 2D-RoPE (Qwen2-VL)",
        "short_label": "Dynamic 2D-RoPE",
        "strategy": "native_dynamic_rope",
        "crop_px": 0,
        "max_tiles": 0,
        "base_spatial_merge": 4.0,
        "temporal_pool_max": 1.0,
        "latent_queries": 0,
        "arch_fidelity": 0.99,
        "vit_attn_cost_mult": 1.28,
        "connector_overhead_ms": 2.4,
        "description": "Encodes native aspect ratios without cropping using windowed 2D-RoPE attention and a 2x2 MLP patch merger. Top OCR and 4K radiology fidelity with linear token scaling.",
    },
    "perceiver_resampler_64tok": {
        "id": "perceiver_resampler_64tok",
        "name": "Perceiver Resampler (64 Latent Tokens)",
        "short_label": "Perceiver 64-Tok",
        "strategy": "perceiver_resampler",
        "crop_px": 1024,
        "max_tiles": 0,
        "base_spatial_merge": 1.0,
        "temporal_pool_max": 1.0,
        "latent_queries": 64,
        "arch_fidelity": 0.78,
        "vit_attn_cost_mult": 1.10,
        "connector_overhead_ms": 4.2,
        "description": "Cross-attends dense ViT features into a fixed 64-token latent bottleneck per frame. Keeps LLM prefill and KV-cache tiny, but compresses away fine OCR glyphs.",
    },
    "temporal_pooling_video_stream": {
        "id": "temporal_pooling_video_stream",
        "name": "Temporal-Pooled Video Stream (3D Tubelet)",
        "short_label": "Temporal Pool",
        "strategy": "temporal_pooling",
        "crop_px": 0,
        "max_tiles": 0,
        "base_spatial_merge": 6.0,
        "temporal_pool_max": 12.0,
        "latent_queries": 0,
        "arch_fidelity": 0.90,
        "vit_attn_cost_mult": 1.18,
        "connector_overhead_ms": 3.5,
        "description": "Combines 2D spatial merging with 3D temporal tubelet pooling across consecutive video frames. Keeps 30fps live streams under HBM limits with high effective FPS.",
    },
}

WORKLOAD_ORDER: tuple[str, ...] = (
    "dense_ocr_document",
    "ui_screenshot_agent",
    "medical_radiology_4k",
    "live_video_30fps_qa",
)

WORKLOAD_CATALOG: dict[str, dict[str, Any]] = {
    "dense_ocr_document": {
        "id": "dense_ocr_document",
        "name": "Dense OCR Document (A4 / Multi-Column)",
        "short_label": "Dense OCR",
        "default_width": 1920,
        "default_height": 1080,
        "default_fps": 0,
        "default_duration_sec": 0,
        "text_prompt_tokens": 256,
        "detail_sensitivity": 0.95,
        "min_ocr_retention_pct": 82.0,
        "ttft_slo_ms": 600.0,
        "is_video": False,
        "description": "High-density tables, footnotes, and small typography where aggressive downsampling breaks character recognition.",
    },
    "ui_screenshot_agent": {
        "id": "ui_screenshot_agent",
        "name": "UI Screenshot Agent (1080p Desktop)",
        "short_label": "UI Agent",
        "default_width": 1920,
        "default_height": 1080,
        "default_fps": 0,
        "default_duration_sec": 0,
        "text_prompt_tokens": 384,
        "detail_sensitivity": 0.88,
        "min_ocr_retention_pct": 78.0,
        "ttft_slo_ms": 450.0,
        "is_video": False,
        "description": "Interactive computer-use agent parsing 1080p buttons, menus, and coordinates under tight TTFT latency budgets.",
    },
    "medical_radiology_4k": {
        "id": "medical_radiology_4k",
        "name": "Medical Radiology 4K (3840x2160 Scan)",
        "short_label": "Radiology 4K",
        "default_width": 3840,
        "default_height": 2160,
        "default_fps": 0,
        "default_duration_sec": 0,
        "text_prompt_tokens": 320,
        "detail_sensitivity": 0.98,
        "min_ocr_retention_pct": 88.0,
        "ttft_slo_ms": 1200.0,
        "is_video": False,
        "description": "Ultra-high-resolution 4K clinical imaging where sub-millimeter lesions demand native spatial preservation.",
    },
    "live_video_30fps_qa": {
        "id": "live_video_30fps_qa",
        "name": "Live Video 30fps QA (720p Stream)",
        "short_label": "Live Video 30fps",
        "default_width": 1280,
        "default_height": 720,
        "default_fps": 30,
        "default_duration_sec": 20,
        "text_prompt_tokens": 192,
        "detail_sensitivity": 0.55,
        "min_ocr_retention_pct": 65.0,
        "ttft_slo_ms": 1500.0,
        "is_video": True,
        "description": "Continuous 30fps 720p video stream where temporal redundancy causes naive frame-by-frame tokenization to blow up HBM.",
    },
}

GPU_ORDER: tuple[str, ...] = (
    "h100_80gb_vllm",
    "l40s_48gb_trt",
    "a100_80gb_sglang",
    "edge_orin_64gb",
)

GPU_CATALOG: dict[str, dict[str, Any]] = {
    "h100_80gb_vllm": {
        "id": "h100_80gb_vllm",
        "name": "NVIDIA H100 80GB (vLLM FP8)",
        "short_label": "H100 vLLM",
        "hbm_gb": 80.0,
        "model_weights_gb": 22.0,
        "vit_tflops": 520.0,
        "prefill_tok_s": 18500.0,
        "hbm_bw_gb_s": 3350.0,
        "hourly_usd": 3.80,
        "description": "Hopper 80GB HBM3 serving FP8 VLM + FlashAttention-3 prefill with vLLM continuous batching.",
    },
    "l40s_48gb_trt": {
        "id": "l40s_48gb_trt",
        "name": "NVIDIA L40S 48GB (TensorRT-LLM)",
        "short_label": "L40S TRT-LLM",
        "hbm_gb": 48.0,
        "model_weights_gb": 18.0,
        "vit_tflops": 240.0,
        "prefill_tok_s": 9200.0,
        "hbm_bw_gb_s": 864.0,
        "hourly_usd": 1.45,
        "description": "Cost-efficient Ada 48GB PCIe serving TensorRT-LLM multimodal engines; tight KV-cache ceiling on 4K/video.",
    },
    "a100_80gb_sglang": {
        "id": "a100_80gb_sglang",
        "name": "NVIDIA A100 80GB (SGLang Radix)",
        "short_label": "A100 SGLang",
        "hbm_gb": 80.0,
        "model_weights_gb": 22.0,
        "vit_tflops": 280.0,
        "prefill_tok_s": 11400.0,
        "hbm_bw_gb_s": 2039.0,
        "hourly_usd": 2.10,
        "description": "Ampere 80GB HBM2e running SGLang RadixAttention for prefix-cached multi-turn image and video QA.",
    },
    "edge_orin_64gb": {
        "id": "edge_orin_64gb",
        "name": "NVIDIA Jetson AGX Orin 64GB (Edge)",
        "short_label": "Orin 64GB",
        "hbm_gb": 64.0,
        "model_weights_gb": 16.0,
        "vit_tflops": 48.0,
        "prefill_tok_s": 1650.0,
        "hbm_bw_gb_s": 204.8,
        "hourly_usd": 0.22,
        "description": "Low-power robotics and edge-camera module with 64GB unified LPDDR5 and modest Tensor Core throughput.",
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "pipeline_id": "native_dynamic_rope_qwen2vl",
    "workload_id": "dense_ocr_document",
    "gpu_profile": "h100_80gb_vllm",
    "image_width": 1920,
    "image_height": 1080,
    "video_fps": 0,
    "clip_duration_sec": 0,
    "patch_size": 14,
    "token_merge_ratio": 2.0,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "image_width": (336, 3840),
    "image_height": (336, 2160),
    "video_fps": (0, 30),
    "clip_duration_sec": (0, 120),
}

_ENUM_INTS: dict[str, tuple[int, ...]] = {
    "patch_size": (14, 16, 28),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "token_merge_ratio": (1.0, 4.0),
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


def _validate_enum_int(name: str, value: Any, allowed: tuple[int, ...]) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer in {allowed}")
    if value not in allowed:
        raise ValueError(f"{name} must be one of {allowed}, got {value!r}")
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


def list_multimodal_vlm_catalog() -> dict[str, Any]:
    """Return deep copies of pipelines, workloads, GPUs, orders, and defaults."""
    return {
        "pipelines": copy.deepcopy(PIPELINE_CATALOG),
        "workloads": copy.deepcopy(WORKLOAD_CATALOG),
        "gpus": copy.deepcopy(GPU_CATALOG),
        "pipeline_order": list(PIPELINE_ORDER),
        "workload_order": list(WORKLOAD_ORDER),
        "gpu_order": list(GPU_ORDER),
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

    pipeline_id = raw.get("pipeline_id", DEFAULT_CONFIG["pipeline_id"])
    if not isinstance(pipeline_id, str) or pipeline_id not in PIPELINE_CATALOG:
        raise KeyError(
            f"Unknown pipeline_id {pipeline_id!r}. Valid: {', '.join(PIPELINE_CATALOG.keys())}"
        )

    workload_id = raw.get("workload_id", DEFAULT_CONFIG["workload_id"])
    if not isinstance(workload_id, str) or workload_id not in WORKLOAD_CATALOG:
        raise KeyError(
            f"Unknown workload_id {workload_id!r}. Valid: {', '.join(WORKLOAD_CATALOG.keys())}"
        )

    gpu_profile = raw.get("gpu_profile", DEFAULT_CONFIG["gpu_profile"])
    if not isinstance(gpu_profile, str) or gpu_profile not in GPU_CATALOG:
        raise KeyError(
            f"Unknown gpu_profile {gpu_profile!r}. Valid: {', '.join(GPU_CATALOG.keys())}"
        )

    cfg: dict[str, Any] = {
        "pipeline_id": pipeline_id,
        "workload_id": workload_id,
        "gpu_profile": gpu_profile,
    }

    for k, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_int(k, val, lo, hi)

    for k, allowed in _ENUM_INTS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_enum_int(k, val, allowed)

    for k, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_float(k, val, lo, hi)

    return cfg


def _evaluate_single(
    pipeline: dict[str, Any],
    workload: dict[str, Any],
    gpu: dict[str, Any],
    image_width: int,
    image_height: int,
    video_fps: int,
    clip_duration_sec: int,
    patch_size: int,
    token_merge_ratio: float,
) -> dict[str, Any]:
    """Core deterministic physics model for multimodal VLM tokenization & serving."""
    frame_count = 1 if (video_fps == 0 or clip_duration_sec == 0) else (video_fps * clip_duration_sec)
    native_grid_w = math.ceil(image_width / patch_size)
    native_grid_h = math.ceil(image_height / patch_size)
    native_patches_per_frame = native_grid_w * native_grid_h
    raw_visual_patches = native_patches_per_frame * frame_count

    strategy = pipeline["strategy"]
    img_area = float(image_width * image_height)

    if strategy == "fixed_crop":
        crop_side = math.ceil(float(pipeline["crop_px"]) / float(patch_size))
        encoded_patches_per_frame = crop_side * crop_side
        tokens_per_frame_f = max(16.0, float(encoded_patches_per_frame) / token_merge_ratio)
        spatial_coverage = min(1.0, (float(pipeline["crop_px"]) ** 2) / img_area)
        temporal_pool_factor = 1.0
    elif strategy == "anyres_tiled":
        crop_px = int(pipeline["crop_px"])
        tiles_x = math.ceil(image_width / crop_px)
        tiles_y = math.ceil(image_height / crop_px)
        num_tiles = min(int(pipeline["max_tiles"]), tiles_x * tiles_y)
        total_tiles = num_tiles + 1  # +1 global thumbnail
        tile_patches = math.ceil(crop_px / patch_size) ** 2
        encoded_patches_per_frame = total_tiles * tile_patches
        tokens_per_frame_f = max(
            32.0,
            float(encoded_patches_per_frame) / (float(pipeline["base_spatial_merge"]) * token_merge_ratio),
        )
        spatial_coverage = min(1.0, (float(num_tiles) * float(crop_px * crop_px)) / img_area)
        temporal_pool_factor = 1.0
    elif strategy == "native_dynamic_rope":
        encoded_patches_per_frame = native_patches_per_frame
        tokens_per_frame_f = max(
            32.0,
            float(encoded_patches_per_frame) / (float(pipeline["base_spatial_merge"]) * token_merge_ratio),
        )
        spatial_coverage = 1.0
        temporal_pool_factor = 1.0
    elif strategy == "perceiver_resampler":
        enc_w = min(image_width, int(pipeline["crop_px"]))
        enc_h = min(image_height, int(pipeline["crop_px"]))
        encoded_patches_per_frame = math.ceil(enc_w / patch_size) * math.ceil(enc_h / patch_size)
        tokens_per_frame_f = max(
            16.0,
            float(pipeline["latent_queries"]) / (0.5 + 0.5 * token_merge_ratio),
        )
        spatial_coverage = min(1.0, tokens_per_frame_f / max(1.0, float(native_patches_per_frame) / 4.0))
        temporal_pool_factor = 1.0
    else:  # temporal_pooling
        encoded_patches_per_frame = native_patches_per_frame
        temporal_pool_factor = 1.0 if frame_count == 1 else min(float(frame_count), float(pipeline["temporal_pool_max"]))
        tokens_per_frame_f = max(
            8.0,
            float(encoded_patches_per_frame)
            / (float(pipeline["base_spatial_merge"]) * temporal_pool_factor * token_merge_ratio),
        )
        spatial_coverage = 0.90 if frame_count == 1 else 0.84

    compressed_visual_tokens = max(16, int(round(tokens_per_frame_f * float(frame_count))))
    tokens_per_frame = float(compressed_visual_tokens) / float(frame_count)
    compression_ratio = float(raw_visual_patches) / float(max(1, compressed_visual_tokens))

    # ViT encoder FLOPs & latency (ms):
    # ViT-Large (24 layers, hidden=1024): ~0.62 GFLOPs/patch linear + windowed self-attn term
    total_encoded_patches = float(encoded_patches_per_frame * frame_count)
    window_patches = min(float(encoded_patches_per_frame), 1024.0)
    vit_gflops = total_encoded_patches * (0.62 + 0.00018 * window_patches) * float(pipeline["vit_attn_cost_mult"])
    vit_encoder_latency_ms = (vit_gflops / (float(gpu["vit_tflops"]) * 1000.0)) * 1000.0 + 1.5

    # LLM prefill TTFT (ms): linear token prefill + quadratic attention cost for long visual sequences
    text_tokens = int(workload["text_prompt_tokens"])
    total_llm_tokens = float(compressed_visual_tokens + text_tokens)
    prefill_tok_s = float(gpu["prefill_tok_s"])
    linear_prefill_ms = (total_llm_tokens / prefill_tok_s) * 1000.0
    quad_attn_ms = ((total_llm_tokens * total_llm_tokens) / (prefill_tok_s * 24000.0)) * 1000.0
    llm_prefill_ttft_ms = linear_prefill_ms + quad_attn_ms

    total_ttft_ms = vit_encoder_latency_ms + llm_prefill_ttft_ms + float(pipeline["connector_overhead_ms"])

    # Visual KV-cache HBM footprint (GB) & total GPU HBM (GB)
    visual_kv_cache_gb = (float(compressed_visual_tokens) * KV_BYTES_PER_TOKEN_BATCH) / 1e9
    text_kv_cache_gb = (float(text_tokens) * KV_BYTES_PER_TOKEN_BATCH) / 1e9
    vit_activation_gb = (float(encoded_patches_per_frame) * 24.0 * 1024.0 * 4.0) / 1e9
    total_hbm_gb = (
        float(gpu["model_weights_gb"])
        + visual_kv_cache_gb
        + text_kv_cache_gb
        + vit_activation_gb
        + CUDA_RUNTIME_OVERHEAD_GB
    )
    gpu_hbm_gb = float(gpu["hbm_gb"])
    hbm_utilization_pct = (total_hbm_gb / gpu_hbm_gb) * 100.0
    oom = total_hbm_gb > gpu_hbm_gb

    # OCR / fine-detail retention score (%)
    detail_sens = float(workload["detail_sensitivity"])
    linear_res = math.sqrt(max(1e-6, spatial_coverage))
    res_retention = 0.28 + 0.72 * (linear_res ** (0.35 + 0.55 * detail_sens))
    merge_retention = 1.0 - (token_merge_ratio - 1.0) * (0.04 + 0.06 * detail_sens)

    if patch_size == 14:
        patch_factor = 1.0
    elif patch_size == 16:
        patch_factor = 0.97
    else:
        patch_factor = 0.89

    temporal_penalty = 0.96 if (strategy == "temporal_pooling" and frame_count > 1) else 1.0
    raw_ocr = (
        100.0
        * float(pipeline["arch_fidelity"])
        * patch_factor
        * res_retention
        * merge_retention
        * temporal_penalty
    )
    ocr_retention_pct = max(5.0, min(99.5, raw_ocr))

    # Effective video frames/sec throughput & $/1K multimodal requests
    effective_video_fps = float(frame_count) / max(total_ttft_ms / 1000.0, 1e-6)
    decode_sec = 0.08 * (18500.0 / prefill_tok_s)
    req_gpu_sec = (total_ttft_ms / 1000.0) + decode_sec
    cost_per_1k_requests_usd = 1000.0 * (req_gpu_sec / 3600.0) * float(gpu["hourly_usd"])

    # Verdict (PASS / WARN / FAIL)
    min_ocr = float(workload["min_ocr_retention_pct"])
    ttft_slo = float(workload["ttft_slo_ms"])

    if oom:
        verdict_status = "FAIL"
        verdict_code = "FAIL_HBM_OOM"
        verdict_label = "FAIL — Visual KV-Cache Exceeds GPU HBM (Enable Temporal Pooling, Resampler, or Higher Token Merge)"
        pass_all = False
    elif ocr_retention_pct < min_ocr:
        verdict_status = "WARN"
        verdict_code = "WARN_LOW_DETAIL_RETENTION"
        verdict_label = "WARN — Fine-Detail / OCR Retention Below Workload Floor (Use Dynamic 2D-RoPE or AnyRes Tiling)"
        pass_all = True
    elif total_ttft_ms > ttft_slo:
        verdict_status = "WARN"
        verdict_code = "WARN_TTFT_SLO_EXCEEDED"
        verdict_label = "WARN — Multimodal TTFT Exceeds Workload SLO (Increase Token Merge or Upgrade GPU)"
        pass_all = True
    else:
        verdict_status = "PASS"
        verdict_code = "PASS"
        verdict_label = "PASS — HBM-Safe, Detail-Preserving & Within Multimodal TTFT SLO"
        pass_all = True

    return {
        "pipeline_id": pipeline["id"],
        "pipeline_name": pipeline["name"],
        "pipeline_short": pipeline["short_label"],
        "workload_id": workload["id"],
        "workload_short": workload["short_label"],
        "gpu_profile": gpu["id"],
        "gpu_short": gpu["short_label"],
        "frame_count": frame_count,
        "raw_visual_patches": raw_visual_patches,
        "compressed_visual_tokens": compressed_visual_tokens,
        "tokens_per_frame": _round2(tokens_per_frame),
        "compression_ratio": _round2(compression_ratio),
        "vit_encoder_latency_ms": _round2(vit_encoder_latency_ms),
        "llm_prefill_ttft_ms": _round2(llm_prefill_ttft_ms),
        "total_ttft_ms": _round2(total_ttft_ms),
        "visual_kv_cache_gb": _round4(visual_kv_cache_gb),
        "total_hbm_gb": _round2(total_hbm_gb),
        "gpu_hbm_gb": _round2(gpu_hbm_gb),
        "hbm_utilization_pct": _round2(hbm_utilization_pct),
        "oom": oom,
        "ocr_retention_pct": _round2(ocr_retention_pct),
        "effective_video_fps": _round2(effective_video_fps),
        "cost_per_1k_requests_usd": _round4(cost_per_1k_requests_usd),
        "verdict_status": verdict_status,
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "pass_all": pass_all,
    }


def simulate_multimodal_vlm(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic Multimodal VLM Tokenization, Dynamic Resolution & Video-Stream Serving simulation."""
    cfg = _normalize_config(config)
    pipeline = PIPELINE_CATALOG[cfg["pipeline_id"]]
    workload = WORKLOAD_CATALOG[cfg["workload_id"]]
    gpu = GPU_CATALOG[cfg["gpu_profile"]]

    primary = _evaluate_single(
        pipeline=pipeline,
        workload=workload,
        gpu=gpu,
        image_width=cfg["image_width"],
        image_height=cfg["image_height"],
        video_fps=cfg["video_fps"],
        clip_duration_sec=cfg["clip_duration_sec"],
        patch_size=cfg["patch_size"],
        token_merge_ratio=cfg["token_merge_ratio"],
    )

    pipeline_comparison = [
        _evaluate_single(
            pipeline=PIPELINE_CATALOG[pid],
            workload=workload,
            gpu=gpu,
            image_width=cfg["image_width"],
            image_height=cfg["image_height"],
            video_fps=cfg["video_fps"],
            clip_duration_sec=cfg["clip_duration_sec"],
            patch_size=cfg["patch_size"],
            token_merge_ratio=cfg["token_merge_ratio"],
        )
        for pid in PIPELINE_ORDER
    ]

    gpu_comparison = [
        _evaluate_single(
            pipeline=pipeline,
            workload=workload,
            gpu=GPU_CATALOG[gid],
            image_width=cfg["image_width"],
            image_height=cfg["image_height"],
            video_fps=cfg["video_fps"],
            clip_duration_sec=cfg["clip_duration_sec"],
            patch_size=cfg["patch_size"],
            token_merge_ratio=cfg["token_merge_ratio"],
        )
        for gid in GPU_ORDER
    ]

    return {
        "config": cfg,
        "pipeline": copy.deepcopy(pipeline),
        "workload": copy.deepcopy(workload),
        "gpu": copy.deepcopy(gpu),
        "tokenization": {
            "frame_count": primary["frame_count"],
            "raw_visual_patches": primary["raw_visual_patches"],
            "compressed_visual_tokens": primary["compressed_visual_tokens"],
            "tokens_per_frame": primary["tokens_per_frame"],
            "compression_ratio": primary["compression_ratio"],
            "ocr_retention_pct": primary["ocr_retention_pct"],
        },
        "serving": {
            "vit_encoder_latency_ms": primary["vit_encoder_latency_ms"],
            "llm_prefill_ttft_ms": primary["llm_prefill_ttft_ms"],
            "total_ttft_ms": primary["total_ttft_ms"],
            "visual_kv_cache_gb": primary["visual_kv_cache_gb"],
            "total_hbm_gb": primary["total_hbm_gb"],
            "gpu_hbm_gb": primary["gpu_hbm_gb"],
            "hbm_utilization_pct": primary["hbm_utilization_pct"],
            "oom": primary["oom"],
            "effective_video_fps": primary["effective_video_fps"],
            "cost_per_1k_requests_usd": primary["cost_per_1k_requests_usd"],
        },
        "verdict": {
            "status": primary["verdict_status"],
            "code": primary["verdict_code"],
            "label": primary["verdict_label"],
            "pass_all": primary["pass_all"],
        },
        "pipeline_comparison": pipeline_comparison,
        "gpu_comparison": gpu_comparison,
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


def run_multimodal_vlm_suite(
    *,
    write_receipt: bool = False,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run benchmark presets, verify all 8 mathematical invariants, and emit signed receipt."""
    default_sim = simulate_multimodal_vlm(DEFAULT_CONFIG)

    preset_specs = [
        ("h100_qwen2vl_ocr_1080p", "native_dynamic_rope_qwen2vl", "dense_ocr_document", "h100_80gb_vllm", 1920, 1080, 0, 0, 14, 2.0),
        ("h100_fixed336_ocr_loss", "fixed_crop_vit_336", "dense_ocr_document", "h100_80gb_vllm", 1920, 1080, 0, 0, 14, 2.0),
        ("l40s_anyres_ui_agent", "anyres_tiled_llava", "ui_screenshot_agent", "l40s_48gb_trt", 1920, 1080, 0, 0, 14, 1.5),
        ("h100_qwen2vl_rad_4k", "native_dynamic_rope_qwen2vl", "medical_radiology_4k", "h100_80gb_vllm", 3840, 2160, 0, 0, 14, 1.0),
        ("h100_temporal_video_30fps", "temporal_pooling_video_stream", "live_video_30fps_qa", "h100_80gb_vllm", 1280, 720, 30, 20, 14, 2.0),
        ("orin_perceiver_edge_video", "perceiver_resampler_64tok", "live_video_30fps_qa", "edge_orin_64gb", 1280, 720, 10, 15, 16, 2.0),
    ]
    benchmarks: list[dict[str, Any]] = []
    for pid, pipe_id, wl_id, gpu_id, w, h, fps, dur, psize, merge in preset_specs:
        sim = simulate_multimodal_vlm(
            {
                "pipeline_id": pipe_id,
                "workload_id": wl_id,
                "gpu_profile": gpu_id,
                "image_width": w,
                "image_height": h,
                "video_fps": fps,
                "clip_duration_sec": dur,
                "patch_size": psize,
                "token_merge_ratio": merge,
            }
        )
        benchmarks.append(
            {
                "preset_id": pid,
                "pipeline_id": pipe_id,
                "pipeline_name": sim["pipeline"]["name"],
                "workload_id": wl_id,
                "workload_name": sim["workload"]["short_label"],
                "gpu_profile": gpu_id,
                "gpu_name": sim["gpu"]["short_label"],
                "resolution": f"{w}x{h}",
                "video_spec": f"{fps}fps x {dur}s" if (fps > 0 and dur > 0) else "still",
                "raw_visual_patches": sim["tokenization"]["raw_visual_patches"],
                "compressed_visual_tokens": sim["tokenization"]["compressed_visual_tokens"],
                "total_ttft_ms": sim["serving"]["total_ttft_ms"],
                "visual_kv_cache_gb": sim["serving"]["visual_kv_cache_gb"],
                "ocr_retention_pct": sim["tokenization"]["ocr_retention_pct"],
                "effective_video_fps": sim["serving"]["effective_video_fps"],
                "cost_per_1k_requests_usd": sim["serving"]["cost_per_1k_requests_usd"],
                "oom": sim["serving"]["oom"],
                "verdict": sim["verdict"]["code"],
            }
        )

    # INV-01: All 5 pipelines x 4 workloads and 5 pipelines x 4 GPUs simulate cleanly
    sweep_pipe_wl = [
        simulate_multimodal_vlm({"pipeline_id": pid, "workload_id": wid})
        for pid in PIPELINE_ORDER
        for wid in WORKLOAD_ORDER
    ]
    sweep_pipe_gpu = [
        simulate_multimodal_vlm({"pipeline_id": pid, "gpu_profile": gid})
        for pid in PIPELINE_ORDER
        for gid in GPU_ORDER
    ]
    valid_codes = {"PASS", "FAIL_HBM_OOM", "WARN_LOW_DETAIL_RETENTION", "WARN_TTFT_SLO_EXCEEDED"}

    # INV-02: Native Dynamic 2D-RoPE beats Fixed-Crop and Perceiver on 4K Radiology & Dense OCR
    qwen_4k = simulate_multimodal_vlm({"pipeline_id": "native_dynamic_rope_qwen2vl", "workload_id": "medical_radiology_4k", "image_width": 3840, "image_height": 2160, "token_merge_ratio": 1.0})
    fixed_4k = simulate_multimodal_vlm({"pipeline_id": "fixed_crop_vit_336", "workload_id": "medical_radiology_4k", "image_width": 3840, "image_height": 2160, "token_merge_ratio": 1.0})
    perc_4k = simulate_multimodal_vlm({"pipeline_id": "perceiver_resampler_64tok", "workload_id": "medical_radiology_4k", "image_width": 3840, "image_height": 2160, "token_merge_ratio": 1.0})

    # INV-03: Temporal pooling & Perceiver slash visual tokens & KV-cache by >10x on 30fps video
    qwen_vid = simulate_multimodal_vlm({"pipeline_id": "native_dynamic_rope_qwen2vl", "workload_id": "live_video_30fps_qa", "image_width": 1280, "image_height": 720, "video_fps": 30, "clip_duration_sec": 20, "token_merge_ratio": 2.0})
    temp_vid = simulate_multimodal_vlm({"pipeline_id": "temporal_pooling_video_stream", "workload_id": "live_video_30fps_qa", "image_width": 1280, "image_height": 720, "video_fps": 30, "clip_duration_sec": 20, "token_merge_ratio": 2.0})
    perc_vid = simulate_multimodal_vlm({"pipeline_id": "perceiver_resampler_64tok", "workload_id": "live_video_30fps_qa", "image_width": 1280, "image_height": 720, "video_fps": 30, "clip_duration_sec": 20, "token_merge_ratio": 2.0})
    temp_kv_cut = qwen_vid["serving"]["visual_kv_cache_gb"] / max(temp_vid["serving"]["visual_kv_cache_gb"], 1e-9)
    perc_kv_cut = qwen_vid["serving"]["visual_kv_cache_gb"] / max(perc_vid["serving"]["visual_kv_cache_gb"], 1e-9)

    # INV-04: Token merge ratio monotonically reduces tokens, KV-cache, prefill TTFT, and OCR retention
    merge_grid = (1.0, 2.0, 3.0, 4.0)
    merge_runs = [
        simulate_multimodal_vlm({"pipeline_id": "native_dynamic_rope_qwen2vl", "image_width": 1920, "image_height": 1080, "token_merge_ratio": m})
        for m in merge_grid
    ]

    # INV-05: Resolution scaling monotonic for Dynamic 2D-RoPE while Fixed-Crop holds tokens flat
    res_grid = ((640, 480), (1280, 720), (1920, 1080), (3840, 2160))
    dyn_res_runs = [
        simulate_multimodal_vlm({"pipeline_id": "native_dynamic_rope_qwen2vl", "image_width": w, "image_height": h, "token_merge_ratio": 2.0})
        for w, h in res_grid
    ]
    fix_res_runs = [
        simulate_multimodal_vlm({"pipeline_id": "fixed_crop_vit_336", "image_width": w, "image_height": h, "token_merge_ratio": 2.0})
        for w, h in res_grid
    ]

    # INV-06: Video FPS & clip duration monotonically increase frame_count, tokens, TTFT & KV-cache
    fps_runs = [
        simulate_multimodal_vlm({"pipeline_id": "temporal_pooling_video_stream", "workload_id": "live_video_30fps_qa", "image_width": 1280, "image_height": 720, "video_fps": f, "clip_duration_sec": 20})
        for f in (5, 15, 30)
    ]
    dur_runs = [
        simulate_multimodal_vlm({"pipeline_id": "temporal_pooling_video_stream", "workload_id": "live_video_30fps_qa", "image_width": 1280, "image_height": 720, "video_fps": 15, "clip_duration_sec": d})
        for d in (10, 30, 60)
    ]

    # INV-07: Patch size coarsening (14 -> 16 -> 28) reduces raw patches, tokens, TTFT & OCR detail
    patch_runs = [
        simulate_multimodal_vlm({"pipeline_id": "native_dynamic_rope_qwen2vl", "image_width": 1920, "image_height": 1080, "patch_size": ps, "token_merge_ratio": 1.5})
        for ps in (14, 16, 28)
    ]

    # INV-08: Unpooled 30fps video OOMs H100 while Temporal Pooling survives; H100 fastest GPU
    gpu_runs = {
        gid: simulate_multimodal_vlm({"pipeline_id": "native_dynamic_rope_qwen2vl", "workload_id": "dense_ocr_document", "gpu_profile": gid})
        for gid in GPU_ORDER
    }

    invariants = [
        {
            "id": "INV-01",
            "name": "all_pipelines_workloads_gpus_valid",
            "passed": (
                len(sweep_pipe_wl) == 20
                and len(sweep_pipe_gpu) == 20
                and all(
                    s["tokenization"]["raw_visual_patches"] > 0
                    and s["tokenization"]["compressed_visual_tokens"] > 0
                    and 0.0 < s["tokenization"]["ocr_retention_pct"] <= 100.0
                    and s["serving"]["total_ttft_ms"] > 0.0
                    and s["serving"]["visual_kv_cache_gb"] > 0.0
                    and s["serving"]["effective_video_fps"] > 0.0
                    and s["serving"]["cost_per_1k_requests_usd"] > 0.0
                    and s["verdict"]["code"] in valid_codes
                    for s in sweep_pipe_wl + sweep_pipe_gpu
                )
            ),
            "detail": "20 pipeline x workload and 20 pipeline x GPU points verified with positive finite metrics and valid verdicts",
        },
        {
            "id": "INV-02",
            "name": "dynamic_rope_preserves_4k_detail_over_crop_and_perceiver",
            "passed": (
                qwen_4k["tokenization"]["ocr_retention_pct"] > 90.0
                and qwen_4k["tokenization"]["ocr_retention_pct"] - fixed_4k["tokenization"]["ocr_retention_pct"] > 30.0
                and qwen_4k["tokenization"]["ocr_retention_pct"] - perc_4k["tokenization"]["ocr_retention_pct"] > 30.0
                and fixed_4k["verdict"]["code"] == "WARN_LOW_DETAIL_RETENTION"
            ),
            "detail": (
                f"4K Radiology OCR/Detail: Dynamic 2D-RoPE {qwen_4k['tokenization']['ocr_retention_pct']:.1f}% vs "
                f"Fixed-Crop {fixed_4k['tokenization']['ocr_retention_pct']:.1f}% and Perceiver {perc_4k['tokenization']['ocr_retention_pct']:.1f}%"
            ),
        },
        {
            "id": "INV-03",
            "name": "temporal_pooling_and_perceiver_slash_video_kv_cache",
            "passed": (
                temp_kv_cut > 10.0
                and perc_kv_cut > 10.0
                and temp_vid["tokenization"]["compressed_visual_tokens"] < qwen_vid["tokenization"]["compressed_visual_tokens"]
                and perc_vid["tokenization"]["compressed_visual_tokens"] < qwen_vid["tokenization"]["compressed_visual_tokens"]
            ),
            "detail": (
                f"30fps x 20s (600 frames): Dynamic 2D-RoPE KV={qwen_vid['serving']['visual_kv_cache_gb']:.1f} GB vs "
                f"Temporal Pool {temp_vid['serving']['visual_kv_cache_gb']:.1f} GB ({temp_kv_cut:.1f}x cut) and "
                f"Perceiver {perc_vid['serving']['visual_kv_cache_gb']:.1f} GB ({perc_kv_cut:.1f}x cut)"
            ),
        },
        {
            "id": "INV-04",
            "name": "token_merge_ratio_monotonic_pareto_tradeoff",
            "passed": all(
                merge_runs[i]["tokenization"]["compressed_visual_tokens"] > merge_runs[i + 1]["tokenization"]["compressed_visual_tokens"]
                and merge_runs[i]["serving"]["visual_kv_cache_gb"] > merge_runs[i + 1]["serving"]["visual_kv_cache_gb"]
                and merge_runs[i]["serving"]["llm_prefill_ttft_ms"] > merge_runs[i + 1]["serving"]["llm_prefill_ttft_ms"]
                and merge_runs[i]["tokenization"]["ocr_retention_pct"] > merge_runs[i + 1]["tokenization"]["ocr_retention_pct"]
                for i in range(len(merge_grid) - 1)
            ),
            "detail": (
                "Merge 1.0..4.0 tokens: "
                + " > ".join(str(r["tokenization"]["compressed_visual_tokens"]) for r in merge_runs)
                + "; OCR retention strictly decreasing"
            ),
        },
        {
            "id": "INV-05",
            "name": "resolution_scaling_dynamic_vs_fixed_crop",
            "passed": (
                all(
                    dyn_res_runs[i]["tokenization"]["compressed_visual_tokens"] < dyn_res_runs[i + 1]["tokenization"]["compressed_visual_tokens"]
                    and dyn_res_runs[i]["serving"]["total_ttft_ms"] < dyn_res_runs[i + 1]["serving"]["total_ttft_ms"]
                    and dyn_res_runs[i]["serving"]["visual_kv_cache_gb"] < dyn_res_runs[i + 1]["serving"]["visual_kv_cache_gb"]
                    and fix_res_runs[i]["tokenization"]["compressed_visual_tokens"] == fix_res_runs[i + 1]["tokenization"]["compressed_visual_tokens"]
                    and fix_res_runs[i]["tokenization"]["ocr_retention_pct"] > fix_res_runs[i + 1]["tokenization"]["ocr_retention_pct"]
                    for i in range(len(res_grid) - 1)
                )
            ),
            "detail": (
                "Dynamic 2D-RoPE tokens 480p..4K: "
                + " < ".join(str(r["tokenization"]["compressed_visual_tokens"]) for r in dyn_res_runs)
                + f"; Fixed-Crop stays flat at {fix_res_runs[0]['tokenization']['compressed_visual_tokens']} tok while losing detail"
            ),
        },
        {
            "id": "INV-06",
            "name": "video_fps_and_clip_duration_monotonic",
            "passed": (
                all(
                    fps_runs[i]["tokenization"]["frame_count"] < fps_runs[i + 1]["tokenization"]["frame_count"]
                    and fps_runs[i]["tokenization"]["compressed_visual_tokens"] < fps_runs[i + 1]["tokenization"]["compressed_visual_tokens"]
                    and fps_runs[i]["serving"]["total_ttft_ms"] < fps_runs[i + 1]["serving"]["total_ttft_ms"]
                    and fps_runs[i]["serving"]["visual_kv_cache_gb"] < fps_runs[i + 1]["serving"]["visual_kv_cache_gb"]
                    for i in range(len(fps_runs) - 1)
                )
                and all(
                    dur_runs[i]["tokenization"]["frame_count"] < dur_runs[i + 1]["tokenization"]["frame_count"]
                    and dur_runs[i]["tokenization"]["compressed_visual_tokens"] < dur_runs[i + 1]["tokenization"]["compressed_visual_tokens"]
                    and dur_runs[i]["serving"]["total_ttft_ms"] < dur_runs[i + 1]["serving"]["total_ttft_ms"]
                    and dur_runs[i]["serving"]["visual_kv_cache_gb"] < dur_runs[i + 1]["serving"]["visual_kv_cache_gb"]
                    for i in range(len(dur_runs) - 1)
                )
            ),
            "detail": "Increasing video_fps (5->15->30) and clip_duration_sec (10->30->60) strictly raises frames, tokens, TTFT, and KV-cache GB",
        },
        {
            "id": "INV-07",
            "name": "patch_size_coarsening_reduces_tokens_and_detail",
            "passed": all(
                patch_runs[i]["tokenization"]["raw_visual_patches"] > patch_runs[i + 1]["tokenization"]["raw_visual_patches"]
                and patch_runs[i]["tokenization"]["compressed_visual_tokens"] > patch_runs[i + 1]["tokenization"]["compressed_visual_tokens"]
                and patch_runs[i]["serving"]["total_ttft_ms"] > patch_runs[i + 1]["serving"]["total_ttft_ms"]
                and patch_runs[i]["tokenization"]["ocr_retention_pct"] > patch_runs[i + 1]["tokenization"]["ocr_retention_pct"]
                for i in range(len(patch_runs) - 1)
            ),
            "detail": (
                "Patch 14->16->28 tokens: "
                + " > ".join(str(r["tokenization"]["compressed_visual_tokens"]) for r in patch_runs)
                + "; TTFT & OCR detail strictly decrease"
            ),
        },
        {
            "id": "INV-08",
            "name": "video_hbm_oom_guard_and_h100_speedup",
            "passed": (
                qwen_vid["serving"]["oom"] is True
                and qwen_vid["verdict"]["code"] == "FAIL_HBM_OOM"
                and temp_vid["serving"]["oom"] is False
                and gpu_runs["h100_80gb_vllm"]["serving"]["total_ttft_ms"]
                < gpu_runs["a100_80gb_sglang"]["serving"]["total_ttft_ms"]
                < gpu_runs["l40s_48gb_trt"]["serving"]["total_ttft_ms"]
                < gpu_runs["edge_orin_64gb"]["serving"]["total_ttft_ms"]
            ),
            "detail": (
                f"30fps x 20s H100: unpooled Dynamic 2D-RoPE OOMs ({qwen_vid['serving']['total_hbm_gb']:.1f} GB) while "
                f"Temporal Pool fits ({temp_vid['serving']['total_hbm_gb']:.1f} GB); H100 TTFT {gpu_runs['h100_80gb_vllm']['serving']['total_ttft_ms']:.1f} ms fastest"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "pipelines_total": len(PIPELINE_CATALOG),
        "workloads_total": len(WORKLOAD_CATALOG),
        "gpus_total": len(GPU_CATALOG),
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
    return run_multimodal_vlm_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Multimodal Vision-Language Tokenization, Dynamic Resolution & Video-Stream Serving Lab CLI"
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
        help="Verify SHA-256 signature and invariants of receipt JSON (defaults to experiments/results/multimodal_vlm_receipt.json)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the default simulation (or receipt when paired with --write) as JSON to stdout",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print pipelines, workloads, GPUs, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --write",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_multimodal_vlm_catalog(), indent=2))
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
        receipt = run_multimodal_vlm_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        if args.json:
            print(json.dumps(receipt, indent=2))
        else:
            print(
                f"MULTIMODAL VLM LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
                f"{receipt['presets_total']} presets verified -> {target} "
                f"(signature={receipt['signature'][:16]}...)"
            )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_multimodal_vlm(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
