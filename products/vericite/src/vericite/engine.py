"""VeriCite Multi-Tenant Grounded Knowledge Engine.

Composes five zero-dependency packages from the repository into a single
deterministic workflow:
1. chunk-provenance: multi-tenant chunking, lineage verification, and corpus Merkle root.
2. hybrid-rag-eval: BM25 + dense + RRF retrieval and NDCG/MRR/Recall evaluation.
3. context-budgeter: token window budgeting and priority-queue eviction telemetry.
4. citation-verifier: sentence-level citation verification and contradiction detection.
5. lineage-guard: schema contract and upstream freshness validation.
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
import time
from typing import Any

from ._bootstrap import PRODUCT_ROOT, WRAPPED_PACKAGES, bootstrap_packages

bootstrap_packages()

import chunk_provenance  # noqa: E402
from chunk_provenance import (  # noqa: E402
    ChunkingConfig,
    CorpusMerkleTree,
    DocumentInput,
    ProvenanceStore,
    compute_corpus_root,
    verify_merkle_proof,
)
from chunk_provenance.cli import run_benchmark as chunk_provenance_run_benchmark  # noqa: E402
import citation_verifier  # noqa: E402
from citation_verifier import (  # noqa: E402
    SourceSpan,
    VerificationConfig,
    detect_contradictions,
    verify_answer,
)
import context_budgeter  # noqa: E402
from context_budgeter import (  # noqa: E402
    BudgetConfig,
    BudgetOverflowError,
    ContextItem,
    SectionQuota,
    allocate_budget,
    pack_with_eviction,
)
import hybrid_rag_eval  # noqa: E402
from hybrid_rag_eval import (  # noqa: E402
    Document,
    HybridRetriever,
    QueryCase,
    evaluate_method,
    run_benchmark as hybrid_rag_eval_run_benchmark,
    run_scale_benchmark as hybrid_rag_eval_run_scale_benchmark,
)
import lineage_guard  # noqa: E402
from lineage_guard import (  # noqa: E402
    ColumnSpec,
    DatasetSlice,
    FreshnessPolicy,
    ProvenanceNode,
    SchemaContract,
    propagate_upstream_staleness,
    validate_slice,
)

SCENARIOS_PATH = PRODUCT_ROOT / "data" / "sample_scenarios.json"


def _load_raw_scenarios() -> list[dict[str, Any]]:
    data = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))
    scenarios = data.get("scenarios", [])
    if not isinstance(scenarios, list) or not scenarios:
        raise RuntimeError(f"No scenarios found in {SCENARIOS_PATH}")
    return scenarios


def _as_positive_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a positive integer.")
    if isinstance(value, float) and (not math.isfinite(value) or not value.is_integer()):
        raise ValueError(f"{name} must be a finite positive integer.")
    ival = int(value)
    if ival <= 0:
        raise ValueError(f"{name} must be > 0.")
    return ival


def _as_non_negative_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a non-negative integer.")
    if isinstance(value, float) and (not math.isfinite(value) or not value.is_integer()):
        raise ValueError(f"{name} must be a finite non-negative integer.")
    ival = int(value)
    if ival < 0:
        raise ValueError(f"{name} must be >= 0.")
    return ival


def _as_non_negative_float(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a non-negative number.")
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"{name} must be a finite non-negative number.")
    if fval < 0.0:
        raise ValueError(f"{name} must be >= 0.")
    return fval


class VeriCiteEngine:
    """Orchestrates multi-tenant grounded RAG verification across 5 packages."""

    product_name: str = "vericite"
    wrapped_packages: tuple[str, ...] = WRAPPED_PACKAGES

    def __init__(self, scenarios_path: Path | None = None) -> None:
        self._scenarios_path = scenarios_path or SCENARIOS_PATH
        self._scenarios = self._load_scenarios()
        self._by_id = {s["scenario_id"]: s for s in self._scenarios}

    def _load_scenarios(self) -> list[dict[str, Any]]:
        data = json.loads(self._scenarios_path.read_text(encoding="utf-8"))
        return list(data.get("scenarios", []))

    def list_scenarios(self) -> list[dict[str, Any]]:
        """Return metadata and editable defaults for all sample scenarios."""
        items: list[dict[str, Any]] = []
        for s in self._scenarios:
            items.append(
                {
                    "scenario_id": s["scenario_id"],
                    "title": s["title"],
                    "description": s["description"],
                    "tenant_id": s["tenant_id"],
                    "defaults": {
                        "scenario_id": s["scenario_id"],
                        "tenant_id": s["tenant_id"],
                        "rrf_k": s["rrf_k"],
                        "window_limit": s["window_limit"],
                        "max_age_hours": s["max_age_hours"],
                        "candidate_answer": s["candidate_answer"],
                    },
                }
            )
        return items

    def _resolve_scenario(
        self,
        payload: dict[str, Any] | None,
        scenario_id: str | None,
    ) -> dict[str, Any]:
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object or null.")

        merged_payload = dict(payload or {})
        selected_id = scenario_id or merged_payload.get("scenario_id")
        if selected_id is None:
            selected_id = self._scenarios[0]["scenario_id"]
        if not isinstance(selected_id, str) or selected_id not in self._by_id:
            valid = ", ".join(self._by_id.keys())
            raise ValueError(f"Unknown scenario_id {selected_id!r}. Valid scenarios: {valid}")

        cfg = copy.deepcopy(self._by_id[selected_id])

        # Apply validated user overrides
        if "tenant_id" in merged_payload:
            tid = merged_payload["tenant_id"]
            if not isinstance(tid, str) or not tid.strip():
                raise ValueError("tenant_id must be a non-empty string.")
            cfg["tenant_id"] = tid.strip()

        if "chunk_size" in merged_payload:
            cfg["chunk_size"] = _as_positive_int(merged_payload["chunk_size"], "chunk_size")
        if "chunk_overlap" in merged_payload:
            cfg["chunk_overlap"] = _as_non_negative_int(merged_payload["chunk_overlap"], "chunk_overlap")
        if "chunk_strategy" in merged_payload:
            strat = merged_payload["chunk_strategy"]
            if strat not in ("sentence", "sliding"):
                raise ValueError("chunk_strategy must be 'sentence' or 'sliding'.")
            cfg["chunk_strategy"] = strat

        if "rrf_k" in merged_payload:
            cfg["rrf_k"] = _as_positive_int(merged_payload["rrf_k"], "rrf_k")
        if "bm25_weight" in merged_payload:
            cfg["bm25_weight"] = _as_non_negative_float(merged_payload["bm25_weight"], "bm25_weight")
        if "dense_weight" in merged_payload:
            cfg["dense_weight"] = _as_non_negative_float(merged_payload["dense_weight"], "dense_weight")
        if "top_k" in merged_payload:
            cfg["top_k"] = _as_positive_int(merged_payload["top_k"], "top_k")
        if "query_text" in merged_payload:
            qt = merged_payload["query_text"]
            if not isinstance(qt, str) or not qt.strip():
                raise ValueError("query_text must be a non-empty string.")
            cfg["query"]["text"] = qt.strip()

        if "window_limit" in merged_payload:
            cfg["window_limit"] = _as_positive_int(merged_payload["window_limit"], "window_limit")
        if "reserve_output" in merged_payload:
            cfg["reserve_output"] = _as_non_negative_int(merged_payload["reserve_output"], "reserve_output")

        if "candidate_answer" in merged_payload:
            ans = merged_payload["candidate_answer"]
            if not isinstance(ans, str) or not ans.strip():
                raise ValueError("candidate_answer must be a non-empty string.")
            cfg["candidate_answer"] = ans.strip()
        if "min_token_coverage" in merged_payload:
            cov = _as_non_negative_float(merged_payload["min_token_coverage"], "min_token_coverage")
            if cov > 1.0:
                raise ValueError("min_token_coverage must be <= 1.0.")
            cfg["min_token_coverage"] = cov

        if "max_age_hours" in merged_payload:
            cfg["max_age_hours"] = _as_non_negative_float(merged_payload["max_age_hours"], "max_age_hours")
        if "max_upstream_age_hours" in merged_payload:
            cfg["max_upstream_age_hours"] = _as_non_negative_float(
                merged_payload["max_upstream_age_hours"], "max_upstream_age_hours"
            )
        if "evaluated_at" in merged_payload:
            ev = merged_payload["evaluated_at"]
            if not isinstance(ev, str) or not ev.strip():
                raise ValueError("evaluated_at must be an ISO-8601 UTC timestamp string.")
            cfg["evaluated_at"] = ev.strip()

        if "documents" in merged_payload:
            docs = merged_payload["documents"]
            if not isinstance(docs, list) or not docs:
                raise ValueError("documents must be a non-empty list.")
            cfg["documents"] = docs

        return cfg

    def run_workflow(
        self,
        payload: dict[str, Any] | None = None,
        *,
        scenario_id: str | None = None,
    ) -> dict[str, Any]:
        """Execute all 5 wrapped packages in sequence and return structured telemetry."""
        t0 = time.perf_counter()
        cfg = self._resolve_scenario(payload, scenario_id)
        tenant_id = cfg["tenant_id"]
        evaluated_at = cfg["evaluated_at"]

        # ------------------------------------------------------------------
        # Stage 1: chunk-provenance (multi-tenant chunking & Merkle root)
        # ------------------------------------------------------------------
        store = ProvenanceStore()
        chunk_size = int(cfg["chunk_size"])
        chunk_overlap = min(int(cfg["chunk_overlap"]), max(0, chunk_size - 1))
        chunk_cfg = ChunkingConfig(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            min_chunk_size=min(20, chunk_size),
            strategy=cfg["chunk_strategy"],
        )

        doc_meta_by_id: dict[str, dict[str, Any]] = {}
        ingested_versions: list[dict[str, Any]] = []
        lineage_checks: list[dict[str, Any]] = []

        for idx, doc_raw in enumerate(cfg["documents"], start=1):
            doc_id = str(doc_raw["doc_id"])
            span_id = str(doc_raw.get("span_id", f"S{idx}"))
            doc_meta_by_id[doc_id] = {
                "span_id": span_id,
                "embedding": tuple(float(v) for v in doc_raw["embedding"]),
                "relevance": float(doc_raw.get("relevance", 0.0)),
                "source_uri": str(doc_raw.get("source_uri", f"s3://{tenant_id}/{doc_id}.md")),
            }
            version = store.ingest(
                DocumentInput(
                    doc_id=doc_id,
                    tenant_id=tenant_id,
                    content=str(doc_raw["content"]),
                    source_uri=doc_meta_by_id[doc_id]["source_uri"],
                    metadata={"span_id": span_id, "scenario_id": cfg["scenario_id"]},
                ),
                config=chunk_cfg,
                timestamp=cfg["lineage"]["produced_at"],
            )
            ingested_versions.append(version.to_dict())
            lineage_checks.append(store.verify_lineage(tenant_id, doc_id).to_dict())

        active_chunks = store.get_active_chunks(tenant_id)
        merkle_tree = CorpusMerkleTree.from_store(store, tenant_id)
        corpus_root = compute_corpus_root(store, tenant_id)
        sample_proof_valid = False
        if active_chunks:
            proof = merkle_tree.generate_proof(active_chunks[0].chunk_id)
            sample_proof_valid = verify_merkle_proof(proof)

        all_chunk_lineages_valid = all(item["valid"] for item in lineage_checks)
        stage_chunk_provenance = {
            "tenant_id": tenant_id,
            "config_hash": chunk_cfg.config_hash(),
            "document_count": len(ingested_versions),
            "active_chunk_count": len(active_chunks),
            "corpus_root": corpus_root,
            "merkle_leaves": merkle_tree.leaf_count,
            "sample_proof_verified": sample_proof_valid,
            "all_lineages_valid": all_chunk_lineages_valid,
            "versions": ingested_versions,
            "lineage_reports": lineage_checks,
        }

        # ------------------------------------------------------------------
        # Stage 2: hybrid-rag-eval (BM25 + dense + RRF retrieval & metrics)
        # ------------------------------------------------------------------
        rag_docs: list[Document] = []
        chunk_by_id: dict[str, Any] = {}
        relevance_map: dict[str, float] = {}
        for chunk in active_chunks:
            meta = doc_meta_by_id[chunk.doc_id]
            rag_docs.append(
                Document(
                    doc_id=chunk.chunk_id,
                    text=chunk.text,
                    embedding=meta["embedding"],
                    metadata={
                        "parent_doc_id": chunk.doc_id,
                        "span_id": meta["span_id"],
                        "tenant_id": tenant_id,
                    },
                )
            )
            chunk_by_id[chunk.chunk_id] = chunk
            if meta["relevance"] > 0.0:
                relevance_map[chunk.chunk_id] = meta["relevance"]

        query_raw = cfg["query"]
        query_case = QueryCase(
            query_id=str(query_raw["query_id"]),
            text=str(query_raw["text"]),
            embedding=tuple(float(v) for v in query_raw["embedding"]),
            relevance=relevance_map,
        )

        rrf_k = int(cfg["rrf_k"])
        bm25_weight = float(cfg["bm25_weight"])
        dense_weight = float(cfg["dense_weight"])
        top_k = min(int(cfg["top_k"]), len(rag_docs))

        retriever = HybridRetriever(rag_docs)
        hybrid_hits = retriever.search_hybrid(
            query_case.text,
            query_case.embedding,
            rrf_k=rrf_k,
            bm25_weight=bm25_weight,
            dense_weight=dense_weight,
            top_k=top_k,
        )
        hybrid_eval_report = evaluate_method(
            "hybrid_rrf",
            retriever,
            [query_case],
            recall_ks=(1, 3, 5),
            rrf_k=rrf_k,
            bm25_weight=bm25_weight,
            dense_weight=dense_weight,
            top_k=max(top_k, 5),
        )
        rag_bench = hybrid_rag_eval_run_benchmark(
            rag_docs,
            [query_case],
            recall_ks=(1, 3, 5),
            rrf_k=rrf_k,
            bm25_weight=bm25_weight,
            dense_weight=dense_weight,
            top_k=max(top_k, 5),
        )

        ranked_hit_dicts: list[dict[str, Any]] = []
        for hit in hybrid_hits:
            chunk = chunk_by_id[hit.doc_id]
            meta = doc_meta_by_id[chunk.doc_id]
            ranked_hit_dicts.append(
                {
                    "chunk_id": hit.doc_id,
                    "doc_id": chunk.doc_id,
                    "span_id": meta["span_id"],
                    "rank": hit.rank,
                    "score": round(hit.score, 6),
                    "bm25_score": round(hit.bm25_score, 6) if hit.bm25_score is not None else None,
                    "dense_score": round(hit.dense_score, 6) if hit.dense_score is not None else None,
                }
            )

        stage_hybrid_rag = {
            "query_id": query_case.query_id,
            "query_text": query_case.text,
            "rrf_k": rrf_k,
            "bm25_weight": bm25_weight,
            "dense_weight": dense_weight,
            "indexed_chunks": len(rag_docs),
            "mean_ndcg_at_10": round(hybrid_eval_report.mean_ndcg_at_10, 4),
            "mean_mrr": round(hybrid_eval_report.mean_mrr, 4),
            "mean_recall_at_k": {
                str(k): round(v, 4) for k, v in hybrid_eval_report.mean_recall_at_k.items()
            },
            "method_comparison": {
                name: {
                    "mean_ndcg_at_10": round(rep.mean_ndcg_at_10, 4),
                    "mean_mrr": round(rep.mean_mrr, 4),
                }
                for name, rep in rag_bench.reports.items()
            },
            "top_hits": ranked_hit_dicts,
        }

        # ------------------------------------------------------------------
        # Stage 3: context-budgeter (window allocation & eviction telemetry)
        # ------------------------------------------------------------------
        window_limit = int(cfg["window_limit"])
        reserve_output = min(int(cfg["reserve_output"]), max(0, window_limit - 32))
        context_items: list[ContextItem] = [
            ContextItem(
                item_id="sys-grounding",
                section="system",
                content=str(cfg["system_prompt"]),
                priority=10.0,
                required=True,
                recency=1.0,
                truncatable=False,
            )
        ]

        hit_by_item_id: dict[str, dict[str, Any]] = {}
        for rank_idx, hit_info in enumerate(ranked_hit_dicts, start=1):
            chunk = chunk_by_id[hit_info["chunk_id"]]
            item_id = f"ret-{hit_info['span_id']}-{rank_idx}"
            hit_by_item_id[item_id] = {
                "chunk_id": chunk.chunk_id,
                "doc_id": chunk.doc_id,
                "span_id": hit_info["span_id"],
                "text": chunk.text,
            }
            context_items.append(
                ContextItem(
                    item_id=item_id,
                    section="retrieval",
                    content=f"[{hit_info['span_id']}] {chunk.text}",
                    priority=round(max(0.5, 5.0 - 0.5 * (rank_idx - 1)), 3),
                    required=False,
                    recency=round(max(0.1, 1.0 - 0.1 * (rank_idx - 1)), 3),
                    truncatable=True,
                )
            )

        for hist in cfg.get("history", []):
            context_items.append(
                ContextItem(
                    item_id=str(hist["item_id"]),
                    section="history",
                    content=str(hist["content"]),
                    priority=float(hist.get("priority", 0.3)),
                    required=False,
                    recency=float(hist.get("recency", 0.5)),
                    truncatable=True,
                )
            )

        budget_cfg = BudgetConfig(
            window_limit=window_limit,
            reserve_output=reserve_output,
            framing_overhead=12,
            per_item_overhead=4,
            quotas={
                "system": SectionQuota(min_tokens=0, max_tokens=max(40, window_limit // 2)),
                "retrieval": SectionQuota(min_tokens=0, max_tokens=window_limit),
                "history": SectionQuota(min_tokens=0, max_tokens=max(24, window_limit // 2)),
            },
            strict_required=False,
        )

        try:
            base_alloc = allocate_budget(context_items, budget_cfg)
            eviction_plan = pack_with_eviction(
                context_items, budget_cfg, pin_static_system_prefix=True
            )
            alloc_report = eviction_plan.report
            telemetry = eviction_plan.telemetry
            budget_overflow = False
        except BudgetOverflowError:
            # Fallback with non-required system item if user passes an ultra-tiny window
            relaxed_items = [
                ContextItem(
                    item_id=it.item_id,
                    section=it.section,
                    content=it.content,
                    priority=it.priority,
                    required=False,
                    recency=it.recency,
                    truncatable=True,
                )
                for it in context_items
            ]
            base_alloc = allocate_budget(relaxed_items, budget_cfg)
            eviction_plan = pack_with_eviction(
                relaxed_items, budget_cfg, pin_static_system_prefix=False
            )
            alloc_report = eviction_plan.report
            telemetry = eviction_plan.telemetry
            budget_overflow = True

        packed_ids = {item.item_id for item in alloc_report.packed}
        stage_context_budgeter = {
            "window_limit": alloc_report.window_limit,
            "reserve_output": alloc_report.reserve_output,
            "available_budget": alloc_report.available_budget,
            "used_tokens": alloc_report.used_tokens,
            "remaining_tokens": alloc_report.remaining_tokens,
            "utilization": round(alloc_report.utilization, 4),
            "baseline_used_tokens": base_alloc.used_tokens,
            "packed_count": len(alloc_report.packed),
            "dropped_count": len(alloc_report.dropped),
            "evicted_count": telemetry.evicted_count,
            "evicted_tokens": telemetry.evicted_tokens,
            "truncated_count": telemetry.truncated_count,
            "budget_overflow_fallback": budget_overflow,
            "prefix_cache_hash": eviction_plan.prefix_cache_hash,
            "section_usage": dict(alloc_report.section_usage),
            "packed_item_ids": [p.item_id for p in alloc_report.packed],
            "dropped_items": [d.to_dict() for d in alloc_report.dropped],
        }

        # ------------------------------------------------------------------
        # Stage 4: citation-verifier (sentence grounding & contradictions)
        # ------------------------------------------------------------------
        packed_by_span: dict[str, dict[str, Any]] = {}
        for item_id, info in hit_by_item_id.items():
            if item_id in packed_ids:
                sid = info["span_id"]
                if sid not in packed_by_span:
                    packed_by_span[sid] = {
                        "doc_id": info["doc_id"],
                        "span_id": sid,
                        "texts": [info["text"]],
                        "chunk_ids": [info["chunk_id"]],
                    }
                else:
                    packed_by_span[sid]["texts"].append(info["text"])
                    packed_by_span[sid]["chunk_ids"].append(info["chunk_id"])

        packed_spans: list[SourceSpan] = []
        span_text_by_id: dict[str, str] = {}
        for sid, entry in packed_by_span.items():
            merged_text = " ".join(entry["texts"])
            span = SourceSpan(
                doc_id=entry["doc_id"],
                span_id=sid,
                text=merged_text,
                metadata={"chunk_ids": entry["chunk_ids"], "tenant_id": tenant_id},
            )
            packed_spans.append(span)
            span_text_by_id[sid] = merged_text

        all_retrieval_evicted = len(packed_spans) == 0
        spans_for_verifier = (
            packed_spans
            if packed_spans
            else [
                SourceSpan(
                    doc_id="__evicted__",
                    span_id="__evicted__",
                    text="No retrieval spans survived context budgeting.",
                    metadata={"evicted": True, "tenant_id": tenant_id},
                )
            ]
        )

        min_cov = float(cfg.get("min_token_coverage", 0.60))
        verify_cfg = VerificationConfig(
            min_token_coverage=min_cov,
            partial_token_coverage=min(0.35, min_cov),
            require_explicit_citation=True,
            require_numeric_exactness=True,
            detect_negation_conflict=True,
        )
        verification_report = verify_answer(
            str(cfg["candidate_answer"]),
            spans_for_verifier,
            config=verify_cfg,
        )

        contradiction_details: list[dict[str, Any]] = []
        total_contradiction_findings = 0
        for claim in verification_report.claims:
            for cited_id in claim.cited_ids:
                source_text = span_text_by_id.get(cited_id)
                if source_text is not None:
                    c_report = detect_contradictions(claim.clean_text, source_text)
                    if c_report.has_contradiction:
                        total_contradiction_findings += len(c_report.findings)
                        contradiction_details.append(
                            {
                                "claim_index": claim.claim_index,
                                "cited_id": cited_id,
                                "contradiction_score": round(c_report.contradiction_score, 4),
                                "findings": [f.to_dict() for f in c_report.findings],
                            }
                        )

        stage_citation_verifier = {
            "candidate_answer": str(cfg["candidate_answer"]),
            "available_span_ids": [s.span_id for s in packed_spans],
            "all_retrieval_evicted": all_retrieval_evicted,
            "total_claims": verification_report.total_claims,
            "supported_count": verification_report.supported_count,
            "partially_supported_count": verification_report.partially_supported_count,
            "unsupported_count": verification_report.unsupported_count,
            "contradicted_count": verification_report.contradicted_count,
            "missing_citation_count": verification_report.missing_citation_count,
            "invalid_citation_count": verification_report.invalid_citation_count,
            "grounded_ratio": round(verification_report.grounded_ratio, 4),
            "contradiction_finding_count": total_contradiction_findings,
            "contradictions": contradiction_details,
            "claims": [c.to_dict() for c in verification_report.claims],
        }

        # ------------------------------------------------------------------
        # Stage 5: lineage-guard (schema contract & freshness propagation)
        # ------------------------------------------------------------------
        contract = SchemaContract(
            contract_id=f"vericite-{tenant_id}-index",
            version="1.0.0",
            columns=(
                ColumnSpec(name="chunk_id", dtype="string", nullable=False, required=True),
                ColumnSpec(name="doc_id", dtype="string", nullable=False, required=True),
                ColumnSpec(name="tenant_id", dtype="string", nullable=False, required=True),
                ColumnSpec(name="embedding", dtype="vector", nullable=False, required=True),
                ColumnSpec(name="indexed_at", dtype="timestamp", nullable=False, required=True),
            ),
            allow_extra_columns=False,
        )

        lineage_raw = cfg["lineage"]
        leaf_node_id = str(lineage_raw["leaf_node_id"])
        nodes: list[ProvenanceNode] = []
        for n in lineage_raw["nodes"]:
            node_digest = str(n["digest"])
            if n["node_id"] == leaf_node_id:
                node_digest = f"merkle:{corpus_root[:16]}"
            nodes.append(
                ProvenanceNode(
                    node_id=str(n["node_id"]),
                    kind=str(n["kind"]),
                    digest=node_digest,
                    produced_at=str(n["produced_at"]),
                    upstream_ids=tuple(str(u) for u in n.get("upstream_ids", ())),
                    metadata={"tenant_id": tenant_id},
                )
            )

        policy = FreshnessPolicy(
            max_slice_age_hours=float(cfg["max_age_hours"]),
            max_upstream_age_hours=float(cfg["max_upstream_age_hours"]),
            max_clock_skew_seconds=300.0,
            min_row_count=1,
            require_monotonic_lineage=True,
        )

        dataset_slice = DatasetSlice(
            slice_id=f"{lineage_raw['slice_id']}-{tenant_id}",
            purpose="retrieval",
            schema_columns={
                "chunk_id": {"dtype": "string", "null_ratio": 0.0},
                "doc_id": {"dtype": "string", "null_ratio": 0.0},
                "tenant_id": {"dtype": "string", "null_ratio": 0.0},
                "embedding": {"dtype": "vector", "null_ratio": 0.0},
                "indexed_at": {"dtype": "timestamp", "null_ratio": 0.0},
            },
            produced_at=str(lineage_raw["produced_at"]),
            row_count=max(1, len(active_chunks)),
            provenance_graph=tuple(nodes),
            leaf_node_id=leaf_node_id,
        )

        lineage_report = validate_slice(
            dataset_slice, contract, policy, evaluated_at=evaluated_at
        )
        staleness_report = propagate_upstream_staleness(
            dataset_slice, policy, evaluated_at=evaluated_at
        )

        stage_lineage_guard = {
            "slice_id": lineage_report.slice_id,
            "allowed": lineage_report.allowed,
            "status": lineage_report.status,
            "lineage_fingerprint": lineage_report.lineage_fingerprint,
            "slice_age_hours": round(lineage_report.slice_age_hours, 3),
            "oldest_upstream_age_hours": round(lineage_report.oldest_upstream_age_hours, 3),
            "max_slice_age_hours": policy.max_slice_age_hours,
            "max_upstream_age_hours": policy.max_upstream_age_hours,
            "violation_count": len(lineage_report.violations),
            "violations": [v.to_dict() for v in lineage_report.violations],
            "directly_stale_ids": list(staleness_report.directly_stale_ids),
            "propagated_stale_ids": list(staleness_report.propagated_stale_ids),
            "fresh_ids": list(staleness_report.fresh_ids),
        }

        # ------------------------------------------------------------------
        # Decision & Unified Summary
        # ------------------------------------------------------------------
        has_block = (
            (not lineage_report.allowed)
            or (not all_chunk_lineages_valid)
            or all_retrieval_evicted
            or (verification_report.contradicted_count > 0)
            or (total_contradiction_findings > 0)
            or (verification_report.grounded_ratio < 0.5)
        )
        has_warn = (not has_block) and (
            telemetry.evicted_count > 0
            or len(alloc_report.dropped) > 0
            or telemetry.truncated_count > 0
            or verification_report.grounded_ratio < 0.9
            or len(staleness_report.propagated_stale_ids) > 0
            or hybrid_eval_report.mean_ndcg_at_10 < 0.7
        )

        if has_block:
            decision = "block"
        elif has_warn:
            decision = "warn"
        else:
            decision = "pass"

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        return {
            "product": self.product_name,
            "status": "ok",
            "decision": decision,
            "scenario_id": cfg["scenario_id"],
            "tenant_id": tenant_id,
            "elapsed_ms": elapsed_ms,
            "wrapped_packages": list(self.wrapped_packages),
            "stages": {
                "chunk_provenance": stage_chunk_provenance,
                "hybrid_rag_eval": stage_hybrid_rag,
                "context_budgeter": stage_context_budgeter,
                "citation_verifier": stage_citation_verifier,
                "lineage_guard": stage_lineage_guard,
            },
            "summary": {
                "decision": decision,
                "tenant_id": tenant_id,
                "corpus_root": corpus_root,
                "active_chunks": len(active_chunks),
                "hybrid_ndcg_at_10": round(hybrid_eval_report.mean_ndcg_at_10, 4),
                "hybrid_mrr": round(hybrid_eval_report.mean_mrr, 4),
                "budget_utilization": round(alloc_report.utilization, 4),
                "evicted_items": telemetry.evicted_count,
                "dropped_items": len(alloc_report.dropped),
                "grounded_ratio": round(verification_report.grounded_ratio, 4),
                "contradiction_count": verification_report.contradicted_count + total_contradiction_findings,
                "lineage_allowed": lineage_report.allowed,
                "lineage_status": lineage_report.status,
                "stale_nodes": len(staleness_report.directly_stale_ids)
                + len(staleness_report.propagated_stale_ids),
            },
        }

    def run_demo(self, scenario_id: str | None = None) -> dict[str, Any]:
        """Run the default or specified VeriCite scenario."""
        return self.run_workflow(scenario_id=scenario_id)

    def run_benchmark(self) -> dict[str, Any]:
        """Invoke each wrapped package's real benchmark and return timing metrics."""
        total_t0 = time.perf_counter()
        results: dict[str, Any] = {}

        t0 = time.perf_counter()
        rag_res = hybrid_rag_eval_run_scale_benchmark(num_docs=60, num_queries=6, dim=8, seed=42)
        results["hybrid-rag-eval"] = {
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "summary": rag_res,
        }

        t0 = time.perf_counter()
        cp_res = chunk_provenance_run_benchmark(num_docs=10, paragraphs_per_doc=5)
        results["chunk-provenance"] = {
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "summary": cp_res,
        }

        t0 = time.perf_counter()
        cv_res = citation_verifier.run_benchmark(num_claims=60, num_spans=20, seed=42)
        results["citation-verifier"] = {
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "summary": cv_res,
        }

        t0 = time.perf_counter()
        cb_res = context_budgeter.run_benchmark(num_items=120, rounds=2, window_limit=1200)
        results["context-budgeter"] = {
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "summary": cb_res,
        }

        t0 = time.perf_counter()
        lg_res = lineage_guard.run_benchmark(num_layers=10, width=6, num_columns=20)
        results["lineage-guard"] = {
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "summary": lg_res,
        }

        total_ms = round((time.perf_counter() - total_t0) * 1000.0, 3)
        return {
            "product": self.product_name,
            "status": "ok",
            "elapsed_ms": total_ms,
            "packages_benchmarked": len(results),
            "wrapped_packages": list(self.wrapped_packages),
            "results": results,
        }


ProductEngine = VeriCiteEngine


def run_demo(scenario_id: str | None = None) -> dict[str, Any]:
    """Module-level convenience wrapper for running a VeriCite demo scenario."""
    return VeriCiteEngine().run_demo(scenario_id=scenario_id)


def run_benchmark() -> dict[str, Any]:
    """Module-level convenience wrapper for running the VeriCite benchmark suite."""
    return VeriCiteEngine().run_benchmark()
