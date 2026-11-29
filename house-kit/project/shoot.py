#!/usr/bin/env python3
"""Screenshots for review: each page at 1440 and 390 wide, light and dark (pinned with data-theme), full page.

    python3 house-kit/project/shoot.py OUT_DIR PAGE.html [PAGE.html ...] [--max-height 6000] [--dpr 1]

Writes OUT_DIR/<page>-<width>-<theme>.png. Uses Playwright's chromium (set HK_CHROMIUM to use another browser).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    from playwright.sync_api import sync_playwright

    opts = {"--max-height": "6000", "--dpr": "1"}
    args, skip = [], False
    for i, a in enumerate(argv):
        if skip:
            skip = False
        elif a in opts:
            opts[a] = argv[i + 1]
            skip = True
        else:
            args.append(a)
    if len(args) < 2:
        print(__doc__)
        return 2
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    maxh, dpr = int(opts["--max-height"]), float(opts["--dpr"])
    kw = {"executable_path": os.environ["HK_CHROMIUM"]} if os.environ.get("HK_CHROMIUM") else {}
    with sync_playwright() as p:
        b = p.chromium.launch(**kw)
        for page_path in args[1:]:
            url = Path(page_path).resolve().as_uri()
            for w in (1440, 390):
                for theme in ("light", "dark"):
                    ctx = b.new_context(viewport={"width": w, "height": 900 if w > 600 else 844},
                                        device_scale_factor=dpr, color_scheme=theme)
                    pg = ctx.new_page()
                    pg.add_init_script(f"document.documentElement.setAttribute('data-theme','{theme}')")
                    pg.goto(url, wait_until="load")
                    pg.wait_for_timeout(250)
                    h = min(maxh, pg.evaluate("document.documentElement.scrollHeight"))
                    name = f"{Path(page_path).stem}-{w}-{theme}.png"
                    pg.screenshot(path=str(out / name), clip={"x": 0, "y": 0, "width": w, "height": h}, full_page=True)
                    ctx.close()
                    print("wrote", out / name)
        b.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
