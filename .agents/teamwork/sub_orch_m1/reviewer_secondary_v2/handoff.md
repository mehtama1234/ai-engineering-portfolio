# Secondary Reviewer (Iteration 2) Handoff — Milestone M1

**Verdict: `APPROVE`**

## Scope Reviewed
Independent verification of Iteration 2 fixes and full `PROJECT.md` contract compliance across:
- `products/gatekeeper` (`eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness`)
- `products/vericite` (`hybrid-rag-eval`, `chunk-provenance`, `citation-verifier`, `context-budgeter`, `lineage-guard`)
- `products/agentbox` (`agent-policy-box`, `tool-contract-lint`, `idempotent-runner`, `mcp-perm-proxy`, `trajectory-scorer`)

---

## 1. `packages_benchmarked` Consistency (`int` `5`)
Verified across all 3 products in engine code, UI JS, tests, CLI `--bench`, and live `GET /api/bench`:
- **Gatekeeper**:
  - `products/gatekeeper/src/gatekeeper/engine.py:687`: `"packages_benchmarked": len(results)` (`int` `5`)
  - `products/gatekeeper/src/gatekeeper/server.py:579`: renders numeric `data.packages_benchmarked`
  - `products/gatekeeper/tests/test_gatekeeper.py:178,205,270`: asserts `== 5`
- **VeriCite**:
  - `products/vericite/src/vericite/engine.py:818`: `"packages_benchmarked": len(results)` (`int` `5`)
  - `products/vericite/src/vericite/server.py:642-645`: handles numeric `data.packages_benchmarked`
  - `products/vericite/tests/test_vericite.py:176-177,206,325`: asserts `isinstance(..., int)` and `== 5`
- **AgentBox**:
  - `products/agentbox/src/agentbox/engine.py:701`: `"packages_benchmarked": len(results)` (`int` `5`)
  - `products/agentbox/src/agentbox/server.py:541`: renders numeric `data.packages_benchmarked`
  - `products/agentbox/tests/test_agentbox.py:131-132,161-162,293-294`: asserts `type(...) is int` and `== 5`

---

## 2. Iteration 2 Fixes Verification
### `products/vericite`
- **NaN / Infinity / bool rejection**:
  - `products/vericite/src/vericite/engine.py:82-112`: `_as_positive_int`, `_as_non_negative_int`, `_as_non_negative_float` explicitly reject `bool`, non-finite floats (`math.isfinite`), non-integer floats (for int fields), and out-of-range values.
  - `products/vericite/src/vericite/server.py:766-779`: `json.loads(..., parse_constant=_reject_constant)` rejects `NaN`/`Infinity` at JSON parse time with HTTP `400`; `server.py:702` uses `allow_nan=False` on serialization; `server.py:790-792` catches `(ValueError, KeyError, TypeError, OverflowError)` and returns HTTP `400`.
- **Unique `item_id` per chunk**:
  - `products/vericite/src/vericite/engine.py:433-446`: assigns `item_id = f"ret-{hit_info['span_id']}-{rank_idx}"` per retrieved chunk, and merges packed chunks per `span_id` in `packed_by_span` (`engine.py:534-560`). Verified live with `chunk_size=30, chunk_overlap=5`: all `packed_item_ids` are unique.
- **Graceful empty `packed_spans` block**:
  - `products/vericite/src/vericite/engine.py:562-574, 608-612, 709-716`: sets `all_retrieval_evicted = len(packed_spans) == 0`, passes a sentinel `SourceSpan(doc_id="__evicted__", span_id="__evicted__", ...)` to `verify_answer` so it does not raise, reports `available_span_ids: []` and `all_retrieval_evicted: True`, and forces `decision = "block"`. Verified live with `{"window_limit": 16}` → HTTP `200`, `decision == "block"`, `all_retrieval_evicted is True`, `available_span_ids == []`.

### `products/agentbox`
- **`bool` / NaN / Infinity rejection**:
  - `products/agentbox/src/agentbox/engine.py:76-110`: `_parse_int_override` rejects `bool`, non-finite `float` (`math.isfinite`), non-integer `float`, string `"nan"`/`"inf"`/`"infinity"` variants, and values `< minimum`. Used across `max_calls`, `max_steps`, `transient_failures`, and `max_attempts` (`engine.py:167-196`).
  - `products/agentbox/src/agentbox/server.py:682-689`: catches `(ValueError, TypeError, KeyError, OverflowError)` and returns HTTP `400` with JSON error.
  - Verified live via `POST /api/run` with `max_calls: true`, `max_steps: false`, `max_calls: NaN`, `max_calls: Infinity`, `max_calls: "NaN"`, `max_calls: "Infinity"`, `transient_failures: true`, `max_attempts: 0` → all returned HTTP `400`.
- **Clean CLI error exit**:
  - `products/agentbox/src/agentbox/cli.py:81-100`: catches `ValueError` in both `--export-report` and `--demo`, writes structured JSON `{"error": ..., "status": "error"}` to `stderr`, and returns exit code `1`. Verified via subprocess for both flags with `--scenario nonexistent_xyz`.

---

## 3. `PROJECT.md` Contracts & Guardrails
- **Canonical layout**: All 3 products contain `README.md`, `pyproject.toml`, `data/sample_scenarios.json`, `src/<name>/{__init__,_bootstrap,engine,server,cli}.py`, and `tests/test_<name>.py`.
- **`pyproject.toml`**: All 3 specify `setuptools>=68`, `requires-python = ">=3.10"`, `dependencies = []`, and `[project.scripts]` `<name> = "<name>.cli:main"`.
- **`__init__.py` exports**: All 3 re-export `ProductEngine`, `<Name>Engine`, `run_demo`, `run_benchmark`, `create_server`, and `WRAPPED_PACKAGES`.
- **Zero external runtime dependencies**: AST import audit across all `src/` files in all 3 products confirmed `0` external imports (Python stdlib + wrapped local packages only).
- **Light/dark CSS tokens & zero CDN**: All 3 `server.py` UIs define all required `site/kit/tokens.css`-compatible tokens (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`), support `@media (prefers-color-scheme: dark)` and `[data-theme="dark"]`, have `0` hardcoded hex colors outside `:root`, and `0` external CDN URLs.
- **Zero banned clichés**: `0` occurrences of `revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, or `seamless` across all READMEs, source files, datasets, and `pyproject.toml` files (only present as test assertion constants inside `tests/test_*.py`).

---

## 4. Verification Command Outputs
1. **Pytest suite**:
   ```text
   $ pytest -q products/gatekeeper/tests products/vericite/tests products/agentbox/tests
   ........................                                                 [100%]
   24 passed in 6.90s
   ```
2. **Static guardrails, CLI (`--demo`, `--bench`, `--export-report`, error exit), and live HTTP + Iteration 2 adversarial suite**:
   ```text
   1. CLICHE_CHECK (README/src/data/pyproject): PASS (0 hits)
   2. CDN_AND_CSS_TOKENS_CHECK: PASS (all 3 products)
   3. CLI_CHECKS (--demo, --bench, --export-report, agentbox error exit): PASS
   4. LIVE_HTTP_AND_ITER2_ADVERSARIAL_CHECKS: PASS (all 3 products)
   ```
3. **AST stdlib-only import audit & direct Python API validation**:
   ```text
   STDLIB_ONLY_IMPORTS: PASS (0 external imports)
   DIRECT_PYTHON_API_VALIDATION: PASS
   ```
