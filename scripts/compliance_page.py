#!/usr/bin/env python3
"""HTML generator for site/compliance.html (NIST AI RMF / OWASP LLM / EU AI Act Compliance Pack)."""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_jobs.compliance_export import (  # noqa: E402
    COMPLIANCE_PACK_PATH,
    FRAMEWORKS,
    build_compliance_pack,
)


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def _load_or_build_pack(pack: dict[str, Any] | None) -> dict[str, Any]:
    if pack is not None:
        return pack
    if COMPLIANCE_PACK_PATH.exists():
        return json.loads(COMPLIANCE_PACK_PATH.read_text(encoding="utf-8"))
    return build_compliance_pack(write_path=None)


def build_compliance_html(
    page_shell: Callable[..., str],
    pack: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Compliance Matrix & SHA-256 Receipt Verifier HTML page."""
    data = _load_or_build_pack(pack)
    payload = data.get("payload") or {}
    summary = payload.get("summary") or {}
    att = data.get("attestation") or {}
    controls = payload.get("controls") or []
    receipts = payload.get("receipts") or {}

    controls_passed = int(summary.get("controls_passed", 0))
    controls_total = int(summary.get("controls_total", len(controls)))
    receipts_verified = int(summary.get("receipts_verified", 0))
    receipts_total = int(summary.get("receipts_total", len(receipts)))
    payload_sha = str(att.get("payload_sha256") or "")
    merkle_root = str(att.get("merkle_root") or "")

    components = sorted({str(c.get("defense_component") or "") for c in controls if c.get("defense_component")})
    component_options = "".join(
        f'<option value="{_esc(comp)}">{_esc(comp)}</option>' for comp in components
    )

    fw_buttons = ['<button type="button" class="cmp-pill is-active" data-fw="ALL">All Frameworks</button>']
    for fw in FRAMEWORKS:
        fw_stat = (summary.get("by_framework") or {}).get(fw) or {}
        fw_buttons.append(
            f'<button type="button" class="cmp-pill" data-fw="{_esc(fw)}">'
            f'{_esc(fw)} ({int(fw_stat.get("passed", 0))}/{int(fw_stat.get("total", 0))})'
            f"</button>"
        )

    rows_html = []
    for ctrl in controls:
        st = str(ctrl.get("status") or "FAIL")
        st_cls = "cmp-badge--pass" if st == "PASS" else ("cmp-badge--warn" if st == "WARN" else "cmp-badge--fail")
        ev_pills = " ".join(f'<code class="cmp-ev">{_esc(e)}</code>' for e in (ctrl.get("evidence_ids") or []))
        sha_short = str(ctrl.get("receipt_sha256") or "")[:16]
        rows_html.append(
            f'<tr class="cmp-row" '
            f'data-fw="{_esc(ctrl.get("framework"))}" '
            f'data-comp="{_esc(ctrl.get("defense_component"))}" '
            f'data-search="{_esc(" ".join([str(ctrl.get("control_id")), str(ctrl.get("framework")), str(ctrl.get("clause")), str(ctrl.get("title")), str(ctrl.get("defense_component")), " ".join(ctrl.get("evidence_ids") or []), str(ctrl.get("rationale"))]).lower())}">'
            f'<td><code>{_esc(ctrl.get("control_id"))}</code></td>'
            f'<td><span class="cmp-badge {st_cls}">{_esc(st)}</span></td>'
            f'<td><strong>{_esc(ctrl.get("framework"))}</strong><div class="cmp-sub">{_esc(ctrl.get("clause"))}</div></td>'
            f'<td><strong>{_esc(ctrl.get("title"))}</strong><div class="cmp-sub">{_esc(ctrl.get("rationale"))}</div></td>'
            f'<td><span class="ev-pill">{_esc(ctrl.get("defense_component"))}</span><div class="cmp-sub"><code>{_esc(ctrl.get("source_path"))}</code></div></td>'
            f'<td><div class="cmp-ev-list">{ev_pills}</div><div class="cmp-sub"><code>{_esc(ctrl.get("receipt_path"))}</code> · <code>{_esc(sha_short)}</code></div></td>'
            f"</tr>"
        )

    receipt_rows = []
    for rel_path, meta in receipts.items():
        ok = bool(meta.get("verified"))
        badge_cls = "cmp-badge--pass" if ok else "cmp-badge--fail"
        badge_txt = "VERIFIED" if ok else "FAILED"
        receipt_rows.append(
            f"<tr>"
            f'<td><code>{_esc(rel_path)}</code></td>'
            f'<td><span class="cmp-badge {badge_cls}">{badge_txt}</span></td>'
            f'<td>{_esc(meta.get("summary"))}</td>'
            f'<td><code class="cmp-hash">{_esc(meta.get("sha256"))}</code></td>'
            f"</tr>"
        )

    pack_json_safe = json.dumps(data).replace("</", "<\\/")

    extra_style = """
    .cmp-wrap, .cmp-wrap * { box-sizing:border-box; }
    .cmp-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .cmp-hash { font-size:12px; word-break:break-all; overflow-wrap:anywhere; }
    .cmp-toolbar { display:flex; flex-direction:column; gap:12px; margin-bottom:16px; }
    .cmp-pills { display:flex; flex-wrap:wrap; gap:8px; }
    .cmp-pill { padding:8px 12px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:600 12.5px/1.1 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; cursor:pointer; }
    .cmp-pill:hover { border-color:var(--rust); }
    .cmp-pill.is-active { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .cmp-filters { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,260px) auto; gap:10px; align-items:center; }
    .cmp-input, .cmp-select { width:100%; min-width:0; padding:9px 12px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:400 14px/1.25 var(--font-body); }
    .cmp-count { font:600 12.5px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); white-space:nowrap; }
    .cmp-badge { display:inline-block; padding:3px 8px; border-radius:var(--radius-mark); font:700 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; }
    .cmp-badge--pass { background:rgba(46,125,50,0.16); color:#1b5e20; border:1px solid rgba(46,125,50,0.45); }
    .cmp-badge--warn { background:rgba(180,83,9,0.16); color:#92400e; border:1px solid rgba(180,83,9,0.45); }
    .cmp-badge--fail { background:var(--hold-wash); color:var(--hold); border:1px solid var(--hold); }
    [data-theme="dark"] .cmp-badge--pass { color:#a5d6a7; }
    [data-theme="dark"] .cmp-badge--warn { color:#fcd34d; }
    @media (prefers-color-scheme: dark) {
      :root:not([data-theme="light"]) .cmp-badge--pass { color:#a5d6a7; }
      :root:not([data-theme="light"]) .cmp-badge--warn { color:#fcd34d; }
    }
    .cmp-sub { font-size:12.5px; color:var(--muted); margin-top:4px; line-height:1.4; }
    .cmp-ev-list { display:flex; flex-wrap:wrap; gap:4px; }
    .cmp-ev { background:var(--sand); border:1px solid var(--line); border-radius:4px; padding:1px 5px; font-size:11.5px; }
    .cmp-textarea { width:100%; max-width:100%; min-height:220px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; padding:12px 14px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--sand); color:var(--ink); resize:vertical; }
    .cmp-textarea:focus { outline:2px solid var(--focus); outline-offset:1px; }
    .cmp-actions { display:flex; flex-wrap:wrap; gap:8px; margin-top:12px; align-items:center; }
    .cmp-btn { display:inline-block; padding:10px 14px; border-radius:var(--radius-mark); font:600 12.5px/1.1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--sand); color:var(--ink); cursor:pointer; }
    .cmp-btn:hover { border-color:var(--rust); }
    .cmp-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .cmp-btn--primary:hover { opacity:0.92; }
    .cmp-verdict { margin-top:12px; padding:12px 14px; border-radius:var(--radius-mark); border:1px solid var(--line); background:var(--sand); font-size:14px; line-height:1.5; }
    .cmp-verdict--pass { border-left:4px solid #2e7d32; background:rgba(46,125,50,0.10); }
    .cmp-verdict--fail { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .cmp-kv { display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:10px; margin-top:10px; }
    .cmp-kv__box { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; min-width:0; }
    .cmp-kv__lbl { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); margin-bottom:4px; }
    .cmp-hero-btn { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    @media (max-width:760px) {
      .cmp-filters { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Cryptographic Audit Pack</span>
            <span class="ev-pill" id="cmp-mode-badge">CHECKING RUNTIME</span>
          </div>
          <h1>AI Governance &amp; Compliance Pack</h1>
          <p class="sd-hero__ans">Every control across NIST AI RMF, OWASP LLM Top 10, and the EU AI Act is linked directly to live, SHA-256 verified test receipts on disk — zero unverified claims.</p>
          <div class="sd-btns">
            <a class="sd-btn cmp-hero-btn" href="#compliance-matrix">Explore Control Matrix</a>
            <a class="sd-btn" href="#sha256-verifier">Verify Pack SHA-256</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong id="cmp-kpi-controls">{controls_passed}/{controls_total}</strong><span>Controls Passing</span></div>
          <div class="sd-stat"><strong>{len(FRAMEWORKS)} Frameworks</strong><span>NIST · OWASP · EU AI Act</span></div>
          <div class="sd-stat"><strong id="cmp-kpi-receipts">{receipts_verified}/{receipts_total}</strong><span>Receipts Verified</span></div>
          <div class="sd-stat"><strong id="cmp-kpi-sha">{_esc(payload_sha[:12])}</strong><span>Payload SHA-256 Prefix</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap cmp-wrap">
      <section class="sd-sec" id="compliance-matrix">
        <h2>Filterable Regulatory &amp; Security Control Matrix</h2>
        <p class="sd-lead" id="cmp-mode-note">Detecting runtime mode...</p>
        <div class="sd-card">
          <div class="cmp-toolbar">
            <div class="cmp-pills" id="cmp-fw-pills" role="group" aria-label="Filter by framework">
              {"".join(fw_buttons)}
            </div>
            <div class="cmp-filters">
              <input type="search" id="cmp-search" class="cmp-input" placeholder="Search clause, control ID, evidence ID (e.g. GD-03, LLM06, Article 12)..." aria-label="Search compliance controls">
              <select id="cmp-comp-filter" class="cmp-select" aria-label="Filter by defense component">
                <option value="ALL">All Defense Components</option>
                {component_options}
              </select>
              <span class="cmp-count" id="cmp-match-count">Showing {controls_total} of {controls_total}</span>
            </div>
          </div>
          <div class="sd-table-wrap">
            <table class="sd-table" id="cmp-matrix-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Status</th>
                  <th>Framework &amp; Clause</th>
                  <th>Control &amp; Rationale</th>
                  <th>Defense Component</th>
                  <th>Linked Evidence &amp; Receipt</th>
                </tr>
              </thead>
              <tbody id="cmp-matrix-body">
                {"".join(rows_html)}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="sd-sec" id="receipt-ledger">
        <h2>Live Verified Receipt Ledger</h2>
        <p class="sd-lead">Each compliance control binds to one or more cryptographically verified receipts produced by the Chaos GameDay, Live Empirical Bench, War-Room Drills, Proof Passport, and 50-Package Benchmark suites.</p>
        <div class="sd-card">
          <div class="sd-table-wrap">
            <table class="sd-table">
              <thead>
                <tr>
                  <th>Receipt Artifact</th>
                  <th>Integrity</th>
                  <th>Measured Outcome</th>
                  <th>Attested SHA-256</th>
                </tr>
              </thead>
              <tbody id="cmp-receipts-body">
                {"".join(receipt_rows)}
              </tbody>
            </table>
          </div>
          <div class="cmp-kv">
            <div class="cmp-kv__box">
              <div class="cmp-kv__lbl">Pack Payload SHA-256</div>
              <code class="cmp-hash" id="cmp-att-payload">{_esc(payload_sha)}</code>
            </div>
            <div class="cmp-kv__box">
              <div class="cmp-kv__lbl">Control Merkle Root ({int(att.get("leaf_count", controls_total))} leaves)</div>
              <code class="cmp-hash" id="cmp-att-merkle">{_esc(merkle_root)}</code>
            </div>
          </div>
        </div>
      </section>

      <section class="sd-sec" id="sha256-verifier">
        <h2>Interactive In-Browser SHA-256 &amp; Merkle Verifier</h2>
        <p class="sd-lead">Recompute the canonical sorted-key JSON SHA-256 digest and control Merkle root directly in your browser. Click <strong>Tamper Test</strong> to mutate a control and confirm cryptographic mismatch detection.</p>
        <div class="sd-card">
          <label for="cmp-verifier-input" class="cmp-kv__lbl">COMPLIANCE_PACK.json Payload</label>
          <textarea id="cmp-verifier-input" class="cmp-textarea" spellcheck="false" aria-label="Compliance Pack JSON"></textarea>
          <div class="cmp-actions">
            <button type="button" id="cmp-btn-verify" class="cmp-btn cmp-btn--primary">Verify Pack SHA-256</button>
            <button type="button" id="cmp-btn-tamper" class="cmp-btn">Tamper Test</button>
            <button type="button" id="cmp-btn-reset" class="cmp-btn">Reset Valid Pack</button>
            <button type="button" id="cmp-btn-live" class="cmp-btn" style="display:none;">Refresh Live Pack</button>
          </div>
          <div id="cmp-verifier-result" class="cmp-verdict" aria-live="polite">Ready to verify embedded COMPLIANCE_PACK.json.</div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Unified CLI Verification</h2>
        <div class="sd-card">
          <p>Regenerate and independently verify the compliance pack locally with the zero-dependency <code>ai-portfolio</code> CLI:</p>
          <pre class="sd-code">env PYTHONPATH=src python3 -m ai_jobs.cli doctor
env PYTHONPATH=src python3 -m ai_jobs.cli export-audit
env PYTHONPATH=src python3 -m ai_jobs.cli export-audit --verify reports/COMPLIANCE_PACK.json</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      let activePack = {pack_json_safe};
      let selectedFw = "ALL";
      let liveMode = false;

      const modeBadge = document.getElementById("cmp-mode-badge");
      const modeNote = document.getElementById("cmp-mode-note");
      const btnLive = document.getElementById("cmp-btn-live");
      const searchInput = document.getElementById("cmp-search");
      const compSelect = document.getElementById("cmp-comp-filter");
      const matchCount = document.getElementById("cmp-match-count");
      const verifierInput = document.getElementById("cmp-verifier-input");
      const verifierResult = document.getElementById("cmp-verifier-result");

      verifierInput.value = JSON.stringify(activePack, null, 2);

      // Pure-JS SHA-256 fallback (for non-secure HTTP contexts where crypto.subtle may be absent)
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
          }} catch (_e) {{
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

      function canonicalJson(val, keyHint) {{
        if (val === null) return "null";
        if (typeof val === "boolean") return val ? "true" : "false";
        if (typeof val === "number") {{
          if (keyHint === "pass_rate" && Number.isInteger(val)) return val.toFixed(1);
          return String(val);
        }}
        if (typeof val === "string") return escapeAsciiJsonString(val);
        if (Array.isArray(val)) {{
          return "[" + val.map(function(item) {{ return canonicalJson(item, ""); }}).join(",") + "]";
        }}
        if (typeof val === "object") {{
          const keys = Object.keys(val).sort();
          return "{{" + keys.map(function(k) {{
            return escapeAsciiJsonString(k) + ":" + canonicalJson(val[k], k);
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

      async function verifyTextareaPack() {{
        let parsed;
        try {{
          parsed = JSON.parse(verifierInput.value);
        }} catch (err) {{
          verifierResult.className = "cmp-verdict cmp-verdict--fail";
          verifierResult.innerHTML = "<strong>FAIL — Invalid JSON:</strong> " + escHtml(err.message || err);
          return;
        }}
        const payload = parsed && parsed.payload;
        const att = parsed && parsed.attestation;
        if (!payload || !att) {{
          verifierResult.className = "cmp-verdict cmp-verdict--fail";
          verifierResult.innerHTML = "<strong>FAIL:</strong> Missing required <code>payload</code> or <code>attestation</code> object.";
          return;
        }}
        const computedPayloadSha = await sha256Hex(canonicalJson(payload, ""));
        const controls = Array.isArray(payload.controls) ? payload.controls : [];
        const leaves = [];
        for (let i = 0; i < controls.length; i++) {{
          leaves.push(await sha256Hex(canonicalJson(controls[i], "")));
        }}
        const computedMerkle = await computeMerkleRoot(leaves);
        const shaMatch = computedPayloadSha === att.payload_sha256;
        const merkleMatch = computedMerkle === att.merkle_root;
        const countMatch = leaves.length === att.leaf_count;
        const ok = shaMatch && merkleMatch && countMatch;

        verifierResult.className = "cmp-verdict " + (ok ? "cmp-verdict--pass" : "cmp-verdict--fail");
        verifierResult.innerHTML =
          "<strong>" + (ok ? "PASS — Cryptographic Attestation Verified" : "FAIL — Tampering or Hash Mismatch Detected") + "</strong>" +
          "<div class=\\"cmp-kv\\">" +
            "<div class=\\"cmp-kv__box\\"><div class=\\"cmp-kv__lbl\\">Computed Payload SHA-256</div><code class=\\"cmp-hash\\">" + computedPayloadSha + "</code></div>" +
            "<div class=\\"cmp-kv__box\\"><div class=\\"cmp-kv__lbl\\">Attested Payload SHA-256 (" + (shaMatch ? "MATCH" : "MISMATCH") + ")</div><code class=\\"cmp-hash\\">" + escHtml(att.payload_sha256 || "") + "</code></div>" +
            "<div class=\\"cmp-kv__box\\"><div class=\\"cmp-kv__lbl\\">Computed Merkle Root</div><code class=\\"cmp-hash\\">" + computedMerkle + "</code></div>" +
            "<div class=\\"cmp-kv__box\\"><div class=\\"cmp-kv__lbl\\">Attested Merkle Root (" + (merkleMatch ? "MATCH" : "MISMATCH") + ")</div><code class=\\"cmp-hash\\">" + escHtml(att.merkle_root || "") + "</code></div>" +
          "</div>";
      }}

      function applyFilters() {{
        const q = (searchInput.value || "").trim().toLowerCase();
        const comp = compSelect.value || "ALL";
        const rows = document.querySelectorAll("#cmp-matrix-body .cmp-row");
        let shown = 0;
        rows.forEach(function(row) {{
          const fwOk = selectedFw === "ALL" || row.getAttribute("data-fw") === selectedFw;
          const compOk = comp === "ALL" || row.getAttribute("data-comp") === comp;
          const qOk = !q || (row.getAttribute("data-search") || "").indexOf(q) !== -1;
          const vis = fwOk && compOk && qOk;
          row.style.display = vis ? "" : "none";
          if (vis) shown++;
        }});
        matchCount.textContent = "Showing " + shown + " of " + rows.length;
      }}

      document.getElementById("cmp-fw-pills").addEventListener("click", function(ev) {{
        const btn = ev.target.closest("button[data-fw]");
        if (!btn) return;
        selectedFw = btn.getAttribute("data-fw") || "ALL";
        document.querySelectorAll("#cmp-fw-pills .cmp-pill").forEach(function(b) {{
          b.classList.toggle("is-active", b === btn);
        }});
        applyFilters();
      }});

      searchInput.addEventListener("input", applyFilters);
      compSelect.addEventListener("change", applyFilters);

      document.getElementById("cmp-btn-verify").addEventListener("click", verifyTextareaPack);
      document.getElementById("cmp-btn-tamper").addEventListener("click", function() {{
        const tampered = JSON.parse(JSON.stringify(activePack));
        if (tampered.payload && Array.isArray(tampered.payload.controls) && tampered.payload.controls.length) {{
          tampered.payload.controls[0].status = "FAIL";
          tampered.payload.controls[0].title = "[TAMPERED] " + tampered.payload.controls[0].title;
        }}
        verifierInput.value = JSON.stringify(tampered, null, 2);
        verifyTextareaPack();
      }});
      document.getElementById("cmp-btn-reset").addEventListener("click", function() {{
        verifierInput.value = JSON.stringify(activePack, null, 2);
        verifyTextareaPack();
      }});

      btnLive.addEventListener("click", function() {{
        if (!liveMode) return;
        fetch("/api/compliance/pack")
          .then(function(r) {{ return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); }})
          .then(function(fresh) {{
            activePack = fresh;
            verifierInput.value = JSON.stringify(activePack, null, 2);
            verifyTextareaPack();
          }})
          .catch(function(err) {{
            verifierResult.className = "cmp-verdict cmp-verdict--fail";
            verifierResult.textContent = "Failed to refresh live pack: " + String(err.message || err);
          }});
      }});

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          modeBadge.textContent = liveMode ? "LIVE PYTHON BACKEND" : "STATIC VERIFIER";
          modeNote.textContent = liveMode
            ? "Live Python backend active: click Refresh Live Pack below to re-ingest receipts from /api/compliance/pack, or verify SHA-256 locally in-browser."
            : "Static GitHub Pages mode: embedded COMPLIANCE_PACK.json is verified directly in-browser via SHA-256 with zero network dependencies.";
          if (liveMode) btnLive.style.display = "inline-block";
        }})
        .catch(function() {{
          liveMode = false;
          modeBadge.textContent = "STATIC VERIFIER";
          modeNote.textContent = "Static browser mode: embedded COMPLIANCE_PACK.json is verified directly in-browser via SHA-256.";
        }});

      verifyTextareaPack();
    }})();
    </script>
    """
    return page_shell("Compliance Pack", "compliance", body, extra_style=extra_style)
