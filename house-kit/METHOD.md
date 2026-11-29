# The design method

A way of working that keeps pages calm, consistent and honest. It is five steps. Do them in order; do not skip step 5.

## 1. Three concepts

Before any build, make **three** different concepts for the page: different structure, different lead idea, different
drawing. A concept is a short written brief (what the reader sees first, the one drawing, the one interaction, the phone
view) and, if useful, a rough sketch. Do not start from the first idea; it is rarely the best one.
State, for each, the single thing in focus (the only place rust appears).

## 2. Pick one and iterate twice

Choose one concept and say why. Then iterate **twice**. After each round, write a **critique** before touching anything:
what a first-time reader would miss, what is crowded, what is decoration, what claims more than the evidence shows,
what fails at 390px or in dark. Fix only what the critique names. Two rounds, then stop; more rounds are polish, not design.

## 3. Build with existing patterns only

Build from the kit: tokens, components, drawkit. If a page needs something new, first ask whether an existing component
can carry it. A new pattern is a decision, written down with the reason, and added to the kit for everyone, not made
for one page. Page-only CSS is layout and spacing, with every value a token. No raw colours, no raw font sizes.

## 4. Fast checks while building

Run the quick guards after every meaningful change, not at the end:
`h1_guard`, `token_guard`, `type_guard`, `terms_guard`, and `layout_guard` at 390 and 1440 in light and dark.
Look at screenshots at DPR 2 yourself; a guard cannot see an overlap or a crowded caption.

## 5. Full checks, then one review before launch

Once, before launch: run every guard (`run_all.py`: add `tap_guard` and `length_guard`), then a **privacy and claims
review** by someone who did not build the page:

- Does anything name a person, a codename, a customer, an internal product or a tool the project should keep private?
  Run the project's banned-terms guard (see below) and also read the page.
- Does every figure carry exactly one evidence label, and does the label match the evidence?
- Is every gap drawn as a gap, "not run" never shown as zero, "blocked" never shown as failed?
- Could a reader work out something private from a drawing, a count, an ordering or a colour? Drawn objects with
  repeated parts should be one continuous block, so nothing can be counted.
- Does motion, emphasis or colour ever differ by a result? It must not.

## The banned-terms list

Each project keeps its own banned-terms list: names, codes and words it must never publish, and words that over-claim.
Keep it private to the project and outside the folder you publish. A guard (`terms_guard.py`) reads the file and fails the
build on any match. Add to the list whenever the review finds something new. The kit ships only the guard and an example format.

## Budgets

Set a page-length budget up front (screens at 390 x 844) and hold it. When a page goes over, cut or fold.
