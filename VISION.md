# Product Vision — AI Engineering Portfolio & Career Operating System

## 1. Mission & Core Thesis

Most AI learning resources and job portals are disconnected and passive:
- Job boards list buzzword-heavy titles without explaining the real systems work behind them.
- Courses teach toy prompt notebooks that collapse under production latency, memory, permission, or rework constraints.
- Portfolios showcase unverified repos with no measurable link to what hiring teams actually test for.

**AI Jobs · Sense to Silicon** closes the entire loop in one open, auditable product:

> **Turn live industry hiring signals into first-principles engineering mastery, 50 production-grade zero-dependency Python packages, 10 hands-on debugging labs, and cryptographically verifiable recruiter proof.**

---

## 2. The 5-Stage Closed Loop

1. **Sense — Continuous Market Intelligence (`cycle_runner.py` + `canonical_store.py` + `market_pulse.py`)**
   - Polls a matched 50-company public ATS panel weekly (unpaid Greenhouse, Ashby, Lever endpoints), collapses duplicate captures into canonical postings in SQLite (`11,741 → 3,341` unique roles across `389` companies), and tracks multi-cycle persistence and weekly velocity across 15 controlled themes.
2. **Understand — First-Principles Editorial Curriculum (`content/chapters/` → `site/chapter-01..10.html`)**
   - Distills each of the 10 hiring tracks into a plain-language, zero-cliché chapter built on a **4-Beat Conceptual Arc** (*01 · The Problem → 02 · Why the Obvious Shortcut Fails → 03 · The Mechanism → 04 · Where Proof Stops*), paired with worked numerical math and measured `charts.js` plots.
3. **Build & Operate — 50 Production-Grade Packages & 9 Flagship Products (`packages/` + `products/` + `ai-jobs-suite`)**
   - Every chapter is backed by 5 standalone, installable, zero-dependency Python 3.10+ packages with production extensions (JUnit/SARIF CI gates, OpenTelemetry span diffs, SQLite WAL ledgers, JSON-RPC 2.0 MCP proxies, PagedAttention/roofline/thermal models, Merkle audit chains, Monte Carlo ROI) and deterministic `--bench` harnesses.
   - All 50 packages are further composed into **9 deployable flagship products** (`gatekeeper`, `vericite`, `agentbox`, `inferlens`, `trustplane`, `dataforge`, `pilotpulse`, `edgeguard`, `loopcraft`), each shipping realistic zero-PII scenario datasets, multi-stage workflow engines, CLI runners, and standalone HTTP APIs/UIs.
4. **Break & Defend — 10 Incident Labs & Live HTTP Benchmark Lab (`labs/` + `experiments/live_benchmark_lab.py`)**
   - Engineers debug 10 realistic production incidents (`lab01`–`lab10`) graded deterministically, practice Weak / Strong / Staff interview defenses in `site/interview.html`, and benchmark real OpenAI-compatible endpoints (loopback or live APIs) on latency, cost, groundedness, and prompt-injection containment.
5. **Match, Prove & Launch — Interactive Workbench, Unified Product Hub & Recruiter Proof Engine (`site/workbench.html` + `site/products.html` + `workbench_server.py`)**
   - A candidate or hiring manager pastes any target LinkedIn job description into the Workbench to extract required capabilities, tests all 9 flagship products interactively in `site/products.html` (backed by live `GET /api/products` and `POST /api/products/<name>/run` routes when running locally or in Docker), and exports a tailored, zero-fabrication **Recruiter Proof Packet** backed by passing CI receipts.

---

## 3. Target Users & Value Delivered

| Audience | What They Do in 60 Seconds | Outcome |
|---|---|---|
| **AI Engineers & Builders** | Read a chapter, fix its broken production lab, install/run its 5 packages, and benchmark against real models. | Deep systems competence across all 10 AI job profiles—not superficial prompt tricks. |
| **Hiring Managers & Recruiters** | Open `workbench.html`, paste their open JD, test live tools, and download a verified Proof Packet. | Immediate, auditable signal of production judgment, code quality, and quantitative rigor. |
| **Engineering Teams** | `pip install` individual zero-dependency packages (`eval-gate`, `citation-verifier`, `policy-as-tests`, `kv-cache-planner`) into CI. | Lightweight, dependency-free release gates and calculators that run anywhere Python 3.10+ runs. |

---

## 4. Non-Negotiable Engineering & Epistemic Principles

- **Zero External Runtime Dependencies:** Core libraries and all 50 packages use Python 3.10+ standard library only.
- **Zero CDN Frontend:** All fonts, styles, charts, and scripts are vendored locally in `site/kit/` with automatic light/dark theming and Playwright-verified zero horizontal overflow on desktop (`1280×800`) and mobile (`390×844`).
- **Epistemic Honesty:** Public ATS captures are never misrepresented as a labor-market census; local loopback HTTP benchmarks are explicitly labeled `local_http_reference_server` and separated from external model evaluations (`live_external_model`).
- **Progressive Dual-Mode Runtime:** Works 100% statically on GitHub Pages at zero server cost, and automatically upgrades to live Python backend execution (`/api/*`) when hosted via `workbench_server.py` or Docker.
