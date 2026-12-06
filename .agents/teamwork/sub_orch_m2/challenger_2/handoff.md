# Challenger 2 Adversarial Verification Report — Milestone M2 (UI, CLI & Guardrails)

**Scope**: `products/inferlens`, `products/trustplane`, `products/dataforge`  
**Verdict**: **APPROVE** (with 2 minor non-blocking polish notes)

---

## Executive Summary

All three M2 products (`inferlens`, `trustplane`, `dataforge`) passed every mandatory UI, CSS token, Playwright responsive/theme, zero-CDN, zero-cliché, zero-third-party-dependency, HTTP concurrency, HTTP 400 error-handling, and CLI functional probe.

Two minor non-blocking polish observations are noted at the end for optional hardening (uncaught traceback formatting on invalid CLI `--scenario` and `packages_benchmarked` type consistency).

---

## Probe Results

### 1. HTML UI, CSS Token Compliance & Live Playwright Rendering
All 3 servers booted cleanly via `create_server(host="127.0.0.1", port=0)` (`ThreadingHTTPServer`).

| Check | `inferlens` | `trustplane` | `dataforge` |
|---|---|---|---|
| `GET /` status & content-type | `200 text/html; charset=utf-8` (12,154 B) | `200 text/html; charset=utf-8` (13,706 B) | `200 text/html; charset=utf-8` (15,804 B) |
| Zero external CDN (`<link>`, `<script>`, `<img>`, CSS `url()`/`@import`) | PASS | PASS | PASS |
| All 11 required `site/kit/tokens.css` variables present (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`) | PASS | PASS | PASS |
| Zero hardcoded hex colors outside CSS custom property definitions | PASS | PASS | PASS |
| `@media (prefers-color-scheme: dark)` & `[data-theme="dark"]` | PASS | PASS | PASS |
| Playwright `1280×800` (`light` & `dark`): `scrollWidth <= innerWidth + 1` | PASS (`1280 <= 1280`) | PASS (`1280 <= 1280`) | PASS (`1280 <= 1280`) |
| Playwright `390×844` (`light` & `dark`): `scrollWidth <= innerWidth + 1` | PASS (`390 <= 390`) | PASS (`390 <= 390`) | PASS (`390 <= 390`) |
| Zero console errors, zero page errors, zero external requests, zero HTTP >= 400 | PASS | PASS | PASS |
| Interactive Theme Toggle (`data-theme` switches to `'dark'`) | PASS | PASS | PASS |
| Interactive Run Button (`POST /api/run` → `200`, zero errors) | PASS (`Run 5-Stage Pipeline`) | PASS (`Run 10-Stage Pipeline`) | PASS (`Run Pipeline`) |

---

### 2. Banned Cliché & External Dependency Scan
Regex tested across all files in `products/{inferlens,trustplane,dataforge}`:
`\b(revolutionary|paradigm shift|state-of-the-art|holistic|unlocks|seamless)\b` (case-insensitive).

| Check | `inferlens` | `trustplane` | `dataforge` |
|---|---|---|---|
| Zero banned clichés in `README.md`, `pyproject.toml`, `data/`, `src/`, rendered HTML | PASS | PASS | PASS |
| Test files cliché note | 6 literals in `tests/test_inferlens.py` L30-35 (guardrail assertion list) | 6 literals in `tests/test_trustplane.py` L30 (guardrail assertion list) | 6 literals in `tests/test_dataforge.py` L32-37 (guardrail assertion list) |
| AST import scan across all `.py` files (stdlib + product + wrapped pkgs; `pytest` only in `tests/`) | PASS (0 third-party runtime imports) | PASS (0 third-party runtime imports) | PASS (0 third-party runtime imports) |
| `pyproject.toml` declares `dependencies = []` | PASS | PASS | PASS |
| `WRAPPED_PACKAGES` count | PASS (5) | PASS (10) | PASS (5) |

---

### 3. Concurrent HTTP Stress, Malformed Inputs & CLI Edge Cases

| Check | `inferlens` | `trustplane` | `dataforge` |
|---|---|---|---|
| 28 concurrent HTTP requests (`ThreadPoolExecutor(max_workers=12)` mixing `/api/health`, `/api/scenarios`, `POST /api/run`, `/api/bench`) | PASS (28/28 `200`) | PASS (28/28 `200`) | PASS (28/28 `200`) |
| `POST /api/run` with invalid JSON `{not valid json` | PASS (`400`, valid JSON) | PASS (`400`, valid JSON) | PASS (`400`, valid JSON) |
| `POST /api/run` with JSON array `[1, 2, 3]` | PASS (`400`, valid JSON) | PASS (`400`, valid JSON) | PASS (`400`, valid JSON) |
| `POST /api/run` with JSON string `"just a string"` | PASS (`400`, valid JSON) | PASS (`400`, valid JSON) | PASS (`400`, valid JSON) |
| `POST /api/run` with unknown `scenario_id` | PASS (`400`, valid JSON) | PASS (`400`, valid JSON) | PASS (`400`, valid JSON) |
| `GET /api/nonexistent_route` | PASS (`404`, valid JSON) | PASS (`404`, valid JSON) | PASS (`404`, valid JSON) |
| CLI `--demo` | PASS (exit 0, valid JSON) | PASS (exit 0, valid JSON) | PASS (exit 0, valid JSON) |
| CLI `--demo --scenario <valid>` (first & last scenarios) | PASS (exit 0, valid JSON) | PASS (exit 0, valid JSON) | PASS (exit 0, valid JSON) |
| CLI `--bench` | PASS (exit 0, `310.79 ms`, `5` pkgs) | PASS (exit 0, `159.54 ms`, `10` pkgs) | PASS (exit 0, `172.86 ms`, 5 pkgs) |
| CLI `--export-report <path>` | PASS (exit 0, 44,344 B) | PASS (exit 0, 5,375 B) | PASS (exit 0, 33,279 B) |
| CLI `--demo --scenario nonexistent_scenario_xyz` | Exits non-zero (uncaught exception traceback; see note 1) | Exits non-zero (uncaught exception traceback; see note 1) | Exits non-zero (uncaught exception traceback; see note 1) |

---

## Non-Blocking Polish Notes

1. **CLI invalid `--scenario` UX**: All three `cli.py` entrypoints (`inferlens/cli.py`, `trustplane/cli.py`, `dataforge/cli.py`) correctly exit non-zero when given an unknown `--scenario`, but allow the underlying `KeyError`/`ValueError` to print a raw Python traceback to stderr. Catching `(KeyError, ValueError)` in `main()` and printing a single concise error message to `sys.stderr` (returning exit code `2`) would improve CLI ergonomics.
2. **`packages_benchmarked` field type consistency**: `inferlens` (`5`) and `trustplane` (`10`) return an integer count for `packages_benchmarked` in `--bench` / `GET /api/bench`, whereas `dataforge` returns a list of the 5 package slugs (`['pref-pair-auditor', ...]`). Both satisfy `PROJECT.md`, but harmonizing to a single schema across all products is worth considering in M5.

---

## Cleanup Verification
All adversarial probe scripts were created inside isolated `mktemp -d` directories and removed via `rm -rf "$TMPDIR"` immediately after execution. Zero repository files were modified.

**Final Verdict: `APPROVE`**
