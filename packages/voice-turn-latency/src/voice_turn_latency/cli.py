"""Command-line interface for voice-turn-latency."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .core import (
    BargeInConfig,
    LatencyDistribution,
    PipelineConfig,
    analyze_barge_in,
    analyze_pipeline,
    compare_pipelines,
    get_preset,
    list_presets,
)
from .extensions import (
    StreamingOverlapConfig,
    analyze_turn_and_barge_in_jitter,
    run_benchmark,
    simulate_streaming_overlap,
)


def _parse_dist(raw: str) -> LatencyDistribution:
    """Parse 'p50,p95' string into a LatencyDistribution."""
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 2:
        raise argparse.ArgumentTypeError(
            f"Expected 'p50,p95' milliseconds, got '{raw}'."
        )
    try:
        p50 = float(parts[0])
        p95 = float(parts[1])
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Latency bounds must be numeric, got '{raw}'."
        ) from exc
    try:
        return LatencyDistribution(p50_ms=p50, p95_ms=p95)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voice-turn-latency",
        description=(
            "Real-time speech pipeline budgeter for VAD, ASR, LLM TTFT, TTS, "
            "and barge-in interruption timing."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Compare all built-in speech pipeline presets and output JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale/stress benchmark (<= 200ms) and emit JSON receipts.",
    )
    parser.add_argument(
        "--bench-iterations",
        type=int,
        default=400,
        help="Iterations per workload when running --bench (default: 400).",
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=2000,
        help="Monte Carlo sample count (default: 2000).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic RNG seed (default: 42).",
    )

    subparsers = parser.add_subparsers(dest="command")

    analyze_p = subparsers.add_parser(
        "analyze",
        help="Analyze a single preset or customized speech pipeline.",
    )
    analyze_p.add_argument(
        "--preset",
        choices=list_presets(),
        default="cascade_streaming",
        help="Base preset profile to evaluate (default: cascade_streaming).",
    )
    analyze_p.add_argument(
        "--target-ms",
        type=float,
        default=None,
        help="Override target turn latency SLA in milliseconds.",
    )
    analyze_p.add_argument(
        "--vad",
        type=_parse_dist,
        default=None,
        help="Override VAD endpointing p50,p95 in ms (e.g. '180,300').",
    )
    analyze_p.add_argument(
        "--llm-ttft",
        type=_parse_dist,
        default=None,
        help="Override LLM TTFT p50,p95 in ms (e.g. '150,350').",
    )
    analyze_p.add_argument(
        "--tts-ttfb",
        type=_parse_dist,
        default=None,
        help="Override streaming TTS TTFB p50,p95 in ms (e.g. '90,180').",
    )
    analyze_p.add_argument(
        "--speculative-overlap",
        type=float,
        default=None,
        help="Override speculative prefill overlap fraction (0.0 to 0.8).",
    )

    compare_p = subparsers.add_parser(
        "compare",
        help="Compare two or more built-in presets side by side.",
    )
    compare_p.add_argument(
        "presets",
        nargs="*",
        choices=list_presets(),
        default=list_presets(),
        help="Preset names to compare (defaults to all presets).",
    )

    barge_p = subparsers.add_parser(
        "barge-in",
        help="Evaluate barge-in interruption cut-off timing.",
    )
    barge_p.add_argument(
        "--vad-onset",
        type=_parse_dist,
        default=LatencyDistribution(60.0, 110.0),
        help="VAD onset detection p50,p95 in ms (default: '60,110').",
    )
    barge_p.add_argument(
        "--buffer-flush",
        type=_parse_dist,
        default=LatencyDistribution(25.0, 50.0),
        help="Audio playback buffer flush p50,p95 in ms (default: '25,50').",
    )
    barge_p.add_argument(
        "--target-cutoff-ms",
        type=float,
        default=250.0,
        help="Target barge-in cut-off SLA in ms (default: 250).",
    )

    stream_p = subparsers.add_parser(
        "stream-sim",
        help="Simulate chunk-overlapped partial ASR -> speculative LLM -> sentence TTS.",
    )
    stream_p.add_argument(
        "--no-speculative",
        action="store_true",
        help="Disable speculative LLM prefill on partial ASR.",
    )
    stream_p.add_argument(
        "--invalidation-rate",
        type=float,
        default=0.12,
        help="Speculative transcript invalidation/rollback probability (default: 0.12).",
    )
    stream_p.add_argument(
        "--lead-ms",
        type=float,
        default=110.0,
        help="Partial ASR speculative trigger lead in ms (default: 110).",
    )

    jitter_p = subparsers.add_parser(
        "jitter",
        help="Analyze p95 turn-taking and barge-in cutoff jitter across consecutive turns.",
    )
    jitter_p.add_argument(
        "--preset",
        choices=list_presets(),
        default="cascade_streaming",
        help="Preset profile to analyze for jitter (default: cascade_streaming).",
    )
    jitter_p.add_argument(
        "--burst-prob",
        type=float,
        default=0.05,
        help="Transient network/inference burst probability (default: 0.05).",
    )
    jitter_p.add_argument(
        "--burst-mult",
        type=float,
        default=1.6,
        help="Transient burst latency multiplier (default: 1.6).",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_benchmark(iterations=args.bench_iterations, seed=args.seed)
        print(json.dumps(receipt, indent=2))
        return 0

    if args.demo or args.command is None:
        configs = [get_preset(name) for name in list_presets()]
        report = compare_pipelines(configs, samples=args.samples, seed=args.seed)
        print(json.dumps(report.to_dict(), indent=2))
        return 0

    if args.command == "analyze":
        base = get_preset(args.preset)
        cfg = PipelineConfig(
            name=base.name,
            audio_frame_ms=base.audio_frame_ms,
            uplink_network_ms=base.uplink_network_ms,
            downlink_network_ms=base.downlink_network_ms,
            jitter_buffer_ms=base.jitter_buffer_ms,
            vad_endpoint_ms=args.vad or base.vad_endpoint_ms,
            asr_streaming=base.asr_streaming,
            asr_finalization_ms=base.asr_finalization_ms,
            asr_batch_decode_ms=base.asr_batch_decode_ms,
            llm_ttft_ms=args.llm_ttft or base.llm_ttft_ms,
            llm_tokens_per_sec=base.llm_tokens_per_sec,
            llm_tts_chunk_tokens=base.llm_tts_chunk_tokens,
            llm_full_response_tokens=base.llm_full_response_tokens,
            llm_streaming=base.llm_streaming,
            speculative_prefill_overlap=(
                args.speculative_overlap
                if args.speculative_overlap is not None
                else base.speculative_prefill_overlap
            ),
            tts_streaming=base.tts_streaming,
            tts_ttfb_ms=args.tts_ttfb or base.tts_ttfb_ms,
            tts_full_synth_ms=base.tts_full_synth_ms,
            target_turn_ms=(
                args.target_ms if args.target_ms is not None else base.target_turn_ms
            ),
            barge_in=base.barge_in,
        )
        report = analyze_pipeline(cfg, samples=args.samples, seed=args.seed)
        print(json.dumps(report.to_dict(), indent=2))
        return 0

    if args.command == "compare":
        names = args.presets if args.presets else list_presets()
        configs = [get_preset(name) for name in names]
        report = compare_pipelines(configs, samples=args.samples, seed=args.seed)
        print(json.dumps(report.to_dict(), indent=2))
        return 0

    if args.command == "barge-in":
        barge_cfg = BargeInConfig(
            vad_onset_ms=args.vad_onset,
            audio_buffer_flush_ms=args.buffer_flush,
            target_cutoff_ms=args.target_cutoff_ms,
        )
        budget = analyze_barge_in(barge_cfg, samples=args.samples, seed=args.seed)
        print(json.dumps(budget.to_dict(), indent=2))
        return 0

    if args.command == "stream-sim":
        stream_cfg = StreamingOverlapConfig(
            name="cli_streaming_overlap",
            speculative_llm_enabled=not args.no_speculative,
            speculative_invalidation_rate=args.invalidation_rate,
            speculative_trigger_lead_ms=args.lead_ms,
        )
        report = simulate_streaming_overlap(
            stream_cfg, samples=args.samples, seed=args.seed
        )
        print(json.dumps(report.to_dict(), indent=2))
        return 0

    if args.command == "jitter":
        preset_cfg = get_preset(args.preset)
        jitter_report = analyze_turn_and_barge_in_jitter(
            preset_cfg,
            samples=args.samples,
            seed=args.seed,
            burst_probability=args.burst_prob,
            burst_multiplier=args.burst_mult,
        )
        print(json.dumps(jitter_report.to_dict(), indent=2))
        return 0

    parser.error(f"Unsupported command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
