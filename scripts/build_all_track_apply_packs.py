"""Deterministically generate 17 Track Application & Resume Blueprints (JF01-JF12 + NE01-NE05)."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "docs" / "career-kit" / "apply-packs"

PORTFOLIO_BASE = "https://mehtama1234.github.io/ai-engineering-portfolio/docs"
GITHUB_OWNER = "https://github.com/mehtama1234"

TRACKS: list[dict[str, object]] = [
    {
        "id": "JF01",
        "title": "Frontier Research & Pre-Training",
        "resume_headline": "AI Research & Pre-Training Systems Engineer | Data Quality, Scaling Laws & Alignment",
        "lead_repos": ["dataforge-align", "triton-kernel-lab"],
        "secondary_repos": ["inferlens-bench"],
        "key_receipts": [
            "`dataforge-align`: Controlled DPO sweep proving uncleaned preference pairs drop holdout accuracy from 100% to 81.25% under stronger optimization, while cleaning holds 100% (+18.75 pts) and cuts holdout loss 6x.",
            "`triton-kernel-lab`: Fused RMSNorm (`2.5x` HBM reduction) and tiled online-softmax FlashAttention (`33.0x` HBM reduction, `max_abs_err < 1e-12`).",
            "Live 23,893-posting empirical census spanning Startups, 100% of the Fortune 1000, and 873 open-market employers.",
        ],
        "keywords": ["PyTorch", "Pre-Training", "Scaling Laws", "DPO / RLHF", "FlashAttention", "Data Curation", "Synthetic Data", "Evals"],
        "boundary": "CI receipts verify deterministic CPU/small-scale alignment sweeps and kernel numerical equivalence, not multi-thousand-GPU frontier pre-training runs.",
    },
    {
        "id": "JF02",
        "title": "Post-Training, RL & Alignment",
        "resume_headline": "Post-Training & RL Alignment Engineer | Preference Data Curation, DPO/GRPO & Eval Harnesses",
        "lead_repos": ["dataforge-align", "trustplane-firewall"],
        "secondary_repos": ["vericite-rag"],
        "key_receipts": [
            "`dataforge-align`: Empirically verified +18.75-point holdout accuracy recovery and 6x lower holdout loss via preference-data curation before DPO.",
            "`trustplane-firewall`: 41/42 adversarial prompt-injection probes blocked with explicit logging of its 1 known bypass case (64/64 tests).",
            "Expanded `JF02` live corpus benchmark (`37` full-JD postings, `10` disclosed salary bands).",
        ],
        "keywords": ["RLHF", "DPO", "GRPO", "Preference Data", "Reward Modeling", "Red-Teaming", "Regression Evals", "PyTorch"],
        "boundary": "Demonstrates controlled post-training data-quality sweeps and deterministic evaluation harnesses rather than large-scale multi-node RLHF cluster runs.",
    },
    {
        "id": "JF03",
        "title": "Applied AI, RAG & Data Science",
        "resume_headline": "Applied AI & Grounded RAG Engineer | Citation Verification, Abstention & Production Evals",
        "lead_repos": ["vericite-rag", "ai-platform-mesh"],
        "secondary_repos": ["dataforge-align"],
        "key_receipts": [
            "`vericite-rag`: Citation-verified retrieval pipeline engineered to abstain and escalate to a human reviewer when evidence is insufficient.",
            "`ai-platform-mesh`: 24/24 pre-release regression gates, 41 ms p95 control-plane latency, and hard per-tenant spend caps (`HTTP 429`).",
            "Live 23,893-role market intelligence pipelines across SQLite, JSON/CSV feeds, and SHA-256 manifests.",
        ],
        "keywords": ["RAG", "Vector Search", "Citation Verification", "Python", "Evaluation Pipelines", "AWS Bedrock / Azure OpenAI", "SQL", "FastAPI"],
        "boundary": "Verified on curated local/CI corpora and deterministic regression suites, not proprietary customer production traffic.",
    },
    {
        "id": "JF04",
        "title": "Agents & Autonomous Coding",
        "resume_headline": "Agentic Systems & Harness Engineer | Tool-Use Control Planes, Guardrails & Regression Gates",
        "lead_repos": ["ai-platform-mesh", "trustplane-firewall"],
        "secondary_repos": ["vericite-rag"],
        "key_receipts": [
            "`ai-platform-mesh`: Production agent control plane with 24/24 pre-release gates, 41 ms p95 latency, 3-role human sign-off, and downloadable SHA-256 Proof Receipts.",
            "`trustplane-firewall`: Runtime prompt-injection and tool-call shield blocking 41/42 adversarial probes (64/64 tests).",
            "Multi-repo autonomous data-collection and verification pipelines with zero-cliché CI checks.",
        ],
        "keywords": ["Agentic Workflows", "MCP", "Tool Use", "LangGraph", "Sandboxed Execution", "Regression Evals", "Human-in-the-Loop", "Python / TypeScript"],
        "boundary": "Verifies deterministic control-plane routing, spend caps, and guardrail tests in CI rather than commercial multi-tenant SaaS ARR.",
    },
    {
        "id": "JF05",
        "title": "Inference, Serving & AI Platform",
        "resume_headline": "AI Platform & Inference Systems Engineer | Roofline Sizing, Tail Latency & Multi-Tenant FinOps",
        "lead_repos": ["ai-platform-mesh", "inferlens-bench"],
        "secondary_repos": ["triton-kernel-lab"],
        "key_receipts": [
            "`ai-platform-mesh`: 41 ms p95 control-plane latency, hard per-tenant budget caps (`HTTP 429`), and 24/24 pre-release gates.",
            "`inferlens-bench`: Roofline, KV-cache memory pressure, and multi-region failover sizing for LLM serving economics.",
            "`triton-kernel-lab`: H100/B200 analytical roofline modeling (`33.0x` FlashAttention HBM traffic reduction).",
        ],
        "keywords": ["vLLM / SGLang / TensorRT", "KV-Cache", "Continuous Batching", "Kubernetes", "FinOps", "p95/p99 Latency", "Roofline Analysis", "Multi-Region Failover"],
        "boundary": "Measures local control-plane latency and analytical serving/roofline models rather than live multi-cluster production GPU traffic.",
    },
    {
        "id": "JF06",
        "title": "GPU Kernels, Compilers & Training Infra",
        "resume_headline": "GPU Kernel & AI Compiler Engineer | Triton Fusion, Tiled FlashAttention & HBM Roofline Modeling",
        "lead_repos": ["triton-kernel-lab", "inferlens-bench"],
        "secondary_repos": ["silicon-roofline-rtl"],
        "key_receipts": [
            "`triton-kernel-lab`: `@triton.jit` fused RMSNorm (`2.5x` HBM reduction) and SRAM-tiled online-softmax FlashAttention (`33.0x` HBM reduction, `max_abs_err < 1e-12` causal & non-causal).",
            "H100 SXM5 (`295.2 FLOPs/Byte` ridge) and B200 SXM (`281.2 FLOPs/Byte` ridge) roofline analysis (`4.76x` / `4.53x` analytical speedup).",
            "`silicon-roofline-rtl`: Bit-exact 4x4 INT8 systolic array simulator verifying `100x` HBM-vs-MAC energy ratio.",
        ],
        "keywords": ["Triton", "CUDA", "Kernel Fusion", "FlashAttention", "MLIR / LLVM", "HBM3e Bandwidth", "Roofline", "Distributed Training"],
        "boundary": "CPU CI verifies bit/numerical equivalence and analytical roofline models; live Nsight Compute warp occupancy requires physical NVIDIA H100/B200 GPUs.",
    },
    {
        "id": "JF07",
        "title": "AI Hardware & Custom Silicon",
        "resume_headline": "AI Hardware & Accelerator Architecture Engineer | SystemVerilog Systolic Arrays & Energy-Per-Op Modeling",
        "lead_repos": ["silicon-roofline-rtl", "triton-kernel-lab"],
        "secondary_repos": ["inferlens-bench"],
        "key_receipts": [
            "`silicon-roofline-rtl`: Synthesizable SystemVerilog INT8 weight-stationary MAC PE (`mac_pe.sv`) and 4x4 systolic array (`systolic_4x4.sv`).",
            "Bit-exact cycle-accurate Python wave-front verifier (`0` bit mismatches across signed `-128..127` edge cases) + 7nm-class energy model proving `11.9x` energy savings from weight-stationary SRAM reuse.",
            "`triton-kernel-lab`: Software-hardware co-design roofline bounds for H100/B200 memory hierarchies.",
        ],
        "keywords": ["SystemVerilog / RTL", "Systolic Array", "INT8 / FP8 Quantization", "HBM / SRAM Hierarchy", "PPA Modeling", "Cycle-Accurate Simulation", "ASIC / Accelerator"],
        "boundary": "Verifies RTL functional wave-front behavior and analytical 7nm energy balance, not foundry PDK synthesis, place-and-route STA closure, or tape-out silicon.",
    },
    {
        "id": "JF08",
        "title": "Robotics & Physical AI",
        "resume_headline": "Robotics & Physical AI Safety Engineer | Control Barrier Functions, Kinematics & Sim-to-Real Verification",
        "lead_repos": ["physai-safety-sim", "inferlens-bench"],
        "secondary_repos": ["ai-platform-mesh"],
        "key_receipts": [
            "`physai-safety-sim`: Deterministic stopping-distance Control Barrier Function (CBF) safety shield achieving `100.0%` (`200/200`) episode constraint satisfaction under bounded actuator noise and 5% per-step policy spikes (vs. `0.95^20 = 35.85%` compounding failure law).",
            "Exports ROS2-compatible trajectory telemetry JSONL (`reports/sample_trajectory.jsonl`) with deterministic CI verification.",
            "`inferlens-bench`: Edge/low-latency inference sizing for closed-loop physical control budgets.",
        ],
        "keywords": ["Control Barrier Functions (CBF)", "Physical AI", "Sim-to-Real", "Kinematics & Control", "ROS2 Telemetry", "Safety Envelopes", "Edge Inference", "Python / C++"],
        "boundary": "Runs deterministic 2D planar kinematics with bounded disturbance noise; not 6-DOF rigid-body contact simulation or ISO 10218 physical hardware certification.",
    },
    {
        "id": "JF09",
        "title": "Security, Safety & Model Risk",
        "resume_headline": "AI Security & Model Risk Engineer | Runtime Prompt-Injection Firewalls, Red-Teaming & Audit Trails",
        "lead_repos": ["trustplane-firewall", "clinical-audit-workbench"],
        "secondary_repos": ["ai-platform-mesh", "vericite-rag"],
        "key_receipts": [
            "`trustplane-firewall`: Runtime prompt-injection shield blocking `41/42` adversarial probes while explicitly logging its 1 known bypass case to prove layered defense (`64/64` tests passing).",
            "`clinical-audit-workbench`: HIPAA Safe Harbor de-identification + 21 CFR Part 11 tamper-evident audit exports.",
            "`ai-platform-mesh`: Zero-leak memory-only BYOK routing and SHA-256 Proof Receipts.",
        ],
        "keywords": ["AI Security", "Prompt Injection", "Red-Teaming", "SR 11-7 / Model Risk", "NIST AI RMF", "OWASP LLM Top 10", "Audit Logging", "Guardrails"],
        "boundary": "Verifies deterministic adversarial probe suites and tamper-evident audit exports in CI, not formal SOC 2 Type II or third-party penetration-test certification.",
    },
    {
        "id": "JF10",
        "title": "Clinical, Bio & Regulated AI",
        "resume_headline": "Clinical & Regulated AI Systems Engineer | HIPAA Safe Harbor, 21 CFR Part 11 & Grounded Clinical RAG",
        "lead_repos": ["clinical-audit-workbench", "vericite-rag"],
        "secondary_repos": ["trustplane-firewall", "dataforge-align"],
        "key_receipts": [
            "`clinical-audit-workbench`: Deterministic HIPAA Safe Harbor de-identification + 21 CFR Part 11 tamper-evident audit trail exports.",
            "`vericite-rag`: Citation-verified retrieval designed to abstain and escalate to a human clinician/reviewer when evidence is incomplete.",
            "Expanded `JF10` live hiring benchmark (`12` full-JD regulated clinical/bio postings, `8` disclosed salary bands).",
        ],
        "keywords": ["HIPAA / PHI", "21 CFR Part 11", "FDA SaMD / GxP", "HL7 / FHIR", "Clinical RAG", "Audit Trails", "Biomedical AI", "Abstention & Escalation"],
        "boundary": "Demonstrates deterministic compliance-ready software patterns and audit exports, not FDA 510(k)/De Novo clearance or live hospital EHR deployment.",
    },
    {
        "id": "JF11",
        "title": "Forward-Deployed & AI Solutions/GTM",
        "resume_headline": "Forward-Deployed AI Architect | 30-Day Enterprise Pilot Delivery, BYOK Security & Executive Proof",
        "lead_repos": ["ai-platform-mesh", "vericite-rag"],
        "secondary_repos": ["trustplane-firewall", "clinical-audit-workbench"],
        "key_receipts": [
            "`ai-platform-mesh`: Single-container Embedded Mode pilot studio with live customer-document ingest, memory-only BYOK routing, 3-role human sign-off, and downloadable SHA-256 Proof Receipts.",
            "Live Fortune 1000 AI census (`1,000/1,000` enterprises audited, `0` opaque sectors) + 6 custom 1-page enterprise target briefs.",
            "16-slide executive keynote HTML & print PDF tailored for InfoSec, Legal, and Finance sign-off.",
        ],
        "keywords": ["Forward-Deployed Engineering", "Solutions Architecture", "Enterprise Pilots", "BYOK / Zero-Leak", "Executive Briefings", "Legacy ERP / CRM Integration", "FinOps", "RAG"],
        "boundary": "Demonstrates single-container pilot architecture and empirical enterprise hiring intelligence rather than closed commercial enterprise ARR.",
    },
    {
        "id": "JF12",
        "title": "AI Product, Design & Governance Ops",
        "resume_headline": "AI Product & Governance Lead | Empirical Market Intelligence, Eval Gates & P&L-Backed Roadmaps",
        "lead_repos": ["ai-platform-mesh", "vericite-rag"],
        "secondary_repos": ["trustplane-firewall"],
        "key_receipts": [
            "16-slide Flagship Master Keynote + 136-slide zero-CDN library + 90-topic interactive taxonomy backed by `23,893` live AI job postings.",
            "`ai-platform-mesh`: 24/24 pre-release quality/cost/safety gates + 3-role human sign-off workflow.",
            "Live Fortune 1000 21-sector opportunity scorecard (`17` High Signal, `4` Emerging, `0` Opaque).",
        ],
        "keywords": ["AI Product Management", "Eval-Driven Development", "AI Governance", "EU AI Act / NIST AI RMF", "FinOps Unit Economics", "Roadmap Strategy", "UX & Human Sign-Off"],
        "boundary": "Presents empirical job-market telemetry and reference governance workflows rather than proprietary enterprise product revenue metrics.",
    },
    {
        "id": "NE01",
        "title": "Chief AI Officer & Executive Strategy",
        "resume_headline": "AI Strategy & Transformation Executive | Consolidating Pilot Sprawl into P&L-Backed Systems",
        "lead_repos": ["ai-platform-mesh", "inferlens-bench"],
        "secondary_repos": ["trustplane-firewall"],
        "key_receipts": [
            "Audited 100% of the Fortune 1000 (`1,203` live AI roles across `264` hiring enterprises, `0` opaque sectors) + `23,893` total market postings.",
            "16-slide executive keynote quantifying the 20/80 Iceberg Rule, payroll hierarchy, FinOps caps, and 4-stakeholder kill switches.",
            "6 standalone public proof systems separating verified CI receipts from unverified vendor claims.",
        ],
        "keywords": ["AI Strategy", "Board & C-Suite Briefings", "FinOps & CapEx/OpEx", "Enterprise Risk", "Build vs. Buy", "Operating Model", "Portfolio Governance"],
        "boundary": "Reflects public market intelligence and open-source architectural blueprints, not confidential corporate P&L statements.",
    },
    {
        "id": "NE02",
        "title": "AI Legal, IP & Privacy Governance (Technical Engineering Track)",
        "resume_headline": "AI Privacy, Provenance & Compliance Systems Engineer | Technical Counterpart to Legal & IP Counsel",
        "lead_repos": ["clinical-audit-workbench", "trustplane-firewall"],
        "secondary_repos": ["vericite-rag", "ai-platform-mesh"],
        "key_receipts": [
            "`clinical-audit-workbench`: Deterministic HIPAA Safe Harbor PII/PHI redaction and 21 CFR Part 11 audit exports.",
            "`vericite-rag`: Citation-linked provenance and mandatory abstention to reduce hallucination liability.",
            "`ai-platform-mesh`: Memory-only zero-leak BYOK routing and SHA-256 cryptographic proof receipts.",
        ],
        "keywords": ["AI Governance Engineering", "Privacy Engineering", "HIPAA / GDPR / CCPA", "EU AI Act", "Audit Trails", "Citation Provenance", "Data Lineage", "NIST AI RMF"],
        "boundary": "IMPORTANT: This packet targets technical AI privacy, provenance, and compliance engineering roles partnering with Legal — NOT licensed attorney / JD bar-admitted counsel roles.",
    },
    {
        "id": "NE03",
        "title": "AI Procurement, FinOps & Capacity Planning",
        "resume_headline": "AI FinOps & Capacity Planning Lead | GPU Roofline Economics, Hard Spend Caps & Vendor Evaluation",
        "lead_repos": ["inferlens-bench", "ai-platform-mesh"],
        "secondary_repos": ["triton-kernel-lab", "silicon-roofline-rtl"],
        "key_receipts": [
            "`inferlens-bench`: Deterministic serving roofline, KV-cache memory sizing, and failover cost modeling.",
            "`ai-platform-mesh`: Hard per-tenant FinOps spend caps enforced at runtime (`HTTP 429`).",
            "`triton-kernel-lab` & `silicon-roofline-rtl`: Quantitative H100/B200 HBM bandwidth and 7nm energy-per-op models.",
        ],
        "keywords": ["AI FinOps", "GPU Capacity Planning", "Token Unit Economics", "Cloud Commitments (AWS/Azure/GCP)", "TCO Modeling", "Vendor Benchmarking", "Spend Caps"],
        "boundary": "Uses published hardware specs and analytical unit-economics models rather than negotiated private enterprise cloud discount schedules.",
    },
    {
        "id": "NE04",
        "title": "AI Workforce Enablement & Training",
        "resume_headline": "AI Enablement & Technical Curriculum Lead | 17-Track Career OS, 51 Drills & 136-Slide Keynote Library",
        "lead_repos": ["ai-engineering-portfolio", "all-market-ai-jobs"],
        "secondary_repos": ["ai-platform-mesh"],
        "key_receipts": [
            "Built the 17-Track Career Command Center (`51` structured drills), 90-topic interactive taxonomy, and 136-slide zero-CDN keynote library.",
            "Built 12 live JD-backed 5-round technical interview packs (`JF01`–`JF12`) grounded in `23,893` real postings.",
            "Plain-English, zero-cliché curriculum translating kernel physics, evals, and governance for both engineers and executives.",
        ],
        "keywords": ["Technical Enablement", "AI Curriculum Design", "Role Taxonomies", "Hands-On Labs", "Adoption Metrics", "Executive Workshops", "Change Management"],
        "boundary": "Demonstrates published open curriculum and interactive self-paced labs rather than enterprise-wide LMS completion telemetry.",
    },
    {
        "id": "NE05",
        "title": "Public Sector, Defense & National Labs AI",
        "resume_headline": "Public Sector & Defense AI Systems Architect | Air-Gapped Zero-CDN Delivery, Audit Trails & Safety Envelopes",
        "lead_repos": ["ai-platform-mesh", "trustplane-firewall"],
        "secondary_repos": ["physai-safety-sim", "clinical-audit-workbench"],
        "key_receipts": [
            "Zero-CDN, single-container, air-gap-friendly architecture across the entire 136-slide library and `ai-platform-mesh` Embedded Mode.",
            "`trustplane-firewall` (`41/42` adversarial probes blocked) + `physai-safety-sim` (`100%` CBF safety envelope) + SHA-256 verifiable proof receipts.",
            "Live Fortune 1000 defense/public-sector hiring intelligence (e.g., Booz Allen Hamilton `66` live AI roles under FedRAMP/CMMC mandates).",
        ],
        "keywords": ["FedRAMP / CMMC", "Air-Gapped Deployment", "Zero-CDN", "Zero-Leak BYOK", "Deterministic Safety", "Tamper-Evident Audit Logs", "NIST AI RMF", "Mission Assurance"],
        "boundary": "Verifies air-gap-ready zero-CDN artifacts and deterministic safety/audit patterns in CI; does not hold an active government ATO or security clearance claim.",
    },
]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    index_rows: list[str] = []

    for t in TRACKS:
        tid = str(t["id"])
        title = str(t["title"])
        fname = f"{tid.lower()}_apply_pack.md"
        lead_links = ", ".join(f"[`{r}`]({GITHUB_OWNER}/{r})" for r in t["lead_repos"])  # type: ignore[arg-type]
        sec_links = ", ".join(f"[`{r}`]({GITHUB_OWNER}/{r})" for r in t["secondary_repos"])  # type: ignore[arg-type]
        receipts_md = "\n".join(f"- {r}" for r in t["key_receipts"])  # type: ignore[arg-type]
        kw_str = " · ".join(f"`{k}`" for k in t["keywords"])  # type: ignore[arg-type]
        lead_first = str(t["lead_repos"][0])  # type: ignore[index]

        interview_note = (
            f"Matched 5-round live JD-backed drill pack: `all-market-ai-jobs/reports/interview-packs/{tid}_senior_interview_pack.md`"
            if tid.startswith("JF")
            else f"Matched executive/non-engineering track playbook: `docs/career-kit/{tid.lower()}_*_playbook.md`"
        )

        body = f"""# {tid} · {title} — Ready-to-Apply Blueprint

## 1. Tailored Resume Headline & Positioning
**{t['resume_headline']}**

- **Lead Proof Repositories:** {lead_links}
- **Supporting Repositories:** {sec_links}
- **Live Portfolio Hub:** {PORTFOLIO_BASE}/index.html
- **16-Slide Master Keynote (HTML / PDF):** {PORTFOLIO_BASE}/keynotes/00_state_of_production_ai_2026_keynote.html

## 2. Verified Quantitative Receipts to Put on Your Resume
{receipts_md}

## 3. Target ATS & Hiring-Manager Keywords
{kw_str}

## 4. 3-Sentence Hiring-Manager Outreach Template
> Hi [Name] — I saw [Company] is hiring for [Role] in **{title} ({tid})**. I built `{lead_first}` with deterministic CI verification and quantitative receipts, alongside a live empirical audit of 23,893 AI job postings across Startups, 100% of the Fortune 1000, and 873 open-market employers. Happy to share a 2-minute walkthrough of the code or the live 16-slide keynote if relevant to your team: `{PORTFOLIO_BASE}/index.html`.

## 5. Interview Preparation Link
- {interview_note}

## 6. What This Does Not Show
- {t['boundary']}
"""
        (OUT_DIR / fname).write_text(body, encoding="utf-8", newline="\n")
        index_rows.append(
            f"| `{tid}` | {title} | {', '.join(f'`{r}`' for r in t['lead_repos'])} | [`{fname}`]({fname}) |"
        )

    readme = """# All-17-Track Ready-to-Apply Blueprints (`JF01`–`JF12` + `NE01`–`NE05`)

*One tailored 1-page resume blueprint, proof-repo ordering, ATS keyword strip, and 3-sentence hiring-manager outreach template for every single track in the 2026–2027 AI Engineering Ecosystem — backed by **9 standalone public proof repos** and **23,893 live verified AI job postings**.*

## Master 17-Track Coverage Matrix

| Track | Role Family | Lead Proof Repos | Ready-to-Apply Pack |
| --- | --- | --- | --- |
""" + "\n".join(index_rows) + """

## What This Does Not Show
- These blueprints organize verified local/CI engineering receipts and public job-market data into role-specific application packets; they do not substitute for legal bar admission (`NE02`), physical hardware/clinical regulatory certification (`JF07`, `JF08`, `JF10`), or active government security clearances (`NE05`).
"""
    (OUT_DIR / "README.md").write_text(readme, encoding="utf-8", newline="\n")

    # Also build zero-CDN interactive Signal Desk Apply Command Center at docs/career-kit/apply.html
    import html as _html
    import json as _json

    cards_data = []
    for t in TRACKS:
        tid = str(t["id"])
        title = str(t["title"])
        lead_repos = list(t["lead_repos"])  # type: ignore[arg-type]
        sec_repos = list(t["secondary_repos"])  # type: ignore[arg-type]
        receipts = list(t["key_receipts"])  # type: ignore[arg-type]
        keywords = list(t["keywords"])  # type: ignore[arg-type]
        lead_first = str(lead_repos[0])
        outreach = (
            f"Hi [Name] — I saw [Company] is hiring for [Role] in {title} ({tid}). "
            f"I built {lead_first} with deterministic CI verification and quantitative receipts, "
            f"alongside a live empirical audit of 23,893 AI job postings across Startups, 100% of the Fortune 1000, "
            f"and 873 open-market employers. Happy to share a 2-minute walkthrough of the code or the live 16-slide keynote "
            f"if relevant to your team: {PORTFOLIO_BASE}/index.html."
        )
        interview_url = (
            f"https://github.com/mehtama1234/all-market-ai-jobs/blob/main/reports/interview-packs/{tid}_senior_interview_pack.md"
            if tid.startswith("JF")
            else f"{PORTFOLIO_BASE}/career-kit/index.html"
        )
        cards_data.append(
            {
                "id": tid,
                "group": "technical" if tid.startswith("JF") else "executive",
                "title": title,
                "headline": str(t["resume_headline"]),
                "lead_repos": lead_repos,
                "secondary_repos": sec_repos,
                "receipts": receipts,
                "keywords": keywords,
                "outreach": outreach,
                "boundary": str(t["boundary"]),
                "pack_href": f"apply-packs/{tid.lower()}_apply_pack.md",
                "interview_url": interview_url,
            }
        )

    apply_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>17-Track Ready-to-Apply Command Center · 9 Proof Repos</title>
<style>
  :root {{
    --paper: #f3ede2;
    --paper-card: #faf6ee;
    --ink: #1f1b18;
    --ink-muted: #5a5149;
    --rule: #d6cbb9;
    --rust: #9a4a22;
    --rust-dark: #783717;
    --rust-tint: #f4e6dc;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font: 15px/1.55 Georgia, "Times New Roman", serif;
  }}
  .wrap {{ max-width: 1120px; margin: 0 auto; padding: 28px 20px 56px; }}
  header {{ border-bottom: 2px solid var(--ink); padding-bottom: 18px; margin-bottom: 22px; }}
  .eyebrow {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--rust);
    margin-bottom: 6px;
  }}
  h1 {{ margin: 0 0 8px; font-size: clamp(26px, 3.6vw, 38px); line-height: 1.15; font-weight: 700; }}
  .lead {{ margin: 0 0 14px; color: var(--ink-muted); max-width: 820px; }}
  .nav-links {{ display: flex; flex-wrap: wrap; gap: 10px; font: 600 13px/1.2 system-ui, sans-serif; }}
  .nav-links a {{
    color: var(--ink);
    text-decoration: none;
    border: 1px solid var(--rule);
    background: var(--paper-card);
    padding: 6px 11px;
  }}
  .nav-links a:hover {{ border-color: var(--rust); color: var(--rust); }}
  .controls {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    margin: 18px 0 22px;
    padding: 12px 14px;
    background: var(--paper-card);
    border: 1px solid var(--rule);
  }}
  .btn {{
    font: 600 13px/1 system-ui, sans-serif;
    padding: 8px 12px;
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--ink);
    cursor: pointer;
  }}
  .btn.active, .btn:hover {{
    background: var(--rust);
    border-color: var(--rust);
    color: #fff;
  }}
  .search {{
    flex: 1 1 240px;
    padding: 8px 11px;
    font: 14px/1.2 system-ui, sans-serif;
    border: 1px solid var(--rule);
    background: #fff;
    color: var(--ink);
  }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(480px, 1fr)); gap: 18px; }}
  @media (max-width: 560px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  .card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--rust);
    padding: 18px 18px 16px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}
  .card-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 10px; }}
  .track-id {{
    font: 700 12px/1 ui-monospace, SFMono-Regular, Menlo, monospace;
    background: var(--rust-tint);
    color: var(--rust-dark);
    padding: 4px 8px;
    border: 1px solid var(--rust);
  }}
  .card h2 {{ margin: 0; font-size: 19px; line-height: 1.25; }}
  .headline {{ font: 600 13.5px/1.4 system-ui, sans-serif; color: var(--ink); margin: 0; }}
  .pills {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .pill {{
    font: 600 11.5px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    padding: 3px 7px;
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--ink);
    text-decoration: none;
  }}
  .pill.repo {{ border-color: var(--rust); color: var(--rust-dark); background: var(--rust-tint); }}
  .receipts {{ margin: 0; padding-left: 18px; font-size: 14px; }}
  .receipts li {{ margin-bottom: 5px; }}
  .outreach {{
    font: 13px/1.45 system-ui, sans-serif;
    background: var(--paper);
    border-left: 3px solid var(--rust);
    padding: 9px 11px;
    margin: 0;
  }}
  .actions {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 2px; }}
  .actions a, .actions button {{
    font: 600 12px/1 system-ui, sans-serif;
    padding: 7px 10px;
    border: 1px solid var(--ink);
    background: var(--paper-card);
    color: var(--ink);
    text-decoration: none;
    cursor: pointer;
  }}
  .actions button.primary {{ background: var(--rust); border-color: var(--rust); color: #fff; }}
  .boundary {{
    font: 12px/1.4 system-ui, sans-serif;
    color: var(--ink-muted);
    border-top: 1px dashed var(--rule);
    padding-top: 8px;
    margin: 0;
  }}
  footer {{
    margin-top: 32px;
    padding-top: 16px;
    border-top: 1px solid var(--rule);
    font: 13px/1.5 system-ui, sans-serif;
    color: var(--ink-muted);
  }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="eyebrow">Signal Desk · 9 CI-Verified Proof Repos · 23,893 Live AI Postings</div>
    <h1>17-Track Ready-to-Apply Command Center</h1>
    <p class="lead">Select any technical (<code>JF01</code>–<code>JF12</code>) or executive/non-engineering (<code>NE01</code>–<code>NE05</code>) track to copy tailored resume receipts, ATS keywords, and a 3-sentence hiring-manager outreach message anchored to your 9 public proof repositories.</p>
    <div class="nav-links">
      <a href="../index.html">Unified Hub</a>
      <a href="index.html">17-Track Career Command Center</a>
      <a href="../keynotes/00_state_of_production_ai_2026_keynote.html">16-Slide Master Keynote</a>
      <a href="../keynotes/taxonomy.html">90-Topic Taxonomy</a>
      <a href="https://mehtama1234.github.io/fortune-1000-ai-jobs/">F1000 Census (1,203)</a>
      <a href="https://mehtama1234.github.io/all-market-ai-jobs/">All-Market Atlas (1,362)</a>
    </div>
  </header>

  <div class="controls">
    <button class="btn active" data-filter="all">All 17 Tracks</button>
    <button class="btn" data-filter="technical">Technical (JF01–JF12)</button>
    <button class="btn" data-filter="executive">Executive / Non-Eng (NE01–NE05)</button>
    <input id="searchBox" class="search" type="search" placeholder="Filter by track, repo (e.g. triton-kernel-lab), or keyword...">
  </div>

  <main id="grid" class="grid"></main>

  <footer>
    <strong>What This Does Not Show:</strong> These blueprints package verified local/CI engineering receipts and public job-market data into role-specific application packets. They do not substitute for legal bar admission (<code>NE02</code>), physical silicon/robotics/clinical regulatory certification (<code>JF07</code>, <code>JF08</code>, <code>JF10</code>), or active government security clearances (<code>NE05</code>).
  </footer>
</div>
<script>
const TRACKS = {_json.dumps(cards_data, ensure_ascii=False)};
const GH = "{_html.escape(GITHUB_OWNER)}";
let activeFilter = "all";

function esc(s) {{
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}}

function copyText(text, btn) {{
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    navigator.clipboard.writeText(text).then(() => {{
      const prev = btn.textContent;
      btn.textContent = "Copied";
      setTimeout(() => {{ btn.textContent = prev; }}, 1400);
    }});
  }}
}}

function render() {{
  const q = (document.getElementById("searchBox").value || "").trim().toLowerCase();
  const grid = document.getElementById("grid");
  const filtered = TRACKS.filter(t => {{
    if (activeFilter !== "all" && t.group !== activeFilter) return false;
    if (!q) return true;
    const hay = [t.id, t.title, t.headline, ...t.lead_repos, ...t.secondary_repos, ...t.keywords].join(" ").toLowerCase();
    return hay.includes(q);
  }});
  grid.innerHTML = filtered.map((t, idx) => {{
    const repoPills = t.lead_repos.map(r => `<a class="pill repo" href="${{GH}}/${{esc(r)}}" target="_blank" rel="noopener">${{esc(r)}}</a>`).join("") +
      t.secondary_repos.map(r => `<a class="pill" href="${{GH}}/${{esc(r)}}" target="_blank" rel="noopener">${{esc(r)}}</a>`).join("");
    const kwPills = t.keywords.map(k => `<span class="pill">${{esc(k)}}</span>`).join("");
    const recList = t.receipts.map(r => `<li>${{esc(r)}}</li>`).join("");
    return `<article class="card">
      <div class="card-head">
        <h2>${{esc(t.title)}}</h2>
        <span class="track-id">${{esc(t.id)}}</span>
      </div>
      <p class="headline">${{esc(t.headline)}}</p>
      <div class="pills">${{repoPills}}</div>
      <ul class="receipts">${{recList}}</ul>
      <div class="pills">${{kwPills}}</div>
      <blockquote class="outreach">${{esc(t.outreach)}}</blockquote>
      <div class="actions">
        <button class="primary" data-copy-outreach="${{idx}}">Copy Outreach</button>
        <button data-copy-resume="${{idx}}">Copy Resume Bullets</button>
        <a href="${{esc(t.pack_href)}}">Markdown Pack</a>
        <a href="${{esc(t.interview_url)}}" target="_blank" rel="noopener">5-Round Drill</a>
      </div>
      <p class="boundary"><strong>What This Does Not Show:</strong> ${{esc(t.boundary)}}</p>
    </article>`;
  }}).join("");

  grid.querySelectorAll("[data-copy-outreach]").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const t = filtered[Number(btn.dataset.copyOutreach)];
      copyText(t.outreach, btn);
    }});
  }});
  grid.querySelectorAll("[data-copy-resume]").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const t = filtered[Number(btn.dataset.copyResume)];
      const bullets = t.headline + "\\n" + t.receipts.map(r => "- " + r).join("\\n");
      copyText(bullets, btn);
    }});
  }});
}}

document.querySelectorAll("[data-filter]").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll("[data-filter]").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    activeFilter = btn.dataset.filter;
    render();
  }});
}});
document.getElementById("searchBox").addEventListener("input", render);
render();
</script>
</body>
</html>
"""
    apply_html_path = REPO_ROOT / "docs" / "career-kit" / "apply.html"
    apply_html_path.write_text(apply_html, encoding="utf-8", newline="\n")
    print(f"[OK] Generated {len(TRACKS)} track apply packs + README.md + {apply_html_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
