# Project: AI Engineering Portfolio — 9 Flagship Deployable Products & Showcase Hub

## Architecture
- **Repository**: `/home/antigravity/mehtama1234/ai-engineering-portfolio` (Python 3.10+ stdlib only, zero external runtime dependencies, zero external CDN assets in `site/`).
- **Underlying Layer (`packages/<slug>/`)**: 50 verified zero-dependency packages (`packages/<slug>/src/<module>/{__init__,core,extensions,cli}.py`, where `<module> = slug.replace('-', '_')`). Full verified API catalog lives in `.agents/teamwork/explorer_survey_2/handoff.md` and `.agents/teamwork/explorer_survey_2/catalog_body.md`.
- **Product Layer (`products/<name>/`)**: 9 standalone, deployable flagship products, each composing 5–10 real packages from `packages/` via a deterministic stdlib path bootstrap (`_bootstrap.py`), unified domain workflows (`engine.py`), realistic zero-PII deterministic sample datasets (`data/`), CLI entrypoint (`cli.py`: `--demo`, `--bench`, `--serve`, `--export-report`), stdlib `ThreadingHTTPServer` JSON API + single-page interactive light/dark UI (`server.py`, using `site/kit/tokens.css`-compatible CSS variables, zero external CDN), comprehensive `README.md`, and unit + integration tests (`tests/test_<name>.py`).
- **Unified Showcase Hub (`site/products.html`)**: Generated deterministically by `scripts/build_site.py` (via `scripts/product_pages.py`) using `page_shell("Products", "products", ...)` before `site/manifest.json` SHA-256 hashing. Uses local vendored `site/kit/*` assets, automatic light/dark theming via `site/kit/tokens.css`, dual-mode `/runtime-mode.json` handshake (instant client-side interactive demos for all 9 products on static GitHub Pages + progressive live upgrade to `POST /api/products/<name>/run` when served by `src/ai_jobs/workbench_server.py`).
- **Verification Pipeline**:
  - `pyproject.toml` adds `testpaths = ["tests", "products"]` so bare `pytest` cleanly executes root + all 9 product test suites.
  - `./go` adds Stage 10/10 (`pytest -q tests/ products/`) alongside the 9 existing stages.
  - `scripts/verify_site.py` updates its Playwright page list (previously sliced to `[:10]`) so `products.html`, `index.html`, `workbench.html`, `packages.html`, `pulse.html`, `interview.html`, `architecture.html`, `showcase.html`, `themes.html`, `ledger.html`, and representative chapters are all verified at desktop (`1280×800`) and mobile (`390×844`) in both `light` and `dark` themes with zero overflow, zero console/page errors, zero external requests, and zero banned clichés.

## Feature Inventory
Every Survey & `ORIGINAL_REQUEST.md` feature is assigned a milestone (none unassigned).

| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| 1 | `products/gatekeeper` | CI/CD LLM Eval & Trace Diff Studio wrapping `eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness` with engine, datasets, CLI, HTTP API + interactive UI, README, tests | M1 | ORIGINAL_REQUEST |
| 2 | `products/vericite` | Multi-Tenant Grounded Knowledge Engine wrapping `hybrid-rag-eval`, `chunk-provenance`, `citation-verifier`, `context-budgeter`, `lineage-guard` with engine, datasets, CLI, HTTP API + interactive UI, README, tests | M1 | ORIGINAL_REQUEST |
| 3 | `products/agentbox` | Bounded Agent Runtime & MCP Firewall wrapping `agent-policy-box`, `tool-contract-lint`, `idempotent-runner`, `mcp-perm-proxy`, `trajectory-scorer` with engine, datasets, CLI, HTTP API + interactive UI, README, tests | M1 | ORIGINAL_REQUEST |
| 4 | `products/inferlens` | Serving Capacity, KV-Cache & Cost Control Plane wrapping `kv-cache-planner`, `batch-slo-sim`, `quant-tradeoff-lab`, `routing-fallback-sim`, `serving-cost-model` with engine, datasets, CLI, HTTP API + interactive UI, README, tests | M2 | ORIGINAL_REQUEST |
| 5 | `products/trustplane` | Policy-as-Code AI Firewall & Regulated Audit Vault wrapping all 10 packages (`prompt-inject-shield`, `pii-redaction-gate`, `model-card-auditor`, `policy-as-tests`, `incident-runbook-gen`, `clinical-hitl-gate`, `consent-lineage-kit`, `safety-case-builder`, `regulated-audit-pack`, `triage-abstention-lab`) with engine, datasets, CLI, HTTP API + interactive UI, README, tests | M2 | ORIGINAL_REQUEST |
| 6 | `products/dataforge` | Post-Training Data Hygiene & Ablation Workbench wrapping `pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger` with engine, datasets, CLI, HTTP API + interactive UI, README, tests | M2 | ORIGINAL_REQUEST |
| 7 | `products/pilotpulse` | AI Workflow ROI & Canary Rollout Studio wrapping `workflow-roi-calc`, `adoption-rework-sim`, `ai-prd-scorer`, `rollout-gatekeeper`, `tco-build-vs-buy` with engine, datasets, CLI, HTTP API + interactive UI, README, tests | M3 | ORIGINAL_REQUEST |
| 8 | `products/edgeguard` | Sim-to-Real, Roofline & Thermal Safety Suite wrapping `sim2real-envelope`, `sensor-fault-abort`, `accel-roofline-calc`, `edge-thermal-budget`, `fleet-telemetry-pack` with engine, datasets, CLI, HTTP API + interactive UI, README, tests | M3 | ORIGINAL_REQUEST |
| 9 | `products/loopcraft` | Real-Time Voice, Science, Energy & Career Proof Suite wrapping `voice-turn-latency`, `bio-assay-loop`, `grid-forecast-dispatch`, `ats-skill-mapper`, `portfolio-proof-cli` with engine, datasets, CLI, HTTP API + interactive UI, README, tests | M3 | ORIGINAL_REQUEST |
| 10 | Unified Showcase Hub (`site/products.html`) | Generated via `scripts/product_pages.py` + `scripts/build_site.py`, added to global nav (`Products`), automatic `site/kit/tokens.css` light/dark theming, zero CDN, zero banned clichés, interactive dual-mode demos for all 9 products | M4 | ORIGINAL_REQUEST + Survey 3 |
| 11 | Dual-Mode Server Integration (`src/ai_jobs/workbench_server.py`) | Expose `GET /api/products` and `POST /api/products/<name>/run` backed by real product engines; advertise in `/runtime-mode.json` and `/api/health` | M4 | Survey 3 |
| 12 | Playwright & Verification Pipeline Upgrade | Fix `scripts/verify_site.py:98` `[:10]` slice to explicitly verify `products.html` & key hub pages across `1280×800` & `390×844` in `light` & `dark`; add `testpaths = ["tests", "products"]` to `pyproject.toml`; add Stage 10/10 to `./go`; update `Dockerfile`, `README.md`, `VISION.md`, `ARCHITECTURE.md` | M4 | Survey 1 + Survey 3 |
| 13 | Opaque-Box E2E Test Suite (Tiers 1–4) | Requirement-driven E2E test suite in `tests/e2e_products/` covering all 9 products, `site/products.html`, dual-mode APIs, zero-dep/zero-CDN/cliché/Playwright guardrails; publishes `TEST_INFRA.md` & `TEST_READY.md` | E2E Track | Project Pattern |
| 14 | Final E2E Pass, Tier 5 Adversarial Hardening, Full `./go` & `pytest`, Clean Git Commit & Push | Pass 100% of Tiers 1–4 E2E tests, run Tier 5 adversarial hardening + whole-project Forensic Audit, verify `./go` (10/10 GREEN) and `pytest`, commit cleanly (excluding `.agents/`, `PROJECT.md`, `TEST_INFRA.md`, `TEST_READY.md`) and push to `origin/main` | M5 | ORIGINAL_REQUEST + Project Pattern |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | Core Eval, RAG & Agent Products | `products/gatekeeper`, `products/vericite`, `products/agentbox` | none | DONE (24/24 pytest, Auditor CLEAN, 2x Rev + 2x Chal APPROVE) |
| M2 | Serving, Trust & Post-Training Products | `products/inferlens`, `products/trustplane`, `products/dataforge` | none | DONE (46/46 pytest, Auditor CLEAN, 2x Rev + 2x Chal APPROVE) |
| M3 | ROI, Edge & Domain Loop Products | `products/pilotpulse`, `products/edgeguard`, `products/loopcraft` | none | DONE (27/27 pytest, Auditor CLEAN, 2x Rev + 2x Chal APPROVE) |
| E2E | E2E Testing Track | `tests/e2e_products/**`, `TEST_INFRA.md`, `TEST_READY.md` | none | DONE (86 tests, Auditor CLEAN, 2x APPROVE) |
| M4 | Unified Showcase Hub, Server & Pipeline Integration | `scripts/product_pages.py`, `scripts/build_site.py`, `scripts/verify_site.py`, `src/ai_jobs/workbench_server.py`, `site/**`, `pyproject.toml`, `go`, `Dockerfile`, `README.md`, `VISION.md`, `ARCHITECTURE.md`, `tests/test_products_hub.py` | M1, M2, M3 | DONE (95 files hashed, 48 Playwright combos 0 overflow, Auditor CLEAN, 5/5 PASS) |
| M5 | Final Milestone (E2E Tiers 1–4 + Tier 5 Hardening + `./go` & `pytest` + Git Commit & Push) | Full verification, adversarial hardening, clean commit & push | M4, E2E | DONE (`0ae8952`, `./go` 10/10 GREEN, `pytest -q` 209/209, Whole-Project Auditor CLEAN, 5/5 PASS) |

## Interface Contracts

### 1. Canonical `products/<name>/` Layout
Every one of the 9 flagship products MUST follow this exact layout:
```text
products/<name>/
├── README.md                    # Architecture diagram/table, wrapped packages, quickstart CLI/API/UI commands, sample payloads
├── pyproject.toml               # setuptools>=68, requires-python=">=3.10", dependencies=[], [project.scripts] <name> = "<name>.cli:main"
├── data/
│   └── sample_scenarios.json    # Realistic, deterministic, zero-PII sample datasets for all workflows
├── src/<name>/
│   ├── __init__.py              # Re-exports ProductEngine, run_demo, run_benchmark, create_server, WRAPPED_PACKAGES
│   ├── _bootstrap.py            # Adds REPO_ROOT/packages/<slug>/src to sys.path idempotently (stdlib only)
│   ├── engine.py                # Composes ALL 5 (or 10 for trustplane) wrapped packages via real imports & real calls (NO mocks/facades!)
│   ├── server.py                # Stdlib ThreadingHTTPServer serving interactive single-page HTML UI (GET /) + JSON APIs
│   └── cli.py                   # argparse CLI: --demo, --bench, --serve [--host 127.0.0.1 --port 8080], --scenario <id>, --export-report <path>
└── tests/
    └── test_<name>.py           # Unit + integration tests: every wrapped package exercised, CLI --demo/--bench, live HTTP server GET / + /api/health + /api/scenarios + POST /api/run
```

### 2. Product Engine & HTTP Server Contract (`products/<name>/src/<name>/`)
- **`WRAPPED_PACKAGES: tuple[str, ...]`**: Exact tuple of package slugs wrapped by this product (5 for 8 products; 10 for `trustplane`).
- **`ProductEngine` (or `<Name>Engine`)** exposing:
  - `list_scenarios() -> list[dict[str, Any]]`: Returns realistic sample scenarios loaded from `data/sample_scenarios.json`.
  - `run_workflow(payload: dict[str, Any] | None = None, *, scenario_id: str | None = None) -> dict[str, Any]`: Executes a genuine multi-stage pipeline invoking **every** wrapped package's real functions/classes and returns a JSON-serializable dict containing:
    - `"product": "<name>"`
    - `"status": "ok"` (or `"pass"`/`"warn"`/`"block"` in a `"decision"` field)
    - `"wrapped_packages": list[str]` (all 5 or 10 slugs)
    - `"stages": dict[str, Any]` (per-package real computation outputs)
    - `"summary": dict[str, Any]` (key quantitative KPIs & decision)
  - `run_demo(scenario_id: str | None = None) -> dict[str, Any]`: Runs the default or specified scenario.
  - `run_benchmark() -> dict[str, Any]`: Runs deterministic timing + package benchmarks and returns JSON-serializable metrics (`product`, `elapsed_ms`, `packages_benchmarked`, `results`).
- **HTTP Server (`server.py`)**:
  - `create_server(host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer`
  - Endpoints:
    - `GET /` → `200 text/html; charset=utf-8` — Interactive single-page UI using `site/kit/tokens.css`-compatible CSS variables (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`) with automatic `@media (prefers-color-scheme: dark)` + `[data-theme="dark"]` toggle, zero external CDN `<link>`/`<script>`/`<img>`, zero banned clichés, responsive layout (`1280×800` & `390×844`, zero horizontal overflow). Allows selecting scenarios, editing parameters/JSON, clicking Run (`POST /api/run`), and inspecting structured stage-by-stage results.
    - `GET /api/health` → `200 application/json` (`{"status": "ok", "product": "<name>", "wrapped_packages": [...], "package_count": N}`)
    - `GET /api/scenarios` → `200 application/json` (`{"product": "<name>", "scenarios": [...]}`)
    - `POST /api/run` → `200 application/json` (runs `engine.run_workflow(payload)` and returns result; returns `400` on invalid JSON/input with graceful error JSON, never crashing).
    - `GET /api/bench` → `200 application/json` (runs `engine.run_benchmark()`).
- **CLI (`cli.py`)**:
  - `python3 -m <name>.cli --demo` → prints valid JSON to stdout, exit code 0.
  - `python3 -m <name>.cli --bench` → prints valid JSON to stdout, exit code 0.
  - `python3 -m <name>.cli --serve --host 127.0.0.1 --port 8080` → starts `ThreadingHTTPServer`.
  - `python3 -m <name>.cli --export-report /tmp/report.json` → writes JSON report to file, exit code 0.

### 3. Unified Showcase Hub (`site/products.html`) & `workbench_server.py` Contract
- `scripts/product_pages.py` exports `build_products_html(page_shell, ...)` called by `scripts/build_site.py` before `site/manifest.json` hashing.
- `scripts/build_site.py` adds `("products.html", "Products", "products")` to `nav_items`.
- `site/products.html`:
  - Lists all 9 flagship products with filter/tabs, architecture summary, wrapped package badges (all 50 packages represented), quickstart CLI/server commands, and an interactive demo panel for each of the 9 products.
  - Dual-mode `/runtime-mode.json`: works out of the box in `static_browser` mode (deterministic JS simulation/precomputed scenario explorer with zero 404s or console errors) and automatically upgrades to `live_python_backend` calling `POST /api/products/<name>/run` when served by `workbench_server.py`.
- `src/ai_jobs/workbench_server.py`:
  - `GET /api/products` → lists all 9 products, metadata, and wrapped packages.
  - `POST /api/products/<name>/run` → dispatches to the real `products/<name>` `ProductEngine.run_workflow(...)` and returns JSON.
  - `/runtime-mode.json` includes `/api/products` and `/api/products/<name>/run` in `endpoints`; `/api/health` includes `"products": 9`.

### 4. Global Guardrails (ALL Milestones)
- **Zero external runtime dependencies**: Python 3.10+ stdlib only (`pyproject.toml` `dependencies = []`).
- **Zero external CDN assets**: No `http://` or `https://` in `<link>`, `<script>`, or `<img>`.
- **Automatic light/dark theming**: CSS variables from `site/kit/tokens.css` exclusively; no hardcoded hex colors for surfaces/text.
- **Zero banned clichés**: Never use `revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, or `seamless` (case-insensitive whole-word) in any HTML, README, or docs.
- **Zero Playwright overflows or console errors** at desktop (`1280×800`) and mobile (`390×844`) in both `light` and `dark` themes.
- **Untracked coordination files**: Never stage `.agents/`, `PROJECT.md`, `TEST_INFRA.md`, or `TEST_READY.md` in git commits.

## Code Layout & Exclusive Write Ownership
| Owner | Exclusive Paths |
|---|---|
| M1 (`sub_orch_m1`) | `products/gatekeeper/**`, `products/vericite/**`, `products/agentbox/**` |
| M2 (`sub_orch_m2`) | `products/inferlens/**`, `products/trustplane/**`, `products/dataforge/**` |
| M3 (`sub_orch_m3`) | `products/pilotpulse/**`, `products/edgeguard/**`, `products/loopcraft/**` |
| E2E Track (`sub_orch_e2e`) | `tests/e2e_products/**`, `TEST_INFRA.md`, `TEST_READY.md` |
| M4 (`sub_orch_m4`) | `scripts/product_pages.py`, `scripts/build_site.py`, `scripts/verify_site.py`, `src/ai_jobs/workbench_server.py`, `site/**`, `pyproject.toml`, `go`, `Dockerfile`, `README.md`, `VISION.md`, `ARCHITECTURE.md`, `tests/test_products_hub.py` |
| M5 (`sub_orch_m5`) | Whole-repo fixes (post-M4 & post-E2E) + git commit & push |
