# Worker Handoff: `worker_inferlens_fix`

## Summary of Fixes Applied
All four targeted Iteration 1 Challenger fixes were applied strictly inside `products/inferlens/`:

1. **`products/inferlens/src/inferlens/engine.py`**:
   - Added `_require_dict(value: Any, name: str) -> dict[str, Any]`, raising `ValueError(f"Section '{name}' must be a JSON object")` whenever a nested config section is `None` or a non-dict.
   - Validated all 5 top-level nested sections (`kv_cache`, `batch_slo`, `quantization`, `routing`, `cost_model`) plus nested `routing.fault_window` in `ProductEngine._resolve_scenario()` before applying convenience overrides or invoking stage methods.
   - Added defense-in-depth `_require_dict(...)` checks at the entry of `_run_kv_stage`, `_run_batch_slo_stage`, `_run_quant_stage`, `_run_routing_stage` (including `routing.fault_window`), and `_run_cost_stage`.

2. **`products/inferlens/src/inferlens/server.py`**:
   - Preserved `except (ValueError, KeyError, TypeError)` returning HTTP `400` JSON in `POST /api/run`.
   - Added defensive `except Exception as exc:` fallback returning HTTP `500` JSON (`{"status": "error", "error": f"Internal server error: {exc}"}`) so `POST /api/run` never drops the TCP connection with `RemoteDisconnected`.

3. **`products/inferlens/src/inferlens/cli.py`**:
   - Wrapped `engine.run_benchmark()` / `engine.run_demo(scenario_id=args.scenario)` in `try ... except (KeyError, ValueError) as exc:` in `main()`, printing `Error: {exc}` to `sys.stderr` and returning exit code `2` with no raw traceback.

4. **`products/inferlens/tests/test_inferlens.py`**:
   - Added `test_engine_rejects_null_and_non_dict_nested_sections` (12 parametrized cases covering `routing`, `kv_cache`, `batch_slo`, `quantization`, `cost_model`, and `routing.fault_window`).
   - Added `test_http_server_rejects_null_and_non_dict_nested_sections_and_stays_healthy` proving `POST /api/run` returns HTTP `400` valid JSON for `{"routing": null}`, `{"routing": "not_a_dict"}`, and all other malformed nested sections, followed by `GET /api/health` (`200`) and valid `POST /api/run` (`200`).
   - Added `test_cli_invalid_scenario_returns_exit_code_2_without_traceback`.

## Verification Commands & Exact Outputs
Executed from `/home/antigravity/mehtama1234/ai-engineering-portfolio` after the final edit:

### 1. `PYTHONPATH=products/inferlens/src pytest -q products/inferlens/tests`
```text
Exit code: 0
....................                                                     [100%]
20 passed in 7.05s
```

### 2. `pytest -q products/inferlens/tests`
```text
Exit code: 0
....................                                                     [100%]
20 passed in 6.22s
```

### 3. `PYTHONPATH=products/inferlens/src python3 -m inferlens.cli --demo`
```text
Exit code: 0
Valid JSON emitted to stdout (scenario: high_throughput_latency, 5 stages, summary.decision: "warn", kv_per_rank_gib: 1.894531, selected_quant_config: "INT4", monthly_self_hosted_cost_usd: 84418.35).
```

### 4. `PYTHONPATH=products/inferlens/src python3 -m inferlens.cli --bench`
```text
Exit code: 0
Valid JSON emitted to stdout (5 packages benchmarked + end_to_end_workflow: scenario_id="high_throughput_latency", decision="warn", elapsed_ms=195.656).
```
