# Milestone M2 Briefing — `sub_orch_m2`

- **Original Request**: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/ORIGINAL_REQUEST.md`
- **Project Spec**: `/home/antigravity/mehtama1234/ai-engineering-portfolio/PROJECT.md`
- **Working Directory**: `/home/antigravity/mehtama1234/ai-engineering-portfolio`
- **State Folder**: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/sub_orch_m2`
- **Parent Conversation ID**: `916ecf596107faeb203f4272dc841187`

## Scope & Exclusive Write Ownership
1. `products/inferlens/**` — Serving Capacity, KV-Cache & Cost Control Plane (5 packages: `kv-cache-planner`, `batch-slo-sim`, `quant-tradeoff-lab`, `routing-fallback-sim`, `serving-cost-model`)
2. `products/trustplane/**` — Policy-as-Code AI Firewall & Regulated Audit Vault (10 packages: `prompt-inject-shield`, `pii-redaction-gate`, `model-card-auditor`, `policy-as-tests`, `incident-runbook-gen`, `clinical-hitl-gate`, `consent-lineage-kit`, `safety-case-builder`, `regulated-audit-pack`, `triage-abstention-lab`)
3. `products/dataforge/**` — Post-Training Data Hygiene & Ablation Workbench (5 packages: `pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger`)

## Non-Negotiable Requirements
- Canonical layout per `PROJECT.md § Interface Contracts`.
- 100% genuine imports & execution of all 20 wrapped packages (5 + 10 + 5). No mocks, facades, or hardcoded outputs.
- Zero external runtime dependencies (Python 3.10+ stdlib only).
- Zero external CDN assets in HTML UI; `site/kit/tokens.css`-compatible CSS variables with automatic light/dark theming + `[data-theme="dark"]` toggle; responsive zero-overflow at `1280×800` and `390×844`.
- Zero banned clichés (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`).
- All product unit + integration tests, `--demo`, `--bench`, `--export-report`, and live HTTP server endpoints (`/`, `/api/health`, `/api/scenarios`, `/api/run`, `/api/bench`) verified.
