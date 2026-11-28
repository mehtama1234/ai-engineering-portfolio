# AI Jobs · Sense to Silicon

An evidence-backed AI hiring intelligence, learning, and engineering portfolio platform turning **3,341 deduplicated AI job postings across 389 companies** into **50 standalone zero-dependency Python packages**, **10 plain-language lifecycle chapters**, **10 broken-system debugging labs**, and a **live interactive browser workbench**.

- **Live Editorial Site & Interactive Workbench:** `https://mehtama1234.github.io/ai-engineering-portfolio/`
- **Interactive 5-Tool Workbench:** `https://mehtama1234.github.io/ai-engineering-portfolio/workbench.html`
- **System-Design Interview & Debugging Trainer:** `https://mehtama1234.github.io/ai-engineering-portfolio/interview.html`
- **50-Company Longitudinal AI Hiring Pulse:** `https://mehtama1234.github.io/ai-engineering-portfolio/pulse.html`

---

## 30-Second Quickstart

```bash
# 1. Run the full 8-stage verification gate (experiments, HTTP lab, 10 debugging labs,
#    50-company Market Pulse, all 50 package test suites, site build, Playwright checks)
./go

# 2. List or run any of the 50 standalone Python portfolio packages
PYTHONPATH=src python3 -m ai_jobs.suite_cli list
PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all

# 3. Tailor evidence-backed resume bullets to any LinkedIn job description
PYTHONPATH=src python3 -m ai_jobs.resume_tailor \
  --title "Staff AI Inference Engineer" \
  --jd "Optimize 70B GPU serving, KV cache, FP8 quantization, and p95 latency SLOs."

# 4. Launch the combined static site + API workbench locally or via Docker
PYTHONPATH=src python3 -m ai_jobs.workbench_server --port 8080
# or: docker compose up --build
```

---

## Two-Stream Platform Architecture

| Track | Editorial Chapter (`site/`) | 5 Standalone Zero-Dependency Packages (`packages/`) | Debugging Lab (`labs/`) |
|---|---|---|---|
| **01 · Eval & Observability** | `chapter-01.html` | `eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness` | `lab01` |
| **02 · Data & Retrieval** | `chapter-02.html` | `hybrid-rag-eval`, `chunk-provenance`, `citation-verifier`, `context-budgeter`, `lineage-guard` | `lab02` |
| **03 · Agents & Dev Tools** | `chapter-03.html` | `agent-policy-box`, `tool-contract-lint`, `idempotent-runner`, `mcp-perm-proxy`, `trajectory-scorer` | `lab03` |
| **04 · Inference & Serving** | `chapter-04.html` | `kv-cache-planner`, `batch-slo-sim`, `quant-tradeoff-lab`, `routing-fallback-sim`, `serving-cost-model` | `lab04` |
| **05 · Post-Training** | `chapter-05.html` | `pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger` | `lab05` |
| **06 · Security & Governance** | `chapter-06.html` | `prompt-inject-shield`, `pii-redaction-gate`, `model-card-auditor`, `policy-as-tests`, `incident-runbook-gen` | `lab06` |
| **07 · Product & Deployment** | `chapter-07.html` | `workflow-roi-calc`, `adoption-rework-sim`, `ai-prd-scorer`, `rollout-gatekeeper`, `tco-build-vs-buy` | `lab07` |
| **08 · Clinical & Regulated** | `chapter-08.html` | `clinical-hitl-gate`, `consent-lineage-kit`, `safety-case-builder`, `regulated-audit-pack`, `triage-abstention-lab` | `lab08` |
| **09 · Robotics & Hardware** | `chapter-09.html` | `sim2real-envelope`, `sensor-fault-abort`, `accel-roofline-calc`, `edge-thermal-budget`, `fleet-telemetry-pack` | `lab09` |
| **10 · Frontiers & Career** | `chapter-10.html` | `bio-assay-loop`, `voice-turn-latency`, `grid-forecast-dispatch`, `ats-skill-mapper`, `portfolio-proof-cli` | `lab10` |

---

## Core Pipelines & Verification

- **Canonical Deduplicated Store:** `data/canonical/expansion.sqlite` + `reports/canonical-expansion-index.json` (11,741 raw captures → 3,341 unique postings, 71.54% duplicates collapsed, 15 controlled themes).
- **Parameterized ATS Cycle Runner:** `python3 scripts/run_cycle.py --config config/matched-panel.json --dry-run` (automated weekly via `.github/workflows/weekly-pulse.yml`).
- **Live HTTP OpenAI-Compatible Lab:** `python3 experiments/live_benchmark_lab.py --mode local-server` (or `--mode live-api` with `OPENAI_BASE_URL` / `OPENAI_API_KEY`).
- **CI & Automated Releases:** `.github/workflows/site-ci.yml` (reusable GitHub Pages CI), `.github/workflows/weekly-pulse.yml`, and `.github/workflows/release-packages.yml` (wheel builds on `v*` tags).

## Evidence & Scope Boundaries

- Public ATS captures reflect advertised role requirements across accessible boards, not an exhaustive census of the labor market or employer hiring volume.
- Local loopback HTTP benchmark runs are explicitly labeled `local_http_reference_server` and separated from external model evaluations (`live_external_model`).
