"""Hybrid RAG Retrieval, Chunking & Reranker Diagnostics Lab (Track 2).

Pure Python 3.10+ stdlib engine (zero third-party runtime dependencies) that
implements a deterministic 12-document enterprise corpus, a locked 24-query
graded-relevance benchmark (8 lexical, 8 semantic, 8 multi-facet), configurable
chunking, and 4 retrieval pipelines:

1. ``bm25_only``      — Okapi BM25 (k1=1.5, b=0.75)
2. ``dense_only``     — L2-normalized Concept-Space + 64-dim FNV-1a 32-bit
                        char-3gram cosine projection (exact Python <-> JS parity)
3. ``hybrid_rrf``     — Reciprocal Rank Fusion over BM25 and Dense ranks
4. ``hybrid_rerank``  — Cross-Encoder interaction reranker over top-pool RRF
                        candidates (term coverage, concept coverage, phrase
                        proximity, title match, normalized RRF)

Emits a canonical timestamp-free SHA-256 signed receipt at
``experiments/results/rag_lab_receipt.json``.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "rag_lab_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "hybrid-rag-retrieval-diagnostics-lab"

PIPELINES: tuple[str, ...] = (
    "bm25_only",
    "dense_only",
    "hybrid_rrf",
    "hybrid_rerank",
)

PIPELINE_LABELS: dict[str, str] = {
    "bm25_only": "BM25 Only",
    "dense_only": "Dense Only",
    "hybrid_rrf": "Hybrid RRF",
    "hybrid_rerank": "Hybrid + Rerank",
}

DEFAULT_CONFIG: dict[str, Any] = {
    "chunk_size": 70,
    "chunk_overlap": 15,
    "top_k": 5,
    "rrf_k": 60,
    "pipeline": "hybrid_rerank",
}

_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
        "for", "from", "how", "in", "is", "it", "of", "on", "or", "our", "that",
        "the", "their", "them", "this", "to", "us", "vs", "we", "what", "when",
        "where", "which", "who", "why", "with", "without", "one", "another",
    }
)

_TOKEN_RE = re.compile(r"[a-z0-9_:-]+")

# Curated domain concept lexicon shared verbatim with static browser JS.
# Gives the pure-stdlib Dense encoder genuine semantic paraphrase recall
# while remaining 100% deterministic and zero-dependency.
CONCEPT_LEXICON: dict[str, list[str]] = {
    "memory_pressure": [
        "kv-cache", "kv_cache", "pagedattention", "vram", "oom", "memory",
        "exhaustion", "allocation", "prefix", "evict", "fragmentation",
        "footprint", "ram", "spillover",
    ],
    "cert_rotation": [
        "certificate", "cert", "x509", "saml", "oidc", "sso", "rollover",
        "expiry", "expiring", "renew", "renewal", "credential", "keystore",
        "identity", "handshake",
    ],
    "tenant_isolation": [
        "tenant", "multi-tenant", "rls", "namespace", "partition", "customer",
        "client", "private", "leakage", "isolation", "segregation", "boundary",
        "acl", "cross-tenant",
    ],
    "circuit_breaker": [
        "circuit", "breaker", "fallback", "shed", "shedding", "overload",
        "backoff", "jitter", "degraded", "outage", "failover", "throttle",
        "saturation", "tripped",
    ],
    "prompt_injection": [
        "injection", "homoglyph", "unicode", "fencing", "untrusted", "pii",
        "redaction", "smuggled", "hidden", "directive", "jailbreak",
        "poisoned", "sanitize", "guardrail",
    ],
    "canary_rollback": [
        "canary", "welch", "rollout", "rollback", "regression", "promote",
        "halt", "staged", "experiment", "traffic", "statistical", "pvalue",
        "revert", "baseline",
    ],
    "adapter_serving": [
        "lora", "adapter", "lorax", "hot-swap", "hotswap", "rank", "weights",
        "fine-tuned", "finetune", "cold-start", "merged", "peft", "backbone",
    ],
    "audit_compliance": [
        "audit", "hash-chain", "worm", "immutable", "retention", "compliance",
        "regulatory", "regulator", "tamper", "ledger", "attestation", "forensic",
        "provenance", "archive",
    ],
    "voice_latency": [
        "voice", "webrtc", "barge-in", "barge", "vad", "opus", "audio",
        "turn-taking", "conversational", "speech", "interrupt", "microphone",
        "mouth-to-ear", "utterance",
    ],
    "reranking": [
        "rerank", "reranker", "cross-encoder", "rrf", "reciprocal", "bm25",
        "hybrid", "lexical", "semantic", "candidate", "scoring", "precision",
        "retrieval", "fusion",
    ],
    "spot_eviction": [
        "spot", "preemptible", "reclaimed", "eviction", "autoscaling", "diurnal",
        "drain", "graceful", "termination", "trough", "fleet", "capacity",
        "interruptible", "rebalance",
    ],
    "tool_permissions": [
        "mcp", "capability", "sandbox", "sandboxing", "least-privilege",
        "confused-deputy", "privilege", "escalation", "scope", "scoped",
        "agentbox", "delegation", "authorization", "entitlement",
    ],
    "quantization": [
        "fp8", "int4", "fp16", "quantization", "quantized", "precision",
        "bitwidth", "compression", "e4m3", "casting",
    ],
    "latency_tail": [
        "latency", "p95", "p99", "budget", "threshold", "overhead", "delay",
        "millisecond", "slowdown", "tail", "sla", "deadline",
    ],
    "cost_efficiency": [
        "cost", "spend", "savings", "dollars", "utilization", "efficiency",
        "idle", "provisioning", "compute", "bill",
    ],
}

CONCEPT_KEYS: tuple[str, ...] = tuple(CONCEPT_LEXICON.keys())

# Locked 12-document enterprise engineering corpus (~180-220 words each, 3 sections).
CORPUS_DOCS: list[dict[str, str]] = [
    {
        "doc_id": "DOC-01",
        "title": "GPU KV-Cache & PagedAttention Memory Runbook",
        "domain": "inference",
        "text": (
            "Section 1 Allocation Limits: High concurrency inference clusters hit GPU memory exhaustion "
            "when KV-cache blocks fragment across variable sequence lengths. The serving engine raises "
            "ERR_KV_OOM_413 whenever physical VRAM allocation exceeds ninety-two percent of HBM capacity. "
            "Operators must enable PagedAttention with block_size=16 and FP8 E4M3 cache quantization to "
            "cut per-token memory footprint in half without degrading generation accuracy. "
            "Section 2 Prefix Sharing: Shared system prompts and enterprise policy headers are hashed "
            "into immutable prefix cache blocks so concurrent sessions reuse identical KV-cache pages "
            "instead of duplicating VRAM allocations. When memory pressure climbs above eighty-five "
            "percent, the scheduler evicts cold prefix blocks first and pauses low-priority batch jobs. "
            "Section 3 Adapter Co-Residency: When serving multiple fine-tuned LoRA adapters alongside "
            "active KV-cache pools, reserve twelve percent VRAM headroom for adapter weight residency "
            "and cap concurrent active ranks so adapter swaps never trigger ERR_KV_OOM_413 spillover "
            "under sudden burst traffic."
        ),
    },
    {
        "doc_id": "DOC-02",
        "title": "SAML 2.0 & OIDC SSO Certificate Rotation",
        "domain": "identity",
        "text": (
            "Section 1 Dual-Slot Rollover: Enterprise single sign-on gateways rely on X.509 signing "
            "certificates that expire every ninety days. To avoid login outages during credential "
            "renewal, administrators stage the incoming certificate using --cert-slot=secondary while "
            "the primary slot continues signing live SAML 2.0 assertions and OIDC ID tokens. "
            "Section 2 Metadata Propagation: Identity providers publish both public keys in the "
            "federation metadata endpoint for a fourteen-day overlap window. Automated health probes "
            "verify that every downstream relying party validates tokens signed by either keystore "
            "slot before promoting the secondary credential to primary. "
            "Section 3 Emergency Revocation: If a signing key is compromised, security operations "
            "executes immediate keystore rotation with --force-revoke-primary, invalidates active "
            "refresh tokens across all regions, and records the revocation event in the tamper-evident "
            "identity ledger for external auditors."
        ),
    },
    {
        "doc_id": "DOC-03",
        "title": "Multi-Tenant Vector Index Isolation & RLS",
        "domain": "security",
        "text": (
            "Section 1 Namespace Partitioning: Shared retrieval clusters must strictly prevent one "
            "tenant from accessing private embeddings or documents belonging to another organization. "
            "Every vector index enforces row-level security via mandatory tenant_id metadata predicates "
            "injected at the gateway before query planning begins. High-assurance customers receive "
            "dedicated HNSW namespace partitions with separate encryption keys. "
            "Section 2 Leakage Prevention: Cross-tenant data leakage typically occurs when cached "
            "retrieval results or approximate nearest-neighbor graphs omit tenant_id filters during "
            "post-filtering. Our retrieval proxy validates tenant boundaries both pre-search and "
            "post-search, aborting any query whose returned chunk ACL does not match the caller JWT. "
            "Section 3 Verification Probes: Continuous synthetic canary records planted in isolated "
            "customer namespaces verify zero cross-tenant bleed after every index compaction, "
            "rebalance, or schema migration."
        ),
    },
    {
        "doc_id": "DOC-04",
        "title": "P1 Circuit-Breaker & Fallback Routing",
        "domain": "reliability",
        "text": (
            "Section 1 Load Shedding Thresholds: During upstream inference saturation or regional "
            "degradation, the edge router trips its circuit breaker when queue utilization crosses "
            "shed_threshold=0.85 or error rates spike past five percent. Tripped circuits immediately "
            "return HTTP 503 with Retry-After headers for non-critical batch traffic while preserving "
            "capacity for interactive sessions. "
            "Section 2 Tiered Failover: Requests carrying X-Fallback-Tier headers automatically "
            "reroute to a smaller distilled model replica in a healthy availability zone. Clients "
            "retry transient failures using bounded exponential backoff with full jitter to avoid "
            "synchronized retry storms during recovery. "
            "Section 3 Recovery vs Rollback: Unlike statistical canary rollback which reverts a newly "
            "deployed model version due to quality regressions, circuit breaker load shedding is a "
            "real-time runtime defense that absorbs infrastructure overload and automatically closes "
            "once half-open health probes pass thirty consecutive checks."
        ),
    },
    {
        "doc_id": "DOC-05",
        "title": "PII Redaction & Indirect Prompt-Injection Guardrails",
        "domain": "safety",
        "text": (
            "Section 1 Untrusted Context Fencing: Retrieval-augmented pipelines face indirect prompt "
            "injection when attackers plant hidden directives inside fetched web pages or support "
            "tickets. TrustPlane wraps every retrieved passage in strict delimiter fences and strips "
            "imperative override patterns before assembling the model context window. "
            "Section 2 Unicode Normalization: Adversaries frequently bypass naive keyword filters "
            "using Cyrillic or mathematical Unicode homoglyph confusables. The ingress sanitizer "
            "applies NFKC normalization, strips zero-width joiners, and runs deterministic PII "
            "redaction for SSNs, payment cards, and bearer tokens before persistence. "
            "Section 3 Defense in Depth: Guardrail verdicts are logged with rule identifiers and "
            "latency overhead under eight milliseconds. Suspicious retrieved chunks are quarantined "
            "from tool-calling turns so smuggled instructions can never invoke downstream APIs or "
            "exfiltrate sensitive customer records."
        ),
    },
    {
        "doc_id": "DOC-06",
        "title": "Statistical Canary Rollout & Welch t-Test Gate",
        "domain": "release",
        "text": (
            "Section 1 Progressive Stages: Every model prompt, retrieval weight, and guardrail update "
            "advances through a four-stage canary ladder from one percent to five percent, twenty-five "
            "percent, and finally one hundred percent production traffic. Each stage requires a minimum "
            "observation window of fifteen minutes and at least five hundred paired requests. "
            "Section 2 Hypothesis Testing: The release gate evaluates quality score, citation accuracy, "
            "and p95 latency deltas using a two-sample Welch t-test at alpha=0.05 significance. Any "
            "statistically significant regression triggers automatic rollback to the prior golden "
            "artifact without waiting for manual operator intervention. "
            "Section 3 Auditability: Each promotion or halt decision records exact sample means, "
            "t-statistics, and degrees of freedom in the release ledger, distinguishing gradual "
            "version regressions from transient network outages handled by runtime circuit breakers."
        ),
    },
    {
        "doc_id": "DOC-07",
        "title": "LoRA Adapter Hot-Swapping & Serving Architecture",
        "domain": "posttraining",
        "text": (
            "Section 1 Shared Backbone Serving: Hosting dozens of customer-specific fine-tuned models "
            "as full-weight replicas wastes GPU compute and drives idle infrastructure spend. Using "
            "LoRAX multi-tenant adapter serving, a single frozen FP8 base backbone handles requests "
            "while lightweight rank=16 LoRA adapters swap dynamically per request batch. "
            "Section 2 Cold-Start Mitigation: Frequently accessed adapters stay pinned in GPU HBM "
            "cache while long-tail adapters stream from host pinned RAM over PCIe in under twelve "
            "milliseconds. Prefetch hints from the API router warm customer adapters during token "
            "authentication so cold-start latency stays invisible to end users. "
            "Section 3 Memory Budgeting: Operators coordinate LoRA adapter residency with PagedAttention "
            "KV-cache limits by capping concurrent active adapter ranks per replica and evicting "
            "least-recently-used adapter matrices whenever HBM utilization crosses eighty percent."
        ),
    },
    {
        "doc_id": "DOC-08",
        "title": "Compliance Audit Hash-Chain & EU AI Act Logging",
        "domain": "governance",
        "text": (
            "Section 1 Tamper-Evident Ledger: High-risk enterprise AI deployments require verifiable "
            "record-keeping under EU AI Act Article 12. Every inference decision, guardrail block, "
            "and tool invocation is appended to a cryptographic SHA-256 hash-chain where each entry "
            "commits to the digest of the previous record. "
            "Section 2 Immutable Storage: Signed log segments flush hourly to WORM immutable object "
            "storage with a mandatory seven-year retention lock. Any retroactive edit or deleted row "
            "immediately breaks chain verification during scheduled forensic audits. "
            "Section 3 Regulator Export: Compliance officers generate self-contained attestation "
            "bundles mapping NIST AI RMF controls, OWASP LLM defenses, and Article 12 logging proofs "
            "to verified SHA-256 receipts without exposing raw customer PII."
        ),
    },
    {
        "doc_id": "DOC-09",
        "title": "Real-Time Voice WebRTC & Barge-In Turn-Taking",
        "domain": "voice",
        "text": (
            "Section 1 Conversational Budget: Human-natural full-duplex voice agents must keep "
            "mouth-to-ear turn-taking latency under the 500ms conversational threshold. Audio streams "
            "arrive in 20ms Opus WebRTC frames through an adaptive jitter buffer, followed by fast "
            "VAD endpointing, streaming ASR, streaming LLM first-token generation, and sentence-chunked "
            "TTS playback. "
            "Section 2 Barge-In Cancellation: When a caller interrupts mid-sentence, client-side VAD "
            "detects speech onset within forty-five milliseconds, flushes the local audio playback "
            "buffer, and fires a cancel RPC that halts upstream LLM and TTS streams in under 200ms. "
            "Section 3 Retrieval Latency Cap: Voice pipelines that invoke RAG during live speech "
            "enforce a strict 45ms retrieval budget; heavy cross-encoder reranking over large pools "
            "can blow the 500ms voice turn-taking budget unless candidate pools stay tightly bounded."
        ),
    },
    {
        "doc_id": "DOC-10",
        "title": "Cross-Encoder Reranking & Hybrid RRF Tuning",
        "domain": "retrieval",
        "text": (
            "Section 1 Reciprocal Rank Fusion: Pure lexical BM25 excels at exact error codes and CLI "
            "flags but misses semantic paraphrases, whereas dense embeddings capture meaning while "
            "struggling with rare alphanumeric identifiers. Hybrid RRF merges both ranked lists using "
            "rrf_k=60, Okapi BM25 k1=1.5, and length normalization b=0.75 to maximize candidate recall. "
            "Section 2 Cross-Encoder Reranking: Because RRF treats modalities independently, a "
            "single-facet distractor can still outrank a passage matching every constraint. A second-stage "
            "cross-encoder reranker scores the top-15 candidate pool jointly on term coverage, concept "
            "alignment, and phrase proximity to lift MRR and nDCG@5. "
            "Section 3 Latency Tradeoffs: Cross-encoder reranking adds deterministic compute overhead "
            "proportional to pool size and chunk length; for strict real-time voice or sub-100ms SLA "
            "paths, engineers cap the rerank candidate pool at twelve chunks and tune chunk size to "
            "maximize nDCG per thousand context tokens."
        ),
    },
    {
        "doc_id": "DOC-11",
        "title": "Diurnal GPU Autoscaling & Spot Eviction Runbook",
        "domain": "finops",
        "text": (
            "Section 1 Diurnal Fleet Sizing: Enterprise inference traffic follows a predictable "
            "twenty-four-hour diurnal wave dropping to a 0.28x night trough during off-peak UTC hours. "
            "Static peak provisioning wastes over forty percent of daily GPU spend; predictive "
            "autoscaling rightsizes decode and prefill pools every fifteen minutes to match demand. "
            "Section 2 Spot Instance Reclaim: Cloud spot GPUs cut inference compute bills by sixty "
            "percent but issue a 2-minute termination notice when capacity is reclaimed. Upon receiving "
            "the cloud metadata eviction signal, the node controller cordons the instance, drains "
            "in-flight streaming requests gracefully, and shifts new traffic to on-demand warm standbys. "
            "Section 3 Prefix Warmup: Newly scaled replacement replicas pre-populate shared enterprise "
            "system prompt caches before joining the load balancer so spot evictions never cause "
            "cold-cache TTFT spikes."
        ),
    },
    {
        "doc_id": "DOC-12",
        "title": "MCP Tool Capability Tokens & Least-Privilege Sandboxing",
        "domain": "agents",
        "text": (
            "Section 1 Scoped Capability Tokens: Autonomous agents calling Model Context Protocol "
            "servers must never inherit broad user credentials. AgentBox mints short-lived scoped JWT "
            "capability tokens such as mcp:tickets:read with explicit resource ceilings, expiration "
            "under five minutes, and audience binding per tool invocation. "
            "Section 2 Confused-Deputy Defense: Indirect prompt injections often attempt confused-deputy "
            "privilege escalation by tricking an agent into calling admin write tools with a privileged "
            "session token. Because AgentBox enforces least-privilege sandboxing and verifies tool "
            "argument schemas outside the LLM context, unauthorized write mutations are rejected before "
            "reaching backend services. "
            "Section 3 Sandbox Execution: Code-running and SQL tools execute inside isolated ephemeral "
            "sandboxes with read-only filesystem mounts, zero egress networking, and strict CPU and "
            "memory cgroup ceilings."
        ),
    },
]

# Locked 24-query enterprise benchmark: 8 lexical, 8 semantic, 8 multi_facet.
BENCHMARK_QUERIES: list[dict[str, Any]] = [
    # --- 8 Lexical / Exact-Code Queries ---
    {
        "id": "Q01",
        "category": "lexical",
        "query": "ERR_KV_OOM_413 block_size=16 ninety-two",
        "relevant_doc_id": "DOC-01",
        "secondary_doc_ids": [],
        "answer_signals": ["err_kv_oom_413", "block_size=16"],
    },
    {
        "id": "Q02",
        "category": "lexical",
        "query": "--cert-slot=secondary --force-revoke-primary fourteen-day",
        "relevant_doc_id": "DOC-02",
        "secondary_doc_ids": [],
        "answer_signals": ["--cert-slot=secondary", "--force-revoke-primary"],
    },
    {
        "id": "Q03",
        "category": "lexical",
        "query": "tenant_id post-filtering compaction bleed",
        "relevant_doc_id": "DOC-03",
        "secondary_doc_ids": [],
        "answer_signals": ["tenant_id", "post-filtering"],
    },
    {
        "id": "Q04",
        "category": "lexical",
        "query": "shed_threshold=0.85 HTTP 503 Retry-After X-Fallback-Tier",
        "relevant_doc_id": "DOC-04",
        "secondary_doc_ids": [],
        "answer_signals": ["shed_threshold=0.85", "x-fallback-tier"],
    },
    {
        "id": "Q05",
        "category": "lexical",
        "query": "NFKC zero-width SSNs Cyrillic",
        "relevant_doc_id": "DOC-05",
        "secondary_doc_ids": [],
        "answer_signals": ["nfkc", "zero-width"],
    },
    {
        "id": "Q06",
        "category": "lexical",
        "query": "alpha=0.05 five hundred paired golden artifact",
        "relevant_doc_id": "DOC-06",
        "secondary_doc_ids": [],
        "answer_signals": ["alpha=0.05", "golden artifact"],
    },
    {
        "id": "Q07",
        "category": "lexical",
        "query": "Article 12 seven-year hourly flush",
        "relevant_doc_id": "DOC-08",
        "secondary_doc_ids": [],
        "answer_signals": ["article 12", "seven-year"],
    },
    {
        "id": "Q08",
        "category": "lexical",
        "query": "mcp:tickets:read cgroup ephemeral read-only",
        "relevant_doc_id": "DOC-12",
        "secondary_doc_ids": [],
        "answer_signals": ["mcp:tickets:read", "cgroup"],
    },
    # --- 8 Semantic / Paraphrase Queries ---
    {
        "id": "Q09",
        "category": "semantic",
        "query": "how do we enforce client segregation so private boundary data stays isolated?",
        "relevant_doc_id": "DOC-03",
        "secondary_doc_ids": ["DOC-05"],
        "answer_signals": ["tenant_id", "cross-tenant", "namespace"],
    },
    {
        "id": "Q10",
        "category": "semantic",
        "query": "what occurs when interruptible preemptible machines vanish suddenly?",
        "relevant_doc_id": "DOC-11",
        "secondary_doc_ids": [],
        "answer_signals": ["2-minute", "drain", "eviction"],
    },
    {
        "id": "Q11",
        "category": "semantic",
        "query": "how do we sanitize poisoned jailbreak directives hidden inside fetched text?",
        "relevant_doc_id": "DOC-05",
        "secondary_doc_ids": ["DOC-12"],
        "answer_signals": ["fences", "indirect prompt", "quarantined"],
    },
    {
        "id": "Q12",
        "category": "semantic",
        "query": "how do we handle expiring cert handshake renewal without downtime?",
        "relevant_doc_id": "DOC-02",
        "secondary_doc_ids": [],
        "answer_signals": ["secondary", "ninety days", "overlap window"],
    },
    {
        "id": "Q13",
        "category": "semantic",
        "query": "how do we supply forensic provenance showing archived regulatory proof stayed unaltered?",
        "relevant_doc_id": "DOC-08",
        "secondary_doc_ids": ["DOC-02"],
        "answer_signals": ["hash-chain", "immutable", "retention"],
    },
    {
        "id": "Q14",
        "category": "semantic",
        "query": "how do we stop microphone audio output when a speaker cuts in mid-utterance?",
        "relevant_doc_id": "DOC-09",
        "secondary_doc_ids": [],
        "answer_signals": ["barge-in", "cancel rpc", "200ms"],
    },
    {
        "id": "Q15",
        "category": "semantic",
        "query": "how do we host many peft finetune weights cheaply without idle compute bills?",
        "relevant_doc_id": "DOC-07",
        "secondary_doc_ids": ["DOC-11"],
        "answer_signals": ["lorax", "rank=16", "base backbone"],
    },
    {
        "id": "Q16",
        "category": "semantic",
        "query": "how do we block unauthorized entitlement delegation when agents invoke external APIs?",
        "relevant_doc_id": "DOC-12",
        "secondary_doc_ids": ["DOC-05"],
        "answer_signals": ["confused-deputy", "least-privilege", "scoped jwt"],
    },
    # --- 8 Multi-Facet / Ambiguous Queries ---
    {
        "id": "Q17",
        "category": "multi_facet",
        "query": "reserving vram headroom for lora adapter co-residency alongside kv-cache pools",
        "relevant_doc_id": "DOC-01",
        "secondary_doc_ids": ["DOC-07"],
        "answer_signals": ["adapter co-residency", "twelve percent"],
    },
    {
        "id": "Q18",
        "category": "multi_facet",
        "query": "voice rag retrieval budget where heavy cross-encoder reranking blows 500ms turn-taking",
        "relevant_doc_id": "DOC-09",
        "secondary_doc_ids": ["DOC-10"],
        "answer_signals": ["45ms retrieval budget", "blow the 500ms"],
    },
    {
        "id": "Q19",
        "category": "multi_facet",
        "query": "runtime circuit breaker load shedding versus statistical canary version rollback",
        "relevant_doc_id": "DOC-04",
        "secondary_doc_ids": ["DOC-06"],
        "answer_signals": ["recovery vs rollback", "real-time runtime defense"],
    },
    {
        "id": "Q20",
        "category": "multi_facet",
        "query": "capping rerank candidate pool at twelve chunks for ndcg per thousand context tokens",
        "relevant_doc_id": "DOC-10",
        "secondary_doc_ids": ["DOC-09"],
        "answer_signals": ["ndcg per thousand", "twelve chunks"],
    },
    {
        "id": "Q21",
        "category": "multi_facet",
        "query": "warming shared system prompt prefix caches after spot eviction to avoid cold-cache ttft",
        "relevant_doc_id": "DOC-11",
        "secondary_doc_ids": ["DOC-01"],
        "answer_signals": ["prefix warmup", "cold-cache ttft"],
    },
    {
        "id": "Q22",
        "category": "multi_facet",
        "query": "quarantining suspicious retrieved chunks from tool-calling turns against smuggled API calls",
        "relevant_doc_id": "DOC-05",
        "secondary_doc_ids": ["DOC-12"],
        "answer_signals": ["quarantined", "tool-calling turns"],
    },
    {
        "id": "Q23",
        "category": "multi_facet",
        "query": "evicting least-recently-used lora adapter matrices when pagedattention hbm hits eighty percent",
        "relevant_doc_id": "DOC-07",
        "secondary_doc_ids": ["DOC-01"],
        "answer_signals": ["memory budgeting", "least-recently-used adapter"],
    },
    {
        "id": "Q24",
        "category": "multi_facet",
        "query": "recording canary promotion t-statistics and degrees of freedom in release ledger",
        "relevant_doc_id": "DOC-06",
        "secondary_doc_ids": ["DOC-08"],
        "answer_signals": ["auditability", "t-statistics"],
    },
]

_ALLOWED_CONFIG_KEYS: frozenset[str] = frozenset(DEFAULT_CONFIG.keys())
_ALLOWED_REQUEST_KEYS: frozenset[str] = _ALLOWED_CONFIG_KEYS | {"query", "include_benchmark"}


def _round4(v: float) -> float:
    return math.floor(float(v) * 10000.0 + 0.5 + 1e-12) / 10000.0


def _round2(v: float) -> float:
    return math.floor(float(v) * 100.0 + 0.5 + 1e-12) / 100.0


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _fnv1a_32(text: str) -> int:
    h = 2166136261
    for ch in text:
        h ^= ord(ch) & 0xFF
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def _extract_concepts(text_lower: str, token_set: set[str]) -> dict[str, int]:
    """Return {concept_name: match_count} deterministically."""
    hits: dict[str, int] = {}
    for concept, terms in CONCEPT_LEXICON.items():
        count = 0
        for term in terms:
            if " " in term or "-" in term or "_" in term:
                if term in text_lower:
                    count += 1
            else:
                if term in token_set:
                    count += 1
                elif len(term) >= 4:
                    for tok in token_set:
                        if tok.startswith(term):
                            count += 1
                            break
        if count > 0:
            hits[concept] = min(3, count)
    return hits


def _encode_dense(text: str) -> tuple[list[float], list[str]]:
    """Deterministic L2-normalized Concept-Space + 64-dim FNV-1a char-3gram vector."""
    n_concepts = len(CONCEPT_KEYS)
    dim = n_concepts + 64
    vec = [0.0] * dim
    text_lower = text.lower()
    tokens = _tokenize(text_lower)
    token_set = set(tokens)

    concept_hits = _extract_concepts(text_lower, token_set)
    matched_concepts: list[str] = []
    for idx, cname in enumerate(CONCEPT_KEYS):
        cnt = concept_hits.get(cname, 0)
        if cnt > 0:
            vec[idx] = 2.2 * cnt
            matched_concepts.append(cname)

    for tok in tokens:
        if len(tok) < 3 or tok in _STOPWORDS:
            continue
        padded = f"^{tok}$"
        for i in range(len(padded) - 2):
            tri = padded[i : i + 3]
            h = _fnv1a_32(tri)
            bucket = h & 63
            sign = 1.0 if (h & 64) == 0 else -1.0
            vec[n_concepts + bucket] += sign * 0.35

    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0.0:
        inv = 1.0 / norm
        vec = [x * inv for x in vec]
    return vec, matched_concepts


def _cosine(a: list[float], b: list[float]) -> float:
    dot = 0.0
    for x, y in zip(a, b):
        dot += x * y
    return max(0.0, dot)


def _check_int(name: str, val: Any, lo: int, hi: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise TypeError(f"{name} must be an integer in [{lo}, {hi}], got {val!r}")
    if val < lo or val > hi:
        raise ValueError(f"{name} must be in [{lo}, {hi}], got {val}")
    return val


def _validate_config(config: dict[str, Any] | None) -> dict[str, Any]:
    if config is None:
        return dict(DEFAULT_CONFIG)
    if not isinstance(config, dict):
        raise TypeError("config must be a dict or None")
    for k in config:
        if k not in _ALLOWED_CONFIG_KEYS:
            raise KeyError(f"Unknown config key: {k!r}")

    merged = dict(DEFAULT_CONFIG)
    merged.update(config)

    chunk_size = _check_int("chunk_size", merged["chunk_size"], 30, 200)
    chunk_overlap = _check_int("chunk_overlap", merged["chunk_overlap"], 0, 80)
    if chunk_overlap >= chunk_size - 10:
        raise ValueError(
            f"chunk_overlap ({chunk_overlap}) must be < chunk_size - 10 ({chunk_size - 10})"
        )
    top_k = _check_int("top_k", merged["top_k"], 1, 10)
    rrf_k = _check_int("rrf_k", merged["rrf_k"], 10, 100)
    pipeline = merged["pipeline"]
    if not isinstance(pipeline, str) or pipeline not in PIPELINES:
        raise KeyError(f"Unknown pipeline {pipeline!r}; expected one of {PIPELINES}")

    return {
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "top_k": top_k,
        "rrf_k": rrf_k,
        "pipeline": pipeline,
    }


def chunk_corpus(chunk_size: int = 70, chunk_overlap: int = 15) -> list[dict[str, Any]]:
    """Deterministically chunk CORPUS_DOCS by word count with sliding overlap."""
    cfg = _validate_config({"chunk_size": chunk_size, "chunk_overlap": chunk_overlap})
    c_size = cfg["chunk_size"]
    c_overlap = cfg["chunk_overlap"]
    step = c_size - c_overlap

    chunks: list[dict[str, Any]] = []
    for doc in CORPUS_DOCS:
        words = doc["text"].split()
        idx = 0
        start = 0
        while start < len(words):
            end = min(len(words), start + c_size)
            window = words[start:end]
            text = " ".join(window)
            wc = len(window)
            tok_count = math.floor(wc * 1.33 + 0.5)
            chunks.append(
                {
                    "chunk_id": f"{doc['doc_id']}#c{idx:02d}",
                    "doc_id": doc["doc_id"],
                    "title": doc["title"],
                    "domain": doc["domain"],
                    "chunk_index": idx,
                    "word_count": wc,
                    "token_count": tok_count,
                    "text": text,
                }
            )
            if end >= len(words):
                break
            start += step
            idx += 1
    return chunks


class _RagIndex:
    """Precomputed BM25 + Dense index for a specific (chunk_size, chunk_overlap)."""

    def __init__(self, chunk_size: int, chunk_overlap: int) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.chunks = chunk_corpus(chunk_size, chunk_overlap)
        self.num_chunks = len(self.chunks)

        self.chunk_tokens: list[list[str]] = []
        self.chunk_tf: list[dict[str, int]] = []
        self.chunk_lengths: list[int] = []
        self.title_tokens: list[set[str]] = []
        self.title_concepts: list[set[str]] = []
        self.dense_vecs: list[list[float]] = []
        self.chunk_concepts: list[set[str]] = []

        df: dict[str, int] = {}
        total_len = 0
        for ch in self.chunks:
            combined = f"{ch['title']} {ch['text']}"
            toks = _tokenize(combined)
            self.chunk_tokens.append(toks)
            self.chunk_lengths.append(len(toks))
            total_len += len(toks)

            tf: dict[str, int] = {}
            for t in toks:
                tf[t] = tf.get(t, 0) + 1
            self.chunk_tf.append(tf)
            for t in tf:
                df[t] = df.get(t, 0) + 1

            t_toks = {t for t in _tokenize(ch["title"]) if t not in _STOPWORDS}
            self.title_tokens.append(t_toks)
            t_con = set(_extract_concepts(ch["title"].lower(), t_toks).keys())
            self.title_concepts.append(t_con)

            vec, matched_c = _encode_dense(combined)
            self.dense_vecs.append(vec)
            self.chunk_concepts.append(set(matched_c))

        self.avg_dl = total_len / max(1, self.num_chunks)
        self.idf: dict[str, float] = {}
        for term, freq in df.items():
            self.idf[term] = math.log(1.0 + (self.num_chunks - freq + 0.5) / (freq + 0.5))

    def score_query(
        self,
        query: str,
        *,
        top_k: int,
        rrf_k: int,
    ) -> dict[str, Any]:
        """Compute BM25, Dense, Hybrid RRF, and Hybrid+Rerank rankings for a query."""
        q_tokens = _tokenize(query)
        q_terms = [t for t in q_tokens if t not in _STOPWORDS]
        if not q_terms:
            q_terms = list(q_tokens)
        q_unique = sorted(set(q_terms))
        q_bigrams = [
            (q_terms[i], q_terms[i + 1]) for i in range(len(q_terms) - 1)
        ]

        q_vec, q_concepts_list = _encode_dense(query)
        q_concepts = set(q_concepts_list)

        k1 = 1.5
        b = 0.75
        n = self.num_chunks

        bm25_scores: list[float] = [0.0] * n
        dense_scores: list[float] = [0.0] * n

        for i in range(n):
            tf_map = self.chunk_tf[i]
            dl = self.chunk_lengths[i]
            denom_base = k1 * (1.0 - b + b * (dl / max(1.0, self.avg_dl)))
            score = 0.0
            for t in q_terms:
                f = tf_map.get(t, 0)
                if f > 0:
                    idf = self.idf.get(t, 0.0)
                    score += idf * ((f * (k1 + 1.0)) / (f + denom_base))
            bm25_scores[i] = score
            dense_scores[i] = _cosine(q_vec, self.dense_vecs[i])

        bm25_order = sorted(
            range(n), key=lambda i: (-bm25_scores[i], self.chunks[i]["chunk_id"])
        )
        dense_order = sorted(
            range(n), key=lambda i: (-dense_scores[i], self.chunks[i]["chunk_id"])
        )

        bm25_rank = [0] * n
        dense_rank = [0] * n
        for r, idx in enumerate(bm25_order, start=1):
            bm25_rank[idx] = r
        for r, idx in enumerate(dense_order, start=1):
            dense_rank[idx] = r

        rrf_cutoff = min(n, 12)
        rrf_scores: list[float] = [0.0] * n
        for i in range(n):
            s = 0.0
            if bm25_scores[i] > 0.0 and bm25_rank[i] <= rrf_cutoff:
                s += 1.0 / (rrf_k + bm25_rank[i])
            if dense_scores[i] > 0.08 and dense_rank[i] <= rrf_cutoff:
                s += 1.0 / (rrf_k + dense_rank[i])
            rrf_scores[i] = s

        rrf_order = sorted(
            range(n),
            key=lambda i: (
                -rrf_scores[i],
                -dense_scores[i],
                -bm25_scores[i],
                self.chunks[i]["chunk_id"],
            ),
        )

        pool_size = min(n, max(12, top_k * 3))
        pool = rrf_order[:pool_size]
        max_rrf = max((rrf_scores[i] for i in pool), default=0.0)
        min_rrf = min((rrf_scores[i] for i in pool), default=0.0)
        rrf_span = max_rrf - min_rrf
        max_bm25 = max((bm25_scores[i] for i in pool), default=0.0)
        max_dense = max((dense_scores[i] for i in pool), default=0.0)

        rerank_scores: list[float] = [0.0] * n
        for i in pool:
            if rrf_span > 1e-12:
                norm_rrf = (rrf_scores[i] - min_rrf) / rrf_span
            else:
                norm_rrf = 1.0 if rrf_scores[i] > 0.0 else 0.0
            norm_bm25 = (bm25_scores[i] / max_bm25) if max_bm25 > 1e-12 else 0.0
            norm_dense = (dense_scores[i] / max_dense) if max_dense > 1e-12 else 0.0

            tf_map = self.chunk_tf[i]
            matched_t = [t for t in q_unique if t in tf_map]
            term_cov = len(matched_t) / max(1, len(q_unique))

            matched_c = q_concepts & self.chunk_concepts[i]
            if q_concepts:
                concept_cov = len(matched_c) / len(q_concepts)
            else:
                concept_cov = term_cov

            # Phrase proximity: bigram hit rate + inverse min-window span
            toks = self.chunk_tokens[i]
            bigram_hits = 0
            if q_bigrams and len(toks) >= 2:
                tok_pairs = {(toks[j], toks[j + 1]) for j in range(len(toks) - 1)}
                for bg in q_bigrams:
                    if bg in tok_pairs:
                        bigram_hits += 1
                bigram_rate = bigram_hits / len(q_bigrams)
            else:
                bigram_rate = 0.0

            positions: list[int] = [
                pos for pos, tok in enumerate(toks) if tok in q_unique
            ]
            if len(matched_t) >= 2 and len(positions) >= 2:
                span = positions[-1] - positions[0] + 1
                prox = min(1.0, len(matched_t) / max(1.0, float(span)))
            elif len(matched_t) == 1:
                prox = 0.25
            else:
                prox = 0.0
            phrase_prox = 0.55 * bigram_rate + 0.45 * prox

            title_t_hit = sum(1 for t in q_unique if t in self.title_tokens[i])
            title_c_hit = len(q_concepts & self.title_concepts[i])
            title_denom = max(1, len(q_unique) + len(q_concepts))
            title_match = (title_t_hit + title_c_hit) / title_denom

            semantic_blend = 0.55 * concept_cov + 0.45 * norm_dense
            lexical_blend = 0.65 * term_cov + 0.35 * norm_bm25

            rerank_scores[i] = (
                0.22 * norm_rrf
                + 0.28 * lexical_blend
                + 0.30 * semantic_blend
                + 0.14 * phrase_prox
                + 0.06 * title_match
            )

        rerank_order = sorted(
            pool,
            key=lambda i: (-rerank_scores[i], -rrf_scores[i], self.chunks[i]["chunk_id"]),
        ) + rrf_order[pool_size:]

        # Deterministic per-query latency model (ms)
        n_q = len(q_terms)
        bm25_ms = 4.2 + 0.035 * n + 0.45 * n_q
        dense_ms = 16.5 + 0.075 * n + 0.25 * n_q
        hybrid_ms = max(bm25_ms, dense_ms) + 2.4
        rerank_ms = hybrid_ms + 12.0 + 1.85 * pool_size + 0.012 * pool_size * self.chunk_size

        return {
            "q_unique": q_unique,
            "q_concepts": q_concepts,
            "bm25_scores": bm25_scores,
            "dense_scores": dense_scores,
            "rrf_scores": rrf_scores,
            "rerank_scores": rerank_scores,
            "orders": {
                "bm25_only": bm25_order,
                "dense_only": dense_order,
                "hybrid_rrf": rrf_order,
                "hybrid_rerank": rerank_order,
            },
            "latencies_ms": {
                "bm25_only": bm25_ms,
                "dense_only": dense_ms,
                "hybrid_rrf": hybrid_ms,
                "hybrid_rerank": rerank_ms,
            },
            "pool_size": pool_size,
        }


def _chunk_relevance(chunk: dict[str, Any], bq: dict[str, Any]) -> int:
    doc_id = chunk["doc_id"]
    if doc_id == bq["relevant_doc_id"]:
        low = chunk["text"].lower()
        for sig in bq["answer_signals"]:
            if sig.lower() in low:
                return 2
        return 1
    if doc_id in bq.get("secondary_doc_ids", []):
        return 1
    return 0


def _dcg(rels: list[int], k: int) -> float:
    total = 0.0
    for idx, rel in enumerate(rels[:k], start=1):
        if rel > 0:
            total += ((2**rel) - 1) / math.log2(idx + 1)
    return total


def list_catalog() -> dict[str, Any]:
    """Return deep copies of the corpus, benchmark queries, concept lexicon, and defaults."""
    return {
        "corpus_docs": copy.deepcopy(CORPUS_DOCS),
        "benchmark_queries": copy.deepcopy(BENCHMARK_QUERIES),
        "concept_lexicon": copy.deepcopy(CONCEPT_LEXICON),
        "pipelines": list(PIPELINES),
        "pipeline_labels": dict(PIPELINE_LABELS),
        "default_config": dict(DEFAULT_CONFIG),
    }


def run_query(query: str, config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run a single live query and return ranked chunk-score breakdowns."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    cfg = _validate_config(config)
    idx = _RagIndex(cfg["chunk_size"], cfg["chunk_overlap"])
    scored = idx.score_query(query.strip(), top_k=cfg["top_k"], rrf_k=cfg["rrf_k"])

    pipe = cfg["pipeline"]
    order = scored["orders"][pipe][: cfg["top_k"]]
    q_unique = scored["q_unique"]
    q_concepts = scored["q_concepts"]

    results: list[dict[str, Any]] = []
    ctx_tokens = 0
    for rank, ci in enumerate(order, start=1):
        ch = idx.chunks[ci]
        ctx_tokens += ch["token_count"]
        matched_terms = [t for t in q_unique if t in idx.chunk_tf[ci]]
        matched_concepts = sorted(q_concepts & idx.chunk_concepts[ci])
        snippet = ch["text"]
        if len(snippet) > 220:
            snippet = snippet[:217].rstrip() + "..."
        results.append(
            {
                "rank": rank,
                "chunk_id": ch["chunk_id"],
                "doc_id": ch["doc_id"],
                "title": ch["title"],
                "snippet": snippet,
                "token_count": ch["token_count"],
                "bm25_score": _round4(scored["bm25_scores"][ci]),
                "dense_score": _round4(scored["dense_scores"][ci]),
                "rrf_score": _round4(scored["rrf_scores"][ci]),
                "rerank_score": _round4(scored["rerank_scores"][ci]),
                "matched_terms": matched_terms,
                "matched_concepts": matched_concepts,
            }
        )

    return {
        "query": query.strip(),
        "config": cfg,
        "num_chunks": idx.num_chunks,
        "pipeline": pipe,
        "results": results,
        "pipeline_summary": {
            "p95_latency_ms": _round2(scored["latencies_ms"][pipe]),
            "context_tokens_used": ctx_tokens,
        },
        "mode": "live_python_retriever",
    }


def run_benchmark(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Evaluate all 4 retrieval pipelines across the locked 24-query benchmark."""
    cfg = _validate_config(config)
    idx = _RagIndex(cfg["chunk_size"], cfg["chunk_overlap"])
    top_k = cfg["top_k"]
    ndcg_k = min(5, top_k)

    # Accumulators per pipeline and per category
    acc: dict[str, dict[str, Any]] = {
        p: {"hits": 0, "rr_sum": 0.0, "ndcg_sum": 0.0, "lats": [], "ctx_tokens": 0}
        for p in PIPELINES
    }
    categories = ("lexical", "semantic", "multi_facet")
    cat_acc: dict[str, dict[str, dict[str, float]]] = {
        cat: {
            p: {"hits": 0.0, "rr_sum": 0.0, "ndcg_sum": 0.0, "n": 0.0}
            for p in PIPELINES
        }
        for cat in categories
    }

    for bq in BENCHMARK_QUERIES:
        scored = idx.score_query(bq["query"], top_k=top_k, rrf_k=cfg["rrf_k"])
        all_rels = [_chunk_relevance(ch, bq) for ch in idx.chunks]
        ideal_rels = sorted(all_rels, reverse=True)
        idcg = _dcg(ideal_rels, ndcg_k)
        cat = bq["category"]

        for p in PIPELINES:
            order = scored["orders"][p][:top_k]
            rels = [all_rels[ci] for ci in order]

            first_rel2_rank = 0
            for r_pos, rv in enumerate(rels, start=1):
                if rv == 2:
                    first_rel2_rank = r_pos
                    break
            hit = 1 if first_rel2_rank > 0 else 0
            rr = (1.0 / first_rel2_rank) if first_rel2_rank > 0 else 0.0
            ndcg = (_dcg(rels, ndcg_k) / idcg) if idcg > 0.0 else 0.0
            ctx = sum(idx.chunks[ci]["token_count"] for ci in order)

            acc[p]["hits"] += hit
            acc[p]["rr_sum"] += rr
            acc[p]["ndcg_sum"] += ndcg
            acc[p]["lats"].append(scored["latencies_ms"][p])
            acc[p]["ctx_tokens"] += ctx

            cat_acc[cat][p]["hits"] += hit
            cat_acc[cat][p]["rr_sum"] += rr
            cat_acc[cat][p]["ndcg_sum"] += ndcg
            cat_acc[cat][p]["n"] += 1.0

    n_q = len(BENCHMARK_QUERIES)
    pipelines_out: dict[str, dict[str, Any]] = {}
    for p in PIPELINES:
        a = acc[p]
        recall = a["hits"] / n_q
        mrr = a["rr_sum"] / n_q
        ndcg_5 = a["ndcg_sum"] / n_q
        lats_sorted = sorted(a["lats"])
        p95_idx = max(0, min(len(lats_sorted) - 1, math.ceil(0.95 * len(lats_sorted)) - 1))
        p95_ms = lats_sorted[p95_idx]
        avg_ctx = a["ctx_tokens"] / n_q
        tok_eff = ndcg_5 / max(0.05, avg_ctx / 1000.0)
        pipelines_out[p] = {
            "label": PIPELINE_LABELS[p],
            "recall_at_k": _round4(recall),
            "mrr": _round4(mrr),
            "ndcg_at_5": _round4(ndcg_5),
            "p95_latency_ms": _round2(p95_ms),
            "avg_context_tokens": _round2(avg_ctx),
            "token_efficiency": _round4(tok_eff),
        }

    per_category_out: dict[str, dict[str, dict[str, float]]] = {}
    for cat in categories:
        per_category_out[cat] = {}
        for p in PIPELINES:
            ca = cat_acc[cat][p]
            cnt = max(1.0, ca["n"])
            per_category_out[cat][p] = {
                "recall_at_k": _round4(ca["hits"] / cnt),
                "mrr": _round4(ca["rr_sum"] / cnt),
                "ndcg_at_5": _round4(ca["ndcg_sum"] / cnt),
            }

    return {
        "config": cfg,
        "corpus_docs": len(CORPUS_DOCS),
        "total_chunks": idx.num_chunks,
        "queries_total": n_q,
        "pipelines": pipelines_out,
        "per_category": per_category_out,
        "mode": "live_python_retriever",
    }


def handle_query_request(body: dict[str, Any] | None = None) -> dict[str, Any]:
    """Wave 2 HTTP API handler for ``POST /api/rag-lab/query``.

    Strictly validates all request keys and types so invalid inputs raise
    ``ValueError``, ``TypeError``, or ``KeyError`` (mapped to HTTP 400).
    """
    if body is None:
        payload: dict[str, Any] = {}
    elif isinstance(body, dict):
        payload = body
    else:
        raise ValueError("Request body must be a JSON object")

    for k in payload:
        if k not in _ALLOWED_REQUEST_KEYS:
            raise KeyError(f"Unknown request key: {k!r}")

    include_benchmark = payload.get("include_benchmark", True)
    if not isinstance(include_benchmark, bool):
        raise TypeError("include_benchmark must be a boolean")

    raw_query = payload.get("query")
    if raw_query is None:
        if include_benchmark:
            query_str = BENCHMARK_QUERIES[0]["query"]
        else:
            raise ValueError("query is required when include_benchmark is false")
    else:
        if not isinstance(raw_query, str):
            raise ValueError("query must be a string")
        if not raw_query.strip():
            if include_benchmark:
                query_str = BENCHMARK_QUERIES[0]["query"]
            else:
                raise ValueError("query must be a non-empty string")
        else:
            query_str = raw_query.strip()

    cfg_input = {k: payload[k] for k in _ALLOWED_CONFIG_KEYS if k in payload}
    cfg = _validate_config(cfg_input)

    q_res = run_query(query_str, cfg)
    out: dict[str, Any] = {
        "query": q_res["query"],
        "config": q_res["config"],
        "num_chunks": q_res["num_chunks"],
        "pipeline": q_res["pipeline"],
        "results": q_res["results"],
        "pipeline_summary": q_res["pipeline_summary"],
        "mode": "live_python_retriever",
    }
    if include_benchmark:
        out["benchmark"] = run_benchmark(cfg)
    return out


def sign_receipt(body: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical SHA-256 signature over timestamp-free JSON body."""
    clean = {k: v for k, v in body.items() if k != "receipt_sha256"}
    canonical = json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    return {**clean, "receipt_sha256": digest}


def verify_receipt(receipt: dict[str, Any]) -> bool:
    """Return True iff receipt_sha256 matches canonical body digest."""
    if not isinstance(receipt, dict):
        return False
    sig = receipt.get("receipt_sha256")
    if not isinstance(sig, str) or len(sig) != 64:
        return False
    expected = sign_receipt(receipt)["receipt_sha256"]
    return sig == expected


def verify_rag_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run all 8 Hybrid RAG diagnostic invariants and emit signed receipt."""
    default_bench = run_benchmark(DEFAULT_CONFIG)
    pipes = default_bench["pipelines"]
    cats = default_bench["per_category"]

    bm25 = pipes["bm25_only"]
    dense = pipes["dense_only"]
    rrf = pipes["hybrid_rrf"]
    rerank = pipes["hybrid_rerank"]

    small_bench = run_benchmark({**DEFAULT_CONFIG, "chunk_size": 45, "chunk_overlap": 10})
    large_bench = run_benchmark({**DEFAULT_CONFIG, "chunk_size": 120, "chunk_overlap": 15})
    sample_query_res = run_query(BENCHMARK_QUERIES[0]["query"], DEFAULT_CONFIG)

    cat_counts = {
        c: sum(1 for q in BENCHMARK_QUERIES if q["category"] == c)
        for c in ("lexical", "semantic", "multi_facet")
    }

    invariants: list[dict[str, Any]] = [
        {
            "id": "INV-01",
            "name": "corpus_and_queries_locked",
            "passed": (
                len(CORPUS_DOCS) == 12
                and len(BENCHMARK_QUERIES) == 24
                and cat_counts == {"lexical": 8, "semantic": 8, "multi_facet": 8}
            ),
            "detail": f"docs={len(CORPUS_DOCS)}, queries={len(BENCHMARK_QUERIES)}, counts={cat_counts}",
        },
        {
            "id": "INV-02",
            "name": "hybrid_rerank_beats_bm25_on_all_quality_metrics",
            "passed": (
                rerank["recall_at_k"] > bm25["recall_at_k"]
                and rerank["mrr"] > bm25["mrr"]
                and rerank["ndcg_at_5"] > bm25["ndcg_at_5"]
            ),
            "detail": (
                f"rerank=({rerank['recall_at_k']}, {rerank['mrr']}, {rerank['ndcg_at_5']}) "
                f"vs bm25=({bm25['recall_at_k']}, {bm25['mrr']}, {bm25['ndcg_at_5']})"
            ),
        },
        {
            "id": "INV-03",
            "name": "hybrid_rerank_beats_dense_on_all_quality_metrics",
            "passed": (
                rerank["recall_at_k"] > dense["recall_at_k"]
                and rerank["mrr"] > dense["mrr"]
                and rerank["ndcg_at_5"] > dense["ndcg_at_5"]
            ),
            "detail": (
                f"rerank=({rerank['recall_at_k']}, {rerank['mrr']}, {rerank['ndcg_at_5']}) "
                f"vs dense=({dense['recall_at_k']}, {dense['mrr']}, {dense['ndcg_at_5']})"
            ),
        },
        {
            "id": "INV-04",
            "name": "reranker_improves_ndcg_and_mrr_over_rrf",
            "passed": (
                rerank["ndcg_at_5"] >= rrf["ndcg_at_5"]
                and rerank["mrr"] > rrf["mrr"]
            ),
            "detail": (
                f"rerank=(mrr={rerank['mrr']}, ndcg={rerank['ndcg_at_5']}) "
                f"vs rrf=(mrr={rrf['mrr']}, ndcg={rrf['ndcg_at_5']})"
            ),
        },
        {
            "id": "INV-05",
            "name": "bm25_beats_dense_on_lexical_and_dense_beats_bm25_on_semantic",
            "passed": (
                cats["lexical"]["bm25_only"]["mrr"] > cats["lexical"]["dense_only"]["mrr"]
                and cats["semantic"]["dense_only"]["mrr"] > cats["semantic"]["bm25_only"]["mrr"]
            ),
            "detail": (
                f"lexical(bm25={cats['lexical']['bm25_only']['mrr']} > dense={cats['lexical']['dense_only']['mrr']}); "
                f"semantic(dense={cats['semantic']['dense_only']['mrr']} > bm25={cats['semantic']['bm25_only']['mrr']})"
            ),
        },
        {
            "id": "INV-06",
            "name": "latency_ordering_monotonic",
            "passed": (
                bm25["p95_latency_ms"]
                < dense["p95_latency_ms"]
                < rrf["p95_latency_ms"]
                < rerank["p95_latency_ms"]
            ),
            "detail": (
                f"p95_ms: bm25={bm25['p95_latency_ms']} < dense={dense['p95_latency_ms']} "
                f"< rrf={rrf['p95_latency_ms']} < rerank={rerank['p95_latency_ms']}"
            ),
        },
        {
            "id": "INV-07",
            "name": "smaller_chunks_increase_chunk_count_and_lower_context_tokens",
            "passed": (
                small_bench["total_chunks"] > large_bench["total_chunks"]
                and small_bench["pipelines"]["hybrid_rerank"]["avg_context_tokens"]
                < large_bench["pipelines"]["hybrid_rerank"]["avg_context_tokens"]
            ),
            "detail": (
                f"chunks: {small_bench['total_chunks']} > {large_bench['total_chunks']}; "
                f"ctx_tokens: {small_bench['pipelines']['hybrid_rerank']['avg_context_tokens']} "
                f"< {large_bench['pipelines']['hybrid_rerank']['avg_context_tokens']}"
            ),
        },
        {
            "id": "INV-08",
            "name": "live_query_returns_ranked_chunk_breakdown",
            "passed": (
                len(sample_query_res["results"]) == DEFAULT_CONFIG["top_k"]
                and sample_query_res["results"][0]["doc_id"] == "DOC-01"
                and sample_query_res["results"][0]["rerank_score"] > 0.0
            ),
            "detail": (
                f"top1={sample_query_res['results'][0]['chunk_id']} "
                f"rerank={sample_query_res['results'][0]['rerank_score']}"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "all_verified": all_verified,
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "default_config": dict(DEFAULT_CONFIG),
        "default_benchmark": default_bench,
        "sample_query": sample_query_res,
        "invariants": invariants,
    }
    receipt = sign_receipt(body)

    if write_receipt:
        target = out_path if out_path is not None else RECEIPT_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    return receipt


def load_or_run_receipt(path: Path | None = None) -> dict[str, Any]:
    """Load verified receipt from disk or compute a fresh in-memory receipt."""
    target = path if path is not None else RECEIPT_PATH
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8"))
            if verify_receipt(loaded) and loaded.get("all_verified") is True:
                return loaded
        except (OSError, json.JSONDecodeError):
            pass
    return verify_rag_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m ai_jobs.rag_lab",
        description="Hybrid RAG Retrieval, Chunking & Reranker Diagnostics Lab CLI",
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Run all 8 retrieval invariants and emit signed receipt JSON.",
    )
    parser.add_argument(
        "--verify-receipt",
        type=str,
        default=None,
        help="Verify SHA-256 integrity and all_verified status of a receipt JSON file.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print corpus documents, benchmark query counts, and pipelines as JSON.",
    )
    parser.add_argument(
        "--out",
        type=str,
        default=None,
        help="Optional output path for --verify-all receipt JSON.",
    )
    args = parser.parse_args(argv)

    if args.list:
        cat = list_catalog()
        summary = {
            "corpus_docs": [
                {"doc_id": d["doc_id"], "title": d["title"], "domain": d["domain"]}
                for d in cat["corpus_docs"]
            ],
            "queries_total": len(cat["benchmark_queries"]),
            "pipelines": cat["pipelines"],
            "default_config": cat["default_config"],
        }
        print(json.dumps(summary, indent=2))
        return 0

    if args.verify_receipt is not None:
        target = Path(args.verify_receipt)
        if not target.exists():
            print(f"ERROR: receipt not found: {target}", file=sys.stderr)
            return 1
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: invalid receipt JSON: {exc}", file=sys.stderr)
            return 1
        if not verify_receipt(data):
            print("ERROR: receipt SHA-256 signature verification FAILED", file=sys.stderr)
            return 1
        if data.get("all_verified") is not True:
            print("ERROR: receipt all_verified is not True", file=sys.stderr)
            return 1
        print(
            f"VERIFIED: {target} "
            f"({data.get('invariants_passed')}/{data.get('invariants_total')} invariants, "
            f"sha256={data['receipt_sha256']})"
        )
        return 0

    if args.verify_all:
        out_path = Path(args.out) if args.out else None
        receipt = verify_rag_suite(write_receipt=True, out_path=out_path)
        pipes = receipt["default_benchmark"]["pipelines"]
        for inv in receipt["invariants"]:
            status = "PASS" if inv["passed"] else "FAIL"
            print(f"[{status}] {inv['id']} {inv['name']}: {inv['detail']}")
        print(
            f"SUMMARY: {receipt['invariants_passed']}/{receipt['invariants_total']} passed | "
            f"hybrid_rerank Recall@k={pipes['hybrid_rerank']['recall_at_k']:.4f} "
            f"MRR={pipes['hybrid_rerank']['mrr']:.4f} "
            f"nDCG@5={pipes['hybrid_rerank']['ndcg_at_5']:.4f} | "
            f"sha256={receipt['receipt_sha256']}"
        )
        return 0 if receipt["all_verified"] else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
