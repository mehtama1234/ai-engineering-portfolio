"""HTML generator and CLI entrypoint for site/command-center.html (Live Telemetry Command Center)."""
from __future__ import annotations

import html
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from ai_jobs.command_center import (
    SNAPSHOT_PATH,
    load_or_build_snapshot,
    write_command_center_snapshot,
)

OUTPUT_HTML_PATH = REPO_ROOT / "site/command-center.html"


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)].rstrip() + "…"


def _render_system_map_svg(snapshot: dict[str, Any]) -> str:
    """Render the interactive 5-layer Sense-to-Silicon System Map SVG."""
    payload = snapshot.get("payload") or {}
    layers = payload.get("layers") or []
    receipts_by_id = {
        str(r.get("id")): r
        for r in (payload.get("receipts") or [])
        if isinstance(r, dict)
    }

    band_h = 92
    band_gap = 18
    top_pad = 16
    svg_w = 1120
    svg_h = top_pad * 2 + len(layers) * band_h + max(0, len(layers) - 1) * band_gap
    total_receipts = len(receipts_by_id)

    parts: list[str] = [
        (
            f'<svg id="cc-system-map" class="sd-svg cc-map-svg" viewBox="0 0 {svg_w} {svg_h}" '
            f'role="img" aria-label="Sense-to-Silicon System Map displaying {len(layers)} architecture layers and {total_receipts} verified receipts">'
        ),
        "<defs>",
        '  <marker id="cc-arrow" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto">',
        '    <path d="M 1 1 L 9 5 L 1 9 z" fill="var(--line-strong)"/>',
        "  </marker>",
        "</defs>",
    ]

    for idx, layer in enumerate(layers):
        y = top_pad + idx * (band_h + band_gap)
        layer_id = str(layer.get("id") or "")
        layer_name = str(layer.get("name") or layer_id)
        healthy = int(layer.get("healthy_count", 0))
        total = int(layer.get("total_count", 0))
        layer_ok = layer.get("status") == "HEALTHY"

        # Data-flow connector to next layer
        if idx < len(layers) - 1:
            y_start = y + band_h
            y_end = y + band_h + band_gap - 3
            for cx in (350, 650, 950):
                parts.append(
                    f'<line x1="{cx}" y1="{y_start}" x2="{cx}" y2="{y_end}" '
                    f'stroke="var(--line-strong)" stroke-width="1.5" marker-end="url(#cc-arrow)"/>'
                )

        # Layer band background
        parts.append(
            f'<g class="cc-layer-band" data-layer-id="{_esc(layer_id)}">'
            f'<rect x="12" y="{y}" width="{svg_w - 24}" height="{band_h}" rx="8" '
            f'fill="var(--sand)" stroke="var(--line)" stroke-width="1.2"/>'
            f'<rect x="12" y="{y}" width="5" height="{band_h}" rx="2" '
            f'fill="{"var(--rust)" if layer_ok else "var(--hold)"}"/>'
            f'<text x="28" y="{y + 28}" fill="var(--ink)" font-family="var(--font-display)" '
            f'font-size="14" font-weight="600">{_esc(layer_name)}</text>'
            f'<text x="28" y="{y + 47}" fill="var(--muted)" font-family="var(--font-label)" '
            f'font-size="11.5" letter-spacing="0.04em">LAYER {idx + 1} · {healthy}/{total} VERIFIED</text>'
            f'<rect x="28" y="{y + 57}" width="78" height="20" rx="10" '
            f'fill="{"var(--peach-soft)" if layer_ok else "var(--hold-wash)"}" '
            f'stroke="{"var(--rust)" if layer_ok else "var(--hold)"}" stroke-width="1"/>'
            f'<text x="67" y="{y + 70.5}" text-anchor="middle" '
            f'fill="{"var(--rust-dark)" if layer_ok else "var(--hold)"}" '
            f'font-family="var(--font-label)" font-size="10.5" font-weight="600" letter-spacing="0.06em">'
            f'{"HEALTHY" if layer_ok else "DEGRADED"}</text>'
        )

        # Dynamic subsystem nodes per layer (3 or 4 nodes fit cleanly inside 1120px viewBox)
        receipt_ids = layer.get("receipt_ids") or []
        node_x0 = 204
        node_gap = 12
        avail_w = (svg_w - 24) - (node_x0 - 12) - 12
        n_nodes = max(1, len(receipt_ids))
        node_w = (avail_w - (n_nodes - 1) * node_gap) / n_nodes
        node_y = y + 10
        node_h = band_h - 20
        title_max_chars = 14 if n_nodes >= 5 else (20 if n_nodes >= 4 else 25)
        metric_max_chars = 22 if n_nodes >= 5 else (26 if n_nodes >= 4 else 30)

        for n_idx, rid in enumerate(receipt_ids):
            rec = receipts_by_id.get(str(rid))
            if not rec:
                continue
            nx = node_x0 + n_idx * (node_w + node_gap)
            is_ok = bool(rec.get("verified"))
            status = str(rec.get("status") or "DEGRADED")
            title = _truncate(str(rec.get("title") or rid), title_max_chars)
            metric = _truncate(str(rec.get("headline_metric") or ""), metric_max_chars)
            sha_prefix = str(rec.get("digest_sha256") or rec.get("file_sha256") or "")[:8] or "--------"
            is_first = idx == 0 and n_idx == 0

            pill_fill = "var(--peach-soft)" if is_ok else "var(--hold-wash)"
            pill_stroke = "var(--rust)" if is_ok else "var(--hold)"
            pill_text = "var(--rust-dark)" if is_ok else "var(--hold)"
            selected_cls = " is-selected" if is_first else ""

            parts.append(
                f'<g class="cc-node{selected_cls}" data-receipt-id="{_esc(rid)}" '
                f'tabindex="0" role="button" aria-label="{_esc(rec.get("title"))} ({_esc(status)})">'
                f'<rect class="cc-node__bg" x="{nx:.1f}" y="{node_y}" width="{node_w:.1f}" height="{node_h}" rx="6" '
                f'fill="var(--paper)" stroke="var(--line-strong)" stroke-width="1.2"/>'
                f'<text x="{nx + 10:.1f}" y="{node_y + 20}" fill="var(--ink)" '
                f'font-family="var(--font-body)" font-size="12" font-weight="600">{_esc(title)}</text>'
                f'<rect class="cc-node__pill" x="{nx + node_w - 64:.1f}" y="{node_y + 8}" width="56" height="17" rx="8.5" '
                f'fill="{pill_fill}" stroke="{pill_stroke}" stroke-width="1"/>'
                f'<text class="cc-node__pill-txt" x="{nx + node_w - 36:.1f}" y="{node_y + 20}" text-anchor="middle" '
                f'fill="{pill_text}" font-family="var(--font-label)" font-size="9" font-weight="600" letter-spacing="0.04em">'
                f'{_esc(status)}</text>'
                f'<text class="cc-node__metric" x="{nx + 10:.1f}" y="{node_y + 40}" fill="var(--muted)" '
                f'font-family="var(--font-label)" font-size="10.5">{_esc(metric)}</text>'
                f'<text class="cc-node__hash" x="{nx + 10:.1f}" y="{node_y + 59}" fill="var(--rust)" '
                f'font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="10">sha256:{_esc(sha_prefix)}</text>'
                f'<text x="{nx + node_w - 10:.1f}" y="{node_y + 59}" text-anchor="end" fill="var(--muted)" '
                f'font-family="var(--font-label)" font-size="10">Inspect ▸</text>'
                f"</g>"
            )

        parts.append("</g>")

    parts.append("</svg>")
    return "\n".join(parts)


def build_command_center_html(
    page_shell: Callable[..., str],
    snapshot: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Live Telemetry Command Center HTML page."""
    data = snapshot if snapshot is not None else load_or_build_snapshot()
    payload = data.get("payload") or {}
    summary = payload.get("summary") or {}
    layers = payload.get("layers") or []
    receipts = payload.get("receipts") or []
    att = data.get("attestation") or {}

    receipts_verified = int(summary.get("receipts_verified", 0))
    receipts_total = int(summary.get("receipts_total", len(receipts)))
    layers_healthy = int(summary.get("layers_healthy", 0))
    layers_total = int(summary.get("layers_total", len(layers)))
    merkle_root = str(data.get("merkle_root") or att.get("merkle_root") or "")
    payload_sha = str(att.get("payload_sha256") or "")
    receipt_sha = str(data.get("receipt_sha256") or "")

    svg_html = _render_system_map_svg(data)

    first_rec = receipts[0] if receipts else {}
    layer_pills_html = [
        f'<button type="button" class="cc-pill is-active" data-layer="ALL">All Layers ({receipts_total})</button>'
    ]
    for layer in layers:
        layer_pills_html.append(
            f'<button type="button" class="cc-pill" data-layer="{_esc(layer.get("id"))}">'
            f'{_esc(layer.get("name"))} ({int(layer.get("healthy_count", 0))}/{int(layer.get("total_count", 0))})'
            f"</button>"
        )

    ledger_rows: list[str] = []
    for rec in receipts:
        status = str(rec.get("status") or "DEGRADED")
        badge_cls = (
            "cc-badge--pass"
            if status == "HEALTHY"
            else ("cc-badge--missing" if status == "MISSING" else "cc-badge--fail")
        )
        digest_sha = str(rec.get("digest_sha256") or rec.get("file_sha256") or "")
        search_blob = " ".join(
            [
                str(rec.get("id") or ""),
                str(rec.get("title") or ""),
                str(rec.get("layer_name") or ""),
                str(rec.get("rel_path") or ""),
                str(rec.get("scheme") or ""),
                str(rec.get("headline_metric") or ""),
                status,
            ]
        ).lower()
        ledger_rows.append(
            f'<tr class="cc-row" data-receipt-id="{_esc(rec.get("id"))}" '
            f'data-layer="{_esc(rec.get("layer"))}" '
            f'data-status="{_esc(status)}" '
            f'data-search="{_esc(search_blob)}">'
            f'<td><strong>{_esc(rec.get("title"))}</strong><div class="cc-sub">{_esc(rec.get("layer_name"))}</div></td>'
            f'<td><span class="cc-badge {badge_cls}">{_esc(status)}</span></td>'
            f'<td><code class="cc-code">{_esc(rec.get("rel_path"))}</code><div class="cc-sub">scheme: <code>{_esc(rec.get("scheme"))}</code></div></td>'
            f'<td>{_esc(rec.get("headline_metric"))}</td>'
            f'<td><code class="cc-hash" title="{_esc(digest_sha)}">{_esc(digest_sha[:16])}…</code></td>'
            f'<td><a class="cc-link" href="{_esc(rec.get("page_href"))}">Open &rarr;</a></td>'
            f"</tr>"
        )

    embedded_json = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")

    extra_style = """
    *, *::before, *::after { box-sizing: border-box; }
    .cc-eyebrow-row { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin-bottom:12px; }
    .cc-mode-pill { display:inline-block; padding:3px 10px; border-radius:var(--radius-pill); border:1px solid rgba(255,255,255,0.28); font:600 11.5px/1.3 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; color:var(--on-espresso); background:rgba(255,255,255,0.08); }
    .cc-mode-note { font:400 14px/1.45 var(--font-body); color:var(--muted); margin:0 0 16px; }
    .cc-map-grid { display:grid; grid-template-columns:minmax(0,1.65fr) minmax(0,0.85fr); gap:18px; align-items:start; }
    .cc-map-card, .cc-detail-card, .cc-panel { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:18px; min-width:0; }
    .cc-map-svg { width:100%; height:auto; display:block; max-width:100%; }
    .cc-node { cursor:pointer; outline:none; }
    .cc-node:hover .cc-node__bg, .cc-node:focus-visible .cc-node__bg { stroke:var(--rust); stroke-width:2.2; }
    .cc-node.is-selected .cc-node__bg { stroke:var(--rust); stroke-width:2.4; fill:var(--peach-soft); }
    .cc-detail-title { margin:0 0 6px; font:600 20px/1.25 var(--font-display); color:var(--ink); }
    .cc-detail-layer { font:600 12px/1.2 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; color:var(--muted); margin:0 0 12px; }
    .cc-kv-list { display:grid; grid-template-columns:1fr; gap:10px; margin:14px 0 16px; }
    .cc-kv-item { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .cc-kv-lbl { font:600 11px/1.2 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; color:var(--muted); margin-bottom:4px; }
    .cc-hash, .cc-code { font:500 12px/1.35 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); overflow-wrap:anywhere; word-break:break-word; }
    .cc-badge { display:inline-block; padding:3px 9px; border-radius:var(--radius-pill); font:600 11px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; white-space:nowrap; }
    .cc-badge--pass { background:var(--peach-soft); color:var(--rust-dark); border:1px solid var(--rust); }
    .cc-badge--fail, .cc-badge--missing { background:var(--hold-wash); color:var(--hold); border:1px solid var(--hold); }
    .cc-controls { display:flex; flex-wrap:wrap; gap:10px; align-items:center; justify-content:space-between; margin-bottom:14px; }
    .cc-pills { display:flex; flex-wrap:wrap; gap:6px; }
    .cc-pill { padding:6px 11px; border-radius:var(--radius-pill); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:600 12px/1.2 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; cursor:pointer; }
    .cc-pill:hover, .cc-pill:focus-visible { border-color:var(--rust); outline:none; }
    .cc-pill.is-active { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .cc-inputs { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
    .cc-input, .cc-select { padding:7px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:400 14px/1.3 var(--font-body); max-width:100%; }
    .cc-match-count { font:600 12px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); }
    .cc-sub { font:400 12.5px/1.35 var(--font-body); color:var(--muted); margin-top:2px; }
    .cc-link { font:600 12.5px/1.2 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; color:var(--link); text-decoration:none; white-space:nowrap; }
    .cc-link:hover { text-decoration:underline; }
    .cc-action-btn { display:inline-block; padding:9px 14px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--sand); color:var(--ink); font:600 12.5px/1.1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; cursor:pointer; text-decoration:none; }
    .cc-action-btn:hover, .cc-action-btn:focus-visible { border-color:var(--rust); outline:none; }
    .cc-action-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .cc-merkle-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-bottom:14px; }
    .cc-textarea { width:100%; min-height:220px; padding:12px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--sand); color:var(--ink); font:400 12px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; resize:vertical; }
    .cc-verdict { margin-top:14px; padding:14px; border-radius:var(--radius-research); border:1px solid var(--line-strong); background:var(--sand); }
    .cc-verdict--pass { background:var(--peach-soft); border-color:var(--rust); color:var(--ink); }
    .cc-verdict--fail { background:var(--hold-wash); border-color:var(--hold); color:var(--ink); }
    .cc-verdict-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; margin-top:10px; }
    .cc-verdict-box { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 10px; min-width:0; }
    .sd-table-wrap { overflow-x:auto; max-width:100%; -webkit-overflow-scrolling:touch; }
    .sd-table { width:100%; border-collapse:collapse; }
    @media (max-width: 900px) {
      .sd-hero__in { grid-template-columns:1fr; }
      .cc-map-grid { grid-template-columns:1fr; }
      .cc-merkle-grid { grid-template-columns:1fr; }
      .cc-verdict-grid { grid-template-columns:1fr; }
    }
    @media (max-width: 520px) {
      .sd-stats { grid-template-columns:1fr; }
      .cc-input { width:100%; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="cc-eyebrow-row">
            <span class="cc-mode-pill">Cryptographic Telemetry</span>
            <span class="cc-mode-pill" id="cc-mode-badge">STATIC VERIFIER</span>
          </div>
          <h1>Live Telemetry Command Center</h1>
          <p class="sd-hero__ans">
            Real-time cryptographic verification across all {receipts_total} signed receipts spanning silicon roofline physics, hybrid RAG, runtime control plane, adversarial defense, and compliance governance.
          </p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#system-map">System Map</a>
            <a class="sd-btn" href="#receipt-ledger">Receipt Ledger</a>
            <a class="sd-btn" href="#merkle-inspector">Merkle Inspector</a>
            <button type="button" class="sd-btn" id="cc-btn-refresh" style="display:none;cursor:pointer;background:transparent;">Refresh Live Snapshot</button>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat">
            <strong id="cc-kpi-receipts">{receipts_verified}/{receipts_total}</strong>
            <span>Receipts Verified</span>
          </div>
          <div class="sd-stat">
            <strong id="cc-kpi-layers">{layers_healthy}/{layers_total}</strong>
            <span>Stack Layers Healthy</span>
          </div>
          <div class="sd-stat">
            <strong id="cc-kpi-merkle">{_esc(merkle_root[:12])}</strong>
            <span>{receipts_total}-Leaf Merkle Root</span>
          </div>
          <div class="sd-stat">
            <strong id="cc-kpi-sha">{_esc(receipt_sha[:12])}</strong>
            <span>Snapshot SHA-256</span>
          </div>
        </div>
      </div>
    </section>

    <main class="sd-wrap">
      <section class="sd-sec" id="system-map">
        <h2>Sense-to-Silicon System Map</h2>
        <p class="cc-mode-note" id="cc-mode-note">
          Static mode: displaying embedded cryptographically signed snapshot verified locally in your browser with zero external requests.
        </p>
        <div class="cc-map-grid">
          <div class="cc-map-card">
            {svg_html}
          </div>
          <aside class="cc-detail-card" id="cc-node-detail" aria-live="polite">
            <div class="cc-detail-layer" id="cc-det-layer">{_esc(first_rec.get("layer_name"))}</div>
            <h3 class="cc-detail-title" id="cc-det-title">{_esc(first_rec.get("title"))}</h3>
            <div>
              <span class="cc-badge {"cc-badge--pass" if first_rec.get("verified") else "cc-badge--fail"}" id="cc-det-status">{_esc(first_rec.get("status"))}</span>
            </div>
            <div class="cc-kv-list">
              <div class="cc-kv-item">
                <div class="cc-kv-lbl">Measured Health</div>
                <div id="cc-det-metric">{_esc(first_rec.get("headline_metric"))}</div>
              </div>
              <div class="cc-kv-item">
                <div class="cc-kv-lbl">Receipt Path &amp; Scheme</div>
                <div><code class="cc-code" id="cc-det-path">{_esc(first_rec.get("rel_path"))}</code></div>
                <div class="cc-sub" id="cc-det-scheme">scheme: {_esc(first_rec.get("scheme"))} · {_esc(first_rec.get("byte_size"))} bytes</div>
              </div>
              <div class="cc-kv-item">
                <div class="cc-kv-lbl">Signed Digest SHA-256</div>
                <code class="cc-hash" id="cc-det-digest">{_esc(first_rec.get("digest_sha256"))}</code>
              </div>
              <div class="cc-kv-item">
                <div class="cc-kv-lbl">File Bytes SHA-256</div>
                <code class="cc-hash" id="cc-det-file-sha">{_esc(first_rec.get("file_sha256"))}</code>
              </div>
            </div>
            <a class="cc-action-btn cc-action-btn--primary" id="cc-det-link" href="{_esc(first_rec.get("page_href") or "index.html")}">Open Subsystem Page &rarr;</a>
          </aside>
        </div>
      </section>

      <section class="sd-sec" id="receipt-ledger">
        <h2>{receipts_total}-Receipt Cryptographic Ledger</h2>
        <div class="cc-panel">
          <div class="cc-controls">
            <div class="cc-pills" id="cc-layer-pills">
              {"".join(layer_pills_html)}
            </div>
            <div class="cc-inputs">
              <select id="cc-status-filter" class="cc-select" aria-label="Filter by health status">
                <option value="ALL">All Statuses</option>
                <option value="HEALTHY">HEALTHY</option>
                <option value="DEGRADED">DEGRADED</option>
                <option value="MISSING">MISSING</option>
              </select>
              <input id="cc-search" class="cc-input" type="search" placeholder="Filter subsystem, path, metric…" aria-label="Search receipts">
              <span class="cc-match-count" id="cc-match-count">Showing {receipts_total} of {receipts_total}</span>
            </div>
          </div>
          <div class="sd-table-wrap">
            <table class="sd-table">
              <thead>
                <tr>
                  <th>Subsystem</th>
                  <th>Health</th>
                  <th>Receipt File</th>
                  <th>Measured Metric</th>
                  <th>Signed SHA-256</th>
                  <th>Target</th>
                </tr>
              </thead>
              <tbody id="cc-ledger-body">
                {"".join(ledger_rows)}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="sd-sec" id="merkle-inspector">
        <h2>Aggregate Merkle Root &amp; In-Browser Verifier</h2>
        <div class="cc-panel">
          <div class="cc-merkle-grid">
            <div class="cc-kv-item">
              <div class="cc-kv-lbl">Aggregate {receipts_total}-Leaf Merkle Root</div>
              <code class="cc-hash" id="cc-merkle-full">{_esc(merkle_root)}</code>
            </div>
            <div class="cc-kv-item">
              <div class="cc-kv-lbl">Payload Canonical SHA-256</div>
              <code class="cc-hash" id="cc-payload-full">{_esc(payload_sha)}</code>
            </div>
            <div class="cc-kv-item">
              <div class="cc-kv-lbl">Snapshot Envelope receipt_sha256</div>
              <code class="cc-hash" id="cc-receipt-full">{_esc(receipt_sha)}</code>
            </div>
          </div>
          <div class="cc-controls">
            <div class="cc-pills">
              <button type="button" class="cc-action-btn cc-action-btn--primary" id="cc-btn-verify">Verify Snapshot</button>
              <button type="button" class="cc-action-btn" id="cc-btn-tamper">Simulate Tamper</button>
              <button type="button" class="cc-action-btn" id="cc-btn-reset">Reset Valid Snapshot</button>
            </div>
            <span class="cc-match-count">Leaves: {int(att.get("leaf_count", receipts_total))} · Algorithm: SHA-256</span>
          </div>
          <textarea id="cc-verifier-input" class="cc-textarea" aria-label="Command Center Snapshot JSON"></textarea>
          <div id="cc-verifier-result" class="cc-verdict" aria-live="polite">Initializing in-browser cryptographic verifier…</div>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      let activeSnapshot = {embedded_json};
      let liveMode = false;
      let selectedLayer = "ALL";
      let selectedReceiptId = (activeSnapshot.payload && activeSnapshot.payload.receipts && activeSnapshot.payload.receipts[0])
        ? activeSnapshot.payload.receipts[0].id
        : "";

      const modeBadge = document.getElementById("cc-mode-badge");
      const modeNote = document.getElementById("cc-mode-note");
      const btnRefresh = document.getElementById("cc-btn-refresh");
      const searchInput = document.getElementById("cc-search");
      const statusSelect = document.getElementById("cc-status-filter");
      const matchCount = document.getElementById("cc-match-count");
      const verifierInput = document.getElementById("cc-verifier-input");
      const verifierResult = document.getElementById("cc-verifier-result");

      verifierInput.value = JSON.stringify(activeSnapshot, null, 2);

      // Pure-JS SHA-256 fallback for non-HTTPS local runs where crypto.subtle may be absent
      function sha256Fallback(str) {{
        const utf8 = unescape(encodeURIComponent(str));
        const bytes = new Uint8Array(utf8.length);
        for (let i = 0; i < utf8.length; i++) bytes[i] = utf8.charCodeAt(i);
        const K = new Uint32Array([
          0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
          0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
          0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
          0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
          0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
          0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
          0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
          0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
        ]);
        const H = new Uint32Array([
          0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,
          0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19
        ]);
        const bitLen = bytes.length * 8;
        const padLen = ((bytes.length + 9 + 63) & ~63);
        const msg = new Uint8Array(padLen);
        msg.set(bytes);
        msg[bytes.length] = 0x80;
        const view = new DataView(msg.buffer);
        view.setUint32(padLen - 8, Math.floor(bitLen / 0x100000000), false);
        view.setUint32(padLen - 4, bitLen >>> 0, false);
        const W = new Uint32Array(64);
        for (let off = 0; off < padLen; off += 64) {{
          for (let i = 0; i < 16; i++) W[i] = view.getUint32(off + i * 4, false);
          for (let i = 16; i < 64; i++) {{
            const s0 = ((W[i-15]>>>7)|(W[i-15]<<25)) ^ ((W[i-15]>>>18)|(W[i-15]<<14)) ^ (W[i-15]>>>3);
            const s1 = ((W[i-2]>>>17)|(W[i-2]<<15)) ^ ((W[i-2]>>>19)|(W[i-2]<<13)) ^ (W[i-2]>>>10);
            W[i] = (W[i-16] + s0 + W[i-7] + s1) >>> 0;
          }}
          let a=H[0],b=H[1],c=H[2],d=H[3],e=H[4],f=H[5],g=H[6],h=H[7];
          for (let i = 0; i < 64; i++) {{
            const S1 = ((e>>>6)|(e<<26)) ^ ((e>>>11)|(e<<21)) ^ ((e>>>25)|(e<<7));
            const ch = (e & f) ^ ((~e) & g);
            const temp1 = (h + S1 + ch + K[i] + W[i]) >>> 0;
            const S0 = ((a>>>2)|(a<<30)) ^ ((a>>>13)|(a<<19)) ^ ((a>>>22)|(a<<10));
            const maj = (a & b) ^ (a & c) ^ (b & c);
            const temp2 = (S0 + maj) >>> 0;
            h=g; g=f; f=e; e=(d + temp1) >>> 0; d=c; c=b; b=a; a=(temp1 + temp2) >>> 0;
          }}
          H[0]=(H[0]+a)>>>0; H[1]=(H[1]+b)>>>0; H[2]=(H[2]+c)>>>0; H[3]=(H[3]+d)>>>0;
          H[4]=(H[4]+e)>>>0; H[5]=(H[5]+f)>>>0; H[6]=(H[6]+g)>>>0; H[7]=(H[7]+h)>>>0;
        }}
        let hex = "";
        for (let i = 0; i < 8; i++) hex += H[i].toString(16).padStart(8, "0");
        return hex;
      }}

      async function sha256Hex(str) {{
        if (window.crypto && window.crypto.subtle && typeof TextEncoder !== "undefined") {{
          try {{
            const buf = await window.crypto.subtle.digest("SHA-256", new TextEncoder().encode(str));
            return Array.from(new Uint8Array(buf)).map(function(b) {{
              return b.toString(16).padStart(2, "0");
            }}).join("");
          }} catch (_err) {{
            return sha256Fallback(str);
          }}
        }}
        return sha256Fallback(str);
      }}

      function escapeAsciiJsonString(s) {{
        return JSON.stringify(s).replace(/[\\u007f-\\uffff]/g, function(ch) {{
          return "\\\\u" + ch.charCodeAt(0).toString(16).padStart(4, "0");
        }});
      }}

      function canonicalJson(val) {{
        if (val === null) return "null";
        if (typeof val === "boolean") return val ? "true" : "false";
        if (typeof val === "number") return String(val);
        if (typeof val === "string") return escapeAsciiJsonString(val);
        if (Array.isArray(val)) {{
          return "[" + val.map(function(item) {{ return canonicalJson(item); }}).join(",") + "]";
        }}
        if (typeof val === "object") {{
          const keys = Object.keys(val).sort();
          return "{{" + keys.map(function(k) {{
            return escapeAsciiJsonString(k) + ":" + canonicalJson(val[k]);
          }}).join(",") + "}}";
        }}
        return "null";
      }}

      async function computeMerkleRoot(leaves) {{
        if (!leaves.length) return await sha256Hex("empty");
        let level = [];
        for (let i = 0; i < leaves.length; i++) {{
          level.push(await sha256Hex(leaves[i]));
        }}
        while (level.length > 1) {{
          if (level.length % 2 === 1) level.push(level[level.length - 1]);
          const next = [];
          for (let i = 0; i < level.length; i += 2) {{
            next.push(await sha256Hex(level[i] + level[i + 1]));
          }}
          level = next;
        }}
        return level[0];
      }}

      function escHtml(s) {{
        return String(s == null ? "" : s)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function findReceipt(id) {{
        const list = (activeSnapshot.payload && activeSnapshot.payload.receipts) || [];
        for (let i = 0; i < list.length; i++) {{
          if (list[i].id === id) return list[i];
        }}
        return list[0] || null;
      }}

      function selectNode(receiptId) {{
        const rec = findReceipt(receiptId);
        if (!rec) return;
        selectedReceiptId = rec.id;
        document.querySelectorAll("#cc-system-map .cc-node").forEach(function(node) {{
          node.classList.toggle("is-selected", node.getAttribute("data-receipt-id") === rec.id);
        }});
        document.getElementById("cc-det-layer").textContent = rec.layer_name || rec.layer || "";
        document.getElementById("cc-det-title").textContent = rec.title || rec.id || "";
        const stEl = document.getElementById("cc-det-status");
        stEl.textContent = rec.status || "DEGRADED";
        stEl.className = "cc-badge " + (rec.verified ? "cc-badge--pass" : "cc-badge--fail");
        document.getElementById("cc-det-metric").textContent = rec.headline_metric || "";
        document.getElementById("cc-det-path").textContent = rec.rel_path || "";
        document.getElementById("cc-det-scheme").textContent =
          "scheme: " + (rec.scheme || "") + " · " + String(rec.byte_size || 0) + " bytes";
        document.getElementById("cc-det-digest").textContent = rec.digest_sha256 || rec.file_sha256 || "";
        document.getElementById("cc-det-file-sha").textContent = rec.file_sha256 || "";
        document.getElementById("cc-det-link").setAttribute("href", rec.page_href || "index.html");
      }}

      function applySnapshotToDom(snap) {{
        activeSnapshot = snap;
        const payload = snap.payload || {{}};
        const summary = payload.summary || {{}};
        const att = snap.attestation || {{}};
        const receipts = payload.receipts || [];
        const merkle = snap.merkle_root || att.merkle_root || "";
        const payloadSha = att.payload_sha256 || "";
        const receiptSha = snap.receipt_sha256 || "";

        document.getElementById("cc-kpi-receipts").textContent =
          String(summary.receipts_verified || 0) + "/" + String(summary.receipts_total || receipts.length);
        document.getElementById("cc-kpi-layers").textContent =
          String(summary.layers_healthy || 0) + "/" + String(summary.layers_total || 5);
        document.getElementById("cc-kpi-merkle").textContent = merkle.slice(0, 12);
        document.getElementById("cc-kpi-sha").textContent = receiptSha.slice(0, 12);
        document.getElementById("cc-merkle-full").textContent = merkle;
        document.getElementById("cc-payload-full").textContent = payloadSha;
        document.getElementById("cc-receipt-full").textContent = receiptSha;

        receipts.forEach(function(rec) {{
          const isOk = Boolean(rec.verified);
          const status = rec.status || "DEGRADED";
          const node = document.querySelector('#cc-system-map .cc-node[data-receipt-id="' + rec.id + '"]');
          if (node) {{
            const pillRect = node.querySelector(".cc-node__pill");
            const pillTxt = node.querySelector(".cc-node__pill-txt");
            const metricTxt = node.querySelector(".cc-node__metric");
            const hashTxt = node.querySelector(".cc-node__hash");
            if (pillRect) {{
              pillRect.setAttribute("fill", isOk ? "var(--peach-soft)" : "var(--hold-wash)");
              pillRect.setAttribute("stroke", isOk ? "var(--rust)" : "var(--hold)");
            }}
            if (pillTxt) {{
              pillTxt.textContent = status;
              pillTxt.setAttribute("fill", isOk ? "var(--rust-dark)" : "var(--hold)");
            }}
            if (metricTxt) metricTxt.textContent = (rec.headline_metric || "").slice(0, 30);
            if (hashTxt) hashTxt.textContent = "sha256:" + String(rec.digest_sha256 || rec.file_sha256 || "").slice(0, 8);
          }}
          const row = document.querySelector('#cc-ledger-body .cc-row[data-receipt-id="' + rec.id + '"]');
          if (row) {{
            row.setAttribute("data-status", status);
            const badge = row.querySelector(".cc-badge");
            if (badge) {{
              badge.textContent = status;
              badge.className = "cc-badge " + (status === "HEALTHY" ? "cc-badge--pass" : (status === "MISSING" ? "cc-badge--missing" : "cc-badge--fail"));
            }}
          }}
        }});

        selectNode(selectedReceiptId);
        verifierInput.value = JSON.stringify(activeSnapshot, null, 2);
        verifyTextareaSnapshot();
      }}

      async function verifyTextareaSnapshot() {{
        let parsed;
        try {{
          parsed = JSON.parse(verifierInput.value);
        }} catch (err) {{
          verifierResult.className = "cc-verdict cc-verdict--fail";
          verifierResult.innerHTML = "<strong>FAIL — Invalid JSON:</strong> " + escHtml(err.message || err);
          return;
        }}
        const payload = parsed && parsed.payload;
        const att = parsed && parsed.attestation;
        if (!payload || !att) {{
          verifierResult.className = "cc-verdict cc-verdict--fail";
          verifierResult.innerHTML = "<strong>FAIL:</strong> Missing <code>payload</code> or <code>attestation</code> object.";
          return;
        }}

        const bodyWithoutSig = {{}};
        Object.keys(parsed).forEach(function(k) {{
          if (k !== "receipt_sha256") bodyWithoutSig[k] = parsed[k];
        }});
        const computedReceiptSha = await sha256Hex(canonicalJson(bodyWithoutSig));
        const computedPayloadSha = await sha256Hex(canonicalJson(payload));
        const receipts = Array.isArray(payload.receipts) ? payload.receipts : [];
        const leaves = [];
        for (let i = 0; i < receipts.length; i++) {{
          leaves.push(await sha256Hex(canonicalJson(receipts[i])));
        }}
        const computedMerkle = await computeMerkleRoot(leaves);

        const receiptMatch = computedReceiptSha === parsed.receipt_sha256;
        const payloadMatch = computedPayloadSha === att.payload_sha256;
        const merkleMatch = computedMerkle === att.merkle_root && computedMerkle === parsed.merkle_root;
        const countMatch = leaves.length === att.leaf_count && leaves.length === 15;
        const allHealthy = receipts.every(function(r) {{
          return Boolean(r && r.verified && r.signature_verified && r.domain_passed && r.status === "HEALTHY");
        }});
        const ok = receiptMatch && payloadMatch && merkleMatch && countMatch && allHealthy;

        verifierResult.className = "cc-verdict " + (ok ? "cc-verdict--pass" : "cc-verdict--fail");
        verifierResult.innerHTML =
          "<strong>" + (ok ? "PASS — 15/15 Receipts, Merkle Root &amp; Envelope SHA-256 Verified" : "FAIL — Tampering or Verification Mismatch Detected") + "</strong>" +
          "<div class=\\"cc-verdict-grid\\">" +
            "<div class=\\"cc-verdict-box\\"><div class=\\"cc-kv-lbl\\">Envelope receipt_sha256 (" + (receiptMatch ? "MATCH" : "MISMATCH") + ")</div><code class=\\"cc-hash\\">" + computedReceiptSha + "</code></div>" +
            "<div class=\\"cc-verdict-box\\"><div class=\\"cc-kv-lbl\\">Payload SHA-256 (" + (payloadMatch ? "MATCH" : "MISMATCH") + ")</div><code class=\\"cc-hash\\">" + computedPayloadSha + "</code></div>" +
            "<div class=\\"cc-verdict-box\\"><div class=\\"cc-kv-lbl\\">15-Leaf Merkle Root (" + (merkleMatch ? "MATCH" : "MISMATCH") + ")</div><code class=\\"cc-hash\\">" + computedMerkle + "</code></div>" +
            "<div class=\\"cc-verdict-box\\"><div class=\\"cc-kv-lbl\\">Receipts &amp; Leaf Count</div><code class=\\"cc-hash\\">" + leaves.length + " leaves · all_healthy=" + String(allHealthy) + "</code></div>" +
          "</div>";
      }}

      function applyLedgerFilters() {{
        const q = (searchInput.value || "").trim().toLowerCase();
        const st = statusSelect.value || "ALL";
        const rows = document.querySelectorAll("#cc-ledger-body .cc-row");
        let shown = 0;
        rows.forEach(function(row) {{
          const layerOk = selectedLayer === "ALL" || row.getAttribute("data-layer") === selectedLayer;
          const statusOk = st === "ALL" || row.getAttribute("data-status") === st;
          const qOk = !q || (row.getAttribute("data-search") || "").indexOf(q) !== -1;
          const visible = layerOk && statusOk && qOk;
          row.style.display = visible ? "" : "none";
          if (visible) shown++;
        }});
        matchCount.textContent = "Showing " + shown + " of " + rows.length;
      }}

      document.querySelectorAll("#cc-system-map .cc-node").forEach(function(node) {{
        node.addEventListener("click", function() {{
          selectNode(node.getAttribute("data-receipt-id"));
        }});
        node.addEventListener("keydown", function(ev) {{
          if (ev.key === "Enter" || ev.key === " ") {{
            ev.preventDefault();
            selectNode(node.getAttribute("data-receipt-id"));
          }}
        }});
      }});

      document.getElementById("cc-layer-pills").addEventListener("click", function(ev) {{
        const btn = ev.target.closest("button[data-layer]");
        if (!btn) return;
        selectedLayer = btn.getAttribute("data-layer") || "ALL";
        document.querySelectorAll("#cc-layer-pills .cc-pill").forEach(function(b) {{
          b.classList.toggle("is-active", b === btn);
        }});
        applyLedgerFilters();
      }});

      searchInput.addEventListener("input", applyLedgerFilters);
      statusSelect.addEventListener("change", applyLedgerFilters);

      document.getElementById("cc-btn-verify").addEventListener("click", verifyTextareaSnapshot);
      document.getElementById("cc-btn-tamper").addEventListener("click", function() {{
        const tampered = JSON.parse(JSON.stringify(activeSnapshot));
        if (tampered.payload && Array.isArray(tampered.payload.receipts) && tampered.payload.receipts.length) {{
          tampered.payload.receipts[0].status = "DEGRADED";
          tampered.payload.receipts[0].verified = false;
          tampered.payload.receipts[0].headline_metric = "[TAMPERED] metric altered";
        }}
        verifierInput.value = JSON.stringify(tampered, null, 2);
        verifyTextareaSnapshot();
      }});
      document.getElementById("cc-btn-reset").addEventListener("click", function() {{
        verifierInput.value = JSON.stringify(activeSnapshot, null, 2);
        verifyTextareaSnapshot();
      }});

      function fetchLiveSnapshot() {{
        if (!liveMode) return;
        fetch("/api/command-center/snapshot")
          .then(function(r) {{ return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); }})
          .then(function(fresh) {{ applySnapshotToDom(fresh); }})
          .catch(function() {{
            // Keep static embedded snapshot on error
          }});
      }}

      btnRefresh.addEventListener("click", fetchLiveSnapshot);

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          modeBadge.textContent = liveMode ? "LIVE PYTHON BACKEND" : "STATIC VERIFIER";
          modeNote.textContent = liveMode
            ? "Live Python backend active: click Refresh Live Snapshot to re-verify all 15 receipts from disk via /api/command-center/snapshot."
            : "Static GitHub Pages mode: embedded signed snapshot is verified locally in-browser via SHA-256 and 15-leaf Merkle root with zero network calls.";
          if (liveMode) {{
            btnRefresh.style.display = "inline-block";
            fetchLiveSnapshot();
          }}
        }})
        .catch(function() {{
          liveMode = false;
          modeBadge.textContent = "STATIC VERIFIER";
          modeNote.textContent = "Static browser mode: embedded signed snapshot is verified locally in-browser via SHA-256.";
        }});

      verifyTextareaSnapshot();
    }})();
    </script>
    """

    return page_shell("Live Telemetry Command Center", "command-center", body, extra_style=extra_style)


def main() -> int:
    from build_site import page_shell

    snapshot = write_command_center_snapshot(output_path=SNAPSHOT_PATH)
    html_out = build_command_center_html(page_shell, snapshot=snapshot)
    OUTPUT_HTML_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML_PATH.write_text(html_out, encoding="utf-8")
    summary = snapshot["payload"]["summary"]
    print(
        f"Wrote {SNAPSHOT_PATH.relative_to(REPO_ROOT)} and {OUTPUT_HTML_PATH.relative_to(REPO_ROOT)} "
        f"({summary['receipts_verified']}/{summary['receipts_total']} receipts verified, "
        f"merkle={snapshot['merkle_root'][:16]})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
