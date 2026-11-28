"""Streaming chunk-overlap simulator, jitter analyzer, and deterministic benchmark.

Extends core voice latency budgeting with:
1. Event-driven chunk-overlap simulation (partial ASR -> speculative LLM ->
   sentence-buffered TTS) including speculative invalidation/rollback and
   inter-sentence audio underrun gap tracking.
2. Turn-taking and barge-in cutoff jitter analysis (IPDV consecutive deltas,
   tail spread, burst stress, and consecutive SLA breach streaks).
3. Fast deterministic benchmark suite for CLI `--bench` receipts.
"""

from __future__ import annotations

import random
import time
from dataclasses import asdict, dataclass
from typing import Any

from .core import (
    BargeInConfig,
    LatencyDistribution,
    PipelineConfig,
    _percentile,
    compare_pipelines,
    get_preset,
    list_presets,
)


@dataclass(frozen=True)
class StreamingOverlapConfig:
    """Configuration for chunked streaming overlap (partial ASR -> LLM -> TTS)."""

    name: str
    uplink_network_ms: LatencyDistribution = LatencyDistribution(25.0, 60.0)
    downlink_network_ms: LatencyDistribution = LatencyDistribution(25.0, 60.0)
    jitter_buffer_ms: float = 20.0
    vad_endpoint_ms: LatencyDistribution = LatencyDistribution(180.0, 300.0)
    asr_partial_interval_ms: float = 60.0
    asr_finalization_ms: LatencyDistribution = LatencyDistribution(80.0, 160.0)

    # Speculative LLM execution triggered on a stabilized partial ASR hypothesis
    speculative_llm_enabled: bool = True
    speculative_trigger_lead_ms: float = 110.0
    speculative_invalidation_rate: float = 0.12
    speculative_rollback_overhead_ms: float = 25.0

    # LLM streaming and sentence-buffered TTS synthesis
    llm_ttft_ms: LatencyDistribution = LatencyDistribution(160.0, 360.0)
    llm_tokens_per_sec: float = 75.0
    sentence_token_counts: tuple[int, ...] = (8, 14, 12)
    tts_ttfb_ms: LatencyDistribution = LatencyDistribution(95.0, 185.0)
    tts_realtime_factor: float = 0.25
    ms_per_spoken_token: float = 175.0
    target_turn_ms: float = 750.0

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("StreamingOverlapConfig name must be non-empty.")
        if self.jitter_buffer_ms < 0:
            raise ValueError("jitter_buffer_ms must be >= 0.")
        if self.asr_partial_interval_ms <= 0:
            raise ValueError("asr_partial_interval_ms must be positive.")
        if self.speculative_trigger_lead_ms < 0:
            raise ValueError("speculative_trigger_lead_ms must be >= 0.")
        if not (0.0 <= self.speculative_invalidation_rate <= 1.0):
            raise ValueError(
                "speculative_invalidation_rate must be between 0.0 and 1.0."
            )
        if self.speculative_rollback_overhead_ms < 0:
            raise ValueError("speculative_rollback_overhead_ms must be >= 0.")
        if self.llm_tokens_per_sec <= 0:
            raise ValueError("llm_tokens_per_sec must be positive.")
        if not self.sentence_token_counts or any(
            t < 1 for t in self.sentence_token_counts
        ):
            raise ValueError(
                "sentence_token_counts must be non-empty with positive token counts."
            )
        if self.tts_realtime_factor <= 0:
            raise ValueError("tts_realtime_factor must be positive.")
        if self.ms_per_spoken_token <= 0:
            raise ValueError("ms_per_spoken_token must be positive.")
        if self.target_turn_ms <= 0:
            raise ValueError("target_turn_ms must be positive.")


@dataclass(frozen=True)
class ChunkTrace:
    """Timeline trace for a single sentence chunk in a streaming voice turn."""

    chunk_index: int
    tokens: int
    llm_ready_ms: float
    tts_start_ms: float
    tts_first_byte_ms: float
    playback_start_ms: float
    playback_end_ms: float
    underrun_gap_ms: float


@dataclass(frozen=True)
class StreamingOverlapReport:
    """Aggregated results from the chunk-overlap streaming simulator."""

    name: str
    samples: int
    seed: int
    target_turn_ms: float
    p50_ms: float
    p90_ms: float
    p95_ms: float
    p99_ms: float
    mean_ms: float
    serial_baseline_p95_ms: float
    overlap_savings_p95_ms: float
    sla_pass_rate_pct: float
    meets_p95_target: bool
    speculative_rollback_rate_pct: float
    mid_turn_underrun_rate_pct: float
    underrun_gap_p95_ms: float
    sample_trace: list[ChunkTrace]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class JitterAnalysisReport:
    """Turn-taking and barge-in cutoff jitter & burst stability analysis."""

    name: str
    samples: int
    seed: int
    burst_probability: float
    burst_multiplier: float

    turn_p50_ms: float
    turn_p95_ms: float
    turn_p99_ms: float
    turn_tail_spread_ms: float
    turn_p99_to_p50_ratio: float
    turn_jitter_p50_ms: float
    turn_jitter_p95_ms: float
    turn_jitter_mean_ms: float
    turn_sla_breach_streak_max: int

    barge_in_p50_ms: float
    barge_in_p95_ms: float
    barge_in_p99_ms: float
    barge_in_tail_spread_ms: float
    barge_in_jitter_p50_ms: float
    barge_in_jitter_p95_ms: float
    barge_in_jitter_mean_ms: float
    barge_in_sla_breach_streak_max: int

    jitter_stability_grade: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def simulate_streaming_overlap(
    config: StreamingOverlapConfig,
    *,
    samples: int = 1000,
    seed: int = 42,
) -> StreamingOverlapReport:
    """Simulate chunk-overlapped partial ASR -> speculative LLM -> sentence TTS.

    Time t=0 corresponds to user end-of-speech (EoS). Partial ASR hypotheses
    emit every `asr_partial_interval_ms`; when speculative LLM is enabled,
    decoding starts on a stabilized partial transcript up to
    `speculative_trigger_lead_ms` before final ASR commit. If the final ASR
    transcript diverges (probability `speculative_invalidation_rate`), the
    speculative stream is rolled back and restarted after final ASR commit.
    """
    if samples < 50:
        raise ValueError("samples must be at least 50 for streaming overlap simulation.")

    rng = random.Random(seed)
    ms_per_token = 1000.0 / config.llm_tokens_per_sec

    eos_to_fab: list[float] = []
    serial_totals: list[float] = []
    max_underrun_gaps: list[float] = []
    rollback_count = 0
    underrun_turn_count = 0
    sample_trace: list[ChunkTrace] = []

    for idx in range(samples):
        uplink = config.uplink_network_ms.sample(rng)
        downlink = config.downlink_network_ms.sample(rng)
        vad = config.vad_endpoint_ms.sample(rng)
        asr_final = config.asr_finalization_ms.sample(rng)
        ttft = config.llm_ttft_ms.sample(rng)
        tts_ttfb = config.tts_ttfb_ms.sample(rng)

        t_asr_final = uplink + vad + asr_final

        # Strict serial baseline (no speculative LLM, full response before TTS)
        total_tokens = sum(config.sentence_token_counts)
        serial_llm_ms = ttft + max(0, total_tokens - 1) * ms_per_token
        serial_fab = t_asr_final + serial_llm_ms + tts_ttfb + downlink + config.jitter_buffer_ms
        serial_totals.append(serial_fab)

        # Event-driven overlapped timeline
        rolled_back = False
        if config.speculative_llm_enabled:
            # Quantize partial emission arrival to the ASR partial cadence
            raw_trigger = max(uplink, t_asr_final - config.speculative_trigger_lead_ms)
            partial_slot = (
                int(raw_trigger // config.asr_partial_interval_ms)
                * config.asr_partial_interval_ms
            )
            t_spec_start = max(uplink, partial_slot)
            if rng.random() < config.speculative_invalidation_rate:
                rolled_back = True
                rollback_count += 1
                # Discard speculative work and restart after final ASR commit
                t_llm_start = t_asr_final + config.speculative_rollback_overhead_ms
                effective_ttft = config.llm_ttft_ms.sample(rng)
            else:
                t_llm_start = t_spec_start
                effective_ttft = ttft
        else:
            t_llm_start = t_asr_final
            effective_ttft = ttft

        t_llm_cursor = t_llm_start + effective_ttft
        t_tts_engine_free = 0.0
        t_play_cursor = 0.0
        turn_max_gap = 0.0
        first_audio_ms = 0.0
        trace: list[ChunkTrace] = []

        for chunk_idx, tok_count in enumerate(config.sentence_token_counts):
            if chunk_idx == 0:
                chunk_gen_ms = max(0, tok_count - 1) * ms_per_token
            else:
                chunk_gen_ms = tok_count * ms_per_token
            t_llm_ready = t_llm_cursor + chunk_gen_ms
            t_llm_cursor = t_llm_ready

            # TTS cannot emit audio to the listener before final ASR confirms turn
            # (prevents speaking over the user on a false early partial) unless
            # the chunk is already ready after t_asr_final.
            tts_gate = max(t_llm_ready, t_asr_final) if chunk_idx == 0 else t_llm_ready
            t_tts_start = max(tts_gate, t_tts_engine_free)

            chunk_ttfb = tts_ttfb if chunk_idx == 0 else config.tts_ttfb_ms.sample(rng)
            spoken_duration_ms = tok_count * config.ms_per_spoken_token
            synth_duration_ms = max(chunk_ttfb, spoken_duration_ms * config.tts_realtime_factor)
            t_tts_first_byte = t_tts_start + chunk_ttfb
            t_tts_engine_free = t_tts_start + synth_duration_ms

            t_client_arrival = t_tts_first_byte + downlink + (
                config.jitter_buffer_ms if chunk_idx == 0 else 0.0
            )
            if chunk_idx == 0:
                first_audio_ms = t_client_arrival
                t_play_start = t_client_arrival
                gap_ms = 0.0
            else:
                gap_ms = max(0.0, t_client_arrival - t_play_cursor)
                t_play_start = max(t_client_arrival, t_play_cursor)
                if gap_ms > turn_max_gap:
                    turn_max_gap = gap_ms

            t_play_end = t_play_start + spoken_duration_ms
            t_play_cursor = t_play_end

            if idx == 0:
                trace.append(
                    ChunkTrace(
                        chunk_index=chunk_idx,
                        tokens=tok_count,
                        llm_ready_ms=round(t_llm_ready, 2),
                        tts_start_ms=round(t_tts_start, 2),
                        tts_first_byte_ms=round(t_tts_first_byte, 2),
                        playback_start_ms=round(t_play_start, 2),
                        playback_end_ms=round(t_play_end, 2),
                        underrun_gap_ms=round(gap_ms, 2),
                    )
                )

        if idx == 0:
            sample_trace = trace

        eos_to_fab.append(first_audio_ms)
        max_underrun_gaps.append(turn_max_gap)
        if turn_max_gap > 0.0:
            underrun_turn_count += 1

    sorted_fab = sorted(eos_to_fab)
    sorted_serial = sorted(serial_totals)
    sorted_gaps = sorted(max_underrun_gaps)

    p50 = _percentile(sorted_fab, 50.0)
    p90 = _percentile(sorted_fab, 90.0)
    p95 = _percentile(sorted_fab, 95.0)
    p99 = _percentile(sorted_fab, 99.0)
    mean_ms = sum(eos_to_fab) / samples
    serial_p95 = _percentile(sorted_serial, 95.0)
    savings_p95 = serial_p95 - p95
    pass_rate = sum(1 for v in eos_to_fab if v <= config.target_turn_ms) / samples * 100.0

    return StreamingOverlapReport(
        name=config.name,
        samples=samples,
        seed=seed,
        target_turn_ms=config.target_turn_ms,
        p50_ms=round(p50, 2),
        p90_ms=round(p90, 2),
        p95_ms=round(p95, 2),
        p99_ms=round(p99, 2),
        mean_ms=round(mean_ms, 2),
        serial_baseline_p95_ms=round(serial_p95, 2),
        overlap_savings_p95_ms=round(savings_p95, 2),
        sla_pass_rate_pct=round(pass_rate, 2),
        meets_p95_target=p95 <= config.target_turn_ms,
        speculative_rollback_rate_pct=round(rollback_count / samples * 100.0, 2),
        mid_turn_underrun_rate_pct=round(underrun_turn_count / samples * 100.0, 2),
        underrun_gap_p95_ms=round(_percentile(sorted_gaps, 95.0), 2),
        sample_trace=sample_trace,
    )


def _max_breach_streak(values: list[float], threshold: float) -> int:
    max_streak = 0
    current = 0
    for val in values:
        if val > threshold:
            current += 1
            if current > max_streak:
                max_streak = current
        else:
            current = 0
    return max_streak


def _grade_jitter_stability(turn_jitter_p95: float, barge_jitter_p95: float) -> str:
    if turn_jitter_p95 <= 180.0 and barge_jitter_p95 <= 60.0:
        return "rock_solid"
    if turn_jitter_p95 <= 320.0 and barge_jitter_p95 <= 100.0:
        return "stable"
    if turn_jitter_p95 <= 550.0 and barge_jitter_p95 <= 160.0:
        return "jittery"
    return "unstable"


def analyze_turn_and_barge_in_jitter(
    config: PipelineConfig,
    *,
    samples: int = 1000,
    seed: int = 42,
    burst_probability: float = 0.05,
    burst_multiplier: float = 1.6,
) -> JitterAnalysisReport:
    """Analyze p95 turn-taking and barge-in cutoff jitter across consecutive turns.

    Computes inter-turn delay variation (|L_t - L_{t-1}|), tail spread
    (p95 - p50), p99/p50 tail ratio, and longest consecutive SLA breach streaks
    under optional transient network/inference jitter bursts.
    """
    if samples < 50:
        raise ValueError("samples must be at least 50 for jitter analysis.")
    if not (0.0 <= burst_probability <= 1.0):
        raise ValueError("burst_probability must be between 0.0 and 1.0.")
    if burst_multiplier < 1.0:
        raise ValueError("burst_multiplier must be >= 1.0.")

    rng = random.Random(seed)
    ms_per_token = 1000.0 / config.llm_tokens_per_sec
    clause_tokens = (
        config.llm_tts_chunk_tokens
        if config.llm_streaming
        else config.llm_full_response_tokens
    )
    clause_stream_ms = max(0, clause_tokens - 1) * ms_per_token

    turn_series: list[float] = []
    barge_series: list[float] = []
    barge_cfg: BargeInConfig = config.barge_in

    for _ in range(samples):
        burst = burst_multiplier if (burst_probability > 0.0 and rng.random() < burst_probability) else 1.0

        transport = (
            config.audio_frame_ms
            + config.uplink_network_ms.sample(rng) * burst
            + config.downlink_network_ms.sample(rng) * burst
            + config.jitter_buffer_ms
        )
        vad = config.vad_endpoint_ms.sample(rng)
        asr = (
            config.asr_finalization_ms.sample(rng)
            if config.asr_streaming
            else config.asr_batch_decode_ms.sample(rng)
        ) * burst
        raw_ttft = config.llm_ttft_ms.sample(rng) * burst
        effective_ttft = raw_ttft * (1.0 - config.speculative_prefill_overlap)
        tts = (
            config.tts_ttfb_ms.sample(rng)
            if config.tts_streaming
            else config.tts_full_synth_ms.sample(rng)
        )
        turn_series.append(transport + vad + asr + effective_ttft + clause_stream_ms + tts)

        b_vad = barge_cfg.vad_onset_ms.sample(rng)
        b_aec = barge_cfg.aec_stabilize_ms.sample(rng)
        b_rtt = barge_cfg.control_rtt_ms.sample(rng) * burst
        b_cancel = barge_cfg.generation_cancel_ms.sample(rng) * burst
        b_flush = barge_cfg.audio_buffer_flush_ms.sample(rng)
        stop_tail = max(b_flush, b_rtt * 0.5 + b_cancel)
        barge_series.append(b_vad + b_aec + stop_tail)

    turn_deltas = [abs(turn_series[i] - turn_series[i - 1]) for i in range(1, samples)]
    barge_deltas = [abs(barge_series[i] - barge_series[i - 1]) for i in range(1, samples)]

    s_turn = sorted(turn_series)
    s_barge = sorted(barge_series)
    s_turn_j = sorted(turn_deltas)
    s_barge_j = sorted(barge_deltas)

    turn_p50 = _percentile(s_turn, 50.0)
    turn_p95 = _percentile(s_turn, 95.0)
    turn_p99 = _percentile(s_turn, 99.0)
    turn_j_p50 = _percentile(s_turn_j, 50.0)
    turn_j_p95 = _percentile(s_turn_j, 95.0)
    turn_j_mean = sum(turn_deltas) / len(turn_deltas)

    barge_p50 = _percentile(s_barge, 50.0)
    barge_p95 = _percentile(s_barge, 95.0)
    barge_p99 = _percentile(s_barge, 99.0)
    barge_j_p50 = _percentile(s_barge_j, 50.0)
    barge_j_p95 = _percentile(s_barge_j, 95.0)
    barge_j_mean = sum(barge_deltas) / len(barge_deltas)

    p99_ratio = (turn_p99 / turn_p50) if turn_p50 > 0 else 1.0
    grade = _grade_jitter_stability(turn_j_p95, barge_j_p95)

    return JitterAnalysisReport(
        name=config.name,
        samples=samples,
        seed=seed,
        burst_probability=burst_probability,
        burst_multiplier=burst_multiplier,
        turn_p50_ms=round(turn_p50, 2),
        turn_p95_ms=round(turn_p95, 2),
        turn_p99_ms=round(turn_p99, 2),
        turn_tail_spread_ms=round(turn_p95 - turn_p50, 2),
        turn_p99_to_p50_ratio=round(p99_ratio, 3),
        turn_jitter_p50_ms=round(turn_j_p50, 2),
        turn_jitter_p95_ms=round(turn_j_p95, 2),
        turn_jitter_mean_ms=round(turn_j_mean, 2),
        turn_sla_breach_streak_max=_max_breach_streak(turn_series, config.target_turn_ms),
        barge_in_p50_ms=round(barge_p50, 2),
        barge_in_p95_ms=round(barge_p95, 2),
        barge_in_p99_ms=round(barge_p99, 2),
        barge_in_tail_spread_ms=round(barge_p95 - barge_p50, 2),
        barge_in_jitter_p50_ms=round(barge_j_p50, 2),
        barge_in_jitter_p95_ms=round(barge_j_p95, 2),
        barge_in_jitter_mean_ms=round(barge_j_mean, 2),
        barge_in_sla_breach_streak_max=_max_breach_streak(
            barge_series, barge_cfg.target_cutoff_ms
        ),
        jitter_stability_grade=grade,
    )


def run_benchmark(
    *,
    iterations: int = 400,
    seed: int = 42,
) -> dict[str, Any]:
    """Run a fast deterministic scale/stress benchmark (<= 200ms) and return JSON receipts."""
    if iterations < 100:
        raise ValueError("iterations must be at least 100.")

    t0 = time.perf_counter()

    presets = [get_preset(name) for name in list_presets()]
    comparison = compare_pipelines(presets, samples=iterations, seed=seed)

    spec_cfg = StreamingOverlapConfig(
        name="streaming_speculative",
        speculative_llm_enabled=True,
        speculative_trigger_lead_ms=130.0,
        speculative_invalidation_rate=0.10,
    )
    serial_cfg = StreamingOverlapConfig(
        name="streaming_non_speculative",
        speculative_llm_enabled=False,
    )
    spec_report = simulate_streaming_overlap(spec_cfg, samples=iterations, seed=seed)
    non_spec_report = simulate_streaming_overlap(serial_cfg, samples=iterations, seed=seed)

    jitter_streaming = analyze_turn_and_barge_in_jitter(
        get_preset("cascade_streaming"), samples=iterations, seed=seed
    )
    jitter_edge = analyze_turn_and_barge_in_jitter(
        get_preset("edge_low_latency"), samples=iterations, seed=seed
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    # 3 presets * 2 (turn + barge-in) + 2 overlap sims + 2 jitter sims (turn + barge-in)
    total_turns = iterations * (len(presets) + 2 + 2)
    throughput = total_turns / (elapsed_ms / 1000.0) if elapsed_ms > 0 else 0.0

    return {
        "benchmark": "voice-turn-latency",
        "seed": seed,
        "iterations_per_workload": iterations,
        "total_simulated_turns": total_turns,
        "elapsed_ms": round(elapsed_ms, 2),
        "throughput_turns_per_sec": round(throughput, 1),
        "within_budget_200ms": elapsed_ms <= 200.0,
        "workloads": {
            "preset_comparison": {
                "winner_p95": comparison.winner_p95,
                "presets_evaluated": len(comparison.reports),
            },
            "streaming_overlap": {
                "speculative_p95_ms": spec_report.p95_ms,
                "non_speculative_p95_ms": non_spec_report.p95_ms,
                "overlap_savings_p95_ms": spec_report.overlap_savings_p95_ms,
                "speculative_rollback_rate_pct": spec_report.speculative_rollback_rate_pct,
                "mid_turn_underrun_rate_pct": spec_report.mid_turn_underrun_rate_pct,
            },
            "jitter_analysis": {
                "cascade_streaming_turn_jitter_p95_ms": jitter_streaming.turn_jitter_p95_ms,
                "cascade_streaming_barge_jitter_p95_ms": jitter_streaming.barge_in_jitter_p95_ms,
                "edge_turn_jitter_p95_ms": jitter_edge.turn_jitter_p95_ms,
                "edge_barge_jitter_p95_ms": jitter_edge.barge_in_jitter_p95_ms,
                "edge_stability_grade": jitter_edge.jitter_stability_grade,
            },
        },
    }
