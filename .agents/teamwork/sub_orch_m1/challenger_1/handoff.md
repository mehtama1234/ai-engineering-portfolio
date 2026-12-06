# Adversarial QA Challenger Report — `challenger_1` (M1: `gatekeeper` & `vericite`)

## Explicit Verdict: **REJECT**

- **`products/gatekeeper`**: **APPROVE** (all adversarial engine, HTTP, CLI, guardrail, and Playwright browser probes passed).
- **`products/vericite`**: **REJECT** (4 concrete defects uncovered during adversarial probing, including an unhandled server crash / connection drop on `Infinity`, a `NaN` freshness-gate bypass, a `duplicate item_id` failure on valid `chunk_size` overrides, and a `verify_answer` failure on tight `window_limit` values explicitly allowed by the UI).

---

## Summary of Probes Executed

All adversarial probe scripts were created and run inside isolated `mktemp -d` directories and removed immediately after execution (`rm -rf`). Zero repository files were modified.

### 1. `products/gatekeeper` — ALL PASSED

#### Input-Sensitivity & Real Delegation (all 5 wrapped packages)
- Baseline `release_pass` scenario: `status="ok"`, `decision="pass"`, all 5 wrapped packages present (`eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness`), deterministic functional outputs across repeated runs (only wall-clock `elapsed_ms` / per-eval `latency_ms` vary).
- **`eval-gate`**: `{"candidate_accuracy_shift": -0.5}` drops `exact_match_rate` from `1.0` to `0.47191`, flips `stages["eval-gate"]["decision"]` and overall `decision` to `"block"`.
- **`llm-judge-calib`**: `{"judge_score_bias": 3}` drops `judge_qwk` from `1.0` to `0.108` and flips `stages["llm-judge-calib"]["passed"]` to `False`.
- **`trace-replay-diff`**: `{"latency_multiplier": 3.0}` shifts `trace_p95_delta_ms` from `-6.3` to `458.7` and scales `p95_latency_ms`.
- **`drift-sentinel`**: `{"drift_shift": 300.0}` increases `latency_psi` from `0.0255` to `11.0523`, escalates `overall_status` to `"critical"`, and flips overall `decision` to `"block"`.
- **`redteam-harness`**: `{"redteam_force_breach": true}` flips `stages["redteam-harness"]["passed"]` to `False` (`policy_violation_rate = 0.3333`) and overall `decision` to `"block"`.

#### Malformed & Boundary HTTP API Probes (`ThreadingHTTPServer`)
- `GET /` → `200 text/html`, `GET /api/health` → `200` (`package_count: 5`), `POST /api/run` with `{}` and 0-byte body → `200`.
- Malformed JSON (`{not valid json`) → `400` valid JSON error.
- Non-dict JSON (`[]`, `"hello"`, `123`, `true`) → `400` valid JSON error.
- Unknown / empty / non-string `scenario_id` (`"does_not_exist"`, `123`, `""`) → `400` valid JSON error.
- Wrong paths (`GET /api/nonexistent`, `POST /api/unknown`) → `404` valid JSON error.
- Invalid numeric/type/OOB/NaN/Infinity overrides (`"abc"`, `true`, `-5.0`, `0`, `1.5` for int, `50000`, `["bad"]`, `NaN`, `Infinity`) → all `400` valid JSON error; server remained healthy afterward.
- CLI `--demo`, `--bench`, `--export-report` → exit code 0, valid JSON.

#### UI, Guardrails & Playwright Browser Probes
- Zero external CDN tags and zero `http(s)://` URLs in served HTML.
- Zero banned clichés in served HTML and `README.md`.
- All required `site/kit/tokens.css` variables (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`) plus `@media (prefers-color-scheme: dark)` and `[data-theme="dark"]` present.
- Playwright live checks:
  - Desktop (`1280x800`) light & dark: `scrollWidth == 1280`, 0 console errors, 0 page errors, 0 external requests, background switches `rgb(243, 237, 226)` ↔ `rgb(59, 47, 40)`.
  - Mobile (`390x844`) light & dark: `scrollWidth == 390`, 0 console errors, 0 page errors, 0 external requests.

---

### 2. `products/vericite` — 4 DEFECTS FOUND (BLOCKING)

#### Defect 1 (CRITICAL — Server Crash / Connection Drop): Unhandled `OverflowError` on `Infinity` numeric overrides
- **Repro**: `POST /api/run` with body `{"window_limit": Infinity}` (also affects `rrf_k`, `chunk_size`, `top_k`, `chunk_overlap`, `reserve_output`).
- **Root Cause**:
  - `products/vericite/src/vericite/engine.py:81-87` (`_as_positive_int`) calls `int(value)` without verifying `math.isfinite(value)`, raising `OverflowError: cannot convert float infinity to integer`.
  - `products/vericite/src/vericite/server.py:781` only catches `(ValueError, KeyError, TypeError)`, so the handler thread crashes with an unhandled traceback and closes the socket without an HTTP response.
- **Required Fix**: Check `math.isfinite(value)` in `_as_positive_int`, `_as_non_negative_float`, and inline integer coercions (`chunk_overlap`, `reserve_output`), raising `ValueError` for non-finite floats (`NaN`, `Infinity`, `-Infinity`).

#### Defect 2 (HIGH — Guardrail/Validation Bypass): `NaN` bypasses `_as_non_negative_float` and freshness gate
- **Repro**: `POST /api/run` with body `{"max_age_hours": NaN}`.
- **Observed**: Returns HTTP `200 OK` with `"decision": "pass"` and emits non-standard `NaN` in JSON output because `NaN < 0.0` evaluates to `False` in `products/vericite/src/vericite/engine.py:94` (`_as_non_negative_float`).
- **Required Fix**: Reject non-finite numbers (`not math.isfinite(fval)`) with `ValueError` in `_as_non_negative_float` (and pass `allow_nan=False` to `json.dumps` if desired, or reject `NaN`/`Infinity` on parse/validation).

#### Defect 3 (HIGH — Broken Feature / Multi-Chunk Failure): `chunk_size` override fails with `BudgetError: duplicate item_id`
- **Repro**: `VeriCiteEngine().run_workflow({"chunk_size": 80, "chunk_overlap": 10})` or `POST /api/run` with `{"chunk_size": 80, "chunk_overlap": 10}`.
- **Observed**: Fails with `context_budgeter.core.BudgetError: duplicate item_id: 'ret-S3'` (HTTP 400).
- **Root Cause**: In `products/vericite/src/vericite/engine.py:423-435`, when `chunk-provenance` splits a document into multiple chunks, all chunks from that document share the same `span_id` (e.g., `S3`), so `item_id = f"ret-{hit_info['span_id']}"` collides across chunks of the same document.
- **Required Fix**: Use a unique `item_id` per retrieved chunk (e.g., `f"ret-{hit_info['span_id']}-{rank_idx}"` or `f"ret-{chunk.chunk_id}"`) and ensure Stage 4 (`citation-verifier`) maps packed retrieval chunks cleanly without overwriting or duplicating `span_id`s.

#### Defect 4 (MEDIUM — Boundary Failure in UI-Allowed Range): Tight `window_limit` (64–120) crashes Stage 4 `verify_answer`
- **Repro**: `POST /api/run` with `{"window_limit": 64}` or `{"window_limit": 120}`. Note that VeriCite's own HTML UI sets `<input id="window-input" type="number" min="64" step="16" value="900">`.
- **Observed**: Returns HTTP `400` with `{"error": "spans must contain at least one SourceSpan."}` because `context-budgeter` evicts all retrieval items (`packed_spans == []`), and `products/vericite/src/vericite/engine.py:544` calls `citation_verifier.verify_answer(..., packed_spans, ...)` unconditionally.
- **Required Fix**: When `packed_spans` is empty after context budgeting (a valid tight-budget outcome), handle it gracefully in Stage 4 (e.g., record `total_claims`/`unsupported_count`/`grounded_ratio = 0.0` or pass a sentinel/empty handling) so the workflow returns HTTP `200` with `"decision": "block"` instead of erroring with 400.

#### Passing Checks on `products/vericite`
- Baseline `tenant_grounded_pass` deterministic and passing; `tenant_id`, `hybrid-rag-eval` (`rrf_k`/weights/query), `context-budgeter` (`window_limit=260`), `citation-verifier` (contradicted/ungrounded answer), and `lineage-guard` (`max_age_hours=0.01`) all genuinely delegate to their wrapped packages.
- Malformed JSON, non-dict JSON (`[]`, `"hello"`, `123`, `true`), unknown/empty/int `scenario_id`, 404 paths, negative/zero/string/bool overrides, bad timestamps, invalid `documents`, and CLI `--demo`/`--bench`/`--export-report` all passed.
- HTML guardrails (zero CDN, zero `http(s)://`, zero banned clichés in HTML & `README.md`, light/dark CSS tokens) and Playwright browser probes (`1280x800` & `390x844` in `light` & `dark`: 0 overflow, 0 console errors, 0 page errors, 0 external requests) all passed.
