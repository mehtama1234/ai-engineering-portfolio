# E2E Test Suite Ready (`TEST_READY.md`)

The opaque-box, requirement-driven 4-tier E2E test suite for all 9 flagship deployable products (50 wrapped packages), `site/products.html`, `site/manifest.json`, dual-mode `/runtime-mode.json`, and `src/ai_jobs/workbench_server.py` is complete and verified.

## Canonical Execution Command

```bash
pytest -q tests/e2e_products/
```

Collection check (verified clean with 0 syntax/import/collection errors):

```bash
pytest --collect-only -q tests/e2e_products/
```

## Per-Tier Test Counts (86 Total)

| Tier | Test File | Tests | Scope |
|------|-----------|------:|-------|
| Shared Infra | `tests/e2e_products/conftest.py` | — | Canonical 9-product / 50-package spec, dynamic server/CLI/HTTP helpers, HTML parser |
| **Tier 1 — Feature Coverage** | `tests/e2e_products/test_tier1_features.py` | **29** | Canonical layout/README/zero-dep `pyproject.toml`/`sample_scenarios.json` (9), CLI `--demo`/`--bench` (9), standalone HTTP server endpoints (9), `site/products.html` presence & 50-package completeness (1), `workbench_server.py` `/api/products` & `/api/products/<name>/run` (1) |
| **Tier 2 — Boundary & Guardrails** | `tests/e2e_products/test_tier2_boundaries.py` | **29** | Malformed/non-object JSON 4xx handling (9), AST zero-external-imports scan (9), zero-CDN + zero-cliché + light/dark CSS tokens (9), workbench 404/4xx handling (1), `site/products.html` guardrails (1) |
| **Tier 3 — Cross-Feature** | `tests/e2e_products/test_tier3_cross_feature.py` | **18** | Concurrent HTTP requests (3), CLI `--export-report` round-trip (9), static vs live `/runtime-mode.json` (1), `site/manifest.json` SHA-256 including `products.html` (1), Playwright desktop (`1280×800`) + mobile (`390×844`) light/dark checks on `site/products.html` (1) and 3 live standalone product UIs (3) |
| **Tier 4 — Real-World Scenarios** | `tests/e2e_products/test_tier4_scenarios.py` | **10** | Dynamic input-sensitivity end-to-end journeys across all 9 products (9), full `workbench_server.py` hub-to-product live discovery & execution workflow (1) |
| **Total** | **`tests/e2e_products/`** | **86** | **9/9 products, 50/50 wrapped packages, 0 collection errors** |

## Verification Gate Summary
- **Forensic Auditor**: `CLEAN` (0 integrity violations, 0 skips/mocks/trivial assertions)
- **Primary Reviewer**: `APPROVE` (86 collected, 0 errors, contract & schema verified)
- **Secondary Reviewer**: `APPROVE` (strict opaque-box discipline, zero collection-time coupling)
- **Note**: `TEST_INFRA.md` and `TEST_READY.md` are coordination files and must NOT be staged in git commits (per `PROJECT.md § 4`).
