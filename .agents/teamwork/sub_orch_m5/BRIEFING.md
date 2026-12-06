# Milestone M5 Briefing — Final E2E Pass, Tier 5 Adversarial Hardening, Full Verification & Git Release

- **Sub-orchestrator**: `sub_orch_m5`
- **Original Request**: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/ORIGINAL_REQUEST.md`
- **Project Spec**: `/home/antigravity/mehtama1234/ai-engineering-portfolio/PROJECT.md`
- **E2E Ready Signal**: `/home/antigravity/mehtama1234/ai-engineering-portfolio/TEST_READY.md`
- **M4 Handoff**: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/sub_orch_m4/handoff.md`
- **Working Directory**: `/home/antigravity/mehtama1234/ai-engineering-portfolio`
- **State Folder**: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/sub_orch_m5`

## Phases
1. **Phase 1 — 100% E2E Tiers 1–4 Pass**:
   - Fix `products/dataforge/src/dataforge/engine.py` `run_benchmark()` so `packages_benchmarked` is `int` (`5`) (updating `products/dataforge/tests/test_dataforge.py` if needed).
   - Fix `tests/e2e_products/test_tier3_cross_feature.py` so Playwright checks execute genuinely under BOTH bare `pytest -q` AND `python3 -m pytest -q` (using `shutil.which("python3")` subprocess fallback if `playwright` is not importable in the current interpreter, with ZERO skips/mocks).
   - Verify `./go` (all 10/10 stages GREEN), bare `pytest -q`, and `python3 -m pytest -q` (100% pass, 0 failures, 0 skips).
   - Optionally harden `src/ai_jobs/workbench_server.py` (max `Content-Length` cap + fallback JSON 500) if clean and safe, and check `experiments/results/live_summary.json` cleanliness.
2. **Phase 2 — Tier 5 Adversarial Hardening & Whole-Project Verification Wave**:
   - 2 Challengers (`teamwork_preview_challenger`): white-box Tier 5 adversarial probes across all 9 `products/`, `site/products.html`, `workbench_server.py`, `scripts/verify_site.py`, `./go`.
   - 2 Reviewers (`teamwork_preview_reviewer`):
     - Primary: independently run `./go` (10/10), bare `pytest -q`, `python3 -m pytest -q`.
     - Secondary: verify layout, zero external runtime deps, zero CDN, zero banned clichés, light/dark tokens, clean git diff scope.
   - 1 Forensic Auditor (`teamwork_preview_auditor`): **WHOLE-PROJECT AUDIT** across all 9 products, all 50 wrapped packages, `site/products.html`, `workbench_server.py`, `tests/e2e_products/`, `git status`/`git diff`. Binary veto on any integrity violation.
3. **Phase 3 — Clean Git Commit & Push**:
   - Stage ONLY actual project files (`products/`, `scripts/`, `site/`, `src/`, `tests/`, `pyproject.toml`, `go`, `Dockerfile`, `README.md`, `VISION.md`, `ARCHITECTURE.md`).
   - NEVER stage `.agents/`, `PROJECT.md`, `TEST_INFRA.md`, or `TEST_READY.md`.
   - Commit cleanly on `main` (zero banned clichés) and `git push origin main`.
   - Verify `git status --short`, `git log -n 1 --stat`, and `HEAD == origin/main`.
