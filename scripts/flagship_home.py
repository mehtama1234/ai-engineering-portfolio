#!/usr/bin/env python3
"""Flagship home page (site/index.html) renderer for AI Engineering Portfolio.

Pure Python 3.10+ stdlib only. Renders:
  1. Executive hero with key platform metrics and direct CTAs (tour.html, command-center.html, products.html, control-plane.html).
  2. Live 18-receipt verified status strip backed by experiments/results/command_center_snapshot.json
     with dual-mode runtime-mode.json -> /api/command-center/snapshot refresh (zero 404s on static Pages).
  3. Interactive 3-click "Choose Your 2-Minute Guided Tour" role selector (5 roles x 4 curated pages).
  4. 6-card Flagship Labs showcase grid with inline theme-aware SVG badges and direct links.
  5. Optional architecture visuals (pipeline_svg_html, ladder_svg_html) and 10-chapter curriculum grid.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_PATH = REPO_ROOT / "experiments" / "results" / "command_center_snapshot.json"
CANON_PATH = REPO_ROOT / "reports" / "canonical-expansion-index.json"
MANIFEST_PATH = REPO_ROOT / "factory" / "manifest.json"


def _esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")


ROLE_TOURS: list[dict[str, Any]] = [
    {
        "id": "cto",
        "label": "CTO/VP Eng",
        "tagline": "Verify platform integrity, unit economics, compliance posture, and shippable product breadth in 2 minutes.",
        "pages": [
            {
                "title": "Live Telemetry Command Center",
                "href": "command-center.html",
                "tag": "21/21 Receipts",
                "why": "Inspect all 21 SHA-256 and Merkle-verified receipts across 5 platform layers.",
            },
            {
                "title": "Enterprise AI FinOps & Carbon",
                "href": "finops-lab.html",
                "tag": "Break-Even QPS",
                "why": "Compare API vs. reserved GPU vs. hybrid cascading economics and grid carbon intensity.",
            },
            {
                "title": "Compliance & Governance Pack",
                "href": "compliance.html",
                "tag": "Audit Controls",
                "why": "Review NIST AI RMF, EU AI Act, and OWASP LLM Top-10 control coverage.",
            },
            {
                "title": "9 Flagship Deployable Products",
                "href": "products.html",
                "tag": "50 Packages",
                "why": "Test all 9 deployable products wrapping 50 standalone zero-dependency packages.",
            },
        ],
    },
    {
        "id": "infra",
        "label": "Staff AI Infra",
        "tagline": "Stress-test GPU arithmetic intensity, 3D training goodput, 6-hop routing resilience, and P1 incident drills.",
        "pages": [
            {
                "title": "GPU Roofline Simulator",
                "href": "roofline.html",
                "tag": "Prefill vs Decode",
                "why": "Model H100/B200 HBM bandwidth ceilings, KV-cache pressure, and TTFT/TPOT budgets.",
            },
            {
                "title": "3D Distributed Cluster Lab",
                "href": "cluster-lab.html",
                "tag": "64-4,096 GPUs",
                "why": "Simulate DP/TP/PP/EP, NVLink vs. InfiniBand, MTBF rollbacks, and effective MFU.",
            },
            {
                "title": "6-Hop Live Control Plane",
                "href": "control-plane.html",
                "tag": "Chaos Game-Day",
                "why": "Trace live requests through TrustPlane, InferLens, AgentBox, VeriCite, Gatekeeper, PilotPulse.",
            },
            {
                "title": "P1 Incident War-Room",
                "href": "war-room.html",
                "tag": "8/8 Drills",
                "why": "Diagnose and patch realistic production outages with deterministic rollback receipts.",
            },
        ],
    },
    {
        "id": "security",
        "label": "AI Security Lead",
        "tagline": "Evaluate adversarial prompt-injection defenses, Pareto defense trade-offs, and policy-as-code enforcement.",
        "pages": [
            {
                "title": "Adversarial Red-Team Harness",
                "href": "redteam.html",
                "tag": "Injection & PII",
                "why": "Run deterministic jailbreak, encoding-bypass, and secret-exfiltration attack suites.",
            },
            {
                "title": "Compliance & Audit Controls",
                "href": "compliance.html",
                "tag": "Signed Pack",
                "why": "Verify tamper-evident audit chains, PII redaction gates, and regulatory control mappings.",
            },
            {
                "title": "Pareto Defense Arena",
                "href": "arena.html",
                "tag": "ASR vs Latency",
                "why": "Compare defense stacks across attack success rate, false positives, and p95 overhead.",
            },
            {
                "title": "6-Hop Control Plane Firewall",
                "href": "control-plane.html",
                "tag": "MCP Allowlist",
                "why": "Inspect TrustPlane input sanitization and AgentBox HMAC-SHA256 tool capability enforcement.",
            },
        ],
    },
    {
        "id": "applied",
        "label": "Applied AI/Agents",
        "tagline": "Inspect hybrid retrieval provenance, 50-turn agent memory compaction, DAG replay, and DPO/RLHF alignment.",
        "pages": [
            {
                "title": "Hybrid RAG Diagnostics Lab",
                "href": "rag-lab.html",
                "tag": "BM25 + Dense",
                "why": "Measure chunk provenance, citation faithfulness, and recall@k across retrieval pipelines.",
            },
            {
                "title": "Long-Horizon Agent Memory Lab",
                "href": "memory-lab.html",
                "tag": "50-Turn Recall",
                "why": "Compare Raw Append, Sliding Window, Rolling Summary, and Hierarchical compaction.",
            },
            {
                "title": "Multi-Agent DAG Debugger",
                "href": "agent-debugger.html",
                "tag": "Trace Replay",
                "why": "Step through bounded agent trajectories, tool-call contracts, and runaway loop breakers.",
            },
            {
                "title": "Post-Training & KL Alignment Lab",
                "href": "posttrain-lab.html",
                "tag": "DPO / RLHF",
                "why": "Audit preference pair hygiene, reward hacking drift, and KL divergence constraints.",
            },
        ],
    },
    {
        "id": "recruiter",
        "label": "Technical Recruiter",
        "tagline": "Verify runnable engineering proof, timed Staff capstone results, and role-mapped hiring briefs in under 2 minutes.",
        "pages": [
            {
                "title": "Role-Mapped Hiring Briefings",
                "href": "briefings.html",
                "tag": "3,341 Postings",
                "why": "Review concise capability briefs mapped directly to real employer hiring rubrics.",
            },
            {
                "title": "Cryptographic Skill Passport",
                "href": "passport.html",
                "tag": "SHA-256 Proof",
                "why": "Verify signed, reproducible proof artifacts backed by automated test suites.",
            },
            {
                "title": "Staff AI Certification Exam",
                "href": "certification.html",
                "tag": "12 Challenges",
                "why": "Inspect the 6-domain practical Staff capstone exam and downloadable Web Crypto transcript.",
            },
            {
                "title": "Executive Showcase",
                "href": "showcase.html",
                "tag": "Full Index",
                "why": "Scan top highlights across systems, benchmarks, labs, and standalone packages.",
            },
        ],
    },
]


FLAGSHIP_LABS: list[dict[str, str]] = [
    {
        "id": "command-center",
        "title": "Command Center",
        "href": "command-center.html",
        "category": "Live Telemetry",
        "metric": "21/21 Verified Receipts",
        "summary": "Sense-to-Silicon system map verifying all 21 SHA-256 receipts and the Merkle attestation root across 5 layers.",
        "svg": (
            '<svg class="fh-badge-svg" viewBox="0 0 36 36" width="36" height="36" aria-hidden="true">'
            '<rect x="3" y="3" width="30" height="30" rx="6" fill="var(--peach-soft)" stroke="var(--rust)" stroke-width="1.5"/>'
            '<circle cx="18" cy="18" r="8" fill="none" stroke="var(--rust-dark)" stroke-width="1.6"/>'
            '<path d="M18 10v8l5 3" fill="none" stroke="var(--rust-dark)" stroke-width="1.8" stroke-linecap="round"/>'
            '<circle cx="18" cy="18" r="2" fill="var(--rust-dark)"/>'
            "</svg>"
        ),
    },
    {
        "id": "control-plane",
        "title": "Control Plane",
        "href": "control-plane.html",
        "category": "Runtime Gateway",
        "metric": "6-Hop · 10/10 Chaos",
        "summary": "Live 6-hop gateway (TrustPlane, InferLens, AgentBox, VeriCite, Gatekeeper, PilotPulse) with chaos game-day verification.",
        "svg": (
            '<svg class="fh-badge-svg" viewBox="0 0 36 36" width="36" height="36" aria-hidden="true">'
            '<rect x="3" y="3" width="30" height="30" rx="6" fill="var(--peach-soft)" stroke="var(--rust)" stroke-width="1.5"/>'
            '<path d="M9 12h18M9 18h18M9 24h18" stroke="var(--rust-dark)" stroke-width="1.6" stroke-linecap="round"/>'
            '<circle cx="14" cy="12" r="2.2" fill="var(--rust-dark)"/>'
            '<circle cx="22" cy="18" r="2.2" fill="var(--rust-dark)"/>'
            '<circle cx="16" cy="24" r="2.2" fill="var(--rust-dark)"/>'
            "</svg>"
        ),
    },
    {
        "id": "war-room",
        "title": "P1 War-Room",
        "href": "war-room.html",
        "category": "Incident Response",
        "metric": "8/8 Drills Passed",
        "summary": "Interactive production outage simulator covering KV-cache OOM, prompt-injection bypass, drift spikes, and failover.",
        "svg": (
            '<svg class="fh-badge-svg" viewBox="0 0 36 36" width="36" height="36" aria-hidden="true">'
            '<rect x="3" y="3" width="30" height="30" rx="6" fill="var(--peach-soft)" stroke="var(--rust)" stroke-width="1.5"/>'
            '<path d="M18 9l9 16H9z" fill="none" stroke="var(--rust-dark)" stroke-width="1.7" stroke-linejoin="round"/>'
            '<path d="M18 15v5" stroke="var(--rust-dark)" stroke-width="1.8" stroke-linecap="round"/>'
            '<circle cx="18" cy="22.5" r="1.2" fill="var(--rust-dark)"/>'
            "</svg>"
        ),
    },
    {
        "id": "roofline",
        "title": "GPU Roofline",
        "href": "roofline.html",
        "category": "Serving Physics",
        "metric": "H100 / B200 · FP8",
        "summary": "Arithmetic intensity and HBM bandwidth ceilings for 8B-405B LLM prefill, decode batching, and KV-cache quantization.",
        "svg": (
            '<svg class="fh-badge-svg" viewBox="0 0 36 36" width="36" height="36" aria-hidden="true">'
            '<rect x="3" y="3" width="30" height="30" rx="6" fill="var(--peach-soft)" stroke="var(--rust)" stroke-width="1.5"/>'
            '<path d="M9 25V11M9 25h18" stroke="var(--rust-dark)" stroke-width="1.5" stroke-linecap="round"/>'
            '<path d="M10 24l8-10h9" fill="none" stroke="var(--rust-dark)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            '<circle cx="18" cy="14" r="2" fill="var(--rust-dark)"/>'
            "</svg>"
        ),
    },
    {
        "id": "cluster-lab",
        "title": "Distributed Cluster Lab",
        "href": "cluster-lab.html",
        "category": "3D Parallelism",
        "metric": "64-4,096 GPUs",
        "summary": "Deterministic DP/TP/PP/EP and FSDP simulator modeling NVLink vs. InfiniBand, failure rollback overhead, and run cost.",
        "svg": (
            '<svg class="fh-badge-svg" viewBox="0 0 36 36" width="36" height="36" aria-hidden="true">'
            '<rect x="3" y="3" width="30" height="30" rx="6" fill="var(--peach-soft)" stroke="var(--rust)" stroke-width="1.5"/>'
            '<rect x="9" y="9" width="6" height="6" rx="1" fill="var(--rust-dark)"/>'
            '<rect x="21" y="9" width="6" height="6" rx="1" fill="var(--rust-dark)"/>'
            '<rect x="9" y="21" width="6" height="6" rx="1" fill="var(--rust-dark)"/>'
            '<rect x="21" y="21" width="6" height="6" rx="1" fill="var(--rust-dark)"/>'
            '<path d="M15 12h6M12 15v6M24 15v6M15 24h6" stroke="var(--rust-dark)" stroke-width="1.4"/>'
            "</svg>"
        ),
    },
    {
        "id": "certification",
        "title": "Staff Certification Exam",
        "href": "certification.html",
        "category": "Practical Capstone",
        "metric": "12 Challenges · 6 Domains",
        "summary": "Timed Staff AI Engineering practical exam with programmatic grading and downloadable Web Crypto SHA-256 transcript.",
        "svg": (
            '<svg class="fh-badge-svg" viewBox="0 0 36 36" width="36" height="36" aria-hidden="true">'
            '<rect x="3" y="3" width="30" height="30" rx="6" fill="var(--peach-soft)" stroke="var(--rust)" stroke-width="1.5"/>'
            '<circle cx="18" cy="15" r="5.5" fill="none" stroke="var(--rust-dark)" stroke-width="1.6"/>'
            '<path d="M15 20l-2 7 5-2.5L23 27l-2-7" fill="none" stroke="var(--rust-dark)" stroke-width="1.6" stroke-linejoin="round"/>'
            '<path d="M15.8 15l1.6 1.6 3-3" fill="none" stroke="var(--rust-dark)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
            "</svg>"
        ),
    },
]


def _load_default_snapshot() -> dict[str, Any]:
    if SNAPSHOT_PATH.exists():
        try:
            data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "payload" in data:
                return data
        except (OSError, json.JSONDecodeError):
            pass

    src_dir = str(REPO_ROOT / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    try:
        from ai_jobs.command_center import load_or_build_snapshot

        return load_or_build_snapshot(root=REPO_ROOT, snapshot_path=SNAPSHOT_PATH)
    except Exception:
        return {
            "contract": "ai-portfolio.command-center-snapshot.v1",
            "payload": {
                "summary": {
                    "receipts_total": 21,
                    "receipts_verified": 0,
                    "receipts_degraded": 0,
                    "receipts_missing": 21,
                    "layers_total": 5,
                    "layers_healthy": 0,
                    "all_verified": False,
                    "overall_status": "DEGRADED",
                },
                "layers": [],
                "receipts": [],
            },
            "merkle_root": "",
            "receipt_sha256": "",
        }


def _load_default_canon() -> dict[str, Any]:
    if CANON_PATH.exists():
        try:
            data = json.loads(CANON_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {"summary": {"unique_postings": 3341, "unique_companies": 389}}


def _load_default_chapters() -> list[dict[str, Any]]:
    if MANIFEST_PATH.exists():
        try:
            data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            projects = data.get("projects", [])
            if isinstance(projects, list):
                return [p for p in projects if isinstance(p, dict) and p.get("kind") == "chapter"]
        except (OSError, json.JSONDecodeError):
            pass
    return []


def _extract_snapshot_summary(snapshot: dict[str, Any]) -> dict[str, Any]:
    payload = snapshot.get("payload") if isinstance(snapshot.get("payload"), dict) else {}
    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    receipts_total = int(summary.get("receipts_total", 21))
    receipts_verified = int(summary.get("receipts_verified", 0))
    layers_total = int(summary.get("layers_total", 5))
    layers_healthy = int(summary.get("layers_healthy", 0))
    all_verified = bool(summary.get("all_verified", receipts_verified == receipts_total and receipts_total > 0))
    overall_status = str(summary.get("overall_status", "HEALTHY" if all_verified else "DEGRADED"))
    merkle_root = str(
        snapshot.get("merkle_root")
        or (snapshot.get("attestation") or {}).get("merkle_root")
        or ""
    )
    merkle_prefix = merkle_root[:16] if merkle_root else "unverified"
    return {
        "receipts_total": receipts_total,
        "receipts_verified": receipts_verified,
        "layers_total": layers_total,
        "layers_healthy": layers_healthy,
        "all_verified": all_verified,
        "overall_status": overall_status,
        "merkle_root": merkle_root,
        "merkle_prefix": merkle_prefix,
    }


def _render_role_cards(role: dict[str, Any]) -> str:
    cards: list[str] = []
    for idx, page in enumerate(role["pages"], start=1):
        cards.append(
            f'<article class="fh-tour-card">'
            f'<div class="fh-tour-card__top">'
            f'<span class="fh-step-num">0{idx}</span>'
            f'<span class="fh-tag">{_esc(page["tag"])}</span>'
            f"</div>"
            f'<h3><a href="{_esc(page["href"])}">{_esc(page["title"])}</a></h3>'
            f'<p>{_esc(page["why"])}</p>'
            f'<a class="fh-card-link" href="{_esc(page["href"])}">Open page &#8594;</a>'
            f"</article>"
        )
    return "".join(cards)


def build_flagship_index_html(
    page_shell: Callable[..., str],
    *,
    snapshot: dict[str, Any] | None = None,
    canon: dict[str, Any] | None = None,
    ch_projects: list[dict[str, Any]] | None = None,
    done_pkgs: int = 50,
    done_chs: int = 10,
    exp_count: int = 10,
    pipeline_svg_html: str = "",
    ladder_svg_html: str = "",
) -> str:
    """Render flagship site/index.html wrapped by page_shell."""
    snap = snapshot if snapshot is not None else _load_default_snapshot()
    snap_sum = _extract_snapshot_summary(snap)
    canon_data = canon if canon is not None else _load_default_canon()
    canon_sum = canon_data.get("summary", {}) if isinstance(canon_data, dict) else {}
    unique_postings = int(canon_sum.get("unique_postings", 3341))
    unique_companies = int(canon_sum.get("unique_companies", 389))
    chapters = ch_projects if ch_projects is not None else _load_default_chapters()

    status_pill_class = "fh-pill fh-pill--ok" if snap_sum["all_verified"] else "fh-pill fh-pill--warn"

    default_role = ROLE_TOURS[0]
    role_buttons_html = "".join(
        f'<button type="button" class="fh-role-btn{" is-active" if idx == 0 else ""}" '
        f'data-role="{_esc(role["id"])}" aria-pressed="{"true" if idx == 0 else "false"}">'
        f'{_esc(role["label"])}</button>'
        for idx, role in enumerate(ROLE_TOURS)
    )
    initial_role_cards_html = _render_role_cards(default_role)

    flagship_cards_html = "".join(
        f'<article class="fh-lab-card" data-lab="{_esc(lab["id"])}">'
        f'<div class="fh-lab-card__head">'
        f'{lab["svg"]}'
        f'<div class="fh-lab-card__meta">'
        f'<span class="fh-tag">{_esc(lab["category"])}</span>'
        f'<span class="fh-metric">{_esc(lab["metric"])}</span>'
        f"</div>"
        f"</div>"
        f'<h3><a href="{_esc(lab["href"])}">{_esc(lab["title"])}</a></h3>'
        f'<p>{_esc(lab["summary"])}</p>'
        f'<a class="fh-card-link" href="{_esc(lab["href"])}">Launch lab &#8594;</a>'
        f"</article>"
        for lab in FLAGSHIP_LABS
    )

    arch_blocks: list[str] = []
    if pipeline_svg_html.strip():
        arch_blocks.append(
            f'<div class="fh-arch-panel">'
            f"<h3>Hiring Evidence to Verifiable Proof Pipeline</h3>"
            f'<div class="fh-svg-frame">{pipeline_svg_html}</div>'
            f'<div class="sd-strip"><strong>Meaning:</strong> Reading builds mental models; running the {done_pkgs} zero-dependency CLIs and tests produces auditable proof for every target AI engineering role.</div>'
            f"</div>"
        )
    if ladder_svg_html.strip():
        arch_blocks.append(
            f'<div class="fh-arch-panel">'
            f"<h3>Reading-Depth Ladder ({done_chs} Chapters · {done_pkgs} Packages · {exp_count} Labs)</h3>"
            f'<div class="fh-svg-frame">{ladder_svg_html}</div>'
            f"</div>"
        )

    arch_section_html = ""
    if arch_blocks:
        arch_section_html = (
            '<section class="sd-sec" id="fh-architecture">'
            "<h2>Architecture &amp; Evidence Pipeline</h2>"
            '<p class="sd-lead">Every subsystem connects real employer requirements to plain-language mechanics, standalone Python packages, and SHA-256 signed verification receipts.</p>'
            f'<div class="fh-arch-stack">{"".join(arch_blocks)}</div>'
            "</section>"
        )

    chapters_section_html = ""
    if chapters:
        doors_html = "".join(
            f'<article class="sd-card fh-chapter-card">'
            f'<div class="ev-pills"><span class="ev-pill">Chapter {int(c["chapter"]):02d}</span>'
            f'<span class="ev-pill ev-pill--rust">{_esc(c.get("theme_id", ""))}</span></div>'
            f'<h3><a href="chapter-{int(c["chapter"]):02d}.html">{_esc(c.get("title", ""))}</a></h3>'
            f'<p>{_esc(c.get("question", ""))}</p>'
            f'<p class="fh-chapter-profile">Profile: {_esc(c.get("profile", ""))}</p>'
            f"</article>"
            for c in chapters
        )
        chapters_section_html = (
            '<section class="sd-sec" id="fh-curriculum">'
            f"<h2>{len(chapters)} Sequential Chapters · Full AI Engineering Lifecycle</h2>"
            '<p class="sd-lead">Read in order from evaluation gates and retrieval through agents, inference, post-training, security, product ROI, clinical safety, robotics, and domain frontiers.</p>'
            f'<div class="sd-grid">{doors_html}</div>'
            "</section>"
        )

    extra_style = """
    .fh-eyebrow { display:inline-block; margin:0 0 14px; padding:4px 10px; border-radius:var(--radius-pill); background:var(--rust); color:var(--on-rust); font:600 12px/1.2 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; }
    .fh-status-strip { margin:24px 0 32px; background:var(--paper); border:1px solid var(--line-strong); border-left:4px solid var(--rust); border-radius:var(--radius-research); padding:16px 18px; display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:14px; box-sizing:border-box; }
    .fh-status-items { display:flex; flex-wrap:wrap; align-items:center; gap:10px 18px; min-width:0; }
    .fh-status-item { font:500 14px/1.35 var(--font-body); color:var(--ink); min-width:0; overflow-wrap:anywhere; }
    .fh-status-item strong { color:var(--ink); font-weight:700; }
    .fh-status-mono { font:600 13px/1.3 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--rust-dark); background:var(--peach-soft); padding:3px 8px; border-radius:var(--radius-mark); }
    .fh-pill { display:inline-block; padding:4px 10px; border-radius:var(--radius-pill); font:700 12px/1.2 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; }
    .fh-pill--ok { background:var(--rust); color:var(--on-rust); }
    .fh-pill--warn { background:var(--hold-wash); color:var(--hold); border:1px solid var(--hold); }
    .fh-mode-badge { display:inline-block; padding:3px 8px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--sand); color:var(--ink); font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; }
    .fh-status-link { font:600 13.5px/1.2 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; color:var(--link); text-decoration:none; white-space:nowrap; }
    .fh-status-link:hover, .fh-status-link:focus-visible { text-decoration:underline; outline:none; }
    .fh-tour-box { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:22px; box-sizing:border-box; }
    .fh-tour-head { display:flex; flex-wrap:wrap; align-items:flex-end; justify-content:space-between; gap:14px; margin-bottom:16px; }
    .fh-tour-head h2 { margin:0 0 6px; }
    .fh-tour-sub { margin:0; font:400 15.5px/1.5 var(--font-body); color:var(--muted); max-width:680px; }
    .fh-tour-ctas { display:flex; flex-wrap:wrap; gap:10px; }
    .fh-inline-btn { display:inline-block; padding:9px 14px; border-radius:var(--radius-mark); font:600 12.5px/1.1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; text-decoration:none; border:1px solid var(--line-strong); color:var(--ink); background:var(--sand); }
    .fh-inline-btn:hover, .fh-inline-btn:focus-visible { border-color:var(--rust); color:var(--rust-dark); outline:none; }
    .fh-inline-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .fh-inline-btn--primary:hover, .fh-inline-btn--primary:focus-visible { opacity:0.92; color:var(--on-rust); }
    .fh-role-bar { display:flex; flex-wrap:wrap; gap:8px; margin:0 0 14px; }
    .fh-role-btn { appearance:none; cursor:pointer; padding:8px 14px; border-radius:var(--radius-pill); border:1px solid var(--line-strong); background:var(--sand); color:var(--ink); font:600 13px/1.2 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; transition:background 0.15s ease, border-color 0.15s ease; }
    .fh-role-btn:hover, .fh-role-btn:focus-visible { border-color:var(--rust); outline:2px solid var(--rust); outline-offset:1px; }
    .fh-role-btn.is-active, .fh-role-btn[aria-pressed="true"] { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .fh-role-tagline { margin:0 0 16px; padding:10px 14px; background:var(--sand); border-radius:var(--radius-mark); font:500 14.5px/1.45 var(--font-body); color:var(--ink); }
    .fh-tour-grid { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:14px; }
    .fh-tour-card { background:var(--page); border:1px solid var(--line); border-radius:var(--radius-research); padding:16px; display:flex; flex-direction:column; gap:8px; min-width:0; box-sizing:border-box; }
    .fh-tour-card__top { display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap; }
    .fh-step-num { font:700 12px/1 var(--font-label); letter-spacing:0.06em; color:var(--muted); }
    .fh-tag { display:inline-block; padding:3px 8px; border-radius:var(--radius-pill); background:var(--peach-soft); color:var(--rust-dark); font:600 11.5px/1.2 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; }
    .fh-tour-card h3 { margin:0; font:600 17px/1.25 var(--font-display); color:var(--ink); }
    .fh-tour-card h3 a, .fh-lab-card h3 a, .fh-chapter-card h3 a { color:inherit; text-decoration:none; }
    .fh-tour-card h3 a:hover, .fh-lab-card h3 a:hover, .fh-chapter-card h3 a:hover { color:var(--link); text-decoration:underline; }
    .fh-tour-card p { margin:0; font:400 14px/1.45 var(--font-body); color:var(--muted); flex:1; }
    .fh-card-link { margin-top:4px; font:600 13px/1.2 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; color:var(--link); text-decoration:none; }
    .fh-card-link:hover, .fh-card-link:focus-visible { text-decoration:underline; outline:none; }
    .fh-labs-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px; }
    .fh-lab-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:18px 20px; display:flex; flex-direction:column; gap:10px; min-width:0; box-sizing:border-box; }
    .fh-lab-card__head { display:flex; align-items:center; justify-content:space-between; gap:12px; }
    .fh-lab-card__meta { display:flex; flex-direction:column; align-items:flex-end; gap:4px; min-width:0; }
    .fh-metric { font:600 12px/1.2 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--muted); text-align:right; }
    .fh-badge-svg { flex-shrink:0; display:block; }
    .fh-lab-card h3 { margin:0; font:600 19px/1.25 var(--font-display); color:var(--ink); }
    .fh-lab-card p { margin:0; font:400 14.5px/1.5 var(--font-body); color:var(--muted); flex:1; }
    .fh-arch-stack { display:grid; grid-template-columns:1fr; gap:20px; }
    .fh-arch-panel { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:18px 20px; min-width:0; box-sizing:border-box; }
    .fh-arch-panel h3 { margin:0 0 12px; font:600 18px/1.25 var(--font-display); color:var(--ink); }
    .fh-svg-frame { width:100%; overflow-x:auto; }
    .fh-chapter-profile { font-size:13px; color:var(--muted); }
    @media (max-width:960px) {
      .fh-tour-grid { grid-template-columns:repeat(2,minmax(0,1fr)); }
      .fh-labs-grid { grid-template-columns:repeat(2,minmax(0,1fr)); }
    }
    @media (max-width:640px) {
      .fh-tour-box { padding:16px; }
      .fh-tour-grid { grid-template-columns:1fr; }
      .fh-labs-grid { grid-template-columns:1fr; }
      .fh-status-strip { padding:14px; }
    }
    """

    snapshot_embed = _safe_json_for_script(snap_sum)
    role_tours_embed = _safe_json_for_script(ROLE_TOURS)

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <p class="fh-eyebrow">SENSE TO SILICON · VERIFIED AI ENGINEERING PLATFORM</p>
          <h1>Production AI systems from GPU roofline physics to cryptographic proof.</h1>
          <p class="sd-hero__ans">Built from {unique_postings:,} deduplicated AI job postings across {unique_companies:,} companies: {done_pkgs} standalone zero-dependency Python packages, 9 deployable products, a 6-hop live control plane, and {snap_sum["receipts_total"]} SHA-256 verified receipts.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="studio/index.html">Launch Signal Desk v0.4 Studio</a>
            <a class="sd-btn" href="tour.html">Start 3-Min Guided Tour</a>
            <a class="sd-btn" href="flagships.html">Playbook Flagships</a>
          </div>
          <p style="margin:14px 0 0;font:500 13px/1.5 var(--font-label);letter-spacing:0.04em;opacity:0.86;">
            Quick links:
            <a href="s2s/index.html" style="color:var(--on-espresso);text-decoration:underline;margin-left:6px;">Scale Model</a> ·
            <a href="deck.html" style="color:var(--on-espresso);text-decoration:underline;">12-Slide Deck</a> ·
            <a href="one-pager.html" style="color:var(--on-espresso);text-decoration:underline;">1-Page Brief</a> ·
            <a href="command-center.html" style="color:var(--on-espresso);text-decoration:underline;">Command Center</a> ·
            <a href="control-plane.html" style="color:var(--on-espresso);text-decoration:underline;">6-Hop Control Plane</a>
          </p>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong id="fh-hero-receipts">{snap_sum["receipts_verified"]}/{snap_sum["receipts_total"]}</strong><span>Verified Receipts</span></div>
          <div class="sd-stat"><strong>{done_pkgs}/50</strong><span>Zero-Dep Packages</span></div>
          <div class="sd-stat"><strong>{unique_postings:,}</strong><span>Unique Postings</span></div>
          <div class="sd-stat"><strong>{unique_companies:,}</strong><span>Companies Tracked</span></div>
        </div>
      </div>
    </section>
    <main class="sd-wrap">
      <section class="fh-status-strip" id="fh-status-strip" aria-label="Live receipt verification status">
        <div class="fh-status-items">
          <span class="{status_pill_class}" id="fh-status-pill">{_esc(snap_sum["overall_status"])}</span>
          <span class="fh-status-item"><strong id="fh-receipt-count">{snap_sum["receipts_verified"]}/{snap_sum["receipts_total"]}</strong> Verified Receipts</span>
          <span class="fh-status-item"><strong id="fh-layer-count">{snap_sum["layers_healthy"]}/{snap_sum["layers_total"]}</strong> Healthy Layers</span>
          <span class="fh-status-mono" id="fh-merkle-prefix" title="{_esc(snap_sum["merkle_root"])}">Merkle {_esc(snap_sum["merkle_prefix"])}&hellip;</span>
          <span class="fh-mode-badge" id="fh-mode-badge">STATIC VERIFIED</span>
        </div>
        <a class="fh-status-link" href="command-center.html">Inspect all {snap_sum["receipts_total"]} receipts &#8594;</a>
      </section>

      <section class="sd-sec fh-tour-box" id="fh-role-tour" aria-label="Role-based 2-minute guided tour">
        <div class="fh-tour-head">
          <div>
            <h2>Choose Your 2-Minute Guided Tour</h2>
            <p class="fh-tour-sub">Select your role to filter the 4 highest-signal interactive pages, or launch the full 5-step walkthrough.</p>
          </div>
          <div class="fh-tour-ctas">
            <a class="fh-inline-btn fh-inline-btn--primary" href="tour.html">5-Step Guided Tour &#8594;</a>
            <a class="fh-inline-btn" href="products.html">All 9 Products &#8594;</a>
          </div>
        </div>
        <div class="fh-role-bar" role="group" aria-label="Select reader role">
          {role_buttons_html}
        </div>
        <p class="fh-role-tagline" id="fh-role-tagline">{_esc(default_role["tagline"])}</p>
        <div class="fh-tour-grid" id="fh-role-grid" aria-live="polite">
          {initial_role_cards_html}
        </div>
      </section>

      <section class="sd-sec" id="fh-flagship-labs">
        <h2>Flagship Interactive Labs &amp; Verification Systems</h2>
        <p class="sd-lead">Six runnable systems spanning live telemetry, 6-hop control-plane routing, P1 outage drills, GPU roofline physics, 3D cluster training goodput, and a timed Staff capstone exam.</p>
        <div class="fh-labs-grid">
          {flagship_cards_html}
        </div>
      </section>

      {arch_section_html}
      {chapters_section_html}
    </main>
    <script id="fh-snapshot-data" type="application/json">{snapshot_embed}</script>
    <script id="fh-role-tours-data" type="application/json">{role_tours_embed}</script>
    <script>
    (function() {{
      var toursEl = document.getElementById("fh-role-tours-data");
      var roleGrid = document.getElementById("fh-role-grid");
      var roleTagline = document.getElementById("fh-role-tagline");
      var roleBtns = Array.prototype.slice.call(document.querySelectorAll(".fh-role-btn"));
      var tours = [];
      try {{
        tours = toursEl ? JSON.parse(toursEl.textContent || "[]") : [];
      }} catch (_e) {{
        tours = [];
      }}
      var tourById = {{}};
      tours.forEach(function(t) {{ tourById[t.id] = t; }});

      function escHtml(s) {{
        return String(s)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");
      }}

      function selectRole(roleId) {{
        var tour = tourById[roleId];
        if (!tour || !roleGrid) return;
        roleBtns.forEach(function(btn) {{
          var active = btn.getAttribute("data-role") === roleId;
          btn.classList.toggle("is-active", active);
          btn.setAttribute("aria-pressed", active ? "true" : "false");
        }});
        if (roleTagline) {{
          roleTagline.textContent = tour.tagline;
        }}
        roleGrid.innerHTML = tour.pages.map(function(p, idx) {{
          return (
            '<article class="fh-tour-card">' +
            '<div class="fh-tour-card__top">' +
            '<span class="fh-step-num">0' + (idx + 1) + '</span>' +
            '<span class="fh-tag">' + escHtml(p.tag) + '</span>' +
            '</div>' +
            '<h3><a href="' + escHtml(p.href) + '">' + escHtml(p.title) + '</a></h3>' +
            '<p>' + escHtml(p.why) + '</p>' +
            '<a class="fh-card-link" href="' + escHtml(p.href) + '">Open page &#8594;</a>' +
            '</article>'
          );
        }}).join("");
      }}

      roleBtns.forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          selectRole(btn.getAttribute("data-role"));
        }});
      }});

      function applyLiveSnapshot(fresh) {{
        if (!fresh || !fresh.payload || !fresh.payload.summary) return;
        var s = fresh.payload.summary;
        var receiptsText = s.receipts_verified + "/" + s.receipts_total;
        var layersText = s.layers_healthy + "/" + s.layers_total;
        var merkle = fresh.merkle_root || (fresh.attestation && fresh.attestation.merkle_root) || "";
        var pill = document.getElementById("fh-status-pill");
        var rc = document.getElementById("fh-receipt-count");
        var hc = document.getElementById("fh-hero-receipts");
        var lc = document.getElementById("fh-layer-count");
        var mp = document.getElementById("fh-merkle-prefix");
        if (rc) rc.textContent = receiptsText;
        if (hc) hc.textContent = receiptsText;
        if (lc) lc.textContent = layersText;
        if (mp && merkle) {{
          mp.textContent = "Merkle " + merkle.slice(0, 16) + "\\u2026";
          mp.setAttribute("title", merkle);
        }}
        if (pill) {{
          var ok = Boolean(s.all_verified);
          pill.textContent = s.overall_status || (ok ? "HEALTHY" : "DEGRADED");
          pill.className = ok ? "fh-pill fh-pill--ok" : "fh-pill fh-pill--warn";
        }}
      }}

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(d) {{
          var live = Boolean(d && d.mode === "live_python_backend");
          var badge = document.getElementById("fh-mode-badge");
          if (badge) {{
            badge.textContent = live ? "LIVE BACKEND" : "STATIC VERIFIED";
          }}
          if (!live) return;
          fetch("/api/command-center/snapshot")
            .then(function(r) {{ return r.ok ? r.json() : null; }})
            .then(function(fresh) {{ if (fresh) applyLiveSnapshot(fresh); }})
            .catch(function() {{}});
        }})
        .catch(function() {{}});
    }})();
    </script>
    """

    return page_shell("Start", "start", body, extra_style=extra_style)
