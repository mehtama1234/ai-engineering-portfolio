"""Isometric line drawings for the site, made with house-kit/drawkit at build time (pages ship the SVG, not the generator).

Each drawing shows the thing the page is about, not an abstract block:
  Sense       a pile of job postings (sheets ruled with text lines)
  Understand  a shelf of chapter books
  Build       taped shipping cartons (the packages)
  Break       a beam snapped between two posts, one half hanging (an incident)
  Prove       a release gate: two posts, a bar, a block waiting in front
Ink and paper, one rust focus at most. Labels live in the HTML beside the drawing (never tiny SVG text on a phone).
Put drawkit `defs()` once per page.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "house-kit") not in sys.path:
    sys.path.insert(0, str(ROOT / "house-kit"))

from drawkit.scene import Scene, defs  # noqa: E402

__all__ = ["defs", "loop", "stairs", "shelf", "postings", "cartons", "broken", "gate"]

STAGE_NAMES = ["Sense", "Understand", "Build", "Break", "Prove and launch"]


# ---------------------------------------------------------------- the five objects (drawn into a scene at x offset ox)
def _postings(S: Scene, ox: float, focus: bool = False) -> None:
    """A pile of four job-posting sheets, each a little offset, the top one ruled with text lines."""
    S.shadow(ox, 0, 3.2, 3.6, .6, .6)
    for k in range(4):
        dx, dy, z = ox + (k % 2) * .25, (k * .15), k * .22
        S.box(dx, dy, z, 3.0, 3.4, .12, cls="focus" if focus and k == 3 else "", key=k)
    top = 3 * .22 + .12 + .005
    x0, y0 = ox + .25, .45
    S.line((x0 + .35, y0 + .3, top), (x0 + 2.4, y0 + .3, top), "ln", key=10)          # the title line, bolder: two strokes
    S.line((x0 + .35, y0 + .42, top), (x0 + 2.0, y0 + .42, top), "ln", key=10)
    for i in range(5):
        y = y0 + .9 + i * .42
        S.line((x0 + .35, y, top), (x0 + (2.5 if i % 2 == 0 else 1.8), y, top), "ln-fill", key=10)


def _shelf(S: Scene, ox: float, n: int = 5, pulled: int = -1, focus: bool = False) -> None:
    """Books standing on a board, spines toward the viewer; the `pulled` one sticks out."""
    w = .62
    S.shadow(ox, 0, n * w + .3, 2.6, .6, .6)
    S.box(ox, 0, 0, n * w + .3, 2.6, .25, key=-5)                                         # the board
    hs = [2.6, 3.0, 2.4, 2.8, 3.2, 2.5, 2.9, 2.3, 3.1, 2.7]
    for i in range(n):
        y = .25 + (.7 if i == pulled else 0)
        S.box(ox + .15 + i * w, y, .25, w - .08, 2.1, hs[i % len(hs)],
              cls="focus" if focus and i == pulled else "", key=i + (5 if i == pulled else 0))
        S.line((ox + .15 + i * w + .08, y + 2.1, .25 + hs[i % len(hs)] - .45),            # a band on each spine
               (ox + .15 + i * w + w - .16, y + 2.1, .25 + hs[i % len(hs)] - .45), "ln-fill", key=i + 20)


def _cartons(S: Scene, ox: float, focus: bool = False) -> None:
    """Three taped shipping cartons: two on the ground, one on top."""
    S.shadow(ox, 0, 3.6, 3.0, .7, .7)
    for k, (x, y, z, w, d, h) in enumerate([(ox, 0, 0, 1.75, 3.0, 1.5), (ox + 1.85, 0, 0, 1.75, 3.0, 1.5), (ox + .9, .3, 1.5, 1.8, 2.4, 1.3)]):
        S.box(x, y, z, w, d, h, cls="focus" if focus and k == 2 else "", key=k * 10)
        S.line((x + w / 2, y, z + h + .005), (x + w / 2, y + d, z + h + .005), "ln", key=k * 10 + 5)     # tape across the lid
        S.line((x + w / 2, y + d + .005, z + h), (x + w / 2, y + d + .005, z + h - .45), "ln", key=k * 10 + 5)  # tape down the front


def _broken(S: Scene, ox: float, focus: bool = False) -> None:
    """Two posts and a beam snapped in the middle: one half still level, the other hanging to the ground."""
    S.shadow(ox, .8, 3.8, 1.6, .6, .6)
    S.box(ox, 1.0, 0, .6, .6, 2.6, key=0)
    S.box(ox + 3.2, 1.0, 0, .6, .6, 2.6, key=1)
    S.prism((ox + .6, 1.3, 2.3), (ox + 1.8, 1.3, 2.3), {"w": .5, "h": .4}, key=5)                       # the half that held
    S.prism((ox + 3.2, 1.3, 2.3), (ox + 2.25, 1.3, .25), {"w": .5, "h": .4}, cls="focus" if focus else "", key=6)  # the half that fell
    g = [(ox + 1.6, .9, .01), (ox + 2.6, .9, .01), (ox + 2.6, 1.9, .01), (ox + 1.6, 1.9, .01)]
    S.flat(g, "tex", key=-1)                                                                              # the gap: not known yet
    for a, b in zip(g, g[1:] + g[:1]):
        S.line(a, b, "dash", key=-1)


def _gate(S: Scene, ox: float, focus: bool = True) -> None:
    """A release gate: two posts and a bar, with a release block waiting in front of it."""
    S.shadow(ox, .6, 4.0, 1.4, .7, .7)
    S.box(ox, .8, 0, .6, .6, 3.0, key=0)
    S.box(ox + 3.4, .8, 0, .6, .6, 3.0, key=1)
    S.box(ox + .6, .9, 2.0, 2.8, .4, .45, cls="focus" if focus else "", key=5)
    S.shadow(ox + 1.1, 2.4, 1.8, 1.4, .5, .5)
    S.box(ox + 1.1, 2.4, 0, 1.8, 1.4, 1.2, key=10)


# ---------------------------------------------------------------- full drawings
def loop(focus: int = 4, title: str | None = None) -> str:
    """The five-stage loop as five objects in a row on one ground, with a dashed return path behind them."""
    # Stations step along (+d, -d): that direction is level on screen, so the five objects read as one row, left to right.
    S = Scene(13, gp=False)                   # each object casts its own shadow; one big ground plane only shrank them
    d = 3.4
    makers = [_postings, lambda S, ox, focus=False: _shelf(S, ox, 5, 2, focus), _cartons, _broken, _gate]
    S.path([(4 * d + 2, -4 * d - 1.2, 0), (2, -1.2, 0)], "dash", key=-1e8)                                   # return path, behind
    for i, mk in enumerate(makers):
        sub = Scene(13)                       # draw each object in its own frame, then shift it into the row
        mk(sub, 0, focus=(i == focus))
        S.sub(STAGE_NAMES[i])
        for key, order, svg in sub.items:
            S.add(key + i * 1000 if key > -1e8 else key, f'<g transform="translate({(i * 2 * d) * 13 * .8660254:.1f},0)">{svg}</g>')
        S.pts += [(x + i * 2 * d * 13 * .8660254, y) for x, y in sub.pts]
        S.p3 += [(x + i * d, y - i * d, z) for x, y, z in sub.p3]
    t = title or ("Five objects in a row, left to right: a pile of job postings, a shelf of chapter books, taped package cartons, "
                  "a beam snapped between two posts, and a release gate with a block waiting in front. A dashed path runs back "
                  f"from the gate to the postings. {STAGE_NAMES[focus]} is the one in focus." if 0 <= focus < 5 else "")
    return S.svg(t)


def stairs(n: int = 5, focus: int = -1, title: str | None = None) -> str:
    """Reading depth as a flight of stairs: each rung stands on the one below."""
    S = Scene(14)
    S.shadow(0, 0, n * 1.8, 3.0, 1, 1)
    for k in range(n):                       # lowest step nearest the viewer, the top step at the back
        S.box((n - 1 - k) * 1.8, 0, 0, 1.8, 3.0, 1.0 + k * .9, cls="focus" if k == focus else "", key=-k)
    t = title or f"A flight of {n} stairs rising away from the viewer; each step is one rung of reading depth."
    return S.svg(t)


def shelf(n: int = 10, pulled: int = 0, focus: bool = False, title: str | None = None) -> str:
    """The chapters as books on a shelf; the current chapter is pulled forward."""
    S = Scene(13)
    _shelf(S, 0, n, pulled, focus)
    t = title or f"A shelf of {n} chapter books; book {pulled + 1}, this chapter, is pulled forward."
    return S.svg(t)


def postings(title: str = "A pile of four job-posting sheets, the top one ruled with lines of text.") -> str:
    S = Scene(16)
    _postings(S, 0)
    return S.svg(title)


def cartons(title: str = "Three taped shipping cartons: two on the ground and one on top.") -> str:
    S = Scene(16)
    _cartons(S, 0)
    return S.svg(title)


def broken(title: str = "A beam snapped between two posts: one half still level, the other hanging to the ground.") -> str:
    S = Scene(16)
    _broken(S, 0)
    return S.svg(title)


def gate(title: str = "A release gate: two posts and a bar, with a block waiting in front of it.", focus: bool = True) -> str:
    S = Scene(16)
    _gate(S, 0, focus)
    return S.svg(title)
