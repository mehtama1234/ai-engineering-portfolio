# House kit

A small, reusable design kit for pages that explain something carefully: calm editorial ink-and-paper, isometric line
drawings, plain words, and honest labels. Drop it into any project. It has no dependencies, no build step, and nothing
that belongs to any one project.

> Licence: MIT (see `LICENSE`).

## The style, in principles

1. **Drawn, not decorated.** Every picture shows a mechanism with a line drawing. No stock art, no gradients for show, no icons that mean nothing.
2. **Calm editorial ink-and-paper.** Warm paper, espresso, ink, sand. One serif for answers, one for reading, one condensed sans for labels, one mono for measuring.
3. **Rust only for the one thing in focus.** One accent, used for the single thing the page or drawing is about. Never as a status, never as a result colour.
4. **No green.** Not as "good", not anywhere. State is carried by shape and words, never by hue alone. A guard fails on any green.
5. **Plain words.** Short sentences, everyday words, one idea each. Say what a thing is before what it does.
6. **Honesty labels.** Every figure carries exactly one evidence label (see below). Scope (model, circuit, board, product) is separate from status (planned, blocked, simulated, measured, not run).
7. **"Not run" is not zero.** A gap is drawn as a gap: a hatched dash and the words. Never a blank, a dash or a 0. "Blocked" is not "failed".
8. **One `<h1>` per page.**
9. **44px tap targets**, both ways, and a visible focus ring.
10. **Page-length budgets.** A page is at most N phone screens (default 12). Over budget: cut, fold, or split.
11. **Reduced motion respected.** Six small motions, each playing once; every last frame is also the reduced-motion and no-script picture.
12. **Works without script.** Script only adds: a fold is a native `<details>`, a dialog link shows its words in the page, the tour rail simply does not exist.
13. **Light and dark.** The same tokens, redefined; no second design.
14. **Phone first.** 390px wide, 16px gutters, no sideways scroll. Text never under 14px.

### The evidence-label pattern

A figure carries one label, exactly, with nothing appended. Example set (use your own if your project has one):
`Planning estimate`, `Planning example`, `Borrowed reference`, `Illustrative`, `Teaching example`.
A pill (`.hk-pill`) shows the label; pressing it can open the dialog that explains what each label means.
Unknown or unrun things use `.hk-pill--notrun` (dashed, hatched), never an empty cell or a zero.

### Motion

| Motion | Means | Time | Reduced motion |
|---|---|---|---|
| Reveal | words arrive after what they describe; rise 8px, never sideways | `--t2`, 40ms stagger | shown at once |
| Ink-in | a line is drawn, then its fill is set down | `--t3`, `--ease-pen` | the finished drawing |
| Lift | a thing picked up leaves the sheet and casts a hatched shadow | `--t1` | shadow shown, no travel |
| Turn | one sheet gives way to the next | `--t2` | plain swap |
| Settle | the page comes to rest after a move | `--t3`, no overshoot | jump |
| Press | a stamp or button is pressed once and stays | `--t1`, then 80ms | simply there |

Only transform, opacity and stroke offset move. Nothing loops. Nothing is longer than 640ms. Motion never differs by a result or a status.

## Quick start

```html
<link rel="stylesheet" href="house-kit/tokens.css">
<link rel="stylesheet" href="house-kit/components.css">
<link rel="stylesheet" href="house-kit/drawkit/drawkit.css">   <!-- only if you use drawings -->
<script src="house-kit/components.js" defer></script>           <!-- optional: dialog, tour rail, reveal, theme switch -->
```

Draw a figure (Python 3, standard library only):

```python
from drawkit.scene import Scene, defs
S = Scene(16)                       # 16px per model unit
S.shadow(0, 0, 6, 4)
S.box(0, 0, 0, 6, 4, 3, key=0)
html = defs() + S.svg("A closed box on the ground")   # put defs() once per page
```

Then run the checks on your built pages: `python3 house-kit/guards/run_all.py build/ --terms my-banned-terms.txt`.

## File map

| Path | What it is |
|---|---|
| `tokens.css` | Light and dark colour, type scale, spacing, motion, base page rules |
| `components.css` | Pill, stamp, unknown marker, fold, title block, dialog, step rail, tour rail, "This section" note, margin note, figure plate, button |
| `components.js` | Dialog opener, tour rail, reveal-on-first-sight, theme switch. Optional |
| `drawkit/scene.py` | The isometric drawing library (`Scene`, `defs`). Standalone |
| `drawkit/demos.py` | Three demo drawings: a box, a stack of plates, a tray. `python3 drawkit/demos.py OUT/` writes SVGs |
| `drawkit/drawkit.css` | Styles for drawings, from the tokens (light and dark) |
| `guards/` | `h1_guard`, `tap_guard`, `token_guard` (raw hex and green), `type_guard`, `terms_guard`, `length_guard`, `layout_guard`, `run_all`; each has `--self-test` |
| `guards/banned-terms.example.txt` | Example list format for the banned-terms guard |
| `demo/index.src.html`, `demo/build.py`, `demo/index.html` | A sample page that uses everything. `python3 demo/build.py` rebuilds it |
| `METHOD.md` | The design workflow: three concepts, two iterations, existing patterns only, fast checks, one full review |
| `LICENSE` | MIT |

There is no JavaScript port of drawkit: the library is small enough to run at build time, and pages should ship the SVG, not the generator.

## Components at a glance

```html
<span class="hk-pill">Illustrative</span>   <span class="hk-pill hk-pill--notrun">Not run</span>   <span class="hk-stamp">&#10003;</span>
<details class="hk-fold"><summary><span>More</span></summary><div class="hk-fold__body">...</div></details>
<dl class="hk-title-block"><div><dt>DWG</dt><dd>WS-01</dd></div> ... REV, SCALE, STATUS</dl>
<aside class="hk-here"><span class="hk-here__k">This section</span><p>One plain sentence on what it covers.</p></aside>
<aside class="hk-margin"><b>Note.</b> A remark beside the sentence it belongs to.</aside>
<a href="#dlg" data-hk-open="dlg">Where the proof stands</a>  +  <dialog id="dlg" class="hk-dialog">...</dialog>
<ol class="hk-steps"><li data-state="here"><a href="#a">First</a></li> ...</ol>
<section data-hk-stop data-hk-code="A1"> ... </section>   +   <button data-hk-tour-start>Take the tour</button>
```

See `demo/index.src.html` for every one in use.

## Examples

`demo/index.html` is a page about an invented weather station. Open it directly in a browser (no server needed); toggle the theme with the button at the top.

## Guards

```
python3 guards/run_all.py --self-test
python3 guards/run_all.py SITE_DIR --terms my-banned-terms.txt [--click '[data-hk-tour-start]'] [--budget 12]
```

The tap, length and layout guards drive a real browser (`pip install playwright && playwright install chromium`; set `HK_CHROMIUM` to use a browser you already have).
The banned-terms guard needs a list **your project supplies and keeps private**: it fails on an empty list.
