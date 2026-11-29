# Iterations (METHOD.md step 2), on the built pages

## Round 1: critique before touching anything

- **The drawings did not show the content.** The boxes in a row, the plates and the tray were generic and said nothing
  about job postings, chapters, packages, incidents or proof. Owner feedback agreed. Fix: every drawing is now the
  thing itself (`scripts/drawings.py`): a pile of postings ruled with text lines, a shelf of chapter books, taped package
  cartons, a beam snapped between two posts, a release gate with a block waiting in front, and stairs for reading depth.
- The loop ran as a long diagonal and sat small in a big ground plane. Fix: stations step along the level screen
  direction, each object casts its own shadow, no shared ground.
- Stairs faced away from the viewer and read as a bar chart. Fix: the lowest step is nearest.
- Mojibake ("Â·") from a Windows re-encode of the builders. Fix: the files are repaired; edits go through UTF-8 only.
- The Theme button wrapped onto two lines in a 390px bar. Fix: no wrap, a tighter bar under 480px.

## Round 2: critique before touching anything

- A first-time reader has to decode the hero caption to know which object is which stage. Fix: a label strip under the
  drawing (01 Postings ... 05 Proof); the shorter caption keeps one evidence label.
- The worked-example calculation was cut off at the right edge. Fix: it wraps.
- The beat sub-headings were 14px mono, hard to read as a sentence. Fix: an italic reading-face subtitle.
- "Next up" showed on every interview card, and filtered-out package cards stayed visible. Cause: kit classes set
  `display`, which beats the `hidden` attribute. Fix: one global `[hidden]{display:none!important}`.
- The packages filter's own example ("kv cache") found nothing, because the data says "kv-cache". Fix: hyphens and
  underscores are normalised on both sides.
- The workbench matcher listed eight packages, a wall on a phone. Fix: six.

Two rounds, then stop.

## Known conflict, left for the owner

The Pulse and Themes chart specs mark 2 or 3 bars with `em`, which charts.js draws in rust. That is more than one
thing in focus. The brief also says to keep every existing `data-chart` spec, so the specs are unchanged. One `em` per
chart would fix it.
