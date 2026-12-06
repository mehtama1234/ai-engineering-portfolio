# Original User Request

## Initial Request — 2026-12-05T22:59:09Z

teamwork

Context from conversation:
> Repository: `/home/antigravity/mehtama1234/ai-engineering-portfolio` (public repo `mehtama1234/ai-engineering-portfolio`, GitHub Pages enabled at `https://mehtama1234.github.io/ai-engineering-portfolio/`).
> Already built & verified (`./go` 9/9 stages ALL GREEN): 50 standalone zero-dependency Python packages (`packages/<slug>/` with `extensions.py` and `--bench`), 10 sequential chapters (`content/chapters/` -> `site/chapter-01..10.html`), 10 broken-system debugging labs (`labs/grade.py`), Interactive 5-tool Workbench (`site/workbench.html`), Interview Trainer (`site/interview.html`), 50-company Market Pulse (`site/pulse.html`), Vision & Architecture (`VISION.md`, `ARCHITECTURE.md`, `site/architecture.html`), and dual-mode `/runtime-mode.json` + `src/ai_jobs/workbench_server.py`.
>
> Goal: Build, polish, test, and showcase all 9 flagship deployable products in parallel inside `products/<name>/` (each wrapping its corresponding 5–10 packages from `packages/` with a real interactive UI/API demo, realistic sample datasets, CLI/server entrypoint, comprehensive unit + integration tests, README/architecture doc, and unified showcase hub `site/products.html`):
> 1. `products/gatekeeper` — CI/CD LLM Eval & Trace Diff Studio (`eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness`)
> 2. `products/vericite` — Multi-Tenant Grounded Knowledge Engine (`hybrid-rag-eval`, `chunk-provenance`, `citation-verifier`, `context-budgeter`, `lineage-guard`)
> 3. `products/agentbox` — Bounded Agent Runtime & MCP Firewall (`agent-policy-box`, `tool-contract-lint`, `idempotent-runner`, `mcp-perm-proxy`, `trajectory-scorer`)
> 4. `products/inferlens` — Serving Capacity, KV-Cache & Cost Control Plane (`kv-cache-planner`, `batch-slo-sim`, `quant-tradeoff-lab`, `routing-fallback-sim`, `serving-cost-model`)
> 5. `products/trustplane` — Policy-as-Code AI Firewall & Regulated Audit Vault (`prompt-inject-shield`, `pii-redaction-gate`, `model-card-auditor`, `policy-as-tests`, `incident-runbook-gen`, `clinical-hitl-gate`, `consent-lineage-kit`, `safety-case-builder`, `regulated-audit-pack`, `triage-abstention-lab`)
> 6. `products/dataforge` — Post-Training Data Hygiene & Ablation Workbench (`pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger`)
> 7. `products/pilotpulse` — AI Workflow ROI & Canary Rollout Studio (`workflow-roi-calc`, `adoption-rework-sim`, `ai-prd-scorer`, `rollout-gatekeeper`, `tco-build-vs-buy`)
> 8. `products/edgeguard` — Sim-to-Real, Roofline & Thermal Safety Suite (`sim2real-envelope`, `sensor-fault-abort`, `accel-roofline-calc`, `edge-thermal-budget`, `fleet-telemetry-pack`)
> 9. `products/loopcraft` — Real-Time Voice, Science, Energy & Career Proof Suite (`voice-turn-latency`, `bio-assay-loop`, `grid-forecast-dispatch`, `ats-skill-mapper`, `portfolio-proof-cli`)
>
> Guardrails:
> - Zero external runtime dependencies (Python 3.10+ stdlib only) and zero external CDN assets in `site/`.
> - Maintain automatic light/dark theming via `site/kit/tokens.css`, zero banned clichés (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`), and zero Playwright desktop/mobile overflows or console errors.
> - Verify everything with `./go` and `pytest` inside `/home/antigravity/mehtama1234/ai-engineering-portfolio`, then commit and push cleanly.
