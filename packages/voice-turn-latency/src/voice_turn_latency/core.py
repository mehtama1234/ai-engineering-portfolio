"""Core latency modeling for real-time voice AI pipelines.

Models end-of-speech to first-audio-byte (EoS-to-FAB) turn latency and barge-in
interruption cut-off timing across VAD, ASR, LLM TTFT, TTS, and transport stages.
Uses deterministic seeded lognormal sampling from Python's standard library so
tail-latency (p90/p95/p99) composition reflects skewed real-world inference
distributions rather than naive Gaussian sums.
"""

from __future__ import annotations

import math
import random
from dataclasses import asdict, dataclass
from typing import Any

# Standard normal z-score for the 95th percentile (~1.6448536269514722).
_Z_95 = 1.6448536269514722


@dataclass(frozen=True)
class LatencyDistribution:
    """Right-skewed latency distribution parameterized by median (p50) and p95.

    A shifted-zero lognormal model is used when p95 > p50 > 0; degenerate
    (constant) stages where p50 == p95 are supported as deterministic values.
    """

    p50_ms: float
    p95_ms: float

    def __post_init__(self) -> None:
        if self.p50_ms < 0 or self.p95_ms < 0:
            raise ValueError("Latency values must be non-negative.")
        if self.p95_ms < self.p50_ms:
            raise ValueError(
                f"p95_ms ({self.p95_ms}) must be >= p50_ms ({self.p50_ms})."
            )

    def _lognormal_params(self) -> tuple[float, float]:
        if self.p50_ms == 0.0 or self.p95_ms == self.p50_ms:
            return (0.0, 0.0)
        mu = math.log(self.p50_ms)
        sigma = math.log(self.p95_ms / self.p50_ms) / _Z_95
        return (mu, sigma)

    def sample(self, rng: random.Random) -> float:
        """Draw a single sample in milliseconds."""
        if self.p50_ms == 0.0:
            if self.p95_ms == 0.0:
                return 0.0
            # Exponential fallback when median is 0 but tail is positive.
            rate = -math.log(0.05) / self.p95_ms
            return rng.expovariate(rate)
        if self.p95_ms == self.p50_ms:
            return self.p50_ms
        mu, sigma = self._lognormal_params()
        return math.exp(rng.gauss(mu, sigma))

    def mean_ms(self) -> float:
        """Analytical mean of the distribution."""
        if self.p50_ms == 0.0:
            if self.p95_ms == 0.0:
                return 0.0
            return self.p95_ms / (-math.log(0.05))
        if self.p95_ms == self.p50_ms:
            return self.p50_ms
        mu, sigma = self._lognormal_params()
        return math.exp(mu + 0.5 * sigma * sigma)


@dataclass(frozen=True)
class BargeInConfig:
    """Parameters governing user interruption (barge-in) cut-off latency."""

    vad_onset_ms: LatencyDistribution = LatencyDistribution(60.0, 110.0)
    aec_stabilize_ms: LatencyDistribution = LatencyDistribution(15.0, 30.0)
    control_rtt_ms: LatencyDistribution = LatencyDistribution(35.0, 75.0)
    generation_cancel_ms: LatencyDistribution = LatencyDistribution(20.0, 45.0)
    audio_buffer_flush_ms: LatencyDistribution = LatencyDistribution(25.0, 50.0)
    target_cutoff_ms: float = 250.0

    def __post_init__(self) -> None:
        if self.target_cutoff_ms <= 0:
            raise ValueError("target_cutoff_ms must be positive.")


@dataclass(frozen=True)
class PipelineConfig:
    """Configuration for a real-time speech turn-taking pipeline."""

    name: str
    # Audio capture framing + uplink transport + jitter buffer
    audio_frame_ms: float = 20.0
    uplink_network_ms: LatencyDistribution = LatencyDistribution(30.0, 70.0)
    downlink_network_ms: LatencyDistribution = LatencyDistribution(30.0, 70.0)
    jitter_buffer_ms: float = 20.0

    # VAD endpointing: silence hangover required to declare end-of-turn
    vad_endpoint_ms: LatencyDistribution = LatencyDistribution(220.0, 340.0)

    # ASR finalization latency after VAD endpoint (streaming) or full decode (batch)
    asr_streaming: bool = True
    asr_finalization_ms: LatencyDistribution = LatencyDistribution(90.0, 180.0)
    asr_batch_decode_ms: LatencyDistribution = LatencyDistribution(420.0, 760.0)

    # LLM latency: time to first token + clause buffering before TTS starts
    llm_ttft_ms: LatencyDistribution = LatencyDistribution(180.0, 420.0)
    llm_tokens_per_sec: float = 65.0
    llm_tts_chunk_tokens: int = 8  # tokens buffered for first speakable clause
    llm_full_response_tokens: int = 45
    llm_streaming: bool = True

    # Speculative prefill: fraction of LLM TTFT hidden behind VAD/ASR tail (0.0 - 0.8)
    speculative_prefill_overlap: float = 0.0

    # TTS latency: time to first audio byte (streaming) or full synthesis (batch)
    tts_streaming: bool = True
    tts_ttfb_ms: LatencyDistribution = LatencyDistribution(110.0, 210.0)
    tts_full_synth_ms: LatencyDistribution = LatencyDistribution(480.0, 820.0)

    # Target SLA for end-of-speech to first-audio-byte (ms)
    target_turn_ms: float = 800.0
    barge_in: BargeInConfig = BargeInConfig()

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("Pipeline name must be non-empty.")
        if self.audio_frame_ms < 0 or self.jitter_buffer_ms < 0:
            raise ValueError("audio_frame_ms and jitter_buffer_ms must be >= 0.")
        if self.llm_tokens_per_sec <= 0:
            raise ValueError("llm_tokens_per_sec must be positive.")
        if self.llm_tts_chunk_tokens < 1:
            raise ValueError("llm_tts_chunk_tokens must be >= 1.")
        if self.llm_full_response_tokens < self.llm_tts_chunk_tokens:
            raise ValueError(
                "llm_full_response_tokens must be >= llm_tts_chunk_tokens."
            )
        if not (0.0 <= self.speculative_prefill_overlap <= 0.8):
            raise ValueError(
                "speculative_prefill_overlap must be between 0.0 and 0.8."
            )
        if self.target_turn_ms <= 0:
            raise ValueError("target_turn_ms must be positive.")


@dataclass(frozen=True)
class StageBreakdown:
    """Latency summary and attribution share for one pipeline stage."""

    stage: str
    p50_ms: float
    p95_ms: float
    mean_ms: float
    share_of_mean_pct: float


@dataclass(frozen=True)
class BargeInBudget:
    """Result of barge-in interruption cut-off simulation."""

    p50_ms: float
    p90_ms: float
    p95_ms: float
    p99_ms: float
    mean_ms: float
    target_cutoff_ms: float
    sla_pass_rate_pct: float
    meets_p95_target: bool
    stages: list[StageBreakdown]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PipelineReport:
    """End-to-end turn latency budget analysis and bottleneck attribution."""

    name: str
    samples: int
    seed: int
    target_turn_ms: float
    p50_ms: float
    p90_ms: float
    p95_ms: float
    p99_ms: float
    mean_ms: float
    sla_pass_rate_pct: float
    meets_p95_target: bool
    conversational_grade: str
    bottleneck_stage: str
    stages: list[StageBreakdown]
    barge_in: BargeInBudget
    recommendations: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ComparisonReport:
    """Side-by-side comparison of multiple pipeline configurations."""

    winner_p95: str
    winner_p50: str
    reports: list[PipelineReport]
    delta_summary: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _percentile(sorted_values: list[float], q: float) -> float:
    """Compute linear-interpolated percentile q in [0, 100] from sorted list."""
    n = len(sorted_values)
    if n == 0:
        raise ValueError("Cannot compute percentile of empty sequence.")
    if n == 1:
        return sorted_values[0]
    pos = (q / 100.0) * (n - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_values[lo] + frac * (sorted_values[hi] - sorted_values[lo])


def _grade_turn_latency(p95_ms: float) -> str:
    """Classify perceptual conversational responsiveness from p95 EoS-to-FAB."""
    if p95_ms <= 500.0:
        return "natural"
    if p95_ms <= 850.0:
        return "responsive"
    if p95_ms <= 1300.0:
        return "noticeable_pause"
    return "sluggish"


def _build_stage_breakdowns(
    stage_samples: dict[str, list[float]], total_mean: float
) -> list[StageBreakdown]:
    breakdowns: list[StageBreakdown] = []
    for name, vals in stage_samples.items():
        s_vals = sorted(vals)
        mean_v = sum(vals) / len(vals)
        share = (mean_v / total_mean * 100.0) if total_mean > 0 else 0.0
        breakdowns.append(
            StageBreakdown(
                stage=name,
                p50_ms=round(_percentile(s_vals, 50.0), 2),
                p95_ms=round(_percentile(s_vals, 95.0), 2),
                mean_ms=round(mean_v, 2),
                share_of_mean_pct=round(share, 2),
            )
        )
    return breakdowns


def analyze_barge_in(
    config: BargeInConfig,
    *,
    samples: int = 2000,
    seed: int = 42,
) -> BargeInBudget:
    """Simulate user barge-in interruption cut-off latency."""
    if samples < 100:
        raise ValueError("samples must be at least 100 for stable quantiles.")

    rng = random.Random(seed)
    stage_samples: dict[str, list[float]] = {
        "vad_onset": [],
        "aec_stabilize": [],
        "control_rtt": [],
        "generation_cancel": [],
        "audio_buffer_flush": [],
    }
    totals: list[float] = []

    for _ in range(samples):
        vad = config.vad_onset_ms.sample(rng)
        aec = config.aec_stabilize_ms.sample(rng)
        rtt = config.control_rtt_ms.sample(rng)
        cancel = config.generation_cancel_ms.sample(rng)
        flush = config.audio_buffer_flush_ms.sample(rng)

        # Client-side audio buffer flush overlaps partially with server-side cancel
        # once VAD onset + AEC confirm barge-in locally, while server cancel waits
        # for control_rtt. Effective tail is max(flush, control_rtt/2 + cancel).
        local_detect = vad + aec
        remote_stop = rtt * 0.5 + cancel
        stop_tail = max(flush, remote_stop)
        # Attribute the non-overlapped share cleanly for reporting
        effective_cancel = max(0.0, stop_tail - flush)

        total = local_detect + flush + effective_cancel
        stage_samples["vad_onset"].append(vad)
        stage_samples["aec_stabilize"].append(aec)
        stage_samples["control_rtt"].append(rtt * 0.5)
        stage_samples["generation_cancel"].append(effective_cancel)
        stage_samples["audio_buffer_flush"].append(flush)
        totals.append(total)

    sorted_totals = sorted(totals)
    mean_ms = sum(totals) / samples
    p50 = _percentile(sorted_totals, 50.0)
    p90 = _percentile(sorted_totals, 90.0)
    p95 = _percentile(sorted_totals, 95.0)
    p99 = _percentile(sorted_totals, 99.0)
    pass_count = sum(1 for t in totals if t <= config.target_cutoff_ms)
    pass_rate = pass_count / samples * 100.0

    # Compute breakdowns using actual additive total mean for exact 100% attribution
    additive_stages = {
        "vad_onset": stage_samples["vad_onset"],
        "aec_stabilize": stage_samples["aec_stabilize"],
        "audio_buffer_flush": stage_samples["audio_buffer_flush"],
        "remote_cancel_tail": stage_samples["generation_cancel"],
    }
    breakdowns = _build_stage_breakdowns(additive_stages, mean_ms)

    return BargeInBudget(
        p50_ms=round(p50, 2),
        p90_ms=round(p90, 2),
        p95_ms=round(p95, 2),
        p99_ms=round(p99, 2),
        mean_ms=round(mean_ms, 2),
        target_cutoff_ms=config.target_cutoff_ms,
        sla_pass_rate_pct=round(pass_rate, 2),
        meets_p95_target=p95 <= config.target_cutoff_ms,
        stages=breakdowns,
    )


def analyze_pipeline(
    config: PipelineConfig,
    *,
    samples: int = 2000,
    seed: int = 42,
) -> PipelineReport:
    """Run deterministic Monte Carlo budget analysis for a voice pipeline."""
    if samples < 100:
        raise ValueError("samples must be at least 100 for stable quantiles.")

    rng = random.Random(seed)
    stage_samples: dict[str, list[float]] = {
        "transport_and_framing": [],
        "vad_endpoint": [],
        "asr_finalize": [],
        "llm_ttft_and_clause": [],
        "tts_first_audio": [],
    }
    totals: list[float] = []

    ms_per_token = 1000.0 / config.llm_tokens_per_sec
    clause_tokens = (
        config.llm_tts_chunk_tokens
        if config.llm_streaming
        else config.llm_full_response_tokens
    )
    # First token arrives at TTFT; remaining (clause_tokens - 1) tokens stream at TPS
    clause_stream_ms = max(0, clause_tokens - 1) * ms_per_token

    for _ in range(samples):
        transport = (
            config.audio_frame_ms
            + config.uplink_network_ms.sample(rng)
            + config.downlink_network_ms.sample(rng)
            + config.jitter_buffer_ms
        )
        vad = config.vad_endpoint_ms.sample(rng)
        asr = (
            config.asr_finalization_ms.sample(rng)
            if config.asr_streaming
            else config.asr_batch_decode_ms.sample(rng)
        )
        raw_ttft = config.llm_ttft_ms.sample(rng)
        effective_ttft = raw_ttft * (1.0 - config.speculative_prefill_overlap)
        llm_stage = effective_ttft + clause_stream_ms

        tts = (
            config.tts_ttfb_ms.sample(rng)
            if config.tts_streaming
            else config.tts_full_synth_ms.sample(rng)
        )

        total = transport + vad + asr + llm_stage + tts
        stage_samples["transport_and_framing"].append(transport)
        stage_samples["vad_endpoint"].append(vad)
        stage_samples["asr_finalize"].append(asr)
        stage_samples["llm_ttft_and_clause"].append(llm_stage)
        stage_samples["tts_first_audio"].append(tts)
        totals.append(total)

    sorted_totals = sorted(totals)
    mean_ms = sum(totals) / samples
    p50 = _percentile(sorted_totals, 50.0)
    p90 = _percentile(sorted_totals, 90.0)
    p95 = _percentile(sorted_totals, 95.0)
    p99 = _percentile(sorted_totals, 99.0)
    pass_count = sum(1 for t in totals if t <= config.target_turn_ms)
    pass_rate = pass_count / samples * 100.0

    breakdowns = _build_stage_breakdowns(stage_samples, mean_ms)
    bottleneck = max(breakdowns, key=lambda b: b.mean_ms).stage
    barge_in = analyze_barge_in(config.barge_in, samples=samples, seed=seed + 1)

    recommendations = _generate_recommendations(config, breakdowns, p95, barge_in)

    return PipelineReport(
        name=config.name,
        samples=samples,
        seed=seed,
        target_turn_ms=config.target_turn_ms,
        p50_ms=round(p50, 2),
        p90_ms=round(p90, 2),
        p95_ms=round(p95, 2),
        p99_ms=round(p99, 2),
        mean_ms=round(mean_ms, 2),
        sla_pass_rate_pct=round(pass_rate, 2),
        meets_p95_target=p95 <= config.target_turn_ms,
        conversational_grade=_grade_turn_latency(p95),
        bottleneck_stage=bottleneck,
        stages=breakdowns,
        barge_in=barge_in,
        recommendations=recommendations,
    )


def _generate_recommendations(
    config: PipelineConfig,
    breakdowns: list[StageBreakdown],
    p95_ms: float,
    barge_in: BargeInBudget,
) -> list[str]:
    recs: list[str] = []
    by_stage = {b.stage: b for b in breakdowns}

    if not config.asr_streaming:
        recs.append("Enable streaming ASR to overlap transcription with user speech.")
    if not config.llm_streaming:
        recs.append(
            "Stream LLM tokens into TTS by clause instead of waiting for full completion."
        )
    if not config.tts_streaming:
        recs.append("Switch TTS to chunked streaming audio output to cut synthesis wait.")
    if by_stage["vad_endpoint"].share_of_mean_pct >= 28.0:
        recs.append(
            "VAD endpointing exceeds 28% of turn latency; consider semantic end-of-turn detection."
        )
    if (
        by_stage["llm_ttft_and_clause"].share_of_mean_pct >= 30.0
        and config.speculative_prefill_overlap < 0.25
    ):
        recs.append(
            "LLM TTFT dominates turn latency; enable speculative prefill on partial ASR transcripts."
        )
    if not barge_in.meets_p95_target:
        recs.append(
            f"Barge-in p95 ({barge_in.p95_ms} ms) exceeds {barge_in.target_cutoff_ms} ms target; "
            "shorten client playback buffer and run local VAD onset detection."
        )
    if p95_ms <= config.target_turn_ms and not recs:
        recs.append("Pipeline meets p95 turn-taking and barge-in targets.")
    return recs


def compare_pipelines(
    configs: list[PipelineConfig],
    *,
    samples: int = 2000,
    seed: int = 42,
) -> ComparisonReport:
    """Compare multiple pipeline configurations under identical simulation settings."""
    if len(configs) < 2:
        raise ValueError("Provide at least two PipelineConfig instances to compare.")

    reports = [analyze_pipeline(cfg, samples=samples, seed=seed) for cfg in configs]
    best_p95 = min(reports, key=lambda r: r.p95_ms)
    best_p50 = min(reports, key=lambda r: r.p50_ms)

    delta_summary: list[dict[str, Any]] = []
    for rep in reports:
        delta_summary.append(
            {
                "name": rep.name,
                "p50_ms": rep.p50_ms,
                "p95_ms": rep.p95_ms,
                "delta_vs_best_p95_ms": round(rep.p95_ms - best_p95.p95_ms, 2),
                "sla_pass_rate_pct": rep.sla_pass_rate_pct,
                "conversational_grade": rep.conversational_grade,
                "bottleneck_stage": rep.bottleneck_stage,
                "barge_in_p95_ms": rep.barge_in.p95_ms,
            }
        )

    return ComparisonReport(
        winner_p95=best_p95.name,
        winner_p50=best_p50.name,
        reports=reports,
        delta_summary=delta_summary,
    )


_PRESETS: dict[str, PipelineConfig] = {
    "cascade_batch": PipelineConfig(
        name="cascade_batch",
        asr_streaming=False,
        llm_streaming=False,
        tts_streaming=False,
        vad_endpoint_ms=LatencyDistribution(320.0, 500.0),
        asr_batch_decode_ms=LatencyDistribution(420.0, 760.0),
        llm_ttft_ms=LatencyDistribution(240.0, 520.0),
        llm_tokens_per_sec=55.0,
        llm_full_response_tokens=45,
        tts_full_synth_ms=LatencyDistribution(480.0, 820.0),
        target_turn_ms=800.0,
    ),
    "cascade_streaming": PipelineConfig(
        name="cascade_streaming",
        asr_streaming=True,
        llm_streaming=True,
        tts_streaming=True,
        vad_endpoint_ms=LatencyDistribution(220.0, 340.0),
        asr_finalization_ms=LatencyDistribution(90.0, 175.0),
        llm_ttft_ms=LatencyDistribution(180.0, 390.0),
        llm_tokens_per_sec=75.0,
        llm_tts_chunk_tokens=7,
        speculative_prefill_overlap=0.2,
        tts_ttfb_ms=LatencyDistribution(105.0, 195.0),
        target_turn_ms=800.0,
    ),
    "edge_low_latency": PipelineConfig(
        name="edge_low_latency",
        audio_frame_ms=10.0,
        uplink_network_ms=LatencyDistribution(15.0, 35.0),
        downlink_network_ms=LatencyDistribution(15.0, 35.0),
        jitter_buffer_ms=10.0,
        asr_streaming=True,
        llm_streaming=True,
        tts_streaming=True,
        vad_endpoint_ms=LatencyDistribution(150.0, 230.0),
        asr_finalization_ms=LatencyDistribution(55.0, 110.0),
        llm_ttft_ms=LatencyDistribution(110.0, 220.0),
        llm_tokens_per_sec=110.0,
        llm_tts_chunk_tokens=5,
        speculative_prefill_overlap=0.35,
        tts_ttfb_ms=LatencyDistribution(65.0, 125.0),
        target_turn_ms=600.0,
        barge_in=BargeInConfig(
            vad_onset_ms=LatencyDistribution(40.0, 75.0),
            aec_stabilize_ms=LatencyDistribution(10.0, 20.0),
            control_rtt_ms=LatencyDistribution(20.0, 45.0),
            generation_cancel_ms=LatencyDistribution(15.0, 30.0),
            audio_buffer_flush_ms=LatencyDistribution(15.0, 30.0),
            target_cutoff_ms=200.0,
        ),
    ),
}


def list_presets() -> list[str]:
    """Return sorted names of built-in speech pipeline presets."""
    return sorted(_PRESETS.keys())


def get_preset(name: str) -> PipelineConfig:
    """Retrieve a built-in speech pipeline preset by name."""
    if name not in _PRESETS:
        available = ", ".join(list_presets())
        raise KeyError(f"Unknown preset '{name}'. Available presets: {available}")
    return _PRESETS[name]
