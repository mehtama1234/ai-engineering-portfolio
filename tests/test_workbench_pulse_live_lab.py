from __future__ import annotations

import json
from pathlib import Path

from ai_jobs.market_pulse import compute_market_pulse, evaluate_temporal_validity
from ai_jobs.workbench_api import CitationCheckRequest, JobMatchRequest, KvCacheRequest, citation_check, health, kv_cache, match_jd
from experiments.live_benchmark_lab import run_live_benchmark

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_temporal_validity_guardrails():
    same_day = evaluate_temporal_validity("2026-11-25", "2026-11-25", matched_panel_overlap=50)
    assert not same_day["directional_trend_permitted"]
    assert "same_day_or_non_increasing_dates" in same_day["refusal_reasons"]

    low_overlap = evaluate_temporal_validity("2026-11-19", "2026-11-25", matched_panel_overlap=3)
    assert not low_overlap["directional_trend_permitted"]

    valid = evaluate_temporal_validity("2026-11-19", "2026-11-25", matched_panel_overlap=50)
    assert valid["directional_trend_permitted"]


def test_market_pulse_matched_panel():
    pulse = compute_market_pulse()
    assert pulse["matched_panel"]["configured_companies"] == 50
    assert pulse["matched_panel"]["observed_companies"] == 50
    assert pulse["temporal_gate"]["directional_trend_permitted"] is True
    assert len(pulse["daily_arrivals"]) >= 2
    assert len(pulse["theme_velocity"]) == 15


def test_live_http_benchmark_local_server():
    res = run_live_benchmark(mode="local-server")
    assert res["execution_mode"] == "local_http_reference_server"
    assert res["cases_passed"] == res["cases_total"] == 6
    assert res["fallback_triggered"] == 1
    assert res["fallback_succeeded"] == 1
    assert res["latency_p95_ms"] >= res["latency_p50_ms"] > 0


def test_workbench_api_endpoints():
    assert health()["status"] == "ok"
    m = match_jd(JobMatchRequest(title="Inference Engineer", job_description="Optimize GPU KV cache, batching SLOs, and FP8 quantization."))
    assert m["primary_theme_id"] == "T04"
    assert len(m["matched_packages"]) >= 1

    kv = kv_cache(KvCacheRequest(layers=80, kv_heads=8, head_dim=128, seq_len=32768, batch_size=16, precision_bytes=2, gpu_vram_gb=80.0))
    assert kv["kv_cache_gb"] == 160.0
    assert kv["oom_risk"] is True

    cit = citation_check(
        CitationCheckRequest(
            sources=["KV cache memory scales linearly with batch size and sequence length."],
            answer="KV cache memory scales linearly with batch size. Unrelated claim about Mars rockets.",
        )
    )
    assert cit["sentence_count"] == 2
    assert cit["supported_count"] == 1
    assert cit["groundedness_pct"] == 50.0
