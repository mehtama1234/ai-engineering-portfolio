# Worker Handoff — `worker_dataforge_fix` (Iteration 1 Fixes for `products/dataforge`)

## Summary of Changes

Applied all 4 targeted fixes to `products/dataforge` in response to Challenger 1 findings:

1. **`products/dataforge/src/dataforge/engine.py`**
   - Validated `scenario_id` is a string (when provided) in `get_scenario()`.
   - Validated all 5 nested config sections (`pref_audit_config`, `synth_filter_config`, `leakage_config`, `dpo_sim_config`, `ablation_config`) in `run_workflow()` right after `_deep_merge()` (before flat parameter overrides and before any `.get(...)` access), raising `ValueError(f"Section '{section_name}' must be a JSON object")` on `None` or non-dict values.
   - Validated `benchmark_item_scores` (dict or `None`), all 5 dataset list fields (`preference_pairs`, `synthetic_samples`, `corpus_docs`, `benchmark_docs`, `ablation_runs`), and element/metadata dict types across all 5 stage helpers (`_run_pref_pair_stage`, `_run_synth_filter_stage`, `_run_leakage_stage`, `_run_dpo_sim_stage`, `_run_ablation_stage`).

2. **`products/dataforge/src/dataforge/server.py`**
   - Kept `except (ValueError, KeyError, TypeError)` returning HTTP `400` JSON on `POST /api/run`.
   - Added negative `Content-Length` guard returning HTTP `400` JSON.
   - Added defensive `except Exception as exc:` fallback returning HTTP `500` JSON (`{"status": "error", "error": ...}`) so `POST /api/run` never drops the TCP connection with `RemoteDisconnected`.

3. **`products/dataforge/src/dataforge/cli.py`**
   - Wrapped `main()` execution in `try ... except (KeyError, ValueError) as exc:`, printing `dataforge error: {exc}` to `sys.stderr` and returning exit code `2` (no raw traceback on invalid `--scenario`).

4. **`products/dataforge/tests/test_dataforge.py`**
   - Added `test_http_null_and_non_dict_nested_sections_return_400_and_stay_healthy()` verifying `POST /api/run` with `{"pref_audit_config": null}`, `{"dpo_sim_config": "bad"}`, `{"leakage_config": null}`, `{"synth_filter_config": 123}`, `{"ablation_config": ["not", "a", "dict"]}`, and `{"pref_audit_config": null, "length_bias_threshold": 0.1}` returns HTTP `400` valid JSON instead of dropping the connection, and that `GET /api/health` + a subsequent valid `POST /api/run` succeed (`200` JSON).
   - Added `test_cli_invalid_scenario_exits_2_without_traceback()` verifying `--demo --scenario does_not_exist` exits with code `2`, emits no traceback, and prints the concise error to stderr.

## Verification Commands & Exact Outputs

All commands were executed from `/home/antigravity/mehtama1234/ai-engineering-portfolio` after the final edit:

1. `PYTHONPATH=products/dataforge/src pytest -q products/dataforge/tests`
   - Exit code: `0`
   - Output:
     ```text
     ..........                                                               [100%]
     10 passed in 8.41s
     ```

2. `pytest -q products/dataforge/tests`
   - Exit code: `0`
   - Output:
     ```text
     ..........                                                               [100%]
     10 passed in 8.12s
     ```

3. `PYTHONPATH=products/dataforge/src python3 -m dataforge.cli --demo`
   - Exit code: `0`
   - Output summary: Valid JSON (`"product": "dataforge"`, `"status": "ok"`, `"decision": "pass"`, all 5 stages executed cleanly, `"ablation_promoted_variants": ["dpo_debiased_v2", "ipo_kl_adaptive"]`).

4. `PYTHONPATH=products/dataforge/src python3 -m dataforge.cli --bench`
   - Exit code: `0`
   - Output summary: Valid JSON (`"product": "dataforge"`, `"status": "ok"`, `"elapsed_ms": 616.34`, `"packages_benchmarked": ["pref-pair-auditor", "dpo-rlhf-sim", "synth-data-filter", "leakage-detector", "ablation-ledger"]`).

## Files Modified
- `products/dataforge/src/dataforge/engine.py`
- `products/dataforge/src/dataforge/server.py`
- `products/dataforge/src/dataforge/cli.py`
- `products/dataforge/tests/test_dataforge.py`
- `.agents/teamwork/sub_orch_m2/worker_dataforge_fix/handoff.md`
