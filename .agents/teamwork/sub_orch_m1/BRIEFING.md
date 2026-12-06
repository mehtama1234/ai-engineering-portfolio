# Milestone M1 Briefing — `sub_orch_m1`

## Scope
Build, test, and verify the first 3 flagship deployable products in `/home/antigravity/mehtama1234/ai-engineering-portfolio`:
1. `products/gatekeeper` — CI/CD LLM Eval & Trace Diff Studio (`eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness`)
2. `products/vericite` — Multi-Tenant Grounded Knowledge Engine (`hybrid-rag-eval`, `chunk-provenance`, `citation-verifier`, `context-budgeter`, `lineage-guard`)
3. `products/agentbox` — Bounded Agent Runtime & MCP Firewall (`agent-policy-box`, `tool-contract-lint`, `idempotent-runner`, `mcp-perm-proxy`, `trajectory-scorer`)

## Authoritative References
- Original Request: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/ORIGINAL_REQUEST.md`
- Project Spec: `/home/antigravity/mehtama1234/ai-engineering-portfolio/PROJECT.md`
- Survey 1 (Repo & Pipeline): `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/explorer_survey_1/handoff.md`
- Survey 2 (50-Package API Catalog): `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/explorer_survey_2/handoff.md` + `catalog_body.md`
- Survey 3 (Frontend, Theming & Verification): `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/explorer_survey_3/handoff.md`

## Exclusive Write Ownership
- `products/gatekeeper/**`
- `products/vericite/**`
- `products/agentbox/**`

Do NOT modify any files outside these 3 product directories (and `.agents/teamwork/sub_orch_m1/*.md`).

## Global Guardrails
- Zero external runtime dependencies (Python 3.10+ stdlib only, `dependencies = []`).
- Genuine real calls to ALL 5 wrapped packages per product (no mocks, facades, or hardcoded results).
- Zero external CDN assets (`http://` or `https://` in `<link>`, `<script>`, `<img>`).
- Automatic light/dark theming via `site/kit/tokens.css`-compatible CSS variables (`@media (prefers-color-scheme: dark)` + `[data-theme="dark"]`).
- Zero banned clichés (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`).
- Responsive single-page UI with zero horizontal overflow at `1280x800` and `390x844`.
