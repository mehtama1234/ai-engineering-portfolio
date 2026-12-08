#!/usr/bin/env python3
"""Verify Signal Desk v0.4.0 Studio bundle, zero-CDN build, and multi-view Playwright audit.

Stdlib-only at import time; lazily imports playwright.sync_api for browser checks.
"""

from __future__ import annotations

import argparse
import http.server
import json
import re
import socketserver
import sys
import threading
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = REPO_ROOT / "site"
STUDIO_DIR = SITE_DIR / "studio"
STUDIO_INDEX = STUDIO_DIR / "index.html"
STUDIO_ASSETS = STUDIO_DIR / "assets"
STUDIO_BUNDLE = STUDIO_DIR / "data" / "studio-bundle.json"

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

EXTERNAL_CDN_RE = re.compile(
    r"https?://|fonts\.googleapis|fonts\.gstatic|unpkg\.com|cdn\.jsdelivr\.net|cdnjs\.cloudflare\.com",
    re.IGNORECASE,
)

STUDIO_VIEWS: tuple[tuple[str, str], ...] = (
    ("atlas", "studio/index.html#atlas"),
    ("course", "studio/index.html#course?chapter=ch04"),
    ("flow", "studio/index.html#flow"),
    ("labs", "studio/index.html#labs?tab=roofline"),
    ("portfolio", "studio/index.html#portfolio"),
    ("war-room", "studio/index.html#war-room"),
    ("proof", "studio/index.html#proof"),
)

VIEWPORTS: tuple[tuple[str, int, int], ...] = (
    ("desktop", 1280, 800),
    ("mobile", 390, 844),
)

THEMES: tuple[str, ...] = ("research-light", "research-dark")


def verify_static_studio() -> tuple[list[str], dict[str, Any]]:
    """Verify studio-bundle.json, site/studio/index.html, local fonts, zero CDN, zero cliches."""
    errors: list[str] = []
    stats: dict[str, Any] = {
        "bundle_bytes": 0,
        "woff2_count": 0,
        "css_count": 0,
        "js_count": 0,
    }

    if not STUDIO_BUNDLE.is_file():
        errors.append(f"Missing studio bundle: {STUDIO_BUNDLE}")
    else:
        raw_bundle = STUDIO_BUNDLE.read_text(encoding="utf-8")
        stats["bundle_bytes"] = len(raw_bundle.encode("utf-8"))
        try:
            bundle = json.loads(raw_bundle)
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in studio-bundle.json: {exc}")
        else:
            bundle_schema = bundle.get("schema_version") or bundle.get("schema")
            if bundle_schema != "studio-bundle.v1":
                errors.append(f"Unexpected bundle schema: {bundle_schema!r}")
            for req_key in (
                "command_center",
                "chapters",
                "labs",
                "packages",
                "products",
                "control_plane",
                "agent_dags",
                "simulators",
                "war_room",
                "certification",
                "career_os",
                "briefings",
                "compliance",
                "passport",
            ):
                if req_key not in bundle:
                    errors.append(f"studio-bundle.json missing required key: {req_key}")

    if not STUDIO_INDEX.is_file():
        errors.append(f"Missing built Studio entrypoint: {STUDIO_INDEX}")
    else:
        index_html = STUDIO_INDEX.read_text(encoding="utf-8")
        if EXTERNAL_CDN_RE.search(index_html):
            errors.append("External CDN URL detected in site/studio/index.html")
        for word in BANNED_CLICHES:
            if re.search(rf"\b{re.escape(word)}\b", index_html, re.IGNORECASE):
                errors.append(f"Banned cliche '{word}' in site/studio/index.html")

    if not STUDIO_ASSETS.is_dir():
        errors.append(f"Missing Studio assets directory: {STUDIO_ASSETS}")
    else:
        woff2_files = sorted(STUDIO_ASSETS.glob("*.woff2"))
        css_files = sorted(STUDIO_ASSETS.glob("*.css"))
        js_files = sorted(STUDIO_ASSETS.glob("*.js"))
        stats["woff2_count"] = len(woff2_files)
        stats["css_count"] = len(css_files)
        stats["js_count"] = len(js_files)

        if len(woff2_files) < 8:
            errors.append(f"Expected >= 8 local .woff2 fonts in site/studio/assets/, found {len(woff2_files)}")
        if not css_files:
            errors.append("No compiled CSS bundle found in site/studio/assets/")
        if not js_files:
            errors.append("No compiled JS bundle found in site/studio/assets/")

        for css_path in css_files:
            css_text = css_path.read_text(encoding="utf-8")
            if EXTERNAL_CDN_RE.search(css_text):
                errors.append(f"External CDN URL detected in {css_path.name}")

    web_src = REPO_ROOT / "web" / "src"
    if web_src.is_dir():
        for src_file in sorted(web_src.rglob("*")):
            if src_file.suffix in (".ts", ".tsx", ".css"):
                text = src_file.read_text(encoding="utf-8")
                for word in BANNED_CLICHES:
                    if re.search(rf"\b{re.escape(word)}\b", text, re.IGNORECASE):
                        errors.append(f"Banned cliche '{word}' in {src_file.relative_to(REPO_ROOT)}")

    return errors, stats


_WCAG_CONTRAST_JS = r"""
() => {
  function parseRgba(str) {
    if (!str) return null;
    const m = str.match(/rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,/\s]+([\d.]+))?\s*\)/i);
    if (!m) return null;
    return {
      r: parseFloat(m[1]),
      g: parseFloat(m[2]),
      b: parseFloat(m[3]),
      a: m[4] === undefined ? 1 : parseFloat(m[4]),
    };
  }
  function effectiveBg(el) {
    let cur = el;
    while (cur) {
      const bg = parseRgba(getComputedStyle(cur).backgroundColor);
      if (bg && bg.a > 0.05) return bg;
      cur = cur.parentElement;
    }
    return { r: 255, g: 255, b: 255, a: 1 };
  }
  function relLum(c) {
    const ch = [c.r, c.g, c.b].map((v) => {
      const s = v / 255;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  }
  function contrast(fg, bg) {
    const l1 = relLum(fg);
    const l2 = relLum(bg);
    const hi = Math.max(l1, l2);
    const lo = Math.min(l1, l2);
    return (hi + 0.05) / (lo + 0.05);
  }
  const results = [];
  const main = document.querySelector('#studio-main') || document.querySelector('main') || document.body;
  const heading = main.querySelector('h1') || document.querySelector('h1') || main.querySelector('h2');
  const para = Array.from(main.querySelectorAll('p')).find((p) => {
    const rect = p.getBoundingClientRect();
    return rect.width > 40 && rect.height > 10 && (p.innerText || '').trim().length > 15;
  }) || document.body;

  for (const [label, el] of [['heading', heading], ['body', para]]) {
    if (!el) continue;
    const style = getComputedStyle(el);
    const fg = parseRgba(style.color);
    const bg = effectiveBg(el);
    if (fg && bg) {
      results.push({
        label,
        ratio: Number(contrast(fg, bg).toFixed(2)),
        fg: style.color,
        bg: `rgb(${bg.r}, ${bg.g}, ${bg.b})`,
      });
    }
  }
  return results;
}
"""


def run_playwright_audit() -> tuple[list[str], dict[str, Any]]:
    """Run headless Chromium audit across all 7 Studio views x 2 viewports x 2 themes + interactive smoke."""
    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    stats: dict[str, Any] = {
        "matrix_checks": 0,
        "overflows": 0,
        "console_errors": 0,
        "page_errors": 0,
        "external_reqs": 0,
        "http_errors": 0,
        "contrast_failures": 0,
        "interactive_checks": 0,
    }

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(SITE_DIR), **kwargs)

        def log_message(self, format: str, *args: Any) -> None:
            pass

    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                args=["--disable-dev-shm-usage", "--no-sandbox", "--disable-gpu"]
            )
            try:
                for vp_name, width, height in VIEWPORTS:
                    for theme in THEMES:
                        context = browser.new_context(viewport={"width": width, "height": height})
                        context.add_init_script(
                            f"localStorage.setItem('sd-studio-theme', {json.dumps(theme)});"
                            f"document.addEventListener('DOMContentLoaded', () => {{"
                            f" if (document.documentElement) document.documentElement.setAttribute('data-theme', {json.dumps(theme)});"
                            f"}});"
                        )
                        page = context.new_page()

                        console_errs: list[str] = []
                        page_errs: list[str] = []
                        ext_reqs: list[str] = []
                        http_errs: list[str] = []

                        def on_console(msg: Any) -> None:
                            if msg.type == "error":
                                console_errs.append(msg.text)

                        def on_pageerror(err: Any) -> None:
                            page_errs.append(str(err))

                        def on_request(req: Any) -> None:
                            u = req.url
                            if not u.startswith((f"http://127.0.0.1:{port}/", "data:", "blob:")):
                                ext_reqs.append(u)

                        def on_response(resp: Any) -> None:
                            if resp.status >= 400:
                                http_errs.append(f"{resp.status} {resp.url}")

                        page.on("console", on_console)
                        page.on("pageerror", on_pageerror)
                        page.on("request", on_request)
                        page.on("response", on_response)

                        for view_id, rel_url in STUDIO_VIEWS:
                            console_errs.clear()
                            page_errs.clear()
                            ext_reqs.clear()
                            http_errs.clear()

                            url = f"http://127.0.0.1:{port}/{rel_url}"
                            page.goto(url, wait_until="networkidle", timeout=20000)
                            page.evaluate(
                                f"document.documentElement.setAttribute('data-theme', {json.dumps(theme)});"
                            )
                            page.wait_for_selector("#root h1, #root h2", timeout=15000)
                            page.wait_for_timeout(180)
                            stats["matrix_checks"] += 1

                            root_len = page.evaluate(
                                "() => (document.getElementById('root')?.innerText || '').trim().length"
                            )
                            if root_len < 80:
                                errors.append(
                                    f"Empty/short #root render on {view_id} ({vp_name}, {theme}): len={root_len}"
                                )

                            dims = page.evaluate(
                                "() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })"
                            )
                            if dims["sw"] > dims["iw"] + 1:
                                stats["overflows"] += 1
                                errors.append(
                                    f"Horizontal overflow on {view_id} ({vp_name}, {theme}): "
                                    f"scrollWidth={dims['sw']} > innerWidth={dims['iw']}"
                                )

                            if console_errs:
                                stats["console_errors"] += len(console_errs)
                                errors.append(
                                    f"Console errors on {view_id} ({vp_name}, {theme}): {console_errs[:3]}"
                                )
                            if page_errs:
                                stats["page_errors"] += len(page_errs)
                                errors.append(
                                    f"Uncaught page errors on {view_id} ({vp_name}, {theme}): {page_errs[:3]}"
                                )
                            if ext_reqs:
                                stats["external_reqs"] += len(ext_reqs)
                                errors.append(
                                    f"External network requests on {view_id} ({vp_name}, {theme}): {ext_reqs[:3]}"
                                )
                            if http_errs:
                                stats["http_errors"] += len(http_errs)
                                errors.append(
                                    f"HTTP >= 400 on {view_id} ({vp_name}, {theme}): {http_errs[:3]}"
                                )

                            contrast_items = page.evaluate(_WCAG_CONTRAST_JS)
                            for item in contrast_items:
                                if item["ratio"] < 4.5:
                                    stats["contrast_failures"] += 1
                                    errors.append(
                                        f"WCAG AA contrast failure on {view_id} ({vp_name}, {theme}) "
                                        f"{item['label']}: {item['ratio']}:1 < 4.5:1 (fg={item['fg']}, bg={item['bg']})"
                                    )

                        context.close()

                # Interactive smoke checks on desktop research-light
                smoke_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                smoke_ctx.add_init_script(
                    "localStorage.setItem('sd-studio-theme', 'research-light');"
                    "document.addEventListener('DOMContentLoaded', () => {"
                    " if (document.documentElement) document.documentElement.setAttribute('data-theme', 'research-light');"
                    "});"
                )
                smoke_page = smoke_ctx.new_page()
                smoke_errs: list[str] = []
                smoke_page.on("console", lambda m: smoke_errs.append(m.text) if m.type == "error" else None)
                smoke_page.on("pageerror", lambda e: smoke_errs.append(str(e)))

                # 1. Course Reader: Open Broken Debugging Lab drawer
                smoke_page.goto(
                    f"http://127.0.0.1:{port}/studio/index.html#course?chapter=ch04",
                    wait_until="networkidle",
                    timeout=20000,
                )
                smoke_page.wait_for_selector("#root h1, #root h2", timeout=15000)
                lab_btn = smoke_page.locator("button", has_text=re.compile(r"Open Broken Debugging Lab", re.I)).first
                if lab_btn.count() == 0:
                    errors.append("Interactive smoke: 'Open Broken Debugging Lab' button not found in #course")
                else:
                    lab_btn.click()
                    smoke_page.wait_for_timeout(200)
                    drawer_visible = smoke_page.locator("[role='dialog'], .sd-drawer").first.is_visible()
                    if not drawer_visible:
                        errors.append("Interactive smoke: Debugging Lab drawer did not become visible")
                    else:
                        stats["interactive_checks"] += 1

                # 2. Flow Control Plane: switch a chaos scenario
                smoke_page.goto(
                    f"http://127.0.0.1:{port}/studio/index.html#flow",
                    wait_until="networkidle",
                    timeout=20000,
                )
                smoke_page.wait_for_selector("#root h1, #root h2", timeout=15000)
                gd_btn = smoke_page.locator("button", has_text=re.compile(r"GD-02", re.I)).first
                if gd_btn.count() == 0:
                    errors.append("Interactive smoke: chaos scenario button GD-02 not found in #flow")
                else:
                    gd_btn.click()
                    smoke_page.wait_for_timeout(200)
                    stats["interactive_checks"] += 1

                # 3. Systems Lab Bench: switch a simulator tab
                smoke_page.goto(
                    f"http://127.0.0.1:{port}/studio/index.html#labs?tab=roofline",
                    wait_until="networkidle",
                    timeout=20000,
                )
                smoke_page.wait_for_selector("#root h1, #root h2", timeout=15000)
                tab_btn = smoke_page.locator("button, [role='tab']", has_text=re.compile(r"Cluster|Hybrid RAG", re.I)).first
                if tab_btn.count() == 0:
                    errors.append("Interactive smoke: simulator tab button not found in #labs")
                else:
                    tab_btn.click()
                    smoke_page.wait_for_timeout(250)
                    stats["interactive_checks"] += 1

                if smoke_errs:
                    errors.append(f"Interactive smoke runtime errors: {smoke_errs[:5]}")

                smoke_ctx.close()
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    return errors, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Signal Desk v0.4.0 Studio build and multi-view Playwright audit.")
    parser.add_argument("--static-only", action="store_true", help="Run only static bundle/asset checks (no Playwright).")
    args = parser.parse_args(argv)

    static_errors, static_stats = verify_static_studio()
    if static_errors:
        print("[FAIL] Studio static integrity errors:")
        for err in static_errors:
            print(f"  - {err}")
        return 1

    print(
        f"[OK] Studio static integrity passed "
        f"(bundle={static_stats['bundle_bytes'] / 1024:.1f} KB, "
        f"woff2={static_stats['woff2_count']}, css={static_stats['css_count']}, js={static_stats['js_count']})"
    )

    if args.static_only:
        return 0

    pw_errors, pw_stats = run_playwright_audit()
    if pw_errors:
        print("[FAIL] Studio Playwright multi-view audit errors:")
        for err in pw_errors:
            print(f"  - {err}")
        return 1

    print(
        f"[OK] Studio Playwright audit passed "
        f"(matrix={pw_stats['matrix_checks']} views×viewports×themes, "
        f"interactive={pw_stats['interactive_checks']}/3, "
        f"overflows=0, console_errors=0, external_reqs=0, contrast_failures=0)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
