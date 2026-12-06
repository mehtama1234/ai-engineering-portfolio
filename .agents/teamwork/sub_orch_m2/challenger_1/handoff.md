# Challenger 1 (Engines & APIs) Adversarial Verification Report — Milestone M2

**Verdict: `REJECT`**

## Summary
Executed isolated adversarial probes (created in fresh `mktemp -d` directories and deleted on exit; zero repository files modified) across all three M2 products (`products/inferlens`, `products/trustplane`, `products/dataforge`).

While real package delegation (all 20/20 packages verified in `sys.modules` from `packages/<slug>/src`), mathematical/logical sensitivity, standard HTTP malformed-body handling, and 8× concurrency all passed, adversarial probing uncovered **two concrete defects** that require fixes before approval:

1. **Critical Logic/Policy-Bypass Bug in `trustplane` (`products/trustplane/src/trustplane/engine.py:672`)**:
   - `pii_redaction_gate` returns `report.decision.value == "BLOCKED"` (uppercase), but `TrustPlaneEngine.run_workflow()` checks `if stage_pii["decision"] == "block":`.
   - Because `"BLOCKED" != "block"`, a PII block condition **never** triggers `"pii_gate_blocked"` or top-level `decision == "block"`; it silently downgrades to `"warn"` (`warn_reasons = ["pii_redacted"]`).
   - **Repro**: `TrustPlaneEngine().run_workflow({"scenario_id": "compliant_clinical_release", "prompt": {"text": "Patient contact SSN 123-45-6789 for billing."}, "pii": {"mode": "pseudonymize", "block_on_types": ["SSN"]}})` -> `stages.pii_redaction_gate.decision == "BLOCKED"`, yet `decision == "warn"` and `block_reasons == []`.
   - **Fix**: Check `str(stage_pii["decision"]).lower() in ("block", "blocked")` (line 672).

2. **Unhandled `AttributeError` / HTTP Connection Drop on `null` or Non-Dict Nested Section Overrides (All 3 Products)**:
   - Sending valid JSON where a nested config section is `null` or a non-dict string (e.g., `{"routing": null}`, `{"prompt": null}`, `{"prompt": "raw"}`, `{"pref_audit_config": null}`) bypasses `_deep_merge` type assumptions and raises `AttributeError: 'NoneType' object has no attribute 'get'` (or `'str' object has no attribute 'get'`).
   - Because `server.py` only catches `(ValueError, KeyError, TypeError)`, `ThreadingHTTPServer` emits a full stderr traceback and **closes the TCP socket with no HTTP response** (`RemoteDisconnected`) instead of returning HTTP 400 JSON.
   - **Affected endpoints/sections**:
     - `inferlens` (`products/inferlens/src/inferlens/engine.py` + `server.py`): `routing` (`null` / `"not_a_dict"`).
     - `trustplane` (`products/trustplane/src/trustplane/engine.py` + `server.py`): `prompt`, `pii`, `clinical_hitl`, `consent`, `safety_case`, `triage_abstention` (`null` / `"not_a_dict"`).
     - `dataforge` (`products/dataforge/src/dataforge/engine.py` + `server.py`): `pref_audit_config`, `synth_filter_config`, `leakage_config`, `dpo_sim_config`, `ablation_config` (`null` / `"not_a_dict"`).
   - **Fix**: Validate in each `engine.py` that every expected dict section is an `isinstance(..., dict)` (raising `ValueError(f"Section '{key}' must be a JSON object")`), and add a defensive catch in `server.py` so unexpected errors still return clean JSON rather than dropping connections.

---

## Detailed Probe Results

### 1. Real Package Loading (`sys.modules` from `packages/<slug>/src`) — PASS (20/20)
Verified in fresh isolated subprocesses during `run_workflow()` and `run_benchmark()`:
- **`inferlens`**: 5/5 loaded from `packages/<slug>/src` (`kv-cache-planner`, `batch-slo-sim`, `quant-tradeoff-lab`, `routing-fallback-sim`, `serving-cost-model`).
- **`trustplane`**: 10/10 loaded from `packages/<slug>/src` (`prompt-inject-shield`, `pii-redaction-gate`, `model-card-auditor`, `policy-as-tests`, `incident-runbook-gen`, `clinical-hitl-gate`, `consent-lineage-kit`, `safety-case-builder`, `regulated-audit-pack`, `triage-abstention-lab`).
- **`dataforge`**: 5/5 loaded from `packages/<slug>/src` (`pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger`).

### 2. Real Delegation & Parameter Sensitivity — PASS (with PII-block bug above)
- **`inferlens`**:
  - All 3 sample scenarios executed (`high_throughput_latency`: `warn`, `long_context_memory_bound`: `block`, `cost_optimized_resilient`: `warn`).
  - `batch_size` 4 → 64 increased KV memory from `0.039062 GiB` → `0.332031 GiB`.
  - `prompt_tokens` 512 → 8192 increased KV memory from `0.039062 GiB` → `1.210938 GiB`.
  - `precision` `fp16` → `fp8` halved KV memory (`2.539062 GiB` → `1.269531 GiB`).
  - `hourly_gpu_cost_usd` \$1 → \$10 increased monthly self-hosted cost from `\$26,732.95` → `\$257,474.53`.
  - `arrival_rate_rps` 1 → 40 increased colocated TTFT p95 from `83.482 ms` → `4434.538 ms`.
- **`trustplane`**:
  - All 3 sample scenarios executed (`compliant_clinical_release`: `pass`, `adversarial_injection_pii_block`: `block`, `clinical_escalation_rtbf_incident`: `warn`).
  - Prompt injection attack raised `risk_score` `0.0` → `92.75` (`allow` → `block`) and overall decision `block`.
  - Consent revocation raised `rtbf_tainted_count` `0` → `3`.
  - Safety case orphan claim injection raised `orphan_claim_count` `0` → `2`.
  - **FAIL**: PII SSN injection with `block_on_types: ["SSN"]` correctly matched 3 PII entities and returned `stages.pii_redaction_gate.decision == "BLOCKED"`, but top-level `trustplane` decision silently downgraded to `"warn"` due to `"BLOCKED" != "block"` at `engine.py:672`.
- **`dataforge`**:
  - All 3 sample scenarios executed (`clean_release_candidate`: `pass`, `contaminated_length_biased_corpus`: `block`, `aggressive_kl_collapse_ablation`: `warn`).
  - Injecting exact benchmark text into `corpus_docs` raised `leakage_max_contamination_rate` `0.0` → `0.25` and flipped decision to `block`.
  - Injecting verbose chosen pairs raised `pref_longer_chosen_rate` `0.3333` → `1.0`.
  - Mutating DPO `landscape`/`beta`/`learning_rate` changed algorithm dynamics outputs.

### 3. Edge Cases, HTTP Error Handling & Concurrency — PARTIAL FAIL
- **Passed across all 3 products**:
  - Direct engine unknown `scenario_id` and non-dict payload → `ValueError`.
  - HTTP `GET /api/nope` & `POST /api/nope` → `404` JSON.
  - HTTP malformed JSON, `[1,2,3]`, `"hello"`, invalid UTF-8, unknown `scenario_id` → `400` JSON.
  - HTTP empty body & `{}` → `200` JSON.
  - Boundary numeric/enum errors (`batch_size: 0/-5/True`, `precision: "fp999"`, `sequence_lengths: []`, `n_cases: 0`, `confidence: -0.5`, `preference_pairs: []`, `num_steps: 0`, etc.) → `400` JSON.
  - Post-adversarial `GET /api/health` → `200` JSON; 8× concurrent `POST /api/run` → `8/8` `200` JSON.
- **Failed**:
  - `null` / non-dict nested section overrides caused unhandled `AttributeError` connection drops (`RemoteDisconnected`) across `inferlens` (`routing`), `trustplane` (`prompt`, `pii`, `clinical_hitl`, `consent`, `safety_case`, `triage_abstention`), and `dataforge` (`pref_audit_config`, `synth_filter_config`, `leakage_config`, `dpo_sim_config`, `ablation_config`).

---

## Required Fixes for Re-Verification
1. `products/trustplane/src/trustplane/engine.py:672`: Fix PII block check to handle uppercase `"BLOCKED"` (e.g., `if str(stage_pii["decision"]).lower() in ("block", "blocked"):`).
2. `products/inferlens/src/inferlens/engine.py`, `products/trustplane/src/trustplane/engine.py`, `products/dataforge/src/dataforge/engine.py`: Validate that all nested config sections are `dict` before `.get(...)` access (raising `ValueError` otherwise).
3. `products/inferlens/src/inferlens/server.py`, `products/trustplane/src/trustplane/server.py`, `products/dataforge/src/dataforge/server.py`: Ensure `POST /api/run` never drops the connection with an unhandled traceback on malformed input.
