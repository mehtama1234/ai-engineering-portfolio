# Guards (see `house-kit/guards/`)

Each guard has `--self-test` (plants failures, expects them caught). Run `python3 house-kit/guards/run_all.py --self-test` first.

| Guard | Fails on |
|---|---|
| `h1_guard.py PATH` | a page without exactly one h1 |
| `token_guard.py PATH` | a raw hex colour outside a `:root` token block; any green hue, hex, rgb, hsl or name |
| `type_guard.py PATH` | a font size that is not a `var(--t-*)` token |
| `terms_guard.py --terms LIST PATH` | any entry of the project's banned-terms list; an empty list |
| `tap_guard.py PAGE [--click SEL]` | a visible target under 44px (inline links in text are exempt) |
| `length_guard.py PAGE --budget N` | a page taller than N screens at 390 x 844 |
| `layout_guard.py PAGE` | console errors, failed requests, sideways scroll; at 390 and 1440, light and dark |

The three browser guards need Playwright (`HK_CHROMIUM` can point at a browser). Never raise a budget or relax a guard to pass.
