#!/usr/bin/env python3
"""Check a built course site: a drawing labelled Illustrative must show no numbers.

House rule: Illustrative is only for a drawing with no numbers. A drawing that shows numbers takes the label
for where they come from (Measured, Simulated, Planning estimate, Assumed or Not known).

    python3 kit/check_labels.py SITE_DIR            # lists each problem; exit 1 if any
    python3 kit/check_labels.py SITE_DIR --count    # prints only the count

A drawing is a <figure> or a worked example (<section class="ck-ledger ...">). It is labelled Illustrative
when it holds a kit chip (data-evidence="Illustrative"), a house art chip (<span class="art-chip">Illustrative)
or a house-kit pill (<span ... data-hk-label>Illustrative, or "Example (illustrative)").
It shows a number when a digit appears in the drawing itself: its SVG or HTML text, a value in a chart spec
("text", "label", "display", "value", "tickLabels"), or a chart axis with a range ("x": {"min": .., "max": ..}),
whose tick numbers charts.js draws when the page loads. These do not count: the title row (.rs-mh, <header>,
<figcaption>), captions and source lines (any class with "cap" or "src"), the numbered marks of a house drawing
(.mkt text, .art-fig__marks, .art-fig__mk, or bare 1, 2, 3 ... labels), numbers that order or name things
("1 · Inflow", "1 The claim · 2 The decision", "Step 2", "image 3", "camera 1", "3D", "v2"), and attribute values.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path
from typing import Iterator, List, Tuple

BLOCK = re.compile(r'<figure\b[^>]*>.*?</figure>|<section class="ck-ledger[^"]*">.*?</section>', re.S)
CHIP = re.compile(r'data-evidence="Illustrative"|<span class="art-chip">Illustrative</span>'
                  r'|<[^>]*\bdata-hk-label\b[^>]*>\s*(?:Example\s*\(\s*)?[Ii]llustrative\s*\)?\s*<')
# house-kit pill: <span ... data-hk-label>Illustrative, or the form "Example (illustrative)\"
SKIP = re.compile(
    r'<div class="rs-mh">.*?</div>'
    r'|<header>.*?</header>'
    r'|<figcaption\b.*?</figcaption>'
    r'|<(p|div|span)\b[^>]*class="[^"]*(?:cap|src)[^"]*"[^>]*>.*?</\1>'
    r'|<ol class="art-fig__marks">.*?</ol>'
    r'|<text class="mkt"[^>]*>.*?</text>'
    r'|<text\b[^>]*data-l="sheet-no"[^>]*>.*?</text>', re.S)
# A chart spec axis with a range, e.g. "x":{"min":-4,"max":4}: charts.js draws its tick numbers when the page loads.
AXIS = re.compile(r'"[xy]"\s*:\s*\{[^{}]*"min"\s*:\s*-?[\d.]+[^{}]*"max"\s*:|"[xy]"\s*:\s*\{[^{}]*"max"\s*:\s*-?[\d.]+[^{}]*"min"\s*:')
SPEC = re.compile(r'"(?:text|label|display|value|tickLabels)"\s*:\s*("(?:[^"\\]|\\.)*"|-?\d[\d.]*)')


def title(block: str) -> str:
    m = re.search(r'<div class="rs-mh"><span>(.*?)</span>|<h4>(.*?)</h4>|art-fig__head"><span>(.*?)</span>'
                  r'|class="hk-figplate__t">(.*?)</span>', block, re.S)
    t = next((g for g in (m.groups() if m else ()) if g), "")
    return html.unescape(re.sub(r"<[^>]+>", "", t)).strip() or "(untitled)"


# Numbers that name or order things rather than measure them: "1 · Inflow", "Step 2", "image 3".
ORDINAL = re.compile(
    r"(?<![\w.])\d{1,2}\s*·"                                   # 1 · Inflow
    r"|(?<![\w.])\d{1,2}(?:[ \t\u00a0]{2,}|:[ \t\u00a0]+)(?=[A-Za-z])"  # 1  The task, 1: Agents (a numbered key)
    r"|(?<![\w.])\d{1,2}[ \t\u00a0]+(?=[A-Z][^\u00b7<\d]{0,40}\u00b7)"     # 1 The claim · 2 The decision (a key line)
    r"|(?<=\u00b7)[ \t\u00a0]*\d{1,2}[ \t\u00a0]+(?=[A-Z])"               # ... · 3 What ran · 4 The fingerprint
    r"|\bnumbered \d{1,2} to \d{1,2}\b"                                # "four layers, numbered 1 to 4"
    r"|(?<![\w.,])\d{1,2}\.\s+(?=[A-Za-z]|\d{1,2}-[A-Z])"        # 1. Plain-English question (a numbered heading)
    r"|(?i:\b(?:step|image|piece|round|layer|part|stage|unit|item|token|lecture|session|slide|option|case|node|row|column"
    r"|frame|panel|example|figure|phase|level|week|day|chapter|survey|brief|module|episode|talk|pillar|theme|track"
    r"|wave|sheet|act|scene|principle"
    r"|camera|view|sensor|robot|player|agent|group|team|bidder|version)\s+\d{1,3}\b(?![.,]\d))"   # camera 1, robot 2: a name
    r"|(?<![\w.])[1-4][Dd]\b"                                       # 2D, 3D, 4D: a kind of space, not a quantity
    r"|(?<![\w.])v\d{1,2}\b(?![.,]\d)"                              # v2: a version name
    r"|\b\d{1,2}-(?=[A-Z][a-z])"                                  # 5-Rung ladder, 3-Lens: a name for a structure
    r"|\b\d{1,2} more (?:parts?|items?|steps?) follow"              # an outline's note that more parts follow
    r"|\bL-?\d{1,2}\b"                                           # L-01, L3: a lecture number
    r"|\b[A-Z]{2,4}\s?\d{2,4}[A-Za-z]?\b"   # CS294, EE364A, CS249r: a course code
    r"|\b[A-Z]\d{1,2}\b")                   # S3, C1, W2: a stage, principle or sheet name


def shows_numbers(block: str) -> bool:
    """True if the drawing itself shows a number. Titles, captions, numbered marks, ordinal names and attributes
    do not count; neither do bare 1, 2, 3 ... labels that only number the parts of a drawing."""
    seen = SKIP.sub(" ", block)
    if AXIS.search(seen):   # charts.js writes tick numbers on any axis given a min and max
        return True
    spec = [html.unescape(v.strip('"')) for v in SPEC.findall(seen)]
    seen = re.sub(r"<script\b.*?</script>|<style\b.*?</style>|<noscript\b.*?</noscript>", " ", seen, flags=re.S)
    seen = re.sub(r"</?(?:b|i|em|strong)\b[^>]*>", "", seen)   # read "1 The claim · <b>2 The decision</b>" as one line
    texts = [html.unescape(t).strip() for t in re.findall(r">([^<]+)<", seen)]
    texts = [t for t in texts + spec if t]
    marks = sorted({int(t) for t in texts if re.fullmatch(r"\d{1,2}", t)})
    if marks and marks == list(range(1, len(marks) + 1)) and len(marks) <= 12:   # 1, 2, 3 ... mark the parts
        texts = [t for t in texts if not re.fullmatch(r"\d{1,2}", t)]
    return any(re.search(r"\d", ORDINAL.sub(" ", t)) for t in texts)


def problems_in(html: str) -> List[str]:
    """Titles of the drawings in one page that are labelled Illustrative and show numbers."""
    return [title(b.group(0)) for b in BLOCK.finditer(html) if CHIP.search(b.group(0)) and shows_numbers(b.group(0))]


def check(site: Path) -> Iterator[Tuple[Path, str]]:
    for page in sorted(Path(site).rglob("*.html")):
        if any(part in ("kit", "node_modules") for part in page.relative_to(site).parts):
            continue
        for t in problems_in(page.read_text(encoding="utf-8", errors="replace")):
            yield page, t


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("site", type=Path)
    ap.add_argument("--count", action="store_true", help="print only the number of problems")
    a = ap.parse_args(argv)
    found = list(check(a.site))
    if a.count:
        print(len(found))
    else:
        for page, t in found:
            print(f"{page.relative_to(a.site)}: labelled Illustrative but shows numbers: {t}")
        print(f"labels: {len(found)} drawing(s) labelled Illustrative show numbers" if found else "labels: ok")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
