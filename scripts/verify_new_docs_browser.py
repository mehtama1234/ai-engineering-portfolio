#!/usr/bin/env python3
"""Playwright Chromium Browser QA Gate for the 11 Signal Desk HTML pages.

Serves docs/ locally over 127.0.0.1 using ThreadingTCPServer, renders all 11
Signal Desk pages across Desktop (1280x800) and Mobile (390x844) viewports in
headless Chromium, asserts zero console errors, zero uncaught page errors, zero
external network requests, and zero horizontal overflows, and writes a
deterministic machine-readable receipt to docs/browser_qa_receipt.json (LF-only).
"""

from __future__ import annotations

import functools
import http.server
import json
import socketserver
import sys
import threading
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
RECEIPT_PATH = DOCS_DIR / "browser_qa_receipt.json"

CONTRACT_VERSION = "ai_engineering_portfolio.browser_qa_receipt.v1"

TARGET_PAGES: tuple[str, ...] = (
    "proofs.html",
    "ecosystem-status.html",
    "executive-sheet.html",
    "search.html",
    "downloads.html",
    "keynotes/distribution.html",
    "career-kit/apply.html",
    "career-kit/resume-builder.html",
    "career-kit/tracker.html",
    "career-kit/pitch-coach.html",
    "career-kit/case-study-studio.html",
)

VIEWPORTS: tuple[dict[str, Any], ...] = (
    {"name": "desktop", "width": 1280, "height": 800},
    {"name": "mobile", "width": 390, "height": 844},
)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Static file handler that suppresses routine access logs."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


class ReusableThreadingTCPServer(socketserver.ThreadingTCPServer):
    """ThreadingTCPServer with address reuse and daemon worker threads."""

    allow_reuse_address = True
    daemon_threads = True


def start_docs_server(docs_dir: Path = DOCS_DIR) -> tuple[ReusableThreadingTCPServer, int, threading.Thread]:
    """Start a local 127.0.0.1 HTTP server serving docs_dir on an ephemeral port."""
    handler = functools.partial(QuietHandler, directory=str(docs_dir))
    server = ReusableThreadingTCPServer(("127.0.0.1", 0), handler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port, thread


def is_external_request(url: str, local_port: int) -> bool:
    """Return True if a network request targets any origin outside local 127.0.0.1:local_port."""
    parsed = urlparse(url)
    if parsed.scheme in ("data", "blob", "about"):
        return False
    if parsed.scheme in ("http", "https"):
        return not (parsed.hostname == "127.0.0.1" and parsed.port == local_port)
    return True


def write_lf_json(path: Path, payload: dict[str, Any]) -> None:
    """Write deterministic LF-only JSON to disk."""
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    text = text.replace("\r\n", "\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def run_browser_qa(
    docs_dir: Path = DOCS_DIR,
    receipt_path: Path = RECEIPT_PATH,
) -> tuple[dict[str, Any], bool]:
    """Run headless Chromium QA across all target pages and viewports."""
    missing = [p for p in TARGET_PAGES if not (docs_dir / p).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing target docs pages: {missing}")

    server, port, thread = start_docs_server(docs_dir)
    base_url = f"http://127.0.0.1:{port}"

    page_results: list[dict[str, Any]] = []
    total_viewports = 0
    passed_viewports = 0
    total_overflows = 0
    total_console_errors = 0
    total_page_errors = 0
    total_external_requests = 0

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for rel_page in TARGET_PAGES:
                    url = f"{base_url}/{rel_page}"
                    viewport_reports: list[dict[str, Any]] = []

                    for vp in VIEWPORTS:
                        total_viewports += 1
                        context = browser.new_context(
                            viewport={"width": vp["width"], "height": vp["height"]},
                            device_scale_factor=1,
                        )
                        page = context.new_page()

                        console_errors: list[str] = []
                        page_errors: list[str] = []
                        external_requests: list[str] = []

                        page.on(
                            "console",
                            lambda msg, errs=console_errors: errs.append(msg.text)
                            if msg.type == "error"
                            else None,
                        )
                        page.on(
                            "pageerror",
                            lambda exc, errs=page_errors: errs.append(str(exc)),
                        )
                        page.on(
                            "request",
                            lambda req, exts=external_requests: exts.append(req.url)
                            if is_external_request(req.url, port)
                            else None,
                        )

                        response = page.goto(url, wait_until="networkidle", timeout=30000)
                        page.wait_for_load_state("load", timeout=15000)
                        # Allow one animation frame for client-side DOM hydration.
                        page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")

                        http_status = response.status if response is not None else 0
                        metrics = page.evaluate(
                            """() => {
                                const docEl = document.documentElement;
                                const body = document.body;
                                const innerWidth = window.innerWidth;
                                const docScrollWidth = docEl ? docEl.scrollWidth : 0;
                                const bodyScrollWidth = body ? body.scrollWidth : 0;
                                const scrollWidth = Math.max(docScrollWidth, bodyScrollWidth);
                                return {
                                    inner_width: innerWidth,
                                    scroll_width: scrollWidth,
                                    overflow_px: Math.max(0, scrollWidth - innerWidth),
                                    title: document.title || ""
                                };
                            }"""
                        )

                        overflow = metrics["scroll_width"] > metrics["inner_width"] + 1
                        vp_passed = (
                            http_status == 200
                            and not overflow
                            and len(console_errors) == 0
                            and len(page_errors) == 0
                            and len(external_requests) == 0
                        )

                        if vp_passed:
                            passed_viewports += 1
                        if overflow:
                            total_overflows += 1
                        total_console_errors += len(console_errors)
                        total_page_errors += len(page_errors)
                        total_external_requests += len(external_requests)

                        viewport_reports.append(
                            {
                                "viewport": vp["name"],
                                "width": vp["width"],
                                "height": vp["height"],
                                "http_status": http_status,
                                "inner_width": metrics["inner_width"],
                                "scroll_width": metrics["scroll_width"],
                                "overflow": overflow,
                                "console_errors": console_errors,
                                "page_errors": page_errors,
                                "external_requests": external_requests,
                                "passed": vp_passed,
                            }
                        )

                        context.close()

                    page_passed = all(v["passed"] for v in viewport_reports)
                    page_results.append(
                        {
                            "path": f"docs/{rel_page}",
                            "href": rel_page,
                            "passed": page_passed,
                            "viewports": viewport_reports,
                        }
                    )
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    all_passed = (
        passed_viewports == total_viewports
        and total_overflows == 0
        and total_console_errors == 0
        and total_page_errors == 0
        and total_external_requests == 0
    )

    receipt: dict[str, Any] = {
        "contract": CONTRACT_VERSION,
        "engine": "playwright-chromium-headless",
        "viewports_tested": [f"{vp['name']} ({vp['width']}x{vp['height']})" for vp in VIEWPORTS],
        "summary": {
            "pages": len(TARGET_PAGES),
            "viewports": total_viewports,
            "passed": passed_viewports,
            "failed": total_viewports - passed_viewports,
            "overflows": total_overflows,
            "console_errors": total_console_errors,
            "page_errors": total_page_errors,
            "external_requests": total_external_requests,
            "all_passed": all_passed,
        },
        "pages": page_results,
    }

    write_lf_json(receipt_path, receipt)
    return receipt, all_passed


def main() -> int:
    receipt, all_passed = run_browser_qa()
    summary = receipt["summary"]

    for page_entry in receipt["pages"]:
        for vp in page_entry["viewports"]:
            status = "PASS" if vp["passed"] else "FAIL"
            print(
                f"[{status}] {page_entry['href']} @ {vp['viewport']} "
                f"({vp['width']}x{vp['height']}): "
                f"status={vp['http_status']} "
                f"scrollWidth={vp['scroll_width']}/{vp['inner_width']} "
                f"console_err={len(vp['console_errors'])} "
                f"page_err={len(vp['page_errors'])} "
                f"ext_req={len(vp['external_requests'])}"
            )
            if not vp["passed"]:
                if vp["console_errors"]:
                    print(f"       console_errors: {vp['console_errors']}", file=sys.stderr)
                if vp["page_errors"]:
                    print(f"       page_errors: {vp['page_errors']}", file=sys.stderr)
                if vp["external_requests"]:
                    print(f"       external_requests: {vp['external_requests']}", file=sys.stderr)

    if not all_passed:
        print(
            f"[FAIL] Browser QA failed: {summary['passed']}/{summary['viewports']} passed, "
            f"overflows={summary['overflows']}, console_errors={summary['console_errors']}, "
            f"page_errors={summary['page_errors']}, external_requests={summary['external_requests']}.",
            file=sys.stderr,
        )
        return 1

    print(
        f"[OK] Browser QA receipt written to {RECEIPT_PATH.relative_to(REPO_ROOT)}: "
        f"{summary['passed']}/{summary['viewports']} Playwright Chromium renders PASS "
        f"({summary['pages']} pages x 2 viewports, 0 overflows, 0 console/page errors, 0 external requests)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
