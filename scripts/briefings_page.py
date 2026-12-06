"""HTML generator for site/briefings.html (Role-Tailored Hiring Briefings & Executive Proof-Pack)."""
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

from ai_jobs.briefings import (
    RECEIPT_SPECS,
    load_or_build_hiring_proof_pack,
    render_hiring_proof_pack_markdown,
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _render_dossier_ssr(dossier: dict[str, Any]) -> str:
    """Server-side render the initial dossier so the page is complete even before JS runs."""
    metrics_cards = []
    for m in dossier.get("key_metrics") or []:
        ok = bool(m.get("verified"))
        badge_cls = "brf-badge--pass" if ok else "brf-badge--fail"
        badge_txt = "VERIFIED" if ok else "UNVERIFIED"
        metrics_cards.append(
            f'<div class="brf-metric">'
            f'  <div class="brf-metric__top">'
            f'    <span class="brf-metric__lbl">{_esc(m.get("label"))}</span>'
            f'    <span class="brf-badge {badge_cls}">{badge_txt}</span>'
            f'  </div>'
            f'  <div class="brf-metric__val">{_esc(m.get("value"))}</div>'
            f'  <div class="brf-metric__det">{_esc(m.get("detail"))}</div>'
            f'  <div class="brf-metric__src"><code>{_esc(m.get("source_path"))}</code> · <code>{_esc(str(m.get("source_sha256") or "")[:16])}</code></div>'
            f'</div>'
        )

    highlights_html = []
    for h in dossier.get("proof_highlights") or []:
        highlights_html.append(
            f'<div class="brf-item">'
            f'  <div class="brf-item__title">{_esc(h.get("title"))}</div>'
            f'  <p class="brf-item__desc">{_esc(h.get("impact"))}</p>'
            f'  <div class="brf-item__meta">'
            f'    <span>Artifact: <code>{_esc(h.get("artifact_path"))}</code></span>'
            f'    <span>Verify: <code>{_esc(h.get("reproduction_cmd"))}</code></span>'
            f'  </div>'
            f'</div>'
        )

    questions_html = []
    for idx, q in enumerate(dossier.get("interview_questions") or [], start=1):
        questions_html.append(
            f'<div class="brf-item">'
            f'  <div class="brf-item__title">{idx}. {_esc(q.get("question"))}</div>'
            f'  <p class="brf-item__desc"><strong>What to listen for:</strong> {_esc(q.get("what_to_listen_for"))}</p>'
            f'  <div class="brf-item__meta"><span>Verified evidence: <code>{_esc(q.get("evidence_pointer"))}</code></span></div>'
            f'</div>'
        )

    citations_html = []
    for c in dossier.get("receipt_citations") or []:
        ok = bool(c.get("verified"))
        badge_cls = "brf-badge--pass" if ok else "brf-badge--fail"
        badge_txt = "VERIFIED" if ok else "FAILED"
        citations_html.append(
            f'<div class="brf-cite">'
            f'  <span class="brf-badge {badge_cls}">{badge_txt}</span>'
            f'  <code>{_esc(c.get("path"))}</code>'
            f'  <code class="brf-hash">{_esc(str(c.get("sha256") or "")[:16])}</code>'
            f'</div>'
        )

    return (
        f'<div class="brf-dossier-head">'
        f'  <div>'
        f'    <div class="brf-kicker">{_esc(dossier.get("reading_time_minutes", 3))}-Minute Executive Dossier · <code>{_esc(dossier.get("role_id"))}</code></div>'
        f'    <h3 class="brf-dossier-title">{_esc(dossier.get("role_title"))}</h3>'
        f'  </div>'
        f'</div>'
        f'<blockquote class="brf-headline">{_esc(dossier.get("headline"))}</blockquote>'
        f'<p class="brf-summary">{_esc(dossier.get("executive_summary"))}</p>'
        f'<h4 class="brf-subhead">Verified Live Metrics</h4>'
        f'<div class="brf-metrics-grid">{"".join(metrics_cards)}</div>'
        f'<h4 class="brf-subhead">Concrete Proof Highlights &amp; Reproduction</h4>'
        f'<div class="brf-list">{"".join(highlights_html)}</div>'
        f'<h4 class="brf-subhead">Deep-Dive Interview Questions</h4>'
        f'<div class="brf-list">{"".join(questions_html)}</div>'
        f'<h4 class="brf-subhead">Cited Cryptographic Receipts</h4>'
        f'<div class="brf-cites">{"".join(citations_html)}</div>'
    )


def build_briefings_html(
    page_shell: Callable[..., str],
    pack: dict[str, Any] | None = None,
) -> str:
    """Build the interactive Role-Tailored Hiring Briefings & Proof-Pack Exporter page."""
    data = pack if pack is not None else load_or_build_hiring_proof_pack()
    md_text = render_hiring_proof_pack_markdown(data)

    summary = data.get("summary") or {}
    receipts = data.get("receipts") or {}
    dossiers = data.get("dossiers") or []
    dossiers_total = int(summary.get("dossiers_total", len(dossiers)))
    receipts_verified = int(summary.get("receipts_verified", 0))
    receipts_total = int(summary.get("receipts_total", len(RECEIPT_SPECS)))
    pack_sha = str(data.get("receipt_sha256") or "")

    tab_buttons = []
    for idx, d in enumerate(dossiers):
        active_cls = " is-active" if idx == 0 else ""
        selected = "true" if idx == 0 else "false"
        tab_buttons.append(
            f'<button type="button" class="brf-tab{active_cls}" role="tab" '
            f'aria-selected="{selected}" data-role="{_esc(d.get("role_id"))}">'
            f'{_esc(d.get("role_title"))}'
            f"</button>"
        )

    ledger_rows = []
    for key, _, _ in RECEIPT_SPECS:
        rec = receipts.get(key) or {}
        ok = bool(rec.get("verified"))
        badge_cls = "brf-badge--pass" if ok else "brf-badge--fail"
        badge_txt = "VERIFIED" if ok else "FAILED"
        ledger_rows.append(
            f"<tr>"
            f'<td><code>{_esc(rec.get("path"))}</code></td>'
            f'<td><span class="brf-badge {badge_cls}">{badge_txt}</span></td>'
            f'<td><code>{_esc(rec.get("signature_scheme"))}</code></td>'
            f'<td>{_esc(rec.get("summary"))}</td>'
            f'<td><code class="brf-hash">{_esc(rec.get("sha256"))}</code></td>'
            f"</tr>"
        )

    initial_dossier_html = _render_dossier_ssr(dossiers[0]) if dossiers else "<p>No dossiers available.</p>"
    pack_json_safe = json.dumps(data).replace("</", "<\\/")
    md_json_safe = json.dumps(md_text).replace("</", "<\\/")

    extra_style = """
    .brf-wrap, .brf-wrap * { box-sizing:border-box; }
    .brf-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .brf-hash { font-size:12px; word-break:break-all; overflow-wrap:anywhere; }
    .brf-hero-btn { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .brf-tabs { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .brf-tab { padding:9px 13px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:600 12.5px/1.15 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; cursor:pointer; }
    .brf-tab:hover { border-color:var(--rust); }
    .brf-tab.is-active { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .brf-actions { display:flex; flex-wrap:wrap; gap:8px; margin:0 0 14px; align-items:center; }
    .brf-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--sand); color:var(--ink); cursor:pointer; }
    .brf-btn:hover { border-color:var(--rust); }
    .brf-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .brf-btn--primary:hover { opacity:0.92; }
    .brf-status { font:600 12.5px/1.3 var(--font-label); color:var(--muted); min-height:18px; }
    .brf-dossier-head { display:flex; justify-content:space-between; align-items:flex-start; gap:12px; flex-wrap:wrap; margin-bottom:10px; }
    .brf-kicker { font:600 11.5px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); margin-bottom:4px; }
    .brf-dossier-title { margin:0; font:700 24px/1.2 var(--font-display); color:var(--ink); }
    .brf-headline { margin:10px 0 12px; padding:12px 14px; border-left:4px solid var(--rust); background:var(--peach-soft); border-radius:0 var(--radius-mark) var(--radius-mark) 0; font:600 15.5px/1.45 var(--font-body); color:var(--ink); }
    .brf-summary { margin:0 0 16px; font-size:15px; line-height:1.6; color:var(--ink); }
    .brf-subhead { margin:20px 0 10px; font:700 13.5px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); border-bottom:1px solid var(--line); padding-bottom:6px; }
    .brf-metrics-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(230px,1fr)); gap:12px; }
    .brf-metric { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:12px 14px; min-width:0; }
    .brf-metric__top { display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:6px; }
    .brf-metric__lbl { font:600 11.5px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .brf-metric__val { font:700 19px/1.2 var(--font-display); color:var(--ink); margin-bottom:6px; }
    .brf-metric__det { font-size:13px; line-height:1.45; color:var(--ink); margin-bottom:6px; }
    .brf-metric__src { font-size:11.5px; color:var(--muted); }
    .brf-list { display:flex; flex-direction:column; gap:10px; }
    .brf-item { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:12px 14px; min-width:0; }
    .brf-item__title { font:700 15px/1.35 var(--font-body); color:var(--ink); margin-bottom:6px; }
    .brf-item__desc { margin:0 0 8px; font-size:14px; line-height:1.5; color:var(--ink); }
    .brf-item__meta { display:flex; flex-direction:column; gap:4px; font-size:12.5px; color:var(--muted); }
    .brf-cites { display:flex; flex-wrap:wrap; gap:8px; }
    .brf-cite { display:inline-flex; align-items:center; gap:6px; padding:6px 10px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--sand); font-size:12px; max-width:100%; }
    .brf-badge { display:inline-block; padding:2px 7px; border-radius:var(--radius-mark); font:700 11px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; white-space:nowrap; }
    .brf-badge--pass { background:rgba(46,125,50,0.16); color:#1b5e20; border:1px solid rgba(46,125,50,0.45); }
    .brf-badge--fail { background:var(--hold-wash); color:var(--hold); border:1px solid var(--hold); }
    [data-theme="dark"] .brf-badge--pass { color:#a5d6a7; }
    @media (prefers-color-scheme: dark) {
      :root:not([data-theme="light"]) .brf-badge--pass { color:#a5d6a7; }
    }
    .brf-pack-meta { display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:10px; margin-bottom:14px; }
    .brf-pack-box { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; min-width:0; }
    .brf-pack-lbl { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); margin-bottom:4px; }
    .sd-table-wrap { overflow-x:auto; max-width:100%; }
    @media print {
      .sd-bar, .sd-close, .brf-no-print, .sd-btns { display:none !important; }
      body, .sd-hero, .sd-card, .brf-metric, .brf-item, .brf-headline { background:#ffffff !important; color:#111111 !important; box-shadow:none !important; }
      .sd-hero { padding:12px 0 !important; border-bottom:2px solid #222222 !important; }
      .sd-hero h1, .sd-hero__ans, .sd-stat strong, .sd-stat span { color:#111111 !important; }
      .sd-card { border:1px solid #cccccc !important; break-inside:avoid; }
      .brf-metric, .brf-item { border:1px solid #dddddd !important; break-inside:avoid; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills brf-no-print" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Executive Proof Pack</span>
            <span class="ev-pill" id="brf-mode-badge">CHECKING RUNTIME</span>
          </div>
          <h1>Role-Tailored Hiring Briefings</h1>
          <p class="sd-hero__ans">Five curated 3-minute executive dossiers pulling live verified metrics and SHA-256 receipt hashes directly from all six cryptographic proof artifacts on disk.</p>
          <div class="sd-btns brf-no-print">
            <a class="sd-btn brf-hero-btn" href="#dossier-workbench">Read 3-Minute Dossiers</a>
            <a class="sd-btn" href="#receipt-ledger">Inspect 6 Verified Receipts</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong id="brf-kpi-dossiers">{dossiers_total} Personas</strong><span>3-Min Executive Dossiers</span></div>
          <div class="sd-stat"><strong id="brf-kpi-receipts">{receipts_verified}/{receipts_total}</strong><span>Source Receipts Verified</span></div>
          <div class="sd-stat"><strong id="brf-kpi-sha">{_esc(pack_sha[:12])}</strong><span>Pack SHA-256 Prefix</span></div>
          <div class="sd-stat"><strong>Zero-GPU</strong><span>1-Command Reproducible</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap brf-wrap">
      <section class="sd-sec" id="dossier-workbench">
        <h2>Interactive Executive Dossier Selector</h2>
        <p class="sd-lead brf-no-print" id="brf-mode-note">Detecting runtime mode...</p>

        <div class="brf-tabs brf-no-print" id="brf-role-tabs" role="tablist" aria-label="Select hiring persona">
          {"".join(tab_buttons)}
        </div>

        <div class="brf-actions brf-no-print" role="group" aria-label="Export and print controls">
          <button type="button" class="brf-btn brf-btn--primary" id="brf-copy-md">Copy Markdown</button>
          <button type="button" class="brf-btn" id="brf-dl-md">Download HIRING_PROOF_PACK.md</button>
          <button type="button" class="brf-btn" id="brf-copy-json">Copy JSON</button>
          <button type="button" class="brf-btn" id="brf-dl-json">Download hiring_proof_pack.json</button>
          <button type="button" class="brf-btn" id="brf-print">Print Dossier</button>
          <button type="button" class="brf-btn" id="brf-refresh-live" style="display:none;">Refresh Live Pack</button>
          <span class="brf-status" id="brf-action-status" aria-live="polite"></span>
        </div>

        <article class="sd-card" id="brf-dossier-panel" role="tabpanel">
          {initial_dossier_html}
        </article>
      </section>

      <section class="sd-sec" id="receipt-ledger">
        <h2>Live Verified Receipt Hash Ledger</h2>
        <p class="sd-lead">Every metric above is extracted directly from these six signed artifacts and sealed into the Hiring Proof Pack via canonical SHA-256.</p>
        <div class="sd-card">
          <div class="brf-pack-meta">
            <div class="brf-pack-box">
              <div class="brf-pack-lbl">Overall Pack SHA-256</div>
              <code class="brf-hash" id="brf-pack-sha-full">{_esc(pack_sha)}</code>
            </div>
            <div class="brf-pack-box">
              <div class="brf-pack-lbl">Contract &amp; Schema</div>
              <code>{_esc(data.get("contract"))}</code> · <code>v{_esc(data.get("schema_version"))}</code>
            </div>
            <div class="brf-pack-box">
              <div class="brf-pack-lbl">Generated (UTC)</div>
              <code id="brf-generated-at">{_esc(data.get("generated_at"))}</code>
            </div>
          </div>
          <div class="sd-table-wrap">
            <table class="sd-table">
              <thead>
                <tr>
                  <th>Source Receipt Path</th>
                  <th>Status</th>
                  <th>Signature Scheme</th>
                  <th>Verified Summary</th>
                  <th>SHA-256 Digest</th>
                </tr>
              </thead>
              <tbody id="brf-ledger-body">
                {"".join(ledger_rows)}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      let activePack = {pack_json_safe};
      let activeMarkdown = {md_json_safe};
      let activeRoleId = (activePack.dossiers && activePack.dossiers[0]) ? activePack.dossiers[0].role_id : "cto_vp_eng";
      let liveMode = false;

      const tabsEl = document.getElementById("brf-role-tabs");
      const panelEl = document.getElementById("brf-dossier-panel");
      const statusEl = document.getElementById("brf-action-status");
      const modeBadge = document.getElementById("brf-mode-badge");
      const modeNote = document.getElementById("brf-mode-note");
      const refreshBtn = document.getElementById("brf-refresh-live");
      const ledgerBody = document.getElementById("brf-ledger-body");

      function escHtml(v) {{
        return String(v == null ? "" : v)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function setStatus(msg) {{
        statusEl.textContent = msg;
      }}

      function renderMarkdownFromPack(pack) {{
        const s = pack.summary || {{}};
        const receipts = pack.receipts || {{}};
        const dossiers = pack.dossiers || [];
        const lines = [
          "# Executive Hiring Proof Pack",
          "",
          "- **Repository**: `" + (pack.repository || "") + "`",
          "- **Owner**: `" + (pack.owner || "") + "`",
          "- **Generated (UTC)**: `" + (pack.generated_at || "") + "`",
          "- **Source Receipts Verified**: **" + (s.receipts_verified || 0) + "/" + (s.receipts_total || 0) + "**",
          "- **Pack SHA-256**: `" + (pack.receipt_sha256 || "") + "`",
          "",
          "## Verified Source Receipt Ledger",
          ""
        ];
        Object.keys(receipts).forEach(function(k) {{
          const r = receipts[k] || {{}};
          lines.push("- `" + (r.path || k) + "` — **" + (r.verified ? "VERIFIED" : "FAILED") + "** (`" + String(r.sha256 || "").slice(0, 16) + "`): " + (r.summary || ""));
        }});
        dossiers.forEach(function(d, idx) {{
          lines.push("", "---", "", "## " + (idx + 1) + ". " + d.role_title + " (`" + d.role_id + "` · " + d.reading_time_minutes + "-Minute Dossier)", "", "> **" + d.headline + "**", "", d.executive_summary, "", "### Key Verified Metrics", "");
          (d.key_metrics || []).forEach(function(m) {{
            lines.push("- **" + m.label + "**: " + m.value + " — " + m.detail + " (`" + m.source_path + "` `" + String(m.source_sha256 || "").slice(0, 16) + "`)");
          }});
          lines.push("", "### Proof Highlights", "");
          (d.proof_highlights || []).forEach(function(h) {{
            lines.push("- **" + h.title + "** (`" + h.artifact_path + "`): " + h.impact + " | Verify: `" + h.reproduction_cmd + "`");
          }});
          lines.push("", "### Deep-Dive Interview Questions", "");
          (d.interview_questions || []).forEach(function(q, qi) {{
            lines.push((qi + 1) + ". **" + q.question + "** — " + q.what_to_listen_for + " (`" + q.evidence_pointer + "`)");
          }});
        }});
        return lines.join("\\n") + "\\n";
      }}

      function renderDossier(roleId) {{
        const dossiers = activePack.dossiers || [];
        const d = dossiers.find(function(x) {{ return x.role_id === roleId; }}) || dossiers[0];
        if (!d) return;
        activeRoleId = d.role_id;

        tabsEl.querySelectorAll(".brf-tab").forEach(function(btn) {{
          const on = btn.getAttribute("data-role") === activeRoleId;
          btn.classList.toggle("is-active", on);
          btn.setAttribute("aria-selected", on ? "true" : "false");
        }});

        const metricsHtml = (d.key_metrics || []).map(function(m) {{
          const ok = Boolean(m.verified);
          return '<div class="brf-metric">'
            + '<div class="brf-metric__top"><span class="brf-metric__lbl">' + escHtml(m.label) + '</span>'
            + '<span class="brf-badge ' + (ok ? "brf-badge--pass" : "brf-badge--fail") + '">' + (ok ? "VERIFIED" : "UNVERIFIED") + '</span></div>'
            + '<div class="brf-metric__val">' + escHtml(m.value) + '</div>'
            + '<div class="brf-metric__det">' + escHtml(m.detail) + '</div>'
            + '<div class="brf-metric__src"><code>' + escHtml(m.source_path) + '</code> · <code>' + escHtml(String(m.source_sha256 || "").slice(0, 16)) + '</code></div>'
            + '</div>';
        }}).join("");

        const highlightsHtml = (d.proof_highlights || []).map(function(h) {{
          return '<div class="brf-item">'
            + '<div class="brf-item__title">' + escHtml(h.title) + '</div>'
            + '<p class="brf-item__desc">' + escHtml(h.impact) + '</p>'
            + '<div class="brf-item__meta"><span>Artifact: <code>' + escHtml(h.artifact_path) + '</code></span>'
            + '<span>Verify: <code>' + escHtml(h.reproduction_cmd) + '</code></span></div>'
            + '</div>';
        }}).join("");

        const questionsHtml = (d.interview_questions || []).map(function(q, idx) {{
          return '<div class="brf-item">'
            + '<div class="brf-item__title">' + (idx + 1) + '. ' + escHtml(q.question) + '</div>'
            + '<p class="brf-item__desc"><strong>What to listen for:</strong> ' + escHtml(q.what_to_listen_for) + '</p>'
            + '<div class="brf-item__meta"><span>Verified evidence: <code>' + escHtml(q.evidence_pointer) + '</code></span></div>'
            + '</div>';
        }}).join("");

        const citesHtml = (d.receipt_citations || []).map(function(c) {{
          const ok = Boolean(c.verified);
          return '<div class="brf-cite">'
            + '<span class="brf-badge ' + (ok ? "brf-badge--pass" : "brf-badge--fail") + '">' + (ok ? "VERIFIED" : "FAILED") + '</span>'
            + '<code>' + escHtml(c.path) + '</code>'
            + '<code class="brf-hash">' + escHtml(String(c.sha256 || "").slice(0, 16)) + '</code>'
            + '</div>';
        }}).join("");

        panelEl.innerHTML =
          '<div class="brf-dossier-head"><div>'
          + '<div class="brf-kicker">' + escHtml(d.reading_time_minutes || 3) + '-Minute Executive Dossier · <code>' + escHtml(d.role_id) + '</code></div>'
          + '<h3 class="brf-dossier-title">' + escHtml(d.role_title) + '</h3>'
          + '</div></div>'
          + '<blockquote class="brf-headline">' + escHtml(d.headline) + '</blockquote>'
          + '<p class="brf-summary">' + escHtml(d.executive_summary) + '</p>'
          + '<h4 class="brf-subhead">Verified Live Metrics</h4>'
          + '<div class="brf-metrics-grid">' + metricsHtml + '</div>'
          + '<h4 class="brf-subhead">Concrete Proof Highlights &amp; Reproduction</h4>'
          + '<div class="brf-list">' + highlightsHtml + '</div>'
          + '<h4 class="brf-subhead">Deep-Dive Interview Questions</h4>'
          + '<div class="brf-list">' + questionsHtml + '</div>'
          + '<h4 class="brf-subhead">Cited Cryptographic Receipts</h4>'
          + '<div class="brf-cites">' + citesHtml + '</div>';
      }}

      function renderLedger() {{
        const receipts = activePack.receipts || {{}};
        const rows = Object.keys(receipts).map(function(k) {{
          const r = receipts[k] || {{}};
          const ok = Boolean(r.verified);
          return "<tr>"
            + "<td><code>" + escHtml(r.path) + "</code></td>"
            + '<td><span class="brf-badge ' + (ok ? "brf-badge--pass" : "brf-badge--fail") + '">' + (ok ? "VERIFIED" : "FAILED") + "</span></td>"
            + "<td><code>" + escHtml(r.signature_scheme) + "</code></td>"
            + "<td>" + escHtml(r.summary) + "</td>"
            + '<td><code class="brf-hash">' + escHtml(r.sha256) + "</code></td>"
            + "</tr>";
        }}).join("");
        ledgerBody.innerHTML = rows;
        const s = activePack.summary || {{}};
        const sha = String(activePack.receipt_sha256 || "");
        document.getElementById("brf-kpi-receipts").textContent = (s.receipts_verified || 0) + "/" + (s.receipts_total || 6);
        document.getElementById("brf-kpi-sha").textContent = sha.slice(0, 12);
        document.getElementById("brf-pack-sha-full").textContent = sha;
        document.getElementById("brf-generated-at").textContent = String(activePack.generated_at || "");
      }}

      function copyText(text, label) {{
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(text).then(function() {{
            setStatus("Copied " + label + " to clipboard.");
          }}).catch(function() {{
            fallbackCopy(text, label);
          }});
        }} else {{
          fallbackCopy(text, label);
        }}
      }}

      function fallbackCopy(text, label) {{
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        try {{
          document.execCommand("copy");
          setStatus("Copied " + label + " to clipboard.");
        }} catch (_e) {{
          setStatus("Copy failed — use Download " + label + " instead.");
        }}
        document.body.removeChild(ta);
      }}

      function downloadFile(filename, content, mimeType) {{
        const blob = new Blob([content], {{ type: mimeType }});
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        setTimeout(function() {{ URL.revokeObjectURL(url); }}, 500);
        setStatus("Downloaded " + filename + ".");
      }}

      tabsEl.addEventListener("click", function(ev) {{
        const btn = ev.target.closest(".brf-tab");
        if (!btn) return;
        renderDossier(btn.getAttribute("data-role"));
      }});

      document.getElementById("brf-copy-md").addEventListener("click", function() {{
        copyText(activeMarkdown, "HIRING_PROOF_PACK.md");
      }});
      document.getElementById("brf-dl-md").addEventListener("click", function() {{
        downloadFile("HIRING_PROOF_PACK.md", activeMarkdown, "text/markdown;charset=utf-8");
      }});
      document.getElementById("brf-copy-json").addEventListener("click", function() {{
        copyText(JSON.stringify(activePack, null, 2) + "\\n", "hiring_proof_pack.json");
      }});
      document.getElementById("brf-dl-json").addEventListener("click", function() {{
        downloadFile("hiring_proof_pack.json", JSON.stringify(activePack, null, 2) + "\\n", "application/json;charset=utf-8");
      }});
      document.getElementById("brf-print").addEventListener("click", function() {{
        window.print();
      }});

      refreshBtn.addEventListener("click", function() {{
        if (!liveMode) return;
        setStatus("Refreshing live Hiring Proof Pack...");
        fetch("/api/briefings/pack")
          .then(function(r) {{ return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); }})
          .then(function(fresh) {{
            activePack = fresh;
            activeMarkdown = renderMarkdownFromPack(fresh);
            renderDossier(activeRoleId);
            renderLedger();
            setStatus("Live Hiring Proof Pack refreshed from /api/briefings/pack.");
          }})
          .catch(function(err) {{
            setStatus("Live refresh failed: " + String(err.message || err));
          }});
      }});

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          modeBadge.textContent = liveMode ? "LIVE PYTHON BACKEND" : "STATIC PROOF PACK";
          modeNote.textContent = liveMode
            ? "Live Python backend active: click Refresh Live Pack to re-verify all 6 receipts via /api/briefings/pack, or export Markdown/JSON directly."
            : "Static GitHub Pages mode: all 5 executive dossiers and 6 verified SHA-256 receipts are embedded for offline reading, printing, and one-click export.";
          if (liveMode) refreshBtn.style.display = "inline-block";
        }})
        .catch(function() {{
          liveMode = false;
          modeBadge.textContent = "STATIC PROOF PACK";
          modeNote.textContent = "Static browser mode: all 5 executive dossiers and 6 verified SHA-256 receipts are embedded for offline reading, printing, and export.";
        }});
    }})();
    </script>
    """
    return page_shell("Hiring Briefings", "briefings", body, extra_style=extra_style)
