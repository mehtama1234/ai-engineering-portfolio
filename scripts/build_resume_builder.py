"""Deterministically generate docs/career-kit/resume-builder.html.

Imports TRACKS from scripts/build_all_track_apply_packs.py and builds a zero-CDN,
Signal Desk Ink-and-Paper 1-Page Track-Tailored Resume Builder (US Letter / A4)
with localStorage persistence and clean @media print output.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_all_track_apply_packs import GITHUB_OWNER, PORTFOLIO_BASE, TRACKS  # noqa: E402
from export_print_pdfs import TRACK_PDF_FILENAMES  # noqa: E402

OUT_PATH = REPO_ROOT / "docs" / "career-kit" / "resume-builder.html"


def build_track_payload() -> list[dict[str, object]]:
    """Convert TRACKS into JSON-serializable entries for the resume builder."""
    payload: list[dict[str, object]] = []
    for track in TRACKS:
        tid = str(track["id"])
        title = str(track["title"])
        headline = str(track["resume_headline"])
        lead_repos = [str(r) for r in track["lead_repos"]]
        secondary_repos = [str(r) for r in track["secondary_repos"]]
        receipts = [str(r) for r in track["key_receipts"]]
        keywords = [str(k) for k in track["keywords"]]
        boundary = str(track["boundary"])
        group = "technical" if tid.startswith("JF") else "executive"

        default_summary = (
            f"{headline}. Shipped deterministic, CI-verified proof systems "
            f"({', '.join(lead_repos)}) anchored to empirical hiring intelligence "
            f"across 23,893 live AI postings (Startups, 100% of the Fortune 1000, "
            f"and 873 open-market employers)."
        )
        default_experience = [
            f"Architected and verified {', '.join(lead_repos)} with reproducible CI test gates, quantitative latency/accuracy/energy receipts, and explicit failure-mode boundaries.",
            f"Engineered cross-repo verification pipelines spanning {len(lead_repos) + len(secondary_repos)} track-aligned repositories ({', '.join(lead_repos + secondary_repos)}) with SHA-256 manifests and zero-CDN local-first deliverables.",
            "Built empirical AI market intelligence and executive briefing infrastructure auditing 1,000/1,000 Fortune 1000 enterprises and 23,893 live roles.",
        ]

        payload.append(
            {
                "id": tid,
                "group": group,
                "title": title,
                "headline": headline,
                "lead_repos": lead_repos,
                "secondary_repos": secondary_repos,
                "receipts": receipts,
                "keywords": keywords,
                "boundary": boundary,
                "default_summary": default_summary,
                "default_experience": default_experience,
                "pack_href": f"apply-packs/{tid.lower()}_apply_pack.md",
                "pdf_href": f"pdfs/{TRACK_PDF_FILENAMES[tid]}",
            }
        )
    return payload


def render_html(tracks_data: list[dict[str, object]]) -> str:
    tracks_json = json.dumps(tracks_data, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>1-Page Track-Tailored Resume Builder · Signal Desk</title>
<style>
  :root {{
    --paper: #f3ede2;
    --paper-card: #faf6ee;
    --ink: #1f1b18;
    --ink-muted: #5a5149;
    --rule: #d6cbb9;
    --rust: #9a4a22;
    --rust-dark: #783717;
    --rust-tint: #f4e6dc;
    --sheet-bg: #ffffff;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font: 14.5px/1.5 Georgia, "Times New Roman", serif;
  }}
  .topbar {{
    max-width: 1360px;
    margin: 0 auto;
    padding: 20px 20px 14px;
    border-bottom: 2px solid var(--ink);
  }}
  .eyebrow {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--rust);
    margin-bottom: 6px;
  }}
  .topbar h1 {{
    margin: 0 0 6px;
    font-size: clamp(24px, 3vw, 34px);
    line-height: 1.15;
  }}
  .topbar p {{
    margin: 0 0 12px;
    color: var(--ink-muted);
    max-width: 860px;
  }}
  .nav-links {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    font: 600 12.5px/1.2 system-ui, -apple-system, sans-serif;
  }}
  .nav-links a {{
    color: var(--ink);
    text-decoration: none;
    border: 1px solid var(--rule);
    background: var(--paper-card);
    padding: 6px 10px;
  }}
  .nav-links a:hover {{ border-color: var(--rust); color: var(--rust); }}
  .nav-links a.active-nav {{
    background: var(--rust-tint);
    border-color: var(--rust);
    color: var(--rust-dark);
  }}

  .workspace {{
    max-width: 1360px;
    margin: 0 auto;
    padding: 20px;
    display: grid;
    grid-template-columns: 400px minmax(0, 1fr);
    gap: 22px;
    align-items: start;
  }}
  @media (max-width: 1040px) {{
    .workspace {{ grid-template-columns: 1fr; }}
  }}

  .panel {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--rust);
    padding: 16px;
  }}
  .panel h2 {{
    margin: 0 0 10px;
    font: 700 14px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--rust-dark);
  }}
  .field {{ margin-bottom: 12px; }}
  .field label {{
    display: block;
    font: 600 12px/1.3 system-ui, -apple-system, sans-serif;
    color: var(--ink);
    margin-bottom: 4px;
  }}
  .field input,
  .field select,
  .field textarea {{
    width: 100%;
    padding: 7px 9px;
    border: 1px solid var(--rule);
    background: #fff;
    color: var(--ink);
    font: 13.5px/1.4 system-ui, -apple-system, sans-serif;
  }}
  .field textarea {{
    resize: vertical;
    min-height: 76px;
  }}
  .field-row {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }}
  .hint {{
    font: 11.5px/1.35 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
    margin-top: 3px;
  }}
  .btn-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 10px;
  }}
  .btn {{
    font: 600 12.5px/1 system-ui, -apple-system, sans-serif;
    padding: 9px 12px;
    border: 1px solid var(--ink);
    background: var(--paper);
    color: var(--ink);
    cursor: pointer;
    text-decoration: none;
  }}
  .btn:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
  }}
  .btn.primary {{
    background: var(--rust);
    border-color: var(--rust);
    color: #fff;
  }}
  .btn.primary:hover {{
    background: var(--rust-dark);
    border-color: var(--rust-dark);
    color: #fff;
  }}
  .check-line {{
    display: flex;
    align-items: center;
    gap: 7px;
    font: 600 12px/1.3 system-ui, -apple-system, sans-serif;
    margin: 8px 0 4px;
    cursor: pointer;
  }}
  .check-line input {{ width: auto; margin: 0; }}
  .status-bar {{
    font: 12px/1.35 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: var(--rust-dark);
    background: var(--rust-tint);
    border: 1px solid var(--rule);
    padding: 7px 10px;
    margin-top: 10px;
  }}
  .boundary-box {{
    margin-top: 14px;
    padding: 11px 12px;
    background: var(--paper);
    border: 1px dashed var(--rust);
    font: 12px/1.45 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
  }}
  .boundary-box strong {{ color: var(--ink); }}

  /* Preview Stage */
  .preview-stage {{
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
  }}
  .preview-toolbar {{
    width: 100%;
    max-width: 8.5in;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    padding: 10px 14px;
    background: var(--paper-card);
    border: 1px solid var(--rule);
    font: 600 12.5px/1.2 system-ui, -apple-system, sans-serif;
  }}
  .preview-meta {{
    font: 600 12px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: var(--ink-muted);
  }}

  /* Printable 1-Page Resume Sheet */
  .sheet {{
    width: 100%;
    max-width: 8.5in;
    min-height: 10.6in;
    background: var(--sheet-bg);
    color: #1f1b18;
    border: 1px solid var(--rule);
    box-shadow: 0 4px 18px rgba(31, 27, 24, 0.08);
    padding: 0.5in 0.55in;
    font: 10.5pt/1.38 Georgia, "Times New Roman", serif;
  }}
  .sheet.a4 {{
    max-width: 210mm;
    min-height: 285mm;
  }}
  .r-head {{
    border-bottom: 1.5pt solid #1f1b18;
    padding-bottom: 7pt;
    margin-bottom: 9pt;
  }}
  .r-name-row {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 12pt;
    flex-wrap: wrap;
  }}
  .r-name {{
    margin: 0;
    font-size: 20pt;
    line-height: 1.1;
    letter-spacing: 0.01em;
    color: #1f1b18;
  }}
  .r-track-badge {{
    font: 700 8.5pt/1 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: #9a4a22;
    border: 1pt solid #9a4a22;
    padding: 2.5pt 6pt;
    text-transform: uppercase;
  }}
  .r-headline {{
    margin: 4pt 0 5pt;
    font: 600 10.2pt/1.3 system-ui, -apple-system, sans-serif;
    color: #783717;
  }}
  .r-contact {{
    font: 9pt/1.35 system-ui, -apple-system, sans-serif;
    color: #4a433c;
    display: flex;
    flex-wrap: wrap;
    gap: 4pt 10pt;
  }}
  .r-contact a {{
    color: #1f1b18;
    text-decoration: none;
    border-bottom: 0.5pt solid #c9bba6;
  }}

  .r-sec {{ margin-bottom: 9pt; }}
  .r-sec-title {{
    margin: 0 0 4.5pt;
    padding-bottom: 2pt;
    border-bottom: 0.75pt solid #d6cbb9;
    font: 700 8.8pt/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.09em;
    color: #9a4a22;
  }}
  .r-summary {{
    margin: 0;
    font-size: 10pt;
    line-height: 1.4;
  }}
  .r-list {{
    margin: 0;
    padding-left: 14pt;
  }}
  .r-list li {{
    margin-bottom: 3.5pt;
    font-size: 9.8pt;
    line-height: 1.38;
  }}
  .r-repos-bar {{
    font: 600 8.8pt/1.35 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: #1f1b18;
    margin-bottom: 4.5pt;
  }}
  .r-repos-bar span {{
    color: #9a4a22;
  }}
  .r-exp-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    font: 700 9.8pt/1.3 system-ui, -apple-system, sans-serif;
    margin-bottom: 3pt;
  }}
  .r-exp-sub {{
    font: 600 8.8pt/1.2 system-ui, -apple-system, sans-serif;
    color: #5a5149;
  }}
  .r-kw {{
    margin: 0;
    font: 9.2pt/1.45 system-ui, -apple-system, sans-serif;
    color: #1f1b18;
  }}
  .r-boundary {{
    margin-top: 8pt;
    padding-top: 5pt;
    border-top: 0.5pt dashed #c9bba6;
    font: 8.3pt/1.35 system-ui, -apple-system, sans-serif;
    color: #5a5149;
  }}
  .r-boundary strong {{ color: #1f1b18; }}

  footer.desk-footer {{
    max-width: 1360px;
    margin: 12px auto 36px;
    padding: 14px 20px 0;
    border-top: 1px solid var(--rule);
    font: 12.5px/1.5 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
  }}

  @page {{
    size: letter;
    margin: 0.4in;
  }}
  @media print {{
    body {{
      background: #ffffff !important;
      color: #1f1b18 !important;
    }}
    .no-print {{
      display: none !important;
    }}
    .workspace {{
      display: block !important;
      max-width: none !important;
      padding: 0 !important;
      margin: 0 !important;
    }}
    .preview-stage {{
      display: block !important;
    }}
    .sheet, .sheet.a4 {{
      width: 100% !important;
      max-width: none !important;
      min-height: 0 !important;
      border: none !important;
      box-shadow: none !important;
      padding: 0 !important;
      margin: 0 !important;
    }}
    a {{ color: #1f1b18 !important; text-decoration: none !important; border: none !important; }}
  }}
</style>
</head>
<body>
<header class="topbar no-print">
  <div class="eyebrow">Signal Desk · 17-Track Resume Studio · Zero-CDN Print-to-PDF</div>
  <h1>1-Page Track-Tailored Resume Builder</h1>
  <p>Pick any of the 17 AI tracks (<code>JF01</code>–<code>JF12</code> technical or <code>NE01</code>–<code>NE05</code> executive/non-engineering), customize your contact block, summary, and experience bullets (saved automatically in <code>localStorage</code>), and print a crisp 1-page Letter or A4 PDF anchored to verified proof-repo receipts.</p>
  <nav class="nav-links" aria-label="Career Kit Navigation">
    <a href="../index.html">Unified Hub</a>
    <a href="index.html">17-Track Career Command Center</a>
    <a href="apply.html">Ready-to-Apply Packs</a>
    <a class="active-nav" href="resume-builder.html">1-Page Resume Builder</a>
    <a href="../keynotes/00_state_of_production_ai_2026_keynote.html">16-Slide Master Keynote</a>
    <a href="../evidence.html">17-Track Evidence Matrix</a>
  </nav>
</header>

<div class="workspace">
  <aside class="panel no-print" aria-label="Resume Controls">
    <h2>1. Target Track &amp; Paper</h2>
    <div class="field">
      <label for="trackSelect">Select Track (17 Tracks: JF01–JF12, NE01–NE05)</label>
      <select id="trackSelect"></select>
    </div>
    <div class="field-row">
      <div class="field">
        <label for="paperSize">Page Format</label>
        <select id="paperSize">
          <option value="letter">US Letter (8.5 × 11 in)</option>
          <option value="a4">ISO A4 (210 × 297 mm)</option>
        </select>
      </div>
      <div class="field">
        <label for="roleTitleInput">Experience Role Label</label>
        <input id="roleTitleInput" type="text" placeholder="AI Systems Engineer">
      </div>
    </div>

    <h2>2. Contact &amp; Links</h2>
    <div class="field">
      <label for="nameInput">Full Name</label>
      <input id="nameInput" type="text" placeholder="Your Name">
    </div>
    <div class="field-row">
      <div class="field">
        <label for="locationInput">Location</label>
        <input id="locationInput" type="text" placeholder="San Francisco, CA / Remote">
      </div>
      <div class="field">
        <label for="emailInput">Email</label>
        <input id="emailInput" type="email" placeholder="you@example.com">
      </div>
    </div>
    <div class="field-row">
      <div class="field">
        <label for="githubInput">GitHub URL</label>
        <input id="githubInput" type="text" placeholder="{GITHUB_OWNER}">
      </div>
      <div class="field">
        <label for="portfolioInput">Portfolio / Live Hub URL</label>
        <input id="portfolioInput" type="text" placeholder="{PORTFOLIO_BASE}/index.html">
      </div>
    </div>

    <h2>3. Track-Tailored Copy</h2>
    <div class="field">
      <label for="headlineInput">Resume Headline</label>
      <input id="headlineInput" type="text">
    </div>
    <div class="field">
      <label for="summaryInput">Executive Summary</label>
      <textarea id="summaryInput" rows="3"></textarea>
    </div>
    <div class="field">
      <label for="experienceInput">Experience &amp; Delivery Bullets (one bullet per line)</label>
      <textarea id="experienceInput" rows="5"></textarea>
      <div class="hint">Pre-populated for the selected track. Edits persist per track in <code>localStorage</code>.</div>
    </div>
    <div class="field">
      <label for="keywordsInput">ATS Keywords (comma-separated)</label>
      <input id="keywordsInput" type="text">
    </div>

    <label class="check-line">
      <input id="showBoundaryToggle" type="checkbox" checked>
      Include 1-line "What This Does Not Show" scope note on sheet
    </label>

    <div class="btn-row">
      <button id="printBtn" class="btn primary" type="button">Print / Save 1-Page PDF</button>
      <button id="copyTextBtn" class="btn" type="button">Copy Plain-Text ATS</button>
      <button id="downloadMdBtn" class="btn" type="button">Download .md</button>
      <button id="resetTrackBtn" class="btn" type="button">Reset Track Defaults</button>
    </div>
    <div id="statusBar" class="status-bar" role="status">Saved locally in browser localStorage.</div>

    <div class="boundary-box">
      <strong>What This Does Not Show:</strong> This builder packages deterministic local/CI engineering receipts and public hiring telemetry into a 1-page ATS-clean resume sheet. It does not claim unverified production ARR, multi-thousand-GPU cluster runs, legal bar admission (<code>NE02</code>), physical hardware/clinical regulatory certification (<code>JF07</code>, <code>JF08</code>, <code>JF10</code>), or active security clearances (<code>NE05</code>).
    </div>
  </aside>

  <section class="preview-stage" aria-label="1-Page Resume Preview">
    <div class="preview-toolbar no-print">
      <span id="previewMeta" class="preview-meta">Track JF01 · US Letter · 1-Page Print Preview</span>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <a id="packLink" class="btn" href="apply-packs/jf01_apply_pack.md">Open Track Apply Pack (.md)</a>
        <a id="pdfLink" class="btn" href="pdfs/JF01_Frontier_Research_Pretraining_Resume.pdf" download>Download Pre-Built PDF</a>
        <button id="printBtnTop" class="btn primary" type="button">Print / Save 1-Page PDF</button>
      </div>
    </div>

    <article id="resumeSheet" class="sheet" aria-label="Printable 1-Page Resume">
      <div class="r-head">
        <div class="r-name-row">
          <h2 id="rName" class="r-name"></h2>
          <span id="rTrackBadge" class="r-track-badge"></span>
        </div>
        <div id="rHeadline" class="r-headline"></div>
        <div id="rContact" class="r-contact"></div>
      </div>

      <section class="r-sec">
        <h3 class="r-sec-title">Summary</h3>
        <p id="rSummary" class="r-summary"></p>
      </section>

      <section class="r-sec">
        <h3 class="r-sec-title">Verified Engineering Proof &amp; Quantitative Receipts</h3>
        <div id="rReposBar" class="r-repos-bar"></div>
        <ul id="rReceipts" class="r-list"></ul>
      </section>

      <section class="r-sec">
        <h3 class="r-sec-title">Selected Experience &amp; Systems Delivery</h3>
        <div class="r-exp-head">
          <span id="rExpRole"></span>
          <span class="r-exp-sub">AI Engineering Portfolio &amp; Proof Ecosystem · 2025–2027</span>
        </div>
        <ul id="rExperience" class="r-list"></ul>
      </section>

      <section class="r-sec">
        <h3 class="r-sec-title">Core Technical &amp; Domain Keywords</h3>
        <p id="rKeywords" class="r-kw"></p>
      </section>

      <div id="rBoundary" class="r-boundary"></div>
    </article>
  </section>
</div>

<footer class="desk-footer no-print">
  <strong>What This Does Not Show:</strong> All resume edits stay strictly in your browser's <code>localStorage</code> with zero external CDNs, zero telemetry, and zero network requests. Every quantitative receipt pre-loaded into the 17 tracks reflects reproducible local/CI verification from the 9 public proof repositories—never fabricated production claims.
</footer>

<script>
const TRACKS = {tracks_json};
const STORAGE_KEY = "signal_desk_resume_builder_v1";
const GH_BASE = "{GITHUB_OWNER}";
const DEFAULT_PROFILE = {{
  name: "Your Name",
  location: "San Francisco, CA (or Remote)",
  email: "you@example.com",
  github: "{GITHUB_OWNER}",
  portfolio: "{PORTFOLIO_BASE}/index.html",
  paperSize: "letter",
  showBoundary: true,
  roleTitle: "Principal / Staff AI Systems Engineer"
}};

function esc(s) {{
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}}

function cleanTicks(s) {{
  return String(s || "").replace(/`([^`]+)`/g, "$1");
}}

function loadState() {{
  try {{
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return {{ profile: {{ ...DEFAULT_PROFILE }}, tracks: {{}}, activeTrack: "JF01" }};
    const parsed = JSON.parse(raw);
    return {{
      profile: {{ ...DEFAULT_PROFILE, ...(parsed.profile || {{}}) }},
      tracks: parsed.tracks || {{}},
      activeTrack: parsed.activeTrack || "JF01"
    }};
  }} catch (_) {{
    return {{ profile: {{ ...DEFAULT_PROFILE }}, tracks: {{}}, activeTrack: "JF01" }};
  }}
}}

let state = loadState();

function saveState(msg) {{
  try {{
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    if (msg) document.getElementById("statusBar").textContent = msg;
  }} catch (_) {{
    document.getElementById("statusBar").textContent = "Note: localStorage unavailable in this browser context.";
  }}
}}

function getTrack(id) {{
  return TRACKS.find(t => t.id === id) || TRACKS[0];
}}

function getTrackDraft(track) {{
  const saved = state.tracks[track.id] || {{}};
  return {{
    headline: saved.headline !== undefined ? saved.headline : track.headline,
    summary: saved.summary !== undefined ? saved.summary : track.default_summary,
    experience: saved.experience !== undefined ? saved.experience : track.default_experience.join("\\n"),
    keywords: saved.keywords !== undefined ? saved.keywords : track.keywords.join(", ")
  }};
}}

function populateTrackSelect() {{
  const sel = document.getElementById("trackSelect");
  const tech = TRACKS.filter(t => t.group === "technical");
  const exec = TRACKS.filter(t => t.group === "executive");
  sel.innerHTML =
    `<optgroup label="Technical Tracks (JF01–JF12)">` +
    tech.map(t => `<option value="${{esc(t.id)}}">${{esc(t.id)}} · ${{esc(t.title)}}</option>`).join("") +
    `</optgroup><optgroup label="Executive &amp; Non-Engineering (NE01–NE05)">` +
    exec.map(t => `<option value="${{esc(t.id)}}">${{esc(t.id)}} · ${{esc(t.title)}}</option>`).join("") +
    `</optgroup>`;
}}

function syncInputsFromState() {{
  const track = getTrack(state.activeTrack);
  const draft = getTrackDraft(track);
  document.getElementById("trackSelect").value = track.id;
  document.getElementById("paperSize").value = state.profile.paperSize || "letter";
  document.getElementById("roleTitleInput").value = state.profile.roleTitle || DEFAULT_PROFILE.roleTitle;
  document.getElementById("nameInput").value = state.profile.name;
  document.getElementById("locationInput").value = state.profile.location;
  document.getElementById("emailInput").value = state.profile.email;
  document.getElementById("githubInput").value = state.profile.github;
  document.getElementById("portfolioInput").value = state.profile.portfolio;
  document.getElementById("headlineInput").value = draft.headline;
  document.getElementById("summaryInput").value = draft.summary;
  document.getElementById("experienceInput").value = draft.experience;
  document.getElementById("keywordsInput").value = draft.keywords;
  document.getElementById("showBoundaryToggle").checked = Boolean(state.profile.showBoundary);
}}

function renderPreview() {{
  const track = getTrack(state.activeTrack);
  const draft = getTrackDraft(track);
  const p = state.profile;

  const sheet = document.getElementById("resumeSheet");
  sheet.classList.toggle("a4", p.paperSize === "a4");
  const sizeLabel = p.paperSize === "a4" ? "ISO A4" : "US Letter";
  document.getElementById("previewMeta").textContent =
    `Track ${{track.id}} · ${{track.title}} · ${{sizeLabel}} · 1-Page Preview`;
  document.getElementById("packLink").href = track.pack_href;
  document.getElementById("pdfLink").href = track.pdf_href;

  document.getElementById("rName").textContent = p.name || "Your Name";
  document.getElementById("rTrackBadge").textContent = `${{track.id}} · ${{track.title}}`;
  document.getElementById("rHeadline").textContent = draft.headline;

  const contactParts = [];
  if (p.location) contactParts.push(`<span>${{esc(p.location)}}</span>`);
  if (p.email) contactParts.push(`<a href="mailto:${{esc(p.email)}}">${{esc(p.email)}}</a>`);
  if (p.github) contactParts.push(`<a href="${{esc(p.github)}}" target="_blank" rel="noopener">${{esc(p.github.replace(/^https?:\\/\\//, ""))}}</a>`);
  if (p.portfolio) contactParts.push(`<a href="${{esc(p.portfolio)}}" target="_blank" rel="noopener">${{esc(p.portfolio.replace(/^https?:\\/\\//, ""))}}</a>`);
  document.getElementById("rContact").innerHTML = contactParts.join(" · ");

  document.getElementById("rSummary").textContent = draft.summary;

  const leadStr = track.lead_repos.map(r => `<span>${{esc(r)}}</span>`).join(", ");
  const secStr = track.secondary_repos.map(r => esc(r)).join(", ");
  document.getElementById("rReposBar").innerHTML =
    `Lead Proof Repos: ${{leadStr}}` + (secStr ? ` | Supporting: ${{secStr}}` : "");

  document.getElementById("rReceipts").innerHTML = track.receipts
    .map(r => `<li>${{esc(cleanTicks(r))}}</li>`)
    .join("");

  document.getElementById("rExpRole").textContent = p.roleTitle || DEFAULT_PROFILE.roleTitle;
  const expLines = draft.experience
    .split(/\\r?\\n/)
    .map(l => l.replace(/^[-*•]\\s*/, "").trim())
    .filter(Boolean);
  document.getElementById("rExperience").innerHTML = expLines
    .map(l => `<li>${{esc(cleanTicks(l))}}</li>`)
    .join("");

  document.getElementById("rKeywords").textContent = draft.keywords;

  const boundaryEl = document.getElementById("rBoundary");
  if (p.showBoundary) {{
    boundaryEl.style.display = "block";
    boundaryEl.innerHTML = `<strong>What This Does Not Show (${{esc(track.id)}} Scope Boundary):</strong> ${{esc(track.boundary)}}`;
  }} else {{
    boundaryEl.style.display = "none";
  }}
}}

function buildPlainTextResume() {{
  const track = getTrack(state.activeTrack);
  const draft = getTrackDraft(track);
  const p = state.profile;
  const expLines = draft.experience.split(/\\r?\\n/).map(l => l.replace(/^[-*•]\\s*/, "").trim()).filter(Boolean);
  const lines = [
    p.name || "Your Name",
    draft.headline,
    [p.location, p.email, p.github, p.portfolio].filter(Boolean).join(" | "),
    "",
    "SUMMARY",
    draft.summary,
    "",
    "VERIFIED ENGINEERING PROOF & QUANTITATIVE RECEIPTS",
    `Lead Repos: ${{track.lead_repos.join(", ")}} | Supporting: ${{track.secondary_repos.join(", ")}}`,
    ...track.receipts.map(r => `- ${{cleanTicks(r)}}`),
    "",
    "SELECTED EXPERIENCE & SYSTEMS DELIVERY",
    `${{p.roleTitle || DEFAULT_PROFILE.roleTitle}} | AI Engineering Portfolio & Proof Ecosystem (2025-2027)`,
    ...expLines.map(l => `- ${{cleanTicks(l)}}`),
    "",
    "CORE TECHNICAL & DOMAIN KEYWORDS",
    draft.keywords
  ];
  if (p.showBoundary) {{
    lines.push("", `WHAT THIS DOES NOT SHOW (${{track.id}}): ${{track.boundary}}`);
  }}
  return lines.join("\\n");
}}

function bindEvents() {{
  document.getElementById("trackSelect").addEventListener("change", e => {{
    state.activeTrack = e.target.value;
    syncInputsFromState();
    renderPreview();
    saveState(`Switched to ${{state.activeTrack}} and saved locally.`);
  }});

  const profileBindings = [
    ["paperSize", "paperSize"],
    ["roleTitleInput", "roleTitle"],
    ["nameInput", "name"],
    ["locationInput", "location"],
    ["emailInput", "email"],
    ["githubInput", "github"],
    ["portfolioInput", "portfolio"]
  ];
  profileBindings.forEach(([elId, key]) => {{
    document.getElementById(elId).addEventListener("input", e => {{
      state.profile[key] = e.target.value;
      renderPreview();
      saveState("Saved profile edits to localStorage.");
    }});
  }});

  document.getElementById("showBoundaryToggle").addEventListener("change", e => {{
    state.profile.showBoundary = e.target.checked;
    renderPreview();
    saveState("Updated scope boundary preference.");
  }});

  const trackBindings = [
    ["headlineInput", "headline"],
    ["summaryInput", "summary"],
    ["experienceInput", "experience"],
    ["keywordsInput", "keywords"]
  ];
  trackBindings.forEach(([elId, key]) => {{
    document.getElementById(elId).addEventListener("input", e => {{
      const tid = state.activeTrack;
      if (!state.tracks[tid]) state.tracks[tid] = {{}};
      state.tracks[tid][key] = e.target.value;
      renderPreview();
      saveState(`Saved ${{tid}} draft to localStorage.`);
    }});
  }});

  const doPrint = () => window.print();
  document.getElementById("printBtn").addEventListener("click", doPrint);
  document.getElementById("printBtnTop").addEventListener("click", doPrint);

  document.getElementById("copyTextBtn").addEventListener("click", () => {{
    const txt = buildPlainTextResume();
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(txt).then(() => {{
        document.getElementById("statusBar").textContent = "Copied ATS plain-text resume to clipboard.";
      }});
    }}
  }});

  document.getElementById("downloadMdBtn").addEventListener("click", () => {{
    const txt = buildPlainTextResume();
    const blob = new Blob([txt + "\\n"], {{ type: "text/markdown;charset=utf-8" }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `resume_${{state.activeTrack.toLowerCase()}}.md`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    document.getElementById("statusBar").textContent = `Downloaded resume_${{state.activeTrack.toLowerCase()}}.md.`;
  }});

  document.getElementById("resetTrackBtn").addEventListener("click", () => {{
    delete state.tracks[state.activeTrack];
    syncInputsFromState();
    renderPreview();
    saveState(`Reset ${{state.activeTrack}} copy to verified defaults.`);
  }});
}}

(function init() {{
  populateTrackSelect();
  const params = new URLSearchParams(window.location.search);
  const qTrack = (params.get("track") || "").toUpperCase();
  if (qTrack && TRACKS.some(t => t.id === qTrack)) {{
    state.activeTrack = qTrack;
  }}
  syncInputsFromState();
  bindEvents();
  renderPreview();
}})();
</script>
</body>
</html>
"""


def main() -> int:
    tracks_data = build_track_payload()
    html_content = render_html(tracks_data)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(html_content, encoding="utf-8", newline="\n")
    print(f"[OK] Generated {OUT_PATH.relative_to(REPO_ROOT)} ({len(tracks_data)} tracks, {len(html_content)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
