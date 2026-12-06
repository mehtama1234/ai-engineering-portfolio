# Milestone M4 Briefing — Unified Showcase Hub, Dual-Mode Server, Verification Pipeline & Docs

- **Sub-orchestrator**: `sub_orch_m4`
- **Parent Conversation ID**: `916ecf596107faeb203f4272dc841187`
- **Original Request**: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/ORIGINAL_REQUEST.md`
- **Project Spec**: `/home/antigravity/mehtama1234/ai-engineering-portfolio/PROJECT.md`
- **Working Directory**: `/home/antigravity/mehtama1234/ai-engineering-portfolio`

## Exclusive Write Ownership
- `scripts/product_pages.py`
- `scripts/build_site.py`
- `scripts/verify_site.py`
- `src/ai_jobs/workbench_server.py`
- `site/**`
- `pyproject.toml`
- `go`
- `Dockerfile`
- `README.md`, `VISION.md`, `ARCHITECTURE.md`
- `tests/test_products_hub.py`

## Non-Owned (DO NOT MODIFY)
- `products/**`
- `tests/e2e_products/**`
- `packages/**`

## Plan
1. Dispatch 1 Worker (`worker_m4_1`) with complete specs from `ORIGINAL_REQUEST.md`, `PROJECT.md`, `explorer_survey_1`, and `explorer_survey_3` (existing survey findings already provide exact file/line/API schemas, so proceed directly to Worker).
2. After `worker_m4_1` completes and runs canonical build/verify/pytest checks, dispatch Parallel Verification Wave:
   - `reviewer_m4_primary` (`teamwork_preview_reviewer`)
   - `reviewer_m4_secondary` (`teamwork_preview_reviewer`)
   - `challenger_m4_1` (`teamwork_preview_challenger`)
   - `challenger_m4_2` (`teamwork_preview_challenger`)
   - `auditor_m4` (`teamwork_preview_auditor`)
3. Evaluate strict AND Gate in `GATE_STATUS.md` (Auditor first, then both Reviewers + both Challengers).
4. Write `handoff.md` and report to parent `916ecf596107faeb203f4272dc841187`.
