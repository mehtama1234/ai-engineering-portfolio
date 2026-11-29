# Components and tokens (see `house-kit/` at the repository root)

Files: `house-kit/tokens.css`, `house-kit/components.css`, `house-kit/components.js`, `house-kit/demo/index.src.html` (every part in use).

| Need | Markup | Notes |
|---|---|---|
| Evidence or status label | `<span class="hk-pill">Label</span>` | `--notrun` dashed and hatched; `--focus` rust, only for the one thing in focus |
| Seen or checked mark | `<span class="hk-stamp">` | ink, never rust; add `is-pressed` once |
| Not known marker | `<span class="hk-unknown">not run</span>` | hatched dash plus the word |
| Short by default | `<details class="hk-fold"><summary><span>..</span></summary><div class="hk-fold__body">` | 44px summary |
| Drawing sheet block | `<dl class="hk-title-block">` with DWG, REV, SCALE, STATUS | mono, 4 columns, 2 on a phone |
| Dialog | `<dialog class="hk-dialog">` and `<a data-hk-open="id" href="#id">` | link shows the words in the page without script |
| Steps | `<ol class="hk-steps">` with `data-state` here/done | shape carries state |
| Tour rail | `data-hk-stop`, `data-hk-code`, `data-hk-tour-start` | built by script; no script, no rail |
| Section note | `<aside class="hk-here"><span class="hk-here__k">This section</span><p>..</p>` | one plain sentence |
| Margin note | `<aside class="hk-margin">` | in the margin from 1100px, inline below |
| Figure | `<figure class="hk-figure"><div class="hk-plate">svg</div><figcaption>` | caption carries the label |

Tokens: colour (`--paper --card --sand --espresso --ink --mute --quiet --line --rust`), type (`--t-label` to `--t-num`, never under 14px), spacing (`--s0` to `--s7`, `--gutter`, `--hit`), motion (`--t1..--t3 --ease --ease-in --ease-pen --stagger`). Dark mode is the same names redefined: set `data-theme` to pin light or dark.
