"""Tier 3 — Cross-Feature Combination, Concurrency, Integrity & Playwright E2E tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import shutil
import subprocess
import sys
from typing import Any

import pytest

from tests.e2e_products.conftest import (
    PLAYWRIGHT_THEMES,
    PLAYWRIGHT_VIEWPORTS,
    PRODUCT_NAMES,
    PRODUCTS_SPEC,
    REPO_ROOT,
    assert_stages_cover_packages,
    http_get_json,
    http_post_json,
    product_server_url,
    run_product_cli,
    static_site_server_url,
    workbench_server_url,
)

_PLAYWRIGHT_SUBPROCESS_SCRIPT = r"""
import json
import sys
from playwright.sync_api import sync_playwright

url = sys.argv[1]
allowed_origin = sys.argv[2]
viewports = json.loads(sys.argv[3])
themes = json.loads(sys.argv[4])

combos = []
with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=["--disable-dev-shm-usage", "--no-sandbox", "--disable-gpu"],
    )
    try:
        for vp_name, width, height in viewports:
            for theme in themes:
                context = browser.new_context(
                    viewport={"width": width, "height": height},
                    color_scheme=theme,
                )
                page = context.new_page()
                console_errors = []
                page_errors = []
                external_requests = []

                page.on(
                    "console",
                    lambda msg, errs=console_errors: errs.append(msg.text)
                    if msg.type == "error"
                    else None,
                )
                page.on("pageerror", lambda err, errs=page_errors: errs.append(str(err)))

                def _on_request(req, ext=external_requests):
                    req_url = req.url
                    if not (
                        req_url == allowed_origin
                        or req_url.startswith(f"{allowed_origin}/")
                        or req_url.startswith("data:")
                        or req_url.startswith("blob:")
                    ):
                        ext.append(req_url)

                page.on("request", _on_request)

                try:
                    resp = page.goto(url, wait_until="load", timeout=30000)
                except Exception:
                    page = context.new_page()
                    page.on("request", _on_request)
                    resp = page.goto(url, wait_until="load", timeout=30000)
                status = resp.status if resp is not None else None
                page.evaluate(
                    "(t) => document.documentElement.setAttribute('data-theme', t)",
                    theme,
                )
                page.wait_for_timeout(150)
                metrics = page.evaluate(
                    "() => ({scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth})"
                )
                combos.append(
                    {
                        "viewport": vp_name,
                        "width": width,
                        "height": height,
                        "theme": theme,
                        "status": status,
                        "scrollWidth": metrics["scrollWidth"],
                        "innerWidth": metrics["innerWidth"],
                        "console_errors": console_errors,
                        "page_errors": page_errors,
                        "external_requests": external_requests,
                    }
                )
                context.close()
    finally:
        browser.close()

print(json.dumps(combos))
"""


def _find_playwright_python() -> str:
    """Locate a Python interpreter with playwright.sync_api installed."""
    candidates: list[str] = []
    for cand in (
        shutil.which("python3"),
        "/opt/pyenv/shims/python3",
        "/usr/bin/python3",
    ):
        if cand and cand != sys.executable and cand not in candidates and Path(cand).exists():
            candidates.append(cand)

    for exe in candidates:
        probe = subprocess.run(
            [exe, "-c", "import playwright.sync_api"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if probe.returncode == 0:
            return exe

    raise RuntimeError(
        "playwright.sync_api is not importable in the current interpreter "
        f"({sys.executable}) or any fallback python3 ({candidates})"
    )


def _run_playwright_in_process(url: str, allowed_origin: str) -> list[dict[str, Any]]:
    from playwright.sync_api import sync_playwright

    combos: list[dict[str, Any]] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--disable-dev-shm-usage"])
        try:
            for vp_name, width, height in PLAYWRIGHT_VIEWPORTS:
                for theme in PLAYWRIGHT_THEMES:
                    context = browser.new_context(
                        viewport={"width": width, "height": height},
                        color_scheme=theme,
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
                        lambda err, errs=page_errors: errs.append(str(err)),
                    )

                    def _on_request(req, ext=external_requests) -> None:
                        req_url = req.url
                        if not (
                            req_url == allowed_origin
                            or req_url.startswith(f"{allowed_origin}/")
                            or req_url.startswith("data:")
                            or req_url.startswith("blob:")
                        ):
                            ext.append(req_url)

                    page.on("request", _on_request)

                    resp = page.goto(url, wait_until="networkidle", timeout=30000)
                    status = resp.status if resp is not None else None
                    page.evaluate(
                        "(t) => document.documentElement.setAttribute('data-theme', t)",
                        theme,
                    )
                    page.wait_for_timeout(150)

                    metrics = page.evaluate(
                        "() => ({scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth})"
                    )
                    combos.append(
                        {
                            "viewport": vp_name,
                            "width": width,
                            "height": height,
                            "theme": theme,
                            "status": status,
                            "scrollWidth": metrics["scrollWidth"],
                            "innerWidth": metrics["innerWidth"],
                            "console_errors": console_errors,
                            "page_errors": page_errors,
                            "external_requests": external_requests,
                        }
                    )
                    context.close()
        finally:
            browser.close()
    return combos


def _run_playwright_via_subprocess(url: str, allowed_origin: str) -> list[dict[str, Any]]:
    py_exe = _find_playwright_python()
    proc = subprocess.run(
        [
            py_exe,
            "-c",
            _PLAYWRIGHT_SUBPROCESS_SCRIPT,
            url,
            allowed_origin,
            json.dumps(PLAYWRIGHT_VIEWPORTS),
            json.dumps(PLAYWRIGHT_THEMES),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert proc.returncode == 0, (
        f"Playwright subprocess ({py_exe}) failed for {url} (rc={proc.returncode}):\n"
        f"STDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    )
    return json.loads(proc.stdout)


def _verify_playwright_page(url: str, allowed_origin: str) -> None:
    """Verify desktop/mobile + light/dark zero-overflow, zero errors, and zero external requests."""
    try:
        import playwright.sync_api  # noqa: F401
        has_in_process_playwright = True
    except ImportError:
        has_in_process_playwright = False

    if has_in_process_playwright:
        combos = _run_playwright_in_process(url, allowed_origin)
    else:
        combos = _run_playwright_via_subprocess(url, allowed_origin)

    expected_count = len(PLAYWRIGHT_VIEWPORTS) * len(PLAYWRIGHT_THEMES)
    assert len(combos) == expected_count, (
        f"Expected {expected_count} Playwright viewport/theme checks for {url}, got {len(combos)}"
    )
    for combo in combos:
        vp_name = combo["viewport"]
        width = combo["width"]
        height = combo["height"]
        theme = combo["theme"]
        assert combo["status"] == 200, (
            f"Failed to load {url} ({vp_name}/{theme}): status={combo['status']}"
        )
        assert combo["scrollWidth"] <= combo["innerWidth"] + 1, (
            f"Horizontal overflow at {url} ({vp_name} {width}x{height}, theme={theme}): "
            f"scrollWidth={combo['scrollWidth']} > innerWidth={combo['innerWidth']}"
        )
        assert not combo["console_errors"], (
            f"Console errors at {url} ({vp_name}/{theme}): {combo['console_errors']}"
        )
        assert not combo["page_errors"], (
            f"Uncaught page errors at {url} ({vp_name}/{theme}): {combo['page_errors']}"
        )
        assert not combo["external_requests"], (
            f"Forbidden external network requests at {url} ({vp_name}/{theme}): {combo['external_requests']}"
        )


@pytest.mark.parametrize("product", ("gatekeeper", "trustplane", "loopcraft"))
def test_product_server_concurrent_requests(product: str) -> None:
    """Fire 12 concurrent mixed requests against a standalone product server."""
    with product_server_url(product) as base_url:
        def _worker(idx: int) -> tuple[int, dict]:
            kind = idx % 3
            if kind == 0:
                return http_get_json(f"{base_url}/api/health")
            if kind == 1:
                return http_get_json(f"{base_url}/api/scenarios")
            return http_post_json(f"{base_url}/api/run", {})

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(_worker, range(12)))

        assert len(results) == 12
        for status, payload in results:
            assert status == 200, f"Concurrent request failed with status {status}: {payload!r}"
            assert isinstance(payload, dict) and payload.get("product") == product


@pytest.mark.parametrize("product", PRODUCT_NAMES)
def test_cli_export_report_roundtrip(product: str, tmp_path: Path) -> None:
    """Verify CLI --export-report writes a complete, valid JSON report to disk."""
    report_path = tmp_path / f"{product}_report.json"
    proc = run_product_cli(product, ["--export-report", str(report_path)])
    assert proc.returncode == 0, (
        f"{product} --export-report failed (rc={proc.returncode}):\n"
        f"STDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    )
    assert report_path.is_file(), f"Exported report not created: {report_path}"

    report = json.loads(report_path.read_text(encoding="utf-8"))
    expected_pkgs = PRODUCTS_SPEC[product]
    assert report.get("product") == product
    assert set(report.get("wrapped_packages", [])) == set(expected_pkgs)
    assert_stages_cover_packages(report.get("stages"), expected_pkgs)
    assert isinstance(report.get("summary"), dict) and len(report["summary"]) > 0


def test_dual_mode_runtime_mode_consistency() -> None:
    """Verify static site/runtime-mode.json vs live workbench_server.py /runtime-mode.json."""
    static_rm_path = REPO_ROOT / "site" / "runtime-mode.json"
    assert static_rm_path.is_file(), f"Missing {static_rm_path}"
    static_rm = json.loads(static_rm_path.read_text(encoding="utf-8"))
    assert static_rm.get("mode") == "static_browser"

    with workbench_server_url() as base_url:
        status, live_rm = http_get_json(f"{base_url}/runtime-mode.json")
        assert status == 200
        assert live_rm.get("mode") == "live_python_backend"
        endpoints = live_rm.get("endpoints", [])
        assert any("/api/products" in str(ep) for ep in endpoints), (
            f"Live /runtime-mode.json must advertise /api/products, got {live_rm!r}"
        )


def test_site_manifest_sha256_includes_products_html() -> None:
    """Verify site/manifest.json records exact bytes and SHA-256 hash for site/products.html."""
    manifest_path = REPO_ROOT / "site" / "manifest.json"
    products_path = REPO_ROOT / "site" / "products.html"
    assert manifest_path.is_file(), f"Missing {manifest_path}"
    assert products_path.is_file(), f"Missing {products_path}"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files_map = manifest.get("files", {})
    assert "products.html" in files_map, (
        "site/manifest.json 'files' mapping must include 'products.html'"
    )

    entry = files_map["products.html"]
    raw_bytes = products_path.read_bytes()
    actual_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    assert entry.get("bytes") == len(raw_bytes), (
        f"manifest.json bytes mismatch for products.html: {entry.get('bytes')} != {len(raw_bytes)}"
    )
    assert entry.get("sha256") == actual_sha256, (
        f"manifest.json sha256 mismatch for products.html: {entry.get('sha256')} != {actual_sha256}"
    )


def test_playwright_site_products_html_layout_and_themes() -> None:
    """Verify site/products.html via Playwright across desktop/mobile and light/dark themes."""
    with static_site_server_url() as base_url:
        _verify_playwright_page(f"{base_url}/products.html", base_url)


@pytest.mark.parametrize("product", ("gatekeeper", "trustplane", "loopcraft"))
def test_playwright_standalone_product_uis_layout_and_themes(product: str) -> None:
    """Verify representative standalone product UIs via Playwright across desktop/mobile and light/dark."""
    with product_server_url(product) as base_url:
        _verify_playwright_page(f"{base_url}/", base_url)
