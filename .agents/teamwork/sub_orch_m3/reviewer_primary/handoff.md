# Primary Reviewer (`reviewer_primary`) Handoff — Milestone M3

## Scope Reviewed
- `products/pilotpulse` (`workflow-roi-calc`, `adoption-rework-sim`, `ai-prd-scorer`, `rollout-gatekeeper`, `tco-build-vs-buy`)
- `products/edgeguard` (`sim2real-envelope`, `sensor-fault-abort`, `accel-roofline-calc`, `edge-thermal-budget`, `fleet-telemetry-pack`)
- `products/loopcraft` (`voice-turn-latency`, `bio-assay-loop`, `grid-forecast-dispatch`, `ats-skill-mapper`, `portfolio-proof-cli`)

Checked against `ORIGINAL_REQUEST.md` and `PROJECT.md` (§ Interface Contracts & § Global Guardrails).

---

## 1. Canonical Layout Verification

Command:
```bash
find products/pilotpulse products/edgeguard products/loopcraft -maxdepth 4 -not -path '*/__pycache__*' -not -path '*.pytest_cache*' | sort
```

Result: **PASS** (exit 0). Every product contains the exact canonical structure:
- `README.md` (`pilotpulse`: 76 lines, `edgeguard`: 92 lines, `loopcraft`: 79 lines)
- `pyproject.toml`
- `data/sample_scenarios.json`
- `src/<name>/{__init__,_bootstrap,engine,server,cli}.py`
- `tests/test_<name>.py`

---

## 2. Target-Scoped Pytest Verification

Commands & Outputs:
- `PYTHONPATH=products/pilotpulse/src pytest -q products/pilotpulse/tests`
  -> `8 passed in 3.95s` (exit 0)
- `PYTHONPATH=products/edgeguard/src pytest -q products/edgeguard/tests`
  -> `8 passed in 2.61s` (exit 0)
- `PYTHONPATH=products/loopcraft/src pytest -q products/loopcraft/tests`
  -> `8 passed in 3.02s` (exit 0)

Total: **24/24 tests passing**.

---

## 3. CLI Verification (`--demo`, `--bench`, `--export-report`, `--scenario`)

Commands & Outputs:
```text
=== CLI CHECK: pilotpulse ===
demo ok: pilotpulse ok wrapped: 5 stages: ['workflow-roi-calc', 'adoption-rework-sim', 'ai-prd-scorer', 'rollout-gatekeeper', 'tco-build-vs-buy']
bench ok: pilotpulse packages_benchmarked: 5 elapsed_ms: 223.41
export ok: pilotpulse keys: ['product', 'status', 'decision', 'scenario_id', 'scenario_title', 'wrapped_packages', 'stages', 'summary']
pilotpulse --scenario support-drafting-hold -> ok warn stages: 5

=== CLI CHECK: edgeguard ===
demo ok: edgeguard ok wrapped: 5 stages: ['sim2real-envelope', 'sensor-fault-abort', 'accel-roofline-calc', 'edge-thermal-budget', 'fleet-telemetry-pack']
bench ok: edgeguard packages_benchmarked: 5 elapsed_ms: 78.25
export ok: edgeguard keys: ['product', 'status', 'decision', 'scenario_id', 'scenario_name', 'wrapped_packages', 'stages', 'summary']
edgeguard --scenario dockyard_thermal_warn -> ok warn stages: 5

=== CLI CHECK: loopcraft ===
demo ok: loopcraft ok wrapped: 5 stages: ['voice-turn-latency', 'bio-assay-loop', 'grid-forecast-dispatch', 'ats-skill-mapper', 'portfolio-proof-cli']
bench ok: loopcraft packages_benchmarked: 5 elapsed_ms: 251.762
export ok: loopcraft keys: ['product', 'status', 'decision', 'scenario_id', 'wrapped_packages', 'stages', 'summary']
loopcraft --scenario borderline_voice_skill_warn -> ok warn stages: 5
```
All temporary `/tmp/rev_<name>.json` files were validated as JSON and deleted.

---

## 4. Live HTTP Server Verification

Verified via `create_server("127.0.0.1", 0)` in a background thread for all 3 products:
- `GET /` -> `200 text/html` (`pilotpulse`: 16065 chars, `edgeguard`: 16955 chars, `loopcraft`: 16551 chars)
- `GET /api/health` -> `200 application/json` (`status == "ok"`, `product == <name>`, `package_count == 5`, `len(wrapped_packages) == 5`)
- `GET /api/scenarios` -> `200 application/json` (3 scenarios each)
- `POST /api/run` (`{}`) -> `200 application/json` (all 5 stages returned)
- `POST /api/run` (`{not-json`) -> `400 application/json` (graceful error JSON, no server crash)
- `GET /api/bench` -> `200 application/json` (`packages_benchmarked == 5`)

Output:
```text
pilotpulse HTTP ALL OK (port=42277, html_len=16065, scenarios=3)
edgeguard HTTP ALL OK (port=43981, html_len=16955, scenarios=3)
loopcraft HTTP ALL OK (port=44249, html_len=16551, scenarios=3)
```

---

## 5. Exports, Packaging & Global Guardrails

- **`__init__.py` exports**: All 3 products export `ProductEngine`, `run_demo`, `run_benchmark`, `create_server`, and `WRAPPED_PACKAGES` (exact 5-tuple matching `PROJECT.md`).
- **`pyproject.toml`**: All 3 specify `setuptools>=68`, `requires-python = ">=3.10"`, `dependencies = []`, and `[project.scripts]` (`<name> = "<name>.cli:main"`).
- **Genuine delegation**: Inspected `engine.py` for all 3 products — all 5 wrapped packages per product (15 packages total) are genuinely imported via `_bootstrap.py` and executed with real calls (zero mocks/facades).
- **Light/Dark CSS tokens (`server.py`)**: All 3 define and use all 11 required `site/kit/tokens.css` variables (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`), include both `@media (prefers-color-scheme: dark)` and `[data-theme="dark"]`, and have zero hardcoded hex colors outside token definitions.
- **Zero CDN assets**: Zero `<link>`, `<script>`, or `<img>` external `http(s)://` references across all 3 products.
- **Zero banned clichés**: Zero occurrences in README, HTML, or source files (words appear only inside the cliché-guard assertion lists in `tests/test_<name>.py`).

---

## Verdict

**APPROVE**
