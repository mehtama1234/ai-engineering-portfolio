# Handoff Guide — AI Engineering Portfolio (`mehtama1234/ai-engineering-portfolio`)

This document lets any new engineering thread clone this repository and resume immediately with full context and zero lost work.

---

## 1. Repositories & Live URLs
- **Primary Repo:** `https://github.com/mehtama1234/ai-engineering-portfolio.git` (branch: `main`)
- **Live GitHub Pages:** `https://mehtama1234.github.io/ai-engineering-portfolio/`
- **Signal Desk v0.4.0 Studio (New):** `https://mehtama1234.github.io/ai-engineering-portfolio/studio/`
- **Upstream Design System:** `https://github.com/mehtama1234/signal-desk-ui` (`@mehtama1234/signal-desk-ui` v0.4.0, pinned to commit `215df7d`)

---

## 2. What Is Already Shipped & Verified on `main`
- **Market Corpus & Intelligence:** 3,341 deduplicated AI postings across 389 companies in `data/canonical/expansion.sqlite` (**do not mutate**), 50-company matched panel (`config/matched-panel.json`), Longitudinal Market Pulse (`pulse.html`), Weekly ATS Ingestor (`src/ai_jobs/ats_ingestor.py`), and Career OS (`career-os.html`).
- **Curriculum, Labs & Packages:** 50 zero-dep Python packages (`packages/*`, all with `--bench` receipts), 10 sequential plain-language chapters (`content/chapters/ch01`–`ch10`), 10 broken-system debugging labs (`labs/`), and Interactive Sandboxed Lab Studio (`lab-studio.html`).
- **9 Flagship Products & 4 Drop-In Integrations:** `products/{gatekeeper,vericite,agentbox,inferlens,trustplane,dataforge,pilotpulse,edgeguard,loopcraft}/`, Browser WASM/Pyodide bundle (`sandbox.html`), 4 PEP 621 `integrations/*` packages + pure-stdlib wheel builder (`scripts/build_release_wheels.py`), and multi-tenant reference SaaS app (`demo_app/support_copilot/`).
- **Control Plane, Simulators & Proof:** 6-Hop Unified Production AI Control Plane (`control_plane/`) + 10-Scenario Chaos Game-Day, P1 Incident War-Room (`war-room.html`), Empirical Multi-Provider Benchmark Runner (`experiments/empirical_bench.py`), Head-to-Head Arena (`arena.html`), Staff Design Studio (`design-studio.html`), Adversarial Red-Team Lab (`redteam.html`), Multi-Agent DAG Debugger (`agent-debugger.html`), GPU Roofline (`roofline.html`), Canary Rollout Lab (`rollout-lab.html`), Post-Training Lab (`posttrain-lab.html`), Hybrid RAG Lab (`rag-lab.html`), Real-Time Voice Lab (`voice-lab.html`), 3D Distributed Training Cluster Lab (`cluster-lab.html`), Long-Horizon Agent Memory Lab (`memory-lab.html`), Enterprise FinOps & Carbon Ledger (`finops-lab.html`), Live Telemetry Command Center (`command-center.html`, **22/22** cryptographic receipts), Staff AI Certification Exam (`certification.html`), OpenAPI 3.1 Explorer (`api-docs.html`, **51** operations), Executive Briefings (`briefings.html`), Global `Cmd+K` Search (`search-index.json`, **148** items across **50** pages), Flagship Home (`index.html`), 3-Minute Guided Tour (`tour.html`), and `PROOF_PASSPORT.json` + `reports/COMPLIANCE_PACK.json`.

---

## 3. Current State of the Signal Desk v0.4.0 Studio Rebase (Just Merged to `main`)
All 4 parallel tracks of the **Signal Desk UI v0.4.0 (`215df7d`) React + TypeScript + Vite Studio** have been built and committed cleanly to `main`:
- **Data Exporter:** `scripts/export_studio_data.py` → emits `site/studio/data/studio-bundle.json` (`413.6 KB`, `schema_version: "studio-bundle.v1"`, 22 receipts, 10 chapters, 10 labs, 50 packages, 9 products, 6-hop Control Plane, 10 Game-Day scenarios, 5 Agent DAGs, 11 simulators, 8 War-Room drills, 12 Certification challenges).
- **React + TypeScript App (`web/`):**
  - Shell & Atlas Home: `web/src/shell/*`, `web/src/views/AtlasHomeView.tsx`
  - `CnUnit` Course Reader + Embedded Live Toys: `web/src/views/CourseReaderView.tsx`, `web/src/components/ChapterToys.tsx`
  - Interactive `./flow` Control Plane & `./charts` Systems Lab Bench: `web/src/views/FlowControlPlaneView.tsx`, `web/src/views/SystemsLabBenchView.tsx`
  - Portfolio Bento, P1 War-Room/Cert & Career/Proof Studio: `web/src/views/PortfolioBentoView.tsx`, `web/src/views/WarRoomCertView.tsx`, `web/src/views/ProofCareerView.tsx`
- **Zero-CDN Compiled Output (`site/studio/`):** Compiled Vite bundle (`index.html`, 8 local `.woff2` fonts, 4 CSS files, 54 JS chunks, 0 external CDN requests).
- **Already Verified Passing:**
  - `python3 scripts/verify_studio.py --static-only` → **PASS** (`bundle=413.6 KB, woff2=8, css=4, js=54`)
  - `pytest -q tests/test_studio_upgrade.py` → **7/7 passed**
  - `python3 scripts/build_site.py` → **PASS** (`197` files hashed into `site/manifest.json`)

---

## 4. Exact Next Steps for the Picking-Up Thread
Run these steps in order to complete final verification and polish of the Signal Desk v0.4.0 Studio:

1. **Clone & inspect:**
   ```bash
   git clone https://github.com/mehtama1234/ai-engineering-portfolio.git
   cd ai-engineering-portfolio
   ```
2. **Run full Playwright verification on the Signal Desk v0.4.0 Studio** (desktop `1280x800` + mobile `390x844`, light & dark themes, across all 6 Studio views: Atlas Home, Course Reader + Live Toys, Flow Control Plane, Systems Lab Bench, Portfolio Bento, War Room/Cert, Career/Proof):
   ```bash
   python3 scripts/verify_studio.py
   ```
   Fix any layout overflow, console error, contrast issue, or broken interaction found in `web/src/` and rebuild (`cd web && npm install && npm run build`) if you touch `web/src/`.
   *(Note: `@mehtama1234/signal-desk-ui` is not listed in `web/package.json`; `web/vite.config.ts` resolves it from `SIGNAL_DESK_UI_PATH`, falling back to the repo-relative `web/vendor/signal-desk-ui` (gitignored). `npm run build` runs `web/scripts/fetch-design-kit.mjs` first, which clones `https://github.com/mehtama1234/signal-desk-ui.git` @ `215df7d` there when it is missing and runs the kit's `scripts/gen.mjs` to create its gitignored generated files. Set `SIGNAL_DESK_UI_PATH` to use your own checkout instead.)*
3. **Run the full `./go` verification gate end-to-end** (all stages including `scripts/verify_site.py` and the full `580+` test `pytest -q` suite):
   ```bash
   ./go
   ```
   Fix any stage-count or search-index assertion if needed so `./go` exits `0` (`ALL GREEN`).
4. **Refresh visual screenshots** (optionally adding a `studio.png` preview to `docs/screenshots/` and `README.md`):
   ```bash
   python3 scripts/visual_snapshots.py
   ```
5. **Commit & push cleanly to `origin/main`** (verify `.agents/`, `dist/`, `web/node_modules/`, and `*.sqlite-shm`/`*.sqlite-wal` are not committed).

---

## 5. Non-Negotiable Guardrails
- **Python 3.10+ stdlib only** for all Python runtime code (zero external Python dependencies in `pyproject.toml`).
- **Zero external CDN requests** anywhere in `site/` or `site/studio/` (all fonts, CSS, and JS bundled locally).
- **Zero banned clichés** in visible text (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`).
- **Do not modify `data/canonical/expansion.sqlite`.**
- **Do not commit** `node_modules/`, `.agents/`, `dist/`, or SQLite `-wal`/`-shm` files.
