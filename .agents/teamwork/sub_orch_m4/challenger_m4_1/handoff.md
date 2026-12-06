# Adversarial Challenger #1 Handoff — `challenger_m4_1`

## Verdict: **APPROVE**

All adversarial probes against `src/ai_jobs/workbench_server.py` (`CombinedWorkbenchHandler`) passed with **0 failures**, **0 HTTP 500s**, **0 unhandled crashes/hangs**, and **100% real delegation** across all 9 flagship products and 50 unique wrapped packages. All temporary probe directories created with `mktemp -d` were removed (`rm -rf`) and no repository files were modified.

---

## Exact Probe Results

### 1. `GET /api/products`
- **Status**: `HTTP 200` (`application/json`)
- **Product count**: `9` (`['gatekeeper', 'vericite', 'agentbox', 'inferlens', 'trustplane', 'dataforge', 'pilotpulse', 'edgeguard', 'loopcraft']`)
- **Wrapped packages**: `50` total, `50` unique (5 per product for 8 products, 10 for `trustplane`)
- **Scenarios**: Every product returned non-empty normalized scenario metadata.

### 2. `POST /api/products/<name>/run` — Real Delegation Across All 9 Products
Tested default `{}`, alternate `scenario_id`, AND valid mutated custom payloads (derived from each product's `data/sample_scenarios.json`):

| Product | Default `{}` | Alternate `scenario_id` | Custom Mutated Payload | Wrapped Packages | Stages |
|---|---:|---:|---:|---:|---:|
| `gatekeeper` | `200` | `200` (`diff=True`) | `200` (`diff=True`) | `5/5` | `5` |
| `vericite` | `200` | `200` (`diff=True`) | `200` (`diff=True`) | `5/5` | `5` |
| `agentbox` | `200` | `200` (`diff=True`) | `200` (`diff=True`) | `5/5` | `5` |
| `inferlens` | `200` | `200` (`diff=True`) | `200` (`diff=True`) | `5/5` | `5` |
| `trustplane` | `200` | `200` (`diff=True`) | `200` (`diff=True`) | `10/10` | `10` |
| `dataforge` | `200` | `200` (`diff=True`) | `200` (`diff=True`) | `5/5` | `5` |
| `pilotpulse` | `200` | `200` (`diff=True`) | `200` (`diff=True`) | `5/5` | `5` |
| `edgeguard` | `200` | `200` (`diff=True`) | `200` (`diff=True`) | `5/5` | `5` |
| `loopcraft` | `200` | `200` (`diff=True`) | `200` (`diff=True`) | `5/5` | `5` |

Out-of-bounds custom numeric mutations (e.g., probabilities > 1.0 or invalid TP/KV-head multiples on `inferlens`, `trustplane`, `dataforge`, `pilotpulse`, `edgeguard`, `loopcraft`) also returned clean `HTTP 400` JSON with descriptive domain validation messages from the real underlying packages.

### 3. Adversarial Error Handling (Raw `http.client` Requests)
Every adversarial case returned structured JSON with `404`/`400`/`200` — **zero 500s, zero dropped connections, zero hangs**:

- **Unknown / Empty / Path Traversal Products** (all `HTTP 404` JSON):
  - `POST /api/products/unknown_prod/run` → `404` `{'error': 'unknown_product:unknown_prod'}`
  - `POST /api/products//run` → `404` `{'error': 'unknown_product:'}`
  - `POST /api/products/../src/run` → `404` `{'error': 'unknown_product:../src'}`
  - `POST /api/products/..%2Fetc/run` → `404` `{'error': 'unknown_product:../etc'}`
  - `POST /api/products/gatekeeper/../../etc/run` → `404` `{'error': 'unknown_product:gatekeeper/../../etc'}`
  - `POST /api/products/gatekeeper%5C..%5Cetc/run` → `404` `{'error': 'unknown_product:gatekeeper\\..\\etc'}`
  - `POST /api/products` → `404` `{'error': 'not_found'}`
- **Malformed / Non-Dict / Bad Header Payloads** (all `HTTP 400` JSON):
  - `{bad json` → `400` `invalid_json`
  - Raw invalid UTF-8 (`\xff\xfe\xfd`) → `400` `invalid_json`
  - `[]`, `"hello"`, `42`, `true`, `null` → `400` `invalid_payload` (`JSON body must be an object`)
  - `{"scenario_id": 12345}` / `{"scenario_id": ["a"]}` → `400` `invalid_workflow_input` (`scenario_id must be a string`)
  - Invalid `Content-Length: not-a-number` → `400` `invalid_content_length`
- **Non-Existent `scenario_id` Across All 9 Products**: All 9 returned `HTTP 400` JSON (`invalid_workflow_input`).
- **Targeted Type-Confusion on Real Scenario Keys Across All 9 Products** (passing strings for dicts, ints for lists, `None` for nested fields): All 18 probes returned clean `HTTP 400` or `HTTP 200` JSON (0 crashes/500s).
- **Edge Cases**:
  - Empty body (`Content-Length: 0`) → `200` JSON (runs default scenario)
  - Negative `Content-Length: -5` → `200` JSON (treated as empty body)
  - Oversized `1.5MB` JSON object → `200` JSON (no hang/crash)
  - Query string `/api/products/gatekeeper/run?foo=bar` → `200` JSON

### 4. Existing Workbench Endpoints Preservation
- `GET /runtime-mode.json` → `200`, `mode="live_python_backend"`, includes `"/api/products"` and `"/api/products/<name>/run"` plus all 7 prior endpoints.
- `GET /api/health` → `200`, `{'status': 'ok', 'taxonomy_themes': 15, 'mode': 'live_python_backend', 'packages': 50, 'labs': 10, 'products': 9}`.
- `POST /api/match-jd` → `200` JSON (`primary_theme_id`, `secondary_theme_ids`, `matched_packages`).
- `POST /api/kv-cache` → `200` JSON (`kv_cache_gb: 2.0`, `gpu_vram_gb: 80.0`, `oom_risk: False`, `headroom_gb: 78.0`).
- `POST /api/citation-check` → `200` JSON (`sentence_count`, `supported_count`, `groundedness_pct`, `sentences`).
- `POST /api/tailor-resume` → `200` JSON.
- `POST /api/run-bench` (`eval-gate`) → `200` JSON (`passed: True`).
- `POST /api/grade-lab` → `200` JSON.

*(Note for future hardening, non-blocking: legacy `/api/kv-cache` raises an uncaught `TypeError` if given unexpected keyword arguments to `KvCacheRequest(**body)`, which is pre-existing behavior outside M4's `/api/products/*` scope; all M4 `/api/products/*` routes handle bad inputs cleanly with 400/404 JSON.)*
