# Adversarial Challenger Report — `challenger_2_iter2` (UI, CLI & Guardrails)

**Scope**: Milestone M2 Iteration 2 (`products/inferlens`, `products/trustplane`, `products/dataforge`)  
**Verdict**: **REJECT**

---

## Executive Summary

All 3 M2 products pass CLI ergonomics & guardrails (including exit code 2 with concise stderr and zero tracebacks on `--scenario nonexistent_xyz`), banned-cliché scans across all production files, AST-verified stdlib-only imports in `src/`, CSS token/dark-mode/zero-CDN static checks, and Playwright desktop (`1280x800`) verification.

However, **`products/inferlens` FAILS live Playwright mobile (`390x844`) horizontal overflow verification** in both `light` and `dark` themes (`document.body.scrollWidth = 481 > 390`, +91px overflow). Every `.stage` card and its `<pre>` block extends to `right: 481px` (`width: 442px`) and is visually clipped off-screen by `html, body { overflow-x: clip; }`.

`products/trustplane` and `products/dataforge` pass 100% of probes cleanly.

---

## Probe 1: UI, CSS Tokens & Live Playwright (`1280x800` & `390x844`, `light` & `dark`)

| Product | `GET /` 200 + 11 CSS Tokens | Dark Media + `[data-theme="dark"]` + Toggle | Zero CDN & Zero Non-Token Hex | Desktop `1280x800` (`light`/`dark`) | Mobile `390x844` (`light`/`dark`) | Interactive Run (`POST /api/run`) | Console / Page / External Errors |
|---|---|---|---|---|---|---|---|
| `inferlens` | PASS | PASS (`rgb(243,237,226)` -> `rgb(59,47,40)`) | PASS | PASS (`scrollW=1280`) | **FAIL (`bodyScrollW=481 > 390`)** | PASS (`#run-btn`, HTTP 200) | 0 |
| `trustplane` | PASS | PASS (`rgb(243,237,226)` -> `rgb(59,47,40)`) | PASS | PASS (`scrollW=1280`) | PASS (`scrollW=390`, 0 offenders) | PASS (`#tp-run-btn`, HTTP 200) | 0 |
| `dataforge` | PASS | PASS (`rgb(243,237,226)` -> `rgb(59,47,40)`) | PASS | PASS (`scrollW=1280`) | PASS (`scrollW=390`, 0 offenders) | PASS (`#run-btn`, HTTP 200) | 0 |

### Blocking Defect — `products/inferlens` Mobile Horizontal Overflow
- **Observed**: At `390x844` in both `light` and `dark` color schemes (both before and after clicking `#run-btn`):
  - `document.documentElement.scrollWidth`: `390` (masked by `overflow-x: clip`)
  - `document.body.scrollWidth`: **`481`** vs `window.innerWidth`: **`390`** (+91px overflow)
  - Offending DOM elements (all 5 `.stage` cards, their `<h3>`, and `<pre>`): `left: 39`, `right: 481`, `width: 442` (clipped off-screen on the right).
- **Root Cause** (`products/inferlens/src/inferlens/server.py`):
  - `main` (lines 100–106) and `.stages` (lines 220–223) declare `display: grid;` without `grid-template-columns: minmax(0, 1fr);`.
  - `.card` (lines 116–121) and `.stage` (lines 224–229) lack `min-width: 0; max-width: 100%;`.
  - Because CSS Grid defaults implicit tracks to `minmax(auto, 1fr)` and grid items to `min-width: auto`, `<pre>` content expands `.stage` to 442px instead of scrolling horizontally inside `<pre>`.
- **Recommended Fix**: Add `grid-template-columns: minmax(0, 1fr);` to `main` and `.stages`, and `min-width: 0; max-width: 100%;` to `.card` and `.stage` in `products/inferlens/src/inferlens/server.py`.

---

## Probe 2: CLI Ergonomics & Guardrails

Executed via `PYTHONPATH=products/<name>/src python3 -m <name>.cli ...`:

| Product | `--demo` | `--bench` | `--export-report <file>` | `--demo --scenario nonexistent_xyz` | `--export-report <file> --scenario nonexistent_xyz` | `--scenario nonexistent_xyz` |
|---|---|---|---|---|---|---|
| `inferlens` | PASS (rc=0, valid JSON) | PASS (rc=0, valid JSON) | PASS (rc=0, JSON written) | PASS (rc=2, concise stderr, no traceback) | PASS (rc=2, concise stderr, no traceback) | PASS (rc=2, concise stderr, no traceback) |
| `trustplane` | PASS (rc=0, valid JSON) | PASS (rc=0, valid JSON) | PASS (rc=0, JSON written) | PASS (rc=2, concise stderr, no traceback) | PASS (rc=2, concise stderr, no traceback) | PASS (rc=2, concise stderr, no traceback) |
| `dataforge` | PASS (rc=0, valid JSON) | PASS (rc=0, valid JSON) | PASS (rc=0, JSON written) | PASS (rc=2, concise stderr, no traceback) | PASS (rc=2, concise stderr, no traceback) | PASS (rc=2, concise stderr, no traceback) |

Sample invalid-scenario stderr verified:
- `inferlens`: `Error: Unknown scenario_id 'nonexistent_xyz'. Valid options: ['high_throughput_latency', 'long_context_memory_bound', 'cost_optimized_resilient']`
- `trustplane`: `trustplane: error: Unknown scenario_id 'nonexistent_xyz'. Valid options: ['compliant_clinical_release', 'adversarial_injection_pii_block', 'clinical_escalation_rtbf_incident']`
- `dataforge`: `dataforge error: Unknown scenario_id 'nonexistent_xyz'. Valid scenarios: aggressive_kl_collapse_ablation, clean_release_candidate, contaminated_length_biased_corpus`

---

## Probe 3: Banned Cliché & Zero External Runtime Dependency Scan

- **Banned Clichés** (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`):
  - **0 hits** across all production files (`README.md`, `pyproject.toml`, `data/sample_scenarios.json`, `src/**/*.py`, rendered `GET /` HTML) for `inferlens`, `trustplane`, and `dataforge`.
  - *(Note: `tests/test_<name>.py` contain the banned-word list inside their own cliché-check test constants, which is expected.)*
- **Zero External Runtime Dependencies**:
  - `pyproject.toml`: `dependencies = []` and `requires-python = ">=3.10"` verified for all 3 products.
  - AST import scan of all 15 `.py` files across `products/{inferlens,trustplane,dataforge}/src/`: **0 non-stdlib/non-wrapped imports**.

---

## Final Verdict

**REJECT** — Fix the mobile (`390x844`) horizontal overflow (`body.scrollWidth = 481 > 390`) in `products/inferlens/src/inferlens/server.py` and re-verify.
