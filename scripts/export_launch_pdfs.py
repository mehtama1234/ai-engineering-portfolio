#!/usr/bin/env python3
"""Export vector-text launch PDFs and DPR-2 visual preview PNGs from site/.

Lazy-imports Playwright inside export_all() so the module itself remains
Python 3.10+ stdlib only.
"""

from __future__ import annotations

import http.server
import re
import socketserver
import threading
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = REPO_ROOT / "site"
DOCS_DIR = REPO_ROOT / "docs"
SHOTS_DIR = DOCS_DIR / "screenshots"


def count_pdf_pages(pdf_path: Path) -> int:
    raw = pdf_path.read_bytes()
    return len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", raw))


def export_all() -> dict[str, object]:
    from playwright.sync_api import sync_playwright

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(SITE_DIR), **kwargs)

        def log_message(self, format, *args):
            pass

    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    deck_pdf = DOCS_DIR / "AI_Platform_Portfolio_Deck.pdf"
    one_pager_pdf = DOCS_DIR / "EXECUTIVE_ONE_PAGER.pdf"

    shots = {
        "flagships": SHOTS_DIR / "flagships-1440.png",
        "deck_01": SHOTS_DIR / "deck-slide01-1440.png",
        "deck_03": SHOTS_DIR / "deck-slide03-1440.png",
        "one_pager": SHOTS_DIR / "one-pager-letter.png",
    }

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--disable-dev-shm-usage", "--no-sandbox", "--disable-gpu"],
            )
            try:
                # 1. Export 12-page 16:9 Deck PDF
                ctx_pdf = browser.new_context(viewport={"width": 1280, "height": 720})
                pg = ctx_pdf.new_page()
                pg.goto(f"http://127.0.0.1:{port}/deck.html", wait_until="networkidle")
                pg.evaluate("document.fonts.ready")
                pg.wait_for_timeout(150)
                pg.emulate_media(media="print")
                pg.pdf(
                    path=str(deck_pdf),
                    prefer_css_page_size=True,
                    print_background=True,
                )

                # 2. Export 1-page US-Letter Executive One-Pager PDF
                pg.goto(f"http://127.0.0.1:{port}/one-pager.html", wait_until="networkidle")
                pg.evaluate("document.fonts.ready")
                pg.wait_for_timeout(150)
                pg.emulate_media(media="print")
                pg.pdf(
                    path=str(one_pager_pdf),
                    format="Letter",
                    prefer_css_page_size=True,
                    print_background=True,
                )
                ctx_pdf.close()

                # 3. Capture DPR-2 Visual Previews
                ctx_shot = browser.new_context(
                    viewport={"width": 1440, "height": 900},
                    device_scale_factor=2,
                )
                sp = ctx_shot.new_page()
                sp.goto(f"http://127.0.0.1:{port}/flagships.html", wait_until="networkidle")
                sp.evaluate("document.fonts.ready")
                sp.wait_for_timeout(200)
                sp.screenshot(path=str(shots["flagships"]), full_page=True)

                sp.set_viewport_size({"width": 1440, "height": 840})
                sp.goto(f"http://127.0.0.1:{port}/deck.html#slide-1", wait_until="networkidle")
                sp.evaluate("document.fonts.ready")
                sp.wait_for_timeout(150)
                sp.screenshot(path=str(shots["deck_01"]), full_page=False)

                sp.goto(f"http://127.0.0.1:{port}/deck.html#slide-3", wait_until="networkidle")
                sp.evaluate("document.fonts.ready")
                sp.wait_for_timeout(150)
                sp.screenshot(path=str(shots["deck_03"]), full_page=False)
                ctx_shot.close()

                # 4. Capture 1-Page Letter preview (print media at 8.5in x 11in = 816x1056)
                ctx_letter = browser.new_context(
                    viewport={"width": 816, "height": 1056},
                    device_scale_factor=2,
                )
                lp = ctx_letter.new_page()
                lp.goto(f"http://127.0.0.1:{port}/one-pager.html", wait_until="networkidle")
                lp.evaluate("document.fonts.ready")
                lp.emulate_media(media="print")
                lp.wait_for_timeout(150)
                lp.screenshot(path=str(shots["one_pager"]), full_page=True)
                ctx_letter.close()
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    deck_pages = count_pdf_pages(deck_pdf)
    one_pager_pages = count_pdf_pages(one_pager_pdf)
    result = {
        "deck_pdf": str(deck_pdf),
        "deck_pages": deck_pages,
        "deck_bytes": deck_pdf.stat().st_size,
        "one_pager_pdf": str(one_pager_pdf),
        "one_pager_pages": one_pager_pages,
        "one_pager_bytes": one_pager_pdf.stat().st_size,
        "screenshots": {k: str(v) for k, v in shots.items()},
    }
    print(
        f"Deck PDF: {deck_pages} pages ({result['deck_bytes']:,} bytes) -> {deck_pdf.name}\n"
        f"One-Pager PDF: {one_pager_pages} page ({result['one_pager_bytes']:,} bytes) -> {one_pager_pdf.name}\n"
        f"Screenshots: {len(shots)} PNGs written to {SHOTS_DIR}"
    )
    if deck_pages != 12:
        raise SystemExit(f"Expected 12 pages in deck PDF, got {deck_pages}")
    if one_pager_pages != 1:
        raise SystemExit(f"Expected 1 page in one-pager PDF, got {one_pager_pages}")
    return result


if __name__ == "__main__":
    export_all()
