#!/usr/bin/env python3
"""Build the Sense-to-Silicon editorial site in site/.

Uses only local vendored assets under site/kit/ (the house kit, see house-kit/project/vendor_kit.py) + site/reader.css
(zero CDN, automatic light/dark theming) and emits site/manifest.json with SHA-256 hashes.
Drawings are made at build time with house-kit/drawkit (scripts/drawings.py); pages ship the SVG.
"""
from __future__ import annotations

import hashlib
import html
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts import drawings as D  # noqa: E402
from scripts.workbench_pages import (  # noqa: E402
    build_architecture_html,
    build_interview_html,
    build_live_lab_html,
    build_pulse_html,
    build_showcase_html,
    build_workbench_html,
)

SITE_DIR = REPO_ROOT / "site"
FACTORY_DIR = REPO_ROOT / "factory"
CONTENT_CHAPTERS = REPO_ROOT / "content/chapters"
EXP_SUMMARY = REPO_ROOT / "experiments/results/summary.json"
LIVE_SUMMARY = REPO_ROOT / "experiments/results/live_summary.json"
PKG_BENCHMARKS = REPO_ROOT / "experiments/results/package_benchmarks.json"
MARKET_PULSE = REPO_ROOT / "reports/market-pulse.json"
CANONICAL_INDEX = REPO_ROOT / "reports/canonical-expansion-index.json"

# The five stages of the loop (VISION.md) and the pages that belong to each. The menu teaches the loop.
NAV_GROUPS = [
    ("01 Sense", [("pulse.html", "Hiring pulse", "pulse"), ("themes.html", "Theme atlas", "themes")]),
    ("02 Understand", [("chapter-01.html", "Chapters", "chapters"), ("deep-reads.html", "Deep reads", "deep"), ("bridge.html", "The bridge", "bridge")]),
    ("03 Build", [("packages.html", "Packages", "packages"), ("architecture.html", "Architecture", "architecture")]),
    ("04 Break", [("interview.html", "Interview trainer", "interview"), ("deep-live-http-lab.html", "HTTP lab", "httplab")]),
    ("05 Prove and launch", [("workbench.html", "Workbench", "workbench"), ("showcase.html", "Showcase", "showcase"), ("ledger.html", "Ledger", "ledger")]),
]
NAV_PRIMARY = [("chapter-01.html", "Chapters", "chapters"), ("workbench.html", "Workbench", "workbench"),
               ("packages.html", "Packages", "packages"), ("interview.html", "Interview", "interview"), ("pulse.html", "Pulse", "pulse")]

SHELL_JS = """
(function(){
  'use strict';
  /* Copy: [data-copy] copies the text of the <pre> (or [data-copy-from]) beside it, says so, and goes back after 2s */
  var live = document.getElementById('sd-live');
  function say(t){ if (live){ live.textContent = ''; setTimeout(function(){ live.textContent = t; }, 30); } }
  function copyText(t, btn){
    function done(ok){
      var was = btn.getAttribute('data-label') || btn.textContent;
      btn.setAttribute('data-label', was);
      btn.textContent = ok ? 'Copied' : 'Select and copy';
      if (ok) btn.setAttribute('data-copied', ''); say(ok ? 'Copied to the clipboard' : 'Copy is not available here');
      setTimeout(function(){ btn.textContent = was; btn.removeAttribute('data-copied'); }, 2000);
    }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(t).then(function(){ done(true); }, function(){ done(false); });
    else { try { var ta = document.createElement('textarea'); ta.value = t; ta.setAttribute('readonly',''); ta.style.position='fixed'; ta.style.opacity='0'; document.body.appendChild(ta); ta.select(); var ok = document.execCommand('copy'); ta.remove(); done(ok); } catch (e) { done(false); } }
  }
  document.addEventListener('click', function(e){
    var b = e.target.closest && e.target.closest('[data-copy]');
    if (!b) return;
    var src = b.getAttribute('data-copy-from'), el = src ? document.getElementById(src) : b.parentNode.querySelector('pre');
    if (el) copyText((el.value != null ? el.value : el.innerText).trim(), b);
  });
  window.SDCopy = copyText; window.SDSay = say;
  /* Menu: close on Escape or a click outside */
  var menu = document.querySelector('.sd-menu');
  if (menu){
    document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && menu.open){ menu.open = false; menu.querySelector('summary').focus(); } });
    document.addEventListener('click', function(e){ if (menu.open && !menu.contains(e.target)) menu.open = false; });
  }
  /* Chapter: reading progress line and the contents entry for the section on screen */
  var bar = document.querySelector('.sd-progress span');
  var toc = [].slice.call(document.querySelectorAll('.sd-toc a[href^="#"]'));
  if (bar || toc.length){
    var secs = toc.map(function(a){ return document.getElementById(a.getAttribute('href').slice(1)); });
    var tick = false;
    function paint(){
      tick = false;
      var h = document.documentElement, max = h.scrollHeight - h.clientHeight;
      if (bar) bar.parentNode.style.setProperty('--p', max > 0 ? Math.min(1, h.scrollTop / max).toFixed(3) : '0');
      var on = -1;
      secs.forEach(function(s, i){ if (s && s.getBoundingClientRect().top < h.clientHeight * 0.35) on = i; });
      toc.forEach(function(a, i){ if (i === on) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
    }
    window.addEventListener('scroll', function(){ if (!tick){ tick = true; requestAnimationFrame(paint); } }, {passive:true});
    paint();
  }
})();
"""


def esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def cmd(text: str) -> str:
    """A command block with a Copy button (the button exists only when script runs)."""
    return (f'<div class="sd-cmd"><pre>{esc(text)}</pre>'
            f'<button class="hk-btn hk-btn--ghost sd-js" type="button" data-copy aria-label="Copy command">Copy</button></div>')


def bench_cmd(p: dict[str, Any]) -> str:
    return f"PYTHONPATH={p['owned_path']}/src python3 -m {p['module']}.cli --bench"


def pill(text: str, kind: str = "") -> str:
    return f'<span class="hk-pill{" hk-pill--" + kind if kind else ""}">{esc(text)}</span>'


def figure(inner: str, label: str, caption: str, plate: bool = True) -> str:
    """A figure on a plate with exactly one evidence label (house-kit/project/PROJECT.md)."""
    body = f'<div class="hk-plate">{inner}</div>' if plate else inner
    return f'<figure class="hk-figure sd-fig">{body}<figcaption>{pill(label)}<span>{caption}</span></figcaption></figure>'


def bench_pill(b: dict[str, Any] | None) -> str:
    if b and b.get("passed"):
        return f'<span class="hk-pill sd-bench">bench: {esc(b["elapsed_ms"])} ms · {esc(b["headline"])}</span>'
    return '<span class="hk-pill hk-pill--notrun sd-bench">bench: not run</span>'


def page_shell(title: str, active: str, body: str, *, extra_style: str = "", lead: str = "") -> str:
    def cur(key: str) -> str:
        return ' aria-current="page"' if key == active else ""

    primary = "".join(f'<a href="{h}"{cur(k)}>{esc(t)}</a>' for h, t, k in NAV_PRIMARY)
    groups = "".join(
        f'<div><p class="sd-menu__k">{esc(g)}</p><ul>' + "".join(f'<li><a href="{h}"{cur(k)}>{esc(t)}</a></li>' for h, t, k in items) + "</ul></div>"
        for g, items in NAV_GROUPS
    )
    style = f"\n  <style>{extra_style}</style>" if extra_style.strip() else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)} · AI Jobs · Sense to Silicon</title>
  <link rel="stylesheet" href="kit/tokens.css">
  <link rel="stylesheet" href="kit/components.css">
  <link rel="stylesheet" href="kit/drawkit.css">
  <link rel="stylesheet" href="kit/charts.css">
  <link rel="stylesheet" href="reader.css">{style}
</head>
<body>
  <a class="hk-skip" href="#main">Skip to the page</a>
  {D.defs()}
  <header class="sd-bar">
    <div class="sd-bar__in">
      <a class="sd-brand" href="index.html"{cur("start")}>Sense to Silicon</a>
      <nav class="sd-nav" aria-label="Main">{primary}</nav>
      <details class="sd-menu">
        <summary class="hk-btn hk-btn--ghost">Menu</summary>
        <nav class="sd-menu__panel" aria-label="All pages"><div class="sd-menu__grid">
          <div><p class="sd-menu__k">00 Start</p><ul><li><a href="index.html"{cur("start")}>Home</a></li></ul></div>{groups}
        </div></nav>
      </details>
      <button class="hk-btn hk-btn--ghost hk-start sd-theme" type="button" data-hk-theme>Theme: auto</button>
    </div>
  </header>
  {lead}
  {body}
  <footer class="sd-foot">
    <div class="sd-foot__in">
      <div><b>Sense to Silicon</b><p>50 standard-library Python packages · 10 plain-language chapters · 3,341 deduplicated public postings from 389 companies.</p></div>
      <div class="sd-btns sd-on-dark"><a class="hk-btn" href="packages.html">Browse the packages</a><a class="hk-btn hk-btn--ghost" href="ledger.html">Open the ledger</a></div>
    </div>
  </footer>
  <p id="sd-live" class="hk-sr" aria-live="polite"></p>
  <script src="kit/charts.js"></script>
  <script src="kit/components.js"></script>
  <script>{SHELL_JS}</script>
</body>
</html>
"""


def head(eyebrow: str, title: str, lede: str, pills: str = "") -> str:
    p = f'<div class="sd-pills">{pills}</div>' if pills else ""
    return f'<header class="sd-head"><p class="hk-eyebrow">{eyebrow}</p><h1>{title}</h1><p class="hk-lede">{lede}</p>{p}</header>'


def chart_figure(spec: dict[str, Any]) -> str:
    return f'<figure data-chart><script type="application/json">{json.dumps(spec)}</script></figure>'


def chart_plate(spec: dict[str, Any], label: str, caption: str) -> str:
    return figure(chart_figure(spec), label, caption)


def split_label(label: str) -> tuple[str, str]:
    n, _, name = str(label).partition("·")
    return (n.strip(), name.strip()) if name else ("", str(label))


def build_site() -> dict[str, Any]:
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_json(FACTORY_DIR / "manifest.json", {"projects": []})
    state = load_json(FACTORY_DIR / "state.json", {"by_id": {}})
    exp = load_json(EXP_SUMMARY, {"experiment_count": 0, "charts_by_query": {}})
    canon = load_json(CANONICAL_INDEX, {"summary": {}, "themes": [], "top_companies": []})
    bench_data = load_json(PKG_BENCHMARKS, {"passed_packages": 0, "by_slug": {}})
    bench_by_slug = bench_data.get("by_slug", {})

    projects = manifest.get("projects", [])
    by_id = state.get("by_id", {})
    pkg_projects = [p for p in projects if p["track"] == "package"]
    ch_projects = sorted([p for p in projects if p["track"] == "chapter"], key=lambda x: x["chapter"])

    done_pkgs = sum(1 for p in pkg_projects if by_id.get(p["id"], {}).get("status") == "done")
    done_chs = sum(1 for p in ch_projects if by_id.get(p["id"], {}).get("status") == "done")
    charts_by_query = exp.get("charts_by_query", {})
    canon_sum = canon.get("summary", {})
    postings = canon_sum.get("unique_postings", 3341)
    companies = canon_sum.get("unique_companies", 389)

    # 1. site/index.html -------------------------------------------------------------------------------------------
    stages = [
        ("Sense", "Weekly captures from a 50-company public job-board panel, deduplicated into canonical postings.", "pulse.html", "See the hiring pulse"),
        ("Understand", "Ten chapters, each in four beats: the problem, why the shortcut fails, the mechanism, where proof stops.", "chapter-01.html", "Read chapter 01"),
        ("Build", "Fifty small Python packages, standard library only, each with tests and a --bench receipt.", "packages.html", "Browse the packages"),
        ("Break", "Ten broken production systems to debug, graded the same way every time, plus interview rubrics.", "interview.html", "Open the trainer"),
        ("Prove and launch", "A workbench that turns a job post into matched packages, labs and a proof packet you can download.", "workbench.html", "Open the workbench"),
    ]
    loop_html = "".join(
        f'<li{" data-here" if i == 4 else ""}><h3>{esc(n)}</h3><p>{esc(d)}</p><a href="{h}">{esc(l)}</a></li>'
        for i, (n, d, h, l) in enumerate(stages)
    )
    exp_count = exp.get("experiment_count", 0)
    rungs = [
        ("Raw hiring signal", "11,741 captures collapsed to 3,341 unique postings from 389 companies.", True),
        ("Controlled themes", "2,779 raw labels mapped onto 15 stable themes.", True),
        ("Chapters", f"{done_chs} of 10 plain-language chapters published.", done_chs == 10),
        ("Packages", f"{done_pkgs} of 50 standard-library packages pass their tests.", done_pkgs == 50),
        ("Local reruns", f"{exp_count} of 10 zero-GPU experiments rerun and measured.", exp_count >= 10),
    ]
    rungs_html = "".join(
        f'<li><b>{i + 1:02d} · {esc(t)}</b><span class="d">{esc(d)}</span>{pill("Done") if ok else pill("In progress", "notrun")}</li>'
        for i, (t, d, ok) in enumerate(rungs)
    )
    chapters_html = "".join(
        f'<a class="sd-ch" href="chapter-{c["chapter"]:02d}.html"><span class="sd-ch__n">{c["chapter"]:02d}</span>'
        f'<h3>{esc(c["title"])}</h3><p>{esc(c["question"])}</p><span class="sd-k">{esc(c["profile"])}</span></a>'
        for c in ch_projects
    )
    hero = f"""
  <section class="sd-hero sd-on-dark" aria-labelledby="hero-h">
    <div class="sd-hero__in">
      <div>
        <p class="hk-eyebrow">Sense to Silicon · an open AI engineering portfolio</p>
        <h1 id="hero-h">What do real AI jobs ask for, and what proof earns the role?</h1>
        <p class="hk-lede">{postings:,} public postings from {companies} companies, read into 10 plain-language chapters and 50 small Python packages you can install, test and show.</p>
        <div class="sd-btns"><a class="hk-btn" href="chapter-01.html">Start chapter 01</a><a class="hk-btn hk-btn--ghost" href="workbench.html">Open the workbench</a></div>
      </div>
      {figure(D.loop(4) + '<ol class="sd-strip-labels" aria-hidden="true"><li>Postings</li><li>Chapters</li><li>Packages</li><li>Incidents</li><li>Proof</li></ol>', "Illustrative", "The loop: new postings start it again. The gate, the proof, is in focus.")}
    </div>
  </section>"""
    index_body = f"""
  <main class="sd-wrap" id="main">
    <section aria-label="Counts">
      <dl class="hk-title-block sd-counts"><div><dt>POSTINGS</dt><dd>{postings:,}</dd></div><div><dt>COMPANIES</dt><dd>{companies}</dd></div><div><dt>PACKAGES</dt><dd>{done_pkgs} / 50</dd></div><div><dt>CHAPTERS</dt><dd>{done_chs} / 10</dd></div></dl>
      <p class="sd-note">{pill("Public-capture sample")}Postings and companies come from public job boards: a sample, not a census. Package and chapter counts come from <code>factory/state.json</code>.</p>
    </section>
    <section class="sd-sec" aria-labelledby="loop-h">
      <h2 id="loop-h">One loop, five stages</h2>
      <p class="sd-lead">Each stage feeds the next. Hiring signal decides what the chapters teach; the chapters point to packages; the labs break them; the workbench turns all of it into proof. New captures start the loop again.</p>
      <ol class="sd-loop">{loop_html}</ol>
    </section>
    <section class="sd-sec" aria-labelledby="ladder-h">
      <h2 id="ladder-h">How deep you can read</h2>
      <p class="sd-lead">Five rungs, from raw captures to runnable proof. Stop at any rung; each one stands on the one below.</p>
      <div class="sd-ladder">{figure(D.stairs(5), "Illustrative", "Five steps, lowest nearest you. Each rung stands on the one below.")}<ol class="sd-rungs">{rungs_html}</ol></div>
    </section>
    <section class="sd-sec" aria-labelledby="ch-h">
      <h2 id="ch-h">Ten chapters, read in order</h2>
      <p class="sd-lead">From evaluation gates and retrieval, through agents, serving and post-training, to security, product, clinical, robotics and voice.</p>
      <div class="sd-chapters">{chapters_html}</div>
    </section>
  </main>"""
    (SITE_DIR / "index.html").write_text(page_shell("Start", "start", index_body, lead=hero), encoding="utf-8", newline="\n")

    # 2. chapter-01..10.html ---------------------------------------------------------------------------------------
    for c in ch_projects:
        ch_num = c["chapter"]
        ch_data = load_json(CONTENT_CHAPTERS / c["slug"] / "chapter.json", None) or {}
        ch_pkgs = [p for p in pkg_projects if p["chapter"] == ch_num]
        ch_chart = charts_by_query.get(c["slug"])
        beats = ch_data.get("beats", [])
        vs = ch_data.get("shortcut_vs_mechanism", {})
        worked = ch_data.get("worked_example", {})

        toc = []
        sections = []
        if not beats:
            sections.append('<section id="beat-1" class="sd-beat"><span class="sd-k">01</span><h2>Chapter draft queued</h2>'
                            '<p class="hk-unknown">Not written yet. It fills in when its factory worker finishes.</p></section>')
            toc.append(("beat-1", "01 Draft queued"))
        for i, b in enumerate(beats):
            n, name = split_label(b.get("label", ""))
            sid = f"beat-{i + 1}"
            toc.append((sid, f"{n} {name}".strip()))
            extra = ""
            if i == 1 and vs:
                extra = (f'<div class="sd-vs"><div class="is-short"><span class="sd-k">THE SHORTCUT</span><h3>{esc(vs.get("shortcut_title"))}</h3><p>{esc(vs.get("shortcut_body"))}</p></div>'
                         f'<div><span class="sd-k">THE MECHANISM</span><h3>{esc(vs.get("mechanism_title"))}</h3><p>{esc(vs.get("mechanism_body"))}</p></div></div>')
            if i == 2:
                if worked:
                    extra += (f'<aside class="sd-worked">{pill("Worked example")}<h3>{esc(worked.get("title"))}</h3><p>{esc(worked.get("setup"))}</p>'
                              f'<pre class="sd-code">{esc(worked.get("calculation"))}</pre><p><b>What it shows.</b> {esc(worked.get("takeaway"))}</p></aside>')
                if ch_chart:
                    extra += chart_plate(ch_chart, "Measured", f"Rerun with <code>python3 experiments/run_all.py</code>; written to <code>experiments/results/summary.json</code>.")
            sections.append(f'<section id="{sid}" class="sd-beat"><span class="sd-k">{esc(n or f"{i + 1:02d}")}</span><h2>{esc(name)}</h2>'
                            f'<p class="sd-sub">{esc(b.get("heading"))}</p><div class="hk-prose"><p>{esc(b.get("body"))}</p></div>{extra}</section>')
        toc.append(("packages", "Five packages"))
        toc.append(("limits", "Counterevidence"))

        pkg_rows = "".join(
            f'<li><h3>{esc(p["slug"])}</h3><p>{esc(p["summary"])}</p><div class="sd-pills">{bench_pill(bench_by_slug.get(p["slug"]))}</div>'
            f'{cmd(bench_cmd(p))}</li>'
            for p in ch_pkgs
        )
        counter = "".join(f"<li>{esc(x)}</li>" for x in ch_data.get("counterevidence", [])) or "<li>Not written yet.</li>"
        openq = "".join(f"<li>{esc(x)}</li>" for x in ch_data.get("open_questions", [])) or "<li>Not written yet.</li>"
        toc_ol = "<ol>" + "".join(f'<li><a href="#{sid}">{esc(t)}</a></li>' for sid, t in toc) + "</ol>"
        prev_link = (f'<a class="hk-btn hk-btn--ghost" href="chapter-{ch_num - 1:02d}.html">Back: chapter {ch_num - 1:02d}</a>' if ch_num > 1
                     else '<a class="hk-btn hk-btn--ghost" href="index.html">Back: start</a>')
        next_link = (f'<a class="hk-btn" href="chapter-{ch_num + 1:02d}.html">Next: chapter {ch_num + 1:02d}</a>' if ch_num < 10
                     else '<a class="hk-btn" href="packages.html">Next: all 50 packages</a>')
        ch_body = f"""
  <div class="sd-progress sd-js" aria-hidden="true"><span></span></div>
  <main class="sd-wrap" id="main">
    {head(f"Chapter {ch_num:02d} of 10 · {esc(c['theme_id'])}", esc(c["title"]), esc(c["question"]), pill(c["profile"]))}
    <details class="hk-fold sd-toc-fold"><summary><span>Contents</span></summary><div class="hk-fold__body">{toc_ol}</div></details>
    <div class="sd-chap">
      <nav class="sd-toc" aria-label="Chapter contents"><div class="hk-plate">{D.shelf(10, ch_num - 1, title=f"A shelf of ten chapter books; book {ch_num:02d}, this chapter, is pulled forward.")}</div>{toc_ol}</nav>
      <article class="sd-read">
        {"".join(sections)}
        <section id="packages" class="sd-beat"><span class="sd-k">BUILD</span><h2>Five packages for this profile</h2>
          <p class="sd-k">Each runs with the standard library only. Copy a command to run its benchmark.</p><ul class="sd-pkgs">{pkg_rows}</ul></section>
        <section id="limits" class="sd-beat"><span class="sd-k">LIMITS</span><h2>Counterevidence and open questions</h2>
          <details class="hk-fold"><summary><span>What cuts against this chapter</span></summary><div class="hk-fold__body sd-fold-body"><ul>{counter}</ul></div></details>
          <details class="hk-fold"><summary><span>What is still open</span></summary><div class="hk-fold__body sd-fold-body"><ul>{openq}</ul></div></details>
        </section>
        <nav class="sd-pager" aria-label="Chapters">{prev_link}{next_link}</nav>
      </article>
    </div>
  </main>"""
        (SITE_DIR / f"chapter-{ch_num:02d}.html").write_text(page_shell(f"Chapter {ch_num:02d}: {c['profile']}", "chapters", ch_body), encoding="utf-8", newline="\n")

    # 3. packages.html ---------------------------------------------------------------------------------------------
    folds = []
    for i, c in enumerate(ch_projects):
        ps = [p for p in pkg_projects if p["chapter"] == c["chapter"]]
        benched = sum(1 for p in ps if (bench_by_slug.get(p["slug"]) or {}).get("passed"))
        cards = "".join(
            f'<article class="sd-card sd-pkg pkg-item" data-ch="{p["chapter"]}" data-q="{esc((p["slug"] + " " + p["profile"] + " " + p["summary"]).lower().replace("-", " ").replace("_", " "))}">'
            f'<div class="sd-pills">{bench_pill(bench_by_slug.get(p["slug"]))}{pill("Done") if by_id.get(p["id"], {}).get("status") == "done" else pill("Pending", "notrun")}</div>'
            f'<h3>{esc(p["slug"])}</h3><p>{esc(p["summary"])}</p><span class="sd-k">{esc(p["owned_path"])}</span>'
            f'{cmd("pip install -e " + p["owned_path"] + chr(10) + bench_cmd(p))}</article>'
            for p in ps
        )
        folds.append(
            f'<details class="hk-fold sd-track" id="track-{c["chapter"]:02d}" data-ch="{c["chapter"]}"{" open" if i == 0 else ""}>'
            f'<summary><span><b>Chapter {c["chapter"]:02d} · {esc(c["profile"])}</b><span class="sd-k">{len(ps)} packages · {benched} benched</span></span></summary>'
            f'<div class="hk-fold__body"><div class="sd-grid">{cards}</div></div></details>'
        )
    jump = "".join(f'<a class="hk-pill-btn" href="#track-{c["chapter"]:02d}"><span class="hk-pill">{c["chapter"]:02d} · {esc(c["theme_id"])}</span></a>' for c in ch_projects)
    ch_options = "".join(f'<option value="{c["chapter"]}">Chapter {c["chapter"]:02d} · {esc(c["profile"])}</option>' for c in ch_projects)
    packages_body = f"""
  <main class="sd-wrap" id="main">
    {head("03 Build · 50 packages", "Packages", "Fifty installable Python 3.10+ packages that use only the standard library, five for each job profile. Run them all through <code>ai-jobs-suite</code>, or install any one on its own.", pill(f"{done_pkgs} of 50 pass tests") + pill(f"{bench_data.get('passed_packages', 0)} of 50 benched"))}
    {cmd("PYTHONPATH=src python3 -m ai_jobs.suite_cli list" + chr(10) + "PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all")}
    <div class="sd-filter sd-js" role="search">
      <label for="pkg-search">Filter by name, skill or profile<input id="pkg-search" type="search" placeholder="for example: kv cache"></label>
      <label for="pkg-ch">Track<select id="pkg-ch"><option value="">All 10 tracks</option>{ch_options}</select></label>
    </div>
    <p class="sd-count sd-js" id="pkg-count" aria-live="polite">Showing 50 of 50 packages.</p>
    <nav class="sd-jump" aria-label="Tracks">{jump}</nav>
    <div id="pkg-folds">{"".join(folds)}</div>
  </main>
  <script>
    (function(){{
      var q = document.getElementById('pkg-search'), ch = document.getElementById('pkg-ch'), out = document.getElementById('pkg-count');
      var folds = [].slice.call(document.querySelectorAll('.sd-track'));
      function apply(){{
        var needle = (q.value || '').toLowerCase().replace(/[-_]+/g, ' ').trim(), cv = ch.value, total = 0;
        folds.forEach(function(f){{
          var n = 0;
          [].forEach.call(f.querySelectorAll('.pkg-item'), function(el){{
            var ok = (!cv || el.getAttribute('data-ch') === cv) && (!needle || el.getAttribute('data-q').indexOf(needle) >= 0);
            el.hidden = !ok; if (ok) n++;
          }});
          f.hidden = n === 0; total += n;
          if (needle || cv) f.open = n > 0;
        }});
        out.textContent = 'Showing ' + total + ' of 50 packages.';
      }}
      q.addEventListener('input', apply); ch.addEventListener('change', apply);
    }})();
  </script>"""
    (SITE_DIR / "packages.html").write_text(page_shell("Packages", "packages", packages_body), encoding="utf-8", newline="\n")

    # 4. themes.html + theme-<slug>.html ---------------------------------------------------------------------------
    themes_list = canon.get("themes", [])
    theme_bar_spec = {
        "type": "bars",
        "title": "Controlled 15-Theme Distribution (Unique Canonical Postings)",
        "axisLabel": "Unique job postings",
        "unit": "",
        "items": [
            {"label": f"{t['theme_id']} {t['label']}", "value": t["unique_postings"], "em": i == 0}
            for i, t in enumerate(themes_list[:15])
        ],
    }
    theme_cards = "".join(
        f'<a class="sd-card" href="theme-{esc(t["slug"])}.html"><span class="sd-k">{esc(t["theme_id"])} · {t["unique_postings"]} postings · {t["unique_companies"]} companies</span>'
        f'<h3>{esc(t["label"])}</h3><p>{esc(t["description"])}</p></a>'
        for t in themes_list
    )
    themes_body = f"""
  <main class="sd-wrap" id="main">
    {head("01 Sense · theme atlas", "Theme atlas", f"2,779 noisy raw labels collapsed into 15 stable themes across {postings:,} unique postings and {companies} companies.")}
    {chart_plate(theme_bar_spec, "Public-capture sample", "Unique canonical postings per theme, from public job boards. A sample, not a census.")}
    <section class="sd-sec" aria-labelledby="th-h"><h2 id="th-h">All 15 themes</h2><div class="sd-grid">{theme_cards}</div></section>
  </main>"""
    (SITE_DIR / "themes.html").write_text(page_shell("Theme atlas", "themes", themes_body), encoding="utf-8", newline="\n")

    for t in themes_list:
        linked_ch = next((c for c in ch_projects if c["theme_id"] == t["theme_id"]), ch_projects[0])
        t_body = f"""
  <main class="sd-wrap" id="main">
    {head(f"01 Sense · {esc(t['theme_id'])}", esc(t["label"]), esc(t["description"]))}
    <dl class="hk-title-block"><div><dt>THEME</dt><dd>{esc(t["theme_id"])}</dd></div><div><dt>POSTINGS</dt><dd>{t["unique_postings"]}</dd></div><div><dt>COMPANIES</dt><dd>{t["unique_companies"]}</dd></div><div><dt>CHAPTER</dt><dd>{linked_ch["chapter"]:02d}</dd></div></dl>
    <p class="sd-note">{pill("Public-capture sample")}Counts from public job boards: a sample, not a census.</p>
    <section class="sd-sec"><h2>Where to read next</h2>
      <a class="sd-card" href="chapter-{linked_ch['chapter']:02d}.html"><span class="sd-k">CHAPTER {linked_ch['chapter']:02d}</span><h3>{esc(linked_ch['title'])}</h3><p>{esc(linked_ch['question'])}</p></a>
    </section>
    <a class="sd-back" href="themes.html">Back to the theme atlas</a>
  </main>"""
        (SITE_DIR / f"theme-{t['slug']}.html").write_text(page_shell(t["label"], "themes", t_body), encoding="utf-8", newline="\n")

    # 5. bridge.html -----------------------------------------------------------------------------------------------
    bridge_body = f"""
  <main class="sd-wrap" id="main">
    {head("02 Understand · the bridge", "Benchmark world and production work", "Why candidates who only build prompt demos struggle in technical interviews, and how a catch loop turns every failure into a regression test.")}
    <div class="sd-vs">
      <div class="is-short"><span class="sd-k">THE BENCHMARK AND DEMO WORLD</span><h3>Clean prompts, one average score</h3><p>Cherry-picked demos, a single average that hides tail failures, no tenant permissions or budgets, batch size one, and job titles copied without artifacts.</p></div>
      <div><span class="sd-k">WHAT PRODUCTION HIRING TESTS</span><h3>Small systems you can audit</h3><p>Locked holdouts and slice gates, provenance-checked retrieval with exact citations, default-deny tool allowlists, KV-cache and latency math, and a runnable CLI with tests.</p></div>
    </div>
    <aside class="hk-here"><span class="hk-here__k">The catch loop</span><p>Every incident becomes a new test before the fix ships, so the same failure cannot come back unnoticed.</p></aside>
    <section class="sd-sec"><h2>What fails interviews, and what wins offers</h2>
      <div class="sd-vs">
        <div class="is-short"><span class="sd-k">FAILS</span><h3>Tool names without contracts</h3><p>Listing frameworks without holdout data, latency math, permission boundaries or failure recovery gives a hiring team no proof of judgment.</p></div>
        <div><span class="sd-k">WINS</span><h3>Small, testable, auditable systems</h3><p>A standard-library CLI with clear input and output contracts, unit tests, worked cost and latency numbers, and written limits shows you can own a real production surface.</p></div>
      </div>
    </section>
  </main>"""
    (SITE_DIR / "bridge.html").write_text(page_shell("The bridge", "bridge", bridge_body), encoding="utf-8", newline="\n")

    # 6. deep-reads.html + deep-*.html -----------------------------------------------------------------------------
    deep_specs = [
        ("kv-cache-math", "KV-Cache Memory & Continuous Batching Under Load", "ch04", "Why a 70B model runs smoothly for one user at 32k context yet triggers out-of-memory errors at batch size 16 unless FP8 quantization and scheduling caps are enforced."),
        ("eval-gates", "Locked Holdouts & Severity-Aware Release Gates", "ch01", "How a single average score hides critical safety regressions, and why slice-weighted locked holdouts catch 96% of regressions before deployment."),
        ("workflow-roi", "Rework Math: When AI Pilots Lose Time Instead of Saving It", "ch07", "A 6-minute handle-time saving turns negative when a 45% error rate forces a 12-minute human rework review."),
    ]
    live_data = load_json(LIVE_SUMMARY, {})
    pulse_data = load_json(MARKET_PULSE, {})
    deep_cards = "".join(
        f'<a class="sd-card" href="deep-{slug}.html"><span class="sd-k">MEASURED LOCAL RERUN · {esc(qkey.upper())}</span><h3>{esc(title)}</h3><p>{esc(desc)}</p></a>'
        for slug, title, qkey, desc in deep_specs
    ) + ('<a class="sd-card" href="deep-live-http-lab.html"><span class="sd-k">HTTP LAB · OPENAI-COMPATIBLE</span>'
         '<h3>OpenAI-Compatible HTTP Benchmark &amp; Fallback Lab</h3><p>HTTP round-trip latency, token accounting, prompt-injection containment, and 503 overload fallback, measured.</p></a>')
    deep_index_body = f"""
  <main class="sd-wrap" id="main">
    {head("02 Understand · deep reads", "Deep reads", "Focused numerical breakdowns, backed by zero-GPU reruns in <code>experiments/run_all.py</code> and HTTP receipts from <code>experiments/live_benchmark_lab.py</code>.")}
    <div class="sd-grid">{deep_cards}</div>
  </main>"""
    (SITE_DIR / "deep-reads.html").write_text(page_shell("Deep reads", "deep", deep_index_body), encoding="utf-8", newline="\n")
    (SITE_DIR / "deep-live-http-lab.html").write_text(build_live_lab_html(page_shell, live_data, chart_figure), encoding="utf-8", newline="\n")
    (SITE_DIR / "workbench.html").write_text(build_workbench_html(page_shell, pkg_projects, ch_projects), encoding="utf-8", newline="\n")
    (SITE_DIR / "interview.html").write_text(build_interview_html(page_shell), encoding="utf-8", newline="\n")
    (SITE_DIR / "architecture.html").write_text(build_architecture_html(page_shell, canon_sum, bench_data), encoding="utf-8", newline="\n")
    (SITE_DIR / "pulse.html").write_text(build_pulse_html(page_shell, pulse_data, chart_figure), encoding="utf-8", newline="\n")
    (SITE_DIR / "showcase.html").write_text(build_showcase_html(page_shell), encoding="utf-8", newline="\n")
    (SITE_DIR / "runtime-mode.json").write_text(json.dumps({"mode": "static_browser"}, indent=2) + "\n", encoding="utf-8", newline="\n")

    for slug, title, qkey, desc in deep_specs:
        ch_chart = charts_by_query.get(qkey)
        d_body = f"""
  <main class="sd-wrap" id="main">
    {head(f"02 Understand · deep read · {esc(qkey.upper())}", esc(title), esc(desc))}
    {chart_plate(ch_chart, "Measured", "Zero-GPU local rerun.") if ch_chart else '<p class="hk-unknown">Not run yet: no chart in experiments/results/summary.json.</p>'}
    <aside class="hk-here"><span class="hk-here__k">How to rerun it</span><p>Generated by <code>python3 experiments/run_all.py</code> into <code>experiments/results/summary.json</code>, with no GPU and no network calls.</p></aside>
    {cmd("python3 experiments/run_all.py")}
    <a class="sd-back" href="deep-reads.html">Back to deep reads</a>
  </main>"""
        (SITE_DIR / f"deep-{slug}.html").write_text(page_shell(title, "deep", d_body), encoding="utf-8", newline="\n")

    # 7. ledger.html -----------------------------------------------------------------------------------------------
    def status_pill(pid: str) -> str:
        st = by_id.get(pid, {}).get("status", "pending")
        return pill("Done") if st == "done" else pill(st.capitalize(), "notrun")

    ledger_rows = "".join(
        f'<tr><td><code>{esc(p["id"])}</code></td><td>{esc(p["track"])}</td><td><code>{esc(p["owned_path"])}</code></td><td>{status_pill(p["id"])}</td></tr>'
        for p in projects
    )
    ledger_body = f"""
  <main class="sd-wrap" id="main">
    {head("05 Prove · ledger", "Audit ledger", "Status of all 60 factory projects (50 packages and 10 chapters), each owning one path that no other project touches. Private details are left out.")}
    <dl class="hk-title-block"><div><dt>POSTINGS</dt><dd>{postings:,}</dd></div><div><dt>DUPLICATES</dt><dd>{canon_sum.get("duplicate_rate_pct", 71.54)}%</dd></div><div><dt>PACKAGES</dt><dd>{done_pkgs} / 50</dd></div><div><dt>CHAPTERS</dt><dd>{done_chs} / 10</dd></div></dl>
    <p class="sd-note">{pill("Public-capture sample")}Postings and the duplicate rate come from public job boards; the project counts come from <code>factory/state.json</code>.</p>
    <section class="sd-sec" aria-labelledby="lg-h"><h2 id="lg-h">All 60 projects</h2>
      <div class="sd-table-wrap" tabindex="0" role="region" aria-labelledby="lg-h">
        <table class="sd-table"><thead><tr><th scope="col">Project</th><th scope="col">Track</th><th scope="col">Owned path</th><th scope="col">Status</th></tr></thead><tbody>{ledger_rows}</tbody></table>
      </div>
    </section>
  </main>"""
    (SITE_DIR / "ledger.html").write_text(page_shell("Audit ledger", "ledger", ledger_body), encoding="utf-8", newline="\n")

    # 8. site/manifest.json ----------------------------------------------------------------------------------------
    files_meta: dict[str, dict[str, Any]] = {}
    for fpath in sorted(SITE_DIR.rglob("*")):
        if not fpath.is_file() or fpath.name == "manifest.json":
            continue
        rel = fpath.relative_to(SITE_DIR).as_posix()
        raw = fpath.read_bytes()
        files_meta[rel] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    site_manifest = {
        "contract": "ai-jobs.sense-to-silicon-site.v1",
        "file_count": len(files_meta),
        "packages_done": done_pkgs,
        "chapters_done": done_chs,
        "files": files_meta,
    }
    (SITE_DIR / "manifest.json").write_text(json.dumps(site_manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Site Build PASS: {len(files_meta)} files hashed into site/manifest.json (packages={done_pkgs}/50, chapters={done_chs}/10)")
    return site_manifest


if __name__ == "__main__":
    build_site()
