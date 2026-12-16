#!/usr/bin/env python3
"""Domain-agnostic static + Playwright site verification suite for Signal Desk editorial readers."""

from __future__ import annotations

import hashlib
import http.server
import json
import re
import socketserver
import sys
import threading
from html.parser import HTMLParser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = REPO_ROOT / "site"

BANNED_CLICHES = [
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
]


class LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []
        self.text_chunks: list[str] = []
        self._in_skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._in_skip = True
        amap = dict(attrs)
        if tag in ("a", "link") and amap.get("href"):
            self.refs.append((tag, amap["href"] or ""))
        if tag in ("script", "img", "source") and amap.get("src"):
            self.refs.append((tag, amap["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._in_skip = False

    def handle_data(self, data: str) -> None:
        if not self._in_skip:
            self.text_chunks.append(data)


def check_static_integrity() -> list[str]:
    errors: list[str] = []
    manifest_path = SITE_DIR / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for rel, info in manifest.get("files", {}).items():
            fpath = SITE_DIR / rel
            if not fpath.exists():
                errors.append(f"Manifest file missing: {rel}")
                continue
            raw = fpath.read_bytes()
            if hashlib.sha256(raw).hexdigest() != info["sha256"]:
                errors.append(f"SHA-256 mismatch: {rel}")

    themes_path = SITE_DIR / "themes.html"
    if themes_path.exists() and themes_path.stat().st_size >= 300 * 1024:
        errors.append(f"themes.html exceeds 300 KB ({themes_path.stat().st_size} bytes)")

    html_files = list(sorted(SITE_DIR.glob("*.html")))
    studio_html = SITE_DIR / "studio" / "index.html"
    if studio_html.is_file():
        html_files.append(studio_html)

    for hfile in html_files:
        content = hfile.read_text(encoding="utf-8")
        parser = LinkCollector()
        parser.feed(content)
        visible = " ".join(parser.text_chunks).lower()
        rel_label = str(hfile.relative_to(SITE_DIR))
        for word in BANNED_CLICHES:
            if re.search(rf"\b{re.escape(word)}\b", visible):
                errors.append(f"Banned cliché '{word}' in {rel_label}")
        for tag, ref in parser.refs:
            if ref.startswith(("#", "mailto:")):
                continue
            if ref.startswith(("http://", "https://")):
                if tag in ("link", "script", "img"):
                    errors.append(f"External CDN asset in {rel_label}: <{tag}> {ref}")
                continue
            target = (hfile.parent / ref.split("#", 1)[0]).resolve()
            if not target.exists():
                errors.append(f"Broken local link in {rel_label}: {ref}")
    return errors


def run_browser_checks() -> tuple[list[str], dict]:
    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    stats = {"checks": 0, "overflows": 0, "console_errors": 0, "external_reqs": 0}
    all_html = sorted(p.name for p in SITE_DIR.glob("*.html"))
    if (SITE_DIR / "studio" / "index.html").is_file():
        all_html.append("studio/index.html")
    priority_pages = [
        "products.html",
        "index.html",
        "flagships.html",
        "deck.html",
        "one-pager.html",
        "studio/index.html",
        "tour.html",
        "command-center.html",
        "certification.html",
        "interview-sim.html",
        "api-docs.html",
        "cluster-lab.html",
        "memory-lab.html",
        "finops-lab.html",
        "data-curation-lab.html",
        "edge-quant-lab.html",
        "ann-index-lab.html",
        "specdecode-lab.html",
        "multiregion-lab.html",
        "toolbench-lab.html",
        "kernel-fusion-lab.html",
        "privacy-guardrails-lab.html",
        "eval-flywheel-lab.html",
        "moe-routing-lab.html",
        "testtime-scaling-lab.html",
        "multimodal-vlm-lab.html",
        "posttrain-lab.html",
        "rag-lab.html",
        "voice-lab.html",
        "roofline.html",
        "rollout-lab.html",
        "quickstart.html",
        "redteam.html",
        "agent-debugger.html",
        "briefings.html",
        "arena.html",
        "design-studio.html",
        "compliance.html",
        "career-os.html",
        "lab-studio.html",
        "workbench.html",
        "packages.html",
        "pulse.html",
        "interview.html",
        "architecture.html",
        "showcase.html",
        "themes.html",
        "ledger.html",
        "chapter-01.html",
        "chapter-10.html",
    ]
    pages = [name for name in priority_pages if name in all_html]
    if not pages:
        pages = all_html[:10]
    if not pages:
        return errors, stats

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(SITE_DIR), **kwargs)

        def log_message(self, format, *args):
            pass

    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    try:
        with sync_playwright() as p:
            console_errs: list[str] = []
            ext_reqs: list[str] = []

            def _attach(pg) -> None:
                pg.on("pageerror", lambda exc: console_errs.append(str(exc)))
                pg.on("console", lambda msg: console_errs.append(msg.text) if msg.type == "error" else None)
                pg.on(
                    "request",
                    lambda req: ext_reqs.append(req.url)
                    if not req.url.startswith(f"http://127.0.0.1:{port}/") and not req.url.startswith("data:")
                    else None,
                )

            def _launch_browser():
                return p.chromium.launch(
                    headless=True,
                    args=["--disable-dev-shm-usage", "--no-sandbox", "--disable-gpu"],
                )

            for vp_name, w, h in [("desktop", 1280, 800), ("mobile", 390, 844)]:
                for theme in ("light", "dark"):
                    browser = _launch_browser()
                    context = browser.new_context(viewport={"width": w, "height": h})
                    page = context.new_page()
                    _attach(page)
                    try:
                        for idx, fname in enumerate(pages):
                            if idx > 0 and idx % 8 == 0:
                                context.close()
                                browser.close()
                                browser = _launch_browser()
                                context = browser.new_context(viewport={"width": w, "height": h})
                                page = context.new_page()
                                _attach(page)
                            url = f"http://127.0.0.1:{port}/{fname}"
                            for attempt in range(4):
                                try:
                                    page.goto(url, wait_until="load")
                                    break
                                except Exception:
                                    if attempt == 3:
                                        raise
                                    try:
                                        context.close()
                                    except Exception:
                                        pass
                                    try:
                                        browser.close()
                                    except Exception:
                                        pass
                                    browser = _launch_browser()
                                    context = browser.new_context(viewport={"width": w, "height": h})
                                    page = context.new_page()
                                    _attach(page)
                            page.evaluate(f"document.documentElement.setAttribute('data-theme', '{theme}')")
                            page.wait_for_timeout(80)
                            ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
                            stats["checks"] += 1
                            if ov["sw"] > ov["iw"] + 1:
                                stats["overflows"] += 1
                                errors.append(f"Overflow on {fname} ({vp_name}/{theme}): {ov['sw']} > {ov['iw']}")
                    finally:
                        try:
                            context.close()
                        except Exception:
                            pass
                        try:
                            browser.close()
                        except Exception:
                            pass

            stats["console_errors"] = len(console_errs)
            stats["external_reqs"] = len(ext_reqs)
            errors.extend(f"Console error: {e}" for e in console_errs)
            errors.extend(f"External request: {u}" for u in ext_reqs)
    finally:
        httpd.shutdown()
        httpd.server_close()

    return errors, stats


def main() -> int:
    s_errs = check_static_integrity()
    b_errs, stats = run_browser_checks()
    all_errs = s_errs + b_errs
    print(
        f"Static: {'PASS' if not s_errs else f'FAIL ({len(s_errs)})'} | "
        f"Browser: {stats['checks']} combos, overflows={stats['overflows']}, "
        f"console_errors={stats['console_errors']}, external_reqs={stats['external_reqs']}"
    )
    for e in all_errs:
        print(f"  - {e}")
    return 1 if all_errs else 0


if __name__ == "__main__":
    sys.exit(main())
