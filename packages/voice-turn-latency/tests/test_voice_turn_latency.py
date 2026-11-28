"""Tests for voice_turn_latency."""

from __future__ import annotations

import json
import pytest

from voice_turn_latency import (
    BargeInConfig,
    LatencyDistribution,
    PipelineConfig,
    StreamingOverlapConfig,
    __version__,
    analyze_barge_in,
    analyze_pipeline,
    analyze_turn_and_barge_in_jitter,
    compare_pipelines,
    get_preset,
    list_presets,
    run_benchmark,
    simulate_streaming_overlap,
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


def test_streaming_overlap_speculation_rollback_and_underruns() -> None:
    spec_cfg = StreamingOverlapConfig(
        name="spec_fast",
        speculative_llm_enabled=True,
        speculative_trigger_lead_ms=140.0,
        speculative_invalidation_rate=0.0,
        llm_tokens_per_sec=80.0,
        sentence_token_counts=(6, 12, 10),
    )
    adversarial_rollback_cfg = StreamingOverlapConfig(
        name="spec_always_invalidated",
        speculative_llm_enabled=True,
        speculative_trigger_lead_ms=140.0,
        speculative_invalidation_rate=1.0,
        speculative_rollback_overhead_ms=40.0,
        llm_tokens_per_sec=80.0,
        sentence_token_counts=(6, 12, 10),
    )
    slow_llm_underrun_cfg = StreamingOverlapConfig(
        name="slow_llm_underrun",
        speculative_llm_enabled=False,
        llm_tokens_per_sec=3.0,  # slower than spoken speech -> mid-turn stalls
        ms_per_spoken_token=150.0,
        sentence_token_counts=(4, 15, 15),
    )

    spec_rep = simulate_streaming_overlap(spec_cfg, samples=400, seed=17)
    rollback_rep = simulate_streaming_overlap(
        adversarial_rollback_cfg, samples=400, seed=17
    )
    underrun_rep = simulate_streaming_overlap(
        slow_llm_underrun_cfg, samples=200, seed=17
    )

    assert spec_rep.p95_ms < rollback_rep.p95_ms
    assert spec_rep.overlap_savings_p95_ms > 0.0
    assert spec_rep.speculative_rollback_rate_pct == 0.0
    assert rollback_rep.speculative_rollback_rate_pct == 100.0
    assert len(spec_rep.sample_trace) == 3
    assert spec_rep.sample_trace[0].playback_start_ms <= spec_rep.sample_trace[1].playback_start_ms
    assert underrun_rep.mid_turn_underrun_rate_pct > 95.0
    assert underrun_rep.underrun_gap_p95_ms > 0.0


def test_turn_and_barge_in_jitter_analysis_under_bursts() -> None:
    edge = get_preset("edge_low_latency")
    streaming = get_preset("cascade_streaming")

    calm_edge = analyze_turn_and_barge_in_jitter(
        edge, samples=500, seed=31, burst_probability=0.0, burst_multiplier=1.0
    )
    bursty_streaming = analyze_turn_and_barge_in_jitter(
        streaming, samples=500, seed=31, burst_probability=0.25, burst_multiplier=2.2
    )
    calm_edge_repeat = analyze_turn_and_barge_in_jitter(
        edge, samples=500, seed=31, burst_probability=0.0, burst_multiplier=1.0
    )

    assert calm_edge.to_dict() == calm_edge_repeat.to_dict()
    assert calm_edge.turn_jitter_p95_ms < bursty_streaming.turn_jitter_p95_ms
    assert calm_edge.barge_in_jitter_p95_ms < bursty_streaming.barge_in_jitter_p95_ms
    assert bursty_streaming.turn_tail_spread_ms > calm_edge.turn_tail_spread_ms
    assert bursty_streaming.turn_p99_to_p50_ratio >= 1.0
    assert calm_edge.jitter_stability_grade in {"rock_solid", "stable"}


def test_extension_validation_rejects_adversarial_inputs() -> None:
    with pytest.raises(ValueError):
        StreamingOverlapConfig(name="", sentence_token_counts=(8,))
    with pytest.raises(ValueError):
        StreamingOverlapConfig(name="bad_rate", speculative_invalidation_rate=1.5)
    with pytest.raises(ValueError):
        StreamingOverlapConfig(name="empty_chunks", sentence_token_counts=())
    with pytest.raises(ValueError):
        simulate_streaming_overlap(StreamingOverlapConfig(name="ok"), samples=10)
    with pytest.raises(ValueError):
        analyze_turn_and_barge_in_jitter(
            get_preset("edge_low_latency"), burst_probability=-0.1
        )
    with pytest.raises(ValueError):
        analyze_turn_and_barge_in_jitter(
            get_preset("edge_low_latency"), burst_multiplier=0.5
        )
    with pytest.raises(ValueError):
        run_benchmark(iterations=10)


def test_cli_bench_stream_sim_and_jitter(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--bench", "--bench-iterations", "300", "--seed", "42"])
    assert code == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "voice-turn-latency"
    assert receipt["within_budget_200ms"] is True
    assert receipt["elapsed_ms"] <= 200.0
    assert receipt["total_simulated_turns"] > 0
    assert "streaming_overlap" in receipt["workloads"]
    assert "jitter_analysis" in receipt["workloads"]

    code = main(["--samples", "200", "stream-sim", "--lead-ms", "120"])
    assert code == 0
    stream_payload = json.loads(capsys.readouterr().out)
    assert stream_payload["samples"] == 200
    assert len(stream_payload["sample_trace"]) == 3

    code = main(["--samples", "200", "jitter", "--preset", "edge_low_latency"])
    assert code == 0
    jitter_payload = json.loads(capsys.readouterr().out)
    assert jitter_payload["name"] == "edge_low_latency"
    assert "turn_jitter_p95_ms" in jitter_payload
    assert "barge_in_jitter_p95_ms" in jitter_payload

