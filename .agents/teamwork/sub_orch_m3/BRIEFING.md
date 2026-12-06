# Milestone M3 Briefing — `sub_orch_m3`

## Assignment
Build, verify, and pass the strict AND gate for Milestone M3 products:
1. `products/pilotpulse` — AI Workflow ROI & Canary Rollout Studio
   - Wrapped packages (5): `workflow-roi-calc`, `adoption-rework-sim`, `ai-prd-scorer`, `rollout-gatekeeper`, `tco-build-vs-buy`
2. `products/edgeguard` — Sim-to-Real, Roofline & Thermal Safety Suite
   - Wrapped packages (5): `sim2real-envelope`, `sensor-fault-abort`, `accel-roofline-calc`, `edge-thermal-budget`, `fleet-telemetry-pack`
3. `products/loopcraft` — Real-Time Voice, Science, Energy & Career Proof Suite
   - Wrapped packages (5): `voice-turn-latency`, `bio-assay-loop`, `grid-forecast-dispatch`, `ats-skill-mapper`, `portfolio-proof-cli`

## Authoritative References
- Original Request: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/ORIGINAL_REQUEST.md`
- Project Spec: `/home/antigravity/mehtama1234/ai-engineering-portfolio/PROJECT.md`
- Survey 1: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/explorer_survey_1/handoff.md`
- Survey 2: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/explorer_survey_2/handoff.md` + `catalog_body.md` (lines 1152–1610 cover M3's 15 packages)
- Survey 3: `/home/antigravity/mehtama1234/ai-engineering-portfolio/.agents/teamwork/explorer_survey_3/handoff.md`

## Non-Negotiable Guardrails
- Exclusive write ownership: `products/pilotpulse/**`, `products/edgeguard/**`, `products/loopcraft/**`.
- Zero external runtime dependencies (Python 3.10+ stdlib only, `dependencies = []`).
- Genuine invocation of ALL 5 wrapped packages per product (no mocks, facades, or hardcoded outputs).
- Interactive single-page HTML UI (`GET /`) using `site/kit/tokens.css`-compatible CSS variables with automatic `@media (prefers-color-scheme: dark)` + `[data-theme="dark"]` toggle, zero external CDN `<link>`/`<script>`/`<img>`, zero banned clichés (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`), responsive zero-overflow layout at `1280×800` and `390×844`.
- Canonical layout, CLI (`--demo`, `--bench`, `--serve`, `--scenario`, `--export-report`), HTTP API (`GET /`, `/api/health`, `/api/scenarios`, `POST /api/run`, `GET /api/bench`), and tests (`PYTHONPATH=products/<name>/src pytest -q products/<name>/tests`).
