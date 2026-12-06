"""Role-to-Proof Gap Engine & Career OS.

Compares any pasted AI Engineer job description against the 389-company /
3,341-posting canonical SQLite corpus (`data/canonical/expansion.sqlite`) and
the cryptographically verified `PROOF_PASSPORT.json` to emit:
1. A market-weighted Skill Gap Matrix (`verified` vs `gap` skills with real
   corpus company counts and market share percentages).
2. A deterministic 14-day Debugging-Lab (`lab01`–`lab10`) + War-Room
   (`P1-01`–`P1-08`) sprint plan.
3. A tailored resume linked to exact `PROOF_PASSPORT.json` SHA-256 and
   Merkle-root receipts.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ai_jobs.canonical_store import DEFAULT_DB_PATH, TAXONOMY_BY_ID, classify_theme
from ai_jobs.market_pulse import DEFAULT_PANEL_PATH
from ai_jobs.proof_passport import PASSPORT_PATH, REPO_ROOT, verify_passport
from ai_jobs.war_room import INCIDENTS as WAR_ROOM_INCIDENTS
from labs.grade import LABS as DEBUGGING_LABS

CONTRACT_VERSION = "ai-jobs.career-os.v1"
MANIFEST_PATH = REPO_ROOT / "factory/manifest.json"
MAX_JD_CHARS = 64_000


@dataclass(frozen=True)
class SkillSpec:
    skill_id: str
    label: str
    category: str
    theme_id: str
    keywords: tuple[str, ...]
    lab_id: str
    war_room_id: str
    packages: tuple[str, ...]
    products: tuple[str, ...]
    resume_bullet: str


SKILL_TAXONOMY: tuple[SkillSpec, ...] = (
    SkillSpec(
        skill_id="vllm_inference_serving",
        label="LLM Inference Serving & Batching (vLLM / TensorRT-LLM)",
        category="Inference & Serving",
        theme_id="T04",
        keywords=("vllm", "tensorrt", "inference", "serving", "throughput", "continuous batching", "triton", "sglang", "gpu"),
        lab_id="lab04",
        war_room_id="P1-01",
        packages=("batch-slo-sim", "routing-fallback-sim"),
        products=("inferlens",),
        resume_bullet="Engineered deterministic LLM inference serving, continuous batching SLOs, and primary/fallback circuit breakers verified via InferLens and lab04.",
    ),
    SkillSpec(
        skill_id="kv_cache_memory",
        label="KV-Cache & GPU Memory Planning",
        category="Inference & Serving",
        theme_id="T04",
        keywords=("kv-cache", "kv cache", "pagedattention", "oom", "memory bandwidth", "quantization", "fp8", "int4", "context length"),
        lab_id="lab04",
        war_room_id="P1-01",
        packages=("kv-cache-planner", "batch-slo-sim"),
        products=("inferlens",),
        resume_bullet="Built 70B-scale KV-cache memory planning and OOM-prevention admission budgets verified on 32k-context workloads in lab04.",
    ),
    SkillSpec(
        skill_id="rag_hybrid_retrieval",
        label="Hybrid RAG Retrieval & Freshness Provenance",
        category="Retrieval & Data",
        theme_id="T02",
        keywords=("rag", "retrieval", "bm25", "vector", "embedding", "hybrid search", "chunking", "knowledge base", "rerank"),
        lab_id="lab02",
        war_room_id="P1-06",
        packages=("chunk-provenance", "hybrid-rag-eval"),
        products=("vericite", "dataforge"),
        resume_bullet="Architected hybrid BM25 + dense retrieval with chunk-level freshness provenance to prevent stale policy leaks (verified in lab02 and VeriCite).",
    ),
    SkillSpec(
        skill_id="citation_grounding",
        label="Citation Verification & Hallucination Abstention",
        category="Retrieval & Data",
        theme_id="T02",
        keywords=("citation", "grounding", "hallucination", "abstain", "abstention", "faithfulness", "attribution", "grounded"),
        lab_id="lab02",
        war_room_id="P1-06",
        packages=("citation-verifier", "chunk-provenance"),
        products=("vericite",),
        resume_bullet="Shipped automated citation precision gates and abstention fallbacks that block unsupported claims after index swaps (P1-06 and VeriCite).",
    ),
    SkillSpec(
        skill_id="mcp_agent_guardrails",
        label="MCP Tool Sandboxing & Agent Policy Guardrails",
        category="Agents & Tooling",
        theme_id="T03",
        keywords=("mcp", "model context protocol", "agent", "tool calling", "tool-calling", "sandbox", "permission", "allowlist", "guardrail"),
        lab_id="lab03",
        war_room_id="P1-04",
        packages=("mcp-perm-proxy", "agent-policy-box"),
        products=("agentbox",),
        resume_bullet="Implemented HMAC-signed MCP tool allowlists and least-privilege agent policy sandboxes blocking unsandboxed execution (P1-04 and AgentBox).",
    ),
    SkillSpec(
        skill_id="idempotent_agent_loops",
        label="Idempotent Agent Execution & Loop Breakers",
        category="Agents & Tooling",
        theme_id="T03",
        keywords=("idempotent", "idempotency", "retry", "loop", "orchestration", "workflow", "multi-agent", "state machine", "tool use"),
        lab_id="lab03",
        war_room_id="P1-05",
        packages=("idempotent-runner", "agent-policy-box"),
        products=("agentbox", "loopcraft"),
        resume_bullet="Built idempotent retry ledgers and bounded step-cap loop breakers eliminating duplicate side effects under transient 503 storms (lab03 and P1-05).",
    ),
    SkillSpec(
        skill_id="eval_gates_ci",
        label="Automated Eval Gates & Regression CI",
        category="Evaluation & Observability",
        theme_id="T01",
        keywords=("eval", "evaluation", "benchmark", "regression", "ci/cd", "quality gate", "llm-as-a-judge", "llm judge", "harness", "golden set"),
        lab_id="lab01",
        war_room_id="P1-07",
        packages=("eval-gate", "llm-judge-calib"),
        products=("gatekeeper",),
        resume_bullet="Deployed CI-enforced release eval gates with slice-level safety floors and schema-drift auto-rollback (lab01, P1-07, and Gatekeeper).",
    ),
    SkillSpec(
        skill_id="observability_tracing",
        label="LLM Observability, Tracing & Drift Detection",
        category="Evaluation & Observability",
        theme_id="T01",
        keywords=("observability", "telemetry", "trace", "tracing", "monitoring", "drift", "latency", "slo", "metrics", "opentelemetry"),
        lab_id="lab01",
        war_room_id="P1-07",
        packages=("eval-gate", "llm-judge-calib"),
        products=("gatekeeper", "inferlens"),
        resume_bullet="Instrumented correlated W3C trace spans, latency SLO budgets, and calibrated drift monitors across multi-hop AI control planes.",
    ),
    SkillSpec(
        skill_id="prompt_injection_defense",
        label="Prompt Injection Defense & AI Red-Teaming",
        category="Security & Governance",
        theme_id="T06",
        keywords=("prompt injection", "jailbreak", "red team", "red-team", "adversarial", "security", "safety", "trust", "governance"),
        lab_id="lab06",
        war_room_id="P1-02",
        packages=("prompt-inject-shield", "policy-as-tests"),
        products=("trustplane",),
        resume_bullet="Hardened ingress guardrails with Base64/zero-width normalization, indirect injection shields, and policy-as-tests CI suites (lab06 and TrustPlane).",
    ),
    SkillSpec(
        skill_id="pii_redaction_audit",
        label="Fail-Closed PII Redaction & Audit Chains",
        category="Security & Governance",
        theme_id="T06",
        keywords=("pii", "redaction", "privacy", "dlp", "compliance", "audit", "soc2", "encryption", "secret"),
        lab_id="lab06",
        war_room_id="P1-03",
        packages=("pii-redaction-gate", "policy-as-tests"),
        products=("trustplane",),
        resume_bullet="Built fail-closed SSN/API-key/email redaction gates with tamper-evident SHA-256 audit chains preventing upstream log leaks (P1-03 and TrustPlane).",
    ),
    SkillSpec(
        skill_id="post_training_alignment",
        label="Post-Training, Fine-Tuning & Preference Data (RLHF/DPO)",
        category="Post-Training & Research",
        theme_id="T05",
        keywords=("fine-tuning", "finetuning", "rlhf", "dpo", "post-training", "alignment", "lora", "preference", "synthetic data", "training"),
        lab_id="lab05",
        war_room_id="P1-07",
        packages=("pref-pair-auditor", "ablation-ledger"),
        products=("dataforge",),
        resume_bullet="Audited preference-pair length bias and benchmark contamination before post-training runs with reproducible ablation ledgers (lab05 and DataForge).",
    ),
    SkillSpec(
        skill_id="benchmark_leakage_audit",
        label="Dataset Contamination & Benchmark Integrity",
        category="Post-Training & Research",
        theme_id="T05",
        keywords=("contamination", "leakage", "data quality", "curation", "dataset", "deduplication", "pretraining", "corpus"),
        lab_id="lab05",
        war_room_id="P1-06",
        packages=("leakage-detector", "pref-pair-auditor"),
        products=("dataforge",),
        resume_bullet="Built n-gram benchmark leakage detectors and deduplicated training corpora preventing inflated offline scores (lab05).",
    ),
    SkillSpec(
        skill_id="unit_economics_roi",
        label="AI Unit Economics, Token Budgets & Rollout Governance",
        category="Product & ROI",
        theme_id="T11",
        keywords=("cost", "unit economics", "roi", "token budget", "quota", "margin", "adoption", "rollout", "forward deployed", "enterprise"),
        lab_id="lab07",
        war_room_id="P1-08",
        packages=("workflow-roi-calc", "adoption-rework-sim", "rollout-gatekeeper"),
        products=("pilotpulse",),
        resume_bullet="Implemented per-tenant hard token quotas and rework-adjusted ROI rollout gates protecting gross margins under burst traffic (lab07, P1-08, PilotPulse).",
    ),
    SkillSpec(
        skill_id="clinical_regulated_ai",
        label="Regulated / Clinical AI Abstention & HITL Escalation",
        category="Regulated & Domain AI",
        theme_id="T10",
        keywords=("clinical", "healthcare", "hipaa", "fda", "regulated", "triage", "hitl", "human-in-the-loop", "medical"),
        lab_id="lab08",
        war_room_id="P1-06",
        packages=("triage-abstention-lab", "clinical-hitl-gate", "regulated-audit-pack"),
        products=("vericite", "trustplane"),
        resume_bullet="Designed high-risk triage abstention floors, human-in-the-loop escalation queues, and regulated audit packs (lab08).",
    ),
    SkillSpec(
        skill_id="robotics_edge_systems",
        label="Robotics, Physical AI & Edge Safety Envelopes",
        category="Robotics & Hardware",
        theme_id="T07",
        keywords=("robotics", "physical ai", "sim-to-real", "sensor", "telemetry", "edge", "embedded", "thermal", "autonomous", "hardware", "cuda", "kernel"),
        lab_id="lab09",
        war_room_id="P1-01",
        packages=("sensor-fault-abort", "sim2real-envelope", "edge-thermal-budget"),
        products=("edgeguard",),
        resume_bullet="Engineered stale-sensor fault aborts, sim-to-real validation envelopes, and edge thermal budget guards (lab09 and EdgeGuard).",
    ),
    SkillSpec(
        skill_id="realtime_voice_multimodal",
        label="Real-Time Voice & Multimodal Turn-Taking Budgets",
        category="Multimodal & Voice",
        theme_id="T12",
        keywords=("voice", "audio", "speech", "asr", "tts", "multimodal", "real-time", "realtime", "streaming", "turn-taking", "vision"),
        lab_id="lab10",
        war_room_id="P1-01",
        packages=("voice-turn-latency", "ats-skill-mapper"),
        products=("inferlens",),
        resume_bullet="Optimized streaming voice/multimodal pipelines under strict 800ms turn-taking latency budgets (lab10).",
    ),
    SkillSpec(
        skill_id="distributed_systems_python",
        label="Production Python & Distributed Systems Reliability",
        category="Inference & Serving",
        theme_id="T04",
        keywords=("python", "distributed", "microservice", "api", "kubernetes", "docker", "backend", "fault tolerance", "circuit breaker", "failover"),
        lab_id="lab04",
        war_room_id="P1-01",
        packages=("routing-fallback-sim", "idempotent-runner"),
        products=("inferlens", "agentbox"),
        resume_bullet="Delivered zero-dependency Python distributed control-plane services with fault-tolerant failover and deterministic chaos testing.",
    ),
    SkillSpec(
        skill_id="multi_tenant_isolation",
        label="Multi-Tenant Isolation & Enterprise Deployment",
        category="Product & ROI",
        theme_id="T15",
        keywords=("multi-tenant", "multitenant", "tenant", "isolation", "saas", "enterprise", "copilot", "production", "deployment"),
        lab_id="lab06",
        war_room_id="P1-08",
        packages=("rollout-gatekeeper", "policy-as-tests"),
        products=("pilotpulse", "trustplane"),
        resume_bullet="Built tenant-isolated enterprise AI SaaS workflows enforcing scoped retrieval indexes, per-tenant budgets, and audit logging.",
    ),
)

SKILL_BY_ID: dict[str, SkillSpec] = {s.skill_id: s for s in SKILL_TAXONOMY}
LAB_BY_ID = {spec.lab_id: spec for spec in DEBUGGING_LABS}
WAR_ROOM_BY_ID = {inc["id"]: inc for inc in WAR_ROOM_INCIDENTS}

SAMPLE_JDS: list[dict[str, str]] = [
    {
        "id": "infra-serving",
        "title": "Senior AI Infrastructure Engineer",
        "jd": (
            "Build vLLM inference serving, KV-cache optimization, continuous batching SLOs, "
            "multi-provider failover routing, RAG retrieval with citations, MCP agent guardrails, "
            "and automated CI eval gates for multi-tenant enterprise workloads."
        ),
    },
    {
        "id": "agents-mcp",
        "title": "Staff AI Agent & Developer Workflows Engineer",
        "jd": (
            "Design MCP tool-calling sandboxes, idempotent agent orchestration with loop breakers, "
            "indirect prompt injection defense, PII redaction gates, and W3C trace observability "
            "with automated regression eval gates."
        ),
    },
    {
        "id": "rag-eval",
        "title": "Senior AI Evaluation & Retrieval Engineer",
        "jd": (
            "Own hybrid BM25 + vector RAG pipelines, document chunk provenance, citation verification "
            "with abstention on unverified claims, LLM-as-a-judge calibration, drift monitoring, "
            "and dataset leakage detection."
        ),
    },
    {
        "id": "security-gov",
        "title": "Staff AI Security, Governance & FinOps Engineer",
        "jd": (
            "Lead prompt injection red-teaming, fail-closed PII redaction and audit hash chains, "
            "multi-tenant isolation, per-tenant token budget quotas, and regulated clinical HITL "
            "escalation governance."
        ),
    },
]

_CORPUS_CACHE: dict[tuple[str, int], dict[str, Any]] = {}


def _build_skill_matchers() -> dict[str, tuple[tuple[str, ...], re.Pattern[str] | None]]:
    matchers: dict[str, tuple[tuple[str, ...], re.Pattern[str] | None]] = {}
    for spec in SKILL_TAXONOMY:
        long_kws = tuple(kw.lower() for kw in spec.keywords if len(kw) > 3 or not kw.isalpha())
        short_kws = [re.escape(kw.lower()) for kw in spec.keywords if len(kw) <= 3 and kw.isalpha()]
        short_pat = re.compile(r"\b(?:" + "|".join(short_kws) + r")\b") if short_kws else None
        matchers[spec.skill_id] = (long_kws, short_pat)
    return matchers


_SKILL_MATCHERS = _build_skill_matchers()


def _skill_matches_lower(skill_id: str, text_lower: str) -> bool:
    long_kws, short_pat = _SKILL_MATCHERS[skill_id]
    for kw in long_kws:
        if kw in text_lower:
            return True
    if short_pat is not None and short_pat.search(text_lower) is not None:
        return True
    return False


def _load_corpus_skill_stats(db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Scan expansion.sqlite read-only to compute real company & posting frequencies per skill."""
    resolved = db_path.resolve()
    mtime_ns = resolved.stat().st_mtime_ns if resolved.exists() else 0
    cache_key = (str(resolved), mtime_ns)
    if cache_key in _CORPUS_CACHE:
        return _CORPUS_CACHE[cache_key]

    panel_companies: set[str] = set()
    if DEFAULT_PANEL_PATH.exists():
        panel_data = json.loads(DEFAULT_PANEL_PATH.read_text(encoding="utf-8"))
        panel_companies = {str(s["company"]) for s in panel_data.get("sources", [])}

    if not resolved.exists():
        empty_stats = {
            "unique_postings": 0,
            "unique_companies": 0,
            "matched_panel_companies": 0,
            "by_skill": {
                s.skill_id: {
                    "corpus_company_count": 0,
                    "corpus_posting_count": 0,
                    "market_share_pct": 0.0,
                    "idf_weight": 1.0,
                }
                for s in SKILL_TAXONOMY
            },
        }
        return empty_stats

    try:
        conn = sqlite3.connect(f"file:{resolved}?mode=ro", uri=True)
    except sqlite3.OperationalError:
        conn = sqlite3.connect(str(resolved))

    try:
        rows = conn.execute(
            """
            SELECT company, title, canonical_theme_id, secondary_theme_ids,
                   raw_subthemes_json, evidence_spans_json
            FROM postings
            """
        ).fetchall()
    finally:
        conn.close()

    all_companies: set[str] = set()
    skill_companies: dict[str, set[str]] = {s.skill_id: set() for s in SKILL_TAXONOMY}
    skill_postings: dict[str, int] = {s.skill_id: 0 for s in SKILL_TAXONOMY}

    for company, title, theme_id, sec_json, sub_json, spans_json in rows:
        comp = str(company or "")
        all_companies.add(comp)
        title_str = str(title or "")
        blob_lower = f"{title_str} {sub_json or ''} {spans_json or ''}".lower()
        sec_themes = set()
        if sec_json and sec_json != "[]":
            try:
                sec_themes = set(json.loads(sec_json))
            except json.JSONDecodeError:
                sec_themes = set()
        row_themes = {str(theme_id or "")} | sec_themes

        for spec in SKILL_TAXONOMY:
            if _skill_matches_lower(spec.skill_id, blob_lower) or (
                spec.theme_id in row_themes and _keyword_theme_fallback(spec.skill_id, title_str)
            ):
                skill_companies[spec.skill_id].add(comp)
                skill_postings[spec.skill_id] += 1

    total_companies = max(1, len(all_companies))
    by_skill: dict[str, dict[str, Any]] = {}
    for spec in SKILL_TAXONOMY:
        c_cnt = len(skill_companies[spec.skill_id])
        p_cnt = skill_postings[spec.skill_id]
        share = round(c_cnt / total_companies * 100.0, 1)
        idf = round(1.0 + math.log((total_companies + 1) / (c_cnt + 1)), 3)
        by_skill[spec.skill_id] = {
            "corpus_company_count": c_cnt,
            "corpus_posting_count": p_cnt,
            "market_share_pct": share,
            "idf_weight": idf,
        }

    result = {
        "unique_postings": len(rows),
        "unique_companies": len(all_companies),
        "matched_panel_companies": len(all_companies & panel_companies),
        "by_skill": by_skill,
    }
    _CORPUS_CACHE[cache_key] = result
    return result


def _keyword_theme_fallback(skill_id: str, title: str) -> bool:
    t = title.lower()
    if skill_id == "vllm_inference_serving" and ("infrastructure" in t or "inference" in t or "platform" in t):
        return True
    if skill_id == "eval_gates_ci" and ("evaluation" in t or "observability" in t):
        return True
    if skill_id == "prompt_injection_defense" and ("security" in t or "safety" in t):
        return True
    if skill_id == "robotics_edge_systems" and ("robotics" in t or "autonomy" in t or "hardware" in t):
        return True
    return False


def _load_passport_summary(passport_path: Path = PASSPORT_PATH) -> dict[str, Any]:
    if not passport_path.exists():
        return {
            "valid": False,
            "errors": ["passport_not_found"],
            "claims_sha256": "",
            "merkle_root": "",
            "labs_verified": 0,
            "labs_total": len(DEBUGGING_LABS),
            "packages_benchmarked": 0,
            "packages_total": 50,
            "war_room_drills_verified": 0,
            "incident_commander_tier": False,
            "products_shipped": [],
            "verified_labs": [],
        }
    raw = json.loads(passport_path.read_text(encoding="utf-8"))
    valid, errors = verify_passport(raw)
    claims = raw.get("claims") or {}
    att = raw.get("attestation") or {}
    verified_labs = [
        str(item["lab_id"])
        for item in (claims.get("lab_attestations") or [])
        if item.get("verified")
    ]
    return {
        "valid": valid,
        "errors": errors,
        "claims_sha256": str(att.get("claims_sha256") or ""),
        "merkle_root": str(att.get("merkle_root") or ""),
        "labs_verified": int(claims.get("labs_verified") or 0),
        "labs_total": int(claims.get("labs_total") or len(DEBUGGING_LABS)),
        "packages_benchmarked": int(claims.get("packages_benchmarked") or 0),
        "packages_total": int(claims.get("packages_total") or 50),
        "war_room_drills_verified": int(claims.get("war_room_drills_verified") or 0),
        "incident_commander_tier": bool(claims.get("incident_commander_tier")),
        "products_shipped": list(claims.get("products_shipped") or []),
        "verified_labs": verified_labs,
    }


_SHORT_KW_PATTERNS: dict[str, re.Pattern[str]] = {
    kw.lower(): re.compile(rf"\b{re.escape(kw.lower())}\b")
    for spec in SKILL_TAXONOMY
    for kw in spec.keywords
    if len(kw) <= 3 and kw.isalpha()
}


def _match_jd_skills(title: str, job_description: str) -> list[tuple[SkillSpec, int]]:
    combined = f"{(title or '')[:256]}\n{job_description[:MAX_JD_CHARS]}".strip().lower()
    scored: list[tuple[SkillSpec, int]] = []
    for spec in SKILL_TAXONOMY:
        hits = 0
        for kw in spec.keywords:
            kw_l = kw.lower()
            pat = _SHORT_KW_PATTERNS.get(kw_l)
            if pat is not None:
                found = sum(1 for _ in itertools.islice(pat.finditer(combined), 3))
            else:
                found = min(3, combined.count(kw_l))
            if found:
                hits += found
        if hits > 0:
            scored.append((spec, hits))
    if not scored:
        # Fallback to core AI engineering baseline skills if JD is minimal
        defaults = [
            "vllm_inference_serving",
            "rag_hybrid_retrieval",
            "mcp_agent_guardrails",
            "eval_gates_ci",
            "prompt_injection_defense",
        ]
        scored = [(SKILL_BY_ID[sid], 1) for sid in defaults]
    scored.sort(key=lambda pair: (-pair[1], pair[0].skill_id))
    return scored


def _build_14_day_sprint(
    matrix: list[dict[str, Any]],
    passport: dict[str, Any],
) -> list[dict[str, Any]]:
    """Build a deterministic 14-day debugging-lab + War-Room + benchmark + passport sprint plan."""
    # Prioritize gap skills first, then highest weighted skills
    ordered = sorted(
        matrix,
        key=lambda row: (0 if row["status"] == "gap" else 1, -row["jd_weight"], -row["corpus_company_count"]),
    )
    if not ordered:
        ordered = [
            {
                "skill_id": s.skill_id,
                "label": s.label,
                "recommended_lab": s.lab_id,
                "recommended_war_room": s.war_room_id,
            }
            for s in SKILL_TAXONOMY[:7]
        ]

    # Collect unique labs (up to 7) and war room drills (up to 5)
    lab_queue: list[tuple[str, str]] = []
    seen_labs: set[str] = set()
    for row in ordered:
        lid = row["recommended_lab"]
        if lid in LAB_BY_ID and lid not in seen_labs:
            seen_labs.add(lid)
            lab_queue.append((lid, row["label"]))
    for spec in DEBUGGING_LABS:
        if len(lab_queue) >= 7:
            break
        if spec.lab_id not in seen_labs:
            seen_labs.add(spec.lab_id)
            lab_queue.append((spec.lab_id, spec.profile))

    wr_queue: list[tuple[str, str]] = []
    seen_wr: set[str] = set()
    for row in ordered:
        wid = row["recommended_war_room"]
        if wid in WAR_ROOM_BY_ID and wid not in seen_wr:
            seen_wr.add(wid)
            wr_queue.append((wid, row["label"]))
    for inc in WAR_ROOM_INCIDENTS:
        if len(wr_queue) >= 5:
            break
        if inc["id"] not in seen_wr:
            seen_wr.add(inc["id"])
            wr_queue.append((inc["id"], inc["title"]))

    sprint: list[dict[str, Any]] = []
    # Days 1-7: Broken-system debugging labs
    for day_idx, (lab_id, focus_skill) in enumerate(lab_queue[:7], start=1):
        spec = LAB_BY_ID[lab_id]
        sprint.append(
            {
                "day": day_idx,
                "phase": "Week 1 · Broken-System Debugging Labs",
                "focus_skill": focus_skill,
                "artifact_type": "lab",
                "artifact_id": lab_id,
                "title": f"{lab_id}: {spec.title}",
                "command": f"python3 labs/grade.py --lab {lab_id}",
                "deliverable": f"Fix broken config in labs/{lab_id}/ and pass deterministic grader (packages: {', '.join(spec.packages)}).",
            }
        )

    # Days 8-12: P1 Production Incident War-Room Drills
    for offset, (wr_id, focus_skill) in enumerate(wr_queue[:5]):
        day_idx = 8 + offset
        inc = WAR_ROOM_BY_ID[wr_id]
        sprint.append(
            {
                "day": day_idx,
                "phase": "Week 2 · P1 Incident War-Room Drills",
                "focus_skill": focus_skill,
                "artifact_type": "war_room",
                "artifact_id": wr_id,
                "title": f"{wr_id} ({inc['severity']}): {inc['title']}",
                "command": "env PYTHONPATH=src python3 -m ai_jobs.war_room --verify-all",
                "deliverable": f"Patch hop {inc['affected_hop']} ({inc['component']}) with zero regressions and record canary trace.",
            }
        )

    # Day 13: Package benchmark verification
    top_pkgs: list[str] = []
    for row in ordered[:4]:
        spec = SKILL_BY_ID.get(row["skill_id"])
        if spec:
            for pkg in spec.packages:
                if pkg not in top_pkgs:
                    top_pkgs.append(pkg)
    pkg_list = ", ".join(top_pkgs[:5]) or "eval-gate, kv-cache-planner, mcp-perm-proxy"
    sprint.append(
        {
            "day": 13,
            "phase": "Week 2 · Package Benchmarks & Verification",
            "focus_skill": "Cross-Stack Benchmark Verification",
            "artifact_type": "package",
            "artifact_id": top_pkgs[0] if top_pkgs else "eval-gate",
            "title": f"Benchmark priority packages ({pkg_list})",
            "command": "python3 experiments/run_all.py",
            "deliverable": f"Verify deterministic latency/accuracy receipts across {passport['packages_total']} standalone packages.",
        }
    )

    # Day 14: Re-mint cryptographic Proof Passport
    sprint.append(
        {
            "day": 14,
            "phase": "Week 2 · Cryptographic Proof Passport & PR",
            "focus_skill": "Verifiable Portfolio Attestation",
            "artifact_type": "passport",
            "artifact_id": "PROOF_PASSPORT.json",
            "title": "Mint SHA-256 Merkle Proof Passport & attach receipts to application",
            "command": "python3 scripts/mint_passport.py && pytest -q",
            "deliverable": f"Verify Merkle root ({passport['merkle_root'][:12] or 'pending'}) and ship proof-linked tailored resume.",
        }
    )
    return sprint


def analyze_role_gap(
    job_description: str,
    *,
    title: str = "",
    candidate_skills: list[str] | None = None,
    db_path: Path = DEFAULT_DB_PATH,
    passport_path: Path = PASSPORT_PATH,
) -> dict[str, Any]:
    """Analyze a job description against the 389-company corpus and PROOF_PASSPORT.json."""
    target_title = (title or "").strip()[:256] or "AI Systems Engineer"
    jd_clean = (job_description or "").strip()[:MAX_JD_CHARS]

    corpus = _load_corpus_skill_stats(db_path)
    passport = _load_passport_summary(passport_path)
    matched_skills = _match_jd_skills(target_title, jd_clean)

    primary_theme_id, secondary_theme_ids = classify_theme("", "", target_title, jd_clean[:4_096])
    if primary_theme_id not in TAXONOMY_BY_ID:
        primary_theme_id = matched_skills[0][0].theme_id

    verified_labs = set(passport["verified_labs"])
    shipped_products = set(passport["products_shipped"])

    normalized_candidate: set[str] | None = None
    if candidate_skills is not None:
        normalized_candidate = {
            c.strip().lower()
            for c in candidate_skills
            if isinstance(c, str) and c.strip()
        }

    max_hits = max(h for _, h in matched_skills) if matched_skills else 1
    matrix: list[dict[str, Any]] = []
    weighted_verified = 0.0
    weighted_total = 0.0

    for spec, hits in matched_skills:
        c_stats = corpus["by_skill"].get(
            spec.skill_id,
            {"corpus_company_count": 0, "corpus_posting_count": 0, "market_share_pct": 0.0, "idf_weight": 1.0},
        )
        jd_weight = round(hits / max_hits, 2)
        lab_ok = spec.lab_id in verified_labs
        matching_prods = [p for p in spec.products if p in shipped_products]
        passport_backed = passport["valid"] and lab_ok and len(matching_prods) > 0

        if normalized_candidate is not None:
            cand_has = (
                spec.skill_id.lower() in normalized_candidate
                or spec.label.lower() in normalized_candidate
                or any(kw.lower() in normalized_candidate for kw in spec.keywords)
            )
            status = "verified" if (cand_has and passport_backed) else "gap"
        else:
            status = "verified" if passport_backed else "gap"

        proof_refs: list[str] = []
        if lab_ok:
            proof_refs.append(f"lab:{spec.lab_id}")
        for prod in matching_prods:
            proof_refs.append(f"product:{prod}")
        if passport["war_room_drills_verified"] >= 8:
            proof_refs.append(f"war_room:{spec.war_room_id}")

        row_weight = jd_weight * (1.0 + c_stats["market_share_pct"] / 100.0)
        weighted_total += row_weight
        if status == "verified":
            weighted_verified += row_weight

        matrix.append(
            {
                "skill_id": spec.skill_id,
                "label": spec.label,
                "category": spec.category,
                "theme_id": spec.theme_id,
                "jd_weight": jd_weight,
                "corpus_company_count": c_stats["corpus_company_count"],
                "corpus_posting_count": c_stats["corpus_posting_count"],
                "market_share_pct": c_stats["market_share_pct"],
                "status": status,
                "proof_refs": proof_refs,
                "recommended_lab": spec.lab_id,
                "recommended_war_room": spec.war_room_id,
            }
        )

    matrix.sort(key=lambda r: (-r["jd_weight"], -r["corpus_company_count"], r["skill_id"]))
    readiness_score_pct = round((weighted_verified / weighted_total) * 100.0, 1) if weighted_total > 0 else 0.0

    sprint_plan_14d = _build_14_day_sprint(matrix, passport)

    merkle_short = passport["merkle_root"][:12]
    claims_short = passport["claims_sha256"][:12]
    bullets: list[dict[str, Any]] = []
    for row in matrix[:6]:
        spec = SKILL_BY_ID[row["skill_id"]]
        receipt_id = f"{spec.lab_id}+{spec.war_room_id}"
        bullets.append(
            {
                "skill_id": spec.skill_id,
                "text": spec.resume_bullet,
                "receipt_id": receipt_id,
                "merkle_root_short": merkle_short,
                "claims_sha256_short": claims_short,
                "verified": row["status"] == "verified" and passport["valid"],
            }
        )

    primary_label = TAXONOMY_BY_ID[primary_theme_id].label if primary_theme_id in TAXONOMY_BY_ID else primary_theme_id
    secondary_labels = [
        {
            "theme_id": tid,
            "label": TAXONOMY_BY_ID[tid].label if tid in TAXONOMY_BY_ID else tid,
        }
        for tid in secondary_theme_ids[:3]
    ]

    verified_count = sum(1 for r in matrix if r["status"] == "verified")
    gap_count = len(matrix) - verified_count

    tailored_resume = {
        "headline": f"{target_title} · {primary_label}",
        "summary": (
            f"Verified against {corpus['unique_companies']} companies ({corpus['unique_postings']:,} postings) "
            f"with {verified_count}/{len(matrix)} target JD skills backed by cryptographic PROOF_PASSPORT.json "
            f"receipts ({passport['labs_verified']}/{passport['labs_total']} debugging labs, "
            f"{passport['packages_benchmarked']}/{passport['packages_total']} benchmarked packages, "
            f"{passport['war_room_drills_verified']}/8 P1 War-Room drills)."
        ),
        "bullets": bullets,
        "passport_verification": {
            "valid": passport["valid"],
            "claims_sha256": passport["claims_sha256"],
            "merkle_root": passport["merkle_root"],
            "labs_verified": passport["labs_verified"],
            "packages_benchmarked": passport["packages_benchmarked"],
            "war_room_drills_verified": passport["war_room_drills_verified"],
            "incident_commander_tier": passport["incident_commander_tier"],
        },
    }

    return {
        "contract": CONTRACT_VERSION,
        "target_title": target_title,
        "primary_theme": {"theme_id": primary_theme_id, "label": primary_label},
        "secondary_themes": secondary_labels,
        "corpus_stats": {
            "unique_postings": corpus["unique_postings"],
            "unique_companies": corpus["unique_companies"],
            "matched_panel_companies": corpus["matched_panel_companies"],
        },
        "readiness_score_pct": readiness_score_pct,
        "verified_skill_count": verified_count,
        "gap_skill_count": gap_count,
        "skill_gap_matrix": matrix,
        "sprint_plan_14d": sprint_plan_14d,
        "tailored_resume": tailored_resume,
    }


def export_career_os_bootstrap(
    db_path: Path = DEFAULT_DB_PATH,
    passport_path: Path = PASSPORT_PATH,
) -> dict[str, Any]:
    """Export compact precomputed corpus + passport + lab metadata for static-browser Career OS."""
    corpus = _load_corpus_skill_stats(db_path)
    passport = _load_passport_summary(passport_path)

    skills_payload = []
    for spec in SKILL_TAXONOMY:
        c_stats = corpus["by_skill"].get(
            spec.skill_id,
            {"corpus_company_count": 0, "corpus_posting_count": 0, "market_share_pct": 0.0},
        )
        skills_payload.append(
            {
                "skill_id": spec.skill_id,
                "label": spec.label,
                "category": spec.category,
                "theme_id": spec.theme_id,
                "theme_label": TAXONOMY_BY_ID[spec.theme_id].label if spec.theme_id in TAXONOMY_BY_ID else spec.theme_id,
                "keywords": list(spec.keywords),
                "lab_id": spec.lab_id,
                "war_room_id": spec.war_room_id,
                "packages": list(spec.packages),
                "products": list(spec.products),
                "resume_bullet": spec.resume_bullet,
                "corpus_company_count": c_stats["corpus_company_count"],
                "corpus_posting_count": c_stats["corpus_posting_count"],
                "market_share_pct": c_stats["market_share_pct"],
            }
        )

    labs_payload = [
        {
            "lab_id": spec.lab_id,
            "chapter": spec.chapter,
            "profile": spec.profile,
            "title": spec.title,
            "packages": list(spec.packages),
        }
        for spec in DEBUGGING_LABS
    ]

    war_room_payload = [
        {
            "id": inc["id"],
            "severity": inc["severity"],
            "title": inc["title"],
            "affected_hop": inc["affected_hop"],
            "component": inc["component"],
        }
        for inc in WAR_ROOM_INCIDENTS
    ]

    return {
        "contract": "ai-jobs.career-os-bootstrap.v1",
        "corpus_stats": {
            "unique_postings": corpus["unique_postings"],
            "unique_companies": corpus["unique_companies"],
            "matched_panel_companies": corpus["matched_panel_companies"],
        },
        "passport_summary": passport,
        "skills": skills_payload,
        "labs": labs_payload,
        "war_room": war_room_payload,
        "sample_jds": SAMPLE_JDS,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Role-to-Proof Gap Engine & Career OS CLI."
    )
    ap.add_argument("--title", type=str, default="Senior AI Infrastructure Engineer")
    ap.add_argument("--jd", type=str, required=True, help="Job description text to analyze.")
    ap.add_argument(
        "--candidate-skills",
        type=str,
        default=None,
        help="Optional comma-separated list of candidate skill IDs or keywords.",
    )
    ap.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    ap.add_argument("--passport", type=Path, default=PASSPORT_PATH)
    ap.add_argument("--json", action="store_true", help="Emit full JSON analysis.")
    args = ap.parse_args(argv)

    cand_list = (
        [s.strip() for s in args.candidate_skills.split(",") if s.strip()]
        if args.candidate_skills is not None
        else None
    )
    result = analyze_role_gap(
        args.jd,
        title=args.title,
        candidate_skills=cand_list,
        db_path=args.db,
        passport_path=args.passport,
    )
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        cs = result["corpus_stats"]
        pv = result["tailored_resume"]["passport_verification"]
        print(
            f"Career OS PASS: title={result['target_title']!r} | theme={result['primary_theme']['theme_id']} "
            f"| readiness={result['readiness_score_pct']}% ({result['verified_skill_count']}/{len(result['skill_gap_matrix'])} verified) "
            f"| corpus={cs['unique_companies']} companies/{cs['unique_postings']} postings "
            f"| sprint={len(result['sprint_plan_14d'])}d | passport_valid={pv['valid']} merkle={pv['merkle_root'][:12]}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
