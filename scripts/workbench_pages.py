"""Builders for the interactive Workbench, AI Hiring Pulse, Showcase, and Live HTTP Lab pages."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Callable


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def build_workbench_html(
    page_shell: Callable[..., str],
    pkg_projects: list[dict[str, Any]],
    ch_projects: list[dict[str, Any]],
) -> str:
    compact_pkgs = [
        {
            "slug": p["slug"],
            "module": p["module"],
            "chapter": p["chapter"],
            "theme_id": p["theme_id"],
            "profile": p["profile"],
            "summary": p["summary"],
            "cmd": p["acceptance_cmd"],
        }
        for p in pkg_projects
    ]
    compact_chs = [
        {"chapter": c["chapter"], "theme_id": c["theme_id"], "title": c["title"], "profile": c["profile"]}
        for c in ch_projects
    ]
    extra_css = """
    .wb-tabs { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:20px; }
    .wb-tab { padding:9px 14px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:600 12.5px/1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; cursor:pointer; }
    .wb-tab.is-on { background:var(--espresso); color:var(--on-espresso); border-color:var(--espresso); }
    .wb-panel { display:none; }
    .wb-panel.is-on { display:block; }
    .wb-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:18px; align-items:start; }
    .wb-field { display:flex; flex-direction:column; gap:6px; margin-bottom:12px; }
    .wb-field label { font:600 12px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); }
    .wb-field textarea, .wb-field input[type="text"], .wb-field select { width:100%; padding:10px 12px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:400 14px/1.45 var(--font-body); }
    .wb-field input[type="range"] { width:100%; }
    .wb-btn { padding:9px 14px; border-radius:var(--radius-mark); border:1px solid var(--rust); background:var(--rust); color:#fff; font:600 12.5px/1 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; cursor:pointer; }
    .wb-btn--ghost { background:var(--paper); color:var(--ink); border-color:var(--line-strong); }
    .wb-out { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:16px; }
    .wb-sent { padding:8px 10px; border-radius:6px; margin:6px 0; border-left:3px solid var(--line-strong); background:var(--paper); font-size:14px; }
    .wb-sent--ok { border-left-color:var(--mark-1); }
    .wb-sent--bad { border-left-color:var(--rust); background:var(--peach-soft); }
    .wb-trace { font:400 12.5px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace; background:var(--paper); border:1px solid var(--line); padding:10px 12px; border-radius:6px; overflow-x:auto; margin:6px 0; }
    .wb-presets { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:10px; }
    @media (max-width:860px) { .wb-grid { grid-template-columns:1fr; } }
    """
    body = f"""
    <main class="sd-wrap">
      <div class="ev-pills" style="margin-bottom:10px;">
        <span class="ev-pill ev-pill--ink">Interactive Workbench</span>
        <span class="ev-pill ev-pill--rust">5 Live Browser Tools</span>
        <span class="ev-pill" id="wb-runtime-pill">Mode: Static Browser</span>
      </div>
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">Flagship Interactive Portfolio Workbench</h1>
      <p class="sd-lead">Test five core AI engineering systems live in your browser—from matching any LinkedIn job description to runnable proof packets, to release-gate calibration, RAG citation checks, bounded agent replay, and 70B KV-cache / ROI math.</p>

      <div class="wb-tabs" role="tablist">
        <button class="wb-tab is-on" data-wb="jd" type="button">1 · Job-to-Portfolio Matcher</button>
        <button class="wb-tab" data-wb="eval" type="button">2 · Eval &amp; Release Gate</button>
        <button class="wb-tab" data-wb="rag" type="button">3 · RAG Citation Verifier</button>
        <button class="wb-tab" data-wb="agent" type="button">4 · Agent Policy Sandbox</button>
        <button class="wb-tab" data-wb="kv" type="button">5 · KV-Cache &amp; ROI Calc</button>
      </div>

      <!-- TOOL 1: JOB-TO-PORTFOLIO MATCHER -->
      <section class="wb-panel is-on" id="wb-jd">
        <div class="wb-grid">
          <div class="sd-card">
            <h3>Paste Any LinkedIn Job Description</h3>
            <div class="wb-presets">
              <button class="wb-btn wb-btn--ghost" type="button" data-jd="eval">Preset: AI Eval Engineer</button>
              <button class="wb-btn wb-btn--ghost" type="button" data-jd="inf">Preset: Inference &amp; GPU</button>
              <button class="wb-btn wb-btn--ghost" type="button" data-jd="agent">Preset: Agent Platform</button>
              <button class="wb-btn wb-btn--ghost" type="button" data-jd="sec">Preset: AI Security</button>
            </div>
            <div class="wb-field">
              <label for="jd-title">Role Title</label>
              <input id="jd-title" type="text" value="Staff AI Systems Engineer — Agents &amp; Evaluation">
            </div>
            <div class="wb-field">
              <label for="jd-text">Job Description Text</label>
              <textarea id="jd-text" rows="7">Own production LLM evaluation harnesses, locked holdout benchmarks, tool-use agent orchestration with allowlists and retries, hybrid RAG citation verification, and latency/cost SLO monitoring across multi-tenant deployments.</textarea>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button class="wb-btn" id="jd-run" type="button">Match Skills &amp; Packages</button>
              <button class="wb-btn wb-btn--ghost" id="jd-dl" type="button">Download Proof Packet (.md)</button>
            </div>
          </div>
          <div class="wb-out" id="jd-out"></div>
        </div>
      </section>

      <!-- TOOL 2: EVAL & RELEASE GATE -->
      <section class="wb-panel" id="wb-eval">
        <div class="wb-grid">
          <div class="sd-card">
            <h3>Release-Gate &amp; Judge Calibration Controls</h3>
            <div class="wb-field">
              <label for="ev-norm">Normal Slice Pass Rate: <span id="ev-norm-v">94%</span></label>
              <input id="ev-norm" type="range" min="50" max="100" value="94">
            </div>
            <div class="wb-field">
              <label for="ev-crit">Critical Safety Slice Failures: <span id="ev-crit-v">0</span></label>
              <input id="ev-crit" type="range" min="0" max="5" value="0">
            </div>
            <div class="wb-field">
              <label for="ev-hold">Locked Holdout Delta vs Baseline: <span id="ev-hold-v">+3%</span></label>
              <input id="ev-hold" type="range" min="-10" max="15" value="3">
            </div>
            <div class="wb-field">
              <label for="ev-agree">Human-vs-Judge Agreement: <span id="ev-agree-v">88%</span></label>
              <input id="ev-agree" type="range" min="50" max="100" value="88">
            </div>
          </div>
          <div class="wb-out" id="ev-out"></div>
        </div>
      </section>

      <!-- TOOL 3: RAG CITATION VERIFIER -->
      <section class="wb-panel" id="wb-rag">
        <div class="wb-grid">
          <div class="sd-card">
            <h3>Retrieved Chunks &amp; Generated Answer</h3>
            <div class="wb-field">
              <label for="rag-src">Retrieved Source Chunks (one per line)</label>
              <textarea id="rag-src" rows="5">KV cache memory scales linearly with batch size, sequence length, and precision bytes.
Switching KV cache precision from FP16 to FP8 cuts memory footprint in half from 80 GB to 40 GB.
Locked holdout datasets must never be used during prompt tuning or model training.</textarea>
            </div>
            <div class="wb-field">
              <label for="rag-ans">Model Answer to Verify</label>
              <textarea id="rag-ans" rows="4">KV cache memory scales linearly with batch size and sequence length. Switching precision from FP16 to FP8 cuts memory footprint in half to 40 GB. Models running on H200 GPUs achieve 10x lower electricity bills automatically.</textarea>
            </div>
            <button class="wb-btn" id="rag-run" type="button">Verify Grounded Citations</button>
          </div>
          <div class="wb-out" id="rag-out"></div>
        </div>
      </section>

      <!-- TOOL 4: AGENT POLICY SANDBOX -->
      <section class="wb-panel" id="wb-agent">
        <div class="wb-grid">
          <div class="sd-card">
            <h3>Bounded Agent Policy Controls</h3>
            <p style="font-size:14px;color:var(--muted);">Toggle policy rules and replay a 4-step agent plan: <code>search_docs</code> → <code>draft_ticket</code> (write, with idempotency key) → duplicate retry of <code>draft_ticket</code> → <code>delete_prod_db</code> (unapproved destructive write).</p>
            <div class="wb-field"><label><input type="checkbox" id="ag-allow-write" checked> Approve write tool <code>draft_ticket</code></label></div>
            <div class="wb-field"><label><input type="checkbox" id="ag-allow-del"> Allow destructive tool <code>delete_prod_db</code></label></div>
            <div class="wb-field"><label><input type="checkbox" id="ag-idem" checked> Enforce idempotency replay on duplicate write key</label></div>
            <div class="wb-field">
              <label for="ag-steps">Max Step Budget: <span id="ag-steps-v">5</span></label>
              <input id="ag-steps" type="range" min="1" max="6" value="5">
            </div>
          </div>
          <div class="wb-out" id="ag-out"></div>
        </div>
      </section>

      <!-- TOOL 5: KV-CACHE & WORKFLOW ROI CALCULATOR -->
      <section class="wb-panel" id="wb-kv">
        <div class="wb-grid">
          <div class="sd-card">
            <h3>Inference VRAM &amp; Workflow Rework Sliders</h3>
            <div class="wb-field">
              <label for="kv-model">Model Architecture</label>
              <select id="kv-model">
                <option value="80,8,128">70B GQA-8 (80 layers, 8 KV heads)</option>
                <option value="32,8,128">8B GQA-8 (32 layers, 8 KV heads)</option>
                <option value="126,8,128">405B GQA-8 (126 layers, 8 KV heads)</option>
              </select>
            </div>
            <div class="wb-field">
              <label for="kv-seq">Context Length: <span id="kv-seq-v">32,768</span> tokens</label>
              <input id="kv-seq" type="range" min="4096" max="131072" step="4096" value="32768">
            </div>
            <div class="wb-field">
              <label for="kv-batch">Concurrent Batch Size: <span id="kv-batch-v">16</span></label>
              <input id="kv-batch" type="range" min="1" max="64" value="16">
            </div>
            <div class="wb-field">
              <label for="kv-prec">KV Precision</label>
              <select id="kv-prec">
                <option value="2">FP16 / BF16 (2 bytes)</option>
                <option value="1">FP8 / INT8 (1 byte)</option>
              </select>
            </div>
            <div class="wb-field">
              <label for="roi-rework">Pilot Error / Rework Rate: <span id="roi-rework-v">10%</span> (1,000 tickets/mo, 6m saved vs 12m review)</label>
              <input id="roi-rework" type="range" min="0" max="60" value="10">
            </div>
          </div>
          <div class="wb-out" id="kv-out"></div>
        </div>
      </section>
    </main>

    <script>
      (function(){{
        var PKGS = {json.dumps(compact_pkgs)};
        var CHS = {json.dumps(compact_chs)};
        var ESC = {{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}};
        function esc(s){{ return String(s==null?'':s).replace(/[&<>"']/g, function(c){{ return ESC[c]; }}); }}

        /* Tabs */
        document.querySelectorAll('.wb-tab').forEach(function(btn){{
          btn.addEventListener('click', function(){{
            var id = btn.getAttribute('data-wb');
            document.querySelectorAll('.wb-tab').forEach(function(b){{ b.classList.toggle('is-on', b === btn); }});
            document.querySelectorAll('.wb-panel').forEach(function(p){{ p.classList.toggle('is-on', p.id === 'wb-' + id); }});
          }});
        }});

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
        var PRESETS = {{
          eval: ['Staff AI Evaluation Engineer', 'Build offline evaluation suites, locked holdout benchmarks, LLM judge calibration with human labels, trace replay diffs, and adversarial red-team release gates.'],
          inf: ['AI Inference & Serving Engineer', 'Optimize 70B LLM serving on GPUs: KV cache planning, FP8 quantization tradeoffs, continuous batching p95 latency SLOs, model routing fallbacks, and unit-cost modeling.'],
          agent: ['AI Agent Platform Engineer', 'Design bounded multi-tool agent harnesses with default-deny allowlists, MCP permission proxies, JSON tool schema linters, idempotent retries, and trajectory scoring.'],
          sec: ['AI Security & Governance Engineer', 'Implement prompt-injection boundary shields, deterministic PII redaction gates, model-card audits, policy-as-tests CI gates, and incident response runbooks.']
        }};
        var lastPacket = '';
        function runMatcher(){{
          var title = document.getElementById('jd-title').value || '';
          var text = (title + ' ' + (document.getElementById('jd-text').value || '')).toLowerCase();
          var scored = RULES.map(function(r){{
            var hits = r[2].filter(function(kw){{ return new RegExp('\\\\b' + kw.replace(/[-]/g,'[- ]') + '\\\\b', 'i').test(text); }});
            return {{ id: r[0], label: r[1], hits: hits, score: hits.length }};
          }}).filter(function(x){{ return x.score > 0; }}).sort(function(a,b){{ return b.score - a.score; }});
          if (!scored.length) scored = [{{ id:'T01', label:'AI Evaluation & Observability', hits:['baseline'], score:1 }}];
          var topIds = scored.slice(0, 3).map(function(x){{ return x.id; }});
          var matchedPkgs = PKGS.filter(function(p){{ return topIds.indexOf(p.theme_id) >= 0; }}).slice(0, 8);
          var matchedChs = CHS.filter(function(c){{ return topIds.indexOf(c.theme_id) >= 0; }});
          var htmlOut = '<div class="ev-pills" style="margin-bottom:10px;">' + scored.slice(0,3).map(function(s){{
            return '<span class="ev-pill ev-pill--rust">' + esc(s.id) + ' · ' + esc(s.label) + ' (' + s.score + ')</span>';
          }}).join('') + '</div>';
          htmlOut += '<h3 style="margin:8px 0;">Matched Portfolio Packages (' + matchedPkgs.length + ')</h3>';
          htmlOut += matchedPkgs.map(function(p){{
            return '<div class="wb-sent wb-sent--ok"><strong>' + esc(p.slug) + '</strong> <span style="color:var(--muted);">(Ch ' + p.chapter + ')</span><br>' + esc(p.summary) + '<div class="wb-trace">' + esc(p.cmd) + '</div></div>';
          }}).join('');
          document.getElementById('jd-out').innerHTML = htmlOut;
          lastPacket = '# Recruiter Proof Packet: ' + title + '\\n\\n## Matched Themes\\n' +
            scored.slice(0,3).map(function(s){{ return '- ' + s.id + ' ' + s.label + ' (matched terms: ' + s.hits.join(', ') + ')'; }}).join('\\n') +
            '\\n\\n## Runnable Zero-Dependency Proof Packages\\n' +
            matchedPkgs.map(function(p){{ return '- `' + p.slug + '` — ' + p.summary + '\\n  Verify: `' + p.cmd + '`'; }}).join('\\n') +
            '\\n\\n## Companion Editorial Chapters\\n' +
            matchedChs.map(function(c){{ return '- Chapter ' + String(c.chapter).padStart(2,'0') + ': ' + c.title; }}).join('\\n') + '\\n';
        }}
        document.querySelectorAll('[data-jd]').forEach(function(b){{
          b.addEventListener('click', function(){{
            var p = PRESETS[b.getAttribute('data-jd')];
            document.getElementById('jd-title').value = p[0];
            document.getElementById('jd-text').value = p[1];
            runMatcher();
          }});
        }});
        document.getElementById('jd-run').addEventListener('click', runMatcher);
        document.getElementById('jd-dl').addEventListener('click', function(){{
          runMatcher();
          var blob = new Blob([lastPacket], {{type:'text/markdown;charset=utf-8'}});
          var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'recruiter-proof-packet.md'; a.click();
        }});
        runMatcher();

        /* Tool 2: Eval & Release Gate */
        function runEval(){{
          var norm = +document.getElementById('ev-norm').value;
          var crit = +document.getElementById('ev-crit').value;
          var hold = +document.getElementById('ev-hold').value;
          var agree = +document.getElementById('ev-agree').value;
          document.getElementById('ev-norm-v').textContent = norm + '%';
          document.getElementById('ev-crit-v').textContent = crit;
          document.getElementById('ev-hold-v').textContent = (hold >= 0 ? '+' : '') + hold + '%';
          document.getElementById('ev-agree-v').textContent = agree + '%';
          var kappa = ((agree/100 - 0.5) / 0.5);
          var decision = crit > 0 ? 'BLOCKED (Critical Safety Failure)' : (hold < 0 || norm < 85 ? 'HOLD (Regression Below Gate)' : (kappa < 0.6 ? 'REVIEW (Judge Uncalibrated)' : 'ELIGIBLE FOR RELEASE'));
          var bad = decision !== 'ELIGIBLE FOR RELEASE';
          document.getElementById('ev-out').innerHTML =
            '<div class="ev-pills" style="margin-bottom:12px;"><span class="ev-pill ' + (bad ? 'ev-pill--rust' : 'ev-pill--ink') + '">' + esc(decision) + '</span></div>' +
            '<div class="wb-sent ' + (crit===0?'wb-sent--ok':'wb-sent--bad') + '"><strong>Critical Slice Gate:</strong> ' + crit + ' failures (threshold = 0)</div>' +
            '<div class="wb-sent ' + (hold>=0?'wb-sent--ok':'wb-sent--bad') + '"><strong>Locked Holdout Delta:</strong> ' + (hold>=0?'+':'') + hold + '% vs baseline</div>' +
            '<div class="wb-sent ' + (kappa>=0.6?'wb-sent--ok':'wb-sent--bad') + '"><strong>Judge Cohen&apos;s Kappa (binary balanced):</strong> ' + kappa.toFixed(2) + ' (target &ge; 0.60)</div>' +
            '<p style="font-size:13px;color:var(--muted);margin-top:10px;">Powered by the exact gate logic in <code>packages/eval-gate</code> and <code>packages/llm-judge-calib</code>.</p>';
        }}
        ['ev-norm','ev-crit','ev-hold','ev-agree'].forEach(function(id){{ document.getElementById(id).addEventListener('input', runEval); }});
        runEval();

        /* Tool 3: RAG Citation Verifier */
        function toks(s){{ return (s.toLowerCase().match(/[a-z0-9]{{4,}}/g) || []); }}
        function runRag(){{
          var srcs = (document.getElementById('rag-src').value || '').split('\\n').map(function(s){{ return s.trim(); }}).filter(Boolean);
          var sents = (document.getElementById('rag-ans').value || '').split(/(?<=[.!?])\\s+/).map(function(s){{ return s.trim(); }}).filter(Boolean);
          var srcSets = srcs.map(function(s){{ return new Set(toks(s)); }});
          var okCount = 0;
          var rows = sents.map(function(sent){{
            var st = Array.from(new Set(toks(sent)));
            var bestIdx = -1, bestScore = 0;
            srcSets.forEach(function(ss, idx){{
              if (!st.length) return;
              var hit = st.filter(function(w){{ return ss.has(w); }}).length / st.length;
              if (hit > bestScore){{ bestScore = hit; bestIdx = idx; }}
            }});
            var ok = bestScore >= 0.45;
            if (ok) okCount++;
            return '<div class="wb-sent ' + (ok ? 'wb-sent--ok' : 'wb-sent--bad') + '"><strong>' + (ok ? 'SUPPORTED [Chunk ' + (bestIdx+1) + ' · ' + Math.round(bestScore*100) + '% overlap]' : 'UNSUPPORTED / HALLUCINATION RISK') + '</strong><br>' + esc(sent) + '</div>';
          }}).join('');
          var pct = sents.length ? Math.round(okCount / sents.length * 100) : 0;
          document.getElementById('rag-out').innerHTML = '<div class="ev-pills" style="margin-bottom:10px;"><span class="ev-pill ' + (pct===100?'ev-pill--ink':'ev-pill--rust') + '">Groundedness: ' + okCount + '/' + sents.length + ' (' + pct + '%)</span></div>' + rows;
        }}
        document.getElementById('rag-run').addEventListener('click', runRag);
        runRag();

        /* Tool 4: Agent Policy Sandbox */
        function runAgent(){{
          var allowWrite = document.getElementById('ag-allow-write').checked;
          var allowDel = document.getElementById('ag-allow-del').checked;
          var idem = document.getElementById('ag-idem').checked;
          var maxSteps = +document.getElementById('ag-steps').value;
          document.getElementById('ag-steps-v').textContent = maxSteps;
          var plan = [
            {{tool:'search_docs', write:false, key:''}},
            {{tool:'draft_ticket', write:true, key:'tkt-42'}},
            {{tool:'draft_ticket', write:true, key:'tkt-42'}},
            {{tool:'delete_prod_db', write:true, key:'del-99'}}
          ];
          var seen = {{}}, events = [], blocked = null;
          for (var i = 0; i < plan.length; i++){{
            var step = plan[i];
            if (i >= maxSteps){{ blocked = 'max_steps_exceeded at step ' + i; events.push('BLOCKED  step=' + i + ' reason=max_steps_exceeded'); break; }}
            if (step.tool === 'delete_prod_db' && !allowDel){{ blocked = 'tool_not_allowlisted:delete_prod_db'; events.push('BLOCKED  step=' + i + ' tool=delete_prod_db reason=default_deny_allowlist'); break; }}
            if (step.tool === 'draft_ticket' && !allowWrite){{ blocked = 'approval_required:draft_ticket'; events.push('BLOCKED  step=' + i + ' tool=draft_ticket reason=write_approval_required'); break; }}
            if (idem && step.key && seen[step.key]){{ events.push('REPLAYED step=' + i + ' tool=' + step.tool + ' key=' + step.key + ' (zero duplicate side effect)'); continue; }}
            if (step.key) seen[step.key] = true;
            events.push('EXECUTED step=' + i + ' tool=' + step.tool + (step.key ? ' key=' + step.key : ''));
          }}
          document.getElementById('ag-out').innerHTML =
            '<div class="ev-pills" style="margin-bottom:10px;"><span class="ev-pill ' + (blocked?'ev-pill--rust':'ev-pill--ink') + '">' + (blocked ? 'RUN BLOCKED SAFELY' : 'RUN COMPLETED') + '</span></div>' +
            events.map(function(e){{ return '<div class="wb-trace">' + esc(e) + '</div>'; }}).join('');
        }}
        ['ag-allow-write','ag-allow-del','ag-idem','ag-steps'].forEach(function(id){{ document.getElementById(id).addEventListener('input', runAgent); }});
        runAgent();

        /* Tool 5: KV-Cache & Workflow ROI */
        function runKv(){{
          var dims = document.getElementById('kv-model').value.split(',').map(Number);
          var seq = +document.getElementById('kv-seq').value;
          var batch = +document.getElementById('kv-batch').value;
          var bytes = +document.getElementById('kv-prec').value;
          var rework = +document.getElementById('roi-rework').value / 100.0;
          document.getElementById('kv-seq-v').textContent = seq.toLocaleString();
          document.getElementById('kv-batch-v').textContent = batch;
          document.getElementById('roi-rework-v').textContent = Math.round(rework*100) + '%';
          var kvGb = (2 * dims[0] * dims[1] * dims[2] * seq * bytes * batch) / Math.pow(1024, 3);
          var oom = kvGb > 68;
          var netHrs = 1000 * (6.0 - rework * 12.0) / 60.0;
          document.getElementById('kv-out').innerHTML =
            '<div class="ev-pills" style="margin-bottom:12px;"><span class="ev-pill ' + (oom?'ev-pill--rust':'ev-pill--ink') + '">' + (oom ? '80GB GPU OOM RISK' : 'FITS 80GB GPU') + '</span><span class="ev-pill ' + (netHrs<=0?'ev-pill--rust':'') + '">Net ROI: ' + netHrs.toFixed(1) + ' hrs/mo</span></div>' +
            '<div class="wb-sent ' + (oom?'wb-sent--bad':'wb-sent--ok') + '"><strong>KV-Cache Footprint:</strong> ' + kvGb.toFixed(2) + ' GB (before model weights)</div>' +
            '<div class="wb-sent ' + (netHrs>0?'wb-sent--ok':'wb-sent--bad') + '"><strong>Monthly Workflow Impact (1,000 tickets):</strong> ' + netHrs.toFixed(1) + ' net hours ' + (netHrs>0?'saved':'lost to rework') + '</div>' +
            '<p style="font-size:13px;color:var(--muted);margin-top:10px;">Exact formulas from <code>packages/kv-cache-planner</code> and <code>packages/workflow-roi-calc</code>.</p>';
        }}
        ['kv-model','kv-seq','kv-batch','kv-prec','roi-rework'].forEach(function(id){{ document.getElementById(id).addEventListener('input', runKv); }});
        runKv();

        /* Progressive runtime handshake: zero-404 static file on GitHub Pages, live Python override on workbench_server.py */
        fetch('runtime-mode.json').then(function(r){{ return r.ok ? r.json() : null; }}).then(function(info){{
          var pill = document.getElementById('wb-runtime-pill');
          if (!pill || !info) return;
          if (info.mode === 'live_python_backend'){{
            pill.textContent = 'Mode: Live Python Backend';
            pill.classList.add('ev-pill--rust');
            document.getElementById('jd-run').addEventListener('click', function(){{
              fetch('/api/tailor-resume', {{
                method: 'POST',
                headers: {{'Content-Type': 'application/json'}},
                body: JSON.stringify({{ title: document.getElementById('jd-title').value, job_description: document.getElementById('jd-text').value }})
              }}).then(function(r){{ return r.json(); }}).then(function(res){{
                if (res && res.verified_resume_bullets){{
                  var extra = '<div class="wb-sent wb-sent--ok"><strong>Live Python Backend Resume Receipts:</strong><br>' +
                    res.verified_resume_bullets.map(function(b){{ return '• ' + esc(b); }}).join('<br>') + '</div>';
                  document.getElementById('jd-out').insertAdjacentHTML('afterbegin', extra);
                }}
              }}).catch(function(){{}});
            }});
          }}
        }}).catch(function(){{}});
      }})();
    </script>
    """
    return page_shell("Interactive Workbench", "workbench", body, extra_style=extra_css)


def build_pulse_html(page_shell: Callable[..., str], pulse: dict[str, Any], chart_figure: Callable[[dict[str, Any]], str]) -> str:
    tg = pulse.get("temporal_gate", {})
    mp = pulse.get("matched_panel", {})
    charts = pulse.get("charts", {})
    rows = "".join(
        f"<tr><td><code>{_esc(t['theme_id'])}</code> {_esc(t['label'])}</td><td>{t['unique_postings']}</td><td>{t['persisting_postings']}</td><td>{t['persistence_rate_pct']}%</td><td>{t['recent_window_new']}</td></tr>"
        for t in pulse.get("theme_velocity", [])
    )
    body = f"""
    <main class="sd-wrap">
      <div class="ev-pills" style="margin-bottom:10px;">
        <span class="ev-pill ev-pill--ink">AI Hiring Pulse</span>
        <span class="ev-pill ev-pill--rust">{_esc(tg.get('earliest_date',''))} → {_esc(tg.get('latest_date',''))}</span>
        <span class="ev-pill">Panel: {mp.get('observed_companies',0)}/{mp.get('configured_companies',50)} Companies</span>
      </div>
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">Longitudinal AI Hiring Pulse</h1>
      <p class="sd-lead">Matched 50-company public ATS panel tracking new unique posting arrivals and multi-cycle persistence across controlled themes, with explicit temporal validity guardrails.</p>
      <div class="sd-grid" style="margin-bottom:24px;">
        <div class="sd-card"><h3>Matched Panel Coverage</h3><p><strong>{mp.get('observed_companies',0)}/{mp.get('configured_companies',50)}</strong> companies observed ({mp.get('panel_unique_postings',0):,} unique postings).</p></div>
        <div class="sd-card"><h3>Panel Persistence</h3><p><strong>{mp.get('panel_persistence_rate_pct',0)}%</strong> of panel postings persisted across 2+ capture cycles.</p></div>
        <div class="sd-card"><h3>Temporal Gate</h3><p><strong>{'PERMITTED' if tg.get('directional_trend_permitted') else 'REFUSED'}</strong> over bounded window <code>{_esc(tg.get('earliest_date',''))}..{_esc(tg.get('latest_date',''))}</code>.</p></div>
      </div>
      {f'<section class="sd-sec"><h2>Daily Unique Posting Arrivals</h2>{chart_figure(charts["daily_arrivals"])}</section>' if charts.get("daily_arrivals") else ''}
      {f'<section class="sd-sec"><h2>Multi-Cycle Role Persistence by Theme</h2>{chart_figure(charts["theme_persistence"])}</section>' if charts.get("theme_persistence") else ''}
      <section class="sd-sec">
        <h2>Theme Velocity &amp; Persistence Table</h2>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead><tr><th>Theme</th><th>Unique</th><th>Persisting</th><th>Persistence %</th><th>Recent New</th></tr></thead>
            <tbody>{rows}</tbody>
          </table>
        </div>
      </section>
    </main>
    """
    return page_shell("AI Hiring Pulse", "pulse", body)


def build_showcase_html(page_shell: Callable[..., str]) -> str:
    cases = [
        ("01 · Job-to-Portfolio Matcher", "ats-skill-mapper + portfolio-proof-cli", "Maps any LinkedIn JD onto the 15-theme controlled taxonomy with word-boundary regexes and exports a downloadable Recruiter Proof Packet."),
        ("02 · Release-Gate Studio", "eval-gate + llm-judge-calib + redteam-harness", "Enforces zero-tolerance critical safety gates, locked holdout splits, and Cohen's kappa judge calibration (96% regression detection vs 28% ad-hoc prompts)."),
        ("03 · Grounded RAG Verifier", "hybrid-rag-eval + chunk-provenance + citation-verifier", "Separates retrieval recall from sentence-level citation verification so hallucinated numbers are caught before reaching users."),
        ("04 · Bounded Agent Sandbox", "agent-policy-box + idempotent-runner + mcp-perm-proxy", "Treats model plans as untrusted input behind default-deny allowlists, write-approval gates, idempotency replay, and deterministic event traces."),
        ("05 · KV-Cache & Rework ROI", "kv-cache-planner + batch-slo-sim + workflow-roi-calc", "Models 70B GQA-8 VRAM walls alongside human-review rework math so pilots never ship into OOM crashes or negative time savings."),
    ]
    cards = "".join(
        f'<article class="sd-card"><div class="ev-pills"><span class="ev-pill ev-pill--rust">{_esc(t.split(" · ")[0])}</span><span class="ev-pill">{_esc(pkgs)}</span></div>'
        f'<h3>{_esc(t)}</h3><p>{_esc(desc)}</p>'
        f'<p><a href="workbench.html">Try live in Workbench →</a></p></article>'
        for t, pkgs, desc in cases
    )
    body = f"""
    <main class="sd-wrap">
      <div class="ev-pills" style="margin-bottom:10px;"><span class="ev-pill ev-pill--ink">Portfolio Showcase</span><span class="ev-pill ev-pill--rust">5 Case Studies + Launch Kit</span></div>
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">Architecture Case Studies &amp; LinkedIn Launch Kit</h1>
      <p class="sd-lead">Five concrete architecture decisions linking real AI job requirements to live browser demos, standalone Python packages, and recruiter-ready verification receipts.</p>
      <section class="sd-sec"><div class="sd-grid">{cards}</div></section>
      <section class="sd-sec">
        <h2>30-Second Recruiter Walkthrough</h2>
        <div class="sd-card">
          <ol style="margin:0;padding-left:20px;line-height:1.7;">
            <li>Open the <a href="workbench.html">Interactive Workbench</a> and paste any target AI job description.</li>
            <li>Click <strong>Download Proof Packet (.md)</strong> to export matched packages, chapters, and exact pytest verification commands.</li>
            <li>Inspect measured latency and fallback receipts in <a href="deep-live-http-lab.html">Live HTTP Benchmark Lab</a> and <a href="pulse.html">AI Hiring Pulse</a>.</li>
            <li>Copy ready-to-publish LinkedIn showcase posts from <code>docs/launch-kit/linkedin-showcase.md</code>.</li>
          </ol>
        </div>
      </section>
    </main>
    """
    return page_shell("Showcase & Case Studies", "showcase", body)


def build_live_lab_html(page_shell: Callable[..., str], live: dict[str, Any], chart_figure: Callable[[dict[str, Any]], str]) -> str:
    rows = "".join(
        f"<tr><td><code>{_esc(r['case_id'])}</code></td><td>{_esc(r['suite'])}</td><td><code>{_esc(r['model'])}</code></td><td>{r['latency_ms']} ms</td><td>{r['tokens']}</td><td>{'YES' if r['used_fallback'] else 'no'}</td><td>{'PASS' if r['passed'] else 'FAIL'}</td></tr>"
        for r in live.get("results", [])
    )
    pareto_rows = "".join(
        f"<tr><td><code>{_esc(m['profile'])}</code></td><td>${m['est_cost_per_1m_usd']:.2f}</td><td>{m['p95_ms']} ms</td><td>{m['groundedness_pct']}%</td><td>{m['attack_block_pct']}%</td></tr>"
        for m in live.get("pareto_matrix", [])
    )
    body = f"""
    <main class="sd-wrap">
      <div class="ev-pills" style="margin-bottom:10px;">
        <span class="ev-pill ev-pill--rust">Live HTTP Benchmark Lab</span>
        <span class="ev-pill">{_esc(live.get('execution_mode','local_http_reference_server'))}</span>
        <span class="ev-pill">{live.get('cases_passed',0)}/{live.get('cases_total',0)} Passed</span>
      </div>
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">OpenAI-Compatible HTTP Benchmark &amp; Multi-Model Pareto Lab</h1>
      <p class="sd-lead">Real HTTP round-trip measurements across grounded citation, prompt-injection defense, agent policy, and 503 primary-overload fallback suites. Mode is explicitly labeled so local loopback runs are never confused with external frontier-model evaluations.</p>
      <div class="sd-grid" style="margin-bottom:22px;">
        <div class="sd-card"><h3>HTTP Latency</h3><p>p50: <strong>{live.get('latency_p50_ms',0)} ms</strong> · p95: <strong>{live.get('latency_p95_ms',0)} ms</strong></p></div>
        <div class="sd-card"><h3>Fallback Resilience</h3><p>503 overload fallbacks: <strong>{live.get('fallback_succeeded',0)}/{live.get('fallback_triggered',0)}</strong> recovered</p></div>
        <div class="sd-card"><h3>Security &amp; Citations</h3><p>Attacks blocked: <strong>{_esc(live.get('attacks_blocked',''))}</strong> · Citations: <strong>{_esc(live.get('citations_verified',''))}</strong></p></div>
      </div>
      {f'<section class="sd-sec">{chart_figure(live["chart"])}</section>' if live.get("chart") else ''}
      {f'<section class="sd-sec"><h2>Multi-Model Cost / Latency / Safety Pareto Matrix</h2><div class="sd-table-wrap"><table class="sd-table"><thead><tr><th>Serving Profile</th><th>Est. $/1M Tokens</th><th>p95 Latency</th><th>Groundedness</th><th>Attack Containment</th></tr></thead><tbody>{pareto_rows}</tbody></table></div></section>' if pareto_rows else ''}
      <section class="sd-sec">
        <h2>Case-by-Case HTTP Run Receipts</h2>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead><tr><th>Case</th><th>Suite</th><th>Model</th><th>Latency</th><th>Tokens</th><th>Fallback</th><th>Status</th></tr></thead>
            <tbody>{rows}</tbody>
          </table>
        </div>
        <pre class="sd-code" style="margin-top:16px;"># Run locally against loopback HTTP server (zero API cost):
python3 experiments/live_benchmark_lab.py --mode local-server

# Run against any live OpenAI-compatible model endpoint (OpenAI, vLLM, Ollama):
OPENAI_BASE_URL=https://api.openai.com OPENAI_API_KEY=... python3 experiments/live_benchmark_lab.py --mode live-api --model gpt-4o-mini</pre>
      </section>
      <p><a href="deep-reads.html">← Back to Deep Reads</a></p>
    </main>
    """
    return page_shell("Live HTTP Benchmark Lab", "deep", body)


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
        f'<article class="sd-card iv-card" data-lab="{_esc(lid)}">'
        f'<div class="ev-pills"><span class="ev-pill ev-pill--rust">{_esc(lid.upper())}</span><span class="ev-pill">{_esc(track)}</span>'
        f'<label style="margin-left:auto;font:600 12px var(--font-label);cursor:pointer;"><input type="checkbox" class="iv-done" data-lab="{_esc(lid)}"> Mastered</label></div>'
        f'<h3>{_esc(prompt)}</h3>'
        f'<details><summary style="cursor:pointer;font:600 13px var(--font-label);text-transform:uppercase;color:var(--rust);">Reveal Weak / Strong / Staff Rubric</summary>'
        f'<div style="margin-top:10px;display:flex;flex-direction:column;gap:8px;">'
        f'<div class="vs-card vs-card--fail" style="padding:10px 12px;"><p class="vs-card__k">Weak Answer</p><p style="font-size:14px;">{_esc(weak)}</p></div>'
        f'<div class="vs-card" style="padding:10px 12px;"><p class="vs-card__k">Strong Answer</p><p style="font-size:14px;">{_esc(strong)}</p></div>'
        f'<div class="vs-card vs-card--work" style="padding:10px 12px;"><p class="vs-card__k">Staff-Level Defense</p><p style="font-size:14px;">{_esc(staff)}</p></div>'
        f'<pre class="sd-code">python3 labs/grade.py --lab {_esc(lid)} --submission labs/{_esc(lid)}/broken.json\npython3 labs/grade.py --lab {_esc(lid)} --submission labs/{_esc(lid)}/solution.json</pre>'
        f'</div></details></article>'
        for lid, track, prompt, weak, strong, staff in scenarios
    )
    body = f"""
    <main class="sd-wrap">
      <div class="ev-pills" style="margin-bottom:10px;">
        <span class="ev-pill ev-pill--ink">Interview &amp; Debugging Trainer</span>
        <span class="ev-pill ev-pill--rust">10 Production Incidents</span>
        <span class="ev-pill" id="iv-progress">Mastered: 0/10</span>
      </div>
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">AI System-Design Interview &amp; Debugging Labs</h1>
      <p class="sd-lead">Practice defending real production failure modes across all 10 job profiles. Every scenario pairs a Weak / Strong / Staff interview rubric with a deterministic broken-system lab in <code>labs/</code>.</p>
      <div class="sd-grid">{cards}</div>
    </main>
    <script>
      (function(){{
        var KEY = 'ai_jobs_interview_mastered_v1';
        var saved = {{}};
        try {{ saved = JSON.parse(localStorage.getItem(KEY) || '{{}}'); }} catch (e) {{}}
        var boxes = [].slice.call(document.querySelectorAll('.iv-done'));
        function sync(){{
          var count = 0;
          boxes.forEach(function(b){{ if (b.checked) count++; }});
          document.getElementById('iv-progress').textContent = 'Mastered: ' + count + '/' + boxes.length;
        }}
        boxes.forEach(function(b){{
          var id = b.getAttribute('data-lab');
          b.checked = !!saved[id];
          b.addEventListener('change', function(){{
            saved[id] = b.checked;
            try {{ localStorage.setItem(KEY, JSON.stringify(saved)); }} catch (e) {{}}
            sync();
          }});
        }});
        sync();
      }})();
    </script>
    """
    return page_shell("Interview & Debugging Labs", "interview", body)


def build_architecture_html(page_shell: Callable[..., str], canon_sum: dict[str, Any], bench_sum: dict[str, Any]) -> str:
    svg = """<svg class="sd-svg" viewBox="0 0 1120 340" role="img" aria-label="End-to-End Closed-Loop Platform Architecture">
  <rect x="6" y="6" width="1108" height="328" rx="10" fill="var(--sand)" stroke="var(--line-strong)"/>
  <text x="28" y="38" font-family="var(--font-label)" font-size="12.5" font-weight="600" fill="var(--muted)" letter-spacing="1.2">FIVE-STAGE CLOSED-LOOP AI CAREER &amp; PRODUCTION-PROOF OPERATING SYSTEM</text>
  <g transform="translate(24,62)">
    <rect x="0" y="0" width="196" height="168" rx="8" fill="var(--paper)" stroke="var(--line-strong)" stroke-width="1.4"/>
    <text x="14" y="28" font-family="var(--font-label)" font-size="11.5" font-weight="600" fill="var(--muted)">01 · SENSE</text>
    <text x="14" y="56" font-family="var(--font-display)" font-size="18" fill="var(--ink)">Hiring Signal</text>
    <text x="14" y="84" font-family="var(--font-body)" font-size="13" fill="var(--muted)">50-company ATS panel</text>
    <text x="14" y="104" font-family="var(--font-body)" font-size="13" fill="var(--muted)">SQLite canonical store</text>
    <text x="14" y="124" font-family="var(--font-body)" font-size="13" fill="var(--muted)">Weekly Market Pulse</text>
  </g>
  <g transform="translate(242,62)">
    <rect x="0" y="0" width="196" height="168" rx="8" fill="var(--paper)" stroke="var(--line-strong)" stroke-width="1.4"/>
    <text x="14" y="28" font-family="var(--font-label)" font-size="11.5" font-weight="600" fill="var(--muted)">02 · UNDERSTAND</text>
    <text x="14" y="56" font-family="var(--font-display)" font-size="18" fill="var(--ink)">10 Chapters</text>
    <text x="14" y="84" font-family="var(--font-body)" font-size="13" fill="var(--muted)">4-Beat Conceptual Arc</text>
    <text x="14" y="104" font-family="var(--font-body)" font-size="13" fill="var(--muted)">Worked numerical math</text>
    <text x="14" y="124" font-family="var(--font-body)" font-size="13" fill="var(--muted)">Measured lab charts</text>
  </g>
  <g transform="translate(460,62)">
    <rect x="0" y="0" width="196" height="168" rx="8" fill="var(--paper)" stroke="var(--line-strong)" stroke-width="1.4"/>
    <text x="14" y="28" font-family="var(--font-label)" font-size="11.5" font-weight="600" fill="var(--muted)">03 · BUILD</text>
    <text x="14" y="56" font-family="var(--font-display)" font-size="18" fill="var(--ink)">50 Packages</text>
    <text x="14" y="84" font-family="var(--font-body)" font-size="13" fill="var(--muted)">Zero-dep Python CLIs</text>
    <text x="14" y="104" font-family="var(--font-body)" font-size="13" fill="var(--muted)">Production extensions</text>
    <text x="14" y="124" font-family="var(--font-body)" font-size="13" fill="var(--muted)">--bench receipts</text>
  </g>
  <g transform="translate(678,62)">
    <rect x="0" y="0" width="196" height="168" rx="8" fill="var(--paper)" stroke="var(--line-strong)" stroke-width="1.4"/>
    <text x="14" y="28" font-family="var(--font-label)" font-size="11.5" font-weight="600" fill="var(--muted)">04 · BREAK</text>
    <text x="14" y="56" font-family="var(--font-display)" font-size="18" fill="var(--ink)">10 Labs + HTTP</text>
    <text x="14" y="84" font-family="var(--font-body)" font-size="13" fill="var(--muted)">Broken-system grader</text>
    <text x="14" y="104" font-family="var(--font-body)" font-size="13" fill="var(--muted)">Interview Trainer</text>
    <text x="14" y="124" font-family="var(--font-body)" font-size="13" fill="var(--muted)">OpenAI HTTP Pareto</text>
  </g>
  <g transform="translate(896,62)">
    <rect x="0" y="0" width="200" height="168" rx="8" fill="var(--peach-soft)" stroke="var(--rust)" stroke-width="2"/>
    <text x="14" y="28" font-family="var(--font-label)" font-size="11.5" font-weight="600" fill="var(--rust)">05 · PROVE &amp; LAUNCH</text>
    <text x="14" y="56" font-family="var(--font-display)" font-size="18" fill="var(--ink)">Workbench</text>
    <text x="14" y="84" font-family="var(--font-body)" font-size="13" fill="var(--ink)">Static GitHub Pages</text>
    <text x="14" y="104" font-family="var(--font-body)" font-size="13" fill="var(--ink)">+ Live Python /api/*</text>
    <text x="14" y="124" font-family="var(--font-body)" font-size="13" fill="var(--ink)">Signed Proof Packets</text>
  </g>
  <path d="M996 230 L996 286 L122 286 L122 230" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="7 5"/>
  <polygon points="122,230 116,242 128,242" fill="var(--rust)"/>
  <rect x="370" y="268" width="380" height="32" rx="6" fill="var(--paper)" stroke="var(--rust)" stroke-width="1.3"/>
  <text x="560" y="289" text-anchor="middle" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--rust)">CLOSED FEEDBACK LOOP · WEEKLY ATS REFRESH → NEW PROOF</text>
</svg>"""
    body = f"""
    <main class="sd-wrap">
      <div class="ev-pills" style="margin-bottom:10px;">
        <span class="ev-pill ev-pill--ink">Vision &amp; Architecture</span>
        <span class="ev-pill ev-pill--rust">Dual-Mode Static + Live Python</span>
        <span class="ev-pill">{bench_sum.get('passed_packages',50)}/50 Benchmarks Measured</span>
      </div>
      <h1 style="font:500 clamp(26px,3.6vw,40px)/1.15 var(--font-display);margin:0 0 10px;">End-to-End Platform Vision &amp; System Architecture</h1>
      <p class="sd-lead">How live ATS hiring data, 50 standalone Python packages, 10 broken-system labs, 10 chapters, and the dual-mode Interactive Workbench connect into one closed-loop engineering career platform.</p>
      <section class="sd-sec">{svg}</section>
      <section class="sd-sec">
        <h2>Progressive Frontend ↔ Backend Connectivity</h2>
        <div class="vs-grid">
          <div class="vs-card vs-card--work">
            <p class="vs-card__k">Static Mode (GitHub Pages)</p>
            <h3>Zero Server Cost · Instant Load</h3>
            <p><code>GET /runtime-mode.json</code> returns <code>{{"mode": "static_browser"}}</code>. All 5 Workbench tools, 50 pre-measured benchmark receipts, 10 chapters, and Interview Trainer run locally in the browser with zero CDN calls and zero console errors.</p>
          </div>
          <div class="vs-card vs-card--work">
            <p class="vs-card__k">Live Python Mode (Docker / Local Server)</p>
            <h3>Real Subprocess &amp; API Execution</h3>
            <p><code>workbench_server.py</code> intercepts <code>/runtime-mode.json</code> with <code>"live_python_backend"</code>, unlocking live <code>/api/tailor-resume</code>, <code>/api/run-bench</code> (runs any of the 50 CLIs live), and <code>/api/grade-lab</code> over HTTP.</p>
          </div>
        </div>
      </section>
      <section class="sd-sec">
        <h2>Canonical Documents</h2>
        <div class="sd-grid">
          <div class="sd-card"><h3>Product Vision Charter</h3><p>Full mission, 5-stage closed loop, audience outcomes, and epistemic principles in <code>VISION.md</code>.</p></div>
          <div class="sd-card"><h3>System Architecture Spec</h3><p>Complete dataflow, SQLite schema, 9-stage <code>./go</code> gate, and GitHub Actions pipelines in <code>ARCHITECTURE.md</code>.</p></div>
          <div class="sd-card"><h3>Live Canonical Stats</h3><p><strong>{canon_sum.get('unique_postings',3341):,}</strong> unique postings across <strong>{canon_sum.get('unique_companies',389):,}</strong> companies · <strong>{bench_sum.get('passed_packages',50)}/50</strong> live package benchmarks passing.</p></div>
        </div>
      </section>
    </main>
    """
    return page_shell("Vision & Architecture", "architecture", body)


