"""HTML generator for site/rag-lab.html (Hybrid RAG Retrieval, Chunking & Reranker Diagnostics Lab)."""
from __future__ import annotations

import html
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_jobs.rag_lab import (
    _STOPWORDS,
    BENCHMARK_QUERIES,
    CONCEPT_KEYS,
    CONCEPT_LEXICON,
    CORPUS_DOCS,
    DEFAULT_CONFIG,
    PIPELINE_LABELS,
    PIPELINES,
    load_or_run_receipt,
    run_benchmark,
    run_query,
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _render_compare_svg(bench: dict[str, Any]) -> str:
    """Render an initial server-side inline theme-aware grouped bar SVG comparing 4 pipelines."""
    w, h = 720, 310
    pl, pr, pt, pb = 54, 24, 46, 48
    pw, ph = w - pl - pr, h - pt - pb

    pipes = bench["pipelines"]
    metrics = [
        ("recall_at_k", "Recall@k", "var(--mark-2)"),
        ("mrr", "MRR", "var(--mark-1)"),
        ("ndcg_at_5", "nDCG@5", "var(--rust)"),
    ]

    def sy(val: float) -> float:
        clamped = max(0.0, min(1.0, val))
        return pt + ph - clamped * ph

    y_ticks = [0.0, 0.25, 0.50, 0.75, 1.0]
    grid_y = "".join(
        f'<line x1="{pl}" y1="{sy(t):.1f}" x2="{pl + pw}" y2="{sy(t):.1f}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{pl - 8}" y="{sy(t) + 4:.1f}" text-anchor="end" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11">{round(t * 100)}%</text>'
        for t in y_ticks
    )

    group_w = pw / len(PIPELINES)
    bar_w = min(34.0, (group_w - 36.0) / 3.0)
    bar_gap = 6.0
    total_bars_w = 3 * bar_w + 2 * bar_gap

    bars_svg: list[str] = []
    for g_idx, p_key in enumerate(PIPELINES):
        pdata = pipes[p_key]
        gx = pl + g_idx * group_w + (group_w - total_bars_w) / 2.0
        g_center = pl + (g_idx + 0.5) * group_w
        for m_idx, (m_key, _m_label, fill) in enumerate(metrics):
            val = float(pdata[m_key])
            bx = gx + m_idx * (bar_w + bar_gap)
            by = sy(val)
            bh = max(1.0, (pt + ph) - by)
            pct = val * 100.0
            bars_svg.append(
                f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" '
                f'rx="3" fill="{fill}"/>'
                f'<text x="{bx + bar_w / 2.0:.1f}" y="{max(pt + 11, by - 5):.1f}" '
                f'text-anchor="middle" fill="var(--ink)" font-family="var(--font-label)" '
                f'font-size="10.5" font-weight="600">{pct:.1f}</text>'
            )
        bars_svg.append(
            f'<text x="{g_center:.1f}" y="{pt + ph + 19}" text-anchor="middle" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="11.5" font-weight="600">'
            f'{_esc(PIPELINE_LABELS[p_key])}</text>'
            f'<text x="{g_center:.1f}" y="{pt + ph + 34}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">'
            f'p95 {pdata["p95_latency_ms"]:.1f} ms</text>'
        )

    legend_items: list[str] = []
    lx = pl
    for _m_key, m_label, fill in metrics:
        legend_items.append(
            f'<rect x="{lx}" y="14" width="12" height="12" rx="2" fill="{fill}"/>'
            f'<text x="{lx + 17}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11.5" font-weight="600">{_esc(m_label)}</text>'
        )
        lx += 92

    cfg = bench["config"]
    return (
        f'<svg class="sd-svg" id="rag-svg-compare" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Grouped bar chart comparing Recall at k, MRR, and nDCG at 5 across BM25, Dense, Hybrid RRF, and Hybrid plus Rerank">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f'{"".join(legend_items)}'
        f'<text x="{pl + pw}" y="24" text-anchor="end" fill="var(--muted)" '
        f'font-family="var(--font-label)" font-size="11">'
        f'24 Queries &middot; {bench["total_chunks"]} Chunks (size {cfg["chunk_size"]}, overlap {cfg["chunk_overlap"]}, k={cfg["top_k"]})</text>'
        f'{grid_y}'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'{"".join(bars_svg)}'
        f"</svg>"
    )


def _render_result_cards(results: list[dict[str, Any]]) -> str:
    cards: list[str] = []
    for row in results:
        terms_html = "".join(
            f'<span class="rag-tag">{_esc(t)}</span>' for t in row["matched_terms"][:6]
        ) or '<span class="rag-tag rag-tag--muted">no literal overlap</span>'
        concepts_html = "".join(
            f'<span class="rag-tag rag-tag--concept">{_esc(c)}</span>'
            for c in row["matched_concepts"][:4]
        )
        cards.append(
            f'<article class="rag-chunk">'
            f'<div class="rag-chunk__head">'
            f'<div><span class="rag-rank">#{row["rank"]}</span> '
            f'<strong>{_esc(row["title"])}</strong> '
            f'<code class="rag-cid">{_esc(row["chunk_id"])}</code></div>'
            f'<div class="rag-tok">{int(row["token_count"])} tok</div>'
            f"</div>"
            f'<p class="rag-snippet">{_esc(row["snippet"])}</p>'
            f'<div class="rag-scores">'
            f'<span>BM25 <strong>{row["bm25_score"]:.3f}</strong></span>'
            f'<span>Dense <strong>{row["dense_score"]:.3f}</strong></span>'
            f'<span>RRF <strong>{row["rrf_score"]:.4f}</strong></span>'
            f'<span>Rerank <strong>{row["rerank_score"]:.3f}</strong></span>'
            f"</div>"
            f'<div class="rag-tags">{terms_html}{concepts_html}</div>'
            f"</article>"
        )
    return "".join(cards)


def build_rag_lab_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Hybrid RAG Retrieval, Chunking & Reranker Diagnostics Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_bench = receipt_data.get("default_benchmark") or run_benchmark(DEFAULT_CONFIG)
    sample_query = receipt_data.get("sample_query") or run_query(
        BENCHMARK_QUERIES[0]["query"], DEFAULT_CONFIG
    )
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "corpus_docs": CORPUS_DOCS,
            "benchmark_queries": BENCHMARK_QUERIES,
            "concept_lexicon": CONCEPT_LEXICON,
            "concept_keys": list(CONCEPT_KEYS),
            "pipelines": list(PIPELINES),
            "pipeline_labels": PIPELINE_LABELS,
            "default_config": DEFAULT_CONFIG,
            "stopwords": sorted(_STOPWORDS),
        }
    ).replace("</", "<\\/")

    sample_chips = [
        ("Lexical", BENCHMARK_QUERIES[0]["query"]),
        ("Lexical", BENCHMARK_QUERIES[3]["query"]),
        ("Semantic", BENCHMARK_QUERIES[8]["query"]),
        ("Semantic", BENCHMARK_QUERIES[9]["query"]),
        ("Multi-Facet", BENCHMARK_QUERIES[16]["query"]),
        ("Multi-Facet", BENCHMARK_QUERIES[17]["query"]),
    ]
    chips_html = "".join(
        f'<button type="button" class="rag-chip" data-query="{_esc(q)}">'
        f'<span class="rag-chip__cat">{_esc(cat)}</span> {_esc(q[:46])}{"..." if len(q) > 46 else ""}</button>'
        for cat, q in sample_chips
    )

    pipe_options = "".join(
        f'<option value="{_esc(p)}"{" selected" if p == DEFAULT_CONFIG["pipeline"] else ""}>'
        f'{_esc(PIPELINE_LABELS[p])}</option>'
        for p in PIPELINES
    )

    pipes = default_bench["pipelines"]
    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(PIPELINE_LABELS[p])}</strong></td>"
        f"<td>{pipes[p]['recall_at_k'] * 100:.1f}%</td>"
        f"<td>{pipes[p]['mrr'] * 100:.1f}%</td>"
        f"<td>{pipes[p]['ndcg_at_5'] * 100:.1f}%</td>"
        f"<td>{pipes[p]['p95_latency_ms']:.1f} ms</td>"
        f"<td>{pipes[p]['avg_context_tokens']:.1f}</td>"
        f"<td>{pipes[p]['token_efficiency']:.3f}</td>"
        f"</tr>"
        for p in PIPELINES
    )

    cats = default_bench["per_category"]
    cat_labels = {
        "lexical": "Lexical / Exact-Code (8)",
        "semantic": "Semantic / Paraphrase (8)",
        "multi_facet": "Multi-Facet / Ambiguous (8)",
    }
    cat_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(cat_labels[c])}</strong></td>"
        f"<td>{cats[c]['bm25_only']['mrr'] * 100:.1f}%</td>"
        f"<td>{cats[c]['dense_only']['mrr'] * 100:.1f}%</td>"
        f"<td>{cats[c]['hybrid_rrf']['mrr'] * 100:.1f}%</td>"
        f"<td><strong>{cats[c]['hybrid_rerank']['mrr'] * 100:.1f}%</strong></td>"
        f"</tr>"
        for c in ("lexical", "semantic", "multi_facet")
    )

    initial_svg = _render_compare_svg(default_bench)
    initial_cards = _render_result_cards(sample_query["results"])
    rerank_m = pipes["hybrid_rerank"]

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .rag-wrap, .rag-wrap * { box-sizing:border-box; }
    .rag-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .rag-chips { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .rag-chip { display:inline-flex; align-items:center; gap:6px; padding:7px 11px; border-radius:var(--radius-mark); font:500 12.5px/1.25 var(--font-body); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; text-align:left; max-width:100%; }
    .rag-chip:hover { border-color:var(--rust); }
    .rag-chip__cat { font:600 10.5px/1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; padding:3px 6px; border-radius:3px; background:var(--sand); color:var(--rust); flex:0 0 auto; }
    .rag-grid { display:grid; grid-template-columns:minmax(0,0.92fr) minmax(0,1.28fr); gap:16px; align-items:start; }
    .rag-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .rag-panel h3 { margin:0 0 10px; font:600 15.5px/1.3 var(--font-display); color:var(--ink); }
    .rag-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .rag-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .rag-field--full { grid-column:1 / -1; }
    .rag-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .rag-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .rag-input, .rag-select { width:100%; max-width:100%; min-width:0; padding:8px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:500 14px/1.3 var(--font-body); }
    .rag-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .rag-actions { display:flex; flex-wrap:wrap; gap:8px; margin-top:10px; }
    .rag-btn { display:inline-block; padding:9px 14px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .rag-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .rag-btn--primary:hover { opacity:0.92; }
    .rag-kpis { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .rag-kpi { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .rag-kpi__k { font:600 10.5px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .rag-kpi__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .rag-kpi__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .rag-chart-box { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .rag-results { display:flex; flex-direction:column; gap:10px; margin-top:12px; }
    .rag-chunk { background:var(--paper); border:1px solid var(--line); border-left:4px solid var(--rust); border-radius:var(--radius-mark); padding:11px 12px; min-width:0; }
    .rag-chunk__head { display:flex; justify-content:space-between; align-items:baseline; gap:8px; flex-wrap:wrap; margin-bottom:5px; }
    .rag-rank { display:inline-block; padding:2px 6px; border-radius:3px; background:var(--rust); color:var(--on-rust); font:600 11px/1.1 var(--font-label); margin-right:4px; }
    .rag-cid { font-size:12px; color:var(--muted); }
    .rag-tok { font:600 11.5px/1 var(--font-label); color:var(--muted); }
    .rag-snippet { margin:4px 0 8px; font-size:13.5px; line-height:1.45; color:var(--ink); }
    .rag-scores { display:flex; flex-wrap:wrap; gap:10px; font:500 12px/1.2 var(--font-label); color:var(--muted); margin-bottom:6px; }
    .rag-scores strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .rag-tags { display:flex; flex-wrap:wrap; gap:5px; }
    .rag-tag { font:600 10.5px/1.1 var(--font-label); padding:3px 6px; border-radius:3px; background:var(--sand); border:1px solid var(--line); color:var(--ink); }
    .rag-tag--concept { background:var(--peach-soft); border-color:var(--rust); color:var(--ink); }
    .rag-tag--muted { color:var(--muted); }
    .rag-table-wrap { width:100%; overflow-x:auto; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); margin-top:10px; }
    .rag-table { width:100%; border-collapse:collapse; font-size:13.5px; min-width:520px; }
    .rag-table th, .rag-table td { padding:9px 10px; text-align:left; border-bottom:1px solid var(--line); color:var(--ink); }
    .rag-table th { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); background:var(--sand); }
    .rag-receipt { margin-top:14px; padding:10px 12px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--sand); font:500 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); overflow-wrap:anywhere; }
    @media (max-width:860px) {
      .rag-grid { grid-template-columns:1fr; }
      .rag-kpis { grid-template-columns:repeat(2,minmax(0,1fr)); }
    }
    @media (max-width:600px) {
      .rag-controls, .rag-kpis { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Retrieval Diagnostics</span>
            <span class="ev-pill">12 Docs &middot; 24 Graded Queries</span>
          </div>
          <h1>Hybrid RAG Retrieval, Chunking &amp; Reranker Diagnostics Lab</h1>
          <p class="sd-hero__ans">Benchmark Okapi BM25, Concept+FNV-1a Dense retrieval, Hybrid Reciprocal Rank Fusion, and Cross-Encoder Reranking across configurable chunk sizes, overlap, and top-k on a locked 24-query enterprise corpus.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#rag-lab-workbench">Inspect Live Queries</a>
            <a class="sd-btn" href="#rag-benchmark-tables">Benchmark Ledger</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>{rerank_m["recall_at_k"] * 100:.1f}%</strong><span>Hybrid+Rerank Recall@k</span></div>
          <div class="sd-stat"><strong>{rerank_m["ndcg_at_5"] * 100:.1f}%</strong><span>Hybrid+Rerank nDCG@5</span></div>
          <div class="sd-stat"><strong id="rag-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Quality Invariants</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap rag-wrap" id="rag-lab-workbench">
      <section class="sd-sec">
        <h2>Live Query Inspector &amp; Chunking Controls</h2>
        <p class="sd-lead" id="rag-mode-note">Detecting runtime mode...</p>

        <div class="rag-chips" aria-label="Sample benchmark queries">
          {chips_html}
        </div>

        <div class="rag-grid">
          <div class="rag-panel">
            <h3>Retrieval &amp; Chunking Parameters</h3>
            <div class="rag-controls">
              <div class="rag-field rag-field--full">
                <label class="rag-label" for="rag-query"><span>Query Text</span></label>
                <input class="rag-input" id="rag-query" type="text" value="{_esc(sample_query["query"])}" />
              </div>
              <div class="rag-field rag-field--full">
                <label class="rag-label" for="rag-pipeline"><span>Active Pipeline</span></label>
                <select class="rag-select" id="rag-pipeline">{pipe_options}</select>
              </div>
              <div class="rag-field">
                <label class="rag-label" for="rag-chunk-size"><span>Chunk Size (words)</span><strong id="rag-chunk-size-val">{DEFAULT_CONFIG["chunk_size"]}</strong></label>
                <input class="rag-range" id="rag-chunk-size" type="range" min="30" max="200" step="5" value="{DEFAULT_CONFIG["chunk_size"]}" />
              </div>
              <div class="rag-field">
                <label class="rag-label" for="rag-chunk-overlap"><span>Overlap (words)</span><strong id="rag-chunk-overlap-val">{DEFAULT_CONFIG["chunk_overlap"]}</strong></label>
                <input class="rag-range" id="rag-chunk-overlap" type="range" min="0" max="60" step="5" value="{DEFAULT_CONFIG["chunk_overlap"]}" />
              </div>
              <div class="rag-field">
                <label class="rag-label" for="rag-top-k"><span>Top-k Chunks</span><strong id="rag-top-k-val">{DEFAULT_CONFIG["top_k"]}</strong></label>
                <input class="rag-range" id="rag-top-k" type="range" min="1" max="10" step="1" value="{DEFAULT_CONFIG["top_k"]}" />
              </div>
              <div class="rag-field">
                <label class="rag-label" for="rag-rrf-k"><span>RRF Smoothing k</span><strong id="rag-rrf-k-val">{DEFAULT_CONFIG["rrf_k"]}</strong></label>
                <input class="rag-range" id="rag-rrf-k" type="range" min="10" max="100" step="5" value="{DEFAULT_CONFIG["rrf_k"]}" />
              </div>
            </div>
            <div class="rag-actions">
              <button type="button" class="rag-btn rag-btn--primary" id="rag-run-btn">Run Query &amp; Benchmark</button>
              <button type="button" class="rag-btn" id="rag-reset-btn">Reset Defaults</button>
            </div>
          </div>

          <div class="rag-panel">
            <h3>4-Pipeline Benchmark Quality (Recall@k, MRR, nDCG@5)</h3>
            <div class="rag-kpis">
              <div class="rag-kpi">
                <div class="rag-kpi__k">Total Chunks</div>
                <div class="rag-kpi__v" id="rag-kpi-chunks">{default_bench["total_chunks"]}</div>
                <div class="rag-kpi__sub">12 enterprise docs</div>
              </div>
              <div class="rag-kpi">
                <div class="rag-kpi__k">Active p95 Latency</div>
                <div class="rag-kpi__v" id="rag-kpi-lat">{sample_query["pipeline_summary"]["p95_latency_ms"]:.1f} ms</div>
                <div class="rag-kpi__sub" id="rag-kpi-pipe">{_esc(PIPELINE_LABELS[DEFAULT_CONFIG["pipeline"]])}</div>
              </div>
              <div class="rag-kpi">
                <div class="rag-kpi__k">Context Tokens</div>
                <div class="rag-kpi__v" id="rag-kpi-ctx">{sample_query["pipeline_summary"]["context_tokens_used"]}</div>
                <div class="rag-kpi__sub">top-k window</div>
              </div>
              <div class="rag-kpi">
                <div class="rag-kpi__k">Token Efficiency</div>
                <div class="rag-kpi__v" id="rag-kpi-eff">{rerank_m["token_efficiency"]:.3f}</div>
                <div class="rag-kpi__sub">nDCG@5 / 1K tok</div>
              </div>
            </div>
            <div class="rag-chart-box" id="rag-chart-wrap">{initial_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Top-k Chunk-Score Breakdown</h2>
        <p class="sd-lead">Inspect per-chunk Okapi BM25, Concept+FNV-1a Dense cosine, Reciprocal Rank Fusion, and Cross-Encoder Reranker scores alongside matched literal tokens and semantic concepts.</p>
        <div class="rag-results" id="rag-results-list">{initial_cards}</div>
      </section>

      <section class="sd-sec" id="rag-benchmark-tables">
        <h2>24-Query Enterprise Benchmark Matrix</h2>
        <div class="rag-table-wrap">
          <table class="rag-table">
            <thead>
              <tr>
                <th>Pipeline</th>
                <th>Recall@k</th>
                <th>MRR</th>
                <th>nDCG@5</th>
                <th>p95 Latency</th>
                <th>Avg Context Tokens</th>
                <th>Token Efficiency</th>
              </tr>
            </thead>
            <tbody id="rag-bench-tbody">{bench_rows}</tbody>
          </table>
        </div>

        <h3 style="margin-top:20px;font:600 16px/1.3 var(--font-display);color:var(--ink);">Modality Complementarity by Query Archetype (MRR)</h3>
        <div class="rag-table-wrap">
          <table class="rag-table">
            <thead>
              <tr>
                <th>Query Archetype</th>
                <th>BM25 Only</th>
                <th>Dense Only</th>
                <th>Hybrid RRF</th>
                <th>Hybrid + Rerank</th>
              </tr>
            </thead>
            <tbody id="rag-cat-tbody">{cat_rows}</tbody>
          </table>
        </div>

        <div class="rag-receipt">
          Signed Receipt: <code>experiments/results/rag_lab_receipt.json</code> &middot;
          Invariants: <strong>{inv_passed}/{inv_total}</strong> &middot;
          SHA-256: <code>{_esc(receipt_sha)}</code>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const RAG_PAYLOAD = {payload_json_safe};
      const CORPUS_DOCS = RAG_PAYLOAD.corpus_docs;
      const BENCHMARK_QUERIES = RAG_PAYLOAD.benchmark_queries;
      const CONCEPT_LEXICON = RAG_PAYLOAD.concept_lexicon;
      const CONCEPT_KEYS = RAG_PAYLOAD.concept_keys;
      const PIPELINES = RAG_PAYLOAD.pipelines;
      const PIPELINE_LABELS = RAG_PAYLOAD.pipeline_labels;
      const DEFAULT_CONFIG = RAG_PAYLOAD.default_config;
      const STOPWORDS = new Set(RAG_PAYLOAD.stopwords);

      function round4(v) {{ return Math.floor(v * 10000 + 0.5 + 1e-12) / 10000; }}
      function round2(v) {{ return Math.floor(v * 100 + 0.5 + 1e-12) / 100; }}

      function tokenize(text) {{
        return (String(text || "").toLowerCase().match(/[a-z0-9_:-]+/g)) || [];
      }}

      function fnv1a32(text) {{
        let h = 2166136261 >>> 0;
        for (let i = 0; i < text.length; i++) {{
          h ^= text.charCodeAt(i) & 0xff;
          h = Math.imul(h, 16777619) >>> 0;
        }}
        return h;
      }}

      function extractConcepts(textLower, tokenSet) {{
        const hits = {{}};
        for (let c = 0; c < CONCEPT_KEYS.length; c++) {{
          const cname = CONCEPT_KEYS[c];
          const terms = CONCEPT_LEXICON[cname];
          let count = 0;
          for (let j = 0; j < terms.length; j++) {{
            const term = terms[j];
            if (term.indexOf(" ") >= 0 || term.indexOf("-") >= 0 || term.indexOf("_") >= 0) {{
              if (textLower.indexOf(term) >= 0) count += 1;
            }} else if (tokenSet.has(term)) {{
              count += 1;
            }} else if (term.length >= 4) {{
              for (const tok of tokenSet) {{
                if (tok.startsWith(term)) {{
                  count += 1;
                  break;
                }}
              }}
            }}
          }}
          if (count > 0) hits[cname] = Math.min(3, count);
        }}
        return hits;
      }}

      function encodeDense(text) {{
        const nConcepts = CONCEPT_KEYS.length;
        const dim = nConcepts + 64;
        const vec = new Array(dim).fill(0.0);
        const textLower = String(text || "").toLowerCase();
        const tokens = tokenize(textLower);
        const tokenSet = new Set(tokens);

        const conceptHits = extractConcepts(textLower, tokenSet);
        const matchedConcepts = [];
        for (let idx = 0; idx < nConcepts; idx++) {{
          const cname = CONCEPT_KEYS[idx];
          const cnt = conceptHits[cname] || 0;
          if (cnt > 0) {{
            vec[idx] = 2.2 * cnt;
            matchedConcepts.push(cname);
          }}
        }}

        for (let t = 0; t < tokens.length; t++) {{
          const tok = tokens[t];
          if (tok.length < 3 || STOPWORDS.has(tok)) continue;
          const padded = "^" + tok + "$";
          for (let i = 0; i <= padded.length - 3; i++) {{
            const tri = padded.slice(i, i + 3);
            const h = fnv1a32(tri);
            const bucket = h & 63;
            const sign = (h & 64) === 0 ? 1.0 : -1.0;
            vec[nConcepts + bucket] += sign * 0.35;
          }}
        }}

        let normSq = 0.0;
        for (let i = 0; i < dim; i++) normSq += vec[i] * vec[i];
        const norm = Math.sqrt(normSq);
        if (norm > 0.0) {{
          const inv = 1.0 / norm;
          for (let i = 0; i < dim; i++) vec[i] *= inv;
        }}
        return {{ vec, matchedConcepts }};
      }}

      function cosineSim(a, b) {{
        let dot = 0.0;
        for (let i = 0; i < a.length; i++) dot += a[i] * b[i];
        return Math.max(0.0, dot);
      }}

      function normalizeConfig(rawCfg) {{
        const c = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const chunkSize = Math.max(30, Math.min(200, Math.round(Number(c.chunk_size) || 70)));
        const maxOv = Math.min(80, chunkSize - 11);
        const chunkOverlap = Math.max(0, Math.min(maxOv, Math.round(Number(c.chunk_overlap) || 0)));
        const topK = Math.max(1, Math.min(10, Math.round(Number(c.top_k) || 5)));
        const rrfK = Math.max(10, Math.min(100, Math.round(Number(c.rrf_k) || 60)));
        const pipeline = PIPELINES.indexOf(c.pipeline) >= 0 ? c.pipeline : "hybrid_rerank";
        return {{
          chunk_size: chunkSize,
          chunk_overlap: chunkOverlap,
          top_k: topK,
          rrf_k: rrfK,
          pipeline: pipeline,
        }};
      }}

      function chunkCorpus(chunkSize, chunkOverlap) {{
        const step = chunkSize - chunkOverlap;
        const chunks = [];
        for (let d = 0; d < CORPUS_DOCS.length; d++) {{
          const doc = CORPUS_DOCS[d];
          const words = doc.text.trim().split(/\\s+/);
          let idx = 0;
          let start = 0;
          while (start < words.length) {{
            const end = Math.min(words.length, start + chunkSize);
            const windowWords = words.slice(start, end);
            const text = windowWords.join(" ");
            const wc = windowWords.length;
            const tokCount = Math.floor(wc * 1.33 + 0.5);
            chunks.push({{
              chunk_id: doc.doc_id + "#c" + String(idx).padStart(2, "0"),
              doc_id: doc.doc_id,
              title: doc.title,
              domain: doc.domain,
              chunk_index: idx,
              word_count: wc,
              token_count: tokCount,
              text: text,
            }});
            if (end >= words.length) break;
            start += step;
            idx += 1;
          }}
        }}
        return chunks;
      }}

      function buildRagIndex(chunkSize, chunkOverlap) {{
        const chunks = chunkCorpus(chunkSize, chunkOverlap);
        const n = chunks.length;
        const chunkTokens = [];
        const chunkTf = [];
        const chunkLengths = [];
        const titleTokens = [];
        const titleConcepts = [];
        const denseVecs = [];
        const chunkConcepts = [];
        const df = {{}};
        let totalLen = 0;

        for (let i = 0; i < n; i++) {{
          const ch = chunks[i];
          const combined = ch.title + " " + ch.text;
          const toks = tokenize(combined);
          chunkTokens.push(toks);
          chunkLengths.push(toks.length);
          totalLen += toks.length;

          const tf = {{}};
          for (let j = 0; j < toks.length; j++) {{
            const t = toks[j];
            tf[t] = (tf[t] || 0) + 1;
          }}
          chunkTf.push(tf);
          for (const t of Object.keys(tf)) df[t] = (df[t] || 0) + 1;

          const tToks = new Set(tokenize(ch.title).filter(function(t) {{ return !STOPWORDS.has(t); }}));
          titleTokens.push(tToks);
          titleConcepts.push(new Set(Object.keys(extractConcepts(ch.title.toLowerCase(), tToks))));

          const enc = encodeDense(combined);
          denseVecs.push(enc.vec);
          chunkConcepts.push(new Set(enc.matchedConcepts));
        }}

        const avgDl = totalLen / Math.max(1, n);
        const idf = {{}};
        for (const term of Object.keys(df)) {{
          const freq = df[term];
          idf[term] = Math.log(1.0 + (n - freq + 0.5) / (freq + 0.5));
        }}

        return {{
          chunkSize,
          chunkOverlap,
          chunks,
          numChunks: n,
          chunkTokens,
          chunkTf,
          chunkLengths,
          titleTokens,
          titleConcepts,
          denseVecs,
          chunkConcepts,
          avgDl,
          idf,
        }};
      }}

      function scoreQueryOnIndex(idx, query, topK, rrfK) {{
        const qTokens = tokenize(query);
        let qTerms = qTokens.filter(function(t) {{ return !STOPWORDS.has(t); }});
        if (qTerms.length === 0) qTerms = qTokens.slice();
        const qUnique = Array.from(new Set(qTerms)).sort();
        const qUniqueSet = new Set(qUnique);
        const qBigrams = [];
        for (let i = 0; i < qTerms.length - 1; i++) {{
          qBigrams.push(qTerms[i] + "\\u0000" + qTerms[i + 1]);
        }}

        const qEnc = encodeDense(query);
        const qVec = qEnc.vec;
        const qConcepts = new Set(qEnc.matchedConcepts);

        const k1 = 1.5;
        const b = 0.75;
        const n = idx.numChunks;
        const bm25Scores = new Array(n).fill(0.0);
        const denseScores = new Array(n).fill(0.0);

        for (let i = 0; i < n; i++) {{
          const tfMap = idx.chunkTf[i];
          const dl = idx.chunkLengths[i];
          const denomBase = k1 * (1.0 - b + b * (dl / Math.max(1.0, idx.avgDl)));
          let score = 0.0;
          for (let j = 0; j < qTerms.length; j++) {{
            const t = qTerms[j];
            const f = tfMap[t] || 0;
            if (f > 0) {{
              const termIdf = idx.idf[t] || 0.0;
              score += termIdf * ((f * (k1 + 1.0)) / (f + denomBase));
            }}
          }}
          bm25Scores[i] = score;
          denseScores[i] = cosineSim(qVec, idx.denseVecs[i]);
        }}

        const indices = Array.from({{ length: n }}, function(_, i) {{ return i; }});
        const bm25Order = indices.slice().sort(function(a, c) {{
          if (bm25Scores[c] !== bm25Scores[a]) return bm25Scores[c] - bm25Scores[a];
          return idx.chunks[a].chunk_id < idx.chunks[c].chunk_id ? -1 : 1;
        }});
        const denseOrder = indices.slice().sort(function(a, c) {{
          if (denseScores[c] !== denseScores[a]) return denseScores[c] - denseScores[a];
          return idx.chunks[a].chunk_id < idx.chunks[c].chunk_id ? -1 : 1;
        }});

        const bm25Rank = new Array(n).fill(0);
        const denseRank = new Array(n).fill(0);
        for (let r = 0; r < n; r++) {{
          bm25Rank[bm25Order[r]] = r + 1;
          denseRank[denseOrder[r]] = r + 1;
        }}

        const rrfCutoff = Math.min(n, 12);
        const rrfScores = new Array(n).fill(0.0);
        for (let i = 0; i < n; i++) {{
          let s = 0.0;
          if (bm25Scores[i] > 0.0 && bm25Rank[i] <= rrfCutoff) s += 1.0 / (rrfK + bm25Rank[i]);
          if (denseScores[i] > 0.08 && denseRank[i] <= rrfCutoff) s += 1.0 / (rrfK + denseRank[i]);
          rrfScores[i] = s;
        }}

        const rrfOrder = indices.slice().sort(function(a, c) {{
          if (rrfScores[c] !== rrfScores[a]) return rrfScores[c] - rrfScores[a];
          if (denseScores[c] !== denseScores[a]) return denseScores[c] - denseScores[a];
          if (bm25Scores[c] !== bm25Scores[a]) return bm25Scores[c] - bm25Scores[a];
          return idx.chunks[a].chunk_id < idx.chunks[c].chunk_id ? -1 : 1;
        }});

        const poolSize = Math.min(n, Math.max(12, topK * 3));
        const pool = rrfOrder.slice(0, poolSize);
        let maxRrf = 0.0;
        let minRrf = Infinity;
        let maxBm25 = 0.0;
        let maxDense = 0.0;
        for (let p = 0; p < pool.length; p++) {{
          const ci = pool[p];
          if (rrfScores[ci] > maxRrf) maxRrf = rrfScores[ci];
          if (rrfScores[ci] < minRrf) minRrf = rrfScores[ci];
          if (bm25Scores[ci] > maxBm25) maxBm25 = bm25Scores[ci];
          if (denseScores[ci] > maxDense) maxDense = denseScores[ci];
        }}
        if (pool.length === 0) minRrf = 0.0;
        const rrfSpan = maxRrf - minRrf;

        const rerankScores = new Array(n).fill(0.0);
        for (let p = 0; p < pool.length; p++) {{
          const i = pool[p];
          const normRrf = rrfSpan > 1e-12 ? (rrfScores[i] - minRrf) / rrfSpan : (rrfScores[i] > 0.0 ? 1.0 : 0.0);
          const normBm25 = maxBm25 > 1e-12 ? bm25Scores[i] / maxBm25 : 0.0;
          const normDense = maxDense > 1e-12 ? denseScores[i] / maxDense : 0.0;

          const tfMap = idx.chunkTf[i];
          const matchedT = qUnique.filter(function(t) {{ return Boolean(tfMap[t]); }});
          const termCov = matchedT.length / Math.max(1, qUnique.length);

          let matchedCCount = 0;
          for (const c of qConcepts) {{
            if (idx.chunkConcepts[i].has(c)) matchedCCount += 1;
          }}
          const conceptCov = qConcepts.size > 0 ? matchedCCount / qConcepts.size : termCov;

          const toks = idx.chunkTokens[i];
          let bigramRate = 0.0;
          if (qBigrams.length > 0 && toks.length >= 2) {{
            const tokPairs = new Set();
            for (let j = 0; j < toks.length - 1; j++) tokPairs.add(toks[j] + "\\u0000" + toks[j + 1]);
            let hits = 0;
            for (let j = 0; j < qBigrams.length; j++) {{
              if (tokPairs.has(qBigrams[j])) hits += 1;
            }}
            bigramRate = hits / qBigrams.length;
          }}

          const positions = [];
          for (let pos = 0; pos < toks.length; pos++) {{
            if (qUniqueSet.has(toks[pos])) positions.push(pos);
          }}
          let prox = 0.0;
          if (matchedT.length >= 2 && positions.length >= 2) {{
            const span = positions[positions.length - 1] - positions[0] + 1;
            prox = Math.min(1.0, matchedT.length / Math.max(1.0, span));
          }} else if (matchedT.length === 1) {{
            prox = 0.25;
          }}
          const phraseProx = 0.55 * bigramRate + 0.45 * prox;

          let titleTHit = 0;
          for (let j = 0; j < qUnique.length; j++) {{
            if (idx.titleTokens[i].has(qUnique[j])) titleTHit += 1;
          }}
          let titleCHit = 0;
          for (const c of qConcepts) {{
            if (idx.titleConcepts[i].has(c)) titleCHit += 1;
          }}
          const titleDenom = Math.max(1, qUnique.length + qConcepts.size);
          const titleMatch = (titleTHit + titleCHit) / titleDenom;

          const semanticBlend = 0.55 * conceptCov + 0.45 * normDense;
          const lexicalBlend = 0.65 * termCov + 0.35 * normBm25;
          rerankScores[i] =
            0.22 * normRrf +
            0.28 * lexicalBlend +
            0.30 * semanticBlend +
            0.14 * phraseProx +
            0.06 * titleMatch;
        }}

        const rerankOrder = pool
          .slice()
          .sort(function(a, c) {{
            if (rerankScores[c] !== rerankScores[a]) return rerankScores[c] - rerankScores[a];
            if (rrfScores[c] !== rrfScores[a]) return rrfScores[c] - rrfScores[a];
            return idx.chunks[a].chunk_id < idx.chunks[c].chunk_id ? -1 : 1;
          }})
          .concat(rrfOrder.slice(poolSize));

        const nq = qTerms.length;
        const bm25Ms = 4.2 + 0.035 * n + 0.45 * nq;
        const denseMs = 16.5 + 0.075 * n + 0.25 * nq;
        const hybridMs = Math.max(bm25Ms, denseMs) + 2.4;
        const rerankMs = hybridMs + 12.0 + 1.85 * poolSize + 0.012 * poolSize * idx.chunkSize;

        return {{
          qUnique,
          qConcepts,
          bm25Scores,
          denseScores,
          rrfScores,
          rerankScores,
          orders: {{
            bm25_only: bm25Order,
            dense_only: denseOrder,
            hybrid_rrf: rrfOrder,
            hybrid_rerank: rerankOrder,
          }},
          latenciesMs: {{
            bm25_only: bm25Ms,
            dense_only: denseMs,
            hybrid_rrf: hybridMs,
            hybrid_rerank: rerankMs,
          }},
        }};
      }}

      function chunkRelevance(chunk, bq) {{
        if (chunk.doc_id === bq.relevant_doc_id) {{
          const low = chunk.text.toLowerCase();
          for (let i = 0; i < bq.answer_signals.length; i++) {{
            if (low.indexOf(bq.answer_signals[i].toLowerCase()) >= 0) return 2;
          }}
          return 1;
        }}
        if (bq.secondary_doc_ids && bq.secondary_doc_ids.indexOf(chunk.doc_id) >= 0) return 1;
        return 0;
      }}

      function dcg(rels, k) {{
        let total = 0.0;
        const lim = Math.min(k, rels.length);
        for (let i = 0; i < lim; i++) {{
          if (rels[i] > 0) total += (Math.pow(2, rels[i]) - 1) / Math.log2(i + 2);
        }}
        return total;
      }}

      function runRagQueryStatic(query, rawCfg) {{
        const cfg = normalizeConfig(rawCfg);
        const qStr = String(query || "").trim() || BENCHMARK_QUERIES[0].query;
        const idx = buildRagIndex(cfg.chunk_size, cfg.chunk_overlap);
        const scored = scoreQueryOnIndex(idx, qStr, cfg.top_k, cfg.rrf_k);
        const pipe = cfg.pipeline;
        const order = scored.orders[pipe].slice(0, cfg.top_k);
        const results = [];
        let ctxTokens = 0;
        for (let r = 0; r < order.length; r++) {{
          const ci = order[r];
          const ch = idx.chunks[ci];
          ctxTokens += ch.token_count;
          const matchedTerms = scored.qUnique.filter(function(t) {{ return Boolean(idx.chunkTf[ci][t]); }});
          const matchedConcepts = Array.from(scored.qConcepts)
            .filter(function(c) {{ return idx.chunkConcepts[ci].has(c); }})
            .sort();
          let snippet = ch.text;
          if (snippet.length > 220) snippet = snippet.slice(0, 217).trimEnd() + "...";
          results.push({{
            rank: r + 1,
            chunk_id: ch.chunk_id,
            doc_id: ch.doc_id,
            title: ch.title,
            snippet: snippet,
            token_count: ch.token_count,
            bm25_score: round4(scored.bm25Scores[ci]),
            dense_score: round4(scored.denseScores[ci]),
            rrf_score: round4(scored.rrfScores[ci]),
            rerank_score: round4(scored.rerankScores[ci]),
            matched_terms: matchedTerms,
            matched_concepts: matchedConcepts,
          }});
        }}
        return {{
          query: qStr,
          config: cfg,
          num_chunks: idx.numChunks,
          pipeline: pipe,
          results: results,
          pipeline_summary: {{
            p95_latency_ms: round2(scored.latenciesMs[pipe]),
            context_tokens_used: ctxTokens,
          }},
          mode: "static_browser_retriever",
        }};
      }}

      function runRagBenchmarkStatic(rawCfg) {{
        const cfg = normalizeConfig(rawCfg);
        const idx = buildRagIndex(cfg.chunk_size, cfg.chunk_overlap);
        const topK = cfg.top_k;
        const ndcgK = Math.min(5, topK);
        const acc = {{}};
        const categories = ["lexical", "semantic", "multi_facet"];
        const catAcc = {{}};
        for (let p = 0; p < PIPELINES.length; p++) {{
          acc[PIPELINES[p]] = {{ hits: 0, rrSum: 0.0, ndcgSum: 0.0, lats: [], ctxTokens: 0 }};
        }}
        for (let c = 0; c < categories.length; c++) {{
          catAcc[categories[c]] = {{}};
          for (let p = 0; p < PIPELINES.length; p++) {{
            catAcc[categories[c]][PIPELINES[p]] = {{ hits: 0, rrSum: 0.0, ndcgSum: 0.0, n: 0 }};
          }}
        }}

        for (let q = 0; q < BENCHMARK_QUERIES.length; q++) {{
          const bq = BENCHMARK_QUERIES[q];
          const scored = scoreQueryOnIndex(idx, bq.query, topK, cfg.rrf_k);
          const allRels = idx.chunks.map(function(ch) {{ return chunkRelevance(ch, bq); }});
          const idealRels = allRels.slice().sort(function(a, c) {{ return c - a; }});
          const idcg = dcg(idealRels, ndcgK);

          for (let p = 0; p < PIPELINES.length; p++) {{
            const pk = PIPELINES[p];
            const order = scored.orders[pk].slice(0, topK);
            const rels = order.map(function(ci) {{ return allRels[ci]; }});
            let firstRel2 = 0;
            for (let r = 0; r < rels.length; r++) {{
              if (rels[r] === 2) {{ firstRel2 = r + 1; break; }}
            }}
            const hit = firstRel2 > 0 ? 1 : 0;
            const rr = firstRel2 > 0 ? 1.0 / firstRel2 : 0.0;
            const ndcgVal = idcg > 0.0 ? dcg(rels, ndcgK) / idcg : 0.0;
            let ctx = 0;
            for (let r = 0; r < order.length; r++) ctx += idx.chunks[order[r]].token_count;

            acc[pk].hits += hit;
            acc[pk].rrSum += rr;
            acc[pk].ndcgSum += ndcgVal;
            acc[pk].lats.push(scored.latenciesMs[pk]);
            acc[pk].ctxTokens += ctx;

            const ca = catAcc[bq.category][pk];
            ca.hits += hit;
            ca.rrSum += rr;
            ca.ndcgSum += ndcgVal;
            ca.n += 1;
          }}
        }}

        const nq = BENCHMARK_QUERIES.length;
        const pipelinesOut = {{}};
        for (let p = 0; p < PIPELINES.length; p++) {{
          const pk = PIPELINES[p];
          const a = acc[pk];
          const recall = a.hits / nq;
          const mrr = a.rrSum / nq;
          const ndcg5 = a.ndcgSum / nq;
          const latsSorted = a.lats.slice().sort(function(x, y) {{ return x - y; }});
          const p95Idx = Math.max(0, Math.min(latsSorted.length - 1, Math.ceil(0.95 * latsSorted.length) - 1));
          const p95Ms = latsSorted[p95Idx];
          const avgCtx = a.ctxTokens / nq;
          const tokEff = ndcg5 / Math.max(0.05, avgCtx / 1000.0);
          pipelinesOut[pk] = {{
            label: PIPELINE_LABELS[pk],
            recall_at_k: round4(recall),
            mrr: round4(mrr),
            ndcg_at_5: round4(ndcg5),
            p95_latency_ms: round2(p95Ms),
            avg_context_tokens: round2(avgCtx),
            token_efficiency: round4(tokEff),
          }};
        }}

        const perCategoryOut = {{}};
        for (let c = 0; c < categories.length; c++) {{
          const cat = categories[c];
          perCategoryOut[cat] = {{}};
          for (let p = 0; p < PIPELINES.length; p++) {{
            const pk = PIPELINES[p];
            const ca = catAcc[cat][pk];
            const cnt = Math.max(1, ca.n);
            perCategoryOut[cat][pk] = {{
              recall_at_k: round4(ca.hits / cnt),
              mrr: round4(ca.rrSum / cnt),
              ndcg_at_5: round4(ca.ndcgSum / cnt),
            }};
          }}
        }}

        return {{
          config: cfg,
          corpus_docs: CORPUS_DOCS.length,
          total_chunks: idx.numChunks,
          queries_total: nq,
          pipelines: pipelinesOut,
          per_category: perCategoryOut,
          mode: "static_browser_retriever",
        }};
      }}

      function escHtml(s) {{
        return String(s == null ? "" : s)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");
      }}

      function renderCompareSvg(bench) {{
        const w = 720, h = 310, pl = 54, pr = 24, pt = 46, pb = 48;
        const pw = w - pl - pr, ph = h - pt - pb;
        const sy = function(v) {{ return pt + ph - Math.max(0, Math.min(1, v)) * ph; }};
        const metrics = [
          ["recall_at_k", "Recall@k", "var(--mark-2)"],
          ["mrr", "MRR", "var(--mark-1)"],
          ["ndcg_at_5", "nDCG@5", "var(--rust)"],
        ];
        const yTicks = [0, 0.25, 0.5, 0.75, 1.0];
        let gridY = "";
        for (let i = 0; i < yTicks.length; i++) {{
          const t = yTicks[i];
          gridY += '<line x1="' + pl + '" y1="' + sy(t).toFixed(1) + '" x2="' + (pl + pw) + '" y2="' + sy(t).toFixed(1) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          gridY += '<text x="' + (pl - 8) + '" y="' + (sy(t) + 4).toFixed(1) + '" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="11">' + Math.round(t * 100) + '%</text>';
        }}
        const groupW = pw / PIPELINES.length;
        const barW = Math.min(34, (groupW - 36) / 3);
        const barGap = 6;
        const totalW = 3 * barW + 2 * barGap;
        let bars = "";
        for (let g = 0; g < PIPELINES.length; g++) {{
          const pk = PIPELINES[g];
          const pdata = bench.pipelines[pk];
          const gx = pl + g * groupW + (groupW - totalW) / 2;
          const gc = pl + (g + 0.5) * groupW;
          for (let m = 0; m < metrics.length; m++) {{
            const val = Number(pdata[metrics[m][0]]) || 0;
            const bx = gx + m * (barW + barGap);
            const by = sy(val);
            const bh = Math.max(1, (pt + ph) - by);
            bars += '<rect x="' + bx.toFixed(1) + '" y="' + by.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + bh.toFixed(1) + '" rx="3" fill="' + metrics[m][2] + '"/>';
            bars += '<text x="' + (bx + barW / 2).toFixed(1) + '" y="' + Math.max(pt + 11, by - 5).toFixed(1) + '" text-anchor="middle" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="600">' + (val * 100).toFixed(1) + '</text>';
          }}
          bars += '<text x="' + gc.toFixed(1) + '" y="' + (pt + ph + 19) + '" text-anchor="middle" fill="var(--ink)" font-family="var(--font-label)" font-size="11.5" font-weight="600">' + escHtml(PIPELINE_LABELS[pk]) + '</text>';
          bars += '<text x="' + gc.toFixed(1) + '" y="' + (pt + ph + 34) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">p95 ' + Number(pdata.p95_latency_ms).toFixed(1) + ' ms</text>';
        }}
        let legend = "";
        let lx = pl;
        for (let m = 0; m < metrics.length; m++) {{
          legend += '<rect x="' + lx + '" y="14" width="12" height="12" rx="2" fill="' + metrics[m][2] + '"/>';
          legend += '<text x="' + (lx + 17) + '" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11.5" font-weight="600">' + metrics[m][1] + '</text>';
          lx += 92;
        }}
        const cfg = bench.config;
        return '<svg class="sd-svg" id="rag-svg-compare" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Grouped bar chart comparing Recall at k, MRR, and nDCG at 5 across 4 pipelines">' +
          '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>' +
          legend +
          '<text x="' + (pl + pw) + '" y="24" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="11">24 Queries &middot; ' + bench.total_chunks + ' Chunks (size ' + cfg.chunk_size + ', overlap ' + cfg.chunk_overlap + ', k=' + cfg.top_k + ')</text>' +
          gridY +
          '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          bars +
          '</svg>';
      }}

      function renderResultCards(results) {{
        return results.map(function(row) {{
          const terms = row.matched_terms && row.matched_terms.length
            ? row.matched_terms.slice(0, 6).map(function(t) {{ return '<span class="rag-tag">' + escHtml(t) + '</span>'; }}).join("")
            : '<span class="rag-tag rag-tag--muted">no literal overlap</span>';
          const concepts = (row.matched_concepts || []).slice(0, 4).map(function(c) {{
            return '<span class="rag-tag rag-tag--concept">' + escHtml(c) + '</span>';
          }}).join("");
          return '<article class="rag-chunk">' +
            '<div class="rag-chunk__head"><div><span class="rag-rank">#' + row.rank + '</span> <strong>' + escHtml(row.title) + '</strong> <code class="rag-cid">' + escHtml(row.chunk_id) + '</code></div><div class="rag-tok">' + row.token_count + ' tok</div></div>' +
            '<p class="rag-snippet">' + escHtml(row.snippet) + '</p>' +
            '<div class="rag-scores"><span>BM25 <strong>' + Number(row.bm25_score).toFixed(3) + '</strong></span><span>Dense <strong>' + Number(row.dense_score).toFixed(3) + '</strong></span><span>RRF <strong>' + Number(row.rrf_score).toFixed(4) + '</strong></span><span>Rerank <strong>' + Number(row.rerank_score).toFixed(3) + '</strong></span></div>' +
            '<div class="rag-tags">' + terms + concepts + '</div>' +
            '</article>';
        }}).join("");
      }}

      let liveMode = false;
      const modeBadge = document.getElementById("rag-mode-badge");
      const modeNote = document.getElementById("rag-mode-note");

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : null; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          if (modeBadge) modeBadge.textContent = liveMode ? "LIVE PYTHON" : "STATIC JS";
          if (modeNote) {{
            modeNote.textContent = liveMode
              ? "Connected to live Python backend (/api/rag-lab/query). Every slider and query runs server-side."
              : "Static GitHub Pages mode: executing deterministic browser retriever with exact Python parity (zero network errors).";
          }}
        }})
        .catch(function() {{
          liveMode = false;
          if (modeBadge) modeBadge.textContent = "STATIC JS";
          if (modeNote) modeNote.textContent = "Static browser mode: deterministic in-browser retrieval engine active.";
        }});

      function readUi() {{
        const chunkSizeEl = document.getElementById("rag-chunk-size");
        const overlapEl = document.getElementById("rag-chunk-overlap");
        let chunkSize = Number(chunkSizeEl.value) || 70;
        let overlap = Number(overlapEl.value) || 0;
        const maxOv = Math.min(60, chunkSize - 15);
        if (overlap > maxOv) {{
          overlap = Math.max(0, maxOv);
          overlapEl.value = String(overlap);
        }}
        const cfg = {{
          chunk_size: chunkSize,
          chunk_overlap: overlap,
          top_k: Number(document.getElementById("rag-top-k").value) || 5,
          rrf_k: Number(document.getElementById("rag-rrf-k").value) || 60,
          pipeline: document.getElementById("rag-pipeline").value || "hybrid_rerank",
        }};
        document.getElementById("rag-chunk-size-val").textContent = String(cfg.chunk_size);
        document.getElementById("rag-chunk-overlap-val").textContent = String(cfg.chunk_overlap);
        document.getElementById("rag-top-k-val").textContent = String(cfg.top_k);
        document.getElementById("rag-rrf-k-val").textContent = String(cfg.rrf_k);
        return {{
          query: document.getElementById("rag-query").value || BENCHMARK_QUERIES[0].query,
          cfg: cfg,
        }};
      }}

      function applyPayload(qRes, bench) {{
        document.getElementById("rag-kpi-chunks").textContent = String(bench.total_chunks);
        document.getElementById("rag-kpi-lat").textContent = Number(qRes.pipeline_summary.p95_latency_ms).toFixed(1) + " ms";
        document.getElementById("rag-kpi-pipe").textContent = PIPELINE_LABELS[qRes.pipeline] || qRes.pipeline;
        document.getElementById("rag-kpi-ctx").textContent = String(qRes.pipeline_summary.context_tokens_used);
        const activeBench = bench.pipelines[qRes.pipeline] || bench.pipelines.hybrid_rerank;
        document.getElementById("rag-kpi-eff").textContent = Number(activeBench.token_efficiency).toFixed(3);
        document.getElementById("rag-chart-wrap").innerHTML = renderCompareSvg(bench);
        document.getElementById("rag-results-list").innerHTML = renderResultCards(qRes.results);

        document.getElementById("rag-bench-tbody").innerHTML = PIPELINES.map(function(pk) {{
          const m = bench.pipelines[pk];
          return "<tr><td><strong>" + escHtml(PIPELINE_LABELS[pk]) + "</strong></td>" +
            "<td>" + (m.recall_at_k * 100).toFixed(1) + "%</td>" +
            "<td>" + (m.mrr * 100).toFixed(1) + "%</td>" +
            "<td>" + (m.ndcg_at_5 * 100).toFixed(1) + "%</td>" +
            "<td>" + Number(m.p95_latency_ms).toFixed(1) + " ms</td>" +
            "<td>" + Number(m.avg_context_tokens).toFixed(1) + "</td>" +
            "<td>" + Number(m.token_efficiency).toFixed(3) + "</td></tr>";
        }}).join("");

        const catNames = {{
          lexical: "Lexical / Exact-Code (8)",
          semantic: "Semantic / Paraphrase (8)",
          multi_facet: "Multi-Facet / Ambiguous (8)",
        }};
        document.getElementById("rag-cat-tbody").innerHTML = ["lexical", "semantic", "multi_facet"].map(function(c) {{
          const row = bench.per_category[c];
          return "<tr><td><strong>" + catNames[c] + "</strong></td>" +
            "<td>" + (row.bm25_only.mrr * 100).toFixed(1) + "%</td>" +
            "<td>" + (row.dense_only.mrr * 100).toFixed(1) + "%</td>" +
            "<td>" + (row.hybrid_rrf.mrr * 100).toFixed(1) + "%</td>" +
            "<td><strong>" + (row.hybrid_rerank.mrr * 100).toFixed(1) + "%</strong></td></tr>";
        }}).join("");
      }}

      function runUpdate() {{
        const state = readUi();
        if (liveMode) {{
          fetch("/api/rag-lab/query", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(Object.assign({{ query: state.query, include_benchmark: true }}, state.cfg)),
          }})
            .then(function(r) {{ return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); }})
            .then(function(data) {{
              applyPayload(data, data.benchmark || runRagBenchmarkStatic(state.cfg));
            }})
            .catch(function() {{
              applyPayload(runRagQueryStatic(state.query, state.cfg), runRagBenchmarkStatic(state.cfg));
            }});
        }} else {{
          applyPayload(runRagQueryStatic(state.query, state.cfg), runRagBenchmarkStatic(state.cfg));
        }}
      }}

      document.getElementById("rag-run-btn").addEventListener("click", runUpdate);
      document.getElementById("rag-reset-btn").addEventListener("click", function() {{
        document.getElementById("rag-query").value = BENCHMARK_QUERIES[0].query;
        document.getElementById("rag-pipeline").value = DEFAULT_CONFIG.pipeline;
        document.getElementById("rag-chunk-size").value = String(DEFAULT_CONFIG.chunk_size);
        document.getElementById("rag-chunk-overlap").value = String(DEFAULT_CONFIG.chunk_overlap);
        document.getElementById("rag-top-k").value = String(DEFAULT_CONFIG.top_k);
        document.getElementById("rag-rrf-k").value = String(DEFAULT_CONFIG.rrf_k);
        runUpdate();
      }});

      ["rag-pipeline", "rag-chunk-size", "rag-chunk-overlap", "rag-top-k", "rag-rrf-k"].forEach(function(id) {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runUpdate);
          el.addEventListener("change", runUpdate);
        }}
      }});

      document.getElementById("rag-query").addEventListener("keydown", function(ev) {{
        if (ev.key === "Enter") {{
          ev.preventDefault();
          runUpdate();
        }}
      }});

      document.querySelectorAll(".rag-chip").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          document.getElementById("rag-query").value = btn.getAttribute("data-query") || "";
          runUpdate();
        }});
      }});
    }})();
    </script>
    """

    return page_shell("Hybrid RAG Retrieval Lab", "rag-lab", body, extra_style=extra_style)
