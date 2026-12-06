# VeriCite — Multi-Tenant Grounded Knowledge Engine

VeriCite is a zero-dependency Python 3.10+ multi-tenant retrieval, context-budgeting, citation verification, and lineage enforcement engine. It composes five standalone repository packages into a deterministic five-stage verification pipeline with a JSON HTTP API, CLI, and single-page light/dark browser interface.

## Architecture

```text
Tenant Documents + Query + Candidate Answer + Lineage DAG
   │
   ├─► Stage 1: chunk-provenance     (tenant-isolated chunking, SHA-256 lineage, corpus Merkle root)
   ├─► Stage 2: hybrid-rag-eval      (BM25 + dense + RRF retrieval and NDCG@10 / MRR / Recall@k)
   ├─► Stage 3: context-budgeter     (token window quotas, prefix pinning, eviction telemetry)
   ├─► Stage 4: citation-verifier    (sentence-level [S#] grounding and contradiction detection)
   └─► Stage 5: lineage-guard        (schema contract validation and upstream staleness propagation)
   │
   ▼
Unified Decision (pass | warn | block) + Stage Telemetry + JSON Report
```

## Wrapped Packages

| Stage | Package Slug | Module | Role in VeriCite |
|---|---|---|---|
| 1 | `chunk-provenance` | `chunk_provenance` | Multi-tenant document ingestion, deterministic chunking, Merkle tree root & inclusion proofs |
| 2 | `hybrid-rag-eval` | `hybrid_rag_eval` | Hybrid BM25 + dense + Reciprocal Rank Fusion retrieval and ranking evaluation |
| 3 | `context-budgeter` | `context_budgeter` | Token window allocation, section quotas, priority-queue eviction, and prefix cache hashing |
| 4 | `citation-verifier` | `citation_verifier` | Exact span grounding per claim sentence plus numeric and entity contradiction detection |
| 5 | `lineage-guard` | `lineage_guard` | Retrieval index schema contract enforcement and upstream freshness propagation |

## Quickstart

Run all commands from the repository root (`/home/antigravity/mehtama1234/ai-engineering-portfolio`):

```bash
# 1. Run default deterministic demo scenario (tenant_grounded_pass)
PYTHONPATH=products/vericite/src python3 -m vericite.cli --demo

# 2. Run a specific scenario (budget_tight_warn or stale_contradicted_block)
PYTHONPATH=products/vericite/src python3 -m vericite.cli --demo --scenario stale_contradicted_block

# 3. Run real benchmarks across all 5 wrapped packages
PYTHONPATH=products/vericite/src python3 -m vericite.cli --bench

# 4. Export a JSON verification report to disk
PYTHONPATH=products/vericite/src python3 -m vericite.cli --export-report /tmp/vericite_report.json

# 5. Start the local HTTP API and interactive UI
PYTHONPATH=products/vericite/src python3 -m vericite.cli --serve --host 127.0.0.1 --port 8080
```

## HTTP API Endpoints

- `GET /` — Single-page interactive UI (light/dark CSS tokens, zero external CDN assets)
- `GET /api/health` — Health check and wrapped package inventory
- `GET /api/scenarios` — Sample scenarios and editable default parameters
- `POST /api/run` — Execute the five-stage pipeline with optional parameter overrides
- `GET /api/bench` — Run real benchmarks across all five wrapped packages

## Sample `POST /api/run` Payload

```json
{
  "scenario_id": "tenant_grounded_pass",
  "tenant_id": "acme-cloud",
  "window_limit": 900,
  "rrf_k": 60,
  "max_age_hours": 24.0,
  "candidate_answer": "All customer records must be encrypted at rest using AES-256 and in transit using TLS 1.3 [S1]. Production KMS access keys rotate automatically every 30 days with dual-control approval [S2]."
}
```

## Verification

```bash
PYTHONPATH=products/vericite/src pytest -q products/vericite/tests
pytest -q products/vericite/tests
```
