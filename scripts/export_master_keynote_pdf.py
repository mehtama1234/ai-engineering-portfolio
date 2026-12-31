"""Export the 16-slide Flagship Master Keynote HTML to a crisp landscape 1-slide-per-page PDF via Playwright Chromium."""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_HTML = REPO_ROOT / "docs" / "keynotes" / "00_state_of_production_ai_2026_keynote.html"
OUT_PDF = REPO_ROOT / "docs" / "keynotes" / "00_state_of_production_ai_2026_keynote.pdf"


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(SRC_HTML.as_uri(), wait_until="load")
        page.emulate_media(media="print")
        page.pdf(
            path=str(OUT_PDF),
            format="Letter",
            landscape=True,
            print_background=True,
            margin={"top": "0.25in", "right": "0.25in", "bottom": "0.25in", "left": "0.25in"},
        )
        browser.close()
    size = OUT_PDF.stat().st_size
    print(f"[OK] Exported {OUT_PDF} ({size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
