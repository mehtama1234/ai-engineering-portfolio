# Adversarial QA Challenger Report — `challenger_1_v2` (Iteration 2, M1: `vericite` & `gatekeeper`)

## Explicit Verdict: **APPROVE**

- **`products/vericite`**: **APPROVE** — All 4 previously failing blocking defects from `challenger_1` are completely resolved, and all additional boundary, delegation, CLI, guardrail, and Playwright browser probes passed cleanly.
- **`products/gatekeeper`**: **APPROVE** — All regression, boundary, non-finite/bool/malformed JSON, CLI, guardrail, and Playwright browser probes passed cleanly.

All adversarial probe scripts were created and executed inside isolated `mktemp -d` directories and removed via `trap 'rm -rf "$TMPDIR"' EXIT` before reporting. Zero repository files were modified.

---

## 1. Verification of All 4 Previously Failing `vericite` Defects

1. **Defect 1 (`Infinity` / `-Infinity` server crash / `OverflowError`) — FIXED & VERIFIED**
   - `POST /api/run` with `{"window_limit": Infinity}`, `{"window_limit": -Infinity}`, `{"rrf_k": Infinity}`, `{"chunk_size": Infinity}`, `{"chunk_overlap": Infinity}`, `{"reserve_output": Infinity}`, `{"top_k": Infinity}`, `{"max_age_hours": Infinity}`, `{"dense_weight": -Infinity}` all returned HTTP `400` with strict valid JSON `{"error": ...}` (no `OverflowError`, no dropped sockets).
   - Direct `VeriCiteEngine().run_workflow(...)` calls with `float("inf")`, `float("-inf")`, and `float("nan")` across integer and float overrides all raised `ValueError` cleanly via `math.isfinite` checks in `_as_positive_int`, `_as_non_negative_int`, and `_as_non_negative_float`.

2. **Defect 2 (`max_age_hours: NaN` freshness-gate bypass & non-standard JSON) — FIXED & VERIFIED**
   - `POST /api/run` with `{"max_age_hours": NaN}`, `{"bm25_weight": NaN}`, `{"min_token_coverage": NaN}`, and `{"max_upstream_age_hours": NaN}` all returned HTTP `400` with strict valid JSON (`parse_constant` rejection in `server.py` + `math.isfinite` validation in `engine.py`).
   - Direct engine call `VeriCiteEngine().run_workflow({"max_age_hours": float("nan")})` raised `ValueError`.

3. **Defect 3 (`chunk_size` override `BudgetError: duplicate item_id`) — FIXED & VERIFIED**
   - `POST /api/run` with `{"chunk_size": 80, "chunk_overlap": 10}`, `{"chunk_size": 50, "chunk_overlap": 10}`, and `{"chunk_size": 40, "chunk_overlap": 0}` all returned HTTP `200` with `status="ok"`, all 5 stages populated, unique `packed_item_ids` (`ret-<span_id>-<rank>`), and zero `BudgetError` collisions.

4. **Defect 4 (Tight `window_limit` Stage 4 `verify_answer` crash) — FIXED & VERIFIED**
   - `POST /api/run` with `{"window_limit": 64}`, `{"window_limit": 120}`, and `{"window_limit": 32}` all returned HTTP `200` with `status="ok"` and graceful `"decision": "block"` (zero `ValueError: spans must contain at least one SourceSpan`).
   - Extreme `{"window_limit": 1}` (< 12-token framing overhead) returned HTTP `400` cleanly with `{"error": "available_budget (-11) is negative; reduce reserve_output or framing_overhead"}`.

---

## 2. Additional Adversarial & Guardrail Probes (`vericite` & `gatekeeper`)

- **Boolean-as-number rejection**: `True` and `False` rejected with HTTP `400` on all numeric fields for both `vericite` (`window_limit`, `chunk_size`, `chunk_overlap`, `top_k`, `rrf_k`, `reserve_output`, `max_age_hours`, `bm25_weight`, `dense_weight`, `min_token_coverage`, `max_upstream_age_hours`) and `gatekeeper` (`latency_multiplier`, `judge_score_bias`, `candidate_accuracy_shift`, `drift_shift`).
- **`chunk_overlap >= chunk_size` handling**: `{"chunk_size": 80, "chunk_overlap": 80}` and `{"chunk_size": 80, "chunk_overlap": 90}` are safely clamped to `max(0, chunk_size - 1)` in `vericite/engine.py` and complete cleanly with HTTP `200` (zero infinite loops or crashes). Negative `chunk_overlap: -1` returns HTTP `400`.
- **Empty strings, invalid timestamps & unknown scenarios**:
  - Empty `scenario_id`, unknown `scenario_id`, non-string `scenario_id` (`123`) → HTTP `400` on both `vericite` and `gatekeeper`.
  - Empty `tenant_id`, `query_text`, `candidate_answer`, `evaluated_at`, invalid ISO-8601 `evaluated_at`, invalid `chunk_strategy`, OOB `min_token_coverage` (`1.5`, `-0.1`), empty/invalid `documents`, zero fusion weights (`bm25_weight=0, dense_weight=0`) → HTTP `400` on `vericite`.
  - Malformed JSON, invalid UTF-8 bytes, and non-dict JSON (`[]`, `"str"`, `123`, `true`, `null`) → HTTP `400` on both servers; unknown GET/POST routes → HTTP `404`.
- **Benchmark & Health endpoints**:
  - `GET /api/bench` returned HTTP `200` with `packages_benchmarked == 5` on both `vericite` and `gatekeeper`.
  - `GET /api/health` returned HTTP `200` with `package_count == 5` on both `vericite` and `gatekeeper`.
- **Genuine delegation to all 5 wrapped packages (`vericite`)**:
  - Verified input perturbations genuinely alter outputs of `chunk-provenance`, `hybrid-rag-eval`, `context-budgeter`, `citation-verifier`, and `lineage-guard`.
- **CLI probes**:
  - `python3 -m vericite.cli --demo/--bench` and `python3 -m gatekeeper.cli --demo/--bench` exited `0` with valid JSON.
- **HTML guardrails & Playwright (`1280x800` desktop & `390x844` mobile, `light` & `dark`)**:
  - Both `vericite` and `gatekeeper` include all 11 required `site/kit/tokens.css` variables, `@media (prefers-color-scheme: dark)` + `[data-theme="dark"]`, zero external CDN `<link>`/`<script>`/`<img>` URLs, and zero banned clichés in HTML and `README.md`.
  - Playwright live browser checks on both products across desktop (`1280x800`) and mobile (`390x844`) in `light` and `dark` color schemes: 0 horizontal overflow (`scrollWidth <= clientWidth`), 0 console errors, 0 page errors, 0 external requests.
- **Product test suites**:
  - `pytest -q products/vericite products/gatekeeper` → **17 passed in 3.12s**.
