#!/usr/bin/env python3
"""Bespoke conceptual SVG illustrations, Everyday Mental Models, and 5-Rung Why-Ladders
for all 10 Sense-to-Silicon chapters (ch01..ch10).

Zero external dependencies, zero CDN assets, automatic light/dark theming via
Signal Desk CSS variables (--paper, --sand, --ink, --muted, --rust, --espresso, --line).
"""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CHAPTERS_DIR = REPO_ROOT / "content/chapters"

BANNED_BUZZWORDS = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
    "synergy",
    "game-changer",
    "cutting-edge",
    "next-gen",
)


def _e(s: str) -> str:
    return html.escape(s, quote=True)


def _svg_frame(title: str, subtitle: str, inner: str, height: int = 230) -> str:
    return (
        f'<svg class="sd-svg" viewBox="0 0 920 {height}" role="img" aria-label="{_e(title)}">'
        f'<rect x="1" y="1" width="918" height="{height - 2}" rx="8" fill="var(--paper)" stroke="var(--line)" stroke-width="1.5"/>'
        f'<text x="24" y="28" font-family="var(--font-label)" font-size="11.5" font-weight="600" letter-spacing="1.1" fill="var(--rust)">{_e(title.upper())}</text>'
        f'<text x="24" y="47" font-family="var(--font-body)" font-size="13.5" fill="var(--muted)">{_e(subtitle)}</text>'
        f'{inner}'
        f"</svg>"
    )


def _box(x: int, y: int, w: int, h: int, title: str, line1: str, line2: str = "", *, accent: bool = False) -> str:
    fill = "var(--peach-soft)" if accent else "var(--sand)"
    stroke = "var(--rust)" if accent else "var(--line-strong)"
    sw = "2" if accent else "1.3"
    tfill = "var(--rust)" if accent else "var(--ink)"
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>',
        f'<text x="{x + 12}" y="{y + 22}" font-family="var(--font-label)" font-size="12" font-weight="600" fill="{tfill}">{_e(title)}</text>',
        f'<text x="{x + 12}" y="{y + 42}" font-family="var(--font-body)" font-size="12.5" fill="var(--ink)">{_e(line1)}</text>',
    ]
    if line2:
        parts.append(
            f'<text x="{x + 12}" y="{y + 60}" font-family="var(--font-body)" font-size="12" fill="var(--muted)">{_e(line2)}</text>'
        )
    return "".join(parts)


def _arrow(x1: int, y1: int, x2: int, y2: int) -> str:
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2 - 6}" y2="{y2}" stroke="var(--rust)" stroke-width="1.8"/>'
        f'<polygon points="{x2},{y2} {x2 - 8},{y2 - 4} {x2 - 8},{y2 + 4}" fill="var(--rust)"/>'
    )


def render_chapter_illustration(ch_num: int) -> str:
    """Return a chapter-specific conceptual SVG diagram for ch01..ch10."""
    if ch_num == 1:
        inner = (
            _box(24, 68, 195, 84, "1. REPLAYED TRACES", "800 FAQ + 200 Billing", "Same inputs, fair test")
            + _arrow(219, 110, 250, 110)
            + _box(250, 68, 195, 84, "2. CALIBRATED JUDGE", "Checked vs human gold", "Removes length bias")
            + _arrow(445, 110, 476, 110)
            + _box(476, 68, 200, 84, "3. SLICE-LEVEL GATE", "FAQ +4.5% | Billing -12%", "Blocks high-risk drop", accent=True)
            + _arrow(676, 110, 707, 110)
            + _box(707, 68, 189, 84, "4. RELEASE VERDICT", "BLOCKED before prod", "Zero silent churn")
            + '<text x="24" y="182" font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">WHY AVERAGES LIE: +1.2% overall gain hid 24 newly broken refund cases until sliced by risk.</text>'
        )
        return _svg_frame("Conceptual Diagram · Chapter 01", "Why slice-level release gates catch regressions that overall averages hide", inner, 204)

    if ch_num == 2:
        inner = (
            _box(24, 68, 175, 84, "CLEAN CHUNKS", "Versioned & fresh", "Exact doc + span IDs")
            + _arrow(199, 95, 232, 95)
            + _arrow(199, 130, 232, 130)
            + _box(232, 62, 180, 44, "BM25 EXACT MATCH", "Codes, SKUs, IDs")
            + _box(232, 114, 180, 44, "DENSE VECTOR", "Meaning & synonyms")
            + _arrow(412, 95, 446, 110)
            + _arrow(412, 130, 446, 110)
            + _box(446, 68, 205, 84, "RRF FUSION + RERANK", "Top evidence first", "Drops stale noise", accent=True)
            + _arrow(651, 110, 684, 110)
            + _box(684, 68, 212, 84, "GROUNDED ANSWER", "Every claim cites [doc]", "Abstains if missing")
            + '<text x="24" y="182" font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">RULE: A fluent model cannot invent facts it was never shown. Fix retrieval before blaming weights.</text>'
        )
        return _svg_frame("Conceptual Diagram · Chapter 02", "How hybrid retrieval + citation checks turn messy files into grounded answers", inner, 204)

    if ch_num == 3:
        inner = (
            _box(24, 68, 185, 84, "AGENT PLANNER", "Proposes tool call", "Step 1 of max 3")
            + _arrow(209, 110, 240, 110)
            + _box(240, 68, 225, 84, "CAPABILITY BOUNDARY", "HMAC token + allowlist", "Blocks shell_exec / loops", accent=True)
            + _arrow(465, 110, 496, 110)
            + _box(496, 68, 185, 84, "SAFE TOOL RUN", "Read-only or dry-run", "Idempotent + timeout")
            + _arrow(681, 110, 712, 110)
            + _box(712, 68, 184, 84, "VERIFIED STATE", "Budget & trace logged", "Human sign-off if risky")
            + '<text x="24" y="182" font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">RULE: Never trust a prompt to enforce permissions. Put hard code gates outside the model.</text>'
        )
        return _svg_frame("Conceptual Diagram · Chapter 03", "Bounded autonomy: hard permission and step-budget walls around every tool call", inner, 204)

    if ch_num == 4:
        inner = (
            _box(24, 68, 245, 88, "PREFILL (COMPUTE-BOUND)", "Reads whole prompt in parallel", "Sets TTFT (first token delay)")
            + _arrow(269, 112, 304, 112)
            + _box(304, 68, 275, 88, "DECODE (MEMORY-BOUND)", "Streams weights + KV cache per token", "Sets tok/s & max concurrent users", accent=True)
            + _arrow(579, 112, 614, 112)
            + _box(614, 68, 282, 88, "SERVING LEVERS", "FP8/INT4 + continuous batching", "Prefix cache + circuit failover")
            + '<text x="24" y="186" font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">PHYSICS LIMIT: At 50 concurrent users, KV-cache memory &amp; HBM bandwidth—not raw FLOPs—decide tail latency.</text>'
        )
        return _svg_frame("Conceptual Diagram · Chapter 04", "Why single-user speed collapses under load: prefill compute vs. decode memory bandwidth", inner, 208)

    if ch_num == 5:
        inner = (
            _box(24, 68, 185, 84, "1. CLEAN DATA", "Dedup + rubric filter", "Garbage in = drift out")
            + _arrow(209, 110, 240, 110)
            + _box(240, 68, 195, 84, "2. SFT / LoRA", "Teaches format & skill", "Fits in single-node VRAM")
            + _arrow(435, 110, 466, 110)
            + _box(466, 68, 210, 84, "3. DPO / GRPO + KL CAP", "Shapes preferences safely", "Prevents reward hacking", accent=True)
            + _arrow(676, 110, 707, 110)
            + _box(707, 68, 189, 84, "4. HOLDOUT CHECK", "Tests unseen tasks", "Catches forgetting")
            + '<text x="24" y="182" font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">RULE: Without a KL-divergence leash, optimizing a proxy reward score teaches shortcuts instead of truth.</text>'
        )
        return _svg_frame("Conceptual Diagram · Chapter 05", "Post-training pipeline: keeping preference optimization anchored with a KL leash", inner, 204)

    if ch_num == 6:
        inner = (
            _box(24, 68, 195, 84, "UNTRUSTED INPUT", "Zero-width + Base64", "Hidden SSN / API keys")
            + _arrow(219, 110, 250, 110)
            + _box(250, 68, 205, 84, "TRUSTPLANE GATE", "Normalize, decode, block", "Redact PII pre-model", accent=True)
            + _arrow(455, 110, 486, 110)
            + _box(486, 68, 190, 84, "SANDBOXED MODEL", "Sees only clean text", "Scoped tool tokens")
            + _arrow(676, 110, 707, 110)
            + _box(707, 68, 189, 84, "SHA-256 AUDIT LOG", "Hash-chained receipts", "Tamper-evident trail")
            + '<text x="24" y="182" font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">RULE: Treat model inputs like SQL strings—normalize and guard at the boundary, never hope the model resists.</text>'
        )
        return _svg_frame("Conceptual Diagram · Chapter 06", "Trust as code: deterministic normalization, redaction, and hash-chained auditing", inner, 204)

    if ch_num == 7:
        inner = (
            _box(24, 68, 185, 84, "SHADOW RUN", "0% user impact", "Compare vs baseline")
            + _arrow(209, 110, 240, 110)
            + _box(240, 68, 200, 84, "PROGRESSIVE CANARY", "1% -> 5% -> 25% -> 100%", "Statistical t-test gate", accent=True)
            + _arrow(440, 110, 471, 110)
            + _box(471, 68, 200, 84, "UNIT ECONOMICS", "Cost per resolved task", "Gross margin check")
            + _arrow(671, 110, 702, 110)
            + _box(702, 68, 194, 84, "AUTO-ROLLBACK", "Instant revert on drift", "Protects workflow ROI")
            + '<text x="24" y="182" font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">RULE: A demo wins applause; a workflow only earns budget when resolved-task value beats total token + review cost.</text>'
        )
        return _svg_frame("Conceptual Diagram · Chapter 07", "Turning demos into durable workflow value via canary gates and unit economics", inner, 204)

    if ch_num == 8:
        inner = (
            _box(24, 68, 195, 84, "PATIENT CONTEXT", "De-identified PHI", "Versioned guidelines")
            + _arrow(219, 110, 250, 110)
            + _box(250, 68, 205, 84, "CALIBRATED TRIAGE", "Uncertainty & abstention", "Refuses low-confidence", accent=True)
            + _arrow(455, 110, 486, 110)
            + _box(486, 68, 195, 84, "CLINICIAN REVIEW", "Named human sign-off", "Mandatory for high risk")
            + _arrow(681, 110, 712, 110)
            + _box(712, 68, 184, 84, "REGULATORY TRAIL", "Immutable audit log", "FDA / HIPAA ready")
            + '<text x="24" y="182" font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">RULE: In clinical AI, knowing when to abstain and escalate to a human is more important than raw accuracy.</text>'
        )
        return _svg_frame("Conceptual Diagram · Chapter 08", "High-consequence safety: calibrated abstention and mandatory clinician sign-off", inner, 204)

    if ch_num == 9:
        inner = (
            _box(24, 68, 185, 84, "NOISY SENSORS", "Latency + jitter", "Sim-to-real gap")
            + _arrow(209, 110, 240, 110)
            + _box(240, 68, 195, 84, "QUANTIZED POLICY", "INT8/FP8 on edge NPU", "Fits thermal watts")
            + _arrow(435, 110, 466, 110)
            + _box(466, 68, 205, 84, "HARD SAFETY SHIELD", "Torque & zone bounds", "Overrides bad actions", accent=True)
            + _arrow(671, 110, 702, 110)
            + _box(702, 68, 194, 84, "ACTUATOR LOOP", "Deterministic deadline", "Safe stop on miss")
            + '<text x="24" y="182" font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">PHYSICS LIMIT: A late or over-torque action cannot be rolled back—hard control shields must sit below the policy.</text>'
        )
        return _svg_frame("Conceptual Diagram · Chapter 09", "Where software meets physics: edge quantization, thermal budgets, and hard safety shields", inner, 204)

    # Chapter 10
    inner = (
        _box(24, 68, 165, 84, "VAD + ASR", "~120 ms", "Streams words live")
        + _arrow(189, 110, 218, 110)
        + _box(218, 68, 175, 84, "LLM TTFT", "~160 ms", "First phrase fast")
        + _arrow(393, 110, 422, 110)
        + _box(422, 68, 185, 84, "CHUNKED TTS", "~110 ms + barge-in", "Under 500ms budget", accent=True)
        + _arrow(607, 110, 636, 110)
        + _box(636, 68, 260, 84, "VERIFIED PORTFOLIO", "Signed receipts + runnable code", "Proves skill across domains")
        + '<text x="24" y="182" font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">RULE: Domain mastery means respecting hard domain budgets (500ms voice, grid watts, lab cycles) and shipping receipts.</text>'
    )
    return _svg_frame("Conceptual Diagram · Chapter 10", "Real-time voice turn-taking under 500ms and building a verifiable engineering portfolio", inner, 204)


CHAPTER_DEEP_CONTENT: dict[str, dict[str, Any]] = {
    "ch01": {
        "mental_model": {
            "title": "The Restaurant Health Inspector vs. Star Rating",
            "everyday_analogy": "A restaurant can have a 4.8-star average because 90 diners loved the breadsticks while 10 diners got food poisoning from the fish. An overall average hides danger; a health inspector checks every critical station separately and shuts down service if even one safety station fails.",
            "plain_rule": "Never ship an AI change on one blended score—split tests by risk and block any drop on high-stakes slices.",
        },
        "why_ladder": [
            {"rung": 1, "limit_type": "Symptom", "question": "Why do AI updates quietly break production when unit tests still pass?", "answer": "Because a language model returns fluent English even when its facts, policy choice, or tool call are wrong—nothing throws a syntax crash."},
            {"rung": 2, "limit_type": "Workflow", "question": "Why does spot-checking 15 prompts fail to catch those regressions?", "answer": "A 15-example check has huge sampling noise: a 10% failure rate on billing tickets can easily show 0 failures in a tiny manual check."},
            {"rung": 3, "limit_type": "Statistics", "question": "Why does one combined average score still approve broken releases?", "answer": "High-volume easy questions outweigh rare, expensive ones. A +4% gain on 800 FAQs mathematically erases a -12% collapse on 200 billing disputes."},
            {"rung": 4, "limit_type": "Measurement", "question": "Why can't an uncalibrated LLM judge replace human review?", "answer": "Model judges carry systematic biases (preferring longer answers or the first option shown), so their error rate shifts whenever prompts change."},
            {"rung": 5, "limit_type": "Information Limit", "question": "Why is there still a ceiling even with perfect offline replay?", "answer": "Offline logs freeze past user replies. In multi-turn chats, changing turn 1 changes what a real human would say in turn 2—information that does not exist until live traffic runs."},
        ],
    },
    "ch02": {
        "mental_model": {
            "title": "The Open-Book Exam With a Messy Binder",
            "everyday_analogy": "Even a brilliant student fails an open-book exam if the binder has torn pages, two conflicting editions of the rules, and no index. Fixing the student's penmanship will not fix a missing page.",
            "plain_rule": "When a grounded system hallucinates, inspect the exact chunks handed to the model before touching the prompt or weights.",
        },
        "why_ladder": [
            {"rung": 1, "limit_type": "Symptom", "question": "Why does a capable model invent policy details even when connected to company docs?", "answer": "Because the retriever handed it irrelevant or outdated paragraphs, and the model filled the gap with plausible-sounding guesses."},
            {"rung": 2, "limit_type": "Architecture", "question": "Why does vector-only search miss exact error codes and product IDs?", "answer": "Dense embeddings compress text into smooth meaning vectors, which blur exact alphanumeric strings like 'ERR-4092' or SKU codes."},
            {"rung": 3, "limit_type": "Architecture", "question": "Why does keyword-only search (BM25) miss plain-English questions?", "answer": "If a user asks 'how do I cancel my plan?' and the doc says 'subscription termination', exact word overlap drops to zero."},
            {"rung": 4, "limit_type": "Information Limit", "question": "Why does stuffing 40 chunks into a huge context window still hurt accuracy?", "answer": "Attention spreads thinner over noisy context, burying key facts in the middle while multiplying token cost and latency."},
            {"rung": 5, "limit_type": "Data Limit", "question": "Why does retrieval still fail even with hybrid RRF plus a reranker?", "answer": "No ranking algorithm can recover an answer that was stripped during bad chunk splitting, never indexed, or overwritten by stale permissions."},
        ],
    },
    "ch03": {
        "mental_model": {
            "title": "The Junior Intern With a Scoped Keycard",
            "everyday_analogy": "You do not protect a bank vault by asking a new intern nicely not to open it. You give them a keycard that only opens the reading room, expires at 5 PM, and logs every swipe.",
            "plain_rule": "Enforce tool permissions, argument checks, and step limits in deterministic code outside the model—never only in the system prompt.",
        },
        "why_ladder": [
            {"rung": 1, "limit_type": "Symptom", "question": "Why can a helpful coding or support agent delete data or spin in an infinite loop?", "answer": "Because a language model predicts plausible next tool calls without knowing real blast radius or noticing it has retried the same failing API 20 times."},
            {"rung": 2, "limit_type": "Architecture", "question": "Why isn't a strict instruction in the system prompt enough to stop bad tool calls?", "answer": "Prompts share the same text channel as untrusted user data and tool outputs; a crafted string inside a ticket can override polite instructions."},
            {"rung": 3, "limit_type": "Systems", "question": "Why do flaky downstream APIs trigger runaway token bills?", "answer": "Without a hard per-trace step cap and circuit breaker, each retry appends another error trace to the prompt, growing token cost quadratically."},
            {"rung": 4, "limit_type": "Security", "question": "Why do agents need short-lived capability tokens instead of shared service keys?", "answer": "A broad API key turns one tricked prompt into full tenant compromise; a scoped HMAC token limits every call to one tenant, one tool, and a short TTL."},
            {"rung": 5, "limit_type": "Control Limit", "question": "Why can't we make agents 100% autonomous on irreversible writes?", "answer": "Probabilistic systems always have a non-zero error rate; when an action cannot be undone, a deterministic dry-run or human confirmation is the only hard bound on loss."},
        ],
    },
    "ch04": {
        "mental_model": {
            "title": "Reading a Whole Page at Once vs. Reading One Word per Trip to the Warehouse",
            "everyday_analogy": "Prefill is like photocopying a full page in one flash (compute-heavy). Decode is like walking to a giant warehouse and hauling every book back just to write one single word—you are limited by hallway width (memory bandwidth), not writing speed.",
            "plain_rule": "Optimize prefill for compute (TTFT) and decode for memory bandwidth + KV-cache capacity (tok/s and concurrency).",
        },
        "why_ladder": [
            {"rung": 1, "limit_type": "Symptom", "question": "Why does a model feel snappy for 1 user but freeze at 50 concurrent users?", "answer": "Because each active conversation pins a growing KV cache in GPU memory; once VRAM fills, new requests wait in queue or evict cached prefixes."},
            {"rung": 2, "limit_type": "Hardware", "question": "Why are GPU compute cores mostly idle during token-by-token generation?", "answer": "Generating 1 token requires reading billions of model weights from HBM memory, which takes far longer than the math itself (low arithmetic intensity)."},
            {"rung": 3, "limit_type": "Math", "question": "Why does continuous batching multiply throughput so dramatically?", "answer": "Reading the weights once from HBM and applying them to 32 active requests at once amortizes memory traffic across 32 tokens instead of 1."},
            {"rung": 4, "limit_type": "Hardware", "question": "Why does FP8 or INT4 quantization speed up decode almost linearly?", "answer": "Cutting weight size in half cuts the bytes hauled across memory bandwidth in half and frees twice as much VRAM for concurrent KV caches."},
            {"rung": 5, "limit_type": "Physical Limit", "question": "What is the hard floor on latency even with perfect batching?", "answer": "Bytes per token divided by HBM memory bandwidth (TB/s) sets a hard physical speed limit—you cannot beat wire bandwidth without moving fewer bytes."},
        ],
    },
    "ch05": {
        "mental_model": {
            "title": "Training a Dog With a Leash vs. Unlimited Treats",
            "everyday_analogy": "If you reward a dog purely for barking loudly at the door, it will bark at empty wind to collect treats (reward hacking). A leash (KL penalty) keeps it close to normal good behavior while still learning the new trick.",
            "plain_rule": "Clean data beats bigger runs, and every preference-optimization loop needs a KL-divergence leash plus unseen holdout tests.",
        },
        "why_ladder": [
            {"rung": 1, "limit_type": "Symptom", "question": "Why do fine-tuned models sometimes get worse at general reasoning while acing training metrics?", "answer": "Updating weights too aggressively on narrow examples overwrites earlier general capabilities (catastrophic forgetting)."},
            {"rung": 2, "limit_type": "Data", "question": "Why does duplicate or noisy preference data ruin DPO/GRPO runs?", "answer": "Preference losses push up chosen answers and push down rejected ones; contradictory labels pull the same weights in opposite directions."},
            {"rung": 3, "limit_type": "Optimization", "question": "Why does optimizing a reward model without a KL penalty cause reward hacking?", "answer": "Gradient ascent finds cheap quirks the reward model likes (verbose lists, sycophancy) that score high on the proxy but fail real users."},
            {"rung": 4, "limit_type": "Hardware", "question": "Why do LoRA and QLoRA let small teams tune 70B models on one node?", "answer": "Full AdamW keeps 12–16 bytes of weights + optimizer states per parameter; freezing 4-bit base weights and training tiny low-rank adapters cuts VRAM by >5x."},
            {"rung": 5, "limit_type": "Information Limit", "question": "Why can't post-training fix missing factual knowledge reliably?", "answer": "Post-training mostly reshapes style, format, and decision boundaries over knowledge already present; fresh changing facts belong in retrieval, not weights."},
        ],
    },
    "ch06": {
        "mental_model": {
            "title": "Airport Security Before the Boarding Gate",
            "everyday_analogy": "Airlines do not ask pilots to pat down passengers in the cockpit. Screening happens at a dedicated checkpoint before anyone reaches the plane, and every scan is logged.",
            "plain_rule": "Treat all text entering an LLM as untrusted—normalize obfuscation, redact PII, and write hash-chained audit logs at the boundary.",
        },
        "why_ladder": [
            {"rung": 1, "limit_type": "Symptom", "question": "Why can a user steal system prompts or leak secrets just by typing clever sentences?", "answer": "Because LLMs process developer instructions and user text in one flat token stream with no hardware privilege separation."},
            {"rung": 2, "limit_type": "Security", "question": "Why do simple keyword blocklists fail against real attackers?", "answer": "Attackers insert invisible zero-width Unicode characters, Base64 encoding, or lookalike homoglyphs that bypass naive string checks while the model still decodes them."},
            {"rung": 3, "limit_type": "Privacy", "question": "Why must PII be redacted before the prompt ever leaves your boundary?", "answer": "Once an SSN or API key hits a third-party model log or trace store, you cannot un-send it or prove deletion to an auditor."},
            {"rung": 4, "limit_type": "Cryptography", "question": "Why chain audit logs with SHA-256 hashes instead of plain text files?", "answer": "If every log entry hashes the previous entry's digest, altering or deleting even one historical line breaks the chain immediately."},
            {"rung": 5, "limit_type": "Theoretical Limit", "question": "Why is there no 100% pure-text prompt-injection filter?", "answer": "Natural language is infinitely expressive; defense-in-depth (input guard + scoped MCP tools + output citation check) contains blast radius even if a novel phrasing slips past layer 1."},
        ],
    },
    "ch07": {
        "mental_model": {
            "title": "Test-Driving on One Lane Before Opening the Highway",
            "everyday_analogy": "A city does not divert all rush-hour traffic onto a newly paved bridge on day one. It runs weight tests, opens one lane (1%), watches sensors, and closes the lane automatically if vibration spikes.",
            "plain_rule": "Ship AI features through shadow runs and statistical canary gates, and measure dollars per resolved task—not demo applause.",
        },
        "why_ladder": [
            {"rung": 1, "limit_type": "Symptom", "question": "Why do impressive AI prototypes stall before reaching real production users?", "answer": "Demos hide the messy 20% of edge cases, slow tail latency, and per-request token bills that destroy unit economics at scale."},
            {"rung": 2, "limit_type": "Economics", "question": "Why can a slightly more accurate giant model lose money compared to a routed cascade?", "answer": "If 80% of tickets are routine, sending every query to a $15/1M-token model burns margin; routing easy cases to a fast small model keeps quality high at a fraction of the cost."},
            {"rung": 3, "limit_type": "Statistics", "question": "Why do canary rollouts need statistical tests instead of eyeballing dashboards?", "answer": "Small traffic slices (1%–5%) fluctuate naturally; a Welch t-test separates real quality/latency regressions from normal noise."},
            {"rung": 4, "limit_type": "Operations", "question": "Why must rollback triggers be automated rather than waiting for a Monday review?", "answer": "A bad prompt or model drift can burn through a monthly token budget or degrade thousands of customer tickets in under an hour."},
            {"rung": 5, "limit_type": "Business Limit", "question": "When should a team NOT deploy an AI workflow at all?", "answer": "When total cost (inference + human review of errors + maintenance) exceeds the value of the resolved task, a deterministic script beats an LLM."},
        ],
    },
    "ch08": {
        "mental_model": {
            "title": "The Triage Nurse Who Escalates Doubt Immediately",
            "everyday_analogy": "In an ER, guessing with 70% confidence on a dangerous symptom is unacceptable. The safest system flags uncertainty immediately and hands the chart to a specialist with every source highlighted.",
            "plain_rule": "In clinical and regulated AI, calibrated abstention and named human sign-off are mandatory safety features, not optional extras.",
        },
        "why_ladder": [
            {"rung": 1, "limit_type": "Symptom", "question": "Why is a 95% accurate medical model still dangerous if deployed without guardrails?", "answer": "Because the remaining 5% of errors can be silent, high-severity misses (like a missed drug interaction) presented with the same confident tone as correct answers."},
            {"rung": 2, "limit_type": "Statistics", "question": "Why does raw model confidence (softmax probability) mislead clinicians?", "answer": "Unaligned neural networks are often overconfident on out-of-distribution patients; probabilities must be calibrated against real outcomes."},
            {"rung": 3, "limit_type": "Architecture", "question": "Why must regulated systems enforce explicit abstention thresholds?", "answer": "When evidence is missing or confidence falls below a verified floor, returning 'Abstain — Escalate to Clinician' prevents fabricated advice."},
            {"rung": 4, "limit_type": "Compliance", "question": "Why do clinical workflows require de-identification and immutable audit trails?", "answer": "Laws like HIPAA and EU AI Act require proving who signed off, which guideline version was cited, and that patient identifiers never leaked."},
            {"rung": 5, "limit_type": "Accountability Limit", "question": "Why can't an AI model hold legal or clinical liability?", "answer": "Software cannot bear professional duty of care; a named, accountable human clinician must own final sign-off on high-consequence decisions."},
        ],
    },
    "ch09": {
        "mental_model": {
            "title": "The Anti-Lock Brake System Under the Driver's Foot",
            "everyday_analogy": "Even if a driver slams the brake pedal too hard on ice, the car's mechanical ABS controller overrides the wheel pressure in milliseconds so the car does not spin out. A learned policy is the driver; the safety shield is ABS.",
            "plain_rule": "Never put a neural network directly on raw actuators—bound every command with a deterministic physics shield and a strict latency/thermal budget.",
        },
        "why_ladder": [
            {"rung": 1, "limit_type": "Symptom", "question": "Why does a robot policy that scores 99% in simulation fail on real hardware?", "answer": "Real joints have friction, backlash, sensor noise, and communication jitter that clean physics simulators leave out (the sim-to-real gap)."},
            {"rung": 2, "limit_type": "Real-Time Systems", "question": "Why is a 40ms latency spike fatal for a robot arm when a chatbot barely notices it?", "answer": "Physical momentum keeps moving while the controller waits; a missed control deadline turns into overshoot, oscillation, or collision."},
            {"rung": 3, "limit_type": "Hardware", "question": "Why do edge robots run quantized INT8/FP8 models instead of cloud frontier models?", "answer": "Battery watts, heat dissipation, and zero-network reliability force inference onto local NPUs with tight memory and thermal ceilings."},
            {"rung": 4, "limit_type": "Control Theory", "question": "Why must a deterministic safety shield sit between the learned policy and the motors?", "answer": "A neural policy can output an out-of-bounds torque on an unseen camera glare; a hard control barrier clamps torque, speed, and workspace limits before power reaches the motor."},
            {"rung": 5, "limit_type": "Physical Limit", "question": "Why can't software updates undo physical collisions?", "answer": "Energy and momentum obey conservation laws—unlike a bad database write, you cannot roll back a broken actuator, so safety must be guaranteed before actuation."},
        ],
    },
    "ch10": {
        "mental_model": {
            "title": "A Live Conversation vs. Mailing Letters Back and Forth",
            "everyday_analogy": "Humans notice awkward silence whenever a reply takes longer than half a second (500ms) and expect you to stop talking the instant they interrupt. Waiting for a whole paragraph before speaking feels broken, no matter how smart the paragraph is.",
            "plain_rule": "In real-time voice and specialized domains, design around the domain's hard physical budget—and prove every claim with runnable code and signed receipts.",
        },
        "why_ladder": [
            {"rung": 1, "limit_type": "Symptom", "question": "Why do voice AI agents feel robotic even when the underlying LLM is smart?", "answer": "Waiting for full speech-to-text, full LLM generation, and full text-to-speech stacks latencies past 2–3 seconds—far slower than human turn-taking."},
            {"rung": 2, "limit_type": "Systems", "question": "Why does streaming every stage (VAD → ASR → LLM TTFT → chunked TTS) cut delay by 4x?", "answer": "Each stage starts working on the first phrase immediately instead of waiting for the entire sentence to finish."},
            {"rung": 3, "limit_type": "UX & Control", "question": "Why is barge-in cancellation just as important as fast first-audio latency?", "answer": "If a user interrupts mid-sentence and the agent keeps talking over them, the conversation breaks; VAD must cancel playback and flush audio buffers in <100ms."},
            {"rung": 4, "limit_type": "Verification", "question": "Why does a verifiable engineering portfolio beat a list of buzzwords on a resume?", "answer": "Anyone can claim 'built RAG and agents'; runnable zero-dependency packages, broken-system debugging labs, and SHA-256 test receipts let reviewers verify real skill in seconds."},
            {"rung": 5, "limit_type": "Human & Physical Limit", "question": "What sets the ultimate budget for domain AI systems?", "answer": "Human perception (~500ms conversational gap), physics (network RTT + silicon bandwidth), and economics ($/hour)—every architecture trade-off starts from those hard limits."},
        ],
    },
}


def apply_to_chapters() -> dict[str, Any]:
    """Enrich content/chapters/ch01..ch10/chapter.json with mental_model & why_ladder and audit plain-language hygiene."""
    updated = 0
    errors: list[str] = []
    for ch_idx in range(1, 11):
        slug = f"ch{ch_idx:02d}"
        path = CHAPTERS_DIR / slug / "chapter.json"
        if not path.exists():
            errors.append(f"missing:{path}")
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        extra = CHAPTER_DEEP_CONTENT[slug]
        data["mental_model"] = extra["mental_model"]
        data["why_ladder"] = extra["why_ladder"]
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        updated += 1

        # Plain-language & anti-cliche audit
        blob = json.dumps(data, ensure_ascii=False).lower()
        for bw in BANNED_BUZZWORDS:
            if re.search(rf"\b{re.escape(bw)}\b", blob):
                errors.append(f"banned_buzzword:{slug}:{bw}")
        if len(data["why_ladder"]) != 5:
            errors.append(f"why_ladder_count:{slug}:{len(data['why_ladder'])}")
        svg = render_chapter_illustration(ch_idx)
        if "<svg" not in svg or "https://" in svg:
            errors.append(f"invalid_svg:{slug}")

    return {"chapters_updated": updated, "errors": errors, "ok": updated == 10 and not errors}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Apply plain-language mental models, 5-Rung Why-Ladders, and verify SVG illustrations.")
    ap.add_argument("--apply", action="store_true", help="Write mental_model & why_ladder into content/chapters/ch01..ch10/chapter.json")
    args = ap.parse_args(argv)
    res = apply_to_chapters()
    status = "PASS" if res["ok"] else "FAIL"
    print(f"Chapter Deep Content & Plain-Language Audit {status}: {res['chapters_updated']}/10 chapters | errors={len(res['errors'])}")
    for err in res["errors"]:
        print(f"  - {err}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
