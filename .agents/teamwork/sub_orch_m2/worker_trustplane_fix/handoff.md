# Handoff: `worker_trustplane_fix`

## Summary of Changes
Applied all targeted fixes to `products/trustplane` addressing Iteration 1 Challenger findings:

1. **`products/trustplane/src/trustplane/engine.py`**
   - **PII Block Policy-Bypass Fix**: Updated `TrustPlaneEngine.run_workflow()` to compare `str(stage_pii["decision"]).lower() in ("block", "blocked")`, ensuring uppercase `"BLOCKED"` from `pii-redaction-gate` appends `"pii_gate_blocked"` to `block_reasons` and sets top-level `decision == "block"`.
   - **Stage Decision Case Normalization**: Also normalized `stage_prompt["verdict"]` (`in ("block", "blocked")` / `in ("warn", "warning")`) and `stage_clinical["final_state"]` (`== "rejected"`) with `.lower()` for consistency.
   - **Nested Section Dict Validation**: Added explicit validation in `run_workflow()` checking that every nested config section (`prompt`, `pii`, `model_card`, `policy_evidence`, `incident`, `clinical_hitl`, `consent`, `safety_case`, `triage_abstention`, `audit_pack`, plus `policy` if present) is an `isinstance(..., dict)` before calling `.get(...)`, raising `ValueError(f"Section '{section_name}' must be a JSON object")` otherwise.

2. **`products/trustplane/src/trustplane/server.py`**
   - Retained `except (ValueError, KeyError, TypeError)` returning HTTP `400` JSON on `POST /api/run`.
   - Added a defensive `except Exception as exc:` fallback returning HTTP `500` JSON (`{"status": "error", "error": ...}`) so unexpected exceptions never drop the TCP socket (`RemoteDisconnected`).

3. **`products/trustplane/src/trustplane/cli.py`**
   - Wrapped CLI workflow execution in `try ... except (KeyError, ValueError) as exc:` in `main()`, printing a concise error message to `sys.stderr` and returning exit code `2` with no raw traceback.

4. **`products/trustplane/tests/test_trustplane.py`**
   - Added `test_pii_gate_blocked_propagates_to_top_level_block` verifying `decision == "block"` and `"pii_gate_blocked" in summary["block_reasons"]` for the exact Challenger repro payload.
   - Added parametrized `test_http_post_run_rejects_null_or_non_dict_sections_with_400_json` covering `{"prompt": None}`, `{"prompt": "raw"}`, `{"pii": None}`, `{"consent": "bad"}`, `{"policy_evidence": None}`, and `{"audit_pack": "bad"}` returning HTTP `400` valid JSON.
   - Added `test_cli_invalid_scenario_returns_exit_code_2` verifying clean stderr and exit code `2`.

## Verification Commands & Exact Outputs
Executed from `/home/antigravity/mehtama1234/ai-engineering-portfolio` after final edit:

1. `PYTHONPATH=products/trustplane/src pytest -q products/trustplane/tests`
   - Exit code: `0`
   - Output:
     ```text
     ................                                                         [100%]
     16 passed in 11.55s
     ```

2. `pytest -q products/trustplane/tests`
   - Exit code: `0`
   - Output:
     ```text
     ................                                                         [100%]
     16 passed in 11.45s
     ```

3. `PYTHONPATH=products/trustplane/src python3 -m trustplane.cli --demo`
   - Exit code: `0`
   - Valid JSON output with `"product": "trustplane"`, `"status": "ok"`, `"scenario_id": "compliant_clinical_release"`, `"decision": "pass"`, `"packages_executed": 10`, all 10 stage dicts populated, `"audit_cfr11_valid": true`.

4. `PYTHONPATH=products/trustplane/src python3 -m trustplane.cli --bench`
   - Exit code: `0`
   - Valid JSON output benchmarking all 10 wrapped packages (`prompt-inject-shield`, `pii-redaction-gate`, `model-card-auditor`, `policy-as-tests`, `incident-runbook-gen`, `clinical-hitl-gate`, `consent-lineage-kit`, `safety-case-builder`, `regulated-audit-pack`, `triage-abstention-lab`).

5. `PYTHONPATH=products/trustplane/src python3 -m trustplane.cli --demo --scenario does_not_exist; echo "EXIT=$?"`
   - Output:
     ```text
     trustplane: error: Unknown scenario_id 'does_not_exist'. Valid options: ['compliant_clinical_release', 'adversarial_injection_pii_block', 'clinical_escalation_rtbf_incident']
     EXIT=2
     ```
