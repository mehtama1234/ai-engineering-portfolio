# AI Engineering Portfolio — 13-Repository Ecosystem Handoff

**Baseline Date:** `2027-01-02`  
**Owner:** `mehtama1234`  
**Scope:** Complete operational, architectural, and verification handoff across all 13 public repositories (4 Intelligence Hubs + 9 Standalone Proof Repositories) and all 44 live GitHub Pages URLs.

---

## 1. Verified 2027-01-02 Live Census Baseline

The ecosystem combines three independent live hiring censuses into a **23,893-posting** empirical baseline:

| Census Stream | Repository | Live Postings | Full JDs | Disclosed Salaries | Live Hub |
|---|---|---:|---:|---:|---|
| **Startup ATS Universe** | `ai-market-intelligence-atlas` | **21,328** | ATS board metadata (670 startups / 389 boards; 3,341 canonical baseline) | Board-level coverage | <https://mehtama1234.github.io/ai-market-intelligence-atlas/> |
| **Fortune 1000 Enterprise Audit** | `fortune-1000-ai-jobs` | **1,203** | **1,043** (86.70%) | **307** disclosed salaries | <https://mehtama1234.github.io/fortune-1000-ai-jobs/> |
| **All-Market Open Census** | `all-market-ai-jobs` | **1,362** | **1,355** (99.49%) | **365** USD salaries | <https://mehtama1234.github.io/all-market-ai-jobs/> |
| **Combined Live Baseline** | **3 Market Census Hubs** | **23,893** | **2,398** full JDs (F1000 + All-Market) | **672** disclosed USD/enterprise salaries | <https://mehtama1234.github.io/ai-engineering-portfolio/docs/ecosystem-status.html> |

---

## 2. Verified QA & Integrity Receipts

Every static page, receipt, and canonical database artifact is checked by deterministic CI and browser gates:

- **Live GitHub Pages Health:** **44 / 44** live ecosystem URLs verified **HTTP 200** via `scripts/audit_live_ecosystem.py --live`.
- **Playwright Chromium Browser QA:** **68 / 68** headless Chromium renders **PASS** across Desktop (`1280x800`) and Mobile (`390x844`) viewports with:
  - **0** horizontal overflows (`scrollWidth <= innerWidth`)
  - **0** console errors
  - **0** uncaught page errors
  - **0** external network requests (strictly zero-CDN, air-gap friendly)
- **Immutable Canonical Database (`data/canonical/expansion.sqlite`):**
  - Verified SHA-256: `8a7f48965217673224aeae78ccdd8fce76746f4a915d877748116c3655bc095b`
- **Local Docs Suite Invariants:** All `docs/**/*.html` pages enforce LF-only line endings, zero external CDNs, zero banned cliches, and explicit boundary disclosures.

---

## 3. Complete 13-Repository Ecosystem Map

### Part A — 4 Intelligence Hubs (35 Live GitHub Pages URLs)

1. **`ai-engineering-portfolio` (17 live URLs)** — Unified portfolio hub, Drawing Set editorial site (`site/`), 136-slide zero-CDN keynote library, 90-topic interactive taxonomy, 17-track Career Command Center (`JF01–JF12` technical + `NE01–NE05` executive/public-sector), ready-to-apply packs, 1-page resume builder, application pipeline tracker, 90-second pitch coach, 30/60/90-day case-study studio, unified ecosystem search, and live status receipt.
   - Repo: <https://github.com/mehtama1234/ai-engineering-portfolio>
   - Editorial Site: <https://mehtama1234.github.io/ai-engineering-portfolio/>
   - Unified Docs Hub: <https://mehtama1234.github.io/ai-engineering-portfolio/docs/index.html>
   - Live Ecosystem Status: <https://mehtama1234.github.io/ai-engineering-portfolio/docs/ecosystem-status.html>
   - 9-Repo Proofs Showcase: <https://mehtama1234.github.io/ai-engineering-portfolio/docs/proofs.html>

2. **`fortune-1000-ai-jobs` (7 live URLs)** — Live audit of all 1,000 Fortune 1000 enterprises across 21 sectors (`1,203` postings, `1,043` full JDs, `307` disclosed salaries), including 20 flagship target briefs, 21-sector matrix, 1,000-company lookup, hiring trends, open data feeds, and live role explorer.
   - Repo: <https://github.com/mehtama1234/fortune-1000-ai-jobs>
   - Live Hub: <https://mehtama1234.github.io/fortune-1000-ai-jobs/>

3. **`all-market-ai-jobs` (10 live URLs)** — Open-market AI hiring census (`1,362` postings, `1,355` full JDs, `365` USD salaries), including 12 live JD-backed interview packs, compensation benchmark, skills matrix, role matcher, hiring trends, open data feeds, cross-census comparison, offer negotiation workbench, and employers directory.
   - Repo: <https://github.com/mehtama1234/all-market-ai-jobs>
   - Live Hub: <https://mehtama1234.github.io/all-market-ai-jobs/>

4. **`ai-market-intelligence-atlas` (1 live URL)** — Startup ATS universe covering 20 AI domains across Waves 1–5 (`21,328` live ATS postings across 670 startups and 389 boards, plus 140 dossiers, 180 patents, and 120 papers).
   - Repo: <https://github.com/mehtama1234/ai-market-intelligence-atlas>
   - Live Hub: <https://mehtama1234.github.io/ai-market-intelligence-atlas/>

---

### Part B — 9 Standalone Proof Repositories with Live Interactive GitHub Pages Demos (9 Live URLs)

| # | Repository | Domain Focus | Tracks | Verified CI Receipt | Live Interactive Demo |
|---|---|---|---|---|---|
| **01** | `ai-platform-mesh` | Multi-Tenant Control Plane & Agentic Runtime | `JF04, JF05, JF11, NE01, NE05` | 24/24 pre-release gates passing; 41 ms p95 routing; hard HTTP 429 spend caps; SHA-256 proof receipts | <https://mehtama1234.github.io/ai-platform-mesh/> |
| **02** | `trustplane-firewall` | Runtime Prompt-Injection & Policy Shield | `JF09, JF02, NE02, NE05` | 41/42 adversarial probes blocked; 1 explicit logged bypass; 64/64 deterministic tests passing | <https://mehtama1234.github.io/trustplane-firewall/> |
| **03** | `inferlens-bench` | Inference Roofline, KV-Cache & Failover Economics | `JF05, JF06, JF07, NE03` | Deterministic prefill/decode roofline; analytical KV-cache sizing; multi-region failover cost per 1M tokens | <https://mehtama1234.github.io/inferlens-bench/> |
| **04** | `vericite-rag` | Citation-Verified Retrieval & Abstention | `JF03, JF10, JF11, NE02` | Strict claim-to-source span verification; deterministic abstention and human escalation queue | <https://mehtama1234.github.io/vericite-rag/> |
| **05** | `clinical-audit-workbench` | HIPAA Safe Harbor & 21 CFR Part 11 | `JF10, JF09, NE02` | HIPAA Safe Harbor identifier redaction; 21 CFR Part 11 hash-chained tamper-evident audit exports | <https://mehtama1234.github.io/clinical-audit-workbench/> |
| **06** | `dataforge-align` | Preference Data Curation & Controlled DPO Sweep | `JF01, JF02, JF03` | Controlled DPO ablation: 81.25% uncleaned to 100.0% cleaned holdout accuracy (+18.75 pts); 6x loss reduction | <https://mehtama1234.github.io/dataforge-align/> |
| **07** | `triton-kernel-lab` | Fused GPU Kernels & H100/B200 Roofline | `JF06, JF01, JF05` | `@triton.jit` fused RMSNorm (2.5x HBM reduction); SRAM-tiled FlashAttention (33.0x HBM, max abs err < 1e-12) | <https://mehtama1234.github.io/triton-kernel-lab/> |
| **08** | `silicon-roofline-rtl` | Synthesizable SystemVerilog Systolic Array & 7nm Energy | `JF07, JF06, NE03` | Synthesizable 4x4 INT8 systolic array (`mac_pe.sv`, `systolic_4x4.sv`); 0 bit mismatches; 11.9x 7nm WS energy savings | <https://mehtama1234.github.io/silicon-roofline-rtl/> |
| **09** | `physai-safety-sim` | Control Barrier Function Shield & ROS2 Telemetry | `JF08, NE05` | Stopping-distance CBF shield: 100.0% (200/200) episode safety vs 35.85% compounding baseline; ROS2 JSONL telemetry | <https://mehtama1234.github.io/physai-safety-sim/> |

---

## 4. Exact Copy-Paste CLI Operations

### A. Weekly Census Refresh & Portfolio Site Rebuild

```bash
# 1. Inside ai-engineering-portfolio: run a parameterized ATS refresh cycle
python3 scripts/run_cycle.py

# 2. Rebuild the Drawing Set static site (site/) and verify static integrity
python3 scripts/build_site.py
python3 -c "import sys; sys.path.insert(0, 'scripts'); from verify_site import check_static_integrity; errs = check_static_integrity(); assert not errs, errs; print('STATIC OK')"

# 3. Verify canonical expansion.sqlite has never been mutated
sha256sum data/canonical/expansion.sqlite
# Expected: 8a7f48965217673224aeae78ccdd8fce76746f4a915d877748116c3655bc095b
```

### B. LinkedIn Gap-Fill Enrichment (ScrapeCreators API)

Run from the respective market-census repository with `SCRAPECREATORS_API_KEY` exported in your environment (never commit keys to git):

```bash
# Fortune 1000 LinkedIn gap-fill & full-JD enrichment (inside fortune-1000-ai-jobs)
python3 scripts/enrich_linkedin_gapfill.py --api-key "$SCRAPECREATORS_API_KEY"
python3 scripts/build_site.py

# All-Market LinkedIn search & full-JD enrichment (inside all-market-ai-jobs)
python3 scripts/collect_linkedin_jobs.py --api-key "$SCRAPECREATORS_API_KEY"
python3 scripts/build_site.py
```

### C. Browser QA & Local Invariants Verification

```bash
# Inside ai-engineering-portfolio:
# 1. Run headless Playwright Chromium QA across Desktop (1280x800) & Mobile (390x844)
python3 scripts/verify_new_docs_browser.py

# 2. Verify docs/manifest.json SHA-256 receipts, zero-CDN, zero-cliches, and expansion.sqlite
python3 scripts/verify_docs_suite.py --check

# 3. Run Career Kit and Signal Desk invariant test suites
pytest -q tests/test_career_kit.py tests/test_new_docs_invariants.py
```

### D. Live 44-URL Ecosystem Auditing

```bash
# Offline CI mode: verifies 44-URL registry, local docs/**/*.html invariants, and expansion.sqlite SHA-256
python3 scripts/audit_live_ecosystem.py --local-only

# Live network mode: additionally checks HTTP 200 across all 44 live GitHub Pages URLs
python3 scripts/audit_live_ecosystem.py --live --timeout 15 --json-out docs/live_ecosystem_audit.json
```

---

## 5. What This Does Not Show

- **No private employer internals or unverified hiring claims:** Census numbers (`23,893` postings) reflect public ATS boards and public LinkedIn snapshots captured on or before `2027-01-02`; they do not reflect closed internal requisitions, unposted executive searches, or total private headcount.
- **No production PHI, customer secrets, or government ATO:** `clinical-audit-workbench`, `trustplane-firewall`, and `ai-platform-mesh` run against synthetic fixtures and deterministic CI harnesses; they do not contain real patient data, live enterprise credentials, or an active FedRAMP/CMMC Authority to Operate.
- **No physical silicon tapeout or hardware-in-the-loop robot deployment:** `triton-kernel-lab`, `silicon-roofline-rtl`, and `physai-safety-sim` verify analytical rooflines, bit-exact SystemVerilog simulation, and deterministic Control Barrier Function physics in CI; they do not claim fabricated ASIC tapeout or certified physical robot commissioning.
- **No live real-time streaming SLA on GitHub Pages:** All 44 GitHub Pages endpoints are static zero-CDN HTML/JSON/PDF builds refreshed via CLI and CI pipelines rather than a continuously polling SaaS backend.
