# T12 — Voice, audio, and real-time multimodal AI

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T12-C`

## What people in this area actually do

These roles build systems that ingest and produce streaming audio, text, and sometimes video while handling voice activity, end-of-turn prediction, interruptions, tool calls, memory, latency, noise, and multimodal context. The work spans audio models, streaming transports, client playback, turn control, prompt/context management, tool orchestration, evaluation, and cost/quality tradeoffs.

## The simplest sensible approach

Use a turn-based cascade when latency requirements are moderate and transcript control, debuggability, or deterministic components matter. Use bidirectional streaming or full-duplex interaction when interruption and response timing materially affect the task. The choice is an experience and reliability decision, not a model-brand decision.

## What must be measured

- time to first audio and time to usable response;
- end-of-turn false positives and false negatives;
- interruption detection, stop latency, and playback resume;
- backchannels, overlapping speech, silence, accents, noise, and microphone variation;
- transcript and task accuracy separately from conversational timing;
- groundedness over multi-turn conversations;
- tool wait, cancellation, progress updates, and recovery;
- network jitter, reconnect/session resumption, device differences, and cost.

TurnBench reports that interruption false positives vary strongly by conversation style and that current systems trade low latency against premature cut-offs. InteractionBench evaluates timing, task accuracy, vocal behavior, and groundedness together, showing why a single transcription score is insufficient. These are benchmark results for their protocols, not universal rankings of voice systems.

## Reliable practice

- Test recorded and live-like audio with diverse speakers, interaction styles, noise, and interruptions.
- Evaluate what the user hears at the client, including network and playback delay.
- Treat VAD and turn-taking thresholds as product parameters that require per-workflow tuning.
- Make long-running tools non-blocking or stream progress; provide cancellation and idempotency.
- Define whether a tool result waits for a natural pause, interrupts immediately, or updates silently.
- Preserve synchronized audio, transcript, tool, and timing traces with privacy controls.
- Test reconnects, context compression, session expiry, and partial outputs.

**Failure case:** a tool call blocks for 13 seconds, creating silence that users interpret as a dropped call. Prompting the model to “say it is working” cannot fix a blocked execution path; the architecture must support acknowledgment, streaming, background work, or an explicit wait experience.

## Practitioner skill map and comparison frame

Realtime practitioners work across signal processing, streaming transport, model behavior, client playback, tool orchestration, and human interaction. Their unit of quality is the experienced turn, not an isolated transcript. They need synchronized timestamps for speech, VAD decisions, model output, playback, tool calls, cancellation, and reconnects so that a complaint such as “it felt slow” can be decomposed into measurable causes.

Compare a cascade and an end-to-end realtime system under the same audio, network, tool, and interaction conditions. Report time-to-first-audio, usable response time, interruption stop latency, false turn boundaries, task success, groundedness, recovery, device effects, and cost. Lower latency can be worse if it cuts users off or produces more corrections. A transcription score can improve while turn-taking and trust degrade.

**Worked example:** a voice assistant that books an appointment should acknowledge a slow scheduling tool, allow interruption, preserve the confirmed time, and recover if the connection drops. The evaluation should include overlapping speech, noisy audio, cancellation, duplicate booking prevention, and a transcript/audio trace with privacy controls.

**Diagnostic failure case:** users report that the assistant “cuts them off,” but transcription accuracy is unchanged. Inspect VAD thresholds, end-of-turn timing, playback buffering, device acoustics, and conversation style; the defect is in interaction timing, not necessarily in speech recognition.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Turn-based cascade | Recorded or live-like speech with explicit ASR, model, and TTS stages | Transcript/task accuracy, turn latency, recovery | Debuggability and component-level control | Natural interruption quality at very low latency |
| Full-duplex streaming | Overlap, interruption, network jitter, and continuous audio | Time to usable response, stop latency, turn errors | More natural interaction when timing is managed | Good experience without client/playback evaluation |
| Tool-integrated voice agent | Slow, cancellable, or failure-prone external tools | Task completion, wait behavior, cancellation, duplicate actions | Whether the interaction survives tool latency | Transcription quality as a proxy for task quality |
| Multidimensional benchmark | Interaction styles, voices, noise, and grounded multi-turn tasks | Timing, vocal behavior, task accuracy, groundedness | A broader interaction profile | A universal ranking across products and versions |

## What the repository demonstrates

Existing voice/audio and multimodal checkpoints identify streaming, turn-taking, noise, tool latency, and modality-specific evaluation as relevant work. They do not establish a production-quality voice system or a universal latency threshold.

## Reading path and open questions

- Review the repository voice/audio checkpoint entries.
- Read [TurnBench](https://arxiv.org/abs/2608.25218) and [InteractionBench](https://arxiv.org/abs/2611.02430).
- Read the [Google Live API guidance](https://developers.googleblog.com/en/achieve-real-time-interaction-build-with-the-live-api/) for VAD, interruption, session resumption, and streaming controls.
- Read [live-agent evaluation guidance](https://developers.googleblog.com/how-to-evaluate-live-voice-agents-in-adk/) for repeatable spoken-dialogue evaluation.

Open questions: how should conversational timing and task success be combined; what latency budget is appropriate by workflow; and how can voice traces retain diagnostic value without exposing sensitive speech?

## Claims requiring ledger support

- `T12-C01`: Real-time voice quality is multidimensional; transcription alone is insufficient. **Label:** primary benchmark evidence.
- `T12-C02`: Turn-taking and interruption errors are interaction-style dependent. **Label:** primary benchmark evidence.
- `T12-C03`: Slow tools require non-blocking, streaming, cancellation, or response-scheduling design. **Label:** official engineering guidance.
