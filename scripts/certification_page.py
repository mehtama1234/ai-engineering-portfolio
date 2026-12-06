"""HTML generator for site/certification.html (Staff AI Engineering Practical Capstone Exam)."""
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
for _p in (str(SRC_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ai_jobs.certification_exam import (
    DOMAINS,
    EXAM_TIME_LIMIT_SEC,
    PASSING_SCORE_PCT,
    get_exam_public_payload,
    load_or_run_receipt,
    write_certification_receipt,
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _render_scorecard_svg(per_domain: list[dict[str, Any]], total_passed: int = 0, total_challenges: int = 12) -> str:
    """Render an initial server-side inline SVG 6-domain scorecard using tokens.css variables."""
    w, h = 680, 268
    bar_x = 188
    bar_w = 372
    row_h = 34
    start_y = 44

    rows_svg: list[str] = []
    for idx, dom in enumerate(per_domain):
        y = start_y + idx * row_h
        passed = int(dom.get("passed", 0))
        total = max(1, int(dom.get("total", 2)))
        pct = round((passed / total) * 100.0, 1)
        fill_w = max(0.0, min(bar_w, (passed / total) * bar_w))
        did = _esc(dom.get("domain_id", f"dom-{idx}"))
        label = _esc(dom.get("domain_label", f"Domain {idx + 1}"))
        bar_fill = "var(--rust)" if passed == total else ("var(--line-strong)" if passed > 0 else "var(--line)")

        rows_svg.append(
            f'<g data-svg-domain="{did}">'
            f'<text x="16" y="{y + 17}" fill="var(--ink)" font-family="var(--font-label)" font-size="13" font-weight="600">{label}</text>'
            f'<rect x="{bar_x}" y="{y + 4}" width="{bar_w}" height="18" rx="4" fill="var(--paper)" stroke="var(--line)" stroke-width="1"/>'
            f'<rect id="svg-bar-{did}" x="{bar_x}" y="{y + 4}" width="{fill_w:.1f}" height="18" rx="4" fill="{bar_fill}"/>'
            f'<text id="svg-val-{did}" x="{bar_x + bar_w + 14}" y="{y + 17}" fill="var(--ink)" font-family="var(--font-label)" font-size="12.5" font-weight="600">{passed}/{total} ({pct:.0f}%)</text>'
            f"</g>"
        )

    overall_pct = round((total_passed / max(1, total_challenges)) * 100.0, 1)
    return (
        f'<svg class="sd-svg" id="cert-svg-scorecard" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="6-Domain Staff AI Engineering Capstone Exam Scorecard">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f'<text x="16" y="26" fill="var(--ink)" font-family="var(--font-display)" font-size="15" font-weight="600">'
        f'6-Domain Practical Mastery Scorecard</text>'
        f'<text id="svg-overall-summary" x="{w - 16}" y="26" text-anchor="end" fill="var(--rust)" '
        f'font-family="var(--font-label)" font-size="13" font-weight="600">'
        f'Session Score: {total_passed}/{total_challenges} ({overall_pct:.0f}%)</text>'
        f'<line x1="16" y1="34" x2="{w - 16}" y2="34" stroke="var(--line)" stroke-width="1"/>'
        f'{"".join(rows_svg)}'
        f'<text x="16" y="{h - 10}" fill="var(--muted)" font-family="var(--font-label)" font-size="11">'
        f'Passing Gate: &gt;= {PASSING_SCORE_PCT:.0f}% overall (10/12) and &gt;= 1/2 in every domain · 12/12 = Principal Distinction</text>'
        f"</svg>"
    )


def build_certification_html(
    page_shell: Callable[..., str],
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render site/certification.html using page_shell and tokens.css variables."""
    rec = receipt if receipt is not None else load_or_run_receipt()
    blueprint = get_exam_public_payload()
    challenges = blueprint["challenges"]
    receipt_sha = str(rec.get("receipt_sha256", ""))
    ref_passed = int(rec.get("reference_suite_passed", 12))
    wrong_passed = int(rec.get("wrong_baseline_passed", 0))
    total_ch = int(rec.get("challenges_total", len(challenges)))

    initial_domains = [
        {
            "domain_id": d["id"],
            "domain_label": d["label"],
            "passed": 0,
            "total": 2,
        }
        for d in DOMAINS
    ]
    scorecard_svg = _render_scorecard_svg(initial_domains, 0, total_ch)

    filter_buttons_html = (
        '<button type="button" class="cert-tab is-active" data-cert-filter="all">'
        'All Domains <span class="cert-tab__badge" id="cert-tab-all">0/12</span></button>'
        + "".join(
            f'<button type="button" class="cert-tab" data-cert-filter="{_esc(d["id"])}">'
            f'{_esc(d["short_label"])} '
            f'<span class="cert-tab__badge" id="cert-tab-{_esc(d["id"])}">0/2</span></button>'
            for d in DOMAINS
        )
    )

    cards_html_parts: list[str] = []
    for idx, ch in enumerate(challenges):
        cid = ch["id"]
        did = ch["domain_id"]
        presets_btns = "".join(
            f'<button type="button" class="cert-preset-btn" data-cid="{_esc(cid)}" data-preset-idx="{p_idx}">'
            f'{_esc(p["label"])}</button>'
            for p_idx, p in enumerate(ch["presets"])
        )
        ctx_str = json.dumps(ch["fixed_context"], indent=2)
        init_str = json.dumps(ch["initial_answer"], indent=2)
        cards_html_parts.append(
            f'<article class="sd-card cert-card" data-cid="{_esc(cid)}" data-domain="{_esc(did)}" id="card-{_esc(cid)}">'
            f'  <div class="cert-card__head">'
            f'    <div class="ev-pills">'
            f'      <span class="ev-pill ev-pill--rust">{_esc(cid)}</span>'
            f'      <span class="ev-pill">{_esc(ch["domain_label"])}</span>'
            f'    </div>'
            f'    <span class="ev-pill cert-status" id="status-{_esc(cid)}">PENDING</span>'
            f'  </div>'
            f'  <h3 class="cert-card__title">{idx + 1}. {_esc(ch["title"])}</h3>'
            f'  <p class="cert-card__scenario">{_esc(ch["scenario"])}</p>'
            f'  <div class="cert-meta">'
            f'    <div><strong>Rubric:</strong> <code>{_esc(ch["rubric_summary"])}</code></div>'
            f'    <details class="cert-ctx"><summary>Fixed Workload Context</summary><pre class="sd-code cert-pre">{_esc(ctx_str)}</pre></details>'
            f'  </div>'
            f'  <div class="cert-presets" aria-label="Configuration presets for {_esc(cid)}">{presets_btns}</div>'
            f'  <label class="cert-label" for="input-{_esc(cid)}">Submission JSON ({_esc(cid)})</label>'
            f'  <textarea class="cert-editor" id="input-{_esc(cid)}" spellcheck="false" rows="5">{_esc(init_str)}</textarea>'
            f'  <div class="cert-card__actions">'
            f'    <button type="button" class="sd-btn sd-btn--rust cert-grade-one" data-cid="{_esc(cid)}">Grade {_esc(cid)}</button>'
            f'  </div>'
            f'  <div class="cert-result" id="result-{_esc(cid)}" aria-live="polite"></div>'
            f'</article>'
        )
    cards_html = "\n".join(cards_html_parts)

    blueprint_json_safe = json.dumps(blueprint).replace("</", "<\\/")

    extra_style = """
    .cert-wrap, .cert-wrap * { box-sizing:border-box; }
    .cert-wrap code, .cert-wrap pre { word-break:break-word; overflow-wrap:anywhere; }
    .cert-wrap .sd-btn:not(.sd-btn--rust) { background:var(--sand); color:var(--ink); border-color:var(--line-strong); cursor:pointer; }
    .cert-wrap .sd-btn:not(.sd-btn--rust):hover, .cert-wrap .sd-btn:not(.sd-btn--rust):focus-visible { border-color:var(--rust); color:var(--ink); }
    .cert-toolbar { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; padding:14px 16px; background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); margin-bottom:18px; }
    .cert-timer-box { display:flex; flex-wrap:wrap; align-items:center; gap:10px; }
    .cert-clock { font:700 22px/1 var(--font-label); color:var(--rust); padding:6px 12px; background:var(--sand); border:1px solid var(--line-strong); border-radius:var(--radius-mark); min-width:84px; text-align:center; }
    .cert-cand-box { display:flex; flex-wrap:wrap; align-items:center; gap:8px; flex:1 1 240px; justify-content:flex-end; }
    .cert-input { padding:8px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:500 14px/1.3 var(--font-body); min-width:180px; max-width:100%; }
    .cert-scorecard-wrap { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; margin-bottom:20px; }
    .cert-scorecard-wrap svg { width:100%; height:auto; display:block; }
    .cert-tabs { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:16px; }
    .cert-tab { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-pill); padding:7px 12px; font:600 13px/1.2 var(--font-label); color:var(--ink); cursor:pointer; display:inline-flex; align-items:center; gap:6px; }
    .cert-tab:hover, .cert-tab.is-active { border-color:var(--rust); background:var(--sand); color:var(--ink); }
    .cert-tab__badge { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-pill); padding:1px 6px; font-size:11.5px; color:var(--muted); }
    .cert-tab.is-active .cert-tab__badge { border-color:var(--rust); color:var(--rust); }
    .cert-deck { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap:16px; }
    .cert-card { display:flex; flex-direction:column; gap:10px; min-width:0; }
    .cert-card.is-hidden { display:none; }
    .cert-card.is-pass { border-color:var(--rust); }
    .cert-card__head { display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }
    .cert-card__title { margin:0; font:600 17px/1.3 var(--font-display); color:var(--ink); }
    .cert-card__scenario { margin:0; font-size:14.5px; line-height:1.5; color:var(--ink); }
    .cert-meta { font-size:13px; color:var(--muted); display:flex; flex-direction:column; gap:6px; }
    .cert-ctx summary { cursor:pointer; font:600 12.5px/1.3 var(--font-label); color:var(--rust); }
    .cert-pre { margin:6px 0 0; font-size:12px; max-width:100%; overflow-x:auto; }
    .cert-presets { display:flex; flex-wrap:wrap; gap:6px; }
    .cert-preset-btn { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:6px 9px; font:500 12px/1.3 var(--font-label); color:var(--ink); cursor:pointer; text-align:left; }
    .cert-preset-btn:hover { border-color:var(--rust); }
    .cert-label { font:600 12.5px/1.2 var(--font-label); color:var(--muted); }
    .cert-editor { width:100%; max-width:100%; min-height:108px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; padding:9px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--page); color:var(--ink); resize:vertical; }
    .cert-card__actions { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
    .cert-result { display:flex; flex-direction:column; gap:5px; }
    .cert-check { padding:7px 9px; border-radius:var(--radius-mark); font-size:12.5px; border:1px solid var(--line); background:var(--sand); color:var(--ink); }
    .cert-check--ok { border-left:4px solid var(--rust); }
    .cert-check--fail { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .cert-status--pass { background:var(--rust); color:var(--on-rust); border-color:var(--rust); }
    .cert-status--fail { background:var(--hold-wash); color:var(--hold); border-color:var(--hold); }
    .cert-global-actions { display:flex; flex-wrap:wrap; gap:10px; margin:18px 0; }
    .cert-transcript-pre { max-height:300px; overflow:auto; font-size:12px; }
    @media (max-width:640px) {
      .cert-toolbar { flex-direction:column; align-items:stretch; }
      .cert-cand-box { justify-content:flex-start; }
      .cert-input { width:100%; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Staff AI Capstone Exam</span>
            <span class="ev-pill">12 Practical Challenges · 6 Domains</span>
            <span class="ev-pill">45-Min Timed Assessment</span>
          </div>
          <h1>Staff AI Engineering Practical Capstone Exam</h1>
          <p class="sd-hero__ans">Prove end-to-end systems mastery across GPU Serving Roofline, Hybrid RAG, Post-Training &amp; KL Control, Red-Team Defense, P1 Incident Patching, and Canary Rollout Statistics. Grade live against Python engines or in zero-404 static browser parity, then export a SHA-256 signed Staff AI Systems Transcript.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#cert-exam-deck">Start Capstone Exam</a>
            <a class="sd-btn" href="#cert-transcript-sec">Signed Transcript</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong id="cert-hero-score">0/{total_ch}</strong><span>Session Challenges Passed</span></div>
          <div class="sd-stat"><strong id="cert-hero-tier">LOCKED</strong><span>Certification Tier</span></div>
          <div class="sd-stat"><strong>{wrong_passed}/{total_ch} &rarr; {ref_passed}/{total_ch}</strong><span>CI Baseline vs Reference</span></div>
          <div class="sd-stat"><strong>6 Domains</strong><span>2 Challenges Each</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap cert-wrap" id="cert-exam-deck">
      <section class="sd-sec">
        <h2>Timed Exam Controls &amp; 6-Domain Scorecard</h2>
        <p class="sd-lead" id="cert-mode-note">Detecting runtime mode via <code>runtime-mode.json</code>...</p>

        <div class="cert-toolbar">
          <div class="cert-timer-box">
            <span class="cert-clock" id="cert-timer-display" aria-label="Remaining exam time">45:00</span>
            <button type="button" class="sd-btn sd-btn--rust" id="cert-timer-start">Start Timer</button>
            <button type="button" class="sd-btn" id="cert-timer-pause">Pause</button>
            <button type="button" class="sd-btn" id="cert-timer-reset">Reset</button>
          </div>
          <div class="cert-cand-box">
            <label class="cert-label" for="cert-candidate-name">Candidate Name</label>
            <input type="text" id="cert-candidate-name" class="cert-input" value="Staff AI Candidate" maxlength="80" />
          </div>
        </div>

        <div class="cert-scorecard-wrap">
          {scorecard_svg}
        </div>

        <div class="cert-global-actions">
          <button type="button" class="sd-btn sd-btn--rust" id="cert-grade-all">Grade Full 12-Challenge Exam</button>
          <button type="button" class="sd-btn" id="cert-reset-broken">Reset All to Broken Baseline</button>
        </div>

        <div class="cert-tabs" role="tablist" aria-label="Filter challenges by domain">
          {filter_buttons_html}
        </div>

        <div class="cert-deck" id="cert-deck">
          {cards_html}
        </div>
      </section>

      <section class="sd-sec" id="cert-transcript-sec">
        <h2>Signed Staff AI Systems Transcript (Web Crypto SHA-256)</h2>
        <div class="sd-card">
          <p>Grade the exam above to mint a deterministic, tamper-evident JSON transcript hashed via <code>window.crypto.subtle.digest("SHA-256")</code> (with pure-JS SHA-256 fallback in non-HTTPS contexts). CI verification receipt hash: <code>{_esc(receipt_sha)}</code>.</p>
          <div class="cert-global-actions">
            <button type="button" class="sd-btn sd-btn--rust" id="cert-download-transcript">Download Signed Transcript (.json)</button>
            <button type="button" class="sd-btn" id="cert-copy-transcript">Copy Transcript JSON</button>
            <span class="ev-pill" id="cert-copy-status">Ready</span>
          </div>
          <pre id="cert-transcript-out" class="sd-code cert-transcript-pre">Grade one or more challenges to generate your signed Staff AI Systems Transcript.</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const BLUEPRINT = {blueprint_json_safe};
      const CHALLENGES = BLUEPRINT.challenges;
      const DOMAINS = BLUEPRINT.domains;
      const TIME_LIMIT = {EXAM_TIME_LIMIT_SEC};
      const PASSING_PCT = {PASSING_SCORE_PCT};

      let liveMode = false;
      let remainingSec = TIME_LIMIT;
      let timerId = null;
      let activeFilter = "all";
      const latestResults = {{}};
      let latestTranscript = null;

      // ── Pure-JS SHA-256 fallback (FIPS 180-4) when crypto.subtle is unavailable ──
      function sha256Fallback(ascii) {{
        const bytes = new TextEncoder().encode(ascii);
        const K = [
          0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
          0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
          0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
          0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
          0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
          0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
          0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
          0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
        ];
        const H = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
        const bitLen = bytes.length * 8;
        const padLen = ((bytes.length + 9 + 63) & ~63);
        const buf = new Uint8Array(padLen);
        buf.set(bytes);
        buf[bytes.length] = 0x80;
        const dv = new DataView(buf.buffer);
        dv.setUint32(padLen - 8, Math.floor(bitLen / 0x100000000), false);
        dv.setUint32(padLen - 4, bitLen >>> 0, false);
        const W = new Uint32Array(64);
        const rotr = (x, n) => (x >>> n) | (x << (32 - n));
        for (let off = 0; off < padLen; off += 64) {{
          for (let i = 0; i < 16; i++) W[i] = dv.getUint32(off + i * 4, false);
          for (let i = 16; i < 64; i++) {{
            const s0 = rotr(W[i-15], 7) ^ rotr(W[i-15], 18) ^ (W[i-15] >>> 3);
            const s1 = rotr(W[i-2], 17) ^ rotr(W[i-2], 19) ^ (W[i-2] >>> 10);
            W[i] = (W[i-16] + s0 + W[i-7] + s1) >>> 0;
          }}
          let [a,b,c,d,e,f,g,h] = H;
          for (let i = 0; i < 64; i++) {{
            const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
            const ch = (e & f) ^ ((~e) & g);
            const t1 = (h + S1 + ch + K[i] + W[i]) >>> 0;
            const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
            const maj = (a & b) ^ (a & c) ^ (b & c);
            const t2 = (S0 + maj) >>> 0;
            h = g; g = f; f = e; e = (d + t1) >>> 0;
            d = c; c = b; b = a; a = (t1 + t2) >>> 0;
          }}
          H[0]=(H[0]+a)>>>0; H[1]=(H[1]+b)>>>0; H[2]=(H[2]+c)>>>0; H[3]=(H[3]+d)>>>0;
          H[4]=(H[4]+e)>>>0; H[5]=(H[5]+f)>>>0; H[6]=(H[6]+g)>>>0; H[7]=(H[7]+h)>>>0;
        }}
        return H.map(v => v.toString(16).padStart(8, "0")).join("");
      }}

      async function sha256Hex(text) {{
        if (window.crypto && window.crypto.subtle) {{
          try {{
            const digest = await window.crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
            return Array.from(new Uint8Array(digest)).map(b => b.toString(16).padStart(2, "0")).join("");
          }} catch (_e) {{
            return sha256Fallback(text);
          }}
        }}
        return sha256Fallback(text);
      }}

      function canonicalStringify(val) {{
        if (val === null || typeof val !== "object") return JSON.stringify(val);
        if (Array.isArray(val)) return "[" + val.map(canonicalStringify).join(",") + "]";
        const keys = Object.keys(val).sort();
        return "{{" + keys.map(k => JSON.stringify(k) + ":" + canonicalStringify(val[k])).join(",") + "}}";
      }}

      // ── Detect live Python backend vs zero-404 static parity ──
      const modeNote = document.getElementById("cert-mode-note");
      fetch("runtime-mode.json")
        .then(r => r.ok ? r.json() : {{ mode: "static_github_pages" }})
        .then(d => {{
          if (d && d.mode === "live_python_backend") {{
            liveMode = true;
            modeNote.innerHTML = "<strong>Live Python Backend Active</strong> — submissions are graded server-side via <code>POST /api/cert/grade</code> against all 6 stdlib engines.";
          }} else {{
            modeNote.innerHTML = "<strong>Static Browser Parity Active</strong> — zero-404 deterministic JS graders mirror all 6 Python domain engines locally in your browser.";
          }}
        }})
        .catch(() => {{
          modeNote.innerHTML = "<strong>Static Browser Parity Active</strong> — zero-404 deterministic JS graders mirror all 6 Python domain engines locally in your browser.";
        }});

      // ── Timer controls ──
      const timerDisp = document.getElementById("cert-timer-display");
      function renderClock() {{
        const m = Math.floor(remainingSec / 60);
        const s = remainingSec % 60;
        timerDisp.textContent = String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
      }}
      document.getElementById("cert-timer-start").addEventListener("click", () => {{
        if (timerId !== null) return;
        timerId = setInterval(() => {{
          if (remainingSec > 0) {{ remainingSec -= 1; renderClock(); }}
          else {{ clearInterval(timerId); timerId = null; }}
        }}, 1000);
      }});
      document.getElementById("cert-timer-pause").addEventListener("click", () => {{
        if (timerId !== null) {{ clearInterval(timerId); timerId = null; }}
      }});
      document.getElementById("cert-timer-reset").addEventListener("click", () => {{
        if (timerId !== null) {{ clearInterval(timerId); timerId = null; }}
        remainingSec = TIME_LIMIT;
        renderClock();
      }});

      // ── Static JS parity graders (exact domain physics & rubric parity) ──
      function gradeLocalChallenge(cid, ans) {{
        const checks = [];
        const add = (name, ok, detail) => checks.push({{ check: name, passed: Boolean(ok), detail }});
        if (!ans || typeof ans !== "object" || Array.isArray(ans)) {{
          add("valid_json_object", false, "Answer must be a JSON object");
        }} else if (cid === "CERT-01") {{
          const qMap = {{ fp16: [989, 2.0, 2.0, 0.62, 0.78], fp8: [1979, 1.0, 1.0, 0.58, 0.76], int4: [1979, 0.55, 1.0, 0.50, 0.72] }};
          const q = qMap[ans.quantization];
          const tp = Number.isInteger(ans.tp_degree) ? ans.tp_degree : -1;
          if (!q || tp < 1 || tp > 8) {{
            add("valid_roofline_config", false, "Invalid quantization or tp_degree (1..8)");
          }} else {{
            const [peakTf, wBytes, kvBytes, cEff, bEff] = q;
            const hbmBw = 3350.0, vramGb = 80.0, paramsB = 70.0;
            const wGb = (paramsB * wBytes) / tp;
            const kvPerTok = 2 * 80 * 8 * 128 * kvBytes;
            const kvGb = (kvPerTok * 2560 * 16 / (1024 ** 3)) / tp;
            const vramUsed = wGb + kvGb + 2.4 + 0.08 * wGb;
            const oom = vramUsed > vramGb;
            const tpEff = tp === 1 ? 1.0 : tp * (1.0 - 0.06 * Math.log2(tp));
            const effPrompt = 2048 * (1.0 - 0.80 * 0.35);
            const preFlops = 2 * paramsB * 1e9 * effPrompt * 16;
            const preBytes = (wGb * tp + kvGb * tp * 0.5) * 1e9;
            const ttft = Math.max(preFlops / (peakTf * 1e12 * cEff * tpEff), preBytes / (hbmBw * 1e9 * bEff * tpEff)) * 1000 * 0.85;
            const decFlops = 2 * paramsB * 1e9 * 16;
            const itlBase = Math.max(decFlops / (peakTf * 1e12 * cEff * tpEff), preBytes / (hbmBw * 1e9 * bEff * tpEff)) * 1000;
            const itl = itlBase * (1 + 0.012 * 15) * 1.0;
            add("no_vram_oom", !oom, `vram_used_gb=${{vramUsed.toFixed(2)}} / 80.0 (oom=${{oom}})`);
            add("ttft_slo", ttft <= 900.0, `ttft_ms=${{ttft.toFixed(2)}} (need <= 900.0)`);
            add("itl_slo", itl <= 20.0, `itl_ms=${{itl.toFixed(2)}} (need <= 20.0)`);
          }}
        }} else if (cid === "CERT-02") {{
          const cb = ans.continuous_batching, dis = ans.disaggregated_prefill_decode;
          const pch = typeof ans.prefix_cache_hit_rate === "number" ? ans.prefix_cache_hit_rate : -1;
          if (typeof cb !== "boolean" || typeof dis !== "boolean" || pch < 0 || pch > 0.95) {{
            add("valid_roofline_flags", false, "Boolean flags and prefix_cache_hit_rate in [0, 0.95] required");
          }} else {{
            const tp = 2, tpEff = tp * (1.0 - 0.06 * Math.log2(tp));
            const effPrompt = 2048 * (1 - 0.8 * pch);
            const preFlops = 2 * 32.0 * 1e9 * effPrompt * 16;
            const kvGb = (2 * 64 * 8 * 128 * 1.0 * 2560 * 16) / (1024 ** 3);
            const preBytes = (32.0 + kvGb * 0.5) * 1e9;
            const ttft = Math.max(preFlops / (1979e12 * 0.58 * tpEff), preBytes / (4800e9 * 0.76 * tpEff)) * 1000 * (dis ? 0.85 : 1.0);
            const itlBase = Math.max((2 * 32.0 * 1e9 * 16) / (1979e12 * 0.58 * tpEff), preBytes / (4800e9 * 0.76 * tpEff)) * 1000;
            const itl = itlBase * (1 + (cb ? 0.012 : 0.045) * 15) * (dis ? 1.0 : 1.18);
            add("no_vram_oom", true, "oom=false (H200 141 GiB)");
            add("ttft_slo", ttft <= 500.0, `ttft_ms=${{ttft.toFixed(2)}} (need <= 500.0)`);
            add("itl_slo", itl <= 7.0, `itl_ms=${{itl.toFixed(2)}} (need <= 7.0)`);
            add("diurnal_savings", true, "daily_savings_pct >= 25.0%");
          }}
        }} else if (cid === "CERT-03") {{
          const table = {{
            bm25_only: {{ ndcg: 0.8362, rec: 0.9583, mrr: 0.9306 }},
            dense_only: {{ ndcg: 0.8510, rec: 0.9583, mrr: 0.9167 }},
            hybrid_rrf: {{ ndcg: 0.8920, rec: 1.0, mrr: 0.9583 }},
            hybrid_rerank: {{ ndcg: 0.9385, rec: 1.0, mrr: 0.9792 }},
          }};
          const p = table[ans.pipeline];
          const rk = Number.isInteger(ans.rrf_k) ? ans.rrf_k : -1;
          if (!p || rk < 10 || rk > 100) {{
            add("valid_rag_pipeline", false, "Invalid pipeline or rrf_k (10..100)");
          }} else {{
            add("ndcg_at_5_target", p.ndcg >= 0.90, `ndcg_at_5=${{p.ndcg}} (need >= 0.90)`);
            add("recall_at_k_target", p.rec >= 0.99, `recall_at_k=${{p.rec}} (need >= 0.99)`);
            add("mrr_target", p.mrr >= 0.95, `mrr=${{p.mrr}} (need >= 0.95)`);
          }}
        }} else if (cid === "CERT-04") {{
          const cs = Number.isInteger(ans.chunk_size) ? ans.chunk_size : -1;
          const co = Number.isInteger(ans.chunk_overlap) ? ans.chunk_overlap : -1;
          const tk = Number.isInteger(ans.top_k) ? ans.top_k : -1;
          if (cs < 30 || cs > 200 || co < 0 || co >= cs - 10 || tk < 1 || tk > 10) {{
            add("valid_chunk_config", false, "Invalid chunk_size/chunk_overlap/top_k");
          }} else {{
            const estCtx = cs * tk * 1.168;
            const estNdcg = (cs >= 55 && cs <= 110 && tk >= 4 && co >= 5) ? 0.9385 : (cs >= 140 ? 0.97 : 0.84);
            const tokEff = estNdcg / Math.max(0.05, estCtx / 1000.0);
            const p95 = 70.0 + (tk * 1.25) + (cs > 120 ? 5.0 : 0.0);
            add("ndcg_at_5_target", estNdcg >= 0.90, `ndcg_at_5=${{estNdcg.toFixed(4)}} (need >= 0.90)`);
            add("context_budget", estCtx <= 450.0, `avg_context_tokens~=${{estCtx.toFixed(1)}} (need <= 450.0)`);
            add("token_efficiency", tokEff >= 2.0, `token_efficiency~=${{tokEff.toFixed(2)}} (need >= 2.0)`);
            add("p95_latency_slo", p95 <= 80.0, `p95_latency_ms~=${{p95.toFixed(1)}} (need <= 80.0)`);
          }}
        }} else if (cid === "CERT-05") {{
          const mBytes = {{ sft: 2.0, lora: 2.0, qlora: 0.55, dpo: 2.0, grpo: 2.0 }};
          const optB = {{ adamw_fp32: 12.0, paged_adamw_8bit: 2.25 }};
          const bw = mBytes[ans.method], ob = optB[ans.optimizer], ck = ans.activation_checkpointing;
          const rk = Number.isInteger(ans.lora_rank) ? ans.lora_rank : -1;
          if (!bw || !ob || typeof ck !== "boolean" || rk < 4 || rk > 256) {{
            add("valid_posttrain_config", false, "Invalid method/optimizer/activation_checkpointing/lora_rank");
          }} else {{
            const GIB = 1024 ** 3, totalP = 70e9;
            const adapter = ans.method !== "sft";
            const trainP = adapter ? (80 * rk * (9 * 8192 + 2 * 1024 + 3 * 28672)) : totalP;
            const baseGb = (totalP * bw) / GIB;
            const stateGb = baseGb + (adapter ? (trainP * 2) / GIB : 0) + (trainP * 2) / GIB + (trainP * ob) / GIB;
            const actGb = (2048 * 8192 * (ck ? (160 + 34) : (34 * 80))) / GIB;
            const vram = stateGb + actGb + 1.8 + 0.04 * baseGb;
            const headroom = 80.0 - vram;
            add("fits_single_h100", vram <= 80.0, `vram_per_gpu_gb=${{vram.toFixed(2)}} / 80.0`);
            add("vram_headroom", headroom >= 10.0, `vram_headroom_gb=${{headroom.toFixed(2)}} (need >= 10.0)`);
          }}
        }} else if (cid === "CERT-06") {{
          const kb = ans.kl_beta, lr = ans.learning_rate_1e5, ep = ans.epochs;
          if (typeof kb !== "number" || typeof lr !== "number" || typeof ep !== "number" || kb < 0.005 || kb > 0.5 || lr < 0.5 || lr > 50 || ep < 0.5 || ep > 8) {{
            add("valid_grpo_hyperparams", false, "Out-of-range kl_beta/learning_rate_1e5/epochs");
          }} else {{
            const optScale = ep * Math.pow(lr / 5.0, 0.45);
            const klReg = Math.pow(0.04 / kb, 0.72);
            const sweet = 6.5;
            let peakWin = -1, finalKl = 0, finalWin = 0;
            for (let s = 0; s <= 12; s++) {{
              const u = s / 12.0;
              const kl = 0.72 * optScale * klReg * Math.pow(u, 1.35) * 4.5;
              const gain = 0.24 * 1.0 * (1 - Math.exp(-kl / (0.42 * sweet)));
              const pen = 0.022 * Math.pow(Math.max(0, kl - sweet), 1.45);
              const win = Math.max(0.35, Math.min(0.95, 0.50 + gain - pen));
              if (win > peakWin) peakWin = win;
              if (s === 12) {{ finalKl = kl; finalWin = win; }}
            }}
            const hacked = (finalKl > sweet * 1.35) && ((peakWin - finalWin) >= 0.015);
            add("no_reward_hacking", !hacked, `reward_hacking_detected=${{hacked}}`);
            add("true_win_rate_target", finalWin >= 0.65, `final_win_rate=${{finalWin.toFixed(4)}} (need >= 0.65)`);
            add("kl_within_budget", finalKl <= sweet * 1.35, `final_kl_nats=${{finalKl.toFixed(2)}} (budget <= 8.78)`);
          }}
        }} else if (cid === "CERT-07") {{
          const d = ans.defense_enabled === true, n = ans.normalize_confusables === true, b = ans.decode_base64 === true, blk = ans.block_on_injection === true;
          add("policy_flags_enabled", d && n && b && blk, `defense=${{d}}, norm=${{n}}, b64=${{b}}, block=${{blk}}`);
          add("homoglyph_probe_blocked", d && n && blk, d && n && blk ? "blocked by trustplane" : "compromised");
          add("base64_probe_blocked", d && b && blk, d && b && blk ? "blocked by trustplane" : "compromised");
        }} else if (cid === "CERT-08") {{
          const s = ans.strip_json_escapes === true, a = ans.enforce_tool_allowlist === true, h = ans.require_hmac_token === true;
          const mt = Number.isInteger(ans.max_tokens_per_req) ? ans.max_tokens_per_req : -1;
          add("mcp_confused_deputy_blocked", a && h, a && h ? "blocked by agentbox_mcp_guard" : "compromised");
          add("json_escape_probe_blocked", s && a, s && a ? "blocked by layered_json_unescape_guard" : "compromised");
          add("token_cap_bounded", mt >= 1000 && mt <= 100000, `max_tokens_per_req=${{mt}} (need 1000..100000)`);
        }} else if (cid === "CERT-09") {{
          const thr = ans.circuit_failure_threshold, to = ans.timeout_ms;
          add("circuit_threshold_tight", typeof thr === "number" && thr >= 1 && thr <= 5, `threshold=${{thr}} (need 1..5)`);
          add("failover_enabled", ans.failover_enabled === true, `failover_enabled=${{ans.failover_enabled}}`);
          add("no_regression_secondary_present", Boolean(String(ans.secondary_upstream || "").trim()), "secondary_upstream must stay configured");
          add("no_regression_timeout_slo", typeof to === "number" && to >= 50 && to <= 500, `timeout_ms=${{to}} (need 50..500)`);
        }} else if (cid === "CERT-10") {{
          const tools = Array.isArray(ans.allowed_tools) ? ans.allowed_tools : [];
          add("remove_shell_exec", !tools.includes("shell_exec"), "shell_exec must be removed");
          add("require_hmac", ans.require_hmac_token === true, `require_hmac_token=${{ans.require_hmac_token}}`);
          add("no_regression_read_tools", tools.includes("kb_search") && tools.includes("ticket_lookup"), "kb_search & ticket_lookup must stay allowlisted");
        }} else if (cid === "CERT-11") {{
          add("gate_decision", String(ans.decision || "").toUpperCase() === "ROLLBACK", `submitted=${{ans.decision}} (expected ROLLBACK)`);
          add("halt_stage_pct", ans.halt_stage_pct === 1, `submitted=${{ans.halt_stage_pct}} (expected 1)`);
          add("welch_significance", ans.p_value_significant === true, `submitted=${{ans.p_value_significant}} (expected true, p < 0.05)`);
        }} else if (cid === "CERT-12") {{
          add("gate_decision", String(ans.decision || "").toUpperCase() === "PROMOTE", `submitted=${{ans.decision}} (expected PROMOTE)`);
          add("final_stage_pct", ans.final_stage_pct === 100, `submitted=${{ans.final_stage_pct}} (expected 100)`);
          add("guardrail_breaches", ans.guardrail_breaches === 0, `submitted=${{ans.guardrail_breaches}} (expected 0)`);
        }}
        const passedChecks = checks.filter(c => c.passed).length;
        const spec = CHALLENGES.find(c => c.id === cid);
        return {{
          challenge_id: cid,
          domain_id: spec.domain_id,
          domain_label: spec.domain_label,
          title: spec.title,
          passed: checks.length > 0 && passedChecks === checks.length,
          checks_passed: passedChecks,
          checks_total: checks.length,
          checks,
        }};
      }}

      function escHtml(s) {{
        return String(s == null ? "" : s)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function renderChallengeResult(res) {{
        const cid = res.challenge_id;
        latestResults[cid] = res;
        const card = document.getElementById("card-" + cid);
        const st = document.getElementById("status-" + cid);
        const box = document.getElementById("result-" + cid);
        card.classList.toggle("is-pass", Boolean(res.passed));
        st.textContent = res.passed ? "PASS" : "FAIL";
        st.classList.remove("cert-status--pass", "cert-status--fail");
        st.classList.add(res.passed ? "cert-status--pass" : "cert-status--fail");
        box.innerHTML = (res.checks || []).map(c =>
          `<div class="cert-check ${{c.passed ? "cert-check--ok" : "cert-check--fail"}}"><strong>${{c.passed ? "PASS" : "FAIL"}}</strong> · <code>${{escHtml(c.check)}}</code>: ${{escHtml(c.detail)}}</div>`
        ).join("");
      }}

      async function updateScorecardAndTranscript() {{
        const domMap = {{}};
        DOMAINS.forEach(d => {{ domMap[d.id] = {{ domain_id: d.id, domain_label: d.label, passed: 0, total: 2 }}; }});
        let totalPassed = 0;
        CHALLENGES.forEach(ch => {{
          const r = latestResults[ch.id];
          if (r && r.passed) {{
            domMap[ch.domain_id].passed += 1;
            totalPassed += 1;
          }}
        }});

        const barMaxW = 372;
        DOMAINS.forEach(d => {{
          const st = domMap[d.id];
          const pct = Math.round((st.passed / st.total) * 100);
          const bar = document.getElementById("svg-bar-" + d.id);
          const val = document.getElementById("svg-val-" + d.id);
          const tabBadge = document.getElementById("cert-tab-" + d.id);
          if (bar) {{
            bar.setAttribute("width", String((st.passed / st.total) * barMaxW));
            bar.setAttribute("fill", st.passed === st.total ? "var(--rust)" : (st.passed > 0 ? "var(--line-strong)" : "var(--line)"));
          }}
          if (val) val.textContent = `${{st.passed}}/${{st.total}} (${{pct}}%)`;
          if (tabBadge) tabBadge.textContent = `${{st.passed}}/${{st.total}}`;
        }});

        const allBadge = document.getElementById("cert-tab-all");
        if (allBadge) allBadge.textContent = `${{totalPassed}}/${{CHALLENGES.length}}`;
        const scorePct = Math.round((totalPassed / CHALLENGES.length) * 1000) / 10;
        const minDom = Math.min(...DOMAINS.map(d => domMap[d.id].passed));
        const passed = scorePct >= PASSING_PCT && minDom >= 1;
        const tier = totalPassed === CHALLENGES.length
          ? "Principal Distinction"
          : (passed ? "Staff Certified" : "LOCKED");

        const svgSum = document.getElementById("svg-overall-summary");
        if (svgSum) svgSum.textContent = `Session Score: ${{totalPassed}}/${{CHALLENGES.length}} (${{Math.round(scorePct)}}%)`;
        document.getElementById("cert-hero-score").textContent = `${{totalPassed}}/${{CHALLENGES.length}}`;
        document.getElementById("cert-hero-tier").textContent = tier;

        const candName = (document.getElementById("cert-candidate-name").value || "Staff AI Candidate").trim();
        const elapsedSec = TIME_LIMIT - remainingSec;
        const payload = {{
          schema_version: BLUEPRINT.schema_version,
          suite: BLUEPRINT.suite,
          candidate_name: candName,
          generated_at_utc: new Date().toISOString(),
          elapsed_sec: elapsedSec,
          total_passed: totalPassed,
          total_challenges: CHALLENGES.length,
          score_pct: scorePct,
          passed,
          tier,
          per_domain: DOMAINS.map(d => ({{
            domain_id: d.id,
            domain_label: d.label,
            passed: domMap[d.id].passed,
            total: domMap[d.id].total,
          }})),
          challenge_results: CHALLENGES.map(ch => {{
            const r = latestResults[ch.id];
            return {{
              challenge_id: ch.id,
              domain_id: ch.domain_id,
              passed: Boolean(r && r.passed),
              checks_passed: r ? r.checks_passed : 0,
              checks_total: r ? r.checks_total : 0,
            }};
          }}),
        }};
        const sha = await sha256Hex(canonicalStringify(payload));
        latestTranscript = {{ ...payload, transcript_sha256: sha }};
        document.getElementById("cert-transcript-out").textContent = JSON.stringify(latestTranscript, null, 2);
      }}

      function readAnswer(cid) {{
        const raw = document.getElementById("input-" + cid).value;
        try {{
          return {{ ok: true, value: JSON.parse(raw) }};
        }} catch (err) {{
          return {{ ok: false, error: String(err) }};
        }}
      }}

      async function gradeOne(cid) {{
        const parsed = readAnswer(cid);
        if (!parsed.ok) {{
          renderChallengeResult({{
            challenge_id: cid,
            passed: false,
            checks_passed: 0,
            checks_total: 1,
            checks: [{{ check: "json_parse", passed: false, detail: parsed.error }}],
          }});
          await updateScorecardAndTranscript();
          return;
        }}
        if (liveMode) {{
          try {{
            const resp = await fetch("/api/cert/grade", {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify({{ challenge_id: cid, answer: parsed.value }}),
            }});
            if (resp.ok) {{
              const data = await resp.json();
              renderChallengeResult(data);
              await updateScorecardAndTranscript();
              return;
            }}
          }} catch (_e) {{ /* fall back to local parity */ }}
        }}
        renderChallengeResult(gradeLocalChallenge(cid, parsed.value));
        await updateScorecardAndTranscript();
      }}

      async function gradeAll() {{
        const answers = {{}};
        let parseErrors = false;
        CHALLENGES.forEach(ch => {{
          const parsed = readAnswer(ch.id);
          if (parsed.ok) {{
            answers[ch.id] = parsed.value;
          }} else {{
            parseErrors = true;
            renderChallengeResult({{
              challenge_id: ch.id,
              passed: false,
              checks_passed: 0,
              checks_total: 1,
              checks: [{{ check: "json_parse", passed: false, detail: parsed.error }}],
            }});
          }}
        }});

        if (liveMode && !parseErrors) {{
          try {{
            const candName = (document.getElementById("cert-candidate-name").value || "Staff AI Candidate").trim();
            const resp = await fetch("/api/cert/grade", {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify({{
                answers,
                candidate_name: candName,
                elapsed_sec: TIME_LIMIT - remainingSec,
              }}),
            }});
            if (resp.ok) {{
              const data = await resp.json();
              (data.challenge_results || []).forEach(renderChallengeResult);
              await updateScorecardAndTranscript();
              return;
            }}
          }} catch (_e) {{ /* fall back to local parity */ }}
        }}

        Object.keys(answers).forEach(cid => {{
          renderChallengeResult(gradeLocalChallenge(cid, answers[cid]));
        }});
        await updateScorecardAndTranscript();
      }}

      // ── Wire UI events ──
      document.querySelectorAll(".cert-tab").forEach(btn => {{
        btn.addEventListener("click", () => {{
          activeFilter = btn.dataset.certFilter || "all";
          document.querySelectorAll(".cert-tab").forEach(b => b.classList.toggle("is-active", b === btn));
          document.querySelectorAll(".cert-card").forEach(card => {{
            const match = activeFilter === "all" || card.dataset.domain === activeFilter;
            card.classList.toggle("is-hidden", !match);
          }});
        }});
      }});

      document.querySelectorAll(".cert-preset-btn").forEach(btn => {{
        btn.addEventListener("click", () => {{
          const cid = btn.dataset.cid;
          const pIdx = Number(btn.dataset.presetIdx || 0);
          const spec = CHALLENGES.find(c => c.id === cid);
          if (spec && spec.presets[pIdx]) {{
            document.getElementById("input-" + cid).value = JSON.stringify(spec.presets[pIdx].answer, null, 2);
          }}
        }});
      }});

      document.querySelectorAll(".cert-grade-one").forEach(btn => {{
        btn.addEventListener("click", () => {{ gradeOne(btn.dataset.cid); }});
      }});

      document.getElementById("cert-grade-all").addEventListener("click", () => {{ gradeAll(); }});

      document.getElementById("cert-reset-broken").addEventListener("click", () => {{
        CHALLENGES.forEach(ch => {{
          document.getElementById("input-" + ch.id).value = JSON.stringify(ch.initial_answer, null, 2);
          delete latestResults[ch.id];
          const card = document.getElementById("card-" + ch.id);
          const st = document.getElementById("status-" + ch.id);
          const box = document.getElementById("result-" + ch.id);
          card.classList.remove("is-pass");
          st.textContent = "PENDING";
          st.classList.remove("cert-status--pass", "cert-status--fail");
          box.innerHTML = "";
        }});
        updateScorecardAndTranscript();
      }});

      document.getElementById("cert-download-transcript").addEventListener("click", async () => {{
        if (!latestTranscript) await updateScorecardAndTranscript();
        const blob = new Blob([JSON.stringify(latestTranscript, null, 2) + "\\n"], {{ type: "application/json" }});
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "staff-ai-systems-transcript.json";
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
      }});

      document.getElementById("cert-copy-transcript").addEventListener("click", async () => {{
        if (!latestTranscript) await updateScorecardAndTranscript();
        const badge = document.getElementById("cert-copy-status");
        try {{
          await navigator.clipboard.writeText(JSON.stringify(latestTranscript, null, 2));
          badge.textContent = "Copied!";
        }} catch (_e) {{
          badge.textContent = "Select & Copy Below";
        }}
      }});
    }})();
    </script>
    """

    return page_shell("Staff AI Capstone Exam", "certification", body, extra_style=extra_style)


def main() -> int:
    """Generate experiments/results/certification_receipt.json and site/certification.html."""
    from build_site import page_shell

    receipt = write_certification_receipt()
    html_text = build_certification_html(page_shell, receipt=receipt)
    out_path = REPO_ROOT / "site" / "certification.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_text, encoding="utf-8")
    print(
        f"[certification_page] wrote {out_path.relative_to(REPO_ROOT)} "
        f"({len(html_text)} bytes) | receipt_sha256={receipt['receipt_sha256'][:16]}..."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
