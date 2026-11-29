#!/usr/bin/env python3
"""Concept boards (METHOD.md step 1): three concepts per page family, as working HTML on the kit. Not published.

    python3 design/concepts/build.py      ->  design/concepts/<family>.html
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))
from scripts import drawings as D  # noqa: E402

HEAD = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="../../site/kit/tokens.css"><link rel="stylesheet" href="../../site/kit/components.css">
<link rel="stylesheet" href="../../site/kit/drawkit.css"><link rel="stylesheet" href="board.css"></head><body>"""


def page(title: str, n: int, lede: str, concepts: list[str], picked: str = "") -> str:
    return (HEAD.format(title=title) + D.defs() +
            f'<header class="hk-wrap cb-head"><p class="hk-eyebrow">Concept board {n} of 5 · not published</p>'
            f'<h1>{title}</h1><p class="hk-lede">{lede}</p>{picked}</header>'
            f'<main class="hk-wrap">{"".join(concepts)}</main></body></html>')


def concept(letter: str, name: str, brief: dict[str, str], mock: str) -> str:
    dl = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in brief.items())
    return (f'<article class="cb-c" id="c{letter.lower()}"><header><span class="hk-pill">Concept {letter}</span><h2>{name}</h2></header>'
            f'<dl class="cb-brief">{dl}</dl><div class="cb-mock">{mock}</div></article>')


def fig(svg: str, label: str, cap: str) -> str:
    return f'<figure class="hk-figure"><div class="hk-plate">{svg}</div><figcaption><span class="hk-pill">{label}</span>{cap}</figcaption></figure>'


def code(cmd: str) -> str:
    return f'<div class="m-code"><code>{cmd}</code><button class="hk-btn hk-btn--ghost" type="button">Copy</button></div>'


STAGES = [("01", "Sense", "Weekly public job-board captures, deduplicated."),
          ("02", "Understand", "Ten chapters in four beats each."),
          ("03", "Build", "Fifty small Python packages, standard library only."),
          ("04", "Break", "Ten broken systems to debug and defend."),
          ("05", "Prove and launch", "A workbench that turns a job post into runnable proof.")]


def steps(here: int) -> str:
    return '<ol class="hk-steps">' + "".join(
        f'<li{" data-state=here" if i == here else ""}><span class="hk-steps__i">{n} {s}</span></li>' for i, (n, s, _) in enumerate(STAGES)) + "</ol>"


# ---------------------------------------------------------------- 1. landing
def landing() -> str:
    a = concept("A", "The loop", {
        "Reader sees first": "The question, answered in one line, on an espresso band.",
        "The one drawing": "Five stations on one ground with a dashed return path.",
        "The one interaction": "None above the fold. Two links: start reading, open the workbench.",
        "Phone view": "Band stacks: question, answer, buttons, then the drawing on its plate.",
        "In focus (rust)": "Station 05, the proof: the step that turns reading into something a hiring team can check.",
    }, f"""<section class="m-band"><div class="m-split"><div>
      <p class="hk-eyebrow">Sense to Silicon</p>
      <h3 class="hk-answer" style="font-size:var(--t-h1)">What do AI jobs ask for, and what proof earns one?</h3>
      <p class="hk-lede">3,341 public postings from 389 companies, read into 10 chapters and 50 small packages you can run.</p>
      <div class="m-row"><a class="hk-btn" href="#">Start chapter 01</a><a class="hk-btn hk-btn--ghost" href="#">Open the workbench</a></div>
    </div>{fig(D.loop(4), "Illustrative", "The five stages. Station 05 is the proof.")}</div></section>
    <div class="m-in">{steps(4)}</div>""")

    b = concept("B", "The ladder", {
        "Reader sees first": "One large number and what it became: 3,341 postings into 10 chapters into 50 packages.",
        "The one drawing": "Five plates stacked on posts: the reading-depth ladder.",
        "The one interaction": "Each rung is a link down the page.",
        "Phone view": "Number, then the ladder drawing at full width, then the rungs as a list.",
        "In focus (rust)": "The top rung, runnable proof.",
    }, f"""<section class="m-in"><div class="m-split"><div>
      <p class="hk-eyebrow">Sense to Silicon · reading depth</p>
      <p class="hk-answer">3,341</p>
      <p class="hk-lede">unique public postings, read into <b>10 chapters</b> and <b>50 packages</b>. Climb as far as you need.</p>
      <ol class="hk-steps" style="flex-direction:column"><li><span class="hk-steps__i">Raw hiring signal</span></li><li><span class="hk-steps__i">15 stable themes</span></li>
      <li><span class="hk-steps__i">10 chapters</span></li><li><span class="hk-steps__i">50 packages</span></li><li data-state="here"><span class="hk-steps__i">Runnable proof</span></li></ol>
    </div>{fig(D.stairs(5, 4), "Illustrative", "Five rungs; the top one is runnable proof.")}</div></section>""")

    c = concept("C", "The receipt", {
        "Reader sees first": "The question, then a drawing-sheet title block with the four counts.",
        "The one drawing": "A tray of ten cells, one per chapter.",
        "The one interaction": "The cells are the chapter list; chapter 01 says start here.",
        "Phone view": "Title block folds to 2 x 2; tray drawing; chapter list.",
        "In focus (rust)": "Chapter 01, where a new reader starts.",
    }, f"""<section class="m-in">
      <p class="hk-eyebrow">Sense to Silicon</p>
      <h3 style="font-size:var(--t-h1)">What do AI jobs ask for, and what proof earns one?</h3>
      <dl class="hk-title-block"><div><dt>POSTINGS</dt><dd>3,341</dd></div><div><dt>COMPANIES</dt><dd>389</dd></div><div><dt>PACKAGES</dt><dd>50 / 50</dd></div><div><dt>CHAPTERS</dt><dd>10 / 10</dd></div></dl>
      <div class="m-split">{fig(D.shelf(10, 0, True), "Illustrative", "Ten chapters. Start with 01.")}
      <div class="m-grid"><div class="m-card"><span class="m-k">CH 01 · START HERE</span><h3>Eval gates</h3></div><div class="m-card"><span class="m-k">CH 02</span><h3>Retrieval</h3></div></div></div>
    </section>""")
    return page("Landing page: three concepts", 1,
                "The front door. It has to say what this is in one line, show the five-stage loop, and get a reader into chapter 01 or the workbench.",
                [a, b, c])


# ---------------------------------------------------------------- 2. chapter
PROSE = ("A prompt change lifts the average pass rate from 89% to 92%. Two critical safety cases now fail. "
         "The average went up, so the dashboard says ship. The slice that matters says stop.")


def chapter() -> str:
    a = concept("A", "Beat rail on top", {
        "Reader sees first": "Chapter number, title, the question, then a four-step rail.",
        "The one drawing": "None at the top; the measured chart sits in beat 03.",
        "The one interaction": "The rail sticks under the bar and marks the beat on screen.",
        "Phone view": "The rail becomes a vertical list once, then scrolls away.",
        "In focus (rust)": "Nothing in rust on the rail; rust only on the measured bar in the chart.",
    }, f"""<div class="m-in"><p class="hk-eyebrow">Chapter 01 of 10 · Evaluation and observability</p>
      <h3 style="font-size:var(--t-h1)">Release gates that see the slice</h3>
      <ol class="hk-steps"><li data-state="done"><a href="#">The problem</a></li><li data-state="here"><a href="#">Why the shortcut fails</a></li><li><a href="#">The mechanism</a></li><li><a href="#">Where proof stops</a></li></ol>
      <div class="hk-prose"><aside class="hk-margin"><b>Counterevidence.</b> Small slices are noisy; a gate can block a safe change.</aside><p>{PROSE}</p><p>{PROSE}</p></div></div>""")

    b = concept("B", "Contents in a side column", {
        "Reader sees first": "Title and question; a contents column on the left with a progress line.",
        "The one drawing": "The four-beat slabs, small, at the head of the contents.",
        "The one interaction": "Contents links stay in view while reading (sticky on wide screens).",
        "Phone view": "Contents becomes a fold above the text: closed by default.",
        "In focus (rust)": "The shortcut beat in the slab drawing: the idea the chapter turns on.",
    }, f"""<div class="m-in m-side"><nav class="m-toc" aria-label="Contents">{D.shelf(10, 0)}<ol>
      <li><a href="#">01 The problem</a></li><li><a href="#" aria-current="true">02 Why the shortcut fails</a></li><li><a href="#">03 The mechanism</a></li><li><a href="#">04 Where proof stops</a></li><li><a href="#">Packages</a></li><li><a href="#">Counterevidence</a></li></ol></nav>
      <div><p class="hk-eyebrow">Chapter 01 of 10</p><h3 style="font-size:var(--t-h1)">Release gates that see the slice</h3>
      <aside class="hk-here"><span class="hk-here__k">This chapter</span><p>Why an average score hides the failures that matter, and the gate that catches them.</p></aside>
      <div class="hk-prose"><p>{PROSE}</p><p>{PROSE}</p></div></div></div>""")

    c = concept("C", "Drawing first, beats in folds", {
        "Reader sees first": "A full-width plate of the four slabs, labelled by the list under it.",
        "The one drawing": "The four-beat slabs with a hatched cell for what is not yet known.",
        "The one interaction": "Each beat is a native fold: open one at a time, works without script.",
        "Phone view": "Short page: drawing, then four closed folds.",
        "In focus (rust)": "The shortcut beat.",
    }, f"""<div class="m-in"><p class="hk-eyebrow">Chapter 01 of 10</p><h3 style="font-size:var(--t-h1)">Release gates that see the slice</h3>
      {fig(D.shelf(10, 0), "Illustrative", "Four beats; the hatched cell is what is not yet known.")}
      <details class="hk-fold" open><summary><span>01 The problem</span></summary><div class="hk-fold__body"><p>{PROSE}</p></div></details>
      <details class="hk-fold"><summary><span>02 Why the shortcut fails</span></summary><div class="hk-fold__body"><p>{PROSE}</p></div></details>
      <details class="hk-fold"><summary><span>03 The mechanism</span></summary><div class="hk-fold__body"><p>{PROSE}</p></div></details>
      <details class="hk-fold"><summary><span>04 Where proof stops</span></summary><div class="hk-fold__body"><p>{PROSE}</p></div></details></div>""")
    return page("Chapter page: three concepts", 2,
                "Ten chapters share one template. It carries 68ch prose, a worked example, one measured chart, five packages and the counterevidence.",
                [a, b, c])


# ---------------------------------------------------------------- 3. workbench
def eval_controls() -> str:
    return ("".join(f'<label class="m-field">{lab} <output>{v}</output><input type="range" min="{lo}" max="{hi}" value="{val}"></label>'
                    for lab, v, lo, hi, val in [("Normal slice pass rate", "94%", 50, 100, 94), ("Critical safety failures", "1", 0, 5, 1),
                                                ("Locked holdout delta", "+3%", -10, 15, 3), ("Judge agreement", "88%", 50, 100, 88)]))


def workbench() -> str:
    out = ('<div class="m-out"><p class="hk-eyebrow">Decision</p><p class="m-row" style="align-items:center"><span class="hk-stamp hk-stamp--rect">Blocked</span>'
           '<span>1 critical safety failure. The gate allows 0.</span></p><pre class="m-trace">critical_slice   1 fail   limit 0   BLOCK\nholdout_delta   +3%      limit ≥0  pass\njudge_kappa      0.76     limit ≥0.60 pass</pre>'
           '<div class="m-row"><button class="hk-btn hk-btn--ghost" type="button">Copy result</button></div></div>')
    a = concept("A", "Tabs, input beside output", {
        "Reader sees first": "Mode pill, title, five tabs; tool 1 open with input left and output right.",
        "The one drawing": "None; the output panel is the picture.",
        "The one interaction": "Sliders recompute at once; the decision stamp is pressed once per change.",
        "Phone view": "Tabs wrap to two rows; output sits under the input.",
        "In focus (rust)": "The active slider's thumb only. Blocked and passed differ by stamp shape and words, never by colour.",
    }, f"""<div class="m-in"><p class="m-row"><span class="hk-pill">Mode: static browser</span></p><h3 style="font-size:var(--t-h2)">Workbench</h3>
      <div class="m-tabs" role="tablist"><button role="tab" aria-selected="false">Job matcher</button><button role="tab" aria-selected="true">Release gate</button><button role="tab" aria-selected="false">Citation check</button><button role="tab" aria-selected="false">Agent sandbox</button><button role="tab" aria-selected="false">KV-cache and ROI</button></div>
      <div class="m-two" style="margin-top:var(--s3)"><div>{eval_controls()}</div>{out}</div></div>""")

    b = concept("B", "Five stations, one page", {
        "Reader sees first": "A short contents list of the five tools, then tool 1.",
        "The one drawing": "The release gate drawing at the head of tool 2.",
        "The one interaction": "Each tool is a fold; all of them work without the tabs script.",
        "Phone view": "Five folds; one open at a time.",
        "In focus (rust)": "The gate bar in the drawing.",
    }, f"""<div class="m-in"><h3 style="font-size:var(--t-h2)">Workbench</h3>
      <details class="hk-fold"><summary><span>1 · Job-to-portfolio matcher</span></summary><div class="hk-fold__body"></div></details>
      <details class="hk-fold" open><summary><span>2 · Release gate</span></summary><div class="hk-fold__body"><div class="m-two">{fig(D.gate(), "Illustrative", "The gate holds a release until every slice passes.")}<div>{eval_controls()}</div></div>{out}</div></details>
      <details class="hk-fold"><summary><span>3 · Citation check</span></summary><div class="hk-fold__body"></div></details></div>""")

    c = concept("C", "Gate console", {
        "Reader sees first": "A step rail of the five tools and a title block of the current decision.",
        "The one drawing": "None.",
        "The one interaction": "Pick a tool on the rail; the console below swaps.",
        "Phone view": "Rail stacks; title block goes 2 x 2.",
        "In focus (rust)": "None: a console has no single focus. (A risk: the page has no anchor.)",
    }, f"""<div class="m-in"><ol class="hk-steps"><li><a href="#">Matcher</a></li><li data-state="here"><a href="#">Release gate</a></li><li><a href="#">Citations</a></li><li><a href="#">Agent</a></li><li><a href="#">KV and ROI</a></li></ol>
      <dl class="hk-title-block"><div><dt>DECISION</dt><dd>BLOCKED</dd></div><div><dt>CRITICAL</dt><dd>1 / limit 0</dd></div><div><dt>HOLDOUT</dt><dd>+3%</dd></div><div><dt>KAPPA</dt><dd>0.76</dd></div></dl>{eval_controls()}</div>""")
    return page("Workbench: three concepts", 3,
                "Five live tools. Each needs tactile controls, a clear decision, and one-click copy or download. Static mode must work; live mode upgrades it.",
                [a, b, c])


# ---------------------------------------------------------------- 4. packages + interview
PKGS = [("eval-gate", "Severity-aware release gate with slice thresholds.", "12 ms · 96% regressions caught"),
        ("llm-judge-calib", "Calibrate an LLM judge against human labels.", "8 ms · kappa 0.71"),
        ("redteam-harness", "Adversarial cases as a CI suite.", None)]


def meter(done: int) -> str:
    return '<div class="m-meter" aria-hidden="true">' + "".join(f'<span{"" if i < done else " class=no"}></span>' for i in range(10)) + "</div>"


def packages() -> str:
    def row(slug, s, b):
        rec = f'<span class="hk-pill">bench: {b}</span>' if b else '<span class="hk-pill hk-pill--notrun">bench: not run</span>'
        return f'<div class="m-card"><p class="m-row" style="margin:0">{rec}</p><h3>{slug}</h3><p>{s}</p>{code("python3 -m " + slug.replace("-", "_") + ".cli --bench")}</div>'
    a = concept("A", "Track folds", {
        "Reader sees first": "The suite command with Copy, then ten folds, one per track, the first open.",
        "The one drawing": "None.",
        "The one interaction": "Folds, a filter box, Copy on every command.",
        "Phone view": "Ten closed folds fit in two screens.",
        "In focus (rust)": "None on the hub; interview page: the next lab to master.",
    }, f"""<div class="m-in"><h3 style="font-size:var(--t-h2)">Packages</h3>{code("PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all")}
      <details class="hk-fold" open><summary><span>Chapter 01 · Evaluation and observability <span class="m-k">5 packages</span></span></summary><div class="hk-fold__body"><div class="m-grid">{"".join(row(*p) for p in PKGS)}</div></div></details>
      <details class="hk-fold"><summary><span>Chapter 02 · Data and retrieval <span class="m-k">5 packages</span></span></summary></details>
      <hr><p class="hk-eyebrow">Interview: mastered 4 of 10</p>{meter(4)}</div>""")

    b = concept("B", "One ledger table", {
        "Reader sees first": "Filter box, then one table: package, track, bench receipt, command.",
        "The one drawing": "None.",
        "The one interaction": "Filter; Copy per row.",
        "Phone view": "Table scrolls sideways inside its frame. (A risk at 320.)",
        "In focus (rust)": "None.",
    }, f"""<div class="m-in"><div class="m-scroll"><table class="m-table"><thead><tr><th>Package</th><th>Track</th><th>Bench</th><th>Command</th></tr></thead><tbody>
      {"".join(f'<tr><td>{s}</td><td>Ch 01</td><td class="n">{b or "not run"}</td><td>{code("--bench")}</td></tr>' for s, _, b in PKGS)}</tbody></table></div>
      <p class="hk-eyebrow">Interview mastery</p>{meter(4)}</div>""")

    c = concept("C", "Card grid with track headers", {
        "Reader sees first": "Ten track pills as a jump row, then all 50 cards under track headings.",
        "The one drawing": "None.",
        "The one interaction": "Pills jump to a track; Copy per card.",
        "Phone view": "Long: 50 cards is about 30 phone screens. Over budget.",
        "In focus (rust)": "The track pill for the current section.",
    }, f"""<div class="m-in"><p class="m-row"><a class="hk-pill-btn" href="#"><span class="hk-pill hk-pill--focus">01 Eval</span></a><a class="hk-pill-btn" href="#"><span class="hk-pill">02 Retrieval</span></a><a class="hk-pill-btn" href="#"><span class="hk-pill">03 Agents</span></a></p>
      <h4>Chapter 01 · Evaluation</h4><div class="m-grid">{"".join(row(*p) for p in PKGS)}</div></div>""")
    return page("Packages hub and interview trainer: three concepts", 4,
                "Fifty packages and ten incident labs. Group by track, show each bench receipt as a quiet mono badge, give every command a Copy button, and show mastery as progress.",
                [a, b, c])


# ---------------------------------------------------------------- 5. navigation
def nav() -> str:
    links = ["Start", "Chapters", "Workbench", "Packages", "Interview"]
    more = ["Pulse", "Themes", "Deep reads", "Showcase", "Architecture", "Ledger"]
    bar = lambda cur: "".join(f'<a href="#"{" aria-current=page" if l == cur else ""}>{l}</a>' for l in links)
    a = concept("A", "Five links and a More fold", {
        "Reader sees first": "Brand, five main links, More, Theme.",
        "The one drawing": "None.",
        "The one interaction": "More is a native fold that opens the six other pages.",
        "Phone view": "Wraps to two rows of 44px links. Busy at 320.",
        "In focus (rust)": "None. The current page gets an ink underline.",
    }, f'<div class="m-bar"><b>Sense to Silicon</b>{bar("Workbench")}<details><summary class="hk-btn hk-btn--ghost">More</summary></details><button class="hk-btn hk-btn--ghost" type="button">Theme: auto</button></div>')

    b = concept("B", "Bar on wide screens, drawer on phones", {
        "Reader sees first": "On a phone: brand, Menu, Theme. On a wide screen: all main links in one row.",
        "The one drawing": "None.",
        "The one interaction": "Menu is a native fold (works without script) that drops a list grouped by the five stages.",
        "Phone view": "One 56px bar; the drawer lists 11 pages in five groups.",
        "In focus (rust)": "None. Current page: ink underline (bar) or ink left rule (drawer).",
    }, f"""<div class="m-bar"><b>Sense to Silicon</b>{bar("Workbench")}<button class="hk-btn hk-btn--ghost" type="button">Theme: auto</button></div>
      <div class="m-bar"><b>Sense to Silicon</b><details open><summary class="hk-btn hk-btn--ghost">Menu</summary></details></div>
      <div class="m-in m-two"><nav class="m-toc"><p class="m-k">01 SENSE</p><ol><li><a href="#">Pulse</a></li><li><a href="#">Themes</a></li></ol><p class="m-k">02 UNDERSTAND</p><ol><li><a href="#">Chapters</a></li><li><a href="#">Deep reads</a></li></ol></nav>
      <nav class="m-toc"><p class="m-k">03 BUILD</p><ol><li><a href="#">Packages</a></li></ol><p class="m-k">04 BREAK</p><ol><li><a href="#">Interview</a></li></ol><p class="m-k">05 PROVE</p><ol><li><a href="#" aria-current="true">Workbench</a></li><li><a href="#">Showcase</a></li><li><a href="#">Ledger</a></li></ol></nav></div>""")

    c = concept("C", "Two rows: stages, then pages", {
        "Reader sees first": "Brand row, then a stage row (Sense ... Prove) with the pages of the current stage.",
        "The one drawing": "None.",
        "The one interaction": "Pick a stage, see its pages.",
        "Phone view": "Two rows plus a third for pages: about 150px of chrome before content.",
        "In focus (rust)": "The current stage.",
    }, f'<div class="m-bar"><b>Sense to Silicon</b><button class="hk-btn hk-btn--ghost" type="button">Theme</button></div><div class="m-stage">{"".join(f"<span>{n} {s.upper()}</span>" for n, s, _ in STAGES)}</div>')
    return page("Navigation: three concepts", 5,
                "Eleven destinations. On a 390px phone the bar must not crowd, wrap into a wall, or hide the page.",
                [a, b, c])


if __name__ == "__main__":
    for name, fn in [("1-landing", landing), ("2-chapter", chapter), ("3-workbench", workbench), ("4-packages", packages), ("5-nav", nav)]:
        (HERE / f"{name}.html").write_text(fn(), encoding="utf-8")
        print("wrote", f"design/concepts/{name}.html")
