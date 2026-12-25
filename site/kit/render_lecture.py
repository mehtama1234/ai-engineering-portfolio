#!/usr/bin/env python3
"""Turn one lecture into a course-kit page.

Input is either the lecture contract as JSON (see kit/README.md) or the Markdown write-up format
used in a course repo's analysis/lectures/NN.md. Output is one self-contained HTML page that links
kit/tokens.css, kit/boards.css, kit/course.css, kit/charts.js and kit/course.js by relative path.

    python3 kit/render_lecture.py lectures/02.md --out site/lecture-02.html --kit ../kit \
        --course "Stanford AA203" --visuals visuals/02.json

    python3 kit/render_lecture.py lectures/02.md --json      # print the contract and stop

No third-party packages. The write-up's words are kept as they are; this file only lays them out.
"""
from __future__ import annotations
import argparse, html, json, re, sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))
import kitmath
esc = html.escape

# ----------------------------------------------------------------------------- Markdown -> contract

def _front(text):
    meta = {}
    if text.startswith("---"):
        head, _, text = text[3:].partition("\n---")
        for line in head.strip().splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
    return meta, text


LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d{1,3}[.)])\s+(.*)$")
IMAGE_LINE = re.compile(r'^!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)$')
SECTION_KINDS = ("why", "start", "open", "idea", "connects", "check", "checks", "sources")
TABLE_RULE = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$")


def _cells(row):
    row = row.strip()
    if row.startswith("|"): row = row[1:]
    if row.endswith("|"): row = row[:-1]
    return [c.strip() for c in row.split("|")]


def item_text(it):
    """A list item is a string, or {'text', 'children'} when a list is nested under it."""
    return it["text"] if isinstance(it, dict) else it


def _list_run(lines, i):
    """Read one list from lines[i]: items at any depth, by indent. Returns (block, next index).
    An item with a deeper list under it becomes {'text': ..., 'children': <list block>}."""
    root, stack = None, []                              # stack: (indent, block)
    while i < len(lines):
        ln = lines[i].expandtabs(4)
        m = LIST_ITEM.match(ln)
        if m and not ln.strip().startswith("**"):
            ind, kind, text = len(m.group(1)), ("olist" if m.group(2)[0].isdigit() else "list"), m.group(3)
            while len(stack) > 1 and ind < stack[-1][0]:
                stack.pop()
            if root is None:
                root = {"type": kind, "items": []}; stack.append((ind, root))
            elif ind > stack[-1][0] and stack[-1][1]["items"]:
                items = stack[-1][1]["items"]
                if isinstance(items[-1], str): items[-1] = {"text": items[-1]}
                child = items[-1].setdefault("children", {"type": kind, "items": []})
                stack.append((ind, child))
            elif len(stack) == 1 and kind != root["type"]:
                break                                   # a bulleted list then a numbered one: two lists
            stack[-1][1]["items"].append(text)
            i += 1
        elif stack and ln.strip() and ln[:1] == " ":
            items = stack[-1][1]["items"]               # an indented line carries on the item above
            if isinstance(items[-1], dict): items[-1]["text"] += " " + ln.strip()
            else: items[-1] += " " + ln.strip()
            i += 1
        elif stack and not ln.strip() and i + 1 < len(lines) and lines[i + 1][:1] in (" ", "\t") and lines[i + 1].strip():
            i += 1                                      # a blank line inside a loose list
        else:
            break
    return root, i


def _blocks(lines):
    """Body lines of one section -> list of block dicts, plus point and moments.
    Reads the kit's ::: blocks and ordinary Markdown: # to ###### headings, - * + bullets, 1. numbered lists (nested
    by indent), ``` code fences, $$ display maths $$, ![images](src), | pipe | tables |, > quotes and --- rules.
    Nothing is left on the page as raw Markdown."""
    out, point, moments, i, para = [], None, [], 0, []

    def flush():
        nonlocal para
        if para:
            out.append({"type": "p", "text": " ".join(para)}); para = []

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):
            flush()
            lang, body = s[3:].strip(), []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                body.append(lines[i].rstrip()); i += 1
            out.append({"type": "code", "lang": lang, "text": "\n".join(body)})
        elif s.startswith("$$"):
            flush()
            tex = s[2:]
            if tex.rstrip().endswith("$$") and len(tex.strip()) > 2:
                tex = tex.rstrip()[:-2]
            else:
                body = [tex]
                i += 1
                while i < len(lines) and "$$" not in lines[i]:
                    body.append(lines[i].strip()); i += 1
                if i < len(lines): body.append(lines[i].strip().partition("$$")[0])
                tex = " ".join(b for b in body if b)
            out.append({"type": "eq", "tex": tex.strip()})
        elif IMAGE_LINE.match(s):
            flush()
            m = IMAGE_LINE.match(s)
            out.append({"type": "img", "alt": m.group(1), "src": m.group(2), "caption": m.group(3) or ""})
        elif re.match(r"^#{1,6}\s+\S", s):
            flush()
            hashes, _, text = s.partition(" ")
            out.append({"type": "h", "level": max(2, len(hashes)), "text": text.strip().rstrip("#").strip()})
        elif s.startswith("|") and i + 1 < len(lines) and TABLE_RULE.match(lines[i + 1].strip()):
            flush()
            head, rows = _cells(s), []
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_cells(lines[i])); i += 1
            out.append({"type": "table", "head": head, "rows": rows, "plain": True})
            continue
        elif s.startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip()); i += 1
            out.append({"type": "quote", "text": " ".join(q for q in quote if q)})
            continue
        elif re.match(r"^(-{3,}|\*{3,}|_{3,})$", s):
            flush()
        elif s.startswith(":::") and len(s) > 3:
            flush()
            kind, _, title = s[3:].partition(" ")
            body = []
            i += 1
            while i < len(lines) and lines[i].strip() != ":::":
                body.append(lines[i]); i += 1
            body_s = [b.strip() for b in body if b.strip()]
            if kind == "steps":
                out.append({"type": "steps", "items": [b[2:] if b.startswith("- ") else b for b in body_s]})
            elif kind == "eq":
                out.append({"type": "eq", "text": "\n".join(b.rstrip() for b in body if b.strip())})
            elif kind in ("worked", "illustration", "filled"):
                out.append({"type": "worked", "kind": {"worked": "lecture"}.get(kind, kind), "title": title.strip(), "lines": body_s})
            elif kind == "careful":
                out.append({"type": "careful", "text": " ".join(body_s)})
            elif kind == "table":
                rows = [[c.strip() for c in b.split("|")] for b in body_s]
                out.append({"type": "table", "head": rows[0], "rows": rows[1:]})
            elif kind == "figure":
                out.append({"type": "figure", "caption": title.strip(), "svg": "\n".join(body).strip()})
            else:
                out.append({"type": "p", "text": " ".join(body_s)})
        elif s.startswith("point:"):
            flush(); point = s[6:].strip()
        elif s.startswith("moment:"):
            flush(); t, _, txt = s[7:].partition("|"); moments.append({"time": t.strip(), "text": txt.strip()})
        elif LIST_ITEM.match(ln.expandtabs(4)) and not s.startswith("**"):
            flush()
            block, i = _list_run(lines, i)
            out.append(block)
            continue
        elif not s:
            flush()
        else:
            para.append(s)
        i += 1
    flush()
    return out, point, moments


def parse_markdown(text):
    """The analysis/lectures/NN.md format -> the lecture contract (a dict)."""
    meta, body = _front(text)
    doc = {"lecture": int(meta.get("lecture", 0) or 0), "question": meta.get("question", ""), "answer": meta.get("answer", ""),
           **({"opening": meta["opening"]} if meta.get("opening") else {}),
           "ideas": [], "sources": []}
    sections, cur = [], None
    for ln in body.splitlines():
        m = re.match(r"^# (\w+)(?::\s*(.*))?$", ln)
        if m and m.group(1) in SECTION_KINDS:
            cur = {"kind": m.group(1), "heading": (m.group(2) or "").strip(), "lines": []}; sections.append(cur)
        elif cur is None:
            t = re.match(r"^#\s+(\S.*?)\s*#*$", ln)     # a "# Title" line before the first section is the page title
            if t and "title" not in doc: doc["title"] = t.group(1)
        else:
            cur["lines"].append(ln)                       # any other "# Heading" stays in its section as a heading
    for sec in sections:
        kind = sec["kind"]
        if kind == "checks":
            continue  # arithmetic checks are for the course's validator, not for the page
        blocks, point, moments = _blocks(sec["lines"])
        if kind in ("why", "start", "open"):
            doc[kind] = {"heading": sec["heading"], "blocks": blocks}
        elif kind == "idea":
            doc["ideas"].append({"heading": sec["heading"], "point": point, "blocks": blocks, "moments": moments, "drawing": None})
        elif kind == "connects":
            items = []
            for b in blocks:
                for it in map(item_text, b.get("items", [])):
                    m = re.match(r"\[(.+?)\]\((.+?)\)\s*\|\s*(.*)", it)
                    items.append({"title": m.group(1), "href": m.group(2), "text": m.group(3)} if m else {"title": it, "href": None, "text": ""})
            doc["connections"] = {"heading": sec["heading"], "items": items}
        elif kind == "check":
            qa, q = [], None
            for ln in sec["lines"]:
                s = ln.strip()
                if s.startswith("Q:"): q = s[2:].strip()
                elif s.startswith("A:") and q: qa.append({"q": q, "a": s[2:].strip()}); q = None
            doc["check"] = {"heading": sec["heading"], "items": qa}
        elif kind == "sources":
            for b in blocks:
                doc["sources"] += [item_text(it) for it in b.get("items", [])]
    m = re.search(r"https://www\.youtube\.com/watch\?v=[\w-]+", "\n".join(doc["sources"]))
    if m: doc["source_url"] = m.group(0)
    m = re.search(r'"([^"]*Lecture \d+: ([^"]+))"', "\n".join(doc["sources"]))
    if m and "title" not in doc: doc["title"] = m.group(2).strip()
    return doc

# ----------------------------------------------------------------------------- small helpers

def inline(text, links=None):
    """Bold, italic, code, links, images, and maths in \\( \\) or $ $. Everything else is escaped."""
    maths = []
    def keep(m):
        maths.append(kitmath.inline_html(m.group(1))); return f"\x00{len(maths) - 1}\x00"
    text = re.sub(r"\\\((.+?)\\\)", keep, text)
    text = re.sub(r"(?<![\\$\w])\$(?=\S)([^$\n]+?)(?<=\S)\$(?![\w$])", keep, text)   # $x^2$; "$5 and $10" stays money
    t = esc(text, quote=False)
    t = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)', lambda m: '<img src="%s" alt="%s" loading="lazy">' % (m.group(2).replace('"', "&quot;"), m.group(1).replace('"', "&quot;")), t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\w)__(.+?)__(?!\w)", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\s][^*]*?)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"(?<![\w_])_([^_\s][^_]*?)_(?![\w_])", r"<em>\1</em>", t)
    t = re.sub(r"&lt;(https?://[^\s&]+)&gt;", lambda m: f"[{m.group(1)}]({m.group(1)})", t)

    def link(m):
        href = m.group(2)
        if links is not None:
            href = links(href)
            if not href: return m.group(1)
        ext = ' rel="noopener"' if href.startswith("http") else ""
        return f'<a href="{esc(href)}"{ext}>{m.group(1)}</a>'
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, t)
    return re.sub("\x00(\\d+)\x00", lambda m: maths[int(m.group(1))], t)


def split_turn(heading):
    """Split a heading into its statement and its turn (the part set in italic)."""
    m = re.search(r"[:;] ", heading)
    if m and len(heading) - m.end() >= 12:
        return heading[: m.end() - 1], heading[m.end():]
    i = heading.rfind(", ")
    if i > 12 and len(heading[i + 2:].split()) >= 3:
        return heading[: i + 1], heading[i + 2:]
    return heading, ""


def turn_html(heading):
    a, b = split_turn(heading)
    return esc(a) + (f" <i>{esc(b)}</i>" if b else "")


def short_answer(answer, limit=100):
    """First clause of the answer, in the answer's own words, short enough for the headline."""
    first = re.split(r"; ", answer)[0]
    if len(first) > limit:
        cut = first.rfind(", ", 0, limit)
        if cut > 30: first = first[:cut]
    first = first.rstrip(".,;")
    rest = answer[len(first):].lstrip(" ,;")
    return first + ".", rest


def seconds(t):
    parts = [int(p) for p in t.split(":")]
    s = 0
    for p in parts: s = s * 60 + p
    return s


def glyph(name):
    """Inline one drawing from kit/glyphs, e.g. glyph('filled/battery')."""
    p = KIT / "glyphs" / (name + ".svg")
    return p.read_text().strip() if p.exists() else f"<!-- missing glyph {esc(name)} -->"


# House evidence labels: the only labels a figure may carry. Illustrative is for drawings without numbers.
EVIDENCE = {"measured": ("Measured", "t-me"), "simulated": ("Simulated", "t-si"), "planning estimate": ("Planning estimate", "t-es"),
            "assumed": ("Assumed", "t-as"), "not known": ("Not known", "t-mi"), "illustrative": ("Illustrative", "t-il")}
# Earlier chip words and the house label each now renders as. Numbers we counted or measured ourselves are
# Measured; our own arithmetic on stated inputs is a Planning estimate; a lecture's example figures are Assumed.
# The words left (our reading, verified) have no agreed house label yet: they still render, and the build prints
# a note once per word.
LEGACY = {"illustration": "illustrative", "missing": "not known",
          "counted": "measured", "from the data": "measured", "from the run": "measured", "our check": "measured",
          "worked out": "planning estimate", "from the lecture": "assumed"}
CHIPS = {"from the lecture": "t-le", "worked out": "t-wo", "our check": "t-oc", "verified": "t-ve", "our reading": "t-oc"}
_warned = set()


def chip(label):
    if not label: return ""
    key = LEGACY.get(label.lower(), label.lower())
    if key in EVIDENCE:
        text, cls = EVIDENCE[key]
        return f'<span class="t {cls}" data-evidence="{esc(text)}">{esc(text)}</span>'
    if key not in _warned:
        _warned.add(key)
        print(f"note: chip {label!r} is not a house evidence label (Measured, Simulated, Planning estimate, Assumed, Not known, Illustrative)", file=sys.stderr)
    return f'<span class="t {CHIPS.get(key, "")}">{esc(label)}</span>'

# ----------------------------------------------------------------------------- components

def cards_html(cards):
    """The opening band's tilted number cards and their dashed threads (boards' geometry)."""
    if not cards: return ""
    threads = ['M236 78 C 260 84, 260 128, 284 134', 'M398 198 C 378 238, 196 152, 166 182', 'M240 246 C 264 252, 262 296, 286 302']
    svg = '<svg viewBox="0 0 520 380" aria-hidden="true" preserveAspectRatio="none">' + "".join(f'<path d="{d}"/>' for d in threads[: max(0, len(cards) - 1)]) + "</svg>"
    lis = "".join(f'<li class="ck-card"><p class="k">{i + 1} · {esc(c["label"])}</p><b>{esc(c["value"])}</b><span>{esc(c.get("note", ""))}</span></li>'
                  for i, c in enumerate(cards[:4]))
    return f'<ol class="ck-cards" aria-label="The numbers this page turns on">{svg}{lis}</ol>'


def hero_figure_html(d):
    """The first screen's one drawn figure: a drawing on a paper card, its evidence label and a one-line caption.
    d: {"glyph": name} or {"svg": "<svg ...>"} or {"chart": spec}, with "chip" and "caption"."""
    if not d: return ""
    if d.get("chart"):
        spec = json.dumps(d["chart"], ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        body = f'<div data-chart><script type="application/json">{spec}</script></div>'
    elif d.get("glyph"):
        body = glyph(d["glyph"])
    else:
        svg = d.get("svg", "")
        body = svg.replace("<svg", '<svg class="ck-art"', 1) if svg and "class=" not in svg[: svg.find(">")] else svg
    cap = f'<figcaption>{chip(d.get("chip", ""))}<span>{inline(d["caption"])}</span></figcaption>' if d.get("caption") or d.get("chip") else ""
    return f'<figure class="ck-hero-fig"><div class="ck-hero-pic">{body}</div>{cap}</figure>'


def hero_html(brand, mark, right, eyebrow, h1, lede="", cards=None, extra="", home="index.html", long=False, figure=None):
    """The first screen: brand bar, kicker, the title, an opening of two or three sentences (lede), and one side slot.
    The side slot holds the number cards, or one drawn figure (figure=, see hero_figure_html), or any HTML."""
    side = hero_figure_html(figure) if figure else (cards_html(cards) if isinstance(cards, list) else (cards or ""))
    grid = "rs-hg" if side else "rs-hg solo"
    return (f'<header class="rs-hero"><div class="rs-top"><a class="rs-brand" href="{esc(home)}"><i>{esc(mark)}</i>{esc(brand)}</a>'
            f'<span class="rs-r">{esc(right)}<button type="button" class="ck-theme" aria-label="Change colour theme">Theme: auto</button></span></div>'
            f'<div class="{grid}"><div><p class="eb">{esc(eyebrow)}</p><h1 class="rs-h1{" long" if long else ""}">{h1}</h1>'
            + (f'<p class="rs-lede">{lede}</p>' if lede else "") + extra + f"</div>{side}</div></header>")


def crumb_html(crumb):
    """The breadcrumb: a string, or a list of {"label", "href"} from the top down (the last one is this page).
    Each link is a 44 px tap target with 14 px text (course.css)."""
    if not crumb: return ""
    if isinstance(crumb, str): return f'<span class="rs-crumb">{esc(crumb)}</span>'
    parts = [(f'<a href="{esc(c["href"])}">{esc(c["label"])}</a>' if c.get("href") and k < len(crumb) - 1 else f'<span aria-current="page">{esc(c["label"])}</span>')
             for k, c in enumerate(crumb)]
    return '<span class="rs-crumb">' + '<span aria-hidden="true"> / </span>'.join(parts) + "</span>"


def strip_html(items, crumb=""):
    if not items: return ""
    sels = "".join(f'<span class="rs-sel"><b>{esc(i["label"])}</b>{inline(i["value"])}</span>' for i in items)
    return f'<nav class="rs-selbar" aria-label="About this page">{sels}' + crumb_html(crumb) + "</nav>"


def section_head(eyebrow, heading, intro="", tag="h2"):
    return (f'<div class="rs-sh"><p class="eb">{esc(eyebrow)}</p><{tag} class="rs-h2">{turn_html(heading)}</{tag}>'
            + (f'<p class="rs-in">{intro}</p>' if intro else "") + "</div>")


def ledger_html(block):
    kind = block.get("kind", "lecture")
    label = {"lecture": "from the lecture", "illustration": "illustration", "filled": "worked out"}.get(kind, kind)
    rows = []
    for i, ln in enumerate(block["lines"]):
        m = re.match(r"^([A-Za-z][^:=−()]{2,33}): (.+)$", ln)
        body = f"<b>{inline(m.group(1))}</b>{inline(m.group(2))}" if m else inline(ln)
        cls = ' class="res"' if i == len(block["lines"]) - 1 else ""
        rows.append(f"<li{cls}><div>{body}</div></li>")
    return (f'<section class="ck-ledger{" il" if kind == "illustration" else ""}"><header><h4>{inline(block["title"])}</h4>{chip(label)}</header>'
            f'<ol>{"".join(rows)}</ol></section>')


def block_html(b, links=None):
    t = b["type"]
    if t == "p": return f"<p>{inline(b['text'], links)}</p>"
    if t == "md": return "".join(block_html(x, links) for x in _blocks(b["text"].splitlines())[0])
    if t == "h":
        tag = "h3" if b.get("level", 3) <= 3 else "h4"
        return f'<{tag} class="ck-ph">{inline(b["text"], links)}</{tag}>'
    if t in ("list", "olist"):
        tag = "ul" if t == "list" else "ol"
        li = lambda i: f"<li>{inline(item_text(i), links)}{block_html(i['children'], links) if isinstance(i, dict) and i.get('children') else ''}</li>"
        return f"<{tag}>" + "".join(li(i) for i in b["items"]) + f"</{tag}>"
    if t == "img":
        cap = f"<figcaption>{inline(b['caption'], links)}</figcaption>" if b.get("caption") else ""
        return f'<figure class="ck-img"><img src="{esc(b["src"])}" alt="{esc(b.get("alt", ""))}" loading="lazy">{cap}</figure>'
    if t == "code":
        lang = f' data-lang="{esc(b["lang"])}"' if b.get("lang") else ""
        return f'<pre class="ck-code"{lang}><code>{esc(b["text"], quote=False)}</code></pre>'
    if t == "quote": return f'<blockquote class="ck-bq"><p>{inline(b["text"], links)}</p></blockquote>'
    if t == "steps": return '<ol class="ck-steps">' + "".join(f"<li><div>{inline(i, links)}</div></li>" for i in b["items"]) + "</ol>"
    if t == "eq": return kitmath.eq_html(b.get("text"), tex=b.get("tex"))
    if t == "scene": return scene_block(b)
    if t == "worked": return ledger_html(b)
    if t == "careful": return f'<p class="ck-careful"><b>Be careful</b>{inline(b["text"], links)}</p>'
    if t == "table":
        head = "".join(f'<th scope="col">{inline(c)}</th>' for c in b["head"])
        first = (lambda c: f"<td>{inline(c, links)}</td>") if b.get("plain") else (lambda c: f'<th scope="row" class="ck-rh">{inline(c, links)}</th>')
        rows = "".join("<tr>" + "".join((first(c) if j == 0 else f"<td>{inline(c, links)}</td>") for j, c in enumerate(r)) + "</tr>" for r in b["rows"])
        return f'<div class="ck-tw"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
    if t == "figure": return panel_html({"panel": "Figure", "chip": "from the lecture", "svg": b["svg"], "caption": b["caption"]})
    return ""


def scene_block(d):
    """A scene from kit/scenes.py: {"scene": builder name, "args": {...}} or {"board": name, "labels": {...}}; plus panel, chip, caption, meaning."""
    import scenes
    sc = scenes.BUILDERS[d["scene"]](**d.get("args", {})) if d.get("scene") else scenes.board(d["board"], d.get("labels"))
    out = scenes.scene_html(sc, d.get("panel", "The scene"), d.get("chip", "illustration"), d.get("caption", ""), d.get("min_width", 1120 if d.get("scene") else 1000))
    if d.get("meaning"):
        strip = '<ul class="ck-meaning" aria-label="Reading the picture">' + "".join(f"<li><b>{esc(a)}</b><span>{inline(b)}</span></li>" for a, b in d["meaning"]) + "</ul>"
        out = out.replace("</div></figure>", strip + "</div></figure>")
    return out


def panel_html(d):
    """One labelled panel (boards: .rs-media): header bar, source chip, a drawing, a caption."""
    if d.get("scene") or d.get("board"): return scene_block(d)
    if d.get("tiles"):
        tiles = "".join(f'<article class="card"><div class="rs-pic">{glyph(t["glyph"]) if t.get("glyph") else t.get("svg", "")}</div>'
                        f'<p class="rs-k">{esc(t.get("k", ""))}</p><h3>{esc(t["title"])}</h3><p class="mut">{inline(t.get("text", ""))}</p></article>' for t in d["tiles"])
        inner = f'<div class="ck-tiles" style="--n:{d.get("cols", len(d["tiles"]))}">{tiles}</div>'
        if d.get("panel"):
            cap = f'<figcaption class="ck-cap">{inline(d["caption"])}</figcaption>' if d.get("caption") else ""
            return (f'<figure class="rs-media"><div class="rs-mh"><span>{inline(d["panel"])}</span>{chip(d.get("chip", ""))}</div>'
                    f'<div class="rs-mb">{inner}{cap}</div></figure>')
        return inner
    body = ""
    if d.get("chart"):
        spec = json.dumps(d["chart"], ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        fallback = esc(d["chart"].get("title", "")) + (". " + esc(d["chart"]["desc"]) if d["chart"].get("desc") else "")
        body = f'<div data-chart><script type="application/json">{spec}</script><noscript><p class="ck-cap">{fallback}</p></noscript></div>'
    elif d.get("glyph"):
        body = f'<div class="ck-tile" style="--w:{d.get("width", 300)}px">{glyph(d["glyph"])}</div>'
    elif d.get("svg"):
        svg = d["svg"]
        if "class=" not in svg[: svg.find(">")]:
            svg = svg.replace("<svg", '<svg class="ck-art"', 1)
        body = f'<div class="ck-tile" style="background:transparent;padding:4px 0;--w:{d.get("width", 520)}px">{svg}</div>' if not d.get("tile") else f'<div class="ck-tile" style="--w:{d.get("width", 300)}px">{svg}</div>'
    cap = f'<figcaption class="ck-cap">{inline(d["caption"])}</figcaption>' if d.get("caption") else ""
    return (f'<figure class="rs-media"><div class="rs-mh"><span>{inline(d.get("panel", "Drawing"))}</span>{chip(d.get("chip", ""))}</div>'
            f'<div class="rs-mb">{body}{cap}</div></figure>')


def idea_html(idea, n, total, links=None, video=None):
    fig_blocks = [b for b in idea["blocks"] if b["type"] == "figure"]
    drawings = idea.get("drawing")
    drawings = [] if not drawings else drawings if isinstance(drawings, list) else [drawings]
    prose_blocks = [b for b in idea["blocks"] if b["type"] != "figure"]
    if drawings:
        for d, fb in zip(drawings, fig_blocks):          # keep the write-up's caption with the redrawn figure
            d.setdefault("caption", fb["caption"])
        side = "".join(panel_html(d) for d in drawings)
    else:
        side = "".join(block_html(b) for b in fig_blocks)
    moments = ""
    if idea.get("moments"):
        rows = []
        for m in idea["moments"]:
            tm = (f'<a href="{esc(video)}&amp;t={seconds(m["time"])}s" rel="noopener" aria-label="Watch from {esc(m["time"])}">{esc(m["time"])}</a>'
                  if video else f'<span class="tm">{esc(m["time"])}</span>')
            rows.append(f"<li>{tm}<span>{inline(m['text'])}</span></li>")
        moments = f'<p class="lab" style="margin-top:8px">In the lecture</p><ul class="ck-moments">{"".join(rows)}</ul>'
    head = (f'<p class="eb">Idea {n} of {total}</p><h2 class="rs-h2">{turn_html(idea["heading"])}</h2>'
            + (f'<p class="ck-point">{inline(idea["point"])}</p>' if idea.get("point") else ""))
    prose = head + "".join(block_html(b, links) for b in prose_blocks) + moments
    wide = scene_block(idea["scene"]) if idea.get("scene") else ""
    if side:
        return f'<section class="ck-plate" id="idea-{n}"><div class="ck-prose">{prose}</div><div class="ck-side">{side}</div>{wide}</section>'
    return f'<section class="ck-plate" id="idea-{n}" style="grid-template-columns:minmax(0,1fr)"><div class="ck-prose">{prose}</div>{wide}</section>'


def page_shell(title, description, body, kit="../kit", extra_head=""):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="stylesheet" href="{kit}/tokens.css">
<link rel="stylesheet" href="{kit}/boards.css">
<link rel="stylesheet" href="{kit}/course.css">
<link rel="stylesheet" href="{kit}/slides.css">
<link rel="stylesheet" href="{kit}/math/katex.min.css">
<script>try{{var t=localStorage.getItem('course-kit-theme');if(t)document.documentElement.setAttribute('data-theme',t)}}catch(e){{}}</script>
{extra_head}</head>
<body>
<a class="ck-skip" href="#main">Skip to the content</a>
<div class="root">
{body}
</div>
<script src="{kit}/charts.js"></script>
<script src="{kit}/course.js"></script>
</body>
</html>
"""

# ----------------------------------------------------------------------------- the lecture page

def render_lecture(doc, kit="../kit", course=None, links=None, nav=None):
    """doc: the lecture contract. course: {'title','mark','short', 'unit', 'units'}. links: href -> href or None.
    course['unit'] names one page ('Session', 'Chapter', 'Talk'; default 'Lecture') and course['units'] the plural
    (default: unit + 's'); doc['unit'] does the same for one page.
    nav: {'prev': {'href','title','text'}, 'next': {...}, 'index': href}."""
    course = course or {}
    nav = nav or {}
    n = doc.get("lecture", 0)
    word = doc.get("unit") or course.get("unit") or "Lecture"
    words = course.get("units") or (word + "s")
    label = f"{word} {n}" if n else word                 # "Lecture 3", or "Talk" when the page has no number
    short, rest = (doc["answer_short"], doc.get("answer_rest", "")) if doc.get("answer_short") else short_answer(doc["answer"])
    h1 = f'{esc(doc["question"])} <i>{esc(short)}</i>'
    lede = ("… " + esc(rest)) if rest else ""
    if doc.get("opening"):
        # the opening slot: two or three plain sentences under the title, before anything else
        lede = inline(doc["opening"], links)
        count = len(re.findall(r"[.!?](\s|$)", doc["opening"].strip()))
        if not 2 <= count <= 3:
            print(f"note: lecture {n} opening has {count} sentences; the first screen is built for two or three", file=sys.stderr)
    ideas = doc.get("ideas", [])
    title = doc.get("title") or label
    figure = doc.get("figure")
    parts = [hero_html(course.get("title", "Course"), course.get("mark", "c."), f"{label} · {title}",
                       f"{label} · one question, {len(ideas)} ideas", h1, lede, None if figure else doc.get("cards"),
                       home=nav.get("home", "index.html"), long=len(doc["question"]) + len(short) > 120, figure=figure)]
    parts.append('<main id="main" style="display:contents">')
    if figure and doc.get("cards"):
        # the figure took the side slot: the number cards move into a strip just under the first screen
        parts.append(strip_html([{"label": c["label"], "value": c["value"] + (f" · {c['note']}" if c.get("note") else "")} for c in doc["cards"]]))
    parts.append(strip_html(doc.get("context"), label + (f" of {course['count']}" if course.get("count") else "")))
    why, start = doc.get("why"), doc.get("start")
    if why or start:
        left = (section_head(f"Why this {word.lower()}", why["heading"]) + '<div class="ck-prose" style="margin-top:16px">' + "".join(block_html(b, links) for b in why["blocks"]) + "</div>") if why else ""
        right = (f'<aside class="card" aria-label="Where we start"><p class="rs-k">Where we start</p><h3>{esc(start["heading"])}</h3>'
                 + "".join(block_html(b, links) for b in start["blocks"]) + "</aside>") if start else ""
        parts.append(f'<section class="ck-concept ck-intro"><div>{left}</div><div>{right}</div></section>')
    if doc.get("scene"):
        parts.append('<section class="ck-sec" aria-label="The running example">' + scene_block(doc["scene"]) + "</section>")
    if ideas:
        jump = "".join(f'<li><a href="#idea-{i + 1}"><i>{i + 1}</i><span>{esc(split_turn(idea["heading"])[0])}</span></a></li>' for i, idea in enumerate(ideas))
        parts.append(f'<nav class="ck-jump" aria-label="Jump to an idea"><b>Ideas</b><ol>{jump}</ol></nav>')
        rail = "".join(f'<li><a href="#idea-{i + 1}"><span class="lab">Idea {i + 1} of {len(ideas)}</span><span>{esc(idea["heading"])}</span></a></li>' for i, idea in enumerate(ideas))
        parts.append(f'<nav aria-label="The argument, idea by idea"><p class="eb" style="margin:8px 0 12px">The argument</p><ol class="ck-rail" style="--n:{len(ideas) if len(ideas) <= 5 else (len(ideas) + 1) // 2}">{rail}</ol></nav>')
        for i, idea in enumerate(ideas):
            parts.append(idea_html(idea, i + 1, len(ideas), links, doc.get("source_url")))
    if doc.get("open"):
        o = doc["open"]
        parts.append('<section class="ck-sec">' + section_head("Still open", o["heading"]) + '<div class="ck-open">' + "".join(block_html(b, links) for b in o["blocks"]) + "</div></section>")
    if doc.get("check"):
        c = doc["check"]
        qs = "".join(f'<details class="ck-reveal"><summary><span class="rs-n">{i + 1}</span><span>{inline(q["q"])}</span></summary><div>{inline(q["a"])}</div></details>' for i, q in enumerate(c["items"]))
        parts.append('<section class="ck-sec">' + section_head("Check yourself", c["heading"]) + f'<div style="display:flex;flex-direction:column;gap:10px">{qs}</div></section>')
    if doc.get("connections"):
        c = doc["connections"]
        rows = []
        for i, it in enumerate(c["items"]):
            href = links(it["href"]) if (links and it.get("href")) else it.get("href")
            inner = f'<span class="rs-n">{i + 1}</span><b>{esc(it["title"])}</b><span>{inline(it["text"])}</span>'
            rows.append(f'<a class="ck-row" href="{esc(href)}">{inner}</a>' if href else f'<div class="ck-row">{inner}</div>')
        parts.append('<section class="ck-sec">' + section_head("Connections", c["heading"]) + f'<div class="ck-rows">{"".join(rows)}</div></section>')
    if doc.get("sources"):
        parts.append('<section class="ck-sec" aria-label="Sources"><p class="eb">Sources</p><ul class="ck-sources">' + "".join(f"<li>{inline(s)}</li>" for s in doc["sources"]) + "</ul></section>")
    parts.append("</main>")
    nx = ""
    if nav.get("prev"): nx += f'<a href="{esc(nav["prev"]["href"])}"><span class="rs-k" style="color:var(--peach)">Previous</span><b>{esc(nav["prev"]["title"])}</b><span>{esc(nav["prev"].get("text", ""))}</span></a>'
    if nav.get("next"): nx += f'<a class="r" href="{esc(nav["next"]["href"])}"><span class="rs-k" style="color:var(--peach)">Next</span><b>{esc(nav["next"]["title"])}</b><span>{esc(nav["next"].get("text", ""))}</span></a>'
    idx = f'<div class="rs-btns"><a class="ck-btn" href="{esc(nav["index"])}">All {words.lower()}</a></div>' if nav.get("index") else ""
    parts.append(f'<footer class="rs-close"><p class="eb">{label}, in one line</p><p class="rs-h2" style="max-width:26em">{esc(doc["answer"])}</p>'
                 + (f'<div class="ck-next">{nx}</div>' if nx else "") + idx + "</footer>")
    return page_shell(f"{label}: {title}", doc["question"], "\n".join(parts), kit)


def apply_visuals(doc, vis):
    """Merge a visuals file into the contract: cards, context, answer_short and one drawing per idea."""
    for k in ("cards", "context", "answer_short", "answer_rest", "title", "scene", "figure", "opening"):
        if k in vis: doc[k] = vis[k]
    for key, d in (vis.get("ideas") or {}).items():
        i = int(key) - 1
        if 0 <= i < len(doc["ideas"]): doc["ideas"][i]["drawing"] = d
    for key, d in (vis.get("scenes") or {}).items():
        i = int(key) - 1
        if 0 <= i < len(doc["ideas"]): doc["ideas"][i]["scene"] = d
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="lecture .md (write-up format) or .json (contract)")
    ap.add_argument("--out", help="HTML file to write (default: print)")
    ap.add_argument("--kit", default="../kit", help="relative path from the page to the kit folder")
    ap.add_argument("--course", default="Course", help="course name for the top line")
    ap.add_argument("--mark", default="c.", help="one letter and a full stop for the brand square")
    ap.add_argument("--unit", default="Lecture", help="the word for one page: Lecture, Session, Chapter, Talk ...")
    ap.add_argument("--visuals", help="JSON with cards, context and one drawing per idea")
    ap.add_argument("--json", action="store_true", help="print the contract as JSON and stop")
    a = ap.parse_args(argv)
    src = Path(a.source)
    doc = json.loads(src.read_text()) if src.suffix == ".json" else parse_markdown(src.read_text())
    if a.visuals: apply_visuals(doc, json.loads(Path(a.visuals).read_text()))
    if a.json:
        print(json.dumps(doc, ensure_ascii=False, indent=1)); return
    page = render_lecture(doc, a.kit, {"title": a.course, "mark": a.mark, "unit": a.unit})
    if a.out: Path(a.out).write_text(page)
    else: sys.stdout.write(page)


if __name__ == "__main__":
    main()
