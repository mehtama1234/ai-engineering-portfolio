# Handoff — `worker_vericite_fix`

## Summary of Fixes Applied (All 5 Issues Resolved)

Only files inside `products/vericite/**` and this handoff file were modified.

1. **`packages_benchmarked` type (`reviewer_primary`)**:
   - `products/vericite/src/vericite/engine.py`: `run_benchmark()` now returns `"packages_benchmarked": len(results)` (`int` `5`) alongside `"wrapped_packages": list(self.wrapped_packages)`.
   - `products/vericite/src/vericite/server.py`: Updated the UI benchmark JS handler to read `data.packages_benchmarked` directly when it is a number (instead of `.length`).
   - `products/vericite/tests/test_vericite.py`: Updated all 3 benchmark assertions (`run_benchmark()`, CLI `--bench`, `GET /api/bench`) to assert `packages_benchmarked == 5` (`int`) and `set(results.keys()) == set(WRAPPED_PACKAGES)`.

2. **`Infinity` / `NaN` / `OverflowError` validation (`challenger_1` Defects 1 & 2)**:
   - `products/vericite/src/vericite/engine.py`: Added `import math`, hardened `_as_positive_int`, added `_as_non_negative_int` (used for `chunk_overlap` and `reserve_output`), and hardened `_as_non_negative_float` to reject `bool`, `NaN`, `+/-Infinity`, and non-integer floats for integer fields with `ValueError`.
   - `products/vericite/src/vericite/server.py`: Added `parse_constant` rejection in `POST /api/run` JSON parsing, caught `(ValueError, KeyError, TypeError, OverflowError)` returning HTTP `400` JSON, and enabled `allow_nan=False` in `_send_json`.

3. **Duplicate `item_id` on `chunk_size` override (`challenger_1` Defect 3)**:
   - `products/vericite/src/vericite/engine.py`: Changed retrieval `ContextItem.item_id` to `f"ret-{hit_info['span_id']}-{rank_idx}"` so multi-chunk splits of the same document never collide in `context-budgeter`.
   - Aggregated packed chunks sharing the same `span_id` into a single `SourceSpan` in Stage 4 (`citation-verifier`) so `verify_answer()` never raises `Duplicate SourceSpan.span_id` and can match claims across all packed chunks of that span.

4. **Tight `window_limit` evicting all retrieval spans (`challenger_1` Defect 4)**:
   - `products/vericite/src/vericite/engine.py`: When `packed_spans` is empty after context budgeting (e.g., `window_limit=64` or `120`), Stage 4 passes a sentinel `SourceSpan(doc_id="__evicted__", span_id="__evicted__", ...)` to `citation_verifier.verify_answer()`, records `"available_span_ids": []` and `"all_retrieval_evicted": True`, reports `grounded_ratio == 0.0`, and sets overall `decision = "block"` with `status = "ok"` (HTTP `200`).

5. **Regression Tests**:
   - `products/vericite/tests/test_vericite.py`: Added `test_adversarial_regressions_engine` and HTTP `POST /api/run` regression assertions covering `Infinity`, `-Infinity`, `NaN`, `bool`, `100.5`, `chunk_size=80` + `chunk_overlap=10`, `window_limit=64` & `120`, and `packages_benchmarked == 5`.

## Verification Commands & Exact Outputs

Executed from `/home/antigravity/mehtama1234/ai-engineering-portfolio`:

1. `PYTHONPATH=products/vericite/src pytest -q products/vericite/tests`
   ```text
   ........                                                                 [100%]
   8 passed in 2.13s
   ```
2. `pytest -q products/vericite/tests`
   ```text
   ........                                                                 [100%]
   8 passed in 1.23s
   ```
3. `PYTHONPATH=products/vericite/src python3 -m vericite.cli --demo`
   ```text
   DEMO: vericite ok pass stages= 5
   ```
4. `PYTHONPATH=products/vericite/src python3 -m vericite.cli --bench`
   ```text
   BENCH: vericite ok packages_benchmarked= 5 int elapsed_ms= 133.004
   ```
5. `PYTHONPATH=products/vericite/src python3 -m vericite.cli --export-report /tmp/vericite_fix_report.json && rm -f /tmp/vericite_fix_report.json`
   ```text
   {"exported": "/tmp/vericite_fix_report.json", "decision": "pass"}
   ```
