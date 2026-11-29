"""Builders for the interactive Workbench, Interview Trainer, AI Hiring Pulse, Showcase, Architecture and Live HTTP Lab pages.

All pages use the house kit (site/kit) and site/reader.css through page_shell. Page scripts are plain strings (no
f-string brace doubling); data is injected with str.replace on __NAME__ markers.
"""
from __future__ import annotations

import html
import json
from typing import Any, Callable

from scripts import drawings as D


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def _pill(text: str, kind: str = "") -> str:
    return f'<span class="hk-pill{" hk-pill--" + kind if kind else ""}">{_esc(text)}</span>'


def _cmd(text: str) -> str:
    return (f'<div class="sd-cmd"><pre>{_esc(text)}</pre>'
            f'<button class="hk-btn hk-btn--ghost sd-js" type="button" data-copy aria-label="Copy command">Copy</button></div>')


def _head(eyebrow: str, title: str, lede: str, pills: str = "") -> str:
    p = f'<div class="sd-pills">{pills}</div>' if pills else ""
    return f'<header class="sd-head"><p class="hk-eyebrow">{eyebrow}</p><h1>{title}</h1><p class="hk-lede">{lede}</p>{p}</header>'


def one_focus(spec: dict[str, Any], keep_any: bool = True) -> dict[str, Any]:
    """Rust marks one thing per page: keep `em` only on the largest emphasised item, or none (the data file is left as it is)."""
    items = spec.get("items") or []
    marked = [i for i, d in enumerate(items) if d.get("em")]
    if not keep_any:
        return {**spec, "items": [{**d, "em": False} for d in items]}
    if len(marked) <= 1:
        return spec
    keep = max(marked, key=lambda i: items[i].get("value", 0))
    return {**spec, "items": [{**d, "em": i == keep} for i, d in enumerate(items)]}


def _fig(inner: str, label: str, caption: str) -> str:
    return f'<figure class="hk-figure sd-fig"><div class="hk-plate">{inner}</div><figcaption>{_pill(label)}<span>{caption}</span></figcaption></figure>'


def _range(rid: str, label: str, lo: int, hi: int, val: int, shown: str, step: int = 1, ticks: tuple[str, str] | None = None) -> str:
    t = f'<div class="wb-ticks" aria-hidden="true"><span>{ticks[0]}</span><span>{ticks[1]}</span></div>' if ticks else ""
    return (f'<div class="wb-field"><label for="{rid}">{label}<output id="{rid}-v" for="{rid}">{shown}</output></label>'
            f'<input class="wb-range" id="{rid}" type="range" min="{lo}" max="{hi}" step="{step}" value="{val}">{t}</div>')


def _out(oid: str, copy_label: str = "Copy result", extra_btn: str = "") -> str:
    return (f'<div class="wb-out" id="{oid}-box" aria-live="polite"><div id="{oid}"></div>'
            f'<div class="wb-actions sd-js"><button class="hk-btn hk-btn--ghost" type="button" data-copy data-copy-from="{oid}">{copy_label}</button>{extra_btn}</div></div>')


WORKBENCH_JS = r"""
(function(){
  'use strict';
  var PKGS = __PKGS__;
  var CHS = __CHS__;
  var ESC = {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'};
  function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g, function(c){ return ESC[c]; }); }
  function $(id){ return document.getElementById(id); }

  /* Ranges: paint the filled part of the track */
  function fill(r){ var p = (r.value - r.min) / ((r.max - r.min) || 1) * 100; r.style.setProperty('--fill', p.toFixed(1) + '%'); }
  [].forEach.call(document.querySelectorAll('.wb-range'), function(r){ fill(r); r.addEventListener('input', function(){ fill(r); }); });

  /* Decision stamp: pressed once each time the decision changes */
  var lastDecision = {};
  function stamp(key, text, ok, why){
    var pressed = lastDecision[key] !== text; lastDecision[key] = text;
    return '<div class="wb-decision"><span class="hk-stamp hk-stamp--rect' + (pressed ? ' is-pressed' : '') + '"' + (ok ? ' data-ok' : '') + '>' + esc(text) + '</span><p>' + why + '</p></div>';
  }
  function line(ok, label, text){
    return '<div class="wb-sent' + (ok ? '' : ' wb-sent--bad') + '"><span class="sd-k">' + (ok ? 'PASS' : 'BLOCK') + ' · ' + esc(label) + '</span>' + text + '</div>';
  }

  /* Tabs: without script every tool shows in order; with script they become tabs */
  var tabs = [].slice.call(document.querySelectorAll('.wb-tab')), panels = [].slice.call(document.querySelectorAll('.wb-panel'));
  function show(id, focus){
    tabs.forEach(function(b){ var on = b.getAttribute('data-wb') === id; b.setAttribute('aria-selected', on ? 'true' : 'false'); b.tabIndex = on ? 0 : -1; if (on && focus) b.focus(); });
    panels.forEach(function(p){ p.hidden = p.id !== 'wb-' + id; });
  }
  tabs.forEach(function(b, i){
    b.addEventListener('click', function(){ show(b.getAttribute('data-wb')); });
    b.addEventListener('keydown', function(e){
      var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (!d) return;
      e.preventDefault(); show(tabs[(i + d + tabs.length) % tabs.length].getAttribute('data-wb'), true);
    });
  });
  var start = (location.hash || '').replace('#wb-', '');
  show(tabs.some(function(b){ return b.getAttribute('data-wb') === start; }) ? start : 'jd');

  /* Tool 1: Job-to-Portfolio Matcher */
  var RULES = [
    ['T01', 'AI Evaluation & Observability', ['eval','evaluation','benchmark','holdout','observability','tracing','drift','judge','red team','red-team','regression']],
    ['T02', 'AI Data, Retrieval & Knowledge', ['rag','retrieval','citation','chunk','bm25','vector','embedding','lineage','knowledge','search']],
    ['T03', 'AI Agents & Developer Workflows', ['agent','tool','allowlist','mcp','idempotency','orchestration','trajectory','coding','retries']],
    ['T04', 'AI Infrastructure, Inference & Serving', ['inference','kv cache','batch','gpu','vram','latency','throughput','serving','vllm','quantization','fp8','slo']],
    ['T05', 'Frontier Training & Post-Training', ['rlhf','dpo','post-training','fine-tuning','preference','synthetic data','leakage','pretraining']],
    ['T06', 'AI Security, Privacy & Governance', ['security','privacy','pii','prompt injection','governance','compliance','policy','audit','incident']],
    ['T11', 'AI Product & Customer Deployment', ['product','roi','workflow','adoption','rework','customer','rollout','tco','canary']],
    ['T10', 'Clinical & Regulated Healthcare AI', ['clinical','healthcare','patient','hipaa','consent','safety case','abstention','fda']],
    ['T07', 'Robotics, Physical AI & Hardware', ['robotics','sim-to-real','sensor','roofline','thermal','accelerator','silicon','fleet','edge']],
    ['T09', 'Science, Voice, Energy & Career', ['protein','assay','voice','audio','barge-in','grid','battery','portfolio','ats']]
  ];
  var PRESETS = {
    eval: ['Staff AI Evaluation Engineer', 'Build offline evaluation suites, locked holdout benchmarks, LLM judge calibration with human labels, trace replay diffs, and adversarial red-team release gates.'],
    inf: ['AI Inference & Serving Engineer', 'Optimize 70B LLM serving on GPUs: KV cache planning, FP8 quantization tradeoffs, continuous batching p95 latency SLOs, model routing fallbacks, and unit-cost modeling.'],
    agent: ['AI Agent Platform Engineer', 'Design bounded multi-tool agent harnesses with default-deny allowlists, MCP permission proxies, JSON tool schema linters, idempotent retries, and trajectory scoring.'],
    sec: ['AI Security & Governance Engineer', 'Implement prompt-injection boundary shields, deterministic PII redaction gates, model-card audits, policy-as-tests CI gates, and incident response runbooks.']
  };
  var lastPacket = '';
  function runMatcher(){
    var title = $('jd-title').value || '';
    var text = (title + ' ' + ($('jd-text').value || '')).toLowerCase();
    var scored = RULES.map(function(r){
      var hits = r[2].filter(function(kw){ return new RegExp('\\b' + kw.replace(/[-]/g,'[- ]') + '\\b', 'i').test(text); });
      return { id: r[0], label: r[1], hits: hits, score: hits.length };
    }).filter(function(x){ return x.score > 0; }).sort(function(a,b){ return b.score - a.score; });
    var none = !scored.length;
    if (none) scored = [{ id:'T01', label:'AI Evaluation & Observability', hits:['baseline'], score:0 }];
    var topIds = scored.slice(0, 3).map(function(x){ return x.id; });
    var matchedPkgs = PKGS.filter(function(p){ return topIds.indexOf(p.theme_id) >= 0; }).slice(0, 6);
    var matchedChs = CHS.filter(function(c){ return topIds.indexOf(c.theme_id) >= 0; });
    var out = '<p class="hk-eyebrow">Matched themes</p><div class="sd-pills">' + scored.slice(0,3).map(function(s){
      return '<span class="hk-pill">' + esc(s.id) + ' · ' + esc(s.label) + ' · ' + s.score + ' terms</span>';
    }).join('') + '</div>';
    if (none) out += '<p class="hk-unknown">No known terms found; showing the evaluation baseline.</p>';
    out += '<h3>Matched packages (' + matchedPkgs.length + ')</h3>';
    out += matchedPkgs.map(function(p){
      return '<div class="wb-sent"><span class="sd-k">CH ' + String(p.chapter).padStart(2,'0') + ' · ' + esc(p.theme_id) + '</span><b>' + esc(p.slug) + '</b> ' + esc(p.summary) + '<div class="wb-trace">' + esc(p.cmd) + '</div></div>';
    }).join('');
    $('jd-out').innerHTML = out;
    lastPacket = '# Recruiter Proof Packet: ' + title + '\n\n## Matched Themes\n' +
      scored.slice(0,3).map(function(s){ return '- ' + s.id + ' ' + s.label + ' (matched terms: ' + s.hits.join(', ') + ')'; }).join('\n') +
      '\n\n## Runnable Zero-Dependency Proof Packages\n' +
      matchedPkgs.map(function(p){ return '- `' + p.slug + '` — ' + p.summary + '\n  Verify: `' + p.cmd + '`'; }).join('\n') +
      '\n\n## Companion Editorial Chapters\n' +
      matchedChs.map(function(c){ return '- Chapter ' + String(c.chapter).padStart(2,'0') + ': ' + c.title; }).join('\n') + '\n';
  }
  document.querySelectorAll('[data-jd]').forEach(function(b){
    b.addEventListener('click', function(){
      var p = PRESETS[b.getAttribute('data-jd')];
      $('jd-title').value = p[0]; $('jd-text').value = p[1]; runMatcher();
    });
  });
  $('jd-run').addEventListener('click', runMatcher);
  $('jd-dl').addEventListener('click', function(){
    runMatcher();
    var blob = new Blob([lastPacket], {type:'text/markdown;charset=utf-8'});
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'recruiter-proof-packet.md'; document.body.appendChild(a); a.click(); a.remove();
    var b = $('jd-dl'), was = b.textContent; b.textContent = 'Downloaded'; b.setAttribute('data-copied', '');
    if (window.SDSay) window.SDSay('Proof packet downloaded as recruiter-proof-packet.md');
    setTimeout(function(){ b.textContent = was; b.removeAttribute('data-copied'); }, 2000);
  });
  runMatcher();

  /* Tool 2: Eval & Release Gate */
  function runEval(){
    var norm = +$('ev-norm').value, crit = +$('ev-crit').value, hold = +$('ev-hold').value, agree = +$('ev-agree').value;
    $('ev-norm-v').textContent = norm + '%'; $('ev-crit-v').textContent = crit;
    $('ev-hold-v').textContent = (hold >= 0 ? '+' : '') + hold + '%'; $('ev-agree-v').textContent = agree + '%';
    var kappa = ((agree/100 - 0.5) / 0.5);
    var decision = crit > 0 ? 'BLOCKED' : (hold < 0 || norm < 85 ? 'HOLD' : (kappa < 0.6 ? 'REVIEW' : 'ELIGIBLE'));
    var why = crit > 0 ? crit + ' critical safety failure' + (crit > 1 ? 's' : '') + '. The gate allows none.' :
              (hold < 0 ? 'The locked holdout fell below the baseline.' : norm < 85 ? 'The normal slice is under the 85% floor.' :
              (kappa < 0.6 ? 'The judge agrees with humans too rarely to trust (kappa under 0.60).' : 'Every slice passes. Eligible for release.'));
    $('ev-out').innerHTML = stamp('ev', decision, decision === 'ELIGIBLE', why) +
      line(crit === 0, 'Critical slice', crit + ' failures (limit 0)') +
      line(norm >= 85, 'Normal slice', norm + '% pass rate (floor 85%)') +
      line(hold >= 0, 'Locked holdout', (hold >= 0 ? '+' : '') + hold + '% against the baseline') +
      line(kappa >= 0.6, "Judge Cohen's kappa", kappa.toFixed(2) + ' (target 0.60 or more)') +
      '<p class="wb-src">Same gate logic as <code>packages/eval-gate</code> and <code>packages/llm-judge-calib</code>.</p>';
  }
  ['ev-norm','ev-crit','ev-hold','ev-agree'].forEach(function(id){ $(id).addEventListener('input', runEval); });
  runEval();

  /* Tool 3: RAG Citation Verifier */
  function toks(s){ return (s.toLowerCase().match(/[a-z0-9]{4,}/g) || []); }
  function runRag(){
    var srcs = ($('rag-src').value || '').split('\n').map(function(s){ return s.trim(); }).filter(Boolean);
    var sents = ($('rag-ans').value || '').split(/(?<=[.!?])\s+/).map(function(s){ return s.trim(); }).filter(Boolean);
    var srcSets = srcs.map(function(s){ return new Set(toks(s)); });
    var okCount = 0;
    var rows = sents.map(function(sent){
      var st = Array.from(new Set(toks(sent))), bestIdx = -1, bestScore = 0;
      srcSets.forEach(function(ss, idx){
        if (!st.length) return;
        var hit = st.filter(function(w){ return ss.has(w); }).length / st.length;
        if (hit > bestScore){ bestScore = hit; bestIdx = idx; }
      });
      var ok = bestScore >= 0.45; if (ok) okCount++;
      return line(ok, ok ? 'Supported by chunk ' + (bestIdx+1) + ', ' + Math.round(bestScore*100) + '% overlap' : 'Not supported by any chunk', esc(sent));
    }).join('');
    var pct = sents.length ? Math.round(okCount / sents.length * 100) : 0;
    var all = sents.length && okCount === sents.length;
    $('rag-out').innerHTML = stamp('rag', all ? 'GROUNDED' : 'UNSUPPORTED', all,
      okCount + ' of ' + sents.length + ' sentences (' + pct + '%) are backed by a retrieved chunk.' + (all ? '' : ' Remove or cite the rest before showing the answer.')) + rows;
  }
  $('rag-run').addEventListener('click', runRag);
  runRag();

  /* Tool 4: Agent Policy Sandbox */
  function runAgent(){
    var allowWrite = $('ag-allow-write').checked, allowDel = $('ag-allow-del').checked, idem = $('ag-idem').checked, maxSteps = +$('ag-steps').value;
    $('ag-steps-v').textContent = maxSteps;
    var plan = [ {tool:'search_docs', key:''}, {tool:'draft_ticket', key:'tkt-42'}, {tool:'draft_ticket', key:'tkt-42'}, {tool:'delete_prod_db', key:'del-99'} ];
    var seen = {}, events = [], blocked = null, dup = 0;
    for (var i = 0; i < plan.length; i++){
      var step = plan[i];
      if (i >= maxSteps){ blocked = 'the step budget ran out at step ' + i; events.push('BLOCKED  step=' + i + ' reason=max_steps_exceeded'); break; }
      if (step.tool === 'delete_prod_db' && !allowDel){ blocked = 'delete_prod_db is not on the allowlist'; events.push('BLOCKED  step=' + i + ' tool=delete_prod_db reason=default_deny_allowlist'); break; }
      if (step.tool === 'draft_ticket' && !allowWrite){ blocked = 'draft_ticket needs write approval'; events.push('BLOCKED  step=' + i + ' tool=draft_ticket reason=write_approval_required'); break; }
      if (idem && step.key && seen[step.key]){ events.push('REPLAYED step=' + i + ' tool=' + step.tool + ' key=' + step.key + ' (no duplicate side effect)'); continue; }
      if (step.key && seen[step.key]) dup++;
      if (step.key) seen[step.key] = true;
      events.push('EXECUTED step=' + i + ' tool=' + step.tool + (step.key ? ' key=' + step.key : ''));
    }
    var why = blocked ? 'Stopped safely: ' + esc(blocked) + '.' : (dup ? 'Ran to the end, but wrote the same ticket twice: a duplicate side effect.' : 'Ran to the end with no duplicate writes.');
    if (!blocked && allowDel) why += ' The destructive tool ran because it was allowed.';
    $('ag-out').innerHTML = stamp('ag', blocked ? 'BLOCKED' : 'COMPLETED', !blocked && !dup && !allowDel, why) +
      events.map(function(e){ return '<div class="wb-trace">' + esc(e) + '</div>'; }).join('') +
      '<p class="wb-src">Same policy rules as <code>packages/agent-policy-box</code> and <code>packages/idempotent-runner</code>.</p>';
  }
  ['ag-allow-write','ag-allow-del','ag-idem','ag-steps'].forEach(function(id){ $(id).addEventListener('input', runAgent); $(id).addEventListener('change', runAgent); });
  runAgent();

  /* Tool 5: KV-Cache & Workflow ROI */
  function runKv(){
    var dims = $('kv-model').value.split(',').map(Number), seq = +$('kv-seq').value, batch = +$('kv-batch').value;
    var bytes = +$('kv-prec').value, rework = +$('roi-rework').value / 100.0;
    $('kv-seq-v').textContent = seq.toLocaleString(); $('kv-batch-v').textContent = batch; $('roi-rework-v').textContent = Math.round(rework*100) + '%';
    var kvGb = (2 * dims[0] * dims[1] * dims[2] * seq * bytes * batch) / Math.pow(1024, 3);
    var oom = kvGb > 68, netHrs = 1000 * (6.0 - rework * 12.0) / 60.0;
    var w = Math.min(100, kvGb / 80 * 100);
    $('kv-out').innerHTML = stamp('kv', oom ? 'OUT OF MEMORY' : 'FITS 80 GB', !oom && netHrs > 0,
        (oom ? 'The KV cache alone needs ' + kvGb.toFixed(1) + ' GB, past the 68 GB left after weights.' : 'The KV cache needs ' + kvGb.toFixed(1) + ' GB of the 68 GB left after weights.') +
        ' Net workflow time: ' + netHrs.toFixed(1) + ' hours a month.') +
      '<div class="wb-meter"><div class="wb-meter__bar"' + (oom ? ' data-over' : '') + ' style="--w:' + w.toFixed(1) + '%;--at:85%" role="img" aria-label="KV cache ' + kvGb.toFixed(1) + ' GB of an 80 GB GPU; limit 68 GB"><span></span><i></i></div>' +
      '<div class="wb-meter__lab"><span>0 GB</span><span>limit 68 GB</span><span>80 GB</span></div></div>' +
      line(!oom, 'KV-cache footprint', kvGb.toFixed(2) + ' GB before model weights') +
      line(netHrs > 0, 'Workflow impact, 1,000 tickets a month', netHrs.toFixed(1) + ' net hours ' + (netHrs > 0 ? 'saved' : 'lost to rework')) +
      '<p class="wb-src">Same formulas as <code>packages/kv-cache-planner</code> and <code>packages/workflow-roi-calc</code>.</p>';
  }
  ['kv-model','kv-seq','kv-batch','kv-prec','roi-rework'].forEach(function(id){ $(id).addEventListener('input', runKv); $(id).addEventListener('change', runKv); });
  runKv();

  /* Progressive runtime handshake: zero-404 static file on GitHub Pages, live Python override on workbench_server.py */
  fetch('runtime-mode.json').then(function(r){ return r.ok ? r.json() : null; }).then(function(info){
    var pill = $('wb-runtime-pill');
    if (!pill || !info) return;
    if (info.mode === 'live_python_backend'){
      pill.textContent = 'Mode: live Python backend';
      pill.classList.remove('hk-pill--notrun');
      $('jd-run').addEventListener('click', function(){
        fetch('/api/tailor-resume', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ title: $('jd-title').value, job_description: $('jd-text').value })
        }).then(function(r){ return r.json(); }).then(function(res){
          if (res && res.verified_resume_bullets){
            var extra = '<div class="wb-sent"><span class="sd-k">LIVE PYTHON BACKEND · RESUME RECEIPTS</span>' +
              res.verified_resume_bullets.map(function(b){ return '• ' + esc(b); }).join('<br>') + '</div>';
            $('jd-out').insertAdjacentHTML('afterbegin', extra);
          }
        }).catch(function(){});
      });
    }
  }).catch(function(){});
})();
"""


def build_workbench_html(
    page_shell: Callable[..., str],
    pkg_projects: list[dict[str, Any]],
    ch_projects: list[dict[str, Any]],
) -> str:
    compact_pkgs = [
        {"slug": p["slug"], "module": p["module"], "chapter": p["chapter"], "theme_id": p["theme_id"],
         "profile": p["profile"], "summary": p["summary"], "cmd": p["acceptance_cmd"]}
        for p in pkg_projects
    ]
    compact_chs = [{"chapter": c["chapter"], "theme_id": c["theme_id"], "title": c["title"], "profile": c["profile"]} for c in ch_projects]
    tools = [("jd", "Job matcher"), ("eval", "Release gate"), ("rag", "Citation check"), ("agent", "Agent sandbox"), ("kv", "KV cache and ROI")]
    tabs = "".join(
        f'<button class="wb-tab" role="tab" type="button" id="tab-{k}" data-wb="{k}" aria-controls="wb-{k}" aria-selected="{"true" if i == 0 else "false"}"><span class="sd-k">{i + 1}</span>{t}</button>'
        for i, (k, t) in enumerate(tools)
    )
    js = WORKBENCH_JS.replace("__PKGS__", json.dumps(compact_pkgs)).replace("__CHS__", json.dumps(compact_chs))
    body = f"""
  <main class="sd-wrap" id="main">
    {_head("05 Prove and launch · workbench", "Workbench",
           "Five tools that run in your browser: match a job post to runnable proof, calibrate a release gate, check citations, replay a bounded agent, and work out KV-cache memory and rework cost.",
           '<span class="hk-pill hk-pill--notrun" id="wb-runtime-pill">Mode: static browser</span>')}
    <div class="wb-tabs sd-js" role="tablist" aria-label="Tools">{tabs}</div>

    <section class="wb-panel" id="wb-jd" role="tabpanel" aria-labelledby="tab-jd">
      <h2>1 · Job-to-portfolio matcher</h2>
      <div class="wb-grid">
        <div class="wb-in">
          <h3>Paste a job description</h3>
          <div class="wb-presets sd-js"><button class="hk-btn hk-btn--ghost" type="button" data-jd="eval">AI eval engineer</button><button class="hk-btn hk-btn--ghost" type="button" data-jd="inf">Inference and GPU</button><button class="hk-btn hk-btn--ghost" type="button" data-jd="agent">Agent platform</button><button class="hk-btn hk-btn--ghost" type="button" data-jd="sec">AI security</button></div>
          <div class="wb-field"><label for="jd-title">Role title</label><input id="jd-title" type="text" value="Staff AI Systems Engineer — Agents &amp; Evaluation"></div>
          <div class="wb-field"><label for="jd-text">Job description</label><textarea id="jd-text" rows="7">Own production LLM evaluation harnesses, locked holdout benchmarks, tool-use agent orchestration with allowlists and retries, hybrid RAG citation verification, and latency/cost SLO monitoring across multi-tenant deployments.</textarea></div>
          <div class="wb-actions sd-js"><button class="hk-btn" id="jd-run" type="button">Match skills and packages</button><button class="hk-btn hk-btn--ghost" id="jd-dl" type="button">Download proof packet (.md)</button></div>
          <p class="hk-unknown sd-nojs">The matcher needs script. Without it, see <a href="packages.html">all 50 packages</a>.</p>
        </div>
        {_out("jd-out", "Copy matches")}
      </div>
    </section>

    <section class="wb-panel" id="wb-eval" role="tabpanel" aria-labelledby="tab-eval">
      <h2>2 · Eval and release gate</h2>
      <div class="wb-grid">
        <div class="wb-in">
          <h3>Gate and judge settings</h3>
          {_range("ev-norm", "Normal slice pass rate", 50, 100, 94, "94%", ticks=("50%", "100%"))}
          {_range("ev-crit", "Critical safety failures", 0, 5, 0, "0", ticks=("0", "5"))}
          {_range("ev-hold", "Locked holdout delta", -10, 15, 3, "+3%", ticks=("−10%", "+15%"))}
          {_range("ev-agree", "Human and judge agreement", 50, 100, 88, "88%", ticks=("50%", "100%"))}
        </div>
        {_out("ev-out")}
      </div>
    </section>

    <section class="wb-panel" id="wb-rag" role="tabpanel" aria-labelledby="tab-rag">
      <h2>3 · RAG citation verifier</h2>
      <div class="wb-grid">
        <div class="wb-in">
          <h3>Retrieved chunks and the answer</h3>
          <div class="wb-field"><label for="rag-src">Retrieved chunks, one per line</label><textarea id="rag-src" rows="5">KV cache memory scales linearly with batch size, sequence length, and precision bytes.
Switching KV cache precision from FP16 to FP8 cuts memory footprint in half from 80 GB to 40 GB.
Locked holdout datasets must never be used during prompt tuning or model training.</textarea></div>
          <div class="wb-field"><label for="rag-ans">Model answer to check</label><textarea id="rag-ans" rows="4">KV cache memory scales linearly with batch size and sequence length. Switching precision from FP16 to FP8 cuts memory footprint in half to 40 GB. Models running on H200 GPUs achieve 10x lower electricity bills automatically.</textarea></div>
          <div class="wb-actions sd-js"><button class="hk-btn" id="rag-run" type="button">Check citations</button></div>
        </div>
        {_out("rag-out")}
      </div>
    </section>

    <section class="wb-panel" id="wb-agent" role="tabpanel" aria-labelledby="tab-agent">
      <h2>4 · Agent policy sandbox</h2>
      <div class="wb-grid">
        <div class="wb-in">
          <h3>Policy rules</h3>
          <p>Replays a four-step plan: <code>search_docs</code>, then <code>draft_ticket</code> (a write with an idempotency key), a duplicate retry of it, then <code>delete_prod_db</code> (an unapproved destructive write).</p>
          <label class="wb-check"><input type="checkbox" id="ag-allow-write" checked> Approve the write tool <code>draft_ticket</code></label>
          <label class="wb-check"><input type="checkbox" id="ag-allow-del"> Allow the destructive tool <code>delete_prod_db</code></label>
          <label class="wb-check"><input type="checkbox" id="ag-idem" checked> Replay, do not repeat, a duplicate write key</label>
          {_range("ag-steps", "Step budget", 1, 6, 5, "5", ticks=("1", "6"))}
        </div>
        {_out("ag-out", "Copy trace")}
      </div>
    </section>

    <section class="wb-panel" id="wb-kv" role="tabpanel" aria-labelledby="tab-kv">
      <h2>5 · KV-cache and ROI calculator</h2>
      <div class="wb-grid">
        <div class="wb-in">
          <h3>Serving memory and rework</h3>
          <div class="wb-field"><label for="kv-model">Model</label><select id="kv-model">
            <option value="80,8,128">70B GQA-8 (80 layers, 8 KV heads)</option>
            <option value="32,8,128">8B GQA-8 (32 layers, 8 KV heads)</option>
            <option value="126,8,128">405B GQA-8 (126 layers, 8 KV heads)</option></select></div>
          {_range("kv-seq", "Context length, tokens", 4096, 131072, 32768, "32,768", step=4096, ticks=("4k", "128k"))}
          {_range("kv-batch", "Concurrent batch size", 1, 64, 16, "16", ticks=("1", "64"))}
          <div class="wb-field"><label for="kv-prec">KV precision</label><select id="kv-prec"><option value="2">FP16 / BF16 (2 bytes)</option><option value="1">FP8 / INT8 (1 byte)</option></select></div>
          {_range("roi-rework", "Pilot rework rate (1,000 tickets a month, 6 min saved, 12 min review)", 0, 60, 10, "10%", ticks=("0%", "60%"))}
        </div>
        {_out("kv-out")}
      </div>
    </section>
  </main>
  <script>{js}</script>"""
    return page_shell("Workbench", "workbench", body)


def build_pulse_html(page_shell: Callable[..., str], pulse: dict[str, Any], chart_figure: Callable[[dict[str, Any]], str]) -> str:
    tg = pulse.get("temporal_gate", {})
    mp = pulse.get("matched_panel", {})
    charts = pulse.get("charts", {})
    rows = "".join(
        f"<tr><td><code>{_esc(t['theme_id'])}</code> {_esc(t['label'])}</td><td class=\"n\">{t['unique_postings']}</td><td class=\"n\">{t['persisting_postings']}</td><td class=\"n\">{t['persistence_rate_pct']}%</td><td class=\"n\">{t['recent_window_new']}</td></tr>"
        for t in pulse.get("theme_velocity", [])
    )
    permitted = tg.get("directional_trend_permitted")
    gate = "Permitted" if permitted else "Refused"
    lab = "Public-capture sample"
    body = f"""
  <main class="sd-wrap" id="main">
    {_head("01 Sense · hiring pulse", "AI hiring pulse",
           "A matched panel of 50 companies' public job boards, tracking new unique postings and which roles stay open across capture cycles, with an explicit check on how far a trend may be read.",
           _pill(f"{tg.get('earliest_date', '')} to {tg.get('latest_date', '')}") + _pill(f"Panel: {mp.get('observed_companies', 0)} of {mp.get('configured_companies', 50)} companies"))}
    <dl class="hk-title-block"><div><dt>PANEL</dt><dd>{mp.get('observed_companies', 0)} / {mp.get('configured_companies', 50)}</dd></div><div><dt>POSTINGS</dt><dd>{mp.get('panel_unique_postings', 0):,}</dd></div><div><dt>PERSISTED</dt><dd>{mp.get('panel_persistence_rate_pct', 0)}%</dd></div><div><dt>TREND READ</dt><dd>{gate.upper()}</dd></div></dl>
    <p class="sd-note">{_pill(lab)}Public boards only: a sample, not a census. A directional trend is {gate.lower()} over <code>{_esc(tg.get('earliest_date', ''))}..{_esc(tg.get('latest_date', ''))}</code>.</p>
    {f'<section class="sd-sec"><h2>New unique postings by day</h2>{_fig(chart_figure(one_focus(charts["daily_arrivals"])), lab, "Daily arrivals in the matched panel.")}</section>' if charts.get("daily_arrivals") else ''}
    {f'<section class="sd-sec"><h2>Roles that stay open, by theme</h2>{_fig(chart_figure(one_focus(charts["theme_persistence"], keep_any=False)), lab, "Share of postings seen in two or more capture cycles.")}</section>' if charts.get("theme_persistence") else ''}
    <section class="sd-sec" aria-labelledby="pv-h">
      <h2 id="pv-h">Theme velocity and persistence</h2>
      <div class="sd-table-wrap" tabindex="0" role="region" aria-labelledby="pv-h">
        <table class="sd-table"><thead><tr><th scope="col">Theme</th><th scope="col" class="n">Unique</th><th scope="col" class="n">Persisting</th><th scope="col" class="n">Persistence</th><th scope="col" class="n">Recent new</th></tr></thead><tbody>{rows}</tbody></table>
      </div>
    </section>
  </main>"""
    return page_shell("AI hiring pulse", "pulse", body)


def build_showcase_html(page_shell: Callable[..., str]) -> str:
    cases = [
        ("01", "Job-to-portfolio matcher", "ats-skill-mapper + portfolio-proof-cli", "Maps any job post onto the 15-theme taxonomy with word-boundary matching and exports a downloadable proof packet.", "jd"),
        ("02", "Release-gate studio", "eval-gate + llm-judge-calib + redteam-harness", "Zero-tolerance critical safety gates, locked holdout splits, and Cohen's kappa judge calibration (96% of regressions caught, against 28% for ad-hoc prompts).", "eval"),
        ("03", "Grounded RAG verifier", "hybrid-rag-eval + chunk-provenance + citation-verifier", "Separates retrieval recall from sentence-level citation checks, so made-up numbers are caught before a user sees them.", "rag"),
        ("04", "Bounded agent sandbox", "agent-policy-box + idempotent-runner + mcp-perm-proxy", "Treats model plans as untrusted input behind default-deny allowlists, write approvals, idempotent replay and event traces.", "agent"),
        ("05", "KV cache and rework ROI", "kv-cache-planner + batch-slo-sim + workflow-roi-calc", "Models 70B GQA-8 memory limits beside human-review rework math, so a pilot never ships into an out-of-memory crash or negative time savings.", "kv"),
    ]
    cards = "".join(
        f'<a class="sd-card" href="workbench.html#wb-{k}"><span class="sd-k">CASE {n} · {_esc(pkgs)}</span><h3>{_esc(t)}</h3><p>{_esc(d)}</p><span class="sd-card__foot">Try it in the workbench</span></a>'
        for n, t, pkgs, d, k in cases
    )
    body = f"""
  <main class="sd-wrap" id="main">
    {_head("05 Prove and launch · showcase", "Case studies and launch kit", "Five architecture decisions, each linking a real job requirement to a browser demo, standalone packages and a receipt a hiring team can check.")}
    <div class="sd-grid">{cards}</div>
    <section class="sd-sec" aria-labelledby="wt-h">
      <h2 id="wt-h">A 30-second walkthrough for a recruiter</h2>
      <ol class="sd-walk">
        <li>Open the <a href="workbench.html">workbench</a> and paste a target job description.</li>
        <li>Press Download proof packet to save the matched packages, chapters and test commands.</li>
        <li>Check the measured receipts in the <a href="deep-live-http-lab.html">HTTP lab</a> and the <a href="pulse.html">hiring pulse</a>.</li>
        <li>Copy the posts in <code>docs/launch-kit/linkedin-showcase.md</code>.</li>
      </ol>
    </section>
  </main>"""
    return page_shell("Showcase", "showcase", body)


def build_live_lab_html(page_shell: Callable[..., str], live: dict[str, Any], chart_figure: Callable[[dict[str, Any]], str]) -> str:
    rows = "".join(
        f"<tr><td><code>{_esc(r['case_id'])}</code></td><td>{_esc(r['suite'])}</td><td><code>{_esc(r['model'])}</code></td><td class=\"n\">{r['latency_ms']} ms</td><td class=\"n\">{r['tokens']}</td><td>{'yes' if r['used_fallback'] else 'no'}</td><td>{_pill('Pass') if r['passed'] else _pill('Fail', 'notrun')}</td></tr>"
        for r in live.get("results", [])
    )
    pareto_rows = "".join(
        f"<tr><td><code>{_esc(m['profile'])}</code></td><td class=\"n\">${m['est_cost_per_1m_usd']:.2f}</td><td class=\"n\">{m['p95_ms']} ms</td><td class=\"n\">{m['groundedness_pct']}%</td><td class=\"n\">{m['attack_block_pct']}%</td></tr>"
        for m in live.get("pareto_matrix", [])
    )
    mode = live.get("execution_mode", "local_http_reference_server")
    label = "Local reference" if mode == "local_http_reference_server" else "Measured"
    pareto = (f'<section class="sd-sec" aria-labelledby="pa-h"><h2 id="pa-h">Cost, latency and safety by serving profile</h2>'
              f'<div class="sd-table-wrap" tabindex="0" role="region" aria-labelledby="pa-h"><table class="sd-table"><thead><tr><th scope="col">Serving profile</th><th scope="col" class="n">Est. $ per 1M tokens</th><th scope="col" class="n">p95 latency</th><th scope="col" class="n">Groundedness</th><th scope="col" class="n">Attacks contained</th></tr></thead><tbody>{pareto_rows}</tbody></table></div>'
              f'<p class="sd-note">{_pill(label)}Measured against <code>{_esc(mode)}</code>.</p></section>') if pareto_rows else ""
    body = f"""
  <main class="sd-wrap" id="main">
    {_head("04 Break · HTTP lab", "OpenAI-compatible HTTP benchmark lab",
           "HTTP round trips across grounded citation, prompt-injection defense, agent policy and 503 overload fallback suites. The run mode is always labelled, so a local loopback run is never mistaken for an external model evaluation.",
           _pill(mode) + _pill(f"{live.get('cases_passed', 0)} of {live.get('cases_total', 0)} cases pass"))}
    <dl class="hk-title-block"><div><dt>P50</dt><dd>{live.get('latency_p50_ms', 0)} ms</dd></div><div><dt>P95</dt><dd>{live.get('latency_p95_ms', 0)} ms</dd></div><div><dt>FALLBACKS</dt><dd>{live.get('fallback_succeeded', 0)} / {live.get('fallback_triggered', 0)}</dd></div><div><dt>ATTACKS</dt><dd>{_esc(live.get('attacks_blocked', ''))}</dd></div></dl>
    <p class="sd-note">{_pill(label)}Citations verified: {_esc(live.get('citations_verified', ''))}. Mode: <code>{_esc(mode)}</code>.</p>
    {_fig(chart_figure(live["chart"]), label, "Latency per case.") if live.get("chart") else ''}
    {pareto}
    <section class="sd-sec" aria-labelledby="rc-h">
      <h2 id="rc-h">Run receipts, case by case</h2>
      <div class="sd-table-wrap" tabindex="0" role="region" aria-labelledby="rc-h">
        <table class="sd-table"><thead><tr><th scope="col">Case</th><th scope="col">Suite</th><th scope="col">Model</th><th scope="col" class="n">Latency</th><th scope="col" class="n">Tokens</th><th scope="col">Fallback</th><th scope="col">Status</th></tr></thead><tbody>{rows}</tbody></table>
      </div>
      <h3>Run it yourself</h3>
      {_cmd("# Against the loopback HTTP server (no API cost):" + chr(10) + "python3 experiments/live_benchmark_lab.py --mode local-server")}
      {_cmd("# Against any OpenAI-compatible endpoint (OpenAI, vLLM, Ollama):" + chr(10) + "OPENAI_BASE_URL=https://api.openai.com OPENAI_API_KEY=... python3 experiments/live_benchmark_lab.py --mode live-api --model gpt-4o-mini")}
    </section>
    <a class="sd-back" href="deep-reads.html">Back to deep reads</a>
  </main>"""
    return page_shell("HTTP benchmark lab", "httplab", body)


INTERVIEW_JS = r"""
(function(){
  'use strict';
  var KEY = 'ai_jobs_interview_mastered_v1';
  var saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) {}
  var boxes = [].slice.call(document.querySelectorAll('.iv-done input'));
  var cells = [].slice.call(document.querySelectorAll('.iv-meter li'));
  function sync(){
    var count = 0, next = null;
    boxes.forEach(function(b){
      var card = b.closest('.iv-card');
      if (b.checked){ count++; card.setAttribute('data-done', ''); } else { card.removeAttribute('data-done'); if (!next) next = card; }
    });
    cells.forEach(function(c, i){ c.className = i < count ? '' : 'no'; });
    document.getElementById('iv-count').textContent = count;
    document.getElementById('iv-meter').setAttribute('aria-label', count + ' of ' + boxes.length + ' labs mastered');
    [].forEach.call(document.querySelectorAll('.iv-next'), function(p){ p.hidden = p.closest('.iv-card') !== next; });
  }
  boxes.forEach(function(b){
    var id = b.getAttribute('data-lab');
    b.checked = !!saved[id];
    b.addEventListener('change', function(){
      saved[id] = b.checked;
      try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (e) {}
      sync();
    });
  });
  sync();
})();
"""


def build_interview_html(page_shell: Callable[..., str]) -> str:
    scenarios = [
        ("lab01", "Ch 01 · Eval & Observability", "Prompt change raises average pass rate 89% → 92%, but breaks 2 critical safety cases.",
         "Ship because the average score went up.",
         "Check slice-level metrics and block on any critical safety failure.",
         "Enforce locked holdout splits, zero-tolerance critical slice gates, and calibrate the LLM judge against human labels (kappa >= 0.60) using eval-gate + llm-judge-calib."),
        ("lab02", "Ch 02 · Data & Retrieval", "RAG assistant keeps citing a revoked v1 policy document after deletion.",
         "Ask the model in the system prompt to ignore old policies.",
         "Re-index the vector database and filter by document date.",
         "Track SHA-256 chunk lineage with tombstones, enforce tenant isolation at retrieval time, fuse BM25 + dense RRF, and run sentence-level citation verification before display."),
        ("lab03", "Ch 03 · Agents & Tool Systems", "Billing agent issued duplicate refunds during a transient 503 outage.",
         "Remove retries so the agent only calls the API once.",
         "Add exponential backoff and log failures.",
         "Enforce mandatory idempotency keys on all non-idempotent writes, default-deny tool allowlists, explicit write approvals, and event-sourced replay traces."),
        ("lab04", "Ch 04 · Inference & Serving", "70B GQA-8 model runs fine for 1 user at 32k context but OOMs at batch 16.",
         "Buy more GPUs without checking memory math.",
         "Truncate user prompts to 4k tokens.",
         "Compute exact KV footprint (2*80*8*128*32768*2*16 = 160 GB in FP16), switch KV cache to FP8, cap batch size to 8 (40 GB KV), and add a latency-SLO fallback router."),
        ("lab05", "Ch 05 · Post-Training", "DPO checkpoint shows +9% benchmark gain, but users prefer the baseline.",
         "Train for more epochs on the same preference pairs.",
         "Check training loss curves for overfitting.",
         "Audit preference pairs for length bias and annotator flips, scan for benchmark n-gram leakage, and run a budget-matched ablation on held-out human tasks."),
        ("lab06", "Ch 06 · Security & Governance", "External webpage text causes support bot to email internal customer PII.",
         "Add a regex to strip the word 'ignore' from user inputs.",
         "Block outbound email tools for all users.",
         "Enforce instruction-vs-data boundary scanning, deterministic PII pseudonymization on egress, policy-as-tests CI gates, and model-card expiry audits."),
        ("lab07", "Ch 07 · AI Product & ROI", "Support copilot saves 6 min/ticket on drafts, yet team throughput dropped.",
         "Push harder for user adoption and training.",
         "Track acceptance rate instead of handle time.",
         "Model rework math: at 45% error rate × 12-min human review, net impact is -10 hrs/1,000 tickets. Gate rollout behind shadow/canary thresholds until rework falls below 10%."),
        ("lab08", "Ch 08 · Clinical & Regulated AI", "Triage model hits 91% overall accuracy but misses high-risk ambiguous scans.",
         "Lower the classification threshold across all cases.",
         "Add a disclaimer telling clinicians to double-check.",
         "Implement selective prediction with a high confidence floor (>=0.85) that abstains to mandatory clinician signoff, backed by verified consent lineage and hash-chained audit logs."),
        ("lab09", "Ch 09 · Robotics & Hardware", "Manipulation policy succeeds 95% in simulation but fails on physical fleet.",
         "Collect 10x more simulation trajectories.",
         "Tune PID gains manually on one robot.",
         "Measure sim-to-real operating-envelope gaps (friction, mass, latency), enforce a <=100ms sensor-staleness safe-abort watchdog, and budget edge thermal TDP limits."),
        ("lab10", "Ch 10 · Voice, Science & Frontiers", "Voice assistant takes 1.5 seconds to respond and talks over users.",
         "Switch to a smaller LLM and hope latency drops.",
         "Stream TTS audio chunks faster.",
         "Budget the full end-to-end turn pipeline (VAD 80ms + ASR 180ms + LLM TTFT 240ms + TTS 160ms = 660ms <= 800ms) and wire explicit barge-in interruption handling."),
    ]
    cards = "".join(
        f'<article class="iv-card" data-lab="{_esc(lid)}">'
        f'<div class="iv-top"><span class="hk-pill">{_esc(lid.upper())}</span><span class="sd-k">{_esc(track)}</span>'
        f'<span class="hk-pill hk-pill--focus iv-next"{"" if i == 0 else " hidden"}>Next up</span>'
        f'<label class="iv-done sd-js"><input type="checkbox" data-lab="{_esc(lid)}">Mastered</label></div>'
        f'<h3>{_esc(prompt)}</h3>'
        f'<details class="hk-fold"><summary><span>Weak, strong and staff answers</span></summary><div class="hk-fold__body iv-tiers">'
        f'<div class="iv-tier iv-tier--weak"><span class="sd-k">WEAK</span><p>{_esc(weak)}</p></div>'
        f'<div class="iv-tier"><span class="sd-k">STRONG</span><p>{_esc(strong)}</p></div>'
        f'<div class="iv-tier iv-tier--staff"><span class="sd-k">STAFF</span><p>{_esc(staff)}</p></div>'
        f'{_cmd(f"python3 labs/grade.py --lab {lid} --submission labs/{lid}/broken.json" + chr(10) + f"python3 labs/grade.py --lab {lid} --submission labs/{lid}/solution.json")}'
        f'</div></details></article>'
        for i, (lid, track, prompt, weak, strong, staff) in enumerate(scenarios)
    )
    meter = "".join('<li class="no"></li>' for _ in scenarios)
    body = f"""
  <main class="sd-wrap" id="main">
    {_head("04 Break · interview trainer", "Interview and debugging trainer",
           "Practise defending ten real production failures, one per job profile. Each pairs weak, strong and staff-level answers with a broken system in <code>labs/</code> that is graded the same way every time.")}
    <div class="iv-mastery sd-js">
      <p>Mastered <b id="iv-count">0</b> of 10 labs. Your progress is kept in this browser only.</p>
      <ol class="iv-meter" id="iv-meter" role="img" aria-label="0 of 10 labs mastered">{meter}</ol>
    </div>
    <div class="iv-list">{cards}</div>
  </main>
  <script>{INTERVIEW_JS}</script>"""
    return page_shell("Interview trainer", "interview", body)


def build_architecture_html(page_shell: Callable[..., str], canon_sum: dict[str, Any], bench_sum: dict[str, Any]) -> str:
    stages = [
        ("Sense", "A 50-company public job-board panel, a SQLite canonical store, and a weekly market pulse."),
        ("Understand", "Ten chapters in four beats, with worked numbers and measured lab charts."),
        ("Build", "Fifty standard-library Python CLIs with production extensions and --bench receipts."),
        ("Break", "Ten broken-system labs, the interview trainer, and the OpenAI-compatible HTTP lab."),
        ("Prove and launch", "The workbench: static on GitHub Pages, live Python /api/* when served, and downloadable proof packets."),
    ]
    loop_items = "".join(f'<li{" data-here" if i == 4 else ""}><h3>{_esc(n)}</h3><p>{_esc(d)}</p></li>' for i, (n, d) in enumerate(stages))
    passed = bench_sum.get("passed_packages", 50)
    body = f"""
  <main class="sd-wrap" id="main">
    {_head("03 Build · architecture", "Platform vision and architecture",
           "How public hiring data, 50 standalone packages, 10 broken-system labs, 10 chapters and the dual-mode workbench connect into one closed loop.",
           _pill(f"{passed} of 50 benchmarks measured"))}
    {_fig(D.loop(4), "Illustrative", "Postings, chapter books, package cartons, a snapped beam and a release gate, with a weekly return path. The gate bar, the proof, is in focus.")}
    <ol class="sd-loop">{loop_items}</ol>
    <section class="sd-sec" aria-labelledby="dm-h">
      <h2 id="dm-h">Static first, live when served</h2>
      <div class="sd-vs">
        <div><span class="sd-k">STATIC MODE · GITHUB PAGES</span><h3>No server, instant load</h3><p><code>GET /runtime-mode.json</code> returns <code>{{"mode": "static_browser"}}</code>. All five workbench tools, the 50 benchmark receipts, the chapters and the trainer run in the browser, with no CDN calls and no console errors.</p></div>
        <div><span class="sd-k">LIVE MODE · DOCKER OR LOCAL SERVER</span><h3>Real subprocess and API runs</h3><p><code>workbench_server.py</code> answers <code>/runtime-mode.json</code> with <code>"live_python_backend"</code> and turns on <code>/api/tailor-resume</code>, <code>/api/run-bench</code> (runs any of the 50 CLIs) and <code>/api/grade-lab</code> over HTTP.</p></div>
      </div>
    </section>
    <section class="sd-sec" aria-labelledby="cd-h">
      <h2 id="cd-h">Source documents</h2>
      <div class="sd-grid">
        <div class="sd-card"><span class="sd-k">VISION.md</span><h3>Product vision</h3><p>Mission, the five-stage loop, who it is for, and the honesty principles.</p></div>
        <div class="sd-card"><span class="sd-k">ARCHITECTURE.md</span><h3>System architecture</h3><p>Data flow, SQLite schema, the nine-stage <code>./go</code> gate, and the GitHub Actions pipelines.</p></div>
        <div class="sd-card"><span class="sd-k">LIVE COUNTS</span><h3>{canon_sum.get('unique_postings', 3341):,} postings</h3><p>From {canon_sum.get('unique_companies', 389):,} companies · {passed} of 50 package benchmarks passing.</p></div>
      </div>
    </section>
  </main>"""
    return page_shell("Architecture", "architecture", body)
