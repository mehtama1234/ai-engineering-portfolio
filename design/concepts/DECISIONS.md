# Design decisions (METHOD.md steps 1-2)

Boards: `design/concepts/1-landing.html` ... `5-nav.html` (rebuild with `python3 design/concepts/build.py`).

## Picks

| Family | Pick | Why | Taken from the others |
|---|---|---|---|
| Landing | A, The loop | It is the product's own structure (VISION.md: Sense → Understand → Build → Break → Prove). B's single number over-weights the job-board count; C's title block is good evidence but a weak lead. | C's title block, as the counts strip under the hero. B's ladder drawing, for the Reading-Depth Ladder section. |
| Chapter | B, Contents column | Gives the sticky contents and the progress line the brief asks for, keeps prose at 68ch. A's rail duplicates the contents; C hides the prose behind folds. | A's margin notes for counterevidence on wide screens. |
| Workbench | A, Tabs with input beside output | Side-by-side in/out is the brief. | B's rule: without script every tool shows in order (tabs are added by script), so the page still works without it. |
| Packages + interview | A, Track folds | 50 cards as a grid (C) is about 30 phone screens, over the 12-screen budget. The table (B) scrolls sideways at 320. Ten folds fit. | C's track pills, as a jump row. |
| Navigation | B, Bar and drawer | One 56px bar on phones. The drawer groups the 11 pages by the five stages, so the nav teaches the loop. A wraps into a wall at 320; C costs 150px of chrome. | |

## Concept-round critique (what the boards showed)

- On the espresso band the ghost button and the figure caption are near-invisible (ink on espresso). The band needs on-dark variants of button, eyebrow and caption.
- The step rail prints its number twice ("01 01 Sense"); the label must not repeat the counter.
- Rust must be on one thing per page. Today's theme chart marks three bars `em`; that becomes one.
- Pass and block must differ by shape and words: a pressed `hk-stamp--rect` ("Blocked", "Eligible") and plain sentences. Never green, never rust as a result colour.
- "Not run" receipts show `hk-pill--notrun`, never an empty pill or 0.

Iteration rounds 1 and 2 are on the built pages; their critiques are in `design/concepts/ITERATIONS.md`.
