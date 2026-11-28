"""Tests for voice_turn_latency."""

from __future__ import annotations

import json
import pytest

from voice_turn_latency import (
    BargeInConfig,
    LatencyDistribution,
    PipelineConfig,
    __version__,
    analyze_barge_in,
    analyze_pipeline,
    compare_pipelines,
    get_preset,
    list_presets,
)
from voice_turn_latency.cli import main


def test_streaming_beats_batch_pipeline() -> None:
    batch = get_preset("cascade_batch")
    streaming = get_preset("cascade_streaming")
    edge = get_preset("edge_low_latency")

    comparison = compare_pipelines([batch, streaming, edge], samples=1500, seed=7)
    by_name = {r.name: r for r in comparison.reports}

    assert comparison.winner_p95 == "edge_low_latency"
    assert comparison.winner_p50 == "edge_low_latency"
    assert by_name["edge_low_latency"].p95_ms < by_name["cascade_streaming"].p95_ms
    assert by_name["cascade_streaming"].p95_ms < by_name["cascade_batch"].p95_ms
    assert by_name["cascade_batch"].conversational_grade == "sluggish"


def test_deterministic_seeded_simulation_and_attribution() -> None:
    cfg = get_preset("cascade_streaming")
    r1 = analyze_pipeline(cfg, samples=1000, seed=123)
    r2 = analyze_pipeline(cfg, samples=1000, seed=123)

    assert r1.to_dict() == r2.to_dict()
    assert r1.p50_ms <= r1.p90_ms <= r1.p95_ms <= r1.p99_ms
    total_share = sum(stage.share_of_mean_pct for stage in r1.stages)
    assert pytest.approx(total_share, abs=0.2) == 100.0
    assert r1.bottleneck_stage in {stage.stage for stage in r1.stages}


def test_speculative_prefill_reduces_llm_stage_latency() -> None:
    base = PipelineConfig(
        name="no_prefill",
        speculative_prefill_overlap=0.0,
        llm_ttft_ms=LatencyDistribution(300.0, 600.0),
    )
    prefill = PipelineConfig(
        name="with_prefill",
        speculative_prefill_overlap=0.5,
        llm_ttft_ms=LatencyDistribution(300.0, 600.0),
    )

    rep_base = analyze_pipeline(base, samples=1500, seed=99)
    rep_prefill = analyze_pipeline(prefill, samples=1500, seed=99)

    assert rep_prefill.p50_ms < rep_base.p50_ms - 100.0
    assert rep_prefill.p95_ms < rep_base.p95_ms - 150.0


def test_barge_in_cutoff_budget() -> None:
    fast = BargeInConfig(
        vad_onset_ms=LatencyDistribution(35.0, 65.0),
        aec_stabilize_ms=LatencyDistribution(10.0, 20.0),
        control_rtt_ms=LatencyDistribution(20.0, 40.0),
        generation_cancel_ms=LatencyDistribution(15.0, 30.0),
        audio_buffer_flush_ms=LatencyDistribution(15.0, 30.0),
        target_cutoff_ms=200.0,
    )
    slow = BargeInConfig(
        vad_onset_ms=LatencyDistribution(140.0, 240.0),
        audio_buffer_flush_ms=LatencyDistribution(120.0, 200.0),
        target_cutoff_ms=200.0,
    )

    fast_res = analyze_barge_in(fast, samples=1000, seed=11)
    slow_res = analyze_barge_in(slow, samples=1000, seed=11)

    assert fast_res.meets_p95_target is True
    assert slow_res.meets_p95_target is False
    assert fast_res.p95_ms < slow_res.p95_ms
    assert fast_res.sla_pass_rate_pct > 95.0


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError):
        LatencyDistribution(p50_ms=-5.0, p95_ms=10.0)

    with pytest.raises(ValueError):
        LatencyDistribution(p50_ms=200.0, p95_ms=100.0)

    with pytest.raises(ValueError):
        PipelineConfig(name="bad_overlap", speculative_prefill_overlap=0.95)

    with pytest.raises(ValueError):
        PipelineConfig(name="bad_tokens", llm_tts_chunk_tokens=20, llm_full_response_tokens=10)

    with pytest.raises(ValueError):
        analyze_pipeline(get_preset("cascade_streaming"), samples=10)

    with pytest.raises(KeyError):
        get_preset("nonexistent_preset")


def test_cli_demo_and_subcommands(capsys: pytest.CaptureFixture[str]) -> None:
    assert __version__ == "0.1.0"
    assert len(list_presets()) == 3

    code = main(["--demo", "--samples", "300", "--seed", "5"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["winner_p95"] == "edge_low_latency"
    assert len(payload["reports"]) == 3

    code = main(
        [
            "--samples",
            "300",
            "analyze",
            "--preset",
            "cascade_streaming",
            "--vad",
            "150,240",
            "--speculative-overlap",
            "0.4",
        ]
    )
    assert code == 0
    analyze_payload = json.loads(capsys.readouterr().out)
    assert analyze_payload["name"] == "cascade_streaming"
    assert "barge_in" in analyze_payload

    code = main(["--samples", "300", "barge-in", "--target-cutoff-ms", "220"])
    assert code == 0
    barge_payload = json.loads(capsys.readouterr().out)
    assert barge_payload["target_cutoff_ms"] == 220.0
