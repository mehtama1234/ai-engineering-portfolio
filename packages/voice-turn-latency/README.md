# voice-turn-latency

Zero-dependency Python package for budgeting real-time voice AI turn-taking latency and barge-in interruption timing across VAD, ASR, LLM TTFT, TTS, and audio transport.

## Purpose

End-to-end voice latency is governed by right-skewed tail distributions rather than simple stage averages. `voice-turn-latency` models:

- **End-of-Speech to First-Audio-Byte (EoS-to-FAB)** across framing, network RTT, jitter buffer, VAD endpointing, streaming vs. batch ASR, LLM TTFT + clause buffering, speculative prefill overlap, and streaming vs. batch TTS.
- **Barge-in interruption cut-off latency** across VAD onset detection, echo-cancellation stabilization, client playback buffer flush, and remote generation cancellation.
- **Stage bottleneck attribution** and SLA pass-rate estimation using deterministic seeded lognormal Monte Carlo sampling.

## Install

```bash
pip install -e packages/voice-turn-latency
```

## CLI Usage

Compare built-in presets (`cascade_batch`, `cascade_streaming`, `edge_low_latency`):

```bash
voice-turn-latency --demo
```

Analyze a customized streaming configuration:

```bash
voice-turn-latency analyze \
  --preset cascade_streaming \
  --vad 160,260 \
  --llm-ttft 140,300 \
  --speculative-overlap 0.35
```

Evaluate barge-in cut-off timing:

```bash
voice-turn-latency barge-in --vad-onset 45,85 --buffer-flush 20,40 --target-cutoff-ms 200
```

## Example Output

```json
{
  "name": "cascade_streaming",
  "samples": 2000,
  "seed": 42,
  "target_turn_ms": 800.0,
  "p50_ms": 774.12,
  "p90_ms": 938.42,
  "p95_ms": 996.83,
  "p99_ms": 1143.73,
  "mean_ms": 785.07,
  "sla_pass_rate_pct": 59.0,
  "meets_p95_target": false,
  "conversational_grade": "noticeable_pause",
  "bottleneck_stage": "llm_ttft_and_clause"
}
```
