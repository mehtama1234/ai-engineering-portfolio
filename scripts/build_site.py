"""Build the Drawing Set Signal Desk editorial site in site/.

Uses only local vendored assets under site/kit/ + site/reader.css (zero CDN,
automatic light/dark theming) and emits site/manifest.json with SHA-256 hashes.
"""
from __future__ import annotations

import hashlib
import html
import json
import shutil
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from ai_jobs.ann_index_lab import load_or_run_receipt as load_or_run_ann_index_receipt
from ai_jobs.certification_exam import (
    load_or_run_receipt as load_or_run_certification_receipt,
)
from ai_jobs.cluster_lab import load_or_run_receipt as load_or_run_cluster_lab_receipt
from ai_jobs.command_center import (
    load_or_build_snapshot as load_or_build_command_center_snapshot,
)
from ai_jobs.data_curation_lab import (
    load_or_run_receipt as load_or_run_data_curation_receipt,
)
from ai_jobs.edge_quant_lab import load_or_run_receipt as load_or_run_edge_quant_receipt
from ai_jobs.finops_lab import load_or_run_receipt as load_or_run_finops_receipt
from ai_jobs.interview_sim import load_or_run_receipt as load_or_run_interview_sim_receipt
from ai_jobs.memory_lab import load_or_run_receipt as load_or_run_memory_lab_receipt
from ai_jobs.multiregion_lab import (
    load_or_run_receipt as load_or_run_multiregion_receipt,
)
from ai_jobs.openapi_gen import build_openapi_spec, write_openapi_and_cards
from ai_jobs.posttrain_lab import load_or_run_receipt as load_or_run_posttrain_receipt
from ai_jobs.rag_lab import load_or_run_receipt as load_or_run_rag_lab_receipt
from ai_jobs.rollout_lab import load_or_run_ledger
from ai_jobs.roofline_sim import load_or_run_receipt as load_or_run_roofline_receipt
from ai_jobs.search_index import write_search_index
from ai_jobs.specdecode_lab import (
    load_or_run_receipt as load_or_run_specdecode_receipt,
)
from ai_jobs.toolbench_lab import (
    load_or_run_receipt as load_or_run_toolbench_receipt,
)
from ai_jobs.kernel_fusion_lab import (
    load_or_run_receipt as load_or_run_kernel_fusion_receipt,
)
from ai_jobs.privacy_guardrails_lab import (
    load_or_run_receipt as load_or_run_privacy_guardrails_receipt,
)
from ai_jobs.eval_flywheel_lab import (
    load_or_run_receipt as load_or_run_eval_flywheel_receipt,
)
from ai_jobs.moe_routing_lab import (
    load_or_run_receipt as load_or_run_moe_routing_receipt,
)
from ai_jobs.testtime_scaling_lab import (
    load_or_run_receipt as load_or_run_testtime_scaling_receipt,
)
from ai_jobs.multimodal_vlm_lab import (
    load_or_run_receipt as load_or_run_multimodal_vlm_receipt,
)
from ai_jobs.voice_lab import load_or_run_receipt as load_or_run_voice_lab_receipt
from ai_jobs.war_room import INCIDENTS as WAR_ROOM_INCIDENTS
from scripts.agent_debugger_page import build_agent_debugger_html
from scripts.ann_index_page import build_ann_index_html
from scripts.api_docs_page import build_api_docs_html
from scripts.arena_page import build_arena_html
from scripts.briefings_page import build_briefings_html
from scripts.career_os_page import build_career_os_html
from scripts.certification_page import build_certification_html
from scripts.chapter_illustrations import render_chapter_illustration
from scripts.cluster_lab_page import build_cluster_lab_html
from scripts.command_center_page import build_command_center_html
from scripts.compliance_page import build_compliance_html
from scripts.control_plane_page import build_control_plane_html
from scripts.data_curation_page import build_data_curation_html
from scripts.design_studio_page import build_design_studio_html
from scripts.edge_quant_page import build_edge_quant_html
from scripts.multiregion_page import build_multiregion_html
from scripts.specdecode_page import build_specdecode_html
from scripts.toolbench_page import build_toolbench_html
from scripts.kernel_fusion_page import build_kernel_fusion_html
from scripts.privacy_guardrails_page import build_privacy_guardrails_html
from scripts.eval_flywheel_page import build_eval_flywheel_html
from scripts.moe_routing_page import build_moe_routing_html
from scripts.testtime_scaling_page import build_testtime_scaling_html
from scripts.multimodal_vlm_page import build_multimodal_vlm_html
from scripts.finops_lab_page import build_finops_lab_html
from scripts.flagship_home import build_flagship_index_html
from scripts.horizon_pages import (
    build_leaderboard_html,
    build_passport_html,
    build_sandbox_html,
)
from scripts.interview_sim_page import build_interview_sim_html
from scripts.lab_studio_page import build_lab_studio_html
from scripts.launch_pages import (
    build_deck_html,
    build_flagships_html,
    build_one_pager_html,
)
from scripts.memory_lab_page import build_memory_lab_html
from scripts.posttrain_page import build_posttrain_html
from scripts.product_pages import build_products_html
from scripts.quickstart_page import build_quickstart_html
from scripts.rag_lab_page import build_rag_lab_html
from scripts.redteam_page import build_redteam_html
from scripts.rollout_page import build_rollout_html
from scripts.guide_pages import build_guide_pages
from scripts.roofline_page import build_roofline_html
from scripts.tour_page import build_tour_html
from scripts.voice_lab_page import build_voice_lab_html
from scripts.war_room_page import build_war_room_html
from scripts.workbench_pages import (
    build_architecture_html,
    build_interview_html,
    build_live_lab_html,
    build_pulse_html,
    build_showcase_html,
    build_workbench_html,
)

SITE_DIR = REPO_ROOT / "site"
FACTORY_DIR = REPO_ROOT / "factory"
CONTENT_CHAPTERS = REPO_ROOT / "content/chapters"
EXP_SUMMARY = REPO_ROOT / "experiments/results/summary.json"
LIVE_SUMMARY = REPO_ROOT / "experiments/results/live_summary.json"
LEADERBOARD_PATH = REPO_ROOT / "experiments/results/leaderboard.json"
GAMEDAY_PATH = REPO_ROOT / "experiments/results/gameday_report.json"
WAR_ROOM_PATH = REPO_ROOT / "experiments/results/war_room_receipt.json"
EMPIRICAL_PATH = REPO_ROOT / "experiments/runs/local_control_plane_receipt.json"
ARENA_REPORT = REPO_ROOT / "experiments/results/arena_report.json"
DESIGN_STUDIO_RECEIPT = REPO_ROOT / "experiments/results/design_studio_receipt.json"
COMPLIANCE_PACK = REPO_ROOT / "reports/COMPLIANCE_PACK.json"
REDTEAM_REPORT = REPO_ROOT / "experiments/results/redteam_report.json"
AGENT_DEBUGGER_RECEIPT = REPO_ROOT / "experiments/results/agent_debugger_receipt.json"
HIRING_PROOF_PACK = REPO_ROOT / "reports/hiring_proof_pack.json"
ROOFLINE_RECEIPT = REPO_ROOT / "experiments/results/roofline_receipt.json"
ROLLOUT_LEDGER = REPO_ROOT / "experiments/results/rollout_ledger.json"
POSTTRAIN_RECEIPT = REPO_ROOT / "experiments/results/posttrain_receipt.json"
RAG_LAB_RECEIPT = REPO_ROOT / "experiments/results/rag_lab_receipt.json"
VOICE_LAB_RECEIPT = REPO_ROOT / "experiments/results/voice_lab_receipt.json"
CLUSTER_LAB_RECEIPT = REPO_ROOT / "experiments/results/cluster_lab_receipt.json"
MEMORY_LAB_RECEIPT = REPO_ROOT / "experiments/results/memory_lab_receipt.json"
FINOPS_RECEIPT = REPO_ROOT / "experiments/results/finops_receipt.json"
DATA_CURATION_RECEIPT = REPO_ROOT / "experiments/results/data_curation_receipt.json"
EDGE_QUANT_RECEIPT = REPO_ROOT / "experiments/results/edge_quant_receipt.json"
ANN_INDEX_RECEIPT = REPO_ROOT / "experiments/results/ann_index_receipt.json"
SPECDECODE_RECEIPT = REPO_ROOT / "experiments/results/specdecode_receipt.json"
MULTIREGION_RECEIPT = REPO_ROOT / "experiments/results/multiregion_receipt.json"
TOOLBENCH_RECEIPT = REPO_ROOT / "experiments/results/toolbench_receipt.json"
KERNEL_FUSION_RECEIPT = REPO_ROOT / "experiments/results/kernel_fusion_receipt.json"
PRIVACY_GUARDRAILS_RECEIPT = REPO_ROOT / "experiments/results/privacy_guardrails_receipt.json"
EVAL_FLYWHEEL_RECEIPT = REPO_ROOT / "experiments/results/eval_flywheel_receipt.json"
MOE_ROUTING_RECEIPT = REPO_ROOT / "experiments/results/moe_routing_receipt.json"
TESTTIME_SCALING_RECEIPT = REPO_ROOT / "experiments/results/testtime_scaling_receipt.json"
MULTIMODAL_VLM_RECEIPT = REPO_ROOT / "experiments/results/multimodal_vlm_receipt.json"
INTERVIEW_SIM_RECEIPT = REPO_ROOT / "experiments/results/interview_sim_receipt.json"
COMMAND_CENTER_SNAPSHOT = REPO_ROOT / "experiments/results/command_center_snapshot.json"
CERTIFICATION_RECEIPT = REPO_ROOT / "experiments/results/certification_receipt.json"
PKG_BENCHMARKS = REPO_ROOT / "experiments/results/package_benchmarks.json"
BUNDLE_MANIFEST = REPO_ROOT / "site/assets/bundle-manifest.json"
PASSPORT_PATH = REPO_ROOT / "PROOF_PASSPORT.json"
MARKET_PULSE = REPO_ROOT / "reports/market-pulse.json"
CANONICAL_INDEX = REPO_ROOT / "reports/canonical-expansion-index.json"



def _canon(value, fmt):
    """Format a corpus-index figure, or show the not-measured marker when the index lacks it."""
    return "\u2014 \u00b7 not measured" if value is None else fmt.format(value)

def esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def page_shell(title: str, active: str, body: str, *, extra_style: str = "") -> str:
    nav_groups: list[tuple[str, str, bool, list[tuple[str, str, str]]]] = [
        (
            "start",
            "Start",
            False,
            [
                ("index.html", "Home", "start"),
                ("flagships.html", "Flagships", "flagships"),
                ("deck.html", "12-Slide Deck", "deck"),
                ("one-pager.html", "1-Page Brief", "one-pager"),
                ("tour.html", "3-Min Tour", "tour"),
                ("command-center.html", "Command Center", "command-center"),
                ("quickstart.html", "Quickstart", "quickstart"),
                ("showcase.html", "Showcase", "showcase"),
                ("chapter-01.html", "Chapters", "chapters"),
                ("deep-reads.html", "Deep Reads", "deep"),
                ("bridge.html", "Market Bridge", "bridge"),
            ],
        ),
        (
            "systems",
            "Systems",
            False,
            [
                ("control-plane.html", "Control Plane", "control-plane"),
                ("architecture.html", "Architecture", "architecture"),
                ("products.html", "Products", "products"),
                ("packages.html", "Packages", "packages"),
                ("workbench.html", "Workbench", "workbench"),
                ("api-docs.html", "API Explorer", "api-docs"),
                ("themes.html", "Themes", "themes"),
            ],
        ),
        (
            "labs",
            "Labs",
            False,
            [
                ("roofline.html", "Roofline", "roofline"),
                ("cluster-lab.html", "Cluster Lab", "cluster-lab"),
                ("posttrain-lab.html", "Post-Train", "posttrain-lab"),
                ("rag-lab.html", "RAG Lab", "rag-lab"),
                ("memory-lab.html", "Memory Lab", "memory-lab"),
                ("voice-lab.html", "Voice Lab", "voice-lab"),
                ("finops-lab.html", "FinOps Lab", "finops-lab"),
                ("data-curation-lab.html", "Data Curation", "data-curation-lab"),
                ("edge-quant-lab.html", "Edge Quant", "edge-quant-lab"),
                ("ann-index-lab.html", "ANN Index", "ann-index-lab"),
                ("specdecode-lab.html", "SpecDecode", "specdecode-lab"),
                ("multiregion-lab.html", "Multi-Region", "multiregion-lab"),
                ("toolbench-lab.html", "ToolBench", "toolbench-lab"),
                ("kernel-fusion-lab.html", "Kernel Fusion", "kernel-fusion-lab"),
                ("privacy-guardrails-lab.html", "Privacy & Guardrails", "privacy-guardrails-lab"),
                ("eval-flywheel-lab.html", "Eval Flywheel", "eval-flywheel-lab"),
                ("moe-routing-lab.html", "MoE Routing", "moe-routing-lab"),
                ("testtime-scaling-lab.html", "Test-Time Scaling", "testtime-scaling-lab"),
                ("multimodal-vlm-lab.html", "Multimodal VLM", "multimodal-vlm-lab"),
                ("rollout-lab.html", "Rollout Lab", "rollout-lab"),
                ("agent-debugger.html", "Agent Debugger", "agent-debugger"),
                ("lab-studio.html", "Lab Studio", "lab-studio"),
                ("sandbox.html", "Sandbox", "sandbox"),
                ("design-studio.html", "Design Studio", "design-studio"),
            ],
        ),
        (
            "security",
            "Security",
            True,
            [
                ("redteam.html", "Red-Team", "redteam"),
                ("war-room.html", "War Room", "war-room"),
                ("arena.html", "Arena", "arena"),
                ("compliance.html", "Compliance", "compliance"),
                ("leaderboard.html", "Leaderboard", "leaderboard"),
                ("ledger.html", "Ledger", "ledger"),
            ],
        ),
        (
            "career",
            "Career",
            True,
            [
                ("certification.html", "Capstone Exam", "certification"),
                ("interview-sim.html", "Interview Sim", "interview-sim"),
                ("briefings.html", "Briefings", "briefings"),
                ("career-os.html", "Career OS", "career-os"),
                ("passport.html", "Passport", "passport"),
                ("interview.html", "Interview", "interview"),
                ("pulse.html", "Pulse", "pulse"),
            ],
        ),
    ]
    group_chunks: list[str] = []
    for group_id, group_label, align_right, items in nav_groups:
        group_active = any(key == active for _, _, key in items)
        links_html = "".join(
            f'<a href="{href}" class="sd-more__a{" is-on" if key == active else ""}">{label}</a>'
            for href, label, key in items
        )
        align_attr = ' data-align="right"' if align_right else ""
        group_chunks.append(
            f'<details class="sd-more" name="sd-nav-group" data-nav-group="{group_id}"{align_attr}>'
            f'<summary class="sd-more__sum{" is-on" if group_active else ""}">{group_label} &#9662;</summary>'
            f'<div class="sd-more__menu" role="menu">{links_html}</div>'
            f"</details>"
        )
    nav_html = "".join(group_chunks)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)} — AI Jobs · Drawing Set</title>
  <link rel="stylesheet" href="kit/tokens.css">
  <link rel="stylesheet" href="kit/boards.css">
  <link rel="stylesheet" href="kit/course.css">
  <link rel="stylesheet" href="kit/site.css">
  <link rel="stylesheet" href="reader.css">
  <style>
    .sd-bar {{ position:sticky; top:0; z-index:40; background:var(--paper); border-bottom:1px solid var(--line); }}
    .sd-bar__in {{ position:relative; max-width:1160px; margin:0 auto; padding:12px 20px; display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; }}
    .sd-brand {{ font:600 15px/1.2 var(--font-display); color:var(--ink); text-decoration:none; letter-spacing:-0.01em; }}
    .sd-nav {{ display:flex; flex-wrap:wrap; gap:6px 14px; align-items:center; }}
    .sd-nav__a {{ font:500 13.5px/1.2 var(--font-label); color:var(--muted); text-decoration:none; letter-spacing:0.04em; text-transform:uppercase; padding:4px 2px; border-bottom:2px solid transparent; white-space:nowrap; }}
    .sd-nav__a:hover, .sd-nav__a.is-on {{ color:var(--ink); border-bottom-color:var(--rust); }}
    .sd-more {{ position:relative; }}
    .sd-more__sum {{ list-style:none; cursor:pointer; font:500 13.5px/1.2 var(--font-label); color:var(--muted); letter-spacing:0.04em; text-transform:uppercase; padding:4px 2px; border-bottom:2px solid transparent; user-select:none; white-space:nowrap; }}
    .sd-more__sum::-webkit-details-marker {{ display:none; }}
    .sd-more__sum:hover, .sd-more__sum:focus-visible, .sd-more__sum.is-on, .sd-more[open] > .sd-more__sum {{ color:var(--ink); border-bottom-color:var(--rust); outline:none; }}
    .sd-more__menu {{ position:absolute; left:0; right:auto; top:calc(100% + 8px); min-width:210px; max-width:min(260px, calc(100vw - 24px)); background:var(--paper); border:1px solid var(--line-strong); border-radius:var(--radius-research); padding:8px; display:grid; grid-template-columns:1fr; gap:2px; box-shadow:0 10px 28px rgba(0,0,0,0.16); z-index:60; }}
    .sd-more[data-align="right"] > .sd-more__menu {{ right:0; left:auto; }}
    .sd-more__a {{ display:block; padding:6px 10px; border-radius:var(--radius-mark); font:500 13px/1.25 var(--font-label); color:var(--muted); text-decoration:none; letter-spacing:0.04em; text-transform:uppercase; }}
    .sd-more__a:hover, .sd-more__a:focus-visible, .sd-more__a.is-on {{ background:var(--sand); color:var(--ink); outline:none; }}
    .sd-more__a.is-on {{ border-left:3px solid var(--rust); padding-left:7px; }}
    .sd-search-btn {{ display:inline-flex; align-items:center; gap:6px; padding:5px 10px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--sand); color:var(--ink); font:600 12px/1.1 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; cursor:pointer; white-space:nowrap; }}
    .sd-search-btn:hover, .sd-search-btn:focus-visible {{ background:var(--rust); border-color:var(--rust); color:var(--on-rust); outline:none; }}
    .sd-search-btn kbd {{ font:600 11px/1 ui-monospace,SFMono-Regular,Menlo,monospace; padding:1px 4px; border:1px solid currentColor; border-radius:3px; opacity:0.9; }}
    .sd-bar .ck-theme {{ color:var(--ink); border-color:var(--line-strong); background:transparent; }}
    .sd-bar .ck-theme:hover, .sd-bar .ck-theme:focus-visible {{ background:var(--sand); border-color:var(--rust); color:var(--ink); }}
    .sd-wrap {{ max-width:1160px; margin:0 auto; padding:28px 20px 56px; }}
    .sd-hero {{ background:var(--espresso); color:var(--on-espresso); padding:44px 20px; }}
    .sd-hero__in {{ max-width:1160px; margin:0 auto; display:grid; grid-template-columns:minmax(0,1.25fr) minmax(0,0.85fr); gap:28px; align-items:center; }}
    .sd-hero h1 {{ margin:0 0 12px; font:500 clamp(28px,4vw,44px)/1.12 var(--font-display); color:var(--on-espresso); }}
    .sd-hero__ans {{ font:italic 19px/1.45 var(--font-body); opacity:0.92; margin:0 0 22px; }}
    .sd-btns {{ display:flex; flex-wrap:wrap; gap:10px; }}
    .sd-btn {{ display:inline-block; padding:10px 16px; border-radius:var(--radius-mark); font:600 13px/1 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; text-decoration:none; border:1px solid var(--on-espresso); color:var(--on-espresso); }}
    .sd-btn--rust {{ background:var(--rust); border-color:var(--rust); color:var(--on-rust); }}
    .sd-stats {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; }}
    .sd-stat {{ background:rgba(255,255,255,0.06); border:1px solid rgba(255,255,255,0.16); border-radius:var(--radius-research); padding:14px 16px; }}
    .sd-stat strong {{ display:block; font:600 26px/1.15 var(--font-display); color:var(--on-espresso); }}
    .sd-stat span {{ font:500 12px/1.35 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; opacity:0.82; }}
    .sd-sec {{ margin:36px 0; }}
    .sd-sec h2 {{ font:500 26px/1.2 var(--font-display); margin:0 0 12px; color:var(--ink); }}
    .sd-lead {{ font:400 17px/1.55 var(--font-body); color:var(--muted); max-width:780px; margin:0 0 18px; }}
    .sd-grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:16px; }}
    .sd-card {{ background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:18px 20px; display:flex; flex-direction:column; gap:8px; }}
    .sd-card h3 {{ margin:0; font:500 19px/1.25 var(--font-display); color:var(--ink); }}
    .sd-card p {{ margin:0; font-size:15px; line-height:1.5; color:var(--ink); }}
    .sd-code {{ background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 13px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; color:var(--ink); }}
    .sd-svg {{ width:100%; height:auto; display:block; }}
    .sd-strip {{ background:var(--sand); border-top:2px solid var(--rust); padding:12px 16px; font-size:14.5px; color:var(--ink); margin-top:8px; border-radius:0 0 var(--radius-research) var(--radius-research); }}
    .sd-table-wrap {{ width:100%; overflow-x:auto; }}
    .sd-table {{ width:100%; border-collapse:collapse; font-size:14.5px; }}
    .sd-table th, .sd-table td {{ padding:10px 12px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; }}
    .sd-table th {{ font:600 12px/1.3 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); }}
    .sd-close {{ background:var(--espresso); color:var(--on-espresso); padding:32px 20px; margin-top:44px; }}
    .sd-close__in {{ max-width:1160px; margin:0 auto; display:flex; justify-content:space-between; align-items:center; gap:18px; flex-wrap:wrap; }}
    .sd-filter {{ display:flex; flex-wrap:wrap; gap:10px; margin-bottom:18px; }}
    .sd-filter input, .sd-filter select {{ padding:9px 12px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:400 14px/1.2 var(--font-body); min-width:200px; max-width:100%; }}
    .sd-ch-nav {{ display:flex; justify-content:space-between; gap:12px; flex-wrap:wrap; margin-top:28px; padding-top:18px; border-top:1px solid var(--line); }}
    @media (max-width:820px) {{
      .sd-hero__in {{ grid-template-columns:1fr; }}
      .vs-grid {{ grid-template-columns:minmax(0,1fr); }}
    }}
    @media (max-width:640px) {{
      code {{ overflow-wrap:anywhere; }}
      .sd-card select, .sd-card textarea {{ max-width:100%; }}
      .sd-more {{ position:static; }}
      .sd-more__menu, .sd-more[data-align="right"] > .sd-more__menu {{ left:12px; right:12px; top:calc(100% + 4px); width:auto; min-width:0; max-width:none; grid-template-columns:repeat(2,minmax(0,1fr)); }}
    }}
    {extra_style}
  </style>
</head>
<body>
  <header class="sd-bar">
    <div class="sd-bar__in">
      <a class="sd-brand" href="index.html">AI Jobs · Drawing Set</a>
      <nav class="sd-nav" aria-label="Primary">{nav_html}
        <button type="button" class="sd-search-btn" id="cmdk-trigger" data-search-trigger aria-label="Search site (Cmd+K)">Search <kbd>⌘K</kbd></button>
        <button class="ck-theme" type="button" id="sd-theme-toggle" aria-label="Toggle colour theme">Theme</button>
      </nav>
    </div>
  </header>
  {body}
  <footer class="sd-close">
    <div class="sd-close__in">
      <div>
        <strong style="font-family:var(--font-display);font-size:20px;">AI Jobs Two-Stream Engineering Platform</strong>
        <p style="margin:6px 0 0;opacity:0.85;font-size:14px;">50 zero-dependency Python packages · 10 full-lifecycle plain-language chapters · 3,341 deduplicated postings across 389 companies.</p>
      </div>
      <div class="sd-btns">
        <a class="sd-btn sd-btn--rust" href="products.html">Explore 9 Products</a>
        <a class="sd-btn" href="packages.html">Browse 50 Packages</a>
        <a class="sd-btn" href="ledger.html">Audit Ledger</a>
      </div>
    </div>
  </footer>
  <script src="kit/charts.js"></script>
  <script src="kit/course.js"></script>
  <script src="kit/site.js"></script>
  <script src="kit/search.js"></script>
</body>
</html>
"""


def pipeline_svg() -> str:
    return """<svg class="sd-svg" viewBox="0 0 1160 360" role="img" aria-label="AI Jobs Drawing Set Pipeline">
  <rect x="8" y="8" width="1144" height="344" rx="10" fill="var(--sand)" stroke="var(--line-strong)" stroke-width="1.5"/>
  <text x="36" y="46" font-family="var(--font-label)" font-size="13" font-weight="600" fill="var(--muted)" letter-spacing="1.4">END-TO-END PORTFOLIO PIPELINE · ONE RUST ACCENT ON THE PROOF GATE</text>
  <g transform="translate(36,80)">
    <rect x="0" y="0" width="200" height="170" rx="8" fill="var(--paper)" stroke="var(--line-strong)" stroke-width="1.5"/>
    <text x="16" y="30" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--muted)">01 · HIRING SIGNAL</text>
    <text x="16" y="62" font-family="var(--font-display)" font-size="20" fill="var(--ink)">3,341 Postings</text>
    <text x="16" y="92" font-family="var(--font-body)" font-size="14" fill="var(--muted)">389 companies, URL-</text>
    <text x="16" y="112" font-family="var(--font-body)" font-size="14" fill="var(--muted)">deduplicated into 15</text>
    <text x="16" y="132" font-family="var(--font-body)" font-size="14" fill="var(--muted)">controlled themes.</text>
  </g>
  <path d="M236 165 L278 165" stroke="var(--ink)" stroke-width="2" marker-end="none"/>
  <polygon points="278,165 268,159 268,171" fill="var(--ink)"/>
  <g transform="translate(284,80)">
    <rect x="0" y="0" width="200" height="170" rx="8" fill="var(--paper)" stroke="var(--line-strong)" stroke-width="1.5"/>
    <text x="16" y="30" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--muted)">02 · 10 CHAPTERS</text>
    <text x="16" y="62" font-family="var(--font-display)" font-size="20" fill="var(--ink)">4-Beat Arcs</text>
    <text x="16" y="92" font-family="var(--font-body)" font-size="14" fill="var(--muted)">Problem, shortcut</text>
    <text x="16" y="112" font-family="var(--font-body)" font-size="14" fill="var(--muted)">failure, mechanism,</text>
    <text x="16" y="132" font-family="var(--font-body)" font-size="14" fill="var(--muted)">and proof limits.</text>
  </g>
  <path d="M484 165 L526 165" stroke="var(--ink)" stroke-width="2"/>
  <polygon points="526,165 516,159 516,171" fill="var(--ink)"/>
  <g transform="translate(532,80)">
    <rect x="0" y="0" width="220" height="170" rx="8" fill="var(--paper)" stroke="var(--line-strong)" stroke-width="1.5"/>
    <text x="16" y="30" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--muted)">03 · 50 PACKAGES</text>
    <text x="16" y="62" font-family="var(--font-display)" font-size="20" fill="var(--ink)">Zero-Dep CLIs</text>
    <text x="16" y="92" font-family="var(--font-body)" font-size="14" fill="var(--muted)">5 installable Python</text>
    <text x="16" y="112" font-family="var(--font-body)" font-size="14" fill="var(--muted)">tools per job profile,</text>
    <text x="16" y="132" font-family="var(--font-body)" font-size="14" fill="var(--muted)">typed &amp; unit-tested.</text>
  </g>
  <path d="M752 165 L794 165" stroke="var(--rust)" stroke-width="2.5"/>
  <polygon points="794,165 784,159 784,171" fill="var(--rust)"/>
  <g transform="translate(800,80)">
    <rect x="0" y="0" width="320" height="170" rx="8" fill="var(--peach-soft)" stroke="var(--rust)" stroke-width="2.2"/>
    <text x="16" y="30" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--rust)">04 · VERIFICATION &amp; SHOWCASE GATE</text>
    <text x="16" y="62" font-family="var(--font-display)" font-size="20" fill="var(--ink)">Measured Proof</text>
    <text x="16" y="92" font-family="var(--font-body)" font-size="14" fill="var(--ink)">Deterministic zero-GPU reruns,</text>
    <text x="16" y="112" font-family="var(--font-body)" font-size="14" fill="var(--ink)">SHA-256 site manifest, Playwright</text>
    <text x="16" y="132" font-family="var(--font-body)" font-size="14" fill="var(--ink)">layout checks, and Pages deploy.</text>
  </g>
  <text x="36" y="315" font-family="var(--font-body)" font-size="14" fill="var(--muted)">Every job profile moves left-to-right: real employer requirements → plain-language mechanics → runnable code → auditable launch.</text>
</svg>"""


def ladder_svg(done_pkgs: int, done_chs: int, exp_count: int) -> str:
    rungs = [
        ("Rung 1 · Raw Hiring Signal", "11,741 captures → 3,341 unique URLs (389 companies)", True),
        ("Rung 2 · Controlled Taxonomy", "2,779 raw labels → 15 stable themes", True),
        ("Rung 3 · Sequential Chapters", f"{done_chs}/10 plain-language 4-Beat chapters", done_chs == 10),
        ("Rung 4 · Production Packages", f"{done_pkgs}/50 installable zero-dependency Python CLIs", done_pkgs == 50),
        ("Rung 5 · Local Verification Lab", f"{exp_count}/10 deterministic zero-GPU reruns measured", exp_count >= 10),
    ]
    rows = []
    for idx, (label, detail, complete) in enumerate(rungs):
        y = 26 + idx * 54
        fill = "var(--peach-soft)" if complete else "var(--paper)"
        stroke = "var(--rust)" if complete else "var(--line-strong)"
        badge = "VERIFIED" if complete else "BUILDING"
        rows.append(
            f'<g transform="translate(24,{y})">'
            f'<rect x="0" y="0" width="912" height="42" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/>'
            f'<text x="16" y="26" font-family="var(--font-label)" font-size="13" font-weight="600" fill="var(--ink)">{esc(label)}</text>'
            f'<text x="290" y="26" font-family="var(--font-body)" font-size="14" fill="var(--muted)">{esc(detail)}</text>'
            f'<text x="892" y="26" text-anchor="end" font-family="var(--font-label)" font-size="12" font-weight="600" fill="{stroke}">{badge}</text>'
            f'</g>'
        )
    return f'<svg class="sd-svg" viewBox="0 0 960 310" role="img" aria-label="Reading-Depth Ladder">{"".join(rows)}</svg>'


def chapter_svg(ch_num: int, title: str, profile: str) -> str:
    return f"""<svg class="sd-svg" viewBox="0 0 960 220" role="img" aria-label="Chapter {ch_num:02d} 4-Beat Conceptual Arc">
  <rect x="4" y="4" width="952" height="212" rx="8" fill="var(--sand)" stroke="var(--line-strong)" stroke-width="1.2"/>
  <text x="24" y="34" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--muted)">CHAPTER {ch_num:02d} · {esc(profile.upper())}</text>
  <g transform="translate(24,54)">
    <rect x="0" y="0" width="210" height="132" rx="6" fill="var(--paper)" stroke="var(--line-strong)"/>
    <text x="14" y="26" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--muted)">01 · THE PROBLEM</text>
    <text x="14" y="54" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">What breaks in real</text>
    <text x="14" y="74" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">production systems</text>
    <text x="14" y="94" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">and why teams hire.</text>
  </g>
  <g transform="translate(254,54)">
    <rect x="0" y="0" width="210" height="132" rx="6" fill="var(--peach-soft)" stroke="var(--rust)" stroke-width="1.8"/>
    <text x="14" y="26" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--rust)">02 · SHORTCUT FAILS</text>
    <text x="14" y="54" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">Where the obvious</text>
    <text x="14" y="74" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">demo or prompt fix</text>
    <text x="14" y="94" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">collapses under load.</text>
  </g>
  <g transform="translate(484,54)">
    <rect x="0" y="0" width="210" height="132" rx="6" fill="var(--paper)" stroke="var(--line-strong)"/>
    <text x="14" y="26" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--muted)">03 · THE MECHANISM</text>
    <text x="14" y="54" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">Concrete contracts,</text>
    <text x="14" y="74" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">math, and 5 runnable</text>
    <text x="14" y="94" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">Python packages.</text>
  </g>
  <g transform="translate(714,54)">
    <rect x="0" y="0" width="220" height="132" rx="6" fill="var(--paper)" stroke="var(--line-strong)"/>
    <text x="14" y="26" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--muted)">04 · WHERE PROOF STOPS</text>
    <text x="14" y="54" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">Explicit boundaries,</text>
    <text x="14" y="74" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">counterevidence, and</text>
    <text x="14" y="94" font-family="var(--font-body)" font-size="13.5" fill="var(--ink)">unsolved open risks.</text>
  </g>
</svg>"""


def bridge_svg() -> str:
    return """<svg class="sd-svg" viewBox="0 0 1040 340" role="img" aria-label="Split-world lab vs production bridge with mandatory catch loop">
  <rect x="6" y="6" width="1028" height="328" rx="10" fill="var(--sand)" stroke="var(--line-strong)"/>
  <g transform="translate(28,36)">
    <rect x="0" y="0" width="440" height="205" rx="8" fill="var(--paper)" stroke="var(--line-strong)" stroke-width="1.5"/>
    <text x="20" y="32" font-family="var(--font-label)" font-size="13" font-weight="600" fill="var(--muted)">BENCHMARK &amp; DEMO WORLD</text>
    <text x="20" y="66" font-family="var(--font-body)" font-size="15" fill="var(--ink)">• Clean static prompts &amp; cherry-picked demos</text>
    <text x="20" y="94" font-family="var(--font-body)" font-size="15" fill="var(--ink)">• Single average score hides tail failures</text>
    <text x="20" y="122" font-family="var(--font-body)" font-size="15" fill="var(--ink)">• No tenant permissions, budgets, or retries</text>
    <text x="20" y="150" font-family="var(--font-body)" font-size="15" fill="var(--ink)">• Batch size = 1, zero latency or cost SLO</text>
    <text x="20" y="178" font-family="var(--font-body)" font-size="15" fill="var(--ink)">• Job title copied without verifiable artifacts</text>
  </g>
  <g transform="translate(572,36)">
    <rect x="0" y="0" width="440" height="205" rx="8" fill="var(--paper)" stroke="var(--ink)" stroke-width="1.8"/>
    <text x="20" y="32" font-family="var(--font-label)" font-size="13" font-weight="600" fill="var(--ink)">PRODUCTION HIRING REALITY</text>
    <text x="20" y="66" font-family="var(--font-body)" font-size="15" fill="var(--ink)">• Locked holdouts, slice metrics &amp; release gates</text>
    <text x="20" y="94" font-family="var(--font-body)" font-size="15" fill="var(--ink)">• Provenance-checked retrieval &amp; exact citations</text>
    <text x="20" y="122" font-family="var(--font-body)" font-size="15" fill="var(--ink)">• Default-deny tool allowlists &amp; replay traces</text>
    <text x="20" y="150" font-family="var(--font-body)" font-size="15" fill="var(--ink)">• KV-cache math, p95 latency, and $/1M tokens</text>
    <text x="20" y="178" font-family="var(--font-body)" font-size="15" fill="var(--ink)">• Runnable CLI + tests proving real competence</text>
  </g>
  <path d="M468 138 L572 138" stroke="var(--ink)" stroke-width="2.2"/>
  <polygon points="572,138 560,132 560,144" fill="var(--ink)"/>
  <path d="M792 241 L792 292 L248 292 L248 241" fill="none" stroke="var(--rust)" stroke-width="2.4" stroke-dasharray="8 6"/>
  <polygon points="248,241 242,253 254,253" fill="var(--rust)"/>
  <rect x="360" y="274" width="320" height="32" rx="6" fill="var(--peach-soft)" stroke="var(--rust)" stroke-width="1.4"/>
  <text x="520" y="295" text-anchor="middle" font-family="var(--font-label)" font-size="12.5" font-weight="600" fill="var(--rust)">MANDATORY CATCH LOOP · INCIDENT → NEW TEST</text>
</svg>"""


def chart_figure(spec: dict[str, Any]) -> str:
    return f'<figure data-chart><script type="application/json">{json.dumps(spec)}</script></figure>'


def build_site() -> dict[str, Any]:
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_json(FACTORY_DIR / "manifest.json", {"projects": []})
    state = load_json(FACTORY_DIR / "state.json", {"by_id": {}})
    exp = load_json(EXP_SUMMARY, {"experiment_count": 0, "charts_by_query": {}})
    canon = load_json(CANONICAL_INDEX, {"summary": {}, "themes": [], "top_companies": []})

    projects = manifest.get("projects", [])
    by_id = state.get("by_id", {})
    pkg_projects = [p for p in projects if p["track"] == "package"]
    ch_projects = sorted([p for p in projects if p["track"] == "chapter"], key=lambda x: x["chapter"])

    done_pkgs = sum(1 for p in pkg_projects if by_id.get(p["id"], {}).get("status") == "done")
    done_chs = sum(1 for p in ch_projects if by_id.get(p["id"], {}).get("status") == "done")
    charts_by_query = exp.get("charts_by_query", {})

    # 1. Build site/index.html (Flagship Home) and site/tour.html (3-Minute Guided Tour)
    canon_sum = canon.get("summary", {})
    command_center_data = (
        load_json(COMMAND_CENTER_SNAPSHOT, None) or load_or_build_command_center_snapshot()
    )
    (SITE_DIR / "index.html").write_text(
        build_flagship_index_html(
            page_shell,
            snapshot=command_center_data,
            canon=canon,
            ch_projects=ch_projects,
            done_pkgs=done_pkgs,
            done_chs=done_chs,
            exp_count=exp.get("experiment_count", 0),
            pipeline_svg_html=pipeline_svg(),
            ladder_svg_html=ladder_svg(done_pkgs, done_chs, exp.get("experiment_count", 0)),
        ),
        encoding="utf-8",
    )
    (SITE_DIR / "tour.html").write_text(
        build_tour_html(page_shell, snapshot=command_center_data),
        encoding="utf-8",
    )

    # 1b. Sync local mesh screenshots (if present in docs/screenshots/mesh/) and build 3 launch pages
    mesh_src_dir = REPO_ROOT / "docs" / "screenshots" / "mesh"
    mesh_dst_dir = SITE_DIR / "assets" / "mesh-screenshots"
    if mesh_src_dir.is_dir():
        mesh_dst_dir.mkdir(parents=True, exist_ok=True)
        for png in sorted(mesh_src_dir.glob("*.png")):
            target_png = mesh_dst_dir / png.name
            if not target_png.exists() or target_png.read_bytes() != png.read_bytes():
                shutil.copy2(png, target_png)
    (SITE_DIR / "flagships.html").write_text(build_flagships_html(page_shell), encoding="utf-8")
    (SITE_DIR / "deck.html").write_text(build_deck_html(), encoding="utf-8")
    (SITE_DIR / "one-pager.html").write_text(build_one_pager_html(), encoding="utf-8")

    # 2. Build 10 sequential chapter pages (site/chapter-01.html .. chapter-10.html)
    for c in ch_projects:
        ch_num = c["chapter"]
        ch_slug = c["slug"]
        ch_file = CONTENT_CHAPTERS / ch_slug / "chapter.json"
        ch_data = load_json(ch_file, None)
        ch_pkgs = [p for p in pkg_projects if p["chapter"] == ch_num]
        ch_chart = charts_by_query.get(ch_slug)

        if ch_data:
            beats_html = "".join(
                f'<article class="beat{" beat--limit" if i == 3 else ""}">'
                f'<div class="beat__head"><span class="ev-pill{" ev-pill--rust" if i == 3 else ""}">{esc(b["label"])}</span></div>'
                f'<h3>{esc(b["heading"])}</h3>'
                f'<p>{esc(b["body"])}</p>'
                f'</article>'
                for i, b in enumerate(ch_data.get("beats", []))
            )
            worked = ch_data.get("worked_example", {})
            worked_html = (
                f'<div class="sd-card"><h3>Worked Numerical Example: {esc(worked.get("title", ""))}</h3>'
                f'<p>{esc(worked.get("setup", ""))}</p>'
                f'<pre class="sd-code">{esc(worked.get("calculation", ""))}</pre>'
                f'<p><strong>Takeaway:</strong> {esc(worked.get("takeaway", ""))}</p></div>'
            )
            shortcut_vs = ch_data.get("shortcut_vs_mechanism", {})
            vs_html = (
                f'<div class="vs-grid">'
                f'<div class="vs-card vs-card--fail"><p class="vs-card__k">Obvious Shortcut</p><h3>{esc(shortcut_vs.get("shortcut_title", ""))}</h3><p>{esc(shortcut_vs.get("shortcut_body", ""))}</p></div>'
                f'<div class="vs-card vs-card--work"><p class="vs-card__k">Working Mechanism</p><h3>{esc(shortcut_vs.get("mechanism_title", ""))}</h3><p>{esc(shortcut_vs.get("mechanism_body", ""))}</p></div>'
                f'</div>'
            )
            counter_html = "".join(f"<li>{esc(x)}</li>" for x in ch_data.get("counterevidence", []))
            open_q_html = "".join(f"<li>{esc(x)}</li>" for x in ch_data.get("open_questions", []))
            mm = ch_data.get("mental_model") or {}
            mm_html = (
                f'<div class="sd-card" style="border-left:4px solid var(--rust);">'
                f'<div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>'
                f'<h3>{esc(mm.get("title", ""))}</h3>'
                f'<p>{esc(mm.get("everyday_analogy", ""))}</p>'
                f'<p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> {esc(mm.get("plain_rule", ""))}</p>'
                f"</div>"
                if mm
                else ""
            )
            why_items = ch_data.get("why_ladder") or []
            why_html = (
                '<div class="arc-stack">'
                + "".join(
                    f'<article class="beat{" beat--limit" if int(r.get("rung", 0)) == 5 else ""}">'
                    f'<div class="beat__head"><span class="ev-pill{" ev-pill--rust" if int(r.get("rung", 0)) == 5 else ""}">Rung {esc(r.get("rung"))} · {esc(r.get("limit_type", ""))}</span></div>'
                    f'<h3>{esc(r.get("question", ""))}</h3>'
                    f'<p>{esc(r.get("answer", ""))}</p>'
                    f"</article>"
                    for r in why_items
                )
                + "</div>"
                if why_items
                else ""
            )
        else:
            beats_html = (
                '<div class="arc-stack">'
                '<article class="beat"><span class="ev-pill">01 · The Problem</span><h3>Chapter draft queued in factory wave</h3><p>This chapter is locked in factory/manifest.json and will populate automatically once its worker wave completes.</p></article>'
                '</div>'
            )
            worked_html = ""
            vs_html = ""
            mm_html = ""
            why_html = ""
            counter_html = "<li>Pending chapter worker completion.</li>"
            open_q_html = "<li>Pending chapter worker completion.</li>"

        pkg_cards = "".join(
            f'<article class="sd-card">'
            f'<div class="ev-pills"><span class="ev-pill">{esc(p["slug"])}</span>'
            f'<span class="ev-pill{" ev-pill--rust" if by_id.get(p["id"], {}).get("status") != "done" else ""}">{esc(by_id.get(p["id"], {}).get("status", "pending"))}</span></div>'
            f'<p>{esc(p["summary"])}</p>'
            f'<pre class="sd-code">PYTHONPATH=packages/{esc(p["slug"])}/src python3 -m {esc(p["module"])}.cli --help</pre>'
            f'</article>'
            for p in ch_pkgs
        )
        prev_link = f'<a class="sd-btn" style="color:var(--ink);border-color:var(--line-strong);" href="chapter-{ch_num - 1:02d}.html">← Chapter {ch_num - 1:02d}</a>' if ch_num > 1 else '<a class="sd-btn" style="color:var(--ink);border-color:var(--line-strong);" href="index.html">← Start</a>'
        next_link = f'<a class="sd-btn sd-btn--rust" href="chapter-{ch_num + 1:02d}.html">Chapter {ch_num + 1:02d} →</a>' if ch_num < 10 else '<a class="sd-btn sd-btn--rust" href="packages.html">All 50 Packages →</a>'

        ch_body = f"""
        <main class="sd-wrap">
          <div class="ev-pills" style="margin-bottom:12px;">
            <span class="ev-pill ev-pill--ink">Chapter {ch_num:02d} of 10</span>
            <span class="ev-pill ev-pill--rust">{esc(c["theme_id"])}</span>
            <span class="ev-pill">{esc(c["profile"])}</span>
          </div>
          <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">{esc(c["title"])}</h1>
          <p class="sd-lead">{esc(c["question"])}</p>
          <section class="sd-sec">{render_chapter_illustration(ch_num)}</section>
          {f'<section class="sd-sec"><h2>Mental Model in Everyday Words</h2>{mm_html}</section>' if mm_html else ''}
          <section class="sd-sec"><h2>4-Beat Conceptual Arc</h2><div class="arc-stack">{beats_html}</div></section>
          {f'<section class="sd-sec"><h2>5-Rung Why-Ladder — Asking "Why?" Down to Physical Limits</h2>{why_html}</section>' if why_html else ''}
          {f'<section class="sd-sec"><h2>Shortcut vs. Mechanism</h2>{vs_html}</section>' if vs_html else ''}
          {f'<section class="sd-sec">{worked_html}</section>' if worked_html else ''}
          {f'<section class="sd-sec"><h2>Measured Zero-GPU Lab Result</h2>{chart_figure(ch_chart)}</section>' if ch_chart else ''}
          <section class="sd-sec">
            <h2>5 Standalone Packages for This Profile</h2>
            <div class="sd-grid">{pkg_cards}</div>
          </section>
          <section class="sd-sec">
            <details class="sd-card">
              <summary style="cursor:pointer;font:600 14px/1.3 var(--font-label);text-transform:uppercase;letter-spacing:0.06em;">Counterevidence &amp; Open Questions</summary>
              <div style="margin-top:12px;">
                <h3>Counterevidence</h3><ul>{counter_html}</ul>
                <h3>Open Questions</h3><ul>{open_q_html}</ul>
              </div>
            </details>
          </section>
          <nav class="sd-ch-nav" aria-label="Chapter navigation">{prev_link}{next_link}</nav>
        </main>
        """
        (SITE_DIR / f"chapter-{ch_num:02d}.html").write_text(
            page_shell(f"Chapter {ch_num:02d}: {c['profile']}", "chapters", ch_body),
            encoding="utf-8",
        )

    # 3. Build site/packages.html (Searchable Packages & Downloads Hub with measured --bench receipts)
    bench_data = load_json(PKG_BENCHMARKS, {"passed_packages": 0, "by_slug": {}})
    bench_by_slug = bench_data.get("by_slug", {})
    pkg_rows_html = []
    for p in pkg_projects:
        st = by_id.get(p["id"], {}).get("status", "pending")
        b = bench_by_slug.get(p["slug"])
        bench_pill = (
            f'<span class="ev-pill">bench: {b["elapsed_ms"]}ms · {esc(b["headline"])}</span>'
            if b and b.get("passed")
            else ""
        )
        pkg_rows_html.append(
            f'<article class="sd-card pkg-item" data-ch="{p["chapter"]}" data-q="{esc((p["slug"] + " " + p["profile"] + " " + p["summary"]).lower())}">'
            f'<div class="ev-pills"><span class="ev-pill">Ch {p["chapter"]:02d}</span>'
            f'<span class="ev-pill{" ev-pill--rust" if st != "done" else ""}">{esc(st)}</span>{bench_pill}</div>'
            f'<h3>{esc(p["slug"])}</h3>'
            f'<p>{esc(p["summary"])}</p>'
            f'<p style="font-size:12.5px;color:var(--muted);">Profile: {esc(p["profile"])} · Path: <code>{esc(p["owned_path"])}</code></p>'
            f'<pre class="sd-code">pip install -e {esc(p["owned_path"])}\nPYTHONPATH={esc(p["owned_path"])}/src python3 -m {esc(p["module"])}.cli --bench</pre>'
            f'</article>'
        )
    ch_options = "".join(f'<option value="{c["chapter"]}">Chapter {c["chapter"]:02d} · {esc(c["profile"])}</option>' for c in ch_projects)
    packages_body = f"""
    <main class="sd-wrap">
      <div class="ev-pills" style="margin-bottom:10px;"><span class="ev-pill ev-pill--ink">Stream 1 · 50 Packages</span><span class="ev-pill ev-pill--rust">{done_pkgs}/50 Verified</span></div>
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">Packages &amp; Portfolio Hub</h1>
      <p class="sd-lead">50 standalone, installable, zero-dependency Python 3.10+ packages mapped 5-per-profile across the entire AI engineering lifecycle. Run all of them through <code>ai-jobs-suite</code> or install any package independently.</p>
      <pre class="sd-code" style="margin-bottom:20px;">PYTHONPATH=src python3 -m ai_jobs.suite_cli list
PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all</pre>
      <div class="sd-filter">
        <input id="pkg-search" type="search" placeholder="Filter packages by name, skill, or profile…">
        <select id="pkg-ch"><option value="">All 10 job profiles</option>{ch_options}</select>
      </div>
      <div class="sd-grid" id="pkg-grid">{"".join(pkg_rows_html)}</div>
    </main>
    <script>
      (function(){{
        var q = document.getElementById('pkg-search'), ch = document.getElementById('pkg-ch');
        var cards = [].slice.call(document.querySelectorAll('.pkg-item'));
        function apply(){{
          var needle = (q.value || '').toLowerCase().trim(), cv = ch.value;
          cards.forEach(function(el){{
            var ok = (!cv || el.getAttribute('data-ch') === cv) && (!needle || el.getAttribute('data-q').indexOf(needle) >= 0);
            el.hidden = !ok;
          }});
        }}
        q.addEventListener('input', apply); ch.addEventListener('change', apply);
      }})();
    </script>
    """
    (SITE_DIR / "packages.html").write_text(page_shell("Packages Hub", "packages", packages_body), encoding="utf-8")

    # 4. Build site/themes.html + theme-<slug>.html
    themes_list = canon.get("themes", [])
    theme_bar_spec = {
        "type": "bars",
        "title": "Controlled 15-Theme Distribution (Unique Canonical Postings)",
        "axisLabel": "Unique job postings",
        "unit": "",
        "items": [
            {"label": f"{t['theme_id']} {t['label']}", "value": t["unique_postings"], "em": i < 3}
            for i, t in enumerate(themes_list[:15])
        ],
    }
    theme_cards = "".join(
        f'<article class="sd-card">'
        f'<div class="ev-pills"><span class="ev-pill ev-pill--rust">{esc(t["theme_id"])}</span><span class="ev-pill">{t["unique_postings"]} postings · {t["unique_companies"]} co</span></div>'
        f'<h3><a href="theme-{esc(t["slug"])}.html" style="color:inherit;text-decoration:none;">{esc(t["label"])}</a></h3>'
        f'<p>{esc(t["description"])}</p>'
        f'</article>'
        for t in themes_list
    )
    themes_body = f"""
    <main class="sd-wrap">
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">Controlled Theme Atlas</h1>
      <p class="sd-lead">2,779 noisy raw theme labels collapsed into 15 stable themes across 3,341 unique postings and 389 companies.</p>
      <section class="sd-sec">{chart_figure(theme_bar_spec)}</section>
      <section class="sd-sec"><div class="sd-grid">{theme_cards}</div></section>
    </main>
    """
    (SITE_DIR / "themes.html").write_text(page_shell("Themes Atlas", "themes", themes_body), encoding="utf-8")

    for t in themes_list:
        linked_ch = next((c for c in ch_projects if c["theme_id"] == t["theme_id"]), ch_projects[0])
        t_body = f"""
        <main class="sd-wrap">
          <div class="ev-pills" style="margin-bottom:10px;"><span class="ev-pill ev-pill--rust">{esc(t["theme_id"])}</span><span class="ev-pill">{t["unique_postings"]} unique postings</span><span class="ev-pill">{t["unique_companies"]} companies</span></div>
          <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">{esc(t["label"])}</h1>
          <p class="sd-lead">{esc(t["description"])}</p>
          <div class="sd-card">
            <h3>Primary Chapter &amp; Portfolio Track</h3>
            <p>Read <a href="chapter-{linked_ch['chapter']:02d}.html">Chapter {linked_ch['chapter']:02d}: {esc(linked_ch['title'])}</a> and explore its 5 zero-dependency packages in the <a href="packages.html">Packages Hub</a>.</p>
          </div>
          <p style="margin-top:20px;"><a href="themes.html">← Back to Theme Atlas</a></p>
        </main>
        """
        (SITE_DIR / f"theme-{t['slug']}.html").write_text(page_shell(t["label"], "themes", t_body), encoding="utf-8")

    # 5. Build site/bridge.html
    bridge_body = f"""
    <main class="sd-wrap">
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">The Bridge: Benchmark Assumptions vs. Production Hiring Reality</h1>
      <p class="sd-lead">Why candidates who only build prompt demos struggle in technical interviews—and how the Mandatory Catch Loop turns every failure mode into a deterministic regression test.</p>
      <section class="sd-sec">{bridge_svg()}</section>
      <section class="sd-sec">
        <div class="vs-grid">
          <div class="vs-card vs-card--fail"><p class="vs-card__k">What Fails Interviews</p><h3>Tool-Name Lists Without Contracts</h3><p>Listing framework names without holdout datasets, latency math, permission boundaries, or failure recovery leaves hiring managers with no proof of production judgment.</p></div>
          <div class="vs-card vs-card--work"><p class="vs-card__k">What Wins Offers</p><h3>Small, Testable, Auditable Systems</h3><p>A zero-dependency CLI with clear input/output contracts, unit tests, worked cost/latency numbers, and documented failure limits proves you can own a real production surface.</p></div>
        </div>
      </section>
    </main>
    """
    (SITE_DIR / "bridge.html").write_text(page_shell("Bridge", "bridge", bridge_body), encoding="utf-8")

    # 6. Build site/deep-reads.html + flagship deep-*.html pages
    deep_specs = [
        ("kv-cache-math", "KV-Cache Memory & Continuous Batching Under Load", "ch04", "Why a 70B model runs smoothly for one user at 32k context yet triggers out-of-memory errors at batch size 16 unless FP8 quantization and scheduling caps are enforced."),
        ("eval-gates", "Locked Holdouts & Severity-Aware Release Gates", "ch01", "How a single average score hides critical safety regressions, and why slice-weighted locked holdouts catch 96% of regressions before deployment."),
        ("workflow-roi", "Rework Math: When AI Pilots Lose Time Instead of Saving It", "ch07", "A 6-minute handle-time saving turns negative when a 45% error rate forces a 12-minute human rework review."),
    ]
    live_data = load_json(LIVE_SUMMARY, {})
    pulse_data = load_json(MARKET_PULSE, {})
    deep_cards = "".join(
        f'<article class="sd-card">'
        f'<div class="ev-pills"><span class="ev-pill ev-pill--rust">Measured Lab</span><span class="ev-pill">{esc(qkey.upper())}</span></div>'
        f'<h3><a href="deep-{slug}.html" style="color:inherit;text-decoration:none;">{esc(title)}</a></h3>'
        f'<p>{esc(desc)}</p>'
        f'</article>'
        for slug, title, qkey, desc in deep_specs
    ) + (
        '<article class="sd-card">'
        '<div class="ev-pills"><span class="ev-pill ev-pill--rust">Live HTTP Lab</span><span class="ev-pill">OpenAI-Compatible</span></div>'
        '<h3><a href="deep-live-http-lab.html" style="color:inherit;text-decoration:none;">OpenAI-Compatible HTTP Benchmark &amp; Fallback Lab</a></h3>'
        '<p>Real HTTP round-trip latency, token accounting, prompt-injection containment, and 503 overload fallback measurements.</p>'
        '</article>'
    )
    deep_index_body = f"""
    <main class="sd-wrap">
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">Deep Reads · Measured Local &amp; HTTP Reruns</h1>
      <p class="sd-lead">Focused quantitative breakdowns backed by deterministic zero-GPU reruns in <code>experiments/run_all.py</code> and real HTTP benchmark receipts in <code>experiments/live_benchmark_lab.py</code>.</p>
      <div class="sd-grid">{deep_cards}</div>
    </main>
    """
    (SITE_DIR / "deep-reads.html").write_text(page_shell("Deep Reads", "deep", deep_index_body), encoding="utf-8")
    (SITE_DIR / "deep-live-http-lab.html").write_text(build_live_lab_html(page_shell, live_data, chart_figure), encoding="utf-8")
    (SITE_DIR / "workbench.html").write_text(build_workbench_html(page_shell, pkg_projects, ch_projects), encoding="utf-8")
    (SITE_DIR / "products.html").write_text(build_products_html(page_shell), encoding="utf-8")
    (SITE_DIR / "control-plane.html").write_text(
        build_control_plane_html(page_shell, load_json(GAMEDAY_PATH, {}), load_json(EMPIRICAL_PATH, {})),
        encoding="utf-8",
    )
    (SITE_DIR / "war-room.html").write_text(
        build_war_room_html(page_shell, WAR_ROOM_INCIDENTS, load_json(WAR_ROOM_PATH, {})),
        encoding="utf-8",
    )
    (SITE_DIR / "career-os.html").write_text(
        build_career_os_html(page_shell, pulse=pulse_data if pulse_data else None),
        encoding="utf-8",
    )
    (SITE_DIR / "lab-studio.html").write_text(
        build_lab_studio_html(page_shell),
        encoding="utf-8",
    )
    arena_data = load_json(ARENA_REPORT, None)
    (SITE_DIR / "arena.html").write_text(
        build_arena_html(page_shell, report=arena_data),
        encoding="utf-8",
    )
    design_studio_data = load_json(DESIGN_STUDIO_RECEIPT, None)
    (SITE_DIR / "design-studio.html").write_text(
        build_design_studio_html(page_shell, receipt=design_studio_data),
        encoding="utf-8",
    )
    compliance_data = load_json(COMPLIANCE_PACK, None)
    (SITE_DIR / "compliance.html").write_text(
        build_compliance_html(page_shell, pack=compliance_data),
        encoding="utf-8",
    )
    redteam_data = load_json(REDTEAM_REPORT, None)
    (SITE_DIR / "redteam.html").write_text(
        build_redteam_html(page_shell, report=redteam_data),
        encoding="utf-8",
    )
    agent_debugger_data = load_json(AGENT_DEBUGGER_RECEIPT, None)
    (SITE_DIR / "agent-debugger.html").write_text(
        build_agent_debugger_html(page_shell, receipt=agent_debugger_data),
        encoding="utf-8",
    )
    briefings_data = load_json(HIRING_PROOF_PACK, None)
    (SITE_DIR / "briefings.html").write_text(
        build_briefings_html(page_shell, pack=briefings_data),
        encoding="utf-8",
    )
    roofline_data = load_json(ROOFLINE_RECEIPT, None) or load_or_run_roofline_receipt()
    (SITE_DIR / "roofline.html").write_text(
        build_roofline_html(page_shell, receipt=roofline_data),
        encoding="utf-8",
    )
    rollout_data = load_json(ROLLOUT_LEDGER, None) or load_or_run_ledger()
    (SITE_DIR / "rollout-lab.html").write_text(
        build_rollout_html(page_shell, ledger=rollout_data),
        encoding="utf-8",
    )
    (SITE_DIR / "quickstart.html").write_text(
        build_quickstart_html(
            page_shell,
            passport=load_json(PASSPORT_PATH, None),
            bench_receipt=load_json(EMPIRICAL_PATH, None),
        ),
        encoding="utf-8",
    )
    posttrain_data = load_json(POSTTRAIN_RECEIPT, None) or load_or_run_posttrain_receipt()
    (SITE_DIR / "posttrain-lab.html").write_text(
        build_posttrain_html(page_shell, receipt=posttrain_data),
        encoding="utf-8",
    )
    rag_lab_data = load_json(RAG_LAB_RECEIPT, None) or load_or_run_rag_lab_receipt()
    (SITE_DIR / "rag-lab.html").write_text(
        build_rag_lab_html(page_shell, receipt=rag_lab_data),
        encoding="utf-8",
    )
    voice_lab_data = load_json(VOICE_LAB_RECEIPT, None) or load_or_run_voice_lab_receipt()
    (SITE_DIR / "voice-lab.html").write_text(
        build_voice_lab_html(page_shell, receipt=voice_lab_data),
        encoding="utf-8",
    )
    cluster_lab_data = load_json(CLUSTER_LAB_RECEIPT, None) or load_or_run_cluster_lab_receipt()
    (SITE_DIR / "cluster-lab.html").write_text(
        build_cluster_lab_html(page_shell, receipt=cluster_lab_data),
        encoding="utf-8",
    )
    memory_lab_data = load_json(MEMORY_LAB_RECEIPT, None) or load_or_run_memory_lab_receipt()
    (SITE_DIR / "memory-lab.html").write_text(
        build_memory_lab_html(page_shell, receipt=memory_lab_data),
        encoding="utf-8",
    )
    finops_data = load_json(FINOPS_RECEIPT, None) or load_or_run_finops_receipt()
    (SITE_DIR / "finops-lab.html").write_text(
        build_finops_lab_html(page_shell, receipt=finops_data),
        encoding="utf-8",
    )
    data_curation_data = load_json(DATA_CURATION_RECEIPT, None) or load_or_run_data_curation_receipt()
    (SITE_DIR / "data-curation-lab.html").write_text(
        build_data_curation_html(page_shell, receipt=data_curation_data),
        encoding="utf-8",
    )
    edge_quant_data = load_json(EDGE_QUANT_RECEIPT, None) or load_or_run_edge_quant_receipt()
    (SITE_DIR / "edge-quant-lab.html").write_text(
        build_edge_quant_html(page_shell, receipt=edge_quant_data),
        encoding="utf-8",
    )
    ann_index_data = load_json(ANN_INDEX_RECEIPT, None) or load_or_run_ann_index_receipt()
    (SITE_DIR / "ann-index-lab.html").write_text(
        build_ann_index_html(page_shell, receipt=ann_index_data),
        encoding="utf-8",
    )
    specdecode_data = load_json(SPECDECODE_RECEIPT, None) or load_or_run_specdecode_receipt()
    (SITE_DIR / "specdecode-lab.html").write_text(
        build_specdecode_html(page_shell, receipt=specdecode_data),
        encoding="utf-8",
    )
    multiregion_data = load_json(MULTIREGION_RECEIPT, None) or load_or_run_multiregion_receipt()
    (SITE_DIR / "multiregion-lab.html").write_text(
        build_multiregion_html(page_shell, receipt=multiregion_data),
        encoding="utf-8",
    )
    toolbench_data = load_json(TOOLBENCH_RECEIPT, None) or load_or_run_toolbench_receipt()
    (SITE_DIR / "toolbench-lab.html").write_text(
        build_toolbench_html(page_shell, receipt=toolbench_data),
        encoding="utf-8",
    )
    kernel_fusion_data = load_json(KERNEL_FUSION_RECEIPT, None) or load_or_run_kernel_fusion_receipt()
    (SITE_DIR / "kernel-fusion-lab.html").write_text(
        build_kernel_fusion_html(page_shell, receipt=kernel_fusion_data),
        encoding="utf-8",
    )
    privacy_guardrails_data = load_json(PRIVACY_GUARDRAILS_RECEIPT, None) or load_or_run_privacy_guardrails_receipt()
    (SITE_DIR / "privacy-guardrails-lab.html").write_text(
        build_privacy_guardrails_html(page_shell, receipt=privacy_guardrails_data),
        encoding="utf-8",
    )
    eval_flywheel_data = load_json(EVAL_FLYWHEEL_RECEIPT, None) or load_or_run_eval_flywheel_receipt()
    (SITE_DIR / "eval-flywheel-lab.html").write_text(
        build_eval_flywheel_html(page_shell, receipt=eval_flywheel_data),
        encoding="utf-8",
    )
    moe_routing_data = load_json(MOE_ROUTING_RECEIPT, None) or load_or_run_moe_routing_receipt()
    (SITE_DIR / "moe-routing-lab.html").write_text(
        build_moe_routing_html(page_shell, receipt=moe_routing_data),
        encoding="utf-8",
    )
    testtime_scaling_data = load_json(TESTTIME_SCALING_RECEIPT, None) or load_or_run_testtime_scaling_receipt()
    (SITE_DIR / "testtime-scaling-lab.html").write_text(
        build_testtime_scaling_html(page_shell, receipt=testtime_scaling_data),
        encoding="utf-8",
    )
    multimodal_vlm_data = load_json(MULTIMODAL_VLM_RECEIPT, None) or load_or_run_multimodal_vlm_receipt()
    (SITE_DIR / "multimodal-vlm-lab.html").write_text(
        build_multimodal_vlm_html(page_shell, receipt=multimodal_vlm_data),
        encoding="utf-8",
    )
    (SITE_DIR / "command-center.html").write_text(
        build_command_center_html(page_shell, snapshot=command_center_data),
        encoding="utf-8",
    )
    certification_data = load_json(CERTIFICATION_RECEIPT, None) or load_or_run_certification_receipt()
    (SITE_DIR / "certification.html").write_text(
        build_certification_html(page_shell, receipt=certification_data),
        encoding="utf-8",
    )
    interview_sim_data = load_json(INTERVIEW_SIM_RECEIPT, None) or load_or_run_interview_sim_receipt()
    (SITE_DIR / "interview-sim.html").write_text(
        build_interview_sim_html(page_shell, receipt=interview_sim_data),
        encoding="utf-8",
    )
    write_openapi_and_cards(root=REPO_ROOT)
    (SITE_DIR / "api-docs.html").write_text(
        build_api_docs_html(page_shell, spec=build_openapi_spec(REPO_ROOT), root=REPO_ROOT),
        encoding="utf-8",
    )
    (SITE_DIR / "sandbox.html").write_text(build_sandbox_html(page_shell, load_json(BUNDLE_MANIFEST, {})), encoding="utf-8")
    (SITE_DIR / "leaderboard.html").write_text(build_leaderboard_html(page_shell, load_json(LEADERBOARD_PATH, {}), chart_figure), encoding="utf-8")
    (SITE_DIR / "passport.html").write_text(build_passport_html(page_shell, load_json(PASSPORT_PATH, {})), encoding="utf-8")
    (SITE_DIR / "interview.html").write_text(build_interview_html(page_shell), encoding="utf-8")
    (SITE_DIR / "architecture.html").write_text(build_architecture_html(page_shell, canon_sum, bench_data), encoding="utf-8")
    (SITE_DIR / "pulse.html").write_text(build_pulse_html(page_shell, pulse_data, chart_figure), encoding="utf-8")
    (SITE_DIR / "showcase.html").write_text(build_showcase_html(page_shell), encoding="utf-8")
    (SITE_DIR / "runtime-mode.json").write_text(json.dumps({"mode": "static_browser"}, indent=2) + "\n", encoding="utf-8")

    for slug, title, qkey, desc in deep_specs:
        ch_chart = charts_by_query.get(qkey)
        d_body = f"""
        <main class="sd-wrap">
          <div class="ev-pills" style="margin-bottom:10px;"><span class="ev-pill ev-pill--rust">Deep Read</span><span class="ev-pill">Zero-GPU Measured</span></div>
          <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">{esc(title)}</h1>
          <p class="sd-lead">{esc(desc)}</p>
          {f'<section class="sd-sec">{chart_figure(ch_chart)}</section>' if ch_chart else ''}
          <div class="sd-card"><h3>Provenance &amp; Reproducibility</h3><p>Generated deterministically by <code>python3 experiments/run_all.py</code> into <code>experiments/results/summary.json</code>. Rerun locally in under 100 ms with zero GPU and zero network calls.</p></div>
          <p style="margin-top:20px;"><a href="deep-reads.html">← Back to Deep Reads</a></p>
        </main>
        """
        (SITE_DIR / f"deep-{slug}.html").write_text(page_shell(title, "deep", d_body), encoding="utf-8")

    # 7. Build site/ledger.html (Privacy-redacted Audit Ledger)
    ledger_rows = "".join(
        f'<tr><td><code>{esc(p["id"])}</code></td><td>{esc(p["track"])}</td><td><code>{esc(p["owned_path"])}</code></td><td><span class="ev-pill{" ev-pill--rust" if by_id.get(p["id"], {}).get("status") != "done" else ""}">{esc(by_id.get(p["id"], {}).get("status", "pending"))}</span></td></tr>'
        for p in projects
    )
    ledger_body = f"""
    <main class="sd-wrap">
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">Audit Ledger &amp; Factory Manifest</h1>
      <p class="sd-lead">Privacy-redacted status across all 60 disjoint factory projects (50 packages + 10 chapters), zero-GPU experiment receipts, and canonical deduplication counts.</p>
      <div class="sd-card" style="margin-bottom:20px;">
        <h3>Corpus &amp; Factory Receipts</h3>
        <p>Canonical Store: <strong>{_canon(canon_sum.get("unique_postings"), "{:,}")}</strong> unique postings across <strong>{_canon(canon_sum.get("unique_companies"), "{:,}")}</strong> companies ({_canon(canon_sum.get("duplicate_rate_pct"), "{}")}% duplicates collapsed). Factory Progress: <strong>{done_pkgs}/50</strong> packages verified, <strong>{done_chs}/10</strong> chapters verified.</p>
      </div>
      <div class="sd-table-wrap">
        <table class="sd-table">
          <thead><tr><th>Project ID</th><th>Track</th><th>Disjoint Owned Path</th><th>Status</th></tr></thead>
          <tbody>{ledger_rows}</tbody>
        </table>
      </div>
    </main>
    """
    (SITE_DIR / "ledger.html").write_text(page_shell("Audit Ledger", "ledger", ledger_body), encoding="utf-8")

    # 7b. Refresh site/assets/search-index.json before Step 8 manifest hashing
    write_search_index()

    # 7c. scale-model pages (site/guide/), read from repository metadata
    build_guide_pages(SITE_DIR, REPO_ROOT)

    # 7d. Mirror docs/ (Keynote Library, Taxonomy, Career Command Center, PDFs) into site/docs/ for GitHub Pages
    docs_src = REPO_ROOT / "docs"
    docs_dst = SITE_DIR / "docs"
    if docs_src.is_dir():
        if docs_dst.exists():
            shutil.rmtree(docs_dst)
        shutil.copytree(docs_src, docs_dst)

    # 8. Emit site/manifest.json with SHA-256 hashes
    files_meta: dict[str, dict[str, Any]] = {}
    for fpath in sorted(SITE_DIR.rglob("*")):
        if not fpath.is_file() or fpath.name == "manifest.json":
            continue
        rel = fpath.relative_to(SITE_DIR).as_posix()
        raw = fpath.read_bytes()
        files_meta[rel] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    site_manifest = {
        "contract": "ai-jobs.drawing-set-site.v1",
        "file_count": len(files_meta),
        "packages_done": done_pkgs,
        "chapters_done": done_chs,
        "files": files_meta,
    }
    (SITE_DIR / "manifest.json").write_text(json.dumps(site_manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Site Build PASS: {len(files_meta)} files hashed into site/manifest.json (packages={done_pkgs}/50, chapters={done_chs}/10)")
    return site_manifest


if __name__ == "__main__":
    build_site()
