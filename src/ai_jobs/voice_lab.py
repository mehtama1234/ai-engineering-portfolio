"""Real-Time Voice & Multimodal Turn-Taking Latency Lab (Python 3.10+ stdlib only).

Deterministically models full-duplex Mouth-to-Ear voice-to-voice turn-taking,
tail latency (p50/p95 vs. 500ms human conversational threshold), barge-in
cancellation (vs. 200ms stop budget), and $/hour voice unit economics across
5 network and architecture profiles:
  - fiber_cascaded
  - fiveg_cascaded
  - congested_wifi
  - edge_local
  - native_audio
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "voice_lab_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "realtime-voice-turn-taking-latency-lab"

CONVERSATIONAL_THRESHOLD_MS = 500.0
BARGE_IN_THRESHOLD_MS = 200.0
OPUS_FRAME_MS = 20.0
BATCH_ASR_PENALTY_MS = 240.0
FULL_TTS_PENALTY_MS = 320.0
CLIENT_FLUSH_MS = 15.0
NO_BARGE_IN_BASE_MS = 1400.0

PROFILE_CATALOG: dict[str, dict[str, Any]] = {
    "fiber_cascaded": {
        "id": "fiber_cascaded",
        "name": "Fiber Cascaded",
        "architecture": "cascaded",
        "description": "Low-jitter enterprise fiber running streaming ASR -> LLM -> sentence-chunked TTS.",
        "network_rtt_ms": 18.0,
        "jitter_std_ms": 4.0,
        "packet_loss_pct": 0.1,
        "vad_endpoint_ms": 160.0,
        "asr_finalization_ms": 75.0,
        "llm_ttft_ms": 115.0,
        "tts_first_byte_ms": 60.0,
        "webrtc_jitter_buffer_ms": 25.0,
        "barge_in_vad_ms": 45.0,
        "cancel_rpc_ms": 25.0,
    },
    "fiveg_cascaded": {
        "id": "fiveg_cascaded",
        "name": "5G Cellular Cascaded",
        "architecture": "cascaded",
        "description": "Mobile 5G link with moderate cellular RTT, jitter buffer padding, and cloud cascaded stack.",
        "network_rtt_ms": 48.0,
        "jitter_std_ms": 14.0,
        "packet_loss_pct": 0.8,
        "vad_endpoint_ms": 180.0,
        "asr_finalization_ms": 85.0,
        "llm_ttft_ms": 135.0,
        "tts_first_byte_ms": 70.0,
        "webrtc_jitter_buffer_ms": 45.0,
        "barge_in_vad_ms": 50.0,
        "cancel_rpc_ms": 25.0,
    },
    "congested_wifi": {
        "id": "congested_wifi",
        "name": "Congested Wi-Fi Cascaded",
        "architecture": "cascaded",
        "description": "Contended shared Wi-Fi with elevated packet loss, PLC recovery overhead, and deep jitter buffer.",
        "network_rtt_ms": 95.0,
        "jitter_std_ms": 32.0,
        "packet_loss_pct": 3.5,
        "vad_endpoint_ms": 200.0,
        "asr_finalization_ms": 105.0,
        "llm_ttft_ms": 145.0,
        "tts_first_byte_ms": 80.0,
        "webrtc_jitter_buffer_ms": 95.0,
        "barge_in_vad_ms": 50.0,
        "cancel_rpc_ms": 25.0,
    },
    "edge_local": {
        "id": "edge_local",
        "name": "Edge Local (On-Device)",
        "architecture": "edge_local",
        "description": "Local NPU/GPU voice pipeline eliminating WAN RTT, cloud transport fees, and packet loss.",
        "network_rtt_ms": 2.0,
        "jitter_std_ms": 1.0,
        "packet_loss_pct": 0.0,
        "vad_endpoint_ms": 160.0,
        "asr_finalization_ms": 95.0,
        "llm_ttft_ms": 110.0,
        "tts_first_byte_ms": 45.0,
        "webrtc_jitter_buffer_ms": 10.0,
        "barge_in_vad_ms": 45.0,
        "cancel_rpc_ms": 15.0,
    },
    "native_audio": {
        "id": "native_audio",
        "name": "Native Audio-to-Audio",
        "architecture": "native_audio",
        "description": "Unified speech-to-speech multimodal model bypassing separate ASR/TTS serialization at higher token cost.",
        "network_rtt_ms": 22.0,
        "jitter_std_ms": 5.0,
        "packet_loss_pct": 0.1,
        "vad_endpoint_ms": 140.0,
        "asr_finalization_ms": 0.0,
        "llm_ttft_ms": 135.0,
        "tts_first_byte_ms": 15.0,
        "webrtc_jitter_buffer_ms": 25.0,
        "barge_in_vad_ms": 40.0,
        "cancel_rpc_ms": 20.0,
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "profile": "fiber_cascaded",
    "vad_endpoint_ms": 160.0,
    "asr_finalization_ms": 75.0,
    "llm_ttft_ms": 115.0,
    "tts_first_byte_ms": 60.0,
    "webrtc_jitter_buffer_ms": 25.0,
    "network_rtt_ms": 18.0,
    "packet_loss_pct": 0.1,
    "streaming_asr": True,
    "sentence_chunked_tts": True,
    "barge_in_enabled": True,
    "turns_per_hour": 60,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_PROFILE_STAGE_FIELDS = (
    "vad_endpoint_ms",
    "asr_finalization_ms",
    "llm_ttft_ms",
    "tts_first_byte_ms",
    "webrtc_jitter_buffer_ms",
    "network_rtt_ms",
    "packet_loss_pct",
)

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "vad_endpoint_ms": (60.0, 500.0),
    "asr_finalization_ms": (0.0, 400.0),
    "llm_ttft_ms": (40.0, 800.0),
    "tts_first_byte_ms": (10.0, 400.0),
    "webrtc_jitter_buffer_ms": (5.0, 200.0),
    "network_rtt_ms": (1.0, 300.0),
    "packet_loss_pct": (0.0, 15.0),
}

_BOOL_FIELDS = (
    "streaming_asr",
    "sentence_chunked_tts",
    "barge_in_enabled",
)

_STAGE_LABELS: dict[str, str] = {
    "uplink_ms": "Uplink + Opus",
    "vad_ms": "VAD Endpointing",
    "asr_ms": "Streaming ASR",
    "llm_ttft_ms": "LLM TTFT",
    "tts_ms": "TTS First Byte",
    "downlink_jitter_ms": "Downlink + Jitter",
}


def _round2(value: float) -> float:
    return round(float(value), 2)


def _round4(value: float) -> float:
    return round(float(value), 4)


def _validate_float(name: str, value: Any, lo: float, hi: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite number in [{lo}, {hi}]")
    fval = float(value)
    if not math.isfinite(fval) or fval < lo or fval > hi:
        raise ValueError(f"{name} must be a finite number in [{lo}, {hi}], got {value!r}")
    return fval


def _validate_int(name: str, value: Any, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer in [{lo}, {hi}]")
    if value < lo or value > hi:
        raise ValueError(f"{name} must be an integer in [{lo}, {hi}], got {value!r}")
    return value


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

    profile_id = raw.get("profile", DEFAULT_CONFIG["profile"])
    if not isinstance(profile_id, str) or profile_id not in PROFILE_CATALOG:
        raise KeyError(f"Unknown profile: {profile_id!r}")

    profile = PROFILE_CATALOG[profile_id]

    merged: dict[str, Any] = dict(DEFAULT_CONFIG)
    merged["profile"] = profile_id
    for field in _PROFILE_STAGE_FIELDS:
        merged[field] = profile[field]
    for key, val in raw.items():
        merged[key] = val

    normalized: dict[str, Any] = {"profile": profile_id}
    for field, (lo, hi) in _FLOAT_BOUNDS.items():
        normalized[field] = _validate_float(field, merged[field], lo, hi)
    for field in _BOOL_FIELDS:
        normalized[field] = _validate_bool(field, merged[field])
    normalized["turns_per_hour"] = _validate_int("turns_per_hour", merged["turns_per_hour"], 10, 240)
    return normalized


def list_profiles() -> dict[str, Any]:
    """Return deep copies of the 5 voice profiles, defaults, and SLA thresholds."""
    return {
        "profiles": copy.deepcopy(PROFILE_CATALOG),
        "default_config": copy.deepcopy(DEFAULT_CONFIG),
        "thresholds": {
            "conversational_m2e_ms": CONVERSATIONAL_THRESHOLD_MS,
            "barge_in_stop_ms": BARGE_IN_THRESHOLD_MS,
        },
    }


def simulate_voice(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Deterministically simulate Mouth-to-Ear turn-taking, barge-in, and voice economics."""
    cfg = _normalize_config(config)
    profile = PROFILE_CATALOG[cfg["profile"]]
    arch = profile["architecture"]

    # 1. Stage-by-stage p50 Mouth-to-Ear breakdown
    uplink_ms = OPUS_FRAME_MS + (cfg["network_rtt_ms"] / 2.0)
    vad_ms = cfg["vad_endpoint_ms"]
    if arch == "native_audio":
        asr_ms = 0.0
    else:
        asr_ms = cfg["asr_finalization_ms"] + (0.0 if cfg["streaming_asr"] else BATCH_ASR_PENALTY_MS)

    llm_ttft_ms = cfg["llm_ttft_ms"]

    if arch == "native_audio":
        tts_ms = 15.0
    else:
        tts_ms = cfg["tts_first_byte_ms"] + (0.0 if cfg["sentence_chunked_tts"] else FULL_TTS_PENALTY_MS)

    plc_loss_ms = cfg["packet_loss_pct"] * 18.0
    downlink_jitter_ms = (cfg["network_rtt_ms"] / 2.0) + cfg["webrtc_jitter_buffer_ms"] + plc_loss_ms

    p50_m2e_ms = uplink_ms + vad_ms + asr_ms + llm_ttft_ms + tts_ms + downlink_jitter_ms

    stages_raw = {
        "uplink_ms": uplink_ms,
        "vad_ms": vad_ms,
        "asr_ms": asr_ms,
        "llm_ttft_ms": llm_ttft_ms,
        "tts_ms": tts_ms,
        "downlink_jitter_ms": downlink_jitter_ms,
    }
    bottleneck_stage = max(stages_raw.keys(), key=lambda k: stages_raw[k])

    # 2. p95 tail latency model (root-sum-square stage sigmas + packet-loss burst)
    sig_vad = 0.10 * vad_ms
    sig_asr = 0.16 * asr_ms
    sig_llm = 0.24 * llm_ttft_ms
    sig_tts = 0.15 * tts_ms
    sig_net = (profile["jitter_std_ms"] * 1.4) + (cfg["packet_loss_pct"] * 22.0)
    rss_sigma = math.sqrt(
        sig_vad * sig_vad
        + sig_asr * sig_asr
        + sig_llm * sig_llm
        + sig_tts * sig_tts
        + sig_net * sig_net
    )
    p95_m2e_ms = p50_m2e_ms + 1.645 * rss_sigma + (cfg["packet_loss_pct"] * 16.0)

    p50_within_500ms = p50_m2e_ms <= CONVERSATIONAL_THRESHOLD_MS
    p95_within_500ms = p95_m2e_ms <= CONVERSATIONAL_THRESHOLD_MS
    headroom_p50_ms = CONVERSATIONAL_THRESHOLD_MS - p50_m2e_ms
    headroom_p95_ms = CONVERSATIONAL_THRESHOLD_MS - p95_m2e_ms

    # 3. Barge-in cancellation latency
    if cfg["barge_in_enabled"]:
        barge_in_stop_ms = (
            OPUS_FRAME_MS
            + (cfg["network_rtt_ms"] / 2.0)
            + profile["barge_in_vad_ms"]
            + profile["cancel_rpc_ms"]
            + CLIENT_FLUSH_MS
            + (cfg["packet_loss_pct"] * 8.0)
        )
    else:
        barge_in_stop_ms = NO_BARGE_IN_BASE_MS + (cfg["network_rtt_ms"] / 2.0)

    barge_in_within_budget = barge_in_stop_ms <= BARGE_IN_THRESHOLD_MS

    # 4. Voice unit economics ($/hour, $/1k minutes, $/turn)
    turn_scale = cfg["turns_per_hour"] / 60.0
    if arch == "native_audio":
        asr_usd_per_hr = 0.0
        llm_usd_per_hr = 3.60 * turn_scale
        tts_usd_per_hr = 0.0
        transport_usd_per_hr = 0.05 + 0.015 * cfg["packet_loss_pct"]
    elif arch == "edge_local":
        asr_usd_per_hr = 0.04
        llm_usd_per_hr = 0.10 * turn_scale
        tts_usd_per_hr = 0.04 * turn_scale
        transport_usd_per_hr = 0.0
    else:
        asr_usd_per_hr = 0.26 * (1.0 + 0.02 * cfg["packet_loss_pct"])
        llm_usd_per_hr = 0.36 * turn_scale
        tts_usd_per_hr = 0.28 * turn_scale
        transport_usd_per_hr = 0.05 + 0.015 * cfg["packet_loss_pct"]

    total_usd_per_hr = asr_usd_per_hr + llm_usd_per_hr + tts_usd_per_hr + transport_usd_per_hr
    cost_per_1k_minutes_usd = total_usd_per_hr * (1000.0 / 60.0)
    cost_per_turn_usd = total_usd_per_hr / cfg["turns_per_hour"]

    return {
        "config": cfg,
        "profile": copy.deepcopy(profile),
        "stages_ms": {
            "uplink_ms": _round2(uplink_ms),
            "vad_ms": _round2(vad_ms),
            "asr_ms": _round2(asr_ms),
            "llm_ttft_ms": _round2(llm_ttft_ms),
            "tts_ms": _round2(tts_ms),
            "downlink_jitter_ms": _round2(downlink_jitter_ms),
        },
        "latency": {
            "p50_m2e_ms": _round2(p50_m2e_ms),
            "p95_m2e_ms": _round2(p95_m2e_ms),
            "threshold_ms": CONVERSATIONAL_THRESHOLD_MS,
            "p50_within_500ms": p50_within_500ms,
            "p95_within_500ms": p95_within_500ms,
            "headroom_p50_ms": _round2(headroom_p50_ms),
            "headroom_p95_ms": _round2(headroom_p95_ms),
            "bottleneck_stage": bottleneck_stage,
            "bottleneck_label": _STAGE_LABELS[bottleneck_stage],
        },
        "barge_in": {
            "enabled": cfg["barge_in_enabled"],
            "stop_ms": _round2(barge_in_stop_ms),
            "threshold_ms": BARGE_IN_THRESHOLD_MS,
            "within_budget": barge_in_within_budget,
        },
        "economics": {
            "asr_usd_per_hr": _round4(asr_usd_per_hr),
            "llm_usd_per_hr": _round4(llm_usd_per_hr),
            "tts_usd_per_hr": _round4(tts_usd_per_hr),
            "transport_usd_per_hr": _round4(transport_usd_per_hr),
            "total_usd_per_hr": _round4(total_usd_per_hr),
            "cost_per_1k_minutes_usd": _round2(cost_per_1k_minutes_usd),
            "cost_per_turn_usd": _round4(cost_per_turn_usd),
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


def verify_voice_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Benchmark all 5 voice profiles, check 8 invariants, and emit a signed receipt."""
    profile_benchmarks: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}

    for profile_id in PROFILE_CATALOG:
        sim = simulate_voice({"profile": profile_id})
        by_id[profile_id] = sim
        profile_benchmarks.append(
            {
                "profile": profile_id,
                "name": sim["profile"]["name"],
                "architecture": sim["profile"]["architecture"],
                "stages_ms": sim["stages_ms"],
                "p50_m2e_ms": sim["latency"]["p50_m2e_ms"],
                "p95_m2e_ms": sim["latency"]["p95_m2e_ms"],
                "p50_within_500ms": sim["latency"]["p50_within_500ms"],
                "p95_within_500ms": sim["latency"]["p95_within_500ms"],
                "bottleneck_stage": sim["latency"]["bottleneck_stage"],
                "barge_in_stop_ms": sim["barge_in"]["stop_ms"],
                "barge_in_within_budget": sim["barge_in"]["within_budget"],
                "total_usd_per_hr": sim["economics"]["total_usd_per_hr"],
                "cost_per_1k_minutes_usd": sim["economics"]["cost_per_1k_minutes_usd"],
            }
        )

    fiber = by_id["fiber_cascaded"]
    fiveg = by_id["fiveg_cascaded"]
    wifi = by_id["congested_wifi"]
    edge = by_id["edge_local"]
    native = by_id["native_audio"]

    no_stream_asr = simulate_voice({"profile": "fiber_cascaded", "streaming_asr": False})
    no_chunk_tts = simulate_voice({"profile": "fiber_cascaded", "sentence_chunked_tts": False})
    no_barge_in = simulate_voice({"profile": "fiber_cascaded", "barge_in_enabled": False})
    low_loss = simulate_voice({"profile": "fiber_cascaded", "packet_loss_pct": 0.0})
    high_loss = simulate_voice({"profile": "fiber_cascaded", "packet_loss_pct": 5.0})

    invariants = [
        {
            "id": "INV-01",
            "name": "five_profiles_simulated",
            "passed": (
                len(profile_benchmarks) == 5
                and all(
                    b["p50_m2e_ms"] > 0.0 and b["p95_m2e_ms"] > 0.0 and b["barge_in_stop_ms"] > 0.0
                    for b in profile_benchmarks
                )
            ),
            "detail": f"{len(profile_benchmarks)}/5 voice profiles simulated with positive p50, p95, and barge-in latencies",
        },
        {
            "id": "INV-02",
            "name": "native_audio_and_edge_meet_500ms_p50_and_p95",
            "passed": (
                native["latency"]["p50_within_500ms"] is True
                and native["latency"]["p95_within_500ms"] is True
                and edge["latency"]["p50_within_500ms"] is True
                and edge["latency"]["p95_within_500ms"] is True
            ),
            "detail": (
                f"native p50/p95={native['latency']['p50_m2e_ms']}/{native['latency']['p95_m2e_ms']}ms; "
                f"edge p50/p95={edge['latency']['p50_m2e_ms']}/{edge['latency']['p95_m2e_ms']}ms"
            ),
        },
        {
            "id": "INV-03",
            "name": "fiber_cascaded_beats_5g_and_congested_wifi",
            "passed": (
                fiber["latency"]["p50_m2e_ms"] < fiveg["latency"]["p50_m2e_ms"] < wifi["latency"]["p50_m2e_ms"]
                and fiber["latency"]["p95_m2e_ms"] < fiveg["latency"]["p95_m2e_ms"] < wifi["latency"]["p95_m2e_ms"]
            ),
            "detail": (
                f"p50 fiber={fiber['latency']['p50_m2e_ms']} < 5G={fiveg['latency']['p50_m2e_ms']} "
                f"< wifi={wifi['latency']['p50_m2e_ms']}ms"
            ),
        },
        {
            "id": "INV-04",
            "name": "congested_wifi_breaches_500ms_threshold",
            "passed": (
                wifi["latency"]["p50_m2e_ms"] > CONVERSATIONAL_THRESHOLD_MS
                and wifi["latency"]["p95_m2e_ms"] > CONVERSATIONAL_THRESHOLD_MS
                and wifi["latency"]["p50_within_500ms"] is False
                and wifi["latency"]["p95_within_500ms"] is False
            ),
            "detail": f"congested_wifi p50={wifi['latency']['p50_m2e_ms']}ms, p95={wifi['latency']['p95_m2e_ms']}ms (> 500ms)",
        },
        {
            "id": "INV-05",
            "name": "streaming_asr_and_sentence_tts_reduce_m2e",
            "passed": (
                no_stream_asr["latency"]["p50_m2e_ms"] > fiber["latency"]["p50_m2e_ms"]
                and no_chunk_tts["latency"]["p50_m2e_ms"] > fiber["latency"]["p50_m2e_ms"]
            ),
            "detail": (
                f"fiber={fiber['latency']['p50_m2e_ms']}ms vs batch_asr={no_stream_asr['latency']['p50_m2e_ms']}ms "
                f"and full_tts={no_chunk_tts['latency']['p50_m2e_ms']}ms"
            ),
        },
        {
            "id": "INV-06",
            "name": "barge_in_cancellation_meets_200ms_on_fiber_and_fails_when_disabled",
            "passed": (
                fiber["barge_in"]["within_budget"] is True
                and fiber["barge_in"]["stop_ms"] <= BARGE_IN_THRESHOLD_MS
                and no_barge_in["barge_in"]["within_budget"] is False
                and no_barge_in["barge_in"]["stop_ms"] > 1000.0
            ),
            "detail": f"fiber barge-in={fiber['barge_in']['stop_ms']}ms vs disabled={no_barge_in['barge_in']['stop_ms']}ms",
        },
        {
            "id": "INV-07",
            "name": "p95_strictly_exceeds_p50_and_grows_with_packet_loss",
            "passed": (
                all(b["p95_m2e_ms"] > b["p50_m2e_ms"] for b in profile_benchmarks)
                and (high_loss["latency"]["p95_m2e_ms"] - high_loss["latency"]["p50_m2e_ms"])
                > (low_loss["latency"]["p95_m2e_ms"] - low_loss["latency"]["p50_m2e_ms"])
            ),
            "detail": (
                f"tail spread 0% loss={_round2(low_loss['latency']['p95_m2e_ms'] - low_loss['latency']['p50_m2e_ms'])}ms "
                f"-> 5% loss={_round2(high_loss['latency']['p95_m2e_ms'] - high_loss['latency']['p50_m2e_ms'])}ms"
            ),
        },
        {
            "id": "INV-08",
            "name": "voice_economics_ordering",
            "passed": (
                edge["economics"]["total_usd_per_hr"]
                < fiber["economics"]["total_usd_per_hr"]
                < native["economics"]["total_usd_per_hr"]
            ),
            "detail": (
                f"edge=${edge['economics']['total_usd_per_hr']:.2f}/hr "
                f"< fiber=${fiber['economics']['total_usd_per_hr']:.2f}/hr "
                f"< native=${native['economics']['total_usd_per_hr']:.2f}/hr"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "profiles_total": len(PROFILE_CATALOG),
        "conversational_threshold_ms": CONVERSATIONAL_THRESHOLD_MS,
        "barge_in_threshold_ms": BARGE_IN_THRESHOLD_MS,
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": fiber,
        "profile_benchmarks": profile_benchmarks,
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
    return verify_voice_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Real-Time Voice & Multimodal Turn-Taking Latency Lab CLI"
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Run all 5 voice profile benchmarks & 8 invariants and write signed receipt",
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
        help="Print the 5 voice profiles, defaults, and thresholds as JSON",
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
            f"(profiles={data.get('profiles_total')}, "
            f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
            f"sha256={data['receipt_sha256'][:16]}...)"
        )
        return 0

    if args.verify_all:
        receipt = verify_voice_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        print(
            f"VOICE LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
            f"{receipt['profiles_total']} profiles verified -> {target} "
            f"(sha256={receipt['receipt_sha256'][:16]}...)"
        )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_voice(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
