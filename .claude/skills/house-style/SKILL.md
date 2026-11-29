---
name: house-style
description: Apply the house design style and method to any project's pages or documents. Use when asked to design, build, restyle or review a page, drawing or figure in the calm ink-and-paper style (warm paper, rust accent for the one thing in focus, isometric line drawings, evidence labels), or when asked to run the house-kit guards.
---

# House style

The style and its tooling live in `house-kit/` at the repository root (this skill only tells you how to use it).
Read `house-kit/README.md` for the principles and `house-kit/METHOD.md` for the workflow. The details are in `references/`.

## Before you start: ask the project for two things

1. **Its banned-terms list**: a file of names, codes and words it must never publish (and words that over-claim).
   Do not invent one and do not copy any list from another project. If there is none, ask the owner to make it; the
   terms guard fails on an empty list. Keep the list outside the folder you publish.
2. **Its evidence labels**: the exact set of labels a figure may carry (for example a short list like "Planning estimate",
   "Illustrative"), and what each means. If the project has none, propose a small set and get it approved.

Also confirm: the page-length budget (default 12 phone screens), who reviews privacy and claims, and keep the kit's MIT notice (`house-kit/LICENSE`) with any copy.

## Apply the style

1. Load `house-kit/tokens.css`, then `components.css`, then `drawkit/drawkit.css` if there are drawings, and `components.js` (optional).
2. Use only kit components (`hk-` classes). No raw hex, no raw font sizes, no green. Rust only on the one thing in focus.
3. Draw with `house-kit/drawkit/scene.py` (`Scene`, `defs`); see `drawkit/demos.py` for a box, plates and a tray. Put `defs()` once per page.
4. Every figure: one evidence label in a pill, a plain caption, `role="img"` and a title (drawkit does this).
5. Gaps are drawn as gaps (`hk-unknown`, `hk-pill--notrun`). "Not run" is never zero; "blocked" is never failed.
6. One `<h1>`, 44px targets, visible focus, reduced motion respected, works without script, 390px with no sideways scroll.

## Follow the method (METHOD.md)

1. Write **three concepts** (structure, lead idea, drawing, the one thing in focus). Show them.
2. Pick one, say why, and **iterate twice**, writing a critique before each round.
3. Build with existing patterns only; propose new patterns for the kit rather than one-off styles.
4. Run the fast guards while building and look at screenshots at DPR 2 (390 and 1440, light and dark).
5. Before launch, run all guards and do one privacy and claims review.

## Run the guards

```
python3 house-kit/guards/run_all.py --self-test
python3 house-kit/guards/run_all.py BUILD_DIR --terms PROJECT_TERMS.txt --click '[data-hk-tour-start]'
```

Fix failures at the source; never loosen a guard or raise a budget to pass. Report what each guard found.
See `references/guards.md` for each one.

## Do not

- Copy private names, figures or page text into the kit, the skill or examples. Use a neutral demo subject.
- Use rust for status, results or emphasis; use green anywhere.
- Skip the concepts step or the single pre-launch review.
