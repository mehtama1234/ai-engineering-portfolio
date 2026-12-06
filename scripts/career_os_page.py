#!/usr/bin/env python3
"""HTML generator for site/career-os.html (Autonomous Market Flywheel + Career OS)."""
from __future__ import annotations

import html
import json
from typing import Any, Callable

from ai_jobs.career_os import export_career_os_bootstrap
from ai_jobs.market_pulse import compute_market_pulse


def _esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def build_career_os_html(
    page_shell: Callable[..., str],
    bootstrap: dict[str, Any] | None = None,
    pulse: dict[str, Any] | None = None,
) -> str:
    """Build the dual-mode Career OS & Market Flywheel HTML page."""
    boot = bootstrap if bootstrap is not None else export_career_os_bootstrap()
    pulse_data = pulse if pulse is not None else compute_market_pulse()

    cs = boot.get("corpus_stats") or {}
    unique_companies = int(cs.get("unique_companies") or 0)
    unique_postings = int(cs.get("unique_postings") or 0)
    panel_companies = int(cs.get("matched_panel_companies") or 0)

    ps = boot.get("passport_summary") or {}
    merkle_root = str(ps.get("merkle_root") or "")
    claims_sha = str(ps.get("claims_sha256") or "")
    merkle_short = merkle_root[:12] if merkle_root else "unverified"
    passport_valid = bool(ps.get("valid"))
    labs_verified = int(ps.get("labs_verified") or 0)
    labs_total = int(ps.get("labs_total") or 10)
    pkgs_bench = int(ps.get("packages_benchmarked") or 0)
    pkgs_total = int(ps.get("packages_total") or 50)
    wr_verified = int(ps.get("war_room_drills_verified") or 0)

    mp = pulse_data.get("matched_panel") or {}
    tg = pulse_data.get("temporal_gate") or {}
    theme_velocity = list(pulse_data.get("theme_velocity") or [])[:10]

    boot_json_safe = json.dumps(boot).replace("</", "<\\/")
    pulse_json_safe = json.dumps(
        {
            "matched_panel": mp,
            "temporal_gate": tg,
            "theme_velocity": theme_velocity,
        }
    ).replace("</", "<\\/")

    sample_jds = list(boot.get("sample_jds") or [])
    preset_buttons_html = "".join(
        f'<button type="button" class="cos-preset-btn{" is-active" if idx == 0 else ""}" '
        f'data-preset-idx="{idx}">{_esc(item.get("title"))}</button>'
        for idx, item in enumerate(sample_jds)
    )
    default_title = str(sample_jds[0].get("title") or "Senior AI Infrastructure Engineer") if sample_jds else "Senior AI Infrastructure Engineer"
    default_jd = str(sample_jds[0].get("jd") or "") if sample_jds else ""

    pulse_rows_html = "".join(
        "<tr>"
        f"<td><code>{_esc(t.get('theme_id'))}</code> {_esc(t.get('label'))}</td>"
        f"<td>{int(t.get('unique_postings') or 0):,}</td>"
        f"<td>{int(t.get('persisting_postings') or 0):,}</td>"
        f"<td>{float(t.get('persistence_rate_pct') or 0.0):.1f}%</td>"
        f"<td>{int(t.get('recent_window_new') or 0):,}</td>"
        "</tr>"
        for t in theme_velocity
    )

    extra_style = """
    .cos-wrap, .cos-wrap * { box-sizing:border-box; }
    .cos-wrap code, .cos-wrap pre { word-break:break-word; overflow-wrap:anywhere; }
    .sd-table-wrap { width:100%; overflow-x:auto; -webkit-overflow-scrolling:touch; margin:12px 0; }
    .cos-table { width:100%; border-collapse:collapse; font-size:13.5px; min-width:540px; }
    .cos-table th, .cos-table td { text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; word-break:break-word; overflow-wrap:anywhere; }
    .cos-table th { font:600 12px/1.3 var(--font-label); text-transform:uppercase; letter-spacing:0.04em; color:var(--muted); background:var(--sand); }
    .cos-presets { display:flex; flex-wrap:wrap; gap:8px; margin:10px 0 14px; }
    .cos-preset-btn { background:var(--sand); color:var(--ink); border:1px solid var(--line); border-radius:var(--radius-mark); padding:7px 11px; font:500 13px/1.3 var(--font-body); cursor:pointer; max-width:100%; text-align:left; }
    .cos-preset-btn:hover, .cos-preset-btn.is-active { border-color:var(--rust); color:var(--rust); }
    .cos-field { display:flex; flex-direction:column; gap:6px; margin-bottom:12px; width:100%; }
    .cos-field label { font:600 12.5px/1.3 var(--font-label); text-transform:uppercase; letter-spacing:0.04em; color:var(--muted); }
    .cos-input, .cos-textarea { width:100%; max-width:100%; padding:10px 12px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:400 14px/1.5 var(--font-body); }
    .cos-textarea { min-height:115px; resize:vertical; }
    .cos-skill-checks { display:grid; grid-template-columns:repeat(auto-fill, minmax(min(100%, 220px), 1fr)); gap:6px; margin:8px 0 14px; }
    .cos-skill-check { display:flex; align-items:flex-start; gap:7px; padding:6px 8px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); font-size:12.5px; color:var(--ink); cursor:pointer; }
    .cos-skill-check input { margin-top:2px; accent-color:var(--rust); flex:0 0 auto; }
    .cos-kpis { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 170px), 1fr)); gap:10px; margin:14px 0; }
    .cos-kpi { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px 14px; }
    .cos-kpi strong { display:block; font:700 22px/1.2 var(--font-display); color:var(--ink); }
    .cos-kpi span { font-size:12.5px; color:var(--muted); }
    .cos-badge { display:inline-block; padding:2px 8px; border-radius:999px; font:600 11.5px/1.4 var(--font-label); text-transform:uppercase; letter-spacing:0.04em; }
    .cos-badge--ok { background:rgba(46,125,50,0.14); color:#2e7d32; border:1px solid rgba(46,125,50,0.35); }
    @media (prefers-color-scheme: dark) {
      .cos-badge--ok { color:#9bd6af; background:rgba(155,214,175,0.14); border-color:rgba(155,214,175,0.35); }
    }
    :root[data-theme="dark"] .cos-badge--ok { color:#9bd6af; background:rgba(155,214,175,0.14); border-color:rgba(155,214,175,0.35); }
    .cos-badge--gap { background:rgba(168,74,40,0.14); color:var(--rust); border:1px solid rgba(168,74,40,0.35); }
    .cos-sprint-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(min(100%, 270px), 1fr)); gap:10px; margin-top:12px; }
    .cos-sprint-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px 14px; display:flex; flex-direction:column; gap:6px; }
    .cos-sprint-card__head { display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }
    .cos-sprint-card__title { font:600 14px/1.35 var(--font-display); color:var(--ink); }
    .cos-sprint-card__meta { font-size:12.5px; color:var(--muted); }
    .cos-resume-list { list-style:none; padding:0; margin:12px 0; display:flex; flex-direction:column; gap:10px; }
    .cos-resume-item { background:var(--sand); border-left:3px solid var(--rust); border-radius:var(--radius-mark); padding:10px 12px; }
    .cos-resume-item__receipt { font-size:12px; color:var(--muted); margin-top:5px; }
    .cos-actions { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-top:10px; }
    .sd-card .sd-btn:not(.sd-btn--rust) { color: var(--ink); border-color: var(--line-strong); background: var(--sand); }
    .cos-details { margin:10px 0 14px; border:1px solid var(--line); border-radius:var(--radius-mark); padding:8px 12px; background:var(--sand); }
    .cos-details summary { cursor:pointer; font:600 13px/1.4 var(--font-body); color:var(--ink); }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Autonomous Market Flywheel + Career OS</span>
            <span class="ev-pill">Merkle Root: <code>{_esc(merkle_short)}</code></span>
          </div>
          <h1>Role-to-Proof Gap Engine &amp; Career OS</h1>
          <p class="sd-hero__ans">Paste any real AI Engineer job description to compute a corpus-weighted skill gap matrix across {unique_companies} companies ({unique_postings:,} postings), generate a 14-day debugging-lab and War-Room sprint plan, and export a tailored resume linked to verified <code>PROOF_PASSPORT.json</code> receipts.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#gap-engine">Analyze a Job Description</a>
            <a class="sd-btn" href="#market-pulse">Inspect Weekly Market Pulse</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>{unique_companies}</strong><span>Indexed AI Companies</span></div>
          <div class="sd-stat"><strong>{unique_postings:,}</strong><span>Canonical ATS Postings</span></div>
          <div class="sd-stat"><strong>{panel_companies}/50</strong><span>Matched Panel Coverage</span></div>
          <div class="sd-stat"><strong>{labs_verified}/{labs_total}</strong><span>Passport Verified Labs</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap cos-wrap">
      <section class="sd-sec" id="gap-engine">
        <h2>Role-to-Proof Gap Analyzer</h2>
        <p class="sd-lead" id="cos-mode-note">Detecting runtime mode...</p>
        <div class="sd-card">
          <div class="cos-presets" id="cos-presets">{preset_buttons_html}</div>
          <div class="cos-field">
            <label for="cos-title">Target Role Title</label>
            <input id="cos-title" class="cos-input" type="text" value="{_esc(default_title)}" placeholder="e.g., Senior AI Infrastructure Engineer" />
          </div>
          <div class="cos-field">
            <label for="cos-jd">Job Description</label>
            <textarea id="cos-jd" class="cos-textarea" placeholder="Paste any AI Engineer job description here...">{_esc(default_jd)}</textarea>
          </div>
          <details class="cos-details">
            <summary>Optional: Filter by your current verified skill checklist (leave unchecked to evaluate against full PROOF_PASSPORT.json)</summary>
            <div class="cos-skill-checks" id="cos-skill-checks"></div>
          </details>
          <div class="cos-actions">
            <button type="button" id="cos-analyze-btn" class="sd-btn sd-btn--rust" style="cursor:pointer;">Analyze Role Gap &amp; Build 14-Day Sprint</button>
            <span id="cos-status-msg" style="font-size:13px; color:var(--muted);"></span>
          </div>
        </div>

        <div class="cos-kpis" id="cos-kpis"></div>

        <div class="sd-card" style="margin-top:14px;">
          <h3>Weighted Skill Gap Matrix</h3>
          <p class="sd-lead" id="cos-theme-line">Matched against {unique_companies} companies in <code>data/canonical/expansion.sqlite</code>.</p>
          <div class="sd-table-wrap">
            <table class="cos-table" aria-label="Weighted Skill Gap Matrix">
              <thead>
                <tr>
                  <th>Skill</th>
                  <th>Status</th>
                  <th>JD Weight</th>
                  <th>Corpus Demand</th>
                  <th>Verified Proof / Next Action</th>
                </tr>
              </thead>
              <tbody id="cos-matrix-body"></tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="sd-sec" id="sprint-plan">
        <h2>Auto-Generated 14-Day Debugging-Lab &amp; War-Room Sprint Plan</h2>
        <p class="sd-lead">Prioritizes uncovered JD gaps first across <code>lab01</code>–<code>lab10</code>, P1 War-Room drills (<code>P1-01</code>–<code>P1-08</code>), package benchmarks, and Proof Passport attestation.</p>
        <div class="cos-sprint-grid" id="cos-sprint-grid"></div>
      </section>

      <section class="sd-sec" id="tailored-resume">
        <h2>Proof-Linked Tailored Resume</h2>
        <div class="sd-card">
          <div class="ev-pills" style="margin-bottom:8px;">
            <span class="ev-pill">{'PASSPORT VALID' if passport_valid else 'PASSPORT PENDING'}</span>
            <span class="ev-pill">{labs_verified}/{labs_total} Labs</span>
            <span class="ev-pill">{pkgs_bench}/{pkgs_total} Packages</span>
            <span class="ev-pill">{wr_verified}/8 P1 Drills</span>
          </div>
          <h3 id="cos-resume-headline"></h3>
          <p id="cos-resume-summary"></p>
          <ul class="cos-resume-list" id="cos-resume-bullets"></ul>
          <p style="font-size:12.5px; color:var(--muted);">
            <strong>PROOF_PASSPORT.json Attestation:</strong>
            claims SHA-256 <code>{_esc(claims_sha)}</code> · Merkle root <code>{_esc(merkle_root)}</code>
          </p>
          <div class="cos-actions">
            <button type="button" id="cos-copy-resume" class="sd-btn" style="cursor:pointer;">Copy Tailored Resume Markdown</button>
            <a class="sd-btn" href="war-room.html">Open P1 War-Room Drills</a>
            <a class="sd-btn" href="control-plane.html">Inspect 6-Hop Control Plane</a>
          </div>
        </div>
      </section>

      <section class="sd-sec" id="market-pulse">
        <h2>Autonomous Weekly ATS Market Flywheel Pulse</h2>
        <div class="sd-card">
          <p>
            <strong>Observation window:</strong> <code>{_esc(tg.get('earliest_date'))}</code> to <code>{_esc(tg.get('latest_date'))}</code> ·
            <strong>Matched 50-company panel:</strong> {int(mp.get('observed_companies') or 0)}/{int(mp.get('configured_companies') or 50)} companies
            ({int(mp.get('panel_unique_postings') or 0):,} unique postings, {float(mp.get('panel_persistence_rate_pct') or 0.0):.1f}% multi-cycle persistence).
          </p>
          <p style="font-size:13px; color:var(--muted);">
            Refreshed weekly via <code>.github/workflows/weekly-market-pulse.yml</code> and <code>python3 -m ai_jobs.ats_ingestor</code> against unpaid official Greenhouse, Ashby, and Lever boards.
          </p>
          <div class="sd-table-wrap">
            <table class="cos-table" aria-label="Weekly Market Theme Velocity">
              <thead>
                <tr>
                  <th>Canonical Theme</th>
                  <th>Unique Postings</th>
                  <th>Persisting (2+ Cycles)</th>
                  <th>Persistence %</th>
                  <th>Recent Window New</th>
                </tr>
              </thead>
              <tbody>{pulse_rows_html}</tbody>
            </table>
          </div>
        </div>
      </section>
    </main>

    <script id="career-os-bootstrap" type="application/json">{boot_json_safe}</script>
    <script id="career-os-pulse" type="application/json">{pulse_json_safe}</script>
    <script>
    (function() {{
      const boot = JSON.parse(document.getElementById("career-os-bootstrap").textContent || "{{}}");
      const modeNote = document.getElementById("cos-mode-note");
      const titleEl = document.getElementById("cos-title");
      const jdEl = document.getElementById("cos-jd");
      const checksEl = document.getElementById("cos-skill-checks");
      const statusMsg = document.getElementById("cos-status-msg");
      let liveMode = false;
      let lastResult = null;

      const skills = boot.skills || [];
      const labsById = Object.fromEntries((boot.labs || []).map(l => [l.lab_id, l]));
      const wrById = Object.fromEntries((boot.war_room || []).map(w => [w.id, w]));

      function escHtml(val) {{
        return String(val == null ? "" : val)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");
      }}

      // Populate optional skill checklist
      checksEl.innerHTML = skills.map(s =>
        `<label class="cos-skill-check"><input type="checkbox" value="${{escHtml(s.skill_id)}}"><span>${{escHtml(s.label)}}</span></label>`
      ).join("");

      function getSelectedCandidateSkills() {{
        const boxes = Array.from(checksEl.querySelectorAll("input[type=checkbox]:checked"));
        if (!boxes.length) return null;
        return boxes.map(b => b.value);
      }}

      function analyzeStatic(title, jd, candidateSkills) {{
        const targetTitle = (title || "").trim() || "AI Systems Engineer";
        const combined = (targetTitle + "\\n" + (jd || "")).toLowerCase();
        const ps = boot.passport_summary || {{}};
        const verifiedLabs = new Set(ps.verified_labs || []);
        const shippedProds = new Set(ps.products_shipped || []);
        const candSet = candidateSkills ? new Set(candidateSkills.map(x => x.toLowerCase())) : null;

        let matched = [];
        for (const s of skills) {{
          let hits = 0;
          for (const kw of (s.keywords || [])) {{
            const k = kw.toLowerCase();
            if (!k) continue;
            if (k.length <= 3 && /^[a-z]+$/.test(k)) {{
              if (new RegExp("\\\\b" + k + "\\\\b").test(combined)) hits += 1;
            }} else if (combined.includes(k)) {{
              hits += 1;
            }}
          }}
          if (hits > 0) matched.push({{skill: s, hits}});
        }}
        if (!matched.length) {{
          const defaults = ["vllm_inference_serving", "rag_hybrid_retrieval", "mcp_agent_guardrails", "eval_gates_ci", "prompt_injection_defense"];
          matched = skills.filter(s => defaults.includes(s.skill_id)).map(s => ({{skill: s, hits: 1}}));
        }}
        matched.sort((a, b) => (b.hits - a.hits) || a.skill.skill_id.localeCompare(b.skill.skill_id));
        const maxHits = Math.max(1, ...matched.map(m => m.hits));

        let weightedVerified = 0;
        let weightedTotal = 0;
        const matrix = matched.map(({{skill, hits}}) => {{
          const jdWeight = Math.round((hits / maxHits) * 100) / 100;
          const labOk = verifiedLabs.has(skill.lab_id);
          const matchingProds = (skill.products || []).filter(p => shippedProds.has(p));
          const passportBacked = Boolean(ps.valid) && labOk && matchingProds.length > 0;
          const status = candSet
            ? (candSet.has(skill.skill_id.toLowerCase()) && passportBacked ? "verified" : "gap")
            : (passportBacked ? "verified" : "gap");
          const proofRefs = [];
          if (labOk) proofRefs.push("lab:" + skill.lab_id);
          for (const p of matchingProds) proofRefs.push("product:" + p);
          if ((ps.war_room_drills_verified || 0) >= 8) proofRefs.push("war_room:" + skill.war_room_id);
          const rowWeight = jdWeight * (1 + (skill.market_share_pct || 0) / 100);
          weightedTotal += rowWeight;
          if (status === "verified") weightedVerified += rowWeight;
          return {{
            skill_id: skill.skill_id,
            label: skill.label,
            category: skill.category,
            theme_id: skill.theme_id,
            jd_weight: jdWeight,
            corpus_company_count: skill.corpus_company_count || 0,
            corpus_posting_count: skill.corpus_posting_count || 0,
            market_share_pct: skill.market_share_pct || 0,
            status,
            proof_refs: proofRefs,
            recommended_lab: skill.lab_id,
            recommended_war_room: skill.war_room_id,
            resume_bullet: skill.resume_bullet || "",
            packages: skill.packages || []
          }};
        }});

        matrix.sort((a, b) => (b.jd_weight - a.jd_weight) || (b.corpus_company_count - a.corpus_company_count));
        const readiness = weightedTotal > 0 ? Math.round((weightedVerified / weightedTotal) * 1000) / 10 : 0;

        // Build deterministic 14-day sprint plan
        const ordered = [...matrix].sort((a, b) => ((a.status === "gap" ? 0 : 1) - (b.status === "gap" ? 0 : 1)) || (b.jd_weight - a.jd_weight));
        const labQueue = [];
        const seenLabs = new Set();
        for (const r of ordered) {{
          if (labsById[r.recommended_lab] && !seenLabs.has(r.recommended_lab)) {{
            seenLabs.add(r.recommended_lab);
            labQueue.push([r.recommended_lab, r.label]);
          }}
        }}
        for (const l of (boot.labs || [])) {{
          if (labQueue.length >= 7) break;
          if (!seenLabs.has(l.lab_id)) {{
            seenLabs.add(l.lab_id);
            labQueue.push([l.lab_id, l.profile]);
          }}
        }}
        const wrQueue = [];
        const seenWr = new Set();
        for (const r of ordered) {{
          if (wrById[r.recommended_war_room] && !seenWr.has(r.recommended_war_room)) {{
            seenWr.add(r.recommended_war_room);
            wrQueue.push([r.recommended_war_room, r.label]);
          }}
        }}
        for (const w of (boot.war_room || [])) {{
          if (wrQueue.length >= 5) break;
          if (!seenWr.has(w.id)) {{
            seenWr.add(w.id);
            wrQueue.push([w.id, w.title]);
          }}
        }}

        const sprint = [];
        labQueue.slice(0, 7).forEach(([lid, focus], idx) => {{
          const spec = labsById[lid];
          sprint.push({{
            day: idx + 1,
            phase: "Week 1 · Broken-System Debugging Labs",
            focus_skill: focus,
            artifact_type: "lab",
            artifact_id: lid,
            title: lid + ": " + spec.title,
            command: "python3 labs/grade.py --lab " + lid,
            deliverable: "Fix broken config in labs/" + lid + "/ and pass deterministic grader."
          }});
        }});
        wrQueue.slice(0, 5).forEach(([wid, focus], idx) => {{
          const inc = wrById[wid];
          sprint.push({{
            day: 8 + idx,
            phase: "Week 2 · P1 Incident War-Room Drills",
            focus_skill: focus,
            artifact_type: "war_room",
            artifact_id: wid,
            title: wid + " (" + inc.severity + "): " + inc.title,
            command: "env PYTHONPATH=src python3 -m ai_jobs.war_room --verify-all",
            deliverable: "Patch hop " + inc.affected_hop + " (" + inc.component + ") with zero regressions."
          }});
        }});
        sprint.push({{
          day: 13,
          phase: "Week 2 · Package Benchmarks & Verification",
          focus_skill: "Cross-Stack Benchmark Verification",
          artifact_type: "package",
          artifact_id: "eval-gate",
          title: "Benchmark priority packages across standalone suite",
          command: "python3 experiments/run_all.py",
          deliverable: "Verify deterministic latency/accuracy receipts across 50 packages."
        }});
        sprint.push({{
          day: 14,
          phase: "Week 2 · Cryptographic Proof Passport & PR",
          focus_skill: "Verifiable Portfolio Attestation",
          artifact_type: "passport",
          artifact_id: "PROOF_PASSPORT.json",
          title: "Mint SHA-256 Merkle Proof Passport & attach receipts",
          command: "python3 scripts/mint_passport.py && pytest -q",
          deliverable: "Verify Merkle root (" + String(ps.merkle_root || "").slice(0, 12) + ") and ship proof-linked resume."
        }});

        const topSkill = matched[0].skill;
        const verifiedCount = matrix.filter(r => r.status === "verified").length;
        const merkleShort = String(ps.merkle_root || "").slice(0, 12);
        const claimsShort = String(ps.claims_sha256 || "").slice(0, 12);
        return {{
          contract: "ai-jobs.career-os.v1",
          target_title: targetTitle,
          primary_theme: {{theme_id: topSkill.theme_id, label: topSkill.theme_label || topSkill.theme_id}},
          corpus_stats: boot.corpus_stats || {{}},
          readiness_score_pct: readiness,
          verified_skill_count: verifiedCount,
          gap_skill_count: matrix.length - verifiedCount,
          skill_gap_matrix: matrix,
          sprint_plan_14d: sprint,
          tailored_resume: {{
            headline: targetTitle + " · " + (topSkill.theme_label || topSkill.theme_id),
            summary: "Verified against " + ((boot.corpus_stats || {{}}).unique_companies || 0) + " companies (" + ((boot.corpus_stats || {{}}).unique_postings || 0) + " postings) with " + verifiedCount + "/" + matrix.length + " target JD skills backed by PROOF_PASSPORT.json receipts.",
            bullets: matrix.slice(0, 6).map(r => ({{
              skill_id: r.skill_id,
              text: r.resume_bullet,
              receipt_id: r.recommended_lab + "+" + r.recommended_war_room,
              merkle_root_short: merkleShort,
              claims_sha256_short: claimsShort,
              verified: r.status === "verified" && Boolean(ps.valid)
            }})),
            passport_verification: {{
              valid: Boolean(ps.valid),
              claims_sha256: ps.claims_sha256 || "",
              merkle_root: ps.merkle_root || "",
              labs_verified: ps.labs_verified || 0,
              packages_benchmarked: ps.packages_benchmarked || 0,
              war_room_drills_verified: ps.war_room_drills_verified || 0,
              incident_commander_tier: Boolean(ps.incident_commander_tier)
            }}
          }}
        }};
      }}

      function renderResult(res) {{
        lastResult = res;
        const verifiedCount = res.verified_skill_count != null
          ? res.verified_skill_count
          : (res.skill_gap_matrix || []).filter(r => r.status === "verified").length;
        const totalSkills = (res.skill_gap_matrix || []).length;
        const gapCount = totalSkills - verifiedCount;

        document.getElementById("cos-kpis").innerHTML = `
          <div class="cos-kpi"><strong>${{escHtml(res.readiness_score_pct)}}%</strong><span>Market-Weighted Readiness</span></div>
          <div class="cos-kpi"><strong>${{verifiedCount}}/${{totalSkills}}</strong><span>Verified Skills vs JD</span></div>
          <div class="cos-kpi"><strong>${{gapCount}}</strong><span>Priority Gap Skills</span></div>
          <div class="cos-kpi"><strong>${{escHtml((res.primary_theme || {{}}).theme_id || "T04")}}</strong><span>${{escHtml((res.primary_theme || {{}}).label || "")}}</span></div>
        `;

        document.getElementById("cos-theme-line").innerHTML =
          `Primary Theme: <code>${{escHtml((res.primary_theme || {{}}).theme_id)}}</code> ${{escHtml((res.primary_theme || {{}}).label)}} · Grounded in ${{escHtml((res.corpus_stats || {{}}).unique_companies)}} companies / ${{escHtml((res.corpus_stats || {{}}).unique_postings)}} postings.`;

        document.getElementById("cos-matrix-body").innerHTML = (res.skill_gap_matrix || []).map(row => `
          <tr>
            <td><strong>${{escHtml(row.label)}}</strong><br><span style="font-size:12px; color:var(--muted);">${{escHtml(row.category)}} · <code>${{escHtml(row.theme_id)}}</code></span></td>
            <td><span class="cos-badge ${{row.status === "verified" ? "cos-badge--ok" : "cos-badge--gap"}}">${{escHtml(row.status)}}</span></td>
            <td><code>${{Number(row.jd_weight || 0).toFixed(2)}}</code></td>
            <td><strong>${{escHtml(row.corpus_company_count)}}</strong> cos (${{escHtml(row.market_share_pct)}}%)<br><span style="font-size:12px; color:var(--muted);">${{escHtml(row.corpus_posting_count)}} postings</span></td>
            <td><code>${{escHtml(row.recommended_lab)}}</code> · <code>${{escHtml(row.recommended_war_room)}}</code><br><span style="font-size:12px; color:var(--muted);">${{escHtml((row.proof_refs || []).join(", ") || "Pending proof")}}</span></td>
          </tr>
        `).join("");

        document.getElementById("cos-sprint-grid").innerHTML = (res.sprint_plan_14d || []).map(item => `
          <article class="cos-sprint-card">
            <div class="cos-sprint-card__head">
              <span class="ev-pill ev-pill--rust">Day ${{escHtml(item.day)}}</span>
              <span class="ev-pill">${{escHtml(item.artifact_id)}}</span>
            </div>
            <div class="cos-sprint-card__title">${{escHtml(item.title)}}</div>
            <div class="cos-sprint-card__meta">${{escHtml(item.phase)}} · Focus: ${{escHtml(item.focus_skill)}}</div>
            <div style="font-size:13px;">${{escHtml(item.deliverable)}}</div>
            <code style="font-size:12px; background:var(--sand); padding:5px 7px; border-radius:4px;">${{escHtml(item.command)}}</code>
          </article>
        `).join("");

        const tr = res.tailored_resume || {{}};
        document.getElementById("cos-resume-headline").textContent = tr.headline || res.target_title;
        document.getElementById("cos-resume-summary").textContent = tr.summary || "";
        document.getElementById("cos-resume-bullets").innerHTML = (tr.bullets || []).map(b => `
          <li class="cos-resume-item">
            <div>${{escHtml(b.text)}}</div>
            <div class="cos-resume-item__receipt">
              Receipt: <code>${{escHtml(b.receipt_id)}}</code> · Merkle: <code>${{escHtml(b.merkle_root_short)}}</code> · Claims: <code>${{escHtml(b.claims_sha256_short)}}</code> ·
              <span class="cos-badge ${{b.verified ? "cos-badge--ok" : "cos-badge--gap"}}">${{b.verified ? "VERIFIED" : "SPRINT TARGET"}}</span>
            </div>
          </li>
        `).join("");
      }}

      async function runAnalysis() {{
        const title = titleEl.value;
        const jd = jdEl.value;
        const candidateSkills = getSelectedCandidateSkills();
        statusMsg.textContent = "Analyzing...";
        try {{
          if (liveMode) {{
            const resp = await fetch("/api/career-os/analyze", {{
              method: "POST",
              headers: {{"Content-Type": "application/json"}},
              body: JSON.stringify({{title, job_description: jd, candidate_skills: candidateSkills}})
            }});
            if (resp.ok) {{
              const data = await resp.json();
              renderResult(data);
              statusMsg.textContent = "Computed via live Python backend (/api/career-os/analyze).";
              return;
            }}
          }}
        }} catch (_err) {{
          // Fall back cleanly to deterministic in-browser analyzer
        }}
        const staticRes = analyzeStatic(title, jd, candidateSkills);
        renderResult(staticRes);
        statusMsg.textContent = liveMode
          ? "Fallback to deterministic in-browser analyzer."
          : "Computed deterministically in-browser from embedded corpus bootstrap.";
      }}

      document.getElementById("cos-presets").addEventListener("click", (ev) => {{
        const btn = ev.target.closest(".cos-preset-btn");
        if (!btn) return;
        const idx = Number(btn.dataset.presetIdx || 0);
        const preset = (boot.sample_jds || [])[idx];
        if (!preset) return;
        document.querySelectorAll(".cos-preset-btn").forEach(b => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        titleEl.value = preset.title || "";
        jdEl.value = preset.jd || "";
        runAnalysis();
      }});

      document.getElementById("cos-analyze-btn").addEventListener("click", runAnalysis);

      document.getElementById("cos-copy-resume").addEventListener("click", async () => {{
        if (!lastResult || !lastResult.tailored_resume) return;
        const tr = lastResult.tailored_resume;
        const md = [
          "# " + tr.headline,
          "",
          tr.summary,
          "",
          ...(tr.bullets || []).map(b => `- ${{b.text}} [receipt:${{b.receipt_id}} merkle:${{b.merkle_root_short}}]`)
        ].join("\\n");
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          try {{
            await navigator.clipboard.writeText(md);
            statusMsg.textContent = "Copied proof-linked resume Markdown to clipboard.";
            return;
          }} catch (_err) {{}}
        }}
        statusMsg.textContent = "Clipboard unavailable in this browser context.";
      }});

      fetch("runtime-mode.json").then(r => r.json()).then(d => {{
        liveMode = Boolean(d && d.mode === "live_python_backend");
        modeNote.textContent = liveMode
          ? "Live Python Backend active: role gap analysis executes on /api/career-os/analyze against data/canonical/expansion.sqlite."
          : "Static GitHub Pages mode: deterministic in-browser analysis powered by embedded 389-company corpus bootstrap (zero backend required).";
        runAnalysis();
      }}).catch(() => {{
        modeNote.textContent = "Static browser mode active.";
        runAnalysis();
      }});
    }})();
    </script>
    """

    return page_shell("Career OS", "career-os", body, extra_style=extra_style)
