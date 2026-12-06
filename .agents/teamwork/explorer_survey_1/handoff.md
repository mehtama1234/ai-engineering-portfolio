# Step 0 Survey Handoff — `explorer_survey_1`

**Core Findings:** `/home/antigravity/mehtama1234/ai-engineering-portfolio` is clean on `main` (`1bba9d2`), has no `products/` directory or prior mentions of the 9 flagship products, and runs a 9-stage `./go` pipeline that does **not** automatically discover `products/` or run root `pytest`. Critically, `scripts/verify_site.py:98` slices Playwright checks to the first 10 HTML files alphabetically (`[:10]`), so `site/products.html` will be skipped by Playwright unless `verify_site.py` is updated; and bare `pytest` fails with 50 collection errors on `packages/*/tests/` because `pyproject.toml` sets `pythonpath = [".", "src"]` without `testpaths`.

---

## 1. Observation

### 1.1 Top-Level Layout, Git State, `pyproject.toml`, `.gitignore`, Docker
- **Top-level entries** (`/home/antigravity/mehtama1234/ai-engineering-portfolio`):
  - Directories (17): `.agents/`, `.git/`, `.github/`, `.pytest_cache/`, `config/`, `content/`, `data/`, `docs/`, `experiments/`, `factory/`, `labs/`, `packages/`, `reports/`, `scripts/`, `site/`, `src/`, `tests/`.
  - Files (8): `.gitignore`, `ARCHITECTURE.md`, `Dockerfile`, `README.md`, `VISION.md`, `compose.yaml`, `go`, `pyproject.toml`.
  - **`products/` does NOT exist.**
- **`git status` & `git log -n 5 --oneline`**:
  - Branch: `main`, up to date with `origin/main`; only `.agents/` is untracked.
  - Recent commits:
    - `1bba9d2 Unify end-to-end platform: VISION.md, ARCHITECTURE.md, 50 live --bench receipts, and progressive dual-mode frontend/backend wiring`
    - `567e378 Upgrade Wave 5 (41-50): Production extensions + benchmarks for Robotics, Hardware & Frontier packages (50/50 complete)`
    - `8837565 Upgrade Wave 4 (31-40): Production extensions + benchmarks for Product ROI & Clinical AI packages`
    - `8a2c1ef Upgrade Wave 3 (21-30): Production extensions + benchmarks for Post-Training & Security packages`
    - `e15dfd9 Upgrade Wave 2 (11-20): Production extensions + benchmarks for Agent & Inference packages`
- **`pyproject.toml` (lines 1–18)**:
  - `name = "ai-jobs-research"`, `requires-python = ">=3.10"`, no `dependencies` field.
  - `[project.scripts]` defines 7 console scripts (`ai-jobs`, `ai-jobs-suite`, `ai-jobs-cycle`, `ai-jobs-canonical`, `ai-jobs-tutorial-sources`, `ai-jobs-live-agent-proof`, `ai-jobs-live-inference-proof`).
  - `[tool.pytest.ini_options]` has only `pythonpath = [".", "src"]` (line 17) — no `testpaths`.
- **`.gitignore` (lines 1–6)**: `__pycache__/`, `.pytest_cache/`, `.venv/`, `.env`, `data/raw/`, `data/html/`. (Note: `.agents/` is NOT in `.gitignore` — avoid committing `.agents/` when committing!)
- **`Dockerfile` (lines 1–16)**: `FROM python:3.12-slim`, copies `pyproject.toml`, `VISION.md`, `ARCHITECTURE.md`, `src/`, `packages/`, `labs/`, `site/`, `factory/manifest.json`, `reports/canonical-expansion-index.json`, `experiments/results/`; `ENV PYTHONPATH=/app/src`; `CMD ["python3", "-m", "ai_jobs.workbench_server", "--host", "0.0.0.0", "--port", "8080"]`.

### 1.2 `./go` Pipeline (All 9 Stages) & Site/CI Integration
`./go` (lines 1–30) uses `set -euo pipefail` and `run_if_exists` to run 9 sequential stages:

| Stage | Label | Guard File | Exact Command |
|---|---|---|---|
| 1/9 | Zero-GPU local experiments | `experiments/run_all.py` | `python3 experiments/run_all.py` |
| 2/9 | Live HTTP OpenAI-compatible benchmark lab | `experiments/live_benchmark_lab.py` | `python3 experiments/live_benchmark_lab.py --mode local-server` |
| 3/9 | 10 Broken-System Production Debugging Labs | `labs/grade.py` | `python3 labs/grade.py --verify-all` |
| 4/9 | 50-Package live `--bench` receipts | `scripts/collect_benchmarks.py` | `python3 scripts/collect_benchmarks.py` |
| 5/9 | Longitudinal Market Pulse (50-company panel) | `src/ai_jobs/market_pulse.py` | `env PYTHONPATH=src python3 -m ai_jobs.market_pulse` |
| 6/9 | Production package unit tests (50 packages) | `src/ai_jobs/suite_cli.py` | `env PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all` |
| 7/9 | Factory manifest & disjoint path check | `factory/integrate.py` | `python3 factory/integrate.py --verify-only` |
| 8/9 | Build Sense-to-Silicon editorial site & workbench | `scripts/build_site.py` | `python3 scripts/build_site.py` |
| 9/9 | Verify links, hashes & Playwright layout | `scripts/verify_site.py` | `python3 scripts/verify_site.py` |

Key details observed in the backing scripts:
- **No linters** (ruff/flake8/mypy) are invoked by `./go` or `.github/workflows/site-ci.yml`.
- **Stage 4 (`scripts/collect_benchmarks.py:47-60`)**: Iterates over `factory/manifest.json` `track == "package"` projects (50 total), sets `PYTHONPATH=packages/<slug>/src`, runs `python3 -m <module>.cli --bench`, parses JSON stdout, writes `experiments/results/package_benchmarks.json`.
- **Stage 6 (`src/ai_jobs/suite_cli.py:64-77`)**: Iterates over `factory/manifest.json` `track == "package"` projects and runs each `acceptance_cmd` (`PYTHONPATH=packages/<slug>/src pytest -q packages/<slug>/tests`). **Does NOT run root `tests/` or `products/`.**
- **Stage 7 (`factory/integrate.py:22-74`)**: Validates `factory/manifest.json` (`project_count == 60`: 50 packages + 10 chapters), `state.json`, `worker_schema.json`, disjoint `owned_path`, and forbids owning `site/` or `factory/`. Does not inspect `products/`.
- **Stage 8 (`scripts/build_site.py:49-62, 607-671`)**:
  - `page_shell(title, active, body, *, extra_style="")` renders the shared sticky nav (`nav_items` at lines 50–62), local CSS (`kit/tokens.css`, `kit/boards.css`, `kit/course.css`, `kit/site.css`, `reader.css`), and local JS (`kit/charts.js`, `kit/course.js`, `kit/site.js`).
  - Emits `site/*.html` and `site/runtime-mode.json` (`{"mode": "static_browser"}`), then hashes every file in `site/` into `site/manifest.json` (lines 654–669).
  - Any new `site/products.html` **must** be emitted by `scripts/build_site.py` (or a helper imported by it, like `scripts/workbench_pages.py`) BEFORE step 8 (`site/manifest.json` hashing) so its SHA-256 hash is recorded and nav links stay consistent.
- **Stage 9 (`scripts/verify_site.py:19-158`)**:
  - `BANNED_CLICHES` (lines 19–26): `["revolutionary", "paradigm shift", "state-of-the-art", "holistic", "unlocks", "seamless"]` (matched via `\b...\b` on visible HTML text across **all** `site/*.html`).
  - `check_static_integrity()` (lines 54–90): Verifies `site/manifest.json` SHA-256 hashes, `themes.html < 300 KB`, banned clichés, zero external CDN `<link>`/`<script>`/`<img>`, and zero broken local links across **all** `site/*.html`.
  - `run_browser_checks()` (lines 93–158): Serves `site/` on `127.0.0.1:0`, checks `desktop` (`1280×800`) and `mobile` (`390×844`) in both `light` and `dark` (`data-theme`) for horizontal overflow (`scrollWidth <= innerWidth + 1`), console/page errors, and external requests.
  - **CRITICAL BUG/LIMITATION at `scripts/verify_site.py:98`**: `pages = sorted(p.name for p in SITE_DIR.glob("*.html"))[:10]`. Currently `site/` has 41 HTML files; the first 10 alphabetically are `architecture.html`, `bridge.html`, `chapter-01.html`..`chapter-08.html`. Thus `index.html`, `workbench.html`, `packages.html`, and any new `products.html` are **NOT** checked by Playwright unless line 98 is expanded or explicitly includes key pages (`products.html`, `index.html`, `workbench.html`, etc.).
- **GitHub Actions (`.github/workflows/site-ci.yml:15-23`)**: Calls reusable workflow with `run_experiments_cmd`, `verify_factory_cmd`, `build_site_cmd`, and `verify_site_cmd`. It does **not** run `./go` directly, so `site/products.html` will automatically be built and verified in CI once wired into `scripts/build_site.py` and `scripts/verify_site.py`.

### 1.3 `tests/` Structure & `pytest` Behavior
- Environment: `Python 3.12.16`, `pytest 9.2.0`.
- `tests/` contains 4 files (no `conftest.py`):
  - `tests/test_canonical_store.py`
  - `tests/test_end_to_end_platform.py` (tests `CombinedWorkbenchHandler` HTTP endpoints `/runtime-mode.json`, `/api/health`, `/api/run-bench`, `/api/grade-lab`, `/api/tailor-resume`, plus asserts `packages == 50`, `labs == 10`, `passed_packages == 50`)
  - `tests/test_labs_interview_release.py` (tests all 10 labs, `tailor_resume`, `live_benchmark_lab`, and presence of Docker/CI files)
  - `tests/test_workbench_pulse_live_lab.py` (tests `market_pulse`, `live_benchmark_lab`, `workbench_api`)
- Running `pytest -q tests/` → **`14 passed in 2.39s`**.
- Running bare `pytest --collect-only -q` from repo root → **`14 tests collected, 50 errors in 1.19s`** because pytest recurses into `packages/*/tests/` whose imports (`from eval_gate import ...`, etc.) require `PYTHONPATH=packages/<slug>/src`.

### 1.4 Documentation Mentions of the 9 Flagship Products
- Searched `VISION.md`, `ARCHITECTURE.md`, `README.md`, and ran repo-wide `rg -ni 'gatekeeper|vericite|agentbox|inferlens|trustplane|dataforge|pilotpulse|edgeguard|loopcraft|products/'` (excluding `.agents/` and `.git/`).
- **Result:** Zero mentions of any of the 9 flagship products or `products/<name>/` conventions anywhere in `VISION.md`, `ARCHITECTURE.md`, `README.md`, or code. (The only `gatekeeper` hits are the existing `packages/rollout-gatekeeper` package and job-posting text in `reports/canonical-expansion-index.json`.)
- `README.md:37-48` maps the 10 chapters to the 50 packages (5 per chapter), which directly aligns with the 9 flagship products (Products 1–4, 6–9 map 1:1 to Chapters 1–4, 5, 7, 9, 10; Product 5 `trustplane` combines Chapters 6 & 8 = 10 packages).

### 1.5 Representative `packages/` Conventions
Inspected `packages/eval-gate/`, `packages/kv-cache-planner/`, and `packages/clinical-hitl-gate/`, plus `find packages -name '__main__.py'` across all 50 packages:
- **Layout (`src/` layout, strictly uniform across all 50 packages):**
  ```
  packages/<slug>/
  ├── pyproject.toml          # setuptools>=68, requires-python=">=3.10", dependencies=[]
  ├── README.md
  ├── src/<module>/
  │   ├── __init__.py         # re-exports public API from core.py & extensions.py + __all__
  │   ├── core.py             # primary deterministic domain logic
  │   ├── extensions.py       # production extensions + run_benchmark()
  │   └── cli.py              # argparse CLI with --demo, --bench (JSON stdout), main()
  └── tests/
      └── test_<module>.py    # pytest unit tests importing <module> & <module>.cli
  ```
- **No `__main__.py`** in any of the 50 packages (`find packages -name '__main__.py'` returned 0 matches). All CLIs are invoked via `python3 -m <module>.cli` (with `PYTHONPATH=packages/<slug>/src`) or via `[project.scripts]` `<slug> = "<module>.cli:main"`.
- **Zero external runtime dependencies**: `dependencies = []` in every `pyproject.toml`, Python 3.10+ stdlib only.

---

## 2. Logic Chain

1. **No existing `products/` scaffolding or doc conventions** (Obs 1.1, 1.4) → `PROJECT.md` must define the canonical `products/<name>/` directory layout, CLI/server entrypoint contract, sample dataset format, and test invocation convention from scratch, modeled cleanly on `packages/` and `src/ai_jobs/workbench_server.py`.
2. **Packages are not pip-installed into the global environment; each lives at `packages/<slug>/src`** (Obs 1.2, 1.3, 1.5) → Each `products/<name>/` wrapper cannot assume `import eval_gate` works without path wiring. Each product should include a small, deterministic stdlib path-bootstrap helper (resolving `REPO_ROOT / "packages" / slug / "src"` into `sys.path` if not already importable) so that `products/<name>/` works both standalone (via `python3 -m ...` or `pytest products/<name>/tests`) and when packages are pip-installed.
3. **`./go` neither discovers `products/` nor runs root `tests/`** (Obs 1.2, 1.3) → To guarantee all 9 products and root tests are verified by `./go`, `./go` should be extended (e.g., to 10 or 11 stages) to run a product verification/test stage (e.g. `pytest -q tests/ products/`) and/or a dedicated `scripts/verify_products.py` runner.
4. **Bare `pytest` fails with 50 errors on `packages/*/tests/`** (Obs 1.3) → Adding `testpaths = ["tests", "products"]` to `[tool.pytest.ini_options]` in root `pyproject.toml` makes bare `pytest` pass cleanly across root tests + all 9 products while keeping `ai_jobs.suite_cli test-all` responsible for the 50 isolated packages.
5. **`scripts/verify_site.py:98` only Playwright-tests the first 10 HTML pages alphabetically** (Obs 1.2) → Simply emitting `site/products.html` from `scripts/build_site.py` will pass static checks (hashes, clichés, links, zero CDN) but will **silently skip** Playwright desktop/mobile light/dark overflow & console checks unless `verify_site.py` is updated to include `products.html` (and key hub pages like `index.html`, `workbench.html`, `packages.html`, `interview.html`, `pulse.html`, `architecture.html`).
6. **`.agents/` is untracked and not in `.gitignore`** (Obs 1.1) → Final git staging must never `git add .` blindly (must exclude `.agents/`).

---

## 3. Caveats

- Did not inspect `scripts/workbench_pages.py` or `site/kit/tokens.css` (expected to be covered by Explorer 2 / frontend survey).
- Did not inspect `src/ai_jobs/workbench_server.py` internals beyond its endpoints tested in `tests/test_end_to_end_platform.py` and `ARCHITECTURE.md`.
- Did not run `./go` end-to-end (read-only survey; `pytest -q tests/` was run and passed 14/14).
- Did not inspect all 50 packages individually; sampled 3 across Waves 1, 2, and 4 (`eval-gate`, `kv-cache-planner`, `clinical-hitl-gate`) plus verified `ls packages | wc -l == 50` and `find packages -name '__main__.py' == 0`.

---

## 4. Conclusion & Recommendations for `PROJECT.md`

1. **Canonical `products/<name>/` Layout (9 disjoint directories):**
   ```
   products/<name>/
   ├── README.md                    # Architecture, wrapped packages, quickstart CLI/API/UI commands
   ├── pyproject.toml               # Zero-dep stdlib metadata (requires-python >= 3.10, dependencies = [])
   ├── data/                        # Realistic JSON/JSONL sample datasets (zero-PII, deterministic)
   ├── src/<name>/
   │   ├── __init__.py              # Exports product engine + package path bootstrap helper
   │   ├── _bootstrap.py            # Adds wrapped packages/<slug>/src to sys.path if needed
   │   ├── engine.py                # Composes the 5–10 wrapped packages into unified workflows
   │   ├── server.py                # Stdlib ThreadingHTTPServer API + interactive single-page HTML UI (zero CDN, light/dark)
   │   └── cli.py                   # CLI entrypoint (--demo, --serve --port, --bench, --export-report)
   └── tests/
       └── test_<name>.py           # Unit + integration tests (engine workflows, CLI --demo/--bench, live HTTP API/UI)
   ```
2. **Site Showcase (`site/products.html`):**
   - Generate `site/products.html` inside `scripts/build_site.py` (via a helper module e.g. `scripts/products_page.py` or `scripts/workbench_pages.py`) using `page_shell("Products", "products", ...)` **before** step 8 (`site/manifest.json` SHA-256 hashing).
   - Add `("products.html", "Products", "products")` to `nav_items` in `scripts/build_site.py:50-62`.
   - Use only vendored `site/kit/*` CSS/JS, automatic `data-theme` light/dark support, zero CDN URLs, and zero banned clichés (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`).
3. **Verification Pipeline Upgrades:**
   - Update `scripts/verify_site.py:98` so `run_browser_checks()` explicitly includes `products.html` (and other key hub pages) in Playwright desktop (`1280×800`) + mobile (`390×844`) light/dark checks.
   - Add `testpaths = ["tests", "products"]` to root `pyproject.toml` `[tool.pytest.ini_options]` so bare `pytest` cleanly runs both `tests/` and all 9 `products/*/tests/`.
   - Extend `./go` with a stage running `pytest -q tests/ products/` (making `./go` 10 stages) so every `./go` run verifies all 9 flagship products and root integration tests alongside the existing 9 stages.
   - Update `Dockerfile` to `COPY products/ ./products/` if Docker should also ship the 9 products, and update `README.md`, `VISION.md`, and `ARCHITECTURE.md` to document the 9 flagship products.

---

## 5. Verification Method

To independently verify every observation in this report:
```bash
cd /home/antigravity/mehtama1234/ai-engineering-portfolio
git status && git log -n 5 --oneline
cat go pyproject.toml .gitignore
pytest -q tests/                         # Expected: 14 passed
pytest --collect-only -q                 # Expected: 14 collected, 50 errors in packages/*/tests/
find packages -name '__main__.py'        # Expected: empty output (0 files)
ls packages | wc -l                      # Expected: 50
sed -n '93,105p' scripts/verify_site.py  # Confirm [:10] Playwright page slice at line 98
```
Invalidation conditions: Any subsequent edits to `go`, `pyproject.toml`, `scripts/build_site.py`, `scripts/verify_site.py`, or creation of `products/` will supersede the baseline state recorded here.
