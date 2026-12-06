# Challenger 2 (`challenger_m5_2`) — Tier 5 Adversarial Hardening Report

**Verdict: APPROVE**

Scope audited (white-box, zero repository source edits):
- `src/ai_jobs/workbench_server.py`
- `site/products.html` (and `scripts/product_pages.py`)
- `site/manifest.json`
- `scripts/verify_site.py`
- `./go`

All probe scripts were executed inside an isolated temporary directory (`mktemp -d` -> `/tmp/tmp.bGSo2uXV48`) and deleted upon completion (`TMPDIR_CLEANED=yes`).

---

## 1. `workbench_server.py` Security & Robustness Probe

**Command:**
```bash
TMPDIR=$(mktemp -d)
python3 "$TMPDIR/probe1_server.py"
# Live subprocess: python3 -m ai_jobs.workbench_server --host 127.0.0.1 --port <ephemeral>
```

**Result: 92/92 checks passed, 0 failures (exit code 0)**

Key verified behaviors:
- **Discovery & Health**:
  - `GET /runtime-mode.json` -> `200`, `mode == "live_python_backend"`, advertises `/api/products` and `/api/products/<name>/run`.
  - `GET /api/health` -> `200`, `products == 9`, `mode == "live_python_backend"`.
  - `GET /api/products` -> `200`, `product_count == 9`, `total_wrapped_packages == 50`, all 9 flagship product slugs present.
- **Path Traversal & Unknown Products (raw HTTP socket, no client-side path normalization)**:
  - `POST /api/products/../../etc/passwd/run` -> `404` JSON `{"error": ...}`
  - `POST /api/products/..%2F..%2Fetc%2Fpasswd/run` -> `404` JSON
  - `POST /api/products/gatekeeper%2F..%2Fvericite/run` -> `404` JSON
  - `POST /api/products/gatekeeper\..\vericite/run` -> `404` JSON
  - `POST /api/products/nonexistent/run` -> `404` JSON
  - `POST /api/products//run` -> `404` JSON
  - `POST /api/products/%2e%2e/run` -> `404` JSON
  - `GET /../../../etc/passwd` -> `404`, zero `/etc/passwd` leakage.
- **Oversized POST Payloads (>1 MiB)**:
  - `POST /api/products/gatekeeper/run` with `Content-Length: 1048577` -> `413` `{"error": "payload_too_large", "max_bytes": 1048576}`.
  - Full `1,048,684`-byte body rejected cleanly without crashing; subsequent `GET /api/health` returned `200`.
- **Malformed JSON, Non-Dict JSON, Bad UTF-8, Invalid `Content-Length`**:
  - `{not valid json`, `[]`, `null`, `42`, `"hello"`, `true`, `\xff\xfe\xfd`, `{"scenario_id": 12345}` -> all `400` JSON cleanly.
  - Raw `Content-Length: abc`, `-5`, `12.34`, `""` -> all `400` `{"error": "invalid_content_length"}`.
- **All 9 Products (`gatekeeper`, `vericite`, `agentbox`, `inferlens`, `trustplane`, `dataforge`, `pilotpulse`, `edgeguard`, `loopcraft`)**:
  - Empty `{}` payload -> `200` JSON with genuine stage outputs (`5` stages for 8 products, `10` stages for `trustplane`).
  - Scenario 1 vs. Scenario 2 produced genuinely distinct outputs for all 9 products (proving real engine execution).
  - Perturbed payloads (unexpected extra/nested keys, Unicode/HTML-injection strings, nonexistent `scenario_id`) -> `200` or `400` JSON cleanly, **zero 500s**.

---

## 2. Playwright Interactive & Responsive Stress Probe (`site/products.html`)

**Command:**
```bash
/opt/pyenv/shims/python3 "$TMPDIR/probe2_playwright.py"
# Chromium launched with args=["--disable-dev-shm-usage"]
# Tested against both SimpleHTTPRequestHandler (static_browser) and live workbench_server.py (live_python_backend)
```

**Output (exit code 0):**
```text
CHECKED static_browser | desktop_1280x800 | light | pill='MODE: STATIC BROWSER' | 9/9 tabs run | overflow=1280/1280 | errs=0
CHECKED static_browser | desktop_1280x800 | dark | pill='MODE: STATIC BROWSER' | 9/9 tabs run | overflow=1280/1280 | errs=0
CHECKED static_browser | mobile_390x844 | light | pill='MODE: STATIC BROWSER' | 9/9 tabs run | overflow=390/390 | errs=0
CHECKED static_browser | mobile_390x844 | dark | pill='MODE: STATIC BROWSER' | 9/9 tabs run | overflow=390/390 | errs=0
CHECKED live_python_backend | desktop_1280x800 | light | pill='MODE: LIVE PYTHON BACKEND' | 9/9 tabs run | overflow=1280/1280 | errs=0
CHECKED live_python_backend | desktop_1280x800 | dark | pill='MODE: LIVE PYTHON BACKEND' | 9/9 tabs run | overflow=1280/1280 | errs=0
CHECKED live_python_backend | mobile_390x844 | light | pill='MODE: LIVE PYTHON BACKEND' | 9/9 tabs run | overflow=390/390 | errs=0
CHECKED live_python_backend | mobile_390x844 | dark | pill='MODE: LIVE PYTHON BACKEND' | 9/9 tabs run | overflow=390/390 | errs=0

PLAYWRIGHT PROBE SUMMARY: ALL 8 MODE/VIEWPORT/THEME COMBOS x 9 PRODUCTS PASSED (0 errors, 0 overflows, 0 external reqs)
```

Also verified in both modes:
- Clicking all 9 product tabs + `Run Workflow` renders visible `Decision:` and source badges (`Static Browser Baseline` vs. `Live Python Backend`).
- Submitting malformed JSON in `#studio-payload` renders `.pr-err` cleanly with zero console/page errors; `Reset Payload` restores valid JSON.
- Search filter (`kv-cache`) accurately filters catalog to `1 of 9 products shown`.

---

## 3. Manifest, Guardrails & Pipeline Verification

**Commands & Outputs:**
```bash
python3 "$TMPDIR/probe3_guardrails.py"
```
- `site/manifest.json` SHA-256 matches `site/products.html` on disk: `5b3727e1a85bbd6e7efa0b97117ccb42efe748f22fc2ad9ed26f8cb93e8dae4b`.
- All 95 entries in `site/manifest.json` verified with `mismatches=0`.
- All 41 `site/*.html` files scanned: `external_cdn=0`, `banned_cliches=0`.
- `site/products.html` links local `kit/tokens.css`, and all `.pr-*` CSS rules from `scripts/product_pages.py` use CSS variables exclusively (non-blocking note: shared pre-existing `page_shell` `.sd-btn--rust` in `scripts/build_site.py` uses `color:#fff` across all site pages).
- `./go` includes Stage 10/10 (`pytest -q tests/ products/`) and `scripts/verify_site.py` explicitly verifies `products.html`.

```bash
/opt/pyenv/shims/python3 scripts/verify_site.py
```
Output (exit code 0):
```text
Static: PASS | Browser: 48 combos, overflows=0, console_errors=0, external_reqs=0
```

---

## Findings & Final Verdict

- **Blocking bugs/gaps found**: None.
- **Non-blocking observation**: Pre-existing shared `page_shell` rule `.sd-btn--rust { color:#fff; }` in `scripts/build_site.py` is inherited by `products.html`; all newly added `.pr-*` styles in `scripts/product_pages.py` use `var(--on-espresso)` and `site/kit/tokens.css` variables exclusively.
- **Verdict**: **APPROVE**
