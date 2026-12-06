# System Architecture — End-to-End Frontend, Backend & Data Flow

## 1. End-to-End Topology

```
[Public ATS Boards (50-company matched panel)]
        │  weekly-pulse.yml / scripts/run_cycle.py
        ▼
[Canonical SQLite Store: data/canonical/expansion.sqlite]
        ├──► ai_jobs.canonical_store ──► reports/canonical-expansion-index.json
        └──► ai_jobs.market_pulse    ──► reports/market-pulse.json
                                              │
[50 Standalone Packages: packages/<slug>/]    │
        ├──► 9 Flagship Products: products/<name>/ (gatekeeper, vericite, agentbox,
        │    inferlens, trustplane, dataforge, pilotpulse, edgeguard, loopcraft)
        ├──► ai_jobs.suite_cli test-all       │
        └──► scripts/collect_benchmarks.py ───┼──► experiments/results/package_benchmarks.json
                                              │
[10 Incident Labs: labs/grade.py]             │
[Zero-GPU & HTTP Labs: experiments/*.py] ─────┼──► experiments/results/{summary,live_summary}.json
[10 Chapters: content/chapters/ch01..10/] ────┤
                                              ▼
              [scripts/build_site.py + workbench_pages.py + product_pages.py]
                                              │
                                              ▼
                [site/ (local-only assets + products.html + site/manifest.json)]
                            │                                 │
          GitHub Pages (Static Mode)             Docker / workbench_server.py (Live Mode)
          GET /runtime-mode.json                 GET /runtime-mode.json
          -> {"mode": "static_browser"}          -> {"mode": "live_python_backend"}
          Client-side JS demos (0 server cost)   Live Python /api/* routes + static site/
```

---

## 2. Progressive Dual-Mode Frontend ↔ Backend Contract

To avoid 404 console errors on static GitHub Pages while enabling full live Python execution when hosted via Docker or local server, the platform uses a clean `/runtime-mode.json` capability handshake:

1. **Static File (`site/runtime-mode.json`):** Emitted by `scripts/build_site.py` with `{"mode": "static_browser"}`. On GitHub Pages or `SimpleHTTPRequestHandler`, `fetch('runtime-mode.json')` returns HTTP `200` with zero console errors, keeping the 5 Workbench tools and all 9 Flagship Product demos (`site/products.html`) running in fast deterministic client-side mode.
2. **Live Backend Override (`src/ai_jobs/workbench_server.py`):** Intercepts `GET /runtime-mode.json` and returns HTTP `200` with `{"mode": "live_python_backend", "endpoints": [...]}`.
3. **Automatic Frontend Upgrade:** When `site/workbench.html`, `site/products.html`, or `site/interview.html` detects `mode === "live_python_backend"`, it displays a **Live Python Backend** indicator and routes requests to the real Python backend endpoints:
   - `GET  /api/health` — Backend status, taxonomy count, package count (`50`), lab count (`10`), and product count (`9`)
   - `GET  /api/products` — Catalog of all 9 flagship products, their 50 wrapped packages, and realistic scenario metadata
   - `POST /api/products/<name>/run` — Executes the allowlisted product's real `ProductEngine.run_workflow(payload, scenario_id=...)` and returns structured stage-by-stage outputs and KPIs
   - `POST /api/match-jd` — Real `ai_jobs.canonical_store.classify_theme` + manifest matching
   - `POST /api/kv-cache` — Exact KV-cache VRAM & OOM envelope check
   - `POST /api/citation-check` — Sentence-level groundedness verification
   - `POST /api/tailor-resume` — Real `ai_jobs.resume_tailor.tailor_resume` bullet generation
   - `POST /api/run-bench` — Executes any allowlisted package's real `python3 -m <mod>.cli --bench` in a bounded subprocess and returns live JSON receipts
   - `POST /api/grade-lab` — Executes `labs.grade.grade_lab(lab_id, config)` live

---

## 3. Data, Factory & CI Verification Contracts

- **Disjoint Factory Ownership (`factory/manifest.json` + `factory/integrate.py`):** Locks all 60 projects (50 packages + 10 chapters) to strictly non-overlapping `owned_path` directories; workers never touch `site/` or `factory/`.
- **Single-Command Verification Gate (`./go`):** Runs all 10 verification stages sequentially:
  1. Zero-GPU local experiments (`experiments/run_all.py`)
  2. Live OpenAI-compatible HTTP benchmark lab (`experiments/live_benchmark_lab.py --mode local-server`)
  3. 10 Broken-System Debugging Labs (`labs/grade.py --verify-all`)
  4. 50-Package `--bench` collector (`scripts/collect_benchmarks.py`)
  5. 50-Company Longitudinal Market Pulse (`ai_jobs.market_pulse`)
  6. 50-Package unit test suite (`ai_jobs.suite_cli test-all`)
  7. Factory manifest & disjoint path check (`factory/integrate.py --verify-only`)
  8. Site build + SHA-256 manifest (`scripts/build_site.py`, including `site/products.html`)
  9. Static integrity + Playwright desktop/mobile light/dark layout check (`scripts/verify_site.py`)
  10. Root platform & 9 flagship product test suites (`pytest -q tests/ products/`)
- **Automated GitHub Actions:**
  - `.github/workflows/site-ci.yml` — Reusable CI + automatic GitHub Pages deployment on `main`
  - `.github/workflows/weekly-pulse.yml` — Scheduled weekly unpaid 50-company ATS refresh + automated PR
  - `.github/workflows/release-packages.yml` — Tag-triggered (`v*`) wheel build, `twine check`, and GitHub Release upload
