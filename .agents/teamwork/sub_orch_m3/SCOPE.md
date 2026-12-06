# Milestone M3 Scope & Disjoint Worker Ownership

| Worker | Product | Exclusive Write Paths | Wrapped Packages (5 each) | Catalog Reference (`catalog_body.md`) |
|---|---|---|---|---|
| `worker_pilotpulse` | `pilotpulse` | `products/pilotpulse/**` | `workflow-roi-calc`, `adoption-rework-sim`, `ai-prd-scorer`, `rollout-gatekeeper`, `tco-build-vs-buy` | lines 1152–1303 |
| `worker_edgeguard` | `edgeguard` | `products/edgeguard/**` | `sim2real-envelope`, `sensor-fault-abort`, `accel-roofline-calc`, `edge-thermal-budget`, `fleet-telemetry-pack` | lines 1304–1464 |
| `worker_loopcraft` | `loopcraft` | `products/loopcraft/**` | `voice-turn-latency`, `bio-assay-loop`, `grid-forecast-dispatch`, `ats-skill-mapper`, `portfolio-proof-cli` | lines 1465–1610 |

## Forbidden Paths
Do NOT touch:
- Any other `products/` (`gatekeeper`, `vericite`, `agentbox`, `inferlens`, `trustplane`, `dataforge`)
- `site/`, `scripts/`, `packages/`, `tests/`, `src/`, `pyproject.toml`, `go`, `Dockerfile`, `README.md`, `VISION.md`, `ARCHITECTURE.md`
