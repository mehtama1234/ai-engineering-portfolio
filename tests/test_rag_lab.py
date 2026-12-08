"""Unit, invariant, validation, CLI, HTML hygiene, and Node.js Python<->JS parity tests for Track 2 (rag_lab)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for p in (str(SRC_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from build_site import page_shell
from rag_lab_page import build_rag_lab_html

from ai_jobs.rag_lab import (
    _STOPWORDS,
    BENCHMARK_QUERIES,
    CONCEPT_KEYS,
    CONCEPT_LEXICON,
    CORPUS_DOCS,
    DEFAULT_CONFIG,
    PIPELINE_LABELS,
    PIPELINES,
    chunk_corpus,
    handle_query_request,
    list_catalog,
    load_or_run_receipt,
    run_benchmark,
    run_query,
    sign_receipt,
    verify_rag_suite,
    verify_receipt,
)
from ai_jobs.rag_lab import main as rag_main

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


class _HtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.text_chunks: list[str] = []
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip_depth += 1
        attr_map = dict(attrs)
        if tag == "link" and attr_map.get("href"):
            self.refs.append(("link", attr_map["href"] or ""))
        if tag in ("script", "img") and attr_map.get("src"):
            self.refs.append((tag, attr_map["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.text_chunks.append(data)


def test_catalog_integrity_and_deep_copy_isolation():
    cat = list_catalog()
    assert len(cat["corpus_docs"]) == 12
    assert len(cat["benchmark_queries"]) == 24
    assert tuple(cat["pipelines"]) == ("bm25_only", "dense_only", "hybrid_rrf", "hybrid_rerank")

    counts = {
        c: sum(1 for q in cat["benchmark_queries"] if q["category"] == c)
        for c in ("lexical", "semantic", "multi_facet")
    }
    assert counts == {"lexical": 8, "semantic": 8, "multi_facet": 8}

    # Mutating returned copy must not mutate module constants
    cat["corpus_docs"][0]["title"] = "MUTATED"
    cat["benchmark_queries"][0]["query"] = "MUTATED"
    assert CORPUS_DOCS[0]["title"] != "MUTATED"
    assert BENCHMARK_QUERIES[0]["query"] != "MUTATED"


def test_benchmark_quality_invariants_and_modality_complementarity():
    bench = run_benchmark(DEFAULT_CONFIG)
    assert bench["corpus_docs"] == 12
    assert bench["queries_total"] == 24
    assert bench["total_chunks"] > 12
    assert bench["mode"] == "live_python_retriever"

    pipes = bench["pipelines"]
    bm25 = pipes["bm25_only"]
    dense = pipes["dense_only"]
    rrf = pipes["hybrid_rrf"]
    rerank = pipes["hybrid_rerank"]

    # hybrid_rerank strictly beats both single-modality baselines on all 3 quality metrics
    for baseline in (bm25, dense):
        assert rerank["recall_at_k"] > baseline["recall_at_k"]
        assert rerank["mrr"] > baseline["mrr"]
        assert rerank["ndcg_at_5"] > baseline["ndcg_at_5"]

    # Cross-encoder reranker improves over RRF
    assert rerank["ndcg_at_5"] >= rrf["ndcg_at_5"]
    assert rerank["mrr"] > rrf["mrr"]

    # Genuine modality complementarity
    cats = bench["per_category"]
    assert cats["lexical"]["bm25_only"]["mrr"] > cats["lexical"]["dense_only"]["mrr"]
    assert cats["semantic"]["dense_only"]["mrr"] > cats["semantic"]["bm25_only"]["mrr"]

    # Monotonic latency ordering
    assert (
        bm25["p95_latency_ms"]
        < dense["p95_latency_ms"]
        < rrf["p95_latency_ms"]
        < rerank["p95_latency_ms"]
    )


def test_chunking_monotonicity_and_token_efficiency():
    small_chunks = chunk_corpus(chunk_size=45, chunk_overlap=10)
    large_chunks = chunk_corpus(chunk_size=120, chunk_overlap=15)
    assert len(small_chunks) > len(large_chunks)

    small_bench = run_benchmark({**DEFAULT_CONFIG, "chunk_size": 45, "chunk_overlap": 10})
    large_bench = run_benchmark({**DEFAULT_CONFIG, "chunk_size": 120, "chunk_overlap": 15})
    assert small_bench["total_chunks"] == len(small_chunks)
    assert large_bench["total_chunks"] == len(large_chunks)
    assert (
        small_bench["pipelines"]["hybrid_rerank"]["avg_context_tokens"]
        < large_bench["pipelines"]["hybrid_rerank"]["avg_context_tokens"]
    )
    assert small_bench["pipelines"]["hybrid_rerank"]["token_efficiency"] > 0.0


def test_run_query_and_handle_query_request_contract():
    res = run_query("ERR_KV_OOM_413 block_size=16", DEFAULT_CONFIG)
    assert res["num_chunks"] > 12
    assert res["pipeline"] == "hybrid_rerank"
    assert len(res["results"]) == DEFAULT_CONFIG["top_k"]
    top1 = res["results"][0]
    assert top1["rank"] == 1
    assert top1["doc_id"] == "DOC-01"
    assert top1["bm25_score"] > 0
    assert top1["rerank_score"] > 0
    assert "err_kv_oom_413" in top1["matched_terms"]

    # Wave 2 API handler with include_benchmark=True (default) and omitted query
    api_default = handle_query_request({})
    assert api_default["query"] == BENCHMARK_QUERIES[0]["query"]
    assert "benchmark" in api_default
    assert api_default["benchmark"]["queries_total"] == 24
    assert api_default["mode"] == "live_python_retriever"

    # Wave 2 API handler with include_benchmark=False
    api_no_bench = handle_query_request(
        {
            "query": "barge-in cancel rpc 200ms",
            "pipeline": "bm25_only",
            "top_k": 3,
            "include_benchmark": False,
        }
    )
    assert "benchmark" not in api_no_bench
    assert len(api_no_bench["results"]) == 3
    assert api_no_bench["results"][0]["doc_id"] == "DOC-09"


def test_strict_input_validation():
    with pytest.raises(ValueError):
        run_query("", DEFAULT_CONFIG)
    with pytest.raises(ValueError):
        run_query("   ", DEFAULT_CONFIG)
    with pytest.raises(ValueError):
        handle_query_request("not-a-dict")  # type: ignore[arg-type]
    with pytest.raises(KeyError):
        handle_query_request({"unknown_key": 123})
    with pytest.raises(KeyError):
        run_benchmark({"pipeline": "nonexistent_pipeline"})
    with pytest.raises(ValueError):
        run_benchmark({"chunk_size": 40, "chunk_overlap": 30})
    with pytest.raises(TypeError):
        run_benchmark({"chunk_size": True})  # bool rejected as int
    with pytest.raises(ValueError):
        run_benchmark({"top_k": 0})
    with pytest.raises(ValueError):
        run_benchmark({"top_k": 11})
    with pytest.raises(ValueError):
        run_benchmark({"rrf_k": 5})
    with pytest.raises(TypeError):
        handle_query_request({"include_benchmark": "yes"})
    with pytest.raises(ValueError):
        handle_query_request({"query": "", "include_benchmark": False})


def test_receipt_signing_tamper_detection_and_cli(tmp_path: Path):
    out_file = tmp_path / "rag_receipt.json"
    rc = rag_main(["--verify-all", "--out", str(out_file)])
    assert rc == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == 8
    assert receipt["invariants_total"] == 8
    assert verify_receipt(receipt) is True

    # Deterministic canonical hash across repeated runs
    receipt2 = verify_rag_suite(write_receipt=False)
    assert receipt2["receipt_sha256"] == receipt["receipt_sha256"]

    # CLI verify-receipt passes on valid receipt
    assert rag_main(["--verify-receipt", str(out_file)]) == 0
    assert rag_main(["--list"]) == 0

    # Tamper detection
    tampered = dict(receipt)
    tampered["invariants_passed"] = 7
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert rag_main(["--verify-receipt", str(tampered_path)]) == 1
    assert rag_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1

    # sign_receipt & load_or_run_receipt
    signed = sign_receipt({"x": 1, "y": [2, 3]})
    assert verify_receipt(signed) is True
    assert verify_receipt({"receipt_sha256": "short"}) is False
    loaded = load_or_run_receipt(out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_rag_lab_html_hygiene_and_dual_mode():
    receipt = verify_rag_suite(write_receipt=False)
    html_out = build_rag_lab_html(page_shell, receipt=receipt)

    assert 'fetch("runtime-mode.json")' in html_out
    assert "assets/runtime-mode.json" not in html_out
    assert "/api/rag-lab/query" in html_out
    assert '<svg class="sd-svg"' in html_out
    assert "kit/tokens.css" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for label in PIPELINE_LABELS.values():
        assert label in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Found banned cliche '{cliche}' in rag-lab HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_rag_lab_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_rag_lab_html(page_shell)
    match = re.search(
        r"(function round4\(v\)[\s\S]*?function runRagBenchmarkStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_retriever\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate runRagQueryStatic/runRagBenchmarkStatic in generated HTML"
    js_engine = match.group(1)

    query_cases = [
        (BENCHMARK_QUERIES[0]["query"], {"chunk_size": 70, "chunk_overlap": 15, "top_k": 5, "rrf_k": 60, "pipeline": "hybrid_rerank"}),
        (BENCHMARK_QUERIES[9]["query"], {"chunk_size": 70, "chunk_overlap": 15, "top_k": 5, "rrf_k": 60, "pipeline": "dense_only"}),
        (BENCHMARK_QUERIES[17]["query"], {"chunk_size": 55, "chunk_overlap": 10, "top_k": 4, "rrf_k": 40, "pipeline": "hybrid_rrf"}),
        (BENCHMARK_QUERIES[3]["query"], {"chunk_size": 90, "chunk_overlap": 20, "top_k": 6, "rrf_k": 60, "pipeline": "bm25_only"}),
    ]
    bench_configs = [
        dict(DEFAULT_CONFIG),
        {"chunk_size": 50, "chunk_overlap": 10, "top_k": 4, "rrf_k": 45, "pipeline": "hybrid_rerank"},
    ]

    harness = (
        f"const CORPUS_DOCS = {json.dumps(CORPUS_DOCS)};\n"
        f"const BENCHMARK_QUERIES = {json.dumps(BENCHMARK_QUERIES)};\n"
        f"const CONCEPT_LEXICON = {json.dumps(CONCEPT_LEXICON)};\n"
        f"const CONCEPT_KEYS = {json.dumps(list(CONCEPT_KEYS))};\n"
        f"const PIPELINES = {json.dumps(list(PIPELINES))};\n"
        f"const PIPELINE_LABELS = {json.dumps(PIPELINE_LABELS)};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"const STOPWORDS = new Set({json.dumps(sorted(_STOPWORDS))});\n"
        f"{js_engine}\n"
        f"const qCases = {json.dumps(query_cases)};\n"
        f"const bConfigs = {json.dumps(bench_configs)};\n"
        "const qOut = qCases.map(([q, c]) => runRagQueryStatic(q, c));\n"
        "const bOut = bConfigs.map(c => runRagBenchmarkStatic(c));\n"
        "console.log(JSON.stringify({ qOut, bOut }));\n"
    )
    proc = subprocess.run(
        [node_bin],
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=15,
    )
    parsed = json.loads(proc.stdout)

    for (q_text, cfg), js_q in zip(query_cases, parsed["qOut"]):
        py_q = run_query(q_text, cfg)
        assert js_q["mode"] == "static_browser_retriever"
        assert js_q["num_chunks"] == py_q["num_chunks"]
        assert [r["chunk_id"] for r in js_q["results"]] == [r["chunk_id"] for r in py_q["results"]]
        assert abs(js_q["pipeline_summary"]["p95_latency_ms"] - py_q["pipeline_summary"]["p95_latency_ms"]) <= 0.01
        assert js_q["pipeline_summary"]["context_tokens_used"] == py_q["pipeline_summary"]["context_tokens_used"]
        for jr, pr in zip(js_q["results"], py_q["results"]):
            for field in ("bm25_score", "dense_score", "rrf_score", "rerank_score"):
                assert abs(jr[field] - pr[field]) <= 0.005, (
                    f"Drift in {field} for {pr['chunk_id']}: py={pr[field]} vs js={jr[field]}"
                )

    for cfg, js_b in zip(bench_configs, parsed["bOut"]):
        py_b = run_benchmark(cfg)
        assert js_b["mode"] == "static_browser_retriever"
        assert js_b["total_chunks"] == py_b["total_chunks"]
        for p in PIPELINES:
            for metric in ("recall_at_k", "mrr", "ndcg_at_5", "p95_latency_ms", "avg_context_tokens", "token_efficiency"):
                py_v = py_b["pipelines"][p][metric]
                js_v = js_b["pipelines"][p][metric]
                assert abs(js_v - py_v) <= 0.005, (
                    f"Benchmark drift in {p}.{metric}: py={py_v} vs js={js_v}"
                )
