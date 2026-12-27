#!/usr/bin/env python3
"""Compile all 17 Target-Role Conversion Kit playbooks (JF01-JF12 + NE01-NE05) into a zero-CDN Signal Desk HTML app.

Reads `docs/career-kit/jf*.md` and `docs/career-kit/ne*.md` and writes `docs/career-kit/index.html`.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CAREER_KIT_DIR = REPO_ROOT / "docs" / "career-kit"
OUTPUT_HTML = CAREER_KIT_DIR / "index.html"

TRACK_META: list[dict[str, Any]] = [
    {
        "id": "JF01",
        "category": "technical",
        "file": "jf01_frontier_research_pretraining_playbook.md",
        "short_title": "Frontier Research & Pre-Training",
        "salary_badge": "$160k–$313.7k Research Band",
        "salary_range": "$160k–$314k",
        "salary_k": 237,
        "demand_badge": "Frontier Labs & Enterprise Research",
        "share_label": "Salesforce · Varian · FutureSearch",
        "repos": ["dataforge-align", "inferlens-bench", "vericite-rag"],
        "accent": "#c084fc",
        "skills": ["python_pytorch", "dpo_rl_evals", "cuda_triton", "rag_evals"],
        "envs": ["frontier_lab", "enterprise_f1000"],
        "fit_note": "Scaling laws, data mixtures, decontamination, and distributed pre-training stability.",
    },
    {
        "id": "JF02",
        "category": "technical",
        "file": "jf02_post_training_rl_evals_playbook.md",
        "short_title": "Post-Training, RL & Evals",
        "salary_badge": "$201,751 F1000 med",
        "salary_range": "$185k–$295k",
        "salary_k": 202,
        "demand_badge": "Specialist Lab & Enterprise",
        "share_label": "Varian · Salesforce RL",
        "repos": ["dataforge-align", "inferlens-bench"],
        "accent": "#a78bfa",
        "skills": ["python_pytorch", "dpo_rl_evals", "rag_evals"],
        "envs": ["frontier_lab", "enterprise_f1000"],
        "fit_note": "DPO/GRPO/RLVR sweeps, verifiable rewards, leakage quarantine, and eval harnesses.",
    },
    {
        "id": "JF03",
        "category": "technical",
        "file": "jf03_applied_ai_grounded_rag_playbook.md",
        "short_title": "Applied AI & Grounded RAG",
        "salary_badge": "$209,125 F1000 / $195k Open",
        "salary_range": "$165k–$260k",
        "salary_k": 209,
        "demand_badge": "#1 Volume (66.7% F1000 · 38.9% Open)",
        "share_label": "66.7% F1000 · 38.9% Open",
        "repos": ["vericite-rag", "ai-platform-mesh", "clinical-audit-workbench"],
        "accent": "#38bdf8",
        "skills": ["python_pytorch", "rag_evals", "agents_mcp"],
        "envs": ["enterprise_f1000", "customer_gtm"],
        "fit_note": "Widest hiring funnel: hybrid retrieval, span citations, abstention, and eval gates.",
    },
    {
        "id": "JF04",
        "category": "technical",
        "file": "jf04_agentic_harness_engineer_playbook.md",
        "short_title": "Agentic & Harness Engineer",
        "salary_badge": "$175k–$275k Senior Harness",
        "salary_range": "$175k–$275k",
        "salary_k": 225,
        "demand_badge": "#2 Open Market (15.1% Open · 9.3% F1000)",
        "share_label": "15.1% Open · 9.3% F1000",
        "repos": ["ai-platform-mesh", "vericite-rag", "trustplane-firewall"],
        "accent": "#34d399",
        "skills": ["python_pytorch", "agents_mcp", "rag_evals", "appsec_redteam"],
        "envs": ["frontier_lab", "enterprise_f1000", "customer_gtm"],
        "fit_note": "Bounded tool loops, MCP permissioning, deterministic replay, and coding agents.",
    },
    {
        "id": "JF05",
        "category": "technical",
        "file": "jf05_ai_platform_inference_playbook.md",
        "short_title": "AI Platform & Inference",
        "salary_badge": "$246,150 F1000 (#1 Paid F1000)",
        "salary_range": "$200k–$300k",
        "salary_k": 246,
        "demand_badge": "9.3% F1000 · 5.9% Open",
        "share_label": "9.3% F1000 · 5.9% Open",
        "repos": ["inferlens-bench", "ai-platform-mesh", "dataforge-align"],
        "accent": "#f59e0b",
        "skills": ["vllm_k8s_finops", "python_pytorch", "cuda_triton"],
        "envs": ["enterprise_f1000", "infra_silicon"],
        "fit_note": "TTFT/ITL SLOs, KV-cache planning, vLLM/K8s failover routing, and per-tenant FinOps.",
    },
    {
        "id": "JF06",
        "category": "technical",
        "file": "jf06_gpu_kernels_compilers_playbook.md",
        "short_title": "GPU Kernels & Compilers",
        "salary_badge": "$170k–$300k+ GPU Systems",
        "salary_range": "$170k–$300k+",
        "salary_k": 255,
        "demand_badge": "NVIDIA · Nebius · Inference Engines",
        "share_label": "CUDA · Triton · NCCL",
        "repos": ["inferlens-bench", "dataforge-align", "ai-platform-mesh"],
        "accent": "#fb923c",
        "skills": ["cuda_triton", "vllm_k8s_finops", "python_pytorch"],
        "envs": ["infra_silicon", "frontier_lab"],
        "fit_note": "Fused Triton/CUDA/CUTLASS kernels, torch.compile/MLIR passes, and NCCL MFU tuning.",
    },
    {
        "id": "JF07",
        "category": "technical",
        "file": "jf07_ai_hardware_silicon_playbook.md",
        "short_title": "AI Hardware & Custom Silicon",
        "salary_badge": "$190k–$300k+ Silicon Band",
        "salary_range": "$190k–$300k+",
        "salary_k": 265,
        "demand_badge": "ASIC · TPU · GPU Architecture",
        "share_label": "RTL · HBM3e · UCIe · MXFP4",
        "repos": ["inferlens-bench", "dataforge-align", "ai-platform-mesh"],
        "accent": "#facc15",
        "skills": ["rtl_silicon", "cuda_triton", "vllm_k8s_finops"],
        "envs": ["infra_silicon"],
        "fit_note": "Systolic arrays, HBM3e/SRAM hierarchies, UCIe fabrics, and MXFP4/FP8 co-design.",
    },
    {
        "id": "JF08",
        "category": "technical",
        "file": "jf08_robotics_physical_ai_playbook.md",
        "short_title": "Robotics & Physical AI",
        "salary_badge": "$202,323 F1000 med",
        "salary_range": "$170k–$265k",
        "salary_k": 202,
        "demand_badge": "7.3% Open Market",
        "share_label": "7.3% Open · MuJoCo/ROS 2",
        "repos": ["MuJoCo/ROS 2 Benchmarks", "inferlens-bench", "ai-platform-mesh"],
        "accent": "#fb7185",
        "skills": ["robotics_sim", "python_pytorch", "cuda_triton"],
        "envs": ["robotics_physical", "frontier_lab"],
        "fit_note": "MuJoCo/ROS 2 control loops, sim-to-real gauntlets, 3D perception, and edge latency.",
    },
    {
        "id": "JF09",
        "category": "technical",
        "file": "jf09_ai_security_safety_playbook.md",
        "short_title": "AI Security & Safety",
        "salary_badge": "$247,500 Open (#1 Paid Open)",
        "salary_range": "$180k–$375k",
        "salary_k": 248,
        "demand_badge": "8.4% Open Market",
        "share_label": "8.4% Open · #1 Paid Open",
        "repos": ["trustplane-firewall", "clinical-audit-workbench", "ai-platform-mesh"],
        "accent": "#f87171",
        "skills": ["appsec_redteam", "agents_mcp", "product_gov", "clinical_reg"],
        "envs": ["enterprise_f1000", "healthcare_reg", "frontier_lab"],
        "fit_note": "Prompt-injection firewalls, red-teaming, zero-trust proxies, and model-risk controls.",
    },
    {
        "id": "JF10",
        "category": "technical",
        "file": "jf10_clinical_regulated_ai_playbook.md",
        "short_title": "Clinical & Regulated AI",
        "salary_badge": "$175k–$255k Regulated Band",
        "salary_range": "$175k–$255k",
        "salary_k": 215,
        "demand_badge": "HIPAA · FDA 21 CFR Part 11",
        "share_label": "Varian · McKesson · Doctolib",
        "repos": ["clinical-audit-workbench", "vericite-rag", "trustplane-firewall"],
        "accent": "#2dd4bf",
        "skills": ["clinical_reg", "rag_evals", "appsec_redteam", "product_gov"],
        "envs": ["healthcare_reg", "enterprise_f1000"],
        "fit_note": "HIPAA Safe Harbor de-ID, clinical citations, HITL review, and Merkle audit vaults.",
    },
    {
        "id": "JF11",
        "category": "technical",
        "file": "jf11_forward_deployed_ai_architect_playbook.md",
        "short_title": "Forward-Deployed AI Architect",
        "salary_badge": "$204,487 F1000 (+15–25% OTE)",
        "salary_range": "$162k–$250k + OTE",
        "salary_k": 204,
        "demand_badge": "#3 Open Market (14.0% Open · 3.9% F1000)",
        "share_label": "14.0% Open · 3.9% F1000",
        "repos": ["ai-platform-mesh", "vericite-rag", "clinical-audit-workbench"],
        "accent": "#60a5fa",
        "skills": ["solutions_gtm", "rag_evals", "agents_mcp", "vllm_k8s_finops"],
        "envs": ["customer_gtm", "enterprise_f1000"],
        "fit_note": "30-day customer VPC deployments, executive discovery, and cryptographic Proof Receipts.",
    },
    {
        "id": "JF12",
        "category": "technical",
        "file": "jf12_ai_product_design_governance_playbook.md",
        "short_title": "AI Product, Design & Governance",
        "salary_badge": "$155k–$299k+ Staff PM / Dir",
        "salary_range": "$155k–$299k+",
        "salary_k": 227,
        "demand_badge": "Squarespace · Marriott · Clean Harbors",
        "share_label": "PM · Trust UX · Governance Ops",
        "repos": ["ai-platform-mesh", "clinical-audit-workbench", "vericite-rag", "trustplane-firewall"],
        "accent": "#818cf8",
        "skills": ["product_gov", "clinical_reg", "solutions_gtm", "rag_evals", "enablement_ux"],
        "envs": ["enterprise_f1000", "healthcare_reg", "customer_gtm"],
        "fit_note": "Eval-driven PRDs, citation/abstention UX, NIST/EU AI Act governance, and FinOps ROI.",
    },
    {
        "id": "NE01",
        "category": "executive_public",
        "file": "ne01_chief_ai_officer_strategy_playbook.md",
        "short_title": "Chief AI Officer (CAIO) & AI Strategy",
        "salary_badge": "$280k–$500k+ C-Suite / SVP",
        "salary_range": "$280k–$500k+",
        "salary_k": 390,
        "demand_badge": "Fortune 1000 · PE · Federal CAIO",
        "share_label": "C-Suite · P&L · Board Risk",
        "repos": ["ai-platform-mesh", "3-Way Market Atlas", "inferlens-bench", "clinical-audit-workbench"],
        "accent": "#f472b6",
        "skills": ["exec_strategy", "product_gov", "finops_procurement", "solutions_gtm"],
        "envs": ["csuite_board", "enterprise_f1000"],
        "fit_note": "Enterprise AI capital allocation, paved-road governance, build-vs-buy TCO, and board risk.",
    },
    {
        "id": "NE02",
        "category": "executive_public",
        "file": "ne02_ai_legal_ip_privacy_counsel_playbook.md",
        "short_title": "AI Legal, IP, Privacy & Regulatory Counsel",
        "salary_badge": "$200k–$360k Counsel / DGC",
        "salary_range": "$200k–$360k",
        "salary_k": 280,
        "demand_badge": "EU AI Act · HIPAA · IP / ZDR DPAs",
        "share_label": "JD · AIGP · Regulatory",
        "repos": ["clinical-audit-workbench", "ai-platform-mesh", "dataforge-align", "trustplane-firewall"],
        "accent": "#e879f9",
        "skills": ["legal_ip_privacy", "clinical_reg", "product_gov", "appsec_redteam"],
        "envs": ["legal_finance", "healthcare_reg", "enterprise_f1000"],
        "fit_note": "AI MSAs/DPAs, ZDR & IP indemnity redlines, EU AI Act Annex III, and training-data provenance.",
    },
    {
        "id": "NE03",
        "category": "executive_public",
        "file": "ne03_ai_procurement_finops_capacity_playbook.md",
        "short_title": "AI Procurement, Vendor Risk & FinOps",
        "salary_badge": "$145k–$240k FinOps / Sourcing",
        "salary_range": "$145k–$240k",
        "salary_k": 193,
        "demand_badge": "Token FinOps · GPU Capacity · TPRM",
        "share_label": "FinOps · Sourcing · TPRM",
        "repos": ["ai-platform-mesh", "inferlens-bench", "trustplane-firewall", "clinical-audit-workbench"],
        "accent": "#fbbf24",
        "skills": ["finops_procurement", "vllm_k8s_finops", "exec_strategy", "legal_ip_privacy"],
        "envs": ["legal_finance", "enterprise_f1000", "csuite_board"],
        "fit_note": "Per-tenant spend caps, PTU vs. neocloud GPU negotiations, shelfware audits, and TPRM gates.",
    },
    {
        "id": "NE04",
        "category": "executive_public",
        "file": "ne04_ai_workforce_enablement_ux_playbook.md",
        "short_title": "AI Workforce Enablement, Change & UX Research",
        "salary_badge": "$110k–$185k Enablement / UXR",
        "salary_range": "$110k–$185k",
        "salary_k": 148,
        "demand_badge": "Adoption · Automation Bias · HITL UX",
        "share_label": "Enablement · Change · UXR",
        "repos": ["17-Track Conversion Studio", "vericite-rag", "clinical-audit-workbench", "trustplane-firewall"],
        "accent": "#22d3ee",
        "skills": ["enablement_ux", "product_gov", "solutions_gtm", "rag_evals"],
        "envs": ["enterprise_f1000", "healthcare_reg", "customer_gtm"],
        "fit_note": "Workflow-specific upskilling, automation-bias UX studies, calibrated trust, and adoption ROI.",
    },
    {
        "id": "NE05",
        "category": "executive_public",
        "file": "ne05_public_sector_defense_national_labs_playbook.md",
        "short_title": "Public Sector, Cleared Defense & National Labs",
        "salary_badge": "$130k–$300k+ Federal / Cleared",
        "salary_range": "$130k–$300k+",
        "salary_k": 215,
        "demand_badge": "FedRAMP High · IL4–IL6 · DOE Labs",
        "share_label": "Sovereign AI · cATO · TEVV",
        "repos": ["ai-platform-mesh", "trustplane-firewall", "vericite-rag", "clinical-audit-workbench", "inferlens-bench"],
        "accent": "#4ade80",
        "skills": ["public_defense", "appsec_redteam", "exec_strategy", "vllm_k8s_finops", "solutions_gtm"],
        "envs": ["public_defense_env", "healthcare_reg", "enterprise_f1000"],
        "fit_note": "Air-gapped IL5/IL6 cATO, OMB M-24-10 governance, FAR/OTA acquisition, and National Lab TEVV.",
    },
]


def inline_md_to_html(text: str) -> str:
    """Convert inline markdown (bold, italic, code, links) to safe HTML."""
    escaped = html.escape(text, quote=True)
    # Inline code first using placeholder tokens so underscores/stars inside code stay literal
    code_tokens: list[str] = []

    def _replace_code(match: re.Match[str]) -> str:
        idx = len(code_tokens)
        code_tokens.append(f"<code>{match.group(1)}</code>")
        return f"\x00CODE{idx}\x00"

    escaped = re.sub(r"`([^`]+)`", _replace_code, escaped)
    # Links [label](url)
    escaped = re.sub(
        r"\[([^\]]+)\]\((https?://[^)]+)\)",
        r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>',
        escaped,
    )
    # Bold **text**
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    # Italic *text*
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)

    for idx, token_html in enumerate(code_tokens):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", token_html)
    return escaped


def md_block_to_html(md_text: str) -> str:
    """Convert a markdown section (headings, lists, paragraphs, tables) to clean HTML."""
    lines = md_text.strip().splitlines()
    out: list[str] = []
    in_ul = False
    in_ol = False
    in_table = False
    table_header_done = False

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def close_table() -> None:
        nonlocal in_table, table_header_done
        if in_table:
            out.append("</tbody></table></div>")
            in_table = False
            table_header_done = False

    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped or stripped == "---":
            close_lists()
            close_table()
            continue

        # Table row
        if stripped.startswith("|") and stripped.endswith("|"):
            close_lists()
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cells):
                continue
            if not in_table:
                out.append('<div class="table-wrap"><table class="data-table"><thead><tr>')
                for c in cells:
                    out.append(f"<th>{inline_md_to_html(c)}</th>")
                out.append("</tr></thead><tbody>")
                in_table = True
                table_header_done = True
            else:
                out.append("<tr>")
                for c in cells:
                    out.append(f"<td>{inline_md_to_html(c)}</td>")
                out.append("</tr>")
            continue
        else:
            close_table()

        if stripped.startswith("### "):
            close_lists()
            out.append(f"<h4>{inline_md_to_html(stripped[4:].strip())}</h4>")
            continue

        ol_match = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if ol_match:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{inline_md_to_html(ol_match.group(2))}</li>")
            continue

        ul_match = re.match(r"^-\s+(.*)$", stripped)
        if ul_match:
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            indent_class = ' class="sub-item"' if raw_line.startswith("  ") else ""
            out.append(f"<li{indent_class}>{inline_md_to_html(ul_match.group(1))}</li>")
            continue

        close_lists()
        out.append(f"<p>{inline_md_to_html(stripped)}</p>")

    close_lists()
    close_table()
    return "\n".join(out)


def parse_drills(section3_md: str, track_id: str) -> list[dict[str, Any]]:
    """Extract the 3 timed drills with rubric items and strong-hire signals."""
    drill_blocks = re.split(r"(?m)^###\s+", section3_md.strip())
    drills: list[dict[str, Any]] = []
    for idx, block in enumerate(drill_blocks):
        block = block.strip()
        if not block or not block.lower().startswith("drill"):
            continue
        lines = block.splitlines()
        title = lines[0].strip()
        body = "\n".join(lines[1:])

        prompt_match = re.search(r"-\s+\*\*Prompt:\*\*\s*(.+)", body)
        prompt = prompt_match.group(1).strip() if prompt_match else ""

        rubric_items: list[dict[str, Any]] = []
        signals: list[dict[str, str]] = []

        mode = ""
        for ln in lines[1:]:
            s = ln.strip()
            if s.startswith("- **Concrete Grading Rubric:**"):
                mode = "rubric"
                continue
            if s.startswith("- **Strong-Hire Signals:**"):
                mode = "signals"
                continue
            if s.startswith("- **Prompt:**"):
                mode = ""
                continue
            if not s.startswith("- "):
                continue
            item_text = s[2:].strip()
            if mode == "rubric":
                weight_match = re.search(r"\((\d+)%\)", item_text)
                weight = int(weight_match.group(1)) if weight_match else 25
                item_id = f"{track_id}_d{len(drills)+1}_r{len(rubric_items)+1}"
                rubric_items.append(
                    {
                        "id": item_id,
                        "weight": weight,
                        "html": inline_md_to_html(item_text),
                    }
                )
            elif mode == "signals":
                sig_id = f"{track_id}_d{len(drills)+1}_s{len(signals)+1}"
                signals.append(
                    {
                        "id": sig_id,
                        "html": inline_md_to_html(item_text),
                    }
                )

        drills.append(
            {
                "index": len(drills) + 1,
                "title": title,
                "prompt_html": inline_md_to_html(prompt),
                "rubric": rubric_items,
                "signals": signals,
            }
        )
    return drills


def parse_playbook(meta: dict[str, Any]) -> dict[str, Any]:
    """Parse a single playbook markdown file into structured JSON for the web studio."""
    path = CAREER_KIT_DIR / meta["file"]
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")

    title_match = re.search(r"(?m)^#\s+(.+)$", text)
    full_title = title_match.group(1).strip() if title_match else meta["short_title"]

    mandate_match = re.search(r">\s+\*\*Core Mandate:\*\*\s*(.+)", text)
    mandate = mandate_match.group(1).strip() if mandate_match else ""

    # Split into major ## sections
    sec_splits = re.split(r"(?m)^##\s+", text)
    sections: dict[str, str] = {}
    for chunk in sec_splits[1:]:
        first_nl = chunk.find("\n")
        if first_nl == -1:
            continue
        heading = chunk[:first_nl].strip()
        body = chunk[first_nl + 1 :].strip()
        if heading.startswith("1."):
            sections["market"] = body
        elif heading.startswith("2."):
            sections["resume"] = body
        elif heading.startswith("3."):
            sections["drills"] = body
        elif heading.startswith("4."):
            sections["redflags"] = body

    resume_md = sections.get("resume", "")
    # Clean plain-text resume blueprint for 1-click clipboard copy
    resume_copy_text = f"# {full_title} — 1-Page Resume Blueprint\n\n{resume_md}".strip()

    return {
        "id": meta["id"],
        "category": meta["category"],
        "file": meta["file"],
        "short_title": meta["short_title"],
        "full_title": full_title,
        "mandate": mandate,
        "mandate_html": inline_md_to_html(mandate),
        "salary_badge": meta["salary_badge"],
        "salary_range": meta["salary_range"],
        "salary_k": meta["salary_k"],
        "demand_badge": meta["demand_badge"],
        "share_label": meta["share_label"],
        "repos": meta["repos"],
        "accent": meta["accent"],
        "skills": meta["skills"],
        "envs": meta["envs"],
        "fit_note": meta["fit_note"],
        "market_html": md_block_to_html(sections.get("market", "")),
        "resume_html": md_block_to_html(resume_md),
        "resume_copy_text": resume_copy_text,
        "full_markdown": text.strip() + "\n",
        "drills": parse_drills(sections.get("drills", ""), meta["id"]),
        "redflags_html": md_block_to_html(sections.get("redflags", "")),
    }


def render_html(tracks: list[dict[str, Any]]) -> str:
    """Render the zero-CDN Signal Desk Career Command Center HTML document."""
    tracks_json = json.dumps(tracks, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Career Command Center — 17-Track AI Role Conversion Studio</title>
  <style>
    :root {{
      --bg: #0b0f17;
      --bg-elev: #111827;
      --bg-card: #151e2e;
      --bg-subtle: #1c2638;
      --border: #263348;
      --text: #e6edf7;
      --text-muted: #94a3b8;
      --accent: #38bdf8;
      --accent-soft: rgba(56, 189, 248, 0.14);
      --green: #34d399;
      --green-soft: rgba(52, 211, 153, 0.14);
      --amber: #f59e0b;
      --amber-soft: rgba(245, 158, 11, 0.14);
      --red: #f87171;
      --red-soft: rgba(248, 113, 113, 0.14);
      --shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
      --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      --font-mono: 'JetBrains Mono', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
    }}

    [data-theme="light"] {{
      --bg: #f6f8fb;
      --bg-elev: #ffffff;
      --bg-card: #ffffff;
      --bg-subtle: #eef2f7;
      --border: #d5dfec;
      --text: #0f172a;
      --text-muted: #475569;
      --accent: #0284c7;
      --accent-soft: rgba(2, 132, 199, 0.10);
      --green: #059669;
      --green-soft: rgba(5, 150, 105, 0.10);
      --amber: #d97706;
      --amber-soft: rgba(217, 119, 6, 0.12);
      --red: #dc2626;
      --red-soft: rgba(220, 38, 38, 0.10);
      --shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
    }}

    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--text);
      font-family: var(--font-sans);
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
    }}

    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}

    code {{
      font-family: var(--font-mono);
      font-size: 0.86em;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      padding: 0.1em 0.38em;
      border-radius: 5px;
    }}

    /* Top Signal Desk Bar */
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 40;
      background: var(--bg-elev);
      border-bottom: 1px solid var(--border);
      padding: 0.85rem 1.5rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.85rem;
    }}

    .brand {{
      display: flex;
      align-items: center;
      gap: 0.75rem;
    }}

    .brand-dot {{
      width: 11px;
      height: 11px;
      border-radius: 999px;
      background: var(--green);
      box-shadow: 0 0 0 4px var(--green-soft);
    }}

    .brand h1 {{
      margin: 0;
      font-size: 1.02rem;
      font-weight: 700;
      letter-spacing: -0.01em;
    }}

    .brand .sub {{
      font-size: 0.78rem;
      color: var(--text-muted);
      font-family: var(--font-mono);
    }}

    .topbar-actions {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.5rem;
    }}

    .atlas-link {{
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      padding: 0.38rem 0.7rem;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--text);
      font-size: 0.78rem;
      font-weight: 600;
      transition: border-color 0.15s ease, transform 0.15s ease;
    }}

    .atlas-link:hover {{
      border-color: var(--accent);
      text-decoration: none;
      transform: translateY(-1px);
    }}

    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 0.4rem;
      padding: 0.45rem 0.85rem;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--text);
      font-family: var(--font-sans);
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s ease;
    }}

    .btn:hover {{ border-color: var(--accent); }}
    .btn-primary {{
      background: var(--accent);
      border-color: var(--accent);
      color: #06131f;
    }}
    [data-theme="light"] .btn-primary {{ color: #ffffff; }}
    .btn-primary:hover {{ filter: brightness(1.08); }}
    .btn-sm {{ padding: 0.3rem 0.6rem; font-size: 0.76rem; }}

    /* Layout Shell */
    .shell {{
      max-width: 1440px;
      margin: 0 auto;
      padding: 1.25rem 1.5rem 3rem;
      display: grid;
      grid-template-columns: 300px minmax(0, 1fr);
      gap: 1.25rem;
      align-items: start;
    }}

    /* Sidebar Track Selector */
    .sidebar {{
      position: sticky;
      top: 4.7rem;
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 1rem;
      box-shadow: var(--shadow);
    }}

    .sidebar-header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      margin-bottom: 0.65rem;
    }}

    .category-filters {{
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
      margin-bottom: 0.75rem;
      padding-bottom: 0.75rem;
      border-bottom: 1px solid var(--border);
    }}

    .cat-pill {{
      width: 100%;
      text-align: left;
      padding: 0.38rem 0.65rem;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--text-muted);
      font-family: var(--font-sans);
      font-size: 0.76rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.14s ease;
    }}

    .cat-pill:hover {{ border-color: var(--accent); color: var(--text); }}
    .cat-pill.active {{
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent);
    }}

    .sidebar-header h2 {{
      margin: 0;
      font-size: 0.82rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-muted);
    }}

    .track-list {{
      display: flex;
      flex-direction: column;
      gap: 0.45rem;
    }}

    .track-btn {{
      width: 100%;
      text-align: left;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 0.65rem 0.75rem;
      cursor: pointer;
      color: var(--text);
      transition: border-color 0.15s ease, background 0.15s ease;
    }}

    .track-btn:hover {{ border-color: var(--accent); }}
    .track-btn.active {{
      border-color: var(--accent);
      background: var(--accent-soft);
    }}

    .track-btn-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
    }}

    .track-id {{
      font-family: var(--font-mono);
      font-size: 0.76rem;
      font-weight: 700;
      padding: 0.1rem 0.42rem;
      border-radius: 5px;
      background: var(--bg-elev);
      border: 1px solid var(--border);
    }}

    .track-readiness {{
      font-family: var(--font-mono);
      font-size: 0.74rem;
      color: var(--text-muted);
    }}

    .track-name {{
      font-size: 0.88rem;
      font-weight: 700;
      margin: 0.3rem 0 0.18rem;
    }}

    .track-meta-line {{
      font-size: 0.74rem;
      color: var(--text-muted);
      display: flex;
      justify-content: space-between;
      gap: 0.4rem;
    }}

    /* Main Content */
    .main {{
      display: flex;
      flex-direction: column;
      gap: 1.15rem;
      min-width: 0;
    }}

    .hero-card, .section-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 1.35rem 1.5rem;
      box-shadow: var(--shadow);
    }}

    .hero-top {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 1rem;
    }}

    .hero-title {{
      margin: 0.25rem 0 0.5rem;
      font-size: 1.45rem;
      line-height: 1.25;
      letter-spacing: -0.02em;
    }}

    .hero-mandate {{
      margin: 0;
      color: var(--text-muted);
      font-size: 0.94rem;
      max-width: 82ch;
    }}

    .badges {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      margin-top: 0.95rem;
    }}

    .badge {{
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      font-family: var(--font-mono);
      font-size: 0.77rem;
      font-weight: 600;
      padding: 0.28rem 0.62rem;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
    }}

    .badge-salary {{
      background: var(--green-soft);
      border-color: var(--green);
      color: var(--green);
    }}

    .badge-demand {{
      background: var(--amber-soft);
      border-color: var(--amber);
      color: var(--amber);
    }}

    .badge-repo {{
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent);
    }}

    /* Comp Comparison Strip */
    .comp-strip {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 0.65rem;
      margin-top: 1rem;
      padding-top: 1rem;
      border-top: 1px solid var(--border);
    }}

    .comp-cell {{
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 0.6rem 0.75rem;
    }}

    .comp-label {{
      font-size: 0.72rem;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }}

    .comp-value {{
      font-family: var(--font-mono);
      font-size: 1.02rem;
      font-weight: 700;
      margin-top: 0.15rem;
    }}

    /* Section Tabs */
    .subtabs {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
    }}

    .subtab {{
      padding: 0.45rem 0.9rem;
      border-radius: 9px;
      border: 1px solid var(--border);
      background: var(--bg-card);
      color: var(--text-muted);
      font-weight: 600;
      font-size: 0.84rem;
      cursor: pointer;
    }}

    .subtab.active {{
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--text);
    }}

    .section-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
      margin-bottom: 0.9rem;
      padding-bottom: 0.65rem;
      border-bottom: 1px solid var(--border);
    }}

    .section-head h3 {{
      margin: 0;
      font-size: 1.08rem;
    }}

    .prose h4 {{
      margin: 1.15rem 0 0.45rem;
      font-size: 0.96rem;
      color: var(--accent);
    }}

    .prose ul, .prose ol {{
      margin: 0.4rem 0 0.85rem;
      padding-left: 1.3rem;
    }}

    .prose li {{ margin-bottom: 0.38rem; font-size: 0.92rem; }}
    .prose li.sub-item {{ margin-left: 1.1rem; list-style-type: circle; }}
    .prose p {{ margin: 0.45rem 0; font-size: 0.92rem; }}

    /* Drills */
    .drill-card {{
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1rem 1.15rem;
      margin-bottom: 1rem;
    }}

    .drill-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.65rem;
      margin-bottom: 0.6rem;
    }}

    .drill-title {{
      margin: 0;
      font-size: 1rem;
      font-weight: 700;
    }}

    .drill-controls {{
      display: flex;
      align-items: center;
      gap: 0.45rem;
      flex-wrap: wrap;
    }}

    .score-pill {{
      font-family: var(--font-mono);
      font-size: 0.78rem;
      font-weight: 700;
      padding: 0.22rem 0.58rem;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-card);
    }}

    .score-low {{ color: var(--red); border-color: var(--red); background: var(--red-soft); }}
    .score-mid {{ color: var(--amber); border-color: var(--amber); background: var(--amber-soft); }}
    .score-high {{ color: var(--green); border-color: var(--green); background: var(--green-soft); }}

    .drill-prompt {{
      background: var(--bg-card);
      border-left: 3px solid var(--accent);
      padding: 0.7rem 0.9rem;
      border-radius: 0 8px 8px 0;
      font-size: 0.9rem;
      margin-bottom: 0.85rem;
    }}

    .checklist-group-title {{
      font-size: 0.76rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-muted);
      margin: 0.7rem 0 0.4rem;
      font-weight: 700;
    }}

    .check-item {{
      display: flex;
      align-items: flex-start;
      gap: 0.6rem;
      padding: 0.45rem 0.55rem;
      border-radius: 8px;
      cursor: pointer;
      font-size: 0.88rem;
    }}

    .check-item:hover {{ background: var(--bg-card); }}
    .check-item input {{
      margin-top: 0.28rem;
      width: 16px;
      height: 16px;
      accent-color: var(--green);
      cursor: pointer;
      flex-shrink: 0;
    }}

    /* Table */
    .table-wrap {{ overflow-x: auto; }}
    .data-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.88rem;
    }}
    .data-table th, .data-table td {{
      text-align: left;
      padding: 0.65rem 0.75rem;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
    }}
    .data-table th {{
      background: var(--bg-subtle);
      font-size: 0.78rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--text-muted);
    }}

    /* Market Comp Matrix */
    .bar-bg {{
      height: 8px;
      background: var(--bg-subtle);
      border-radius: 999px;
      overflow: hidden;
      min-width: 90px;
    }}
    .bar-fill {{
      height: 100%;
      border-radius: 999px;
    }}

    .toast {{
      position: fixed;
      bottom: 1.25rem;
      right: 1.25rem;
      background: var(--bg-elev);
      border: 1px solid var(--green);
      color: var(--text);
      padding: 0.65rem 1rem;
      border-radius: 10px;
      font-size: 0.84rem;
      font-weight: 600;
      box-shadow: var(--shadow);
      opacity: 0;
      transform: translateY(8px);
      pointer-events: none;
      transition: all 0.2s ease;
      z-index: 60;
    }}
    .toast.show {{ opacity: 1; transform: translateY(0); }}

    /* 60-Second Role Matcher */
    .matcher-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 1rem 1.25rem;
      box-shadow: var(--shadow);
    }}
    .matcher-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.65rem;
    }}
    .matcher-title {{
      margin: 0;
      font-size: 0.98rem;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 0.5rem;
    }}
    .matcher-sub {{
      font-size: 0.8rem;
      color: var(--text-muted);
      margin-top: 0.15rem;
    }}
    .matcher-body {{
      margin-top: 0.9rem;
      padding-top: 0.85rem;
      border-top: 1px solid var(--border);
      display: grid;
      gap: 0.85rem;
    }}
    .matcher-body.collapsed {{ display: none; }}
    .matcher-group-label {{
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-muted);
      font-weight: 700;
      margin-bottom: 0.4rem;
    }}
    .chip-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
    }}
    .chip {{
      padding: 0.3rem 0.65rem;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--text);
      font-size: 0.78rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.14s ease;
    }}
    .chip:hover {{ border-color: var(--accent); }}
    .chip.selected {{
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent);
    }}
    .matcher-results {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 0.65rem;
    }}
    .match-card {{
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 0.75rem 0.85rem;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 0.5rem;
    }}
    .match-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.4rem;
    }}
    .match-score {{
      font-family: var(--font-mono);
      font-size: 0.74rem;
      font-weight: 700;
      color: var(--green);
      background: var(--green-soft);
      border: 1px solid var(--green);
      border-radius: 999px;
      padding: 0.1rem 0.48rem;
    }}
    .match-name {{
      font-size: 0.88rem;
      font-weight: 700;
      margin: 0.25rem 0 0.2rem;
    }}
    .match-note {{
      font-size: 0.77rem;
      color: var(--text-muted);
      line-height: 1.45;
      margin: 0;
    }}
    .match-foot {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
      margin-top: 0.25rem;
      font-family: var(--font-mono);
      font-size: 0.74rem;
      color: var(--text-muted);
    }}

    @media (max-width: 980px) {{
      .shell {{ grid-template-columns: 1fr; }}
      .sidebar {{ position: static; }}
      .comp-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .matcher-results {{ grid-template-columns: 1fr; }}
    }}

    /* Print-to-PDF 1-Page Cheat Sheet Styles */
    @page {{
      margin: 0.5in;
    }}

    @media print {{
      :root, [data-theme="light"], [data-theme="dark"] {{
        --bg: #ffffff;
        --bg-elev: #ffffff;
        --bg-card: #ffffff;
        --bg-subtle: #f8fafc;
        --border: #cbd5e1;
        --text: #0f172a;
        --text-muted: #334155;
        --accent: #0f172a;
        --accent-soft: #f1f5f9;
        --green: #0f172a;
        --green-soft: #f1f5f9;
        --amber: #0f172a;
        --amber-soft: #f1f5f9;
        --red: #0f172a;
        --red-soft: #f1f5f9;
        --shadow: none;
      }}

      html, body {{
        background: #ffffff !important;
        color: #0f172a !important;
        font-size: 9.5pt;
        line-height: 1.38;
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
      }}

      .topbar,
      .sidebar,
      .matcher-card,
      .subtabs,
      .toast,
      .hero-actions,
      .drill-controls,
      [data-copy-inline],
      button {{
        display: none !important;
      }}

      .shell {{
        display: block !important;
        max-width: 100% !important;
        padding: 0 !important;
        margin: 0 !important;
      }}

      .main {{
        gap: 0.65rem !important;
      }}

      .hero-card,
      .section-card {{
        background: #ffffff !important;
        border: 1px solid #cbd5e1 !important;
        border-radius: 6px !important;
        padding: 0.65rem 0.85rem !important;
        box-shadow: none !important;
        margin-bottom: 0.55rem !important;
      }}

      .hero-title {{
        font-size: 14pt !important;
        margin: 0.15rem 0 0.25rem !important;
      }}

      .hero-mandate {{
        font-size: 9pt !important;
        color: #334155 !important;
      }}

      .badges {{
        margin-top: 0.45rem !important;
        gap: 0.3rem !important;
      }}

      .badge,
      .track-id,
      code {{
        background: #f8fafc !important;
        color: #0f172a !important;
        border: 1px solid #94a3b8 !important;
        font-size: 7.5pt !important;
        padding: 0.08rem 0.35rem !important;
      }}

      .comp-strip {{
        grid-template-columns: repeat(4, minmax(0, 1fr)) !important;
        gap: 0.4rem !important;
        margin-top: 0.5rem !important;
        padding-top: 0.5rem !important;
        break-inside: avoid;
      }}

      .comp-cell {{
        background: #f8fafc !important;
        border: 1px solid #cbd5e1 !important;
        padding: 0.35rem 0.5rem !important;
        border-radius: 4px !important;
      }}

      .comp-value {{
        font-size: 9pt !important;
      }}

      .section-head {{
        margin-bottom: 0.45rem !important;
        padding-bottom: 0.3rem !important;
        page-break-after: avoid;
        break-after: avoid;
      }}

      .section-head h3 {{
        font-size: 11pt !important;
      }}

      .prose h4 {{
        color: #0f172a !important;
        font-size: 9.5pt !important;
        margin: 0.55rem 0 0.2rem !important;
        page-break-after: avoid;
        break-after: avoid;
      }}

      .prose li,
      .prose p {{
        font-size: 8.8pt !important;
        margin-bottom: 0.2rem !important;
      }}

      .drill-card {{
        background: #ffffff !important;
        border: 1px solid #cbd5e1 !important;
        border-radius: 6px !important;
        padding: 0.55rem 0.7rem !important;
        margin-bottom: 0.5rem !important;
        break-inside: avoid;
      }}

      .drill-prompt {{
        background: #f8fafc !important;
        border-left: 3px solid #334155 !important;
        padding: 0.4rem 0.6rem !important;
        font-size: 8.5pt !important;
        margin-bottom: 0.45rem !important;
      }}

      .check-item {{
        padding: 0.15rem 0 !important;
        font-size: 8.5pt !important;
      }}

      .data-table {{
        font-size: 8.2pt !important;
      }}

      .data-table th,
      .data-table td {{
        padding: 0.3rem 0.45rem !important;
      }}

      tr {{
        break-inside: avoid;
      }}

      a {{
        color: #0f172a !important;
        text-decoration: none !important;
      }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span class="brand-dot" aria-hidden="true"></span>
      <div>
        <h1>Career Command Center · 17-Track AI Conversion Studio</h1>
        <div class="sub">Zero-CDN Signal Desk · All 17/17 AI Tracks (JF01–JF12 + NE01–NE05) · Dec 26, 2026 Audit</div>
      </div>
    </div>
    <div class="topbar-actions">
      <a class="atlas-link" href="../index.html">← Portfolio Hub</a>
      <a class="atlas-link" href="https://mehtama1234.github.io/ai-market-intelligence-atlas/" target="_blank" rel="noopener noreferrer">Startup ATS Atlas ↗</a>
      <a class="atlas-link" href="https://mehtama1234.github.io/fortune-1000-ai-jobs/" target="_blank" rel="noopener noreferrer">Fortune 1000 AI Jobs ↗</a>
      <a class="atlas-link" href="https://mehtama1234.github.io/all-market-ai-jobs/" target="_blank" rel="noopener noreferrer">All-Market AI Jobs ↗</a>
      <button id="themeToggle" class="btn" type="button" aria-label="Toggle light and dark theme">Light Mode</button>
    </div>
  </header>

  <div class="shell">
    <aside class="sidebar" aria-label="AI Job Family Tracks">
      <div class="sidebar-header">
        <h2>17 Target Tracks</h2>
        <span id="overallReadiness" class="track-readiness">0% ready</span>
      </div>
      <div class="category-filters" id="categoryFilters" role="group" aria-label="Filter tracks by category">
        <button class="cat-pill active" type="button" data-category-filter="all">All 17 (JF01–JF12 + NE01–NE05)</button>
        <button class="cat-pill" type="button" data-category-filter="technical">Technical JF01–JF12 (12)</button>
        <button class="cat-pill" type="button" data-category-filter="executive_public">Executive &amp; Public Sector NE01–NE05 (5)</button>
      </div>
      <div id="trackList" class="track-list"></div>
    </aside>

    <main class="main">
      <section class="matcher-card" id="roleMatcher" aria-label="60-Second Role Matcher">
        <div class="matcher-head">
          <div>
            <h2 class="matcher-title">Which Track Fits Me? (60-Second Role Matcher)</h2>
            <div class="matcher-sub">Pick your technical, executive, or governance strengths and target environment to rank your top 3 tracks out of 17 (JF01–JF12 + NE01–NE05).</div>
          </div>
          <div style="display:flex; gap:0.45rem; flex-wrap:wrap;">
            <button id="matcherResetBtn" class="btn btn-sm" type="button">Clear</button>
            <button id="matcherToggleBtn" class="btn btn-sm" type="button" aria-expanded="true">Collapse</button>
          </div>
        </div>
        <div id="matcherBody" class="matcher-body">
          <div>
            <div class="matcher-group-label">1. Technical, Executive, Legal &amp; Governance Strengths</div>
            <div id="skillChips" class="chip-row"></div>
          </div>
          <div>
            <div class="matcher-group-label">2. Target Environment</div>
            <div id="envChips" class="chip-row"></div>
          </div>
          <div>
            <div class="matcher-group-label">Top 3 Matching Tracks (Click to jump directly to playbook)</div>
            <div id="matcherResults" class="matcher-results"></div>
          </div>
        </div>
      </section>

      <section class="hero-card" id="heroCard"></section>

      <nav class="subtabs" aria-label="Playbook Sections">
        <button class="subtab active" data-tab="all" type="button">Full Playbook</button>
        <button class="subtab" data-tab="market" type="button">1. Market & Comp</button>
        <button class="subtab" data-tab="resume" type="button">2. Resume Blueprint</button>
        <button class="subtab" data-tab="drills" type="button">3. War-Room Drills</button>
        <button class="subtab" data-tab="redflags" type="button">4. Red Flags</button>
        <button class="subtab" data-tab="compare" type="button">All 17 Tracks Matrix</button>
      </nav>

      <div id="contentArea"></div>
    </main>
  </div>

  <div id="toast" class="toast" role="status" aria-live="polite"></div>

  <script id="tracks-data" type="application/json">{tracks_json}</script>
  <script>
    (() => {{
      const TRACKS = JSON.parse(document.getElementById("tracks-data").textContent);
      const SCORE_KEY = "career_kit_drill_scores_v1";
      const THEME_KEY = "career_kit_theme";
      const ACTIVE_TRACK_KEY = "career_kit_active_track";

      let scores = {{}};
      try {{
        scores = JSON.parse(localStorage.getItem(SCORE_KEY) || "{{}}");
      }} catch (_) {{
        scores = {{}};
      }}

      let activeTrackId = localStorage.getItem(ACTIVE_TRACK_KEY) || "JF03";
      if (!TRACKS.some((t) => t.id === activeTrackId)) activeTrackId = TRACKS[0].id;
      let activeCategory = "all";
      let activeTab = "all";
      const timers = {{}};

      const themeToggle = document.getElementById("themeToggle");
      function applyTheme(theme) {{
        document.documentElement.setAttribute("data-theme", theme);
        themeToggle.textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
        try {{ localStorage.setItem(THEME_KEY, theme); }} catch (_) {{}}
      }}
      applyTheme(localStorage.getItem(THEME_KEY) || "dark");
      themeToggle.addEventListener("click", () => {{
        const cur = document.documentElement.getAttribute("data-theme") || "dark";
        applyTheme(cur === "dark" ? "light" : "dark");
      }});

      function showToast(msg) {{
        const el = document.getElementById("toast");
        el.textContent = msg;
        el.classList.add("show");
        clearTimeout(el._t);
        el._t = setTimeout(() => el.classList.remove("show"), 2200);
      }}

      function saveScores() {{
        try {{ localStorage.setItem(SCORE_KEY, JSON.stringify(scores)); }} catch (_) {{}}
      }}

      function calcDrillScore(drill) {{
        let totalWeight = 0;
        let earned = 0;
        drill.rubric.forEach((r) => {{
          totalWeight += r.weight;
          if (scores[r.id]) earned += r.weight;
        }});
        if (!totalWeight) return 0;
        return Math.round((earned / totalWeight) * 100);
      }}

      function calcTrackReadiness(track) {{
        if (!track.drills.length) return 0;
        const sum = track.drills.reduce((acc, d) => acc + calcDrillScore(d), 0);
        return Math.round(sum / track.drills.length);
      }}

      function scoreBandClass(pct) {{
        if (pct >= 85) return "score-high";
        if (pct >= 60) return "score-mid";
        return "score-low";
      }}

      function scoreBandLabel(pct) {{
        if (pct >= 85) return `${{pct}}% · Strong Hire`;
        if (pct >= 60) return `${{pct}}% · Hire`;
        return `${{pct}}% · Practice`;
      }}

      function getVisibleTracks() {{
        if (activeCategory === "all") return TRACKS;
        return TRACKS.filter((t) => t.category === activeCategory);
      }}

      function renderSidebar() {{
        const list = document.getElementById("trackList");
        list.innerHTML = "";
        let totalPct = 0;
        TRACKS.forEach((t) => {{
          totalPct += calcTrackReadiness(t);
        }});
        const visibleTracks = getVisibleTracks();
        visibleTracks.forEach((t) => {{
          const pct = calcTrackReadiness(t);
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "track-btn" + (t.id === activeTrackId ? " active" : "");
          btn.dataset.trackId = t.id;
          btn.innerHTML = `
            <div class="track-btn-top">
              <span class="track-id" style="border-left: 3px solid ${{t.accent}}">${{t.id}}</span>
              <span class="track-readiness">${{pct}}% drill score</span>
            </div>
            <div class="track-name">${{t.short_title}}</div>
            <div class="track-meta-line">
              <span>${{t.salary_range}}</span>
              <span>${{t.share_label}}</span>
            </div>
          `;
          btn.addEventListener("click", () => {{
            activeTrackId = t.id;
            try {{ localStorage.setItem(ACTIVE_TRACK_KEY, activeTrackId); }} catch (_) {{}}
            renderAll();
          }});
          list.appendChild(btn);
        }});
        const avg = Math.round(totalPct / TRACKS.length);
        document.getElementById("overallReadiness").textContent = `${{avg}}% avg ready`;
      }}

      function copyResumeBlueprint(track) {{
        const text = track.resume_copy_text;
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(text).then(
            () => showToast(`Copied ${{track.id}} Resume Blueprint to clipboard`),
            () => fallbackCopy(text, track.id)
          );
        }} else {{
          fallbackCopy(text, track.id);
        }}
      }}

      function fallbackCopy(text, trackId) {{
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        try {{
          document.execCommand("copy");
          showToast(`Copied ${{trackId}} Resume Blueprint to clipboard`);
        }} catch (_) {{
          showToast("Copy blocked by browser — select text manually");
        }}
        document.body.removeChild(ta);
      }}

      function downloadStudyPacket(track) {{
        const md = track.full_markdown || track.resume_copy_text || "";
        const blob = new Blob([md], {{ type: "text/markdown;charset=utf-8" }});
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `${{track.id.toLowerCase()}}-study-packet.md`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        showToast(`Downloaded ${{track.id}} Study Packet (.md)`);
      }}

      function renderHero(track) {{
        const pct = calcTrackReadiness(track);
        const hero = document.getElementById("heroCard");
        hero.innerHTML = `
          <div class="hero-top">
            <div>
              <span class="track-id" style="border-left: 3px solid ${{track.accent}}">${{track.id}} · Target Conversion Playbook</span>
              <h2 class="hero-title">${{track.full_title}}</h2>
              <p class="hero-mandate">${{track.mandate_html}}</p>
            </div>
            <div class="hero-actions" style="display:flex; gap:0.5rem; flex-wrap:wrap;">
              <button id="copyResumeBtn" class="btn btn-primary" type="button">Copy Resume Blueprint</button>
              <button id="printCheatSheetBtn" class="btn" type="button">Print Cheat Sheet</button>
              <button id="downloadPacketBtn" class="btn" type="button">Download Study Packet (.md)</button>
              <button id="resetTrackBtn" class="btn" type="button">Reset Track Scores</button>
            </div>
          </div>
          <div class="badges">
            <span class="badge badge-salary">Comp: ${{track.salary_badge}}</span>
            <span class="badge badge-demand">Demand: ${{track.demand_badge}}</span>
            ${{track.repos.map((r) => `<span class="badge badge-repo">Proof: ${{r}}</span>`).join("")}}
          </div>
          <div class="comp-strip">
            <div class="comp-cell">
              <div class="comp-label">USD Base Band</div>
              <div class="comp-value">${{track.salary_range}}</div>
            </div>
            <div class="comp-cell">
              <div class="comp-label">Market Share / Anchor</div>
              <div class="comp-value">${{track.share_label}}</div>
            </div>
            <div class="comp-cell">
              <div class="comp-label">Timed War-Room Drills</div>
              <div class="comp-value">${{track.drills.length}} × 45 min</div>
            </div>
            <div class="comp-cell">
              <div class="comp-label">Self-Scored Readiness</div>
              <div class="comp-value">${{pct}}%</div>
            </div>
          </div>
        `;
        document.getElementById("copyResumeBtn").addEventListener("click", () => copyResumeBlueprint(track));
        document.getElementById("printCheatSheetBtn").addEventListener("click", () => window.print());
        document.getElementById("downloadPacketBtn").addEventListener("click", () => downloadStudyPacket(track));
        document.getElementById("resetTrackBtn").addEventListener("click", () => {{
          track.drills.forEach((d) => {{
            d.rubric.forEach((r) => delete scores[r.id]);
            d.signals.forEach((s) => delete scores[s.id]);
          }});
          saveScores();
          renderAll();
          showToast(`Reset interview drill scores for ${{track.id}}`);
        }});
      }}

      function formatMMSS(sec) {{
        const m = String(Math.floor(sec / 60)).padStart(2, "0");
        const s = String(sec % 60).padStart(2, "0");
        return `${{m}}:${{s}}`;
      }}

      function attachTimer(timerKey, displayEl, startBtn, resetBtn) {{
        if (!timers[timerKey]) {{
          timers[timerKey] = {{ remaining: 45 * 60, running: false, interval: null }};
        }}
        const st = timers[timerKey];
        displayEl.textContent = formatMMSS(st.remaining);
        startBtn.textContent = st.running ? "Pause" : "Start 45m";

        startBtn.addEventListener("click", () => {{
          if (st.running) {{
            clearInterval(st.interval);
            st.running = false;
            startBtn.textContent = "Resume";
          }} else {{
            st.running = true;
            startBtn.textContent = "Pause";
            st.interval = setInterval(() => {{
              if (st.remaining > 0) {{
                st.remaining -= 1;
                displayEl.textContent = formatMMSS(st.remaining);
              }} else {{
                clearInterval(st.interval);
                st.running = false;
                startBtn.textContent = "Done";
              }}
            }}, 1000);
          }}
        }});

        resetBtn.addEventListener("click", () => {{
          clearInterval(st.interval);
          st.running = false;
          st.remaining = 45 * 60;
          displayEl.textContent = formatMMSS(st.remaining);
          startBtn.textContent = "Start 45m";
        }});
      }}

      function buildDrillsSection(track) {{
        const card = document.createElement("section");
        card.className = "section-card";
        card.innerHTML = `
          <div class="section-head">
            <h3>3. Timed System-Design & War-Room Interview Drills (Self-Scoring)</h3>
            <span class="track-readiness">Persisted automatically in localStorage</span>
          </div>
        `;
        track.drills.forEach((d) => {{
          const pct = calcDrillScore(d);
          const wrap = document.createElement("div");
          wrap.className = "drill-card";
          const timerKey = `${{track.id}}_d${{d.index}}`;
          wrap.innerHTML = `
            <div class="drill-head">
              <h4 class="drill-title">${{d.title}}</h4>
              <div class="drill-controls">
                <span class="score-pill ${{scoreBandClass(pct)}}">${{scoreBandLabel(pct)}}</span>
                <span class="score-pill" data-timer-display>45:00</span>
                <button class="btn btn-sm" type="button" data-timer-start>Start 45m</button>
                <button class="btn btn-sm" type="button" data-timer-reset>Reset</button>
              </div>
            </div>
            <div class="drill-prompt"><strong>Prompt:</strong> ${{d.prompt_html}}</div>
            <div class="checklist-group-title">Concrete Grading Rubric (Check each criterion you nailed)</div>
            <div data-rubric-list></div>
            <div class="checklist-group-title">Strong-Hire Bonus Signals</div>
            <div data-signal-list></div>
          `;
          const rList = wrap.querySelector("[data-rubric-list]");
          d.rubric.forEach((r) => {{
            const label = document.createElement("label");
            label.className = "check-item";
            const checked = scores[r.id] ? "checked" : "";
            label.innerHTML = `<input type="checkbox" ${{checked}} /> <span>${{r.html}}</span>`;
            label.querySelector("input").addEventListener("change", (e) => {{
              scores[r.id] = e.target.checked;
              saveScores();
              renderSidebar();
              renderHero(track);
              const pill = wrap.querySelector(".score-pill");
              const newPct = calcDrillScore(d);
              pill.className = `score-pill ${{scoreBandClass(newPct)}}`;
              pill.textContent = scoreBandLabel(newPct);
            }});
            rList.appendChild(label);
          }});

          const sList = wrap.querySelector("[data-signal-list]");
          d.signals.forEach((s) => {{
            const label = document.createElement("label");
            label.className = "check-item";
            const checked = scores[s.id] ? "checked" : "";
            label.innerHTML = `<input type="checkbox" ${{checked}} /> <span>${{s.html}}</span>`;
            label.querySelector("input").addEventListener("change", (e) => {{
              scores[s.id] = e.target.checked;
              saveScores();
            }});
            sList.appendChild(label);
          }});

          attachTimer(
            timerKey,
            wrap.querySelector("[data-timer-display]"),
            wrap.querySelector("[data-timer-start]"),
            wrap.querySelector("[data-timer-reset]")
          );
          card.appendChild(wrap);
        }});
        return card;
      }}

      function buildCompareSection() {{
        const card = document.createElement("section");
        card.className = "section-card";
        const maxK = Math.max(...TRACKS.map((t) => t.salary_k));
        const rows = TRACKS.map((t) => {{
          const widthPct = Math.round((t.salary_k / maxK) * 100);
          const ready = calcTrackReadiness(t);
          return `
            <tr>
              <td><span class="track-id" style="border-left:3px solid ${{t.accent}}">${{t.id}}</span></td>
              <td><strong>${{t.short_title}}</strong></td>
              <td>${{t.demand_badge}}</td>
              <td>
                <div style="font-family:var(--font-mono); font-size:0.8rem; margin-bottom:4px;">${{t.salary_badge}}</div>
                <div class="bar-bg"><div class="bar-fill" style="width:${{widthPct}}%; background:${{t.accent}};"></div></div>
              </td>
              <td>${{t.repos.map((r) => `<code>${{r}}</code>`).join(" ")}}</td>
              <td><span class="score-pill ${{scoreBandClass(ready)}}">${{ready}}%</span></td>
            </tr>
          `;
        }}).join("");

        card.innerHTML = `
          <div class="section-head">
            <h3>All 17 AI Role Tracks — Salary, Demand & Proof Matrix</h3>
            <span class="track-readiness">Click any track on the left to open its playbook</span>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Track</th>
                  <th>Role Family</th>
                  <th>Market Demand Signal</th>
                  <th>Observed USD Base</th>
                  <th>Primary Flagship Proof</th>
                  <th>Drill Ready</th>
                </tr>
              </thead>
              <tbody>${{rows}}</tbody>
            </table>
          </div>
        `;
        return card;
      }}

      function renderContent(track) {{
        const area = document.getElementById("contentArea");
        area.innerHTML = "";

        if (activeTab === "compare") {{
          area.appendChild(buildCompareSection());
          return;
        }}

        if (activeTab === "all" || activeTab === "market") {{
          const sec = document.createElement("section");
          sec.className = "section-card prose";
          sec.innerHTML = `
            <div class="section-head">
              <h3>1. Exact Market Demand & Verified USD Base Band</h3>
              <span class="badge badge-salary">${{track.salary_badge}}</span>
            </div>
            ${{track.market_html}}
          `;
          area.appendChild(sec);
        }}

        if (activeTab === "all" || activeTab === "resume") {{
          const sec = document.createElement("section");
          sec.className = "section-card prose";
          sec.innerHTML = `
            <div class="section-head">
              <h3>2. Tailored 1-Page Resume Structure & Bullet Blueprints</h3>
              <button class="btn btn-primary btn-sm" type="button" data-copy-inline>Copy Resume Blueprint</button>
            </div>
            ${{track.resume_html}}
          `;
          sec.querySelector("[data-copy-inline]").addEventListener("click", () => copyResumeBlueprint(track));
          area.appendChild(sec);
        }}

        if (activeTab === "all" || activeTab === "drills") {{
          area.appendChild(buildDrillsSection(track));
        }}

        if (activeTab === "all" || activeTab === "redflags") {{
          const sec = document.createElement("section");
          sec.className = "section-card prose";
          sec.innerHTML = `
            <div class="section-head">
              <h3>4. Red Flags & Common Failure Modes</h3>
              <span class="badge badge-demand">Interview Audit</span>
            </div>
            ${{track.redflags_html}}
          `;
          area.appendChild(sec);
        }}
      }}

      function renderAll() {{
        const track = TRACKS.find((t) => t.id === activeTrackId) || TRACKS[0];
        renderSidebar();
        renderHero(track);
        renderContent(track);
      }}

      document.querySelectorAll("[data-category-filter]").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          activeCategory = btn.dataset.categoryFilter;
          document.querySelectorAll("[data-category-filter]").forEach((b) => b.classList.toggle("active", b === btn));
          const visible = getVisibleTracks();
          if (visible.length && !visible.some((t) => t.id === activeTrackId)) {{
            activeTrackId = visible[0].id;
            try {{ localStorage.setItem(ACTIVE_TRACK_KEY, activeTrackId); }} catch (_) {{}}
          }}
          renderAll();
        }});
      }});

      document.querySelectorAll(".subtab").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          activeTab = btn.dataset.tab;
          document.querySelectorAll(".subtab").forEach((b) => b.classList.toggle("active", b === btn));
          const track = TRACKS.find((t) => t.id === activeTrackId) || TRACKS[0];
          renderContent(track);
        }});
      }});

      const SKILL_OPTIONS = [
        {{ id: "python_pytorch", label: "Python / PyTorch" }},
        {{ id: "rag_evals", label: "RAG / Retrieval / Evals" }},
        {{ id: "agents_mcp", label: "Agents / MCP / Tooling" }},
        {{ id: "vllm_k8s_finops", label: "vLLM / K8s / FinOps" }},
        {{ id: "dpo_rl_evals", label: "DPO / RLHF / Pre-Training" }},
        {{ id: "cuda_triton", label: "CUDA / Triton / C++" }},
        {{ id: "rtl_silicon", label: "RTL / Silicon / HBM" }},
        {{ id: "robotics_sim", label: "ROS 2 / MuJoCo / Robotics" }},
        {{ id: "appsec_redteam", label: "AppSec / Red-Teaming" }},
        {{ id: "clinical_reg", label: "HIPAA / Clinical / Regulatory" }},
        {{ id: "solutions_gtm", label: "Solutions / Customer VPC / GTM" }},
        {{ id: "product_gov", label: "Product / Trust UX / Governance" }},
        {{ id: "exec_strategy", label: "Exec Strategy / P&L / Board" }},
        {{ id: "legal_ip_privacy", label: "AI Legal / IP / Privacy / EU AI Act" }},
        {{ id: "finops_procurement", label: "AI FinOps / Procurement / TPRM" }},
        {{ id: "enablement_ux", label: "Change Mgmt / Enablement / UX Research" }},
        {{ id: "public_defense", label: "FedRAMP / IL5–IL6 / Public Sector" }},
      ];

      const ENV_OPTIONS = [
        {{ id: "enterprise_f1000", label: "Fortune 1000 / Enterprise" }},
        {{ id: "frontier_lab", label: "Frontier AI Lab / Research" }},
        {{ id: "infra_silicon", label: "GPU Cloud / Compilers / Silicon" }},
        {{ id: "healthcare_reg", label: "Healthcare / Regulated" }},
        {{ id: "customer_gtm", label: "Customer-Facing / FDE / GTM" }},
        {{ id: "robotics_physical", label: "Robotics / Physical AI" }},
        {{ id: "csuite_board", label: "C-Suite / Board / PE Value Creation" }},
        {{ id: "legal_finance", label: "Legal / Procurement / FinOps" }},
        {{ id: "public_defense_env", label: "Public Sector / Defense / National Labs" }},
      ];

      const selectedSkills = new Set(["python_pytorch", "rag_evals"]);
      const selectedEnvs = new Set(["enterprise_f1000"]);

      function scoreTrackMatch(track) {{
        const totalSelected = selectedSkills.size + selectedEnvs.size;
        if (totalSelected === 0) {{
          return {{ pct: 50, matchedCount: 0 }};
        }}
        let weightedHits = 0;
        let maxPossible = 0;
        selectedSkills.forEach((s) => {{
          maxPossible += 2;
          if ((track.skills || []).includes(s)) weightedHits += 2;
        }});
        selectedEnvs.forEach((e) => {{
          maxPossible += 1.5;
          if ((track.envs || []).includes(e)) weightedHits += 1.5;
        }});
        const precision = weightedHits / Math.max(1, maxPossible);
        const coverage = weightedHits / Math.max(1, (track.skills || []).length * 2 + (track.envs || []).length * 1.5);
        const pct = Math.min(99, Math.max(12, Math.round((precision * 0.72 + coverage * 0.28) * 100)));
        return {{ pct, matchedCount: weightedHits }};
      }}

      function renderMatcher() {{
        const skillBox = document.getElementById("skillChips");
        const envBox = document.getElementById("envChips");
        const resBox = document.getElementById("matcherResults");
        if (!skillBox || !envBox || !resBox) return;

        skillBox.innerHTML = "";
        SKILL_OPTIONS.forEach((opt) => {{
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "chip" + (selectedSkills.has(opt.id) ? " selected" : "");
          btn.textContent = opt.label;
          btn.addEventListener("click", () => {{
            if (selectedSkills.has(opt.id)) selectedSkills.delete(opt.id);
            else selectedSkills.add(opt.id);
            renderMatcher();
          }});
          skillBox.appendChild(btn);
        }});

        envBox.innerHTML = "";
        ENV_OPTIONS.forEach((opt) => {{
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "chip" + (selectedEnvs.has(opt.id) ? " selected" : "");
          btn.textContent = opt.label;
          btn.addEventListener("click", () => {{
            if (selectedEnvs.has(opt.id)) selectedEnvs.delete(opt.id);
            else selectedEnvs.add(opt.id);
            renderMatcher();
          }});
          envBox.appendChild(btn);
        }});

        const ranked = TRACKS.map((t) => ({{ track: t, ...scoreTrackMatch(t) }}))
          .sort((a, b) => b.pct - a.pct || b.track.salary_k - a.track.salary_k)
          .slice(0, 3);

        resBox.innerHTML = "";
        ranked.forEach((item, idx) => {{
          const t = item.track;
          const card = document.createElement("div");
          card.className = "match-card";
          card.innerHTML = `
            <div>
              <div class="match-top">
                <span class="track-id" style="border-left: 3px solid ${{t.accent}}">#${{idx + 1}} · ${{t.id}}</span>
                <span class="match-score">${{item.pct}}% fit</span>
              </div>
              <div class="match-name">${{t.short_title}}</div>
              <p class="match-note">${{t.fit_note}}</p>
            </div>
            <div class="match-foot">
              <span>${{t.salary_range}}</span>
              <button class="btn btn-primary btn-sm" type="button" data-jump-track="${{t.id}}">Open ${{t.id}} →</button>
            </div>
          `;
          card.querySelector("[data-jump-track]").addEventListener("click", () => {{
            activeTrackId = t.id;
            activeTab = "all";
            if (activeCategory !== "all" && t.category !== activeCategory) {{
              activeCategory = "all";
              document.querySelectorAll("[data-category-filter]").forEach((b) => b.classList.toggle("active", b.dataset.categoryFilter === "all"));
            }}
            document.querySelectorAll(".subtab").forEach((b) => b.classList.toggle("active", b.dataset.tab === "all"));
            try {{ localStorage.setItem(ACTIVE_TRACK_KEY, activeTrackId); }} catch (_) {{}}
            renderAll();
            document.getElementById("heroCard").scrollIntoView({{ behavior: "smooth", block: "start" }});
            showToast(`Jumped to ${{t.id}} · ${{t.short_title}}`);
          }});
          resBox.appendChild(card);
        }});
      }}

      const matcherToggleBtn = document.getElementById("matcherToggleBtn");
      const matcherBody = document.getElementById("matcherBody");
      const matcherResetBtn = document.getElementById("matcherResetBtn");
      if (matcherToggleBtn && matcherBody) {{
        matcherToggleBtn.addEventListener("click", () => {{
          const isCollapsed = matcherBody.classList.toggle("collapsed");
          matcherToggleBtn.textContent = isCollapsed ? "Expand" : "Collapse";
          matcherToggleBtn.setAttribute("aria-expanded", String(!isCollapsed));
        }});
      }}
      if (matcherResetBtn) {{
        matcherResetBtn.addEventListener("click", () => {{
          selectedSkills.clear();
          selectedEnvs.clear();
          renderMatcher();
        }});
      }}

      renderMatcher();
      renderAll();
    }})();
  </script>
</body>
</html>
"""


def main() -> None:
    tracks = [parse_playbook(meta) for meta in TRACK_META]
    html_doc = render_html(tracks)
    OUTPUT_HTML.write_text(html_doc, encoding="utf-8")
    print(f"Wrote {OUTPUT_HTML} ({len(html_doc):,} bytes) with {len(tracks)} tracks.")


if __name__ == "__main__":
    main()
