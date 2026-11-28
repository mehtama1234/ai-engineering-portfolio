"""Canonical, URL-deduplicated SQLite/JSON store and controlled taxonomy for AI jobs."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE_INDEX = ROOT / "reports/current-expansion-theme-index-2026-11-25-v5105.json"
DEFAULT_DB_PATH = ROOT / "data/canonical/expansion.sqlite"
DEFAULT_JSON_EXPORT = ROOT / "reports/canonical-expansion-index.json"
DEFAULT_MD_EXPORT = ROOT / "reports/canonical-expansion-synthesis.md"
CANONICAL_CONTRACT = "ai-jobs.canonical-expansion-store.v1"

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "gh_src",
    "lever-source",
    "lever-origin",
    "ashby_jid",
    "ref",
    "source",
}


@dataclass(frozen=True)
class ThemeSpec:
    theme_id: str
    slug: str
    label: str
    chapter_path: str
    description: str
    keywords: tuple[str, ...]


CONTROLLED_TAXONOMY: tuple[ThemeSpec, ...] = (
    ThemeSpec(
        "T07",
        "robotics-physical-ai",
        "Robotics & Physical AI",
        "docs/job-topic-research/t07-robotics-physical-ai.md",
        "Embodied AI, manipulation, simulation, perception, planning, control, and field robot deployment.",
        (
            "robot",
            "physical ai",
            "physical-ai",
            "embodied",
            "manipulation",
            "humanoid",
            "locomotion",
            "sim-to-real",
            "teleoperation",
            "motion planning",
            "mechatronics",
            "autonomous vehicle",
            "self-driving",
            "world model",
            "spatial intelligence",
            "spatial perception",
            "lidar",
            "slam",
        ),
    ),
    ThemeSpec(
        "T08",
        "ai-hardware-accelerator-systems",
        "AI Hardware & Accelerator Systems",
        "docs/job-topic-research/t08-ai-hardware-accelerator-systems.md",
        "Silicon architecture, accelerators, RTL/verification, compilers, kernels, memory, interconnect, and edge hardware.",
        (
            "hardware",
            "accelerator",
            "silicon",
            "asic",
            "fpga",
            "rtl",
            "verif",
            "post-silicon",
            "chip",
            "packaging",
            "hbm",
            "interconnect",
            "photonics",
            "compiler",
            "cuda",
            "triton",
            "kernel",
            "firmware",
            "embedded",
            "edge compute",
            "edge ai",
            "edge sensing",
            "semiconductor",
            "quantum",
        ),
    ),
    ThemeSpec(
        "T09",
        "scientific-biomedical-ai",
        "Scientific & Biomedical AI",
        "docs/job-topic-research/t09-scientific-biomedical-ai.md",
        "Computational biology, protein/molecular design, lab-in-the-loop automation, materials discovery, and scientific ML.",
        (
            "scientific",
            "biomedical",
            "biology",
            "protein",
            "molecular",
            "drug discovery",
            "genomic",
            "bioinformatics",
            "wet-lab",
            "wet lab",
            "assay",
            "chemistry",
            "materials discovery",
            "therapeutics",
            "lab-in-the-loop",
            "lab automation",
            "biomolecular",
            "computational science",
        ),
    ),
    ThemeSpec(
        "T10",
        "clinical-regulated-ai",
        "Clinical & Regulated Healthcare AI",
        "docs/job-topic-research/t10-clinical-regulated-ai.md",
        "Clinical workflows, medical imaging/NLP, patient safety, diagnostics, healthcare validation, and regulatory evidence.",
        (
            "clinical",
            "healthcare",
            "health care",
            "medical",
            "patient",
            "ehr",
            "hipaa",
            "radiology",
            "pathology",
            "diagnostic",
            "fda",
            "physician",
            "hospital",
            "care delivery",
        ),
    ),
    ThemeSpec(
        "T14",
        "aerospace-defense-autonomy",
        "Aerospace, Defense & Autonomy Assurance",
        "docs/job-topic-research/t14-civilian-aerospace-autonomy-assurance.md",
        "Aviation, maritime, space, mission autonomy, flight software, and safety-critical assurance.",
        (
            "aerospace",
            "aviation",
            "maritime",
            "defense",
            "mission system",
            "drone",
            "uav",
            "flight",
            "satellite",
            "orbital",
            "spacecraft",
            "naval",
            "autonomous vessel",
        ),
    ),
    ThemeSpec(
        "T13",
        "energy-climate-industrial-ai",
        "Energy, Climate & Industrial AI",
        "docs/job-topic-research/t13-energy-climate-infrastructure-ai.md",
        "Grid/power systems, weather/climate forecasting, industrial inspection, manufacturing, and construction/agriculture AI.",
        (
            "energy",
            "climate",
            "weather",
            "grid",
            "power",
            "solar",
            "battery",
            "industrial",
            "manufacturing",
            "factory",
            "inspection",
            "construction",
            "agriculture",
            "environmental",
            "geospatial",
            "earth observation",
            "carbon",
        ),
    ),
    ThemeSpec(
        "T12",
        "voice-audio-realtime-multimodal",
        "Voice, Audio & Real-Time Multimodal AI",
        "docs/job-topic-research/t12-voice-audio-realtime-multimodal.md",
        "Speech recognition/synthesis, conversational voice agents, generative video/audio/music, and creative multimodal media.",
        (
            "voice",
            "audio",
            "speech",
            "asr",
            "tts",
            "conversational",
            "realtime",
            "real-time",
            "multimodal",
            "generative video",
            "generative media",
            "creative media",
            "video generation",
            "music",
            "image generation",
            "diffusion",
            "avatar",
        ),
    ),
    ThemeSpec(
        "T06",
        "ai-security-privacy-governance",
        "AI Security, Privacy & Governance",
        "docs/job-topic-research/t06-ai-security-privacy-governance.md",
        "Model/agent security, identity & access controls, prompt-injection defense, privacy, compliance, lineage, and AI governance.",
        (
            "security",
            "privacy",
            "governance",
            "trust",
            "compliance",
            "cyber",
            "red team",
            "red-team",
            "threat",
            "identity",
            "guardrail",
            "sandbox",
            "audit",
            "policy",
            "risk",
            "safety",
            "responsible ai",
            "alignment",
            "interpretability",
            "fraud",
            "abuse",
        ),
    ),
    ThemeSpec(
        "T01",
        "ai-evaluation-observability",
        "AI Evaluation & Observability",
        "docs/job-topic-research/t01-ai-evaluation-observability.md",
        "Benchmarks, offline/online evals, LLM judges, tracing, telemetry, monitoring, human annotation, and release quality gates.",
        (
            "evaluation",
            "eval",
            "observability",
            "tracing",
            "telemetry",
            "benchmark",
            "annotation",
            "labeling",
            "quality",
            "drift",
            "monitoring",
            "regression",
            "assurance",
        ),
    ),
    ThemeSpec(
        "T05",
        "frontier-model-training-posttraining",
        "Frontier Model Training & Post-Training",
        "docs/job-topic-research/t05-frontier-model-training-posttraining.md",
        "Pretraining, post-training, RLHF/DPO, reasoning models, synthetic data generation, and foundation-model research.",
        (
            "frontier",
            "pretraining",
            "pre-training",
            "post-training",
            "posttraining",
            "rlhf",
            "dpo",
            "fine-tuning",
            "finetuning",
            "foundation model",
            "reasoning",
            "preference",
            "reinforcement learning",
            "scaling law",
            "synthetic data",
        ),
    ),
    ThemeSpec(
        "T04",
        "ai-infrastructure-inference-serving",
        "AI Infrastructure, Inference & Serving",
        "docs/job-topic-research/t04-ai-infrastructure-inference-serving.md",
        "Model serving, inference runtime optimization, GPU clusters, distributed training/compute infrastructure, and cloud MLOps.",
        (
            "inference",
            "serving",
            "runtime",
            "infrastructure",
            "compute",
            "cluster",
            "gpu",
            "datacenter",
            "data center",
            "scheduling",
            "kubernetes",
            "vllm",
            "tensorrt",
            "latency",
            "throughput",
            "autoscaling",
            "mlops",
            "cloud",
            "distributed systems",
            "platform operations",
        ),
    ),
    ThemeSpec(
        "T03",
        "ai-agents-developer-workflows",
        "AI Agents & Developer Workflows",
        "docs/job-topic-research/t03-ai-agents-developer-workflows.md",
        "Agent orchestration, tool use, MCP protocols, coding agents, developer productivity platforms, and autonomous workflows.",
        (
            "agent",
            "agentic",
            "coding",
            "developer",
            "tooling",
            "tool use",
            "tool-use",
            "orchestration",
            "mcp",
            "copilot",
            "ide",
            "code generation",
            "workflow automation",
        ),
    ),
    ThemeSpec(
        "T02",
        "ai-data-retrieval-knowledge",
        "AI Data, Retrieval & Knowledge Systems",
        "docs/job-topic-research/t02-ai-data-retrieval-knowledge.md",
        "RAG, search, vector/hybrid retrieval, knowledge graphs, data pipelines, feature/training data, and enterprise analytics.",
        (
            "retrieval",
            "rag",
            "search",
            "knowledge",
            "vector",
            "embedding",
            "indexing",
            "data platform",
            "data pipeline",
            "data engineering",
            "data quality",
            "lineage",
            "analytics",
            "lakehouse",
            "warehouse",
            "database",
            "context engineering",
        ),
    ),
    ThemeSpec(
        "T15",
        "vertical-enterprise-domain-ai",
        "Vertical & Enterprise Domain AI",
        "docs/job-topic-research/cross-topic-synthesis.md",
        "Domain-specialized AI across finance, legal, logistics/supply chain, public sector, education, translation, and accessibility.",
        (
            "finance",
            "financial",
            "fintech",
            "insurance",
            "claims",
            "legal",
            "contract",
            "logistics",
            "supply chain",
            "supply-chain",
            "public sector",
            "public-sector",
            "civic",
            "government",
            "sovereign",
            "education",
            "learning",
            "translation",
            "multilingual",
            "localization",
            "accessibility",
            "assistive",
            "people analytics",
            "workforce",
            "hr",
            "retail",
            "commerce",
            "marketplace",
            "advertising",
        ),
    ),
    ThemeSpec(
        "T11",
        "applied-ai-product-customer-deployment",
        "Applied AI Product & Customer Deployment",
        "docs/job-topic-research/t11-applied-ai-product-customer-deployment.md",
        "Forward-deployed engineering, customer AI deployment, service operations, product strategy, and enterprise transformation.",
        (
            "applied ai",
            "product",
            "customer",
            "deployment",
            "forward deployed",
            "solutions",
            "service operations",
            "human handoff",
            "enterprise ai",
            "transformation",
            "adoption",
            "workflow",
            "consumer",
            "discovery",
        ),
    ),
)

TAXONOMY_BY_ID: dict[str, ThemeSpec] = {spec.theme_id: spec for spec in CONTROLLED_TAXONOMY}
_TAXONOMY_PATTERNS: tuple[tuple[str, tuple[re.Pattern[str], ...]], ...] = tuple(
    (
        spec.theme_id,
        tuple(re.compile(r"\b" + re.escape(kw) + r"\b", re.IGNORECASE) for kw in spec.keywords),
    )
    for spec in CONTROLLED_TAXONOMY
)


def canonicalize_url(url: str) -> str:
    """Normalize job posting URLs for reliable deduplication."""
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    path = re.sub(r"/+", "/", parsed.path or "/").rstrip("/") or "/"
    kept_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS
    ]
    kept_query.sort()
    return urlunparse((scheme, netloc, path, "", urlencode(kept_query), ""))


def posting_id_for_url(canonical_url: str, company: str = "", title: str = "") -> str:
    key = canonical_url or f"{company.strip().lower()}::{title.strip().lower()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def classify_theme(
    raw_theme: str,
    raw_subtheme: str = "",
    title: str = "",
    evidence_span: str = "",
) -> tuple[str, list[str]]:
    """Map free-text theme/subtheme/title/span onto the controlled 15-theme taxonomy.

    Returns (primary_theme_id, secondary_theme_ids).
    """
    primary_text = f"{raw_theme or ''} {title or ''}"
    secondary_text = f"{raw_subtheme or ''} {evidence_span or ''}"
    scores: dict[str, int] = {}
    for theme_id, patterns in _TAXONOMY_PATTERNS:
        score = 0
        for pat in patterns:
            if pat.search(primary_text):
                score += 4
            elif pat.search(secondary_text):
                score += 1
        if score > 0:
            scores[theme_id] = score

    if not scores:
        return "T11", []

    ordered = sorted(
        scores.items(),
        key=lambda kv: (-kv[1], next(i for i, s in enumerate(CONTROLLED_TAXONOMY) if s.theme_id == kv[0])),
    )
    primary = ordered[0][0]
    secondary = [tid for tid, sc in ordered[1:3] if sc >= 2]
    return primary, secondary


def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        PRAGMA journal_mode = WAL;
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS themes (
            theme_id TEXT PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            label TEXT NOT NULL,
            chapter_path TEXT NOT NULL,
            description TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS postings (
            posting_id TEXT PRIMARY KEY,
            canonical_url TEXT NOT NULL UNIQUE,
            source_url TEXT NOT NULL,
            company TEXT NOT NULL,
            title TEXT NOT NULL,
            canonical_theme_id TEXT NOT NULL REFERENCES themes(theme_id),
            secondary_theme_ids TEXT NOT NULL,
            first_seen_date TEXT NOT NULL,
            last_seen_date TEXT NOT NULL,
            first_cycle TEXT NOT NULL,
            last_cycle TEXT NOT NULL,
            capture_count INTEGER NOT NULL DEFAULT 1,
            cycles_json TEXT NOT NULL,
            raw_themes_json TEXT NOT NULL,
            raw_subthemes_json TEXT NOT NULL,
            evidence_spans_json TEXT NOT NULL,
            source_quality TEXT NOT NULL,
            confidence TEXT NOT NULL,
            limitation TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS captures (
            capture_pk INTEGER PRIMARY KEY AUTOINCREMENT,
            posting_id TEXT NOT NULL REFERENCES postings(posting_id) ON DELETE CASCADE,
            evidence_id TEXT NOT NULL,
            cycle TEXT NOT NULL,
            capture_date TEXT NOT NULL,
            raw_theme TEXT NOT NULL,
            raw_subtheme TEXT NOT NULL,
            evidence_span TEXT NOT NULL,
            UNIQUE(posting_id, cycle, evidence_id)
        );

        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            cycle_id TEXT NOT NULL,
            executed_at TEXT NOT NULL,
            mode TEXT NOT NULL,
            source_count INTEGER NOT NULL,
            captured_rows INTEGER NOT NULL,
            new_postings INTEGER NOT NULL,
            recurring_postings INTEGER NOT NULL,
            failures INTEGER NOT NULL,
            paid_requests INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT ''
        );

        CREATE INDEX IF NOT EXISTS idx_postings_theme ON postings(canonical_theme_id);
        CREATE INDEX IF NOT EXISTS idx_postings_company ON postings(company);
        CREATE INDEX IF NOT EXISTS idx_captures_cycle ON captures(cycle);
        """
    )
    conn.executemany(
        """
        INSERT INTO themes(theme_id, slug, label, chapter_path, description)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(theme_id) DO UPDATE SET
            slug=excluded.slug,
            label=excluded.label,
            chapter_path=excluded.chapter_path,
            description=excluded.description
        """,
        [(s.theme_id, s.slug, s.label, s.chapter_path, s.description) for s in CONTROLLED_TAXONOMY],
    )
    conn.commit()
    return conn


def _cycle_sort_key(cycle: str) -> tuple[int, str]:
    match = re.search(r"(\d+)", cycle or "")
    return (int(match.group(1)) if match else 0, cycle or "")


def deduplicate_rows(rows: Iterable[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Collapse raw multi-cycle rows into URL-deduplicated canonical postings."""
    grouped: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    raw_row_count = 0
    raw_themes_all: set[str] = set()
    raw_subthemes_all: set[str] = set()
    raw_cycles_all: set[str] = set()

    for row in rows:
        raw_row_count += 1
        url = str(row.get("source_url") or row.get("url") or "").strip()
        canon_url = canonicalize_url(url)
        company = str(row.get("company") or "Unknown").strip()
        title = str(row.get("title") or row.get("role") or "Untitled").strip()
        pid = posting_id_for_url(canon_url, company, title)
        grouped[pid].append(row)
        if row.get("theme"):
            raw_themes_all.add(str(row["theme"]).strip())
        if row.get("subtheme"):
            raw_subthemes_all.add(str(row["subtheme"]).strip())
        if row.get("cycle"):
            raw_cycles_all.add(str(row["cycle"]).strip())

    canonical_postings: list[dict[str, Any]] = []
    for pid, group in grouped.items():
        group_sorted = sorted(
            group,
            key=lambda r: (str(r.get("capture_date") or ""), _cycle_sort_key(str(r.get("cycle") or ""))),
        )
        first = group_sorted[0]
        last = group_sorted[-1]
        source_url = str(last.get("source_url") or last.get("url") or "").strip()
        canon_url = canonicalize_url(source_url) or f"urn:ai-jobs:posting:{pid}"
        company = str(last.get("company") or first.get("company") or "Unknown").strip()
        title = str(last.get("title") or last.get("role") or first.get("title") or "Untitled").strip()

        cycles = sorted({str(r.get("cycle") or "").strip() for r in group_sorted if r.get("cycle")}, key=_cycle_sort_key)
        dates = sorted({str(r.get("capture_date") or "").strip() for r in group_sorted if r.get("capture_date")})
        raw_themes = sorted({str(r.get("theme") or "").strip() for r in group_sorted if r.get("theme")})
        raw_subthemes = sorted({str(r.get("subtheme") or "").strip() for r in group_sorted if r.get("subtheme")})
        spans = []
        seen_spans: set[str] = set()
        for r in group_sorted:
            span = str(r.get("evidence_span") or r.get("exact_evidence_span") or r.get("span") or "").strip()
            if span and span not in seen_spans:
                seen_spans.add(span)
                spans.append(span)

        # Vote across captured themes using controlled classifier
        theme_votes: Counter[str] = Counter()
        secondary_votes: Counter[str] = Counter()
        for r in group_sorted:
            p_tid, sec_tids = classify_theme(
                str(r.get("theme") or ""),
                str(r.get("subtheme") or ""),
                str(r.get("title") or r.get("role") or ""),
                str(r.get("evidence_span") or r.get("exact_evidence_span") or ""),
            )
            theme_votes[p_tid] += 1
            for s_tid in sec_tids:
                secondary_votes[s_tid] += 1

        primary_tid = theme_votes.most_common(1)[0][0]
        secondary_tids = [
            tid
            for tid, _ in sorted(
                ((t, c) for t, c in (theme_votes + secondary_votes).items() if t != primary_tid),
                key=lambda kv: (-kv[1], kv[0]),
            )[:2]
        ]

        canonical_postings.append(
            {
                "posting_id": pid,
                "canonical_url": canon_url,
                "source_url": source_url,
                "company": company,
                "title": title,
                "canonical_theme_id": primary_tid,
                "canonical_theme": TAXONOMY_BY_ID[primary_tid].label,
                "secondary_theme_ids": secondary_tids,
                "first_seen_date": dates[0] if dates else "",
                "last_seen_date": dates[-1] if dates else "",
                "first_cycle": cycles[0] if cycles else "",
                "last_cycle": cycles[-1] if cycles else "",
                "capture_count": len(group_sorted),
                "cycles": cycles,
                "raw_themes": raw_themes,
                "raw_subthemes": raw_subthemes[:8],
                "evidence_spans": spans[:5],
                "source_quality": str(last.get("source_quality") or last.get("quality") or ""),
                "confidence": str(last.get("confidence") or "medium"),
                "limitation": str(last.get("limitation") or last.get("limitations") or ""),
                "_captures": [
                    {
                        "evidence_id": str(r.get("evidence_id") or f"{r.get('cycle','run')}-{idx}"),
                        "cycle": str(r.get("cycle") or "unknown"),
                        "capture_date": str(r.get("capture_date") or ""),
                        "raw_theme": str(r.get("theme") or ""),
                        "raw_subtheme": str(r.get("subtheme") or ""),
                        "evidence_span": str(r.get("evidence_span") or r.get("exact_evidence_span") or ""),
                    }
                    for idx, r in enumerate(group_sorted, start=1)
                ],
            }
        )

    canonical_postings.sort(key=lambda p: (-p["capture_count"], p["company"].lower(), p["title"].lower()))
    stats = {
        "raw_row_count": raw_row_count,
        "unique_posting_count": len(canonical_postings),
        "duplicate_rows_collapsed": raw_row_count - len(canonical_postings),
        "duplicate_rate_pct": round(((raw_row_count - len(canonical_postings)) / raw_row_count * 100.0), 2) if raw_row_count else 0.0,
        "unique_company_count": len({p["company"] for p in canonical_postings}),
        "raw_theme_label_count": len(raw_themes_all),
        "raw_subtheme_label_count": len(raw_subthemes_all),
        "controlled_theme_count": len(CONTROLLED_TAXONOMY),
        "raw_cycle_count": len(raw_cycles_all),
    }
    return canonical_postings, stats


def upsert_postings(conn: sqlite3.Connection, postings: Iterable[Mapping[str, Any]]) -> tuple[int, int]:
    """Insert or incrementally merge canonical postings into SQLite.

    Returns (new_count, updated_count).
    """
    new_count = 0
    updated_count = 0
    for p in postings:
        existing = conn.execute(
            "SELECT * FROM postings WHERE canonical_url = ?",
            (p["canonical_url"],),
        ).fetchone()
        if existing is None:
            new_count += 1
            conn.execute(
                """
                INSERT INTO postings(
                    posting_id, canonical_url, source_url, company, title,
                    canonical_theme_id, secondary_theme_ids,
                    first_seen_date, last_seen_date, first_cycle, last_cycle,
                    capture_count, cycles_json, raw_themes_json, raw_subthemes_json,
                    evidence_spans_json, source_quality, confidence, limitation
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    p["posting_id"],
                    p["canonical_url"],
                    p["source_url"],
                    p["company"],
                    p["title"],
                    p["canonical_theme_id"],
                    json.dumps(p["secondary_theme_ids"]),
                    p["first_seen_date"],
                    p["last_seen_date"],
                    p["first_cycle"],
                    p["last_cycle"],
                    int(p["capture_count"]),
                    json.dumps(p["cycles"]),
                    json.dumps(p["raw_themes"]),
                    json.dumps(p["raw_subthemes"]),
                    json.dumps(p["evidence_spans"]),
                    p["source_quality"],
                    p["confidence"],
                    p["limitation"],
                ),
            )
            pid = p["posting_id"]
        else:
            updated_count += 1
            pid = existing["posting_id"]
            merged_cycles = sorted(set(json.loads(existing["cycles_json"])) | set(p["cycles"]), key=_cycle_sort_key)
            merged_themes = sorted(set(json.loads(existing["raw_themes_json"])) | set(p["raw_themes"]))
            merged_subthemes = sorted(set(json.loads(existing["raw_subthemes_json"])) | set(p["raw_subthemes"]))[:8]
            existing_spans = json.loads(existing["evidence_spans_json"])
            for sp in p["evidence_spans"]:
                if sp and sp not in existing_spans:
                    existing_spans.append(sp)
            merged_spans = existing_spans[:5]
            dates = sorted(d for d in [existing["first_seen_date"], existing["last_seen_date"], p["first_seen_date"], p["last_seen_date"]] if d)
            conn.execute(
                """
                UPDATE postings SET
                    last_seen_date = ?,
                    last_cycle = ?,
                    capture_count = ?,
                    cycles_json = ?,
                    raw_themes_json = ?,
                    raw_subthemes_json = ?,
                    evidence_spans_json = ?
                WHERE posting_id = ?
                """,
                (
                    dates[-1] if dates else existing["last_seen_date"],
                    merged_cycles[-1] if merged_cycles else existing["last_cycle"],
                    max(int(existing["capture_count"]), len(merged_cycles)),
                    json.dumps(merged_cycles),
                    json.dumps(merged_themes),
                    json.dumps(merged_subthemes),
                    json.dumps(merged_spans),
                    pid,
                ),
            )
        for cap in p.get("_captures", []):
            conn.execute(
                """
                INSERT OR IGNORE INTO captures(
                    posting_id, evidence_id, cycle, capture_date,
                    raw_theme, raw_subtheme, evidence_span
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    cap["evidence_id"],
                    cap["cycle"],
                    cap["capture_date"],
                    cap["raw_theme"],
                    cap["raw_subtheme"],
                    cap["evidence_span"],
                ),
            )
    conn.commit()
    return new_count, updated_count


def export_canonical_artifacts(
    conn: sqlite3.Connection,
    json_path: Path,
    md_path: Path,
    *,
    source_stats: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Export compact deduplicated JSON and Markdown synthesis from SQLite."""
    rows = conn.execute(
        """
        SELECT p.*, t.label AS theme_label, t.slug AS theme_slug, t.chapter_path
        FROM postings p
        JOIN themes t ON t.theme_id = p.canonical_theme_id
        ORDER BY p.capture_count DESC, LOWER(p.company), LOWER(p.title)
        """
    ).fetchall()

    postings_out: list[dict[str, Any]] = []
    theme_postings: Counter[str] = Counter()
    theme_companies: dict[str, set[str]] = defaultdict(set)
    theme_captures: Counter[str] = Counter()
    company_postings: Counter[str] = Counter()
    company_themes: dict[str, Counter[str]] = defaultdict(Counter)

    total_captures = 0
    for r in rows:
        tid = r["canonical_theme_id"]
        company = r["company"]
        cap_count = int(r["capture_count"])
        total_captures += cap_count
        theme_postings[tid] += 1
        theme_companies[tid].add(company)
        theme_captures[tid] += cap_count
        company_postings[company] += 1
        company_themes[company][tid] += 1

        postings_out.append(
            {
                "posting_id": r["posting_id"],
                "source_url": r["source_url"],
                "company": company,
                "title": r["title"],
                "theme_id": tid,
                "theme": r["theme_label"],
                "secondary_theme_ids": json.loads(r["secondary_theme_ids"]),
                "first_seen_date": r["first_seen_date"],
                "last_seen_date": r["last_seen_date"],
                "first_cycle": r["first_cycle"],
                "last_cycle": r["last_cycle"],
                "capture_count": cap_count,
                "evidence_spans": json.loads(r["evidence_spans_json"]),
                "raw_themes": json.loads(r["raw_themes_json"])[:4],
                "source_quality": r["source_quality"],
                "confidence": r["confidence"],
            }
        )

    theme_summary = []
    for spec in CONTROLLED_TAXONOMY:
        tid = spec.theme_id
        theme_summary.append(
            {
                "theme_id": tid,
                "slug": spec.slug,
                "label": spec.label,
                "chapter_path": spec.chapter_path,
                "description": spec.description,
                "unique_postings": theme_postings[tid],
                "unique_companies": len(theme_companies[tid]),
                "raw_captures": theme_captures[tid],
            }
        )
    theme_summary.sort(key=lambda x: (-x["unique_postings"], x["theme_id"]))

    top_companies = [
        {
            "company": comp,
            "unique_postings": cnt,
            "top_theme_id": company_themes[comp].most_common(1)[0][0],
            "top_theme": TAXONOMY_BY_ID[company_themes[comp].most_common(1)[0][0]].label,
            "theme_count": len(company_themes[comp]),
        }
        for comp, cnt in company_postings.most_common(30)
    ]

    summary = {
        "unique_postings": len(postings_out),
        "unique_companies": len(company_postings),
        "total_raw_captures": total_captures,
        "duplicate_captures_collapsed": max(0, total_captures - len(postings_out)),
        "duplicate_rate_pct": round((total_captures - len(postings_out)) / total_captures * 100.0, 2) if total_captures else 0.0,
        "controlled_themes": len(CONTROLLED_TAXONOMY),
        "recurring_postings": sum(1 for p in postings_out if p["capture_count"] > 1),
        "single_capture_postings": sum(1 for p in postings_out if p["capture_count"] == 1),
    }
    if source_stats:
        summary["raw_theme_labels_before"] = source_stats.get("raw_theme_label_count", 0)
        summary["raw_subtheme_labels_before"] = source_stats.get("raw_subtheme_label_count", 0)
        summary["raw_cycles_merged"] = source_stats.get("raw_cycle_count", 0)

    payload = {
        "contract": CANONICAL_CONTRACT,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "themes": theme_summary,
        "top_companies": top_companies,
        "postings": postings_out,
    }

    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    md_lines = [
        "# Canonical Deduplicated AI Jobs Expansion Synthesis",
        "",
        "This report is generated directly from the URL-deduplicated SQLite canonical store (`data/canonical/expansion.sqlite`).",
        "All counts reflect **unique job posting URLs** mapped onto the controlled 15-theme taxonomy rather than raw multi-cycle capture counts.",
        "",
        "## Deduplication & Normalization Audit",
        "",
        f"- **Raw promoted captures ingested:** {summary['total_raw_captures']:,}",
        f"- **Unique canonical postings (by URL):** {summary['unique_postings']:,}",
        f"- **Duplicate captures collapsed:** {summary['duplicate_captures_collapsed']:,} ({summary['duplicate_rate_pct']}%)",
        f"- **Unique companies:** {summary['unique_companies']:,}",
        f"- **Controlled taxonomy themes:** {summary['controlled_themes']} (collapsed from {summary.get('raw_theme_labels_before', 'N/A')} free-text theme variants)",
        f"- **Single-capture postings:** {summary['single_capture_postings']:,} | **Recurring postings (2+ cycles):** {summary['recurring_postings']:,}",
        "",
        "## Controlled Theme Distribution (Unique Postings)",
        "",
        "| ID | Canonical Theme | Unique Postings | Unique Companies | Raw Captures | Research Chapter |",
        "|---|---|---:|---:|---:|---|",
    ]
    for t in theme_summary:
        md_lines.append(
            f"| `{t['theme_id']}` | {t['label']} | {t['unique_postings']} | {t['unique_companies']} | {t['raw_captures']} | `{t['chapter_path']}` |"
        )
    md_lines.extend(
        [
            "",
            "## Top 20 Companies by Unique Postings",
            "",
            "| Company | Unique Postings | Primary Theme | Distinct Themes |",
            "|---|---:|---|---:|",
        ]
    )
    for c in top_companies[:20]:
        md_lines.append(
            f"| {c['company']} | {c['unique_postings']} | `{c['top_theme_id']}` {c['top_theme']} | {c['theme_count']} |"
        )
    md_lines.extend(
        [
            "",
            "## Method & Limitations",
            "",
            "- URL canonicalization strips tracking query parameters (`utm_*`, `gh_src`, `lever-*`, etc.) and normalizes trailing slashes.",
            "- Company counts reflect public ATS availability and selection scope, not total employer hiring volume or market share.",
            "- Raw historical theme labels and exact evidence spans remain preserved inside `data/canonical/expansion.sqlite`.",
        ]
    )
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return payload


def build_canonical_from_index(
    source_index: Path = DEFAULT_SOURCE_INDEX,
    db_path: Path = DEFAULT_DB_PATH,
    json_export: Path = DEFAULT_JSON_EXPORT,
    md_export: Path = DEFAULT_MD_EXPORT,
    *,
    rebuild: bool = True,
) -> dict[str, Any]:
    raw_doc = json.loads(source_index.read_text(encoding="utf-8"))
    rows = raw_doc.get("rows", [])
    postings, stats = deduplicate_rows(rows)
    if rebuild and db_path.exists():
        db_path.unlink()
    conn = init_db(db_path)
    try:
        new_count, updated_count = upsert_postings(conn, postings)
        conn.execute(
            """
            INSERT OR REPLACE INTO runs(
                run_id, cycle_id, executed_at, mode, source_count,
                captured_rows, new_postings, recurring_postings, failures, paid_requests, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"import-{source_index.stem}",
                "v5105-import",
                datetime.now(timezone.utc).isoformat(),
                "import_index",
                stats["unique_company_count"],
                stats["raw_row_count"],
                new_count,
                stats["duplicate_rows_collapsed"],
                0,
                0,
                f"Imported and deduplicated from {source_index.name}",
            ),
        )
        conn.commit()
        payload = export_canonical_artifacts(conn, json_export, md_export, source_stats=stats)
        payload["import_stats"] = stats
        return payload
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build canonical deduplicated SQLite/JSON store from expansion theme index.")
    parser.add_argument("--source-index", type=Path, default=DEFAULT_SOURCE_INDEX)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--json-export", type=Path, default=DEFAULT_JSON_EXPORT)
    parser.add_argument("--md-export", type=Path, default=DEFAULT_MD_EXPORT)
    parser.add_argument("--no-rebuild", action="store_true", help="Merge into existing SQLite DB instead of rebuilding.")
    args = parser.parse_args(argv)

    result = build_canonical_from_index(
        source_index=args.source_index,
        db_path=args.db,
        json_export=args.json_export,
        md_export=args.md_export,
        rebuild=not args.no_rebuild,
    )
    print(json.dumps(result["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
