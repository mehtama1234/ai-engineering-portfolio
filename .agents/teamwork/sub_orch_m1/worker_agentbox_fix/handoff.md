# Worker Handoff — `worker_agentbox_fix` (`products/agentbox`)

## Summary of Fixes Applied

1. **`packages_benchmarked` contract fix (`reviewer_primary` — BLOCKING)**:
   - `products/agentbox/src/agentbox/engine.py`: Updated `AgentBoxEngine.run_benchmark()` to return `"packages_benchmarked": len(results)` (`int` `5`), while preserving `"wrapped_packages": list(self.wrapped_packages)` and `"package_count": len(results)`.
   - `products/agentbox/src/agentbox/server.py`: Updated the `runBench()` UI status line to render `(data.packages_benchmarked ?? data.package_count ?? 0)` cleanly as an integer.
   - `products/agentbox/tests/test_agentbox.py`: Added strict assertions `type(...["packages_benchmarked"]) is int` and `...["packages_benchmarked"] == 5` across unit (`run_benchmark()`), CLI (`--bench`), and HTTP (`GET /api/bench`) tests.

2. **Numeric override hardening & CLI error handling (`challenger_2` polish)**:
   - `products/agentbox/src/agentbox/engine.py`: Added `_parse_int_override(name, value, *, minimum)` and applied it to `max_calls`, `max_steps`, `transient_failures`, and `max_attempts`. Explicitly rejects `bool` (`True`/`False`), `NaN`, `+Infinity`, `-Infinity`, non-integer floats, and non-numeric values with `ValueError`.
   - `products/agentbox/src/agentbox/server.py`: Extended `POST /api/run` exception handling to catch `(ValueError, TypeError, KeyError, OverflowError)` and return HTTP `400` with structured error JSON.
   - `products/agentbox/src/agentbox/cli.py`: Caught `ValueError` in `--demo` and `--export-report` branches, printing structured JSON `{"status": "error", "error": ...}` to `stderr` and returning exit code `1` without raw tracebacks.

3. **Regression tests (`products/agentbox/tests/test_agentbox.py`)**:
   - Added `test_numeric_override_hardening_rejects_bool_nan_and_infinity()` verifying `ValueError` on `True`, `False`, `NaN`, `+Inf`, `-Inf`, `"NaN"`, `"Infinity"`, `"-Infinity"` for `max_calls` and `transient_failures`.
   - Added HTTP `POST /api/run` regression checks verifying HTTP `400` JSON errors for `true`, `false`, `Infinity`, `-Infinity`, and `NaN` payloads on `max_calls` and `transient_failures`.
   - Added CLI regression check for `--demo --scenario nonexistent_scenario` returning exit code `1` with JSON error on `stderr` and empty `stdout`.

## Files Modified (Strictly Within Exclusive Ownership)
- `products/agentbox/src/agentbox/engine.py`
- `products/agentbox/src/agentbox/server.py`
- `products/agentbox/src/agentbox/cli.py`
- `products/agentbox/tests/test_agentbox.py`
- `.agents/teamwork/sub_orch_m1/worker_agentbox_fix/handoff.md`

## Verification Evidence (Exact Commands & Outputs)

All commands executed from `/home/antigravity/mehtama1234/ai-engineering-portfolio` after final edits:

1. `PYTHONPATH=products/agentbox/src pytest -q products/agentbox/tests`
   ```text
   .......                                                                  [100%]
   7 passed in 1.32s
   ```
   (exit code `0`)

2. `pytest -q products/agentbox/tests`
   ```text
   .......                                                                  [100%]
   7 passed in 1.31s
   ```
   (exit code `0`)

3. `PYTHONPATH=products/agentbox/src python3 -m agentbox.cli --demo`
   - Verified valid JSON output (`exit 0`): `product= agentbox status= ok decision= pass stages= 5`

4. `PYTHONPATH=products/agentbox/src python3 -m agentbox.cli --bench`
   - Verified valid JSON output (`exit 0`): `product= agentbox packages_benchmarked= 5 type= int elapsed_ms= 299.146`

5. `PYTHONPATH=products/agentbox/src python3 -m agentbox.cli --export-report /tmp/agentbox_fix_report.json && rm -f /tmp/agentbox_fix_report.json`
   ```text
   {"decision": "pass", "exported": "/tmp/agentbox_fix_report.json"}
   ```
   (exit code `0`)

6. `PYTHONPATH=products/agentbox/src python3 -m agentbox.cli --demo --scenario __nonexistent__`
   ```text
   {"error": "Unknown scenario_id '__nonexistent__'. Available: ['bounded_deploy_pass', 'retry_escalation_warn', 'policy_firewall_block']", "status": "error"}
   EXIT=1
   ```
