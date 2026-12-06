# Worker Handoff — `worker_pilotpulse_fix` (`products/pilotpulse` Iteration 2 Fix)

## Summary of Changes

All edits were strictly confined to `products/pilotpulse/**`:

1. **`products/pilotpulse/src/pilotpulse/engine.py` (line 391)**:
   - Replaced dead-code `or sprt_verdict == "fail"` with `or sprt_verdict == "accept_h1"` in `ProductEngine.run_workflow` so that failing SPRT canaries (`rollout_gatekeeper.BernoulliSPRT` verdict `"accept_h1"`) properly set `decision = "block"`.
   - Verified no other lines in `engine.py` reference `"fail"` for `sprt_verdict`.

2. **`products/pilotpulse/src/pilotpulse/server.py` (line 669)**:
   - Changed `if not raw_body.strip():` to `if not raw_body:` in `PilotPulseHandler.do_POST`.
   - Zero-length empty bodies (`b""`) continue to run the default scenario (`HTTP 200`).
   - Whitespace-only non-empty bodies (`b"   "`) now fall into JSON parsing and return `HTTP 400` JSON (`{"status": "error", "error": "Invalid JSON body: ..."}`).
   - Non-object JSON payloads (`null`, `[]`, `"bad"`) continue to return `HTTP 400` JSON (`{"status": "error", "error": "Request body must be a JSON object"}`).

3. **`products/pilotpulse/tests/test_pilotpulse.py`**:
   - Added `test_sprt_only_accept_h1_blocks_decision`: verifies `{"scenario_id": "claims-triage-ready", "rollout": {"sprt": {"trials": 600, "events": 45}}}` returns `sprt_verdict == "accept_h1"` and `decision == "block"`.
   - Added `test_http_post_run_rejects_whitespace_and_null_bodies`: verifies `POST /api/run` returns `HTTP 200` for `b""` and `HTTP 400` JSON (`status == "error"`) for both `b"   "` and `b"null"`.

## Verification Commands & Outputs

Executed from `/home/antigravity/mehtama1234/ai-engineering-portfolio` after final edits:

### 1. Pytest Suite
```bash
PYTHONPATH=products/pilotpulse/src pytest -q products/pilotpulse/tests
```
Exit code: `0`
```text
..........                                                               [100%]
10 passed in 3.03s
```

### 2. CLI `--demo`
```bash
PYTHONPATH=products/pilotpulse/src python3 -m pilotpulse.cli --demo
```
Exit code: `0`
Summary excerpt from JSON stdout:
```json
  "summary": {
    "decision": "pass",
    "npv_usd": 5248270.6,
    "roi_percent": 4541.42,
    "payback_month": 0.56,
    "rework_break_even_error_rate": 0.789,
    "net_human_hours_saved": 101.32,
    "creates_net_extra_work": false,
    "prd_score": 96.25,
    "prd_grade": "A",
    "prd_status": "pass",
    "rollout_action": "promote",
    "recommended_stage": "phased_25",
    "sprt_verdict": "accept_h0",
    "tco_12m_winner": "finetuned_open",
    "tco_36m_winner": "finetuned_open",
    "tco_36m_savings_vs_runner_up": 508059.92
  }
```

### 3. CLI `--bench`
```bash
PYTHONPATH=products/pilotpulse/src python3 -m pilotpulse.cli --bench
```
Exit code: `0`
Top-level JSON stdout fields:
```json
{
  "product": "pilotpulse",
  "status": "ok",
  "elapsed_ms": 241.93,
  "packages_benchmarked": 5,
  "wrapped_packages": [
    "workflow-roi-calc",
    "adoption-rework-sim",
    "ai-prd-scorer",
    "rollout-gatekeeper",
    "tco-build-vs-buy"
  ]
}
```
