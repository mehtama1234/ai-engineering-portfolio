#!/usr/bin/env python3
"""Automated Visual Screenshot Kit & Pure-Stdlib Manifest Verifier.

Captures headless Chromium PNG screenshots of the 4 flagship portfolio pages
(`index.html`, `command-center.html`, `control-plane.html`, `roofline.html`)
over an ephemeral local HTTP server, records a canonical timestamp-free
SHA-256 signed `manifest.json`, and provides a zero-dependency `--verify-only`
mode suitable for fast CI and `./go` verification gates.

`playwright.sync_api` is imported lazily inside `capture_snapshots()` only so
`--verify-only`, PNG IHDR parsing, and unit tests run on pure Python 3.10+
stdlib without Playwright installed.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import http.server
import json
import socketserver
import struct
import sys
import threading
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SITE_DIR = REPO_ROOT / "site"
DEFAULT_OUT_DIR = REPO_ROOT / "docs" / "screenshots"
MANIFEST_FILENAME = "manifest.json"
SCHEMA_VERSION = "1.0.0"
CONTRACT_ID = "ai-portfolio.visual-snapshots.v1"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

FLAGSHIP_PAGES: tuple[tuple[str, str], ...] = (
    ("index", "index.html"),
    ("command-center", "command-center.html"),
    ("control-plane", "control-plane.html"),
    ("roofline", "roofline.html"),
    ("studio", "studio/index.html"),
    ("guide", "guide/index.html"),
)

CONTAINER_SAFE_CHROMIUM_ARGS: tuple[str, ...] = (
    "--disable-dev-shm-usage",
    "--no-sandbox",
    "--disable-gpu",
)


def parse_viewport(spec: str) -> tuple[int, int]:
    """Parse a `WIDTHxHEIGHT` viewport string into positive integer dimensions."""
    raw = spec.strip().lower()
    if "x" not in raw:
        raise ValueError(f"Invalid viewport '{spec}': expected WIDTHxHEIGHT (e.g. 1280x800)")
    parts = raw.split("x", 1)
    try:
        width = int(parts[0])
        height = int(parts[1])
    except ValueError as exc:
        raise ValueError(f"Invalid viewport '{spec}': dimensions must be integers") from exc
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid viewport '{spec}': dimensions must be positive")
    return width, height


def read_png_dimensions(data: bytes) -> tuple[int, int]:
    """Parse (width, height) from a PNG IHDR chunk using pure stdlib."""
    if len(data) < 24:
        raise ValueError(f"PNG data too short ({len(data)} bytes; need >= 24)")
    if data[:8] != PNG_SIGNATURE:
        raise ValueError("Invalid PNG signature")
    if data[12:16] != b"IHDR":
        raise ValueError(f"Expected IHDR chunk at byte 12, found {data[12:16]!r}")
    width, height = struct.unpack(">II", data[16:24])
    if width == 0 or height == 0:
        raise ValueError(f"Invalid PNG IHDR dimensions: {width}x{height}")
    return int(width), int(height)


def canonical_manifest_bytes(manifest: dict[str, Any]) -> bytes:
    """Serialize manifest body deterministically excluding signature/timestamps."""
    clean = {
        k: v
        for k, v in manifest.items()
        if k not in ("manifest_sha256", "generated_at", "timestamp_utc")
    }
    return json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign_manifest(manifest: dict[str, Any]) -> str:
    """Compute canonical timestamp-free SHA-256 hex digest for a snapshot manifest."""
    return hashlib.sha256(canonical_manifest_bytes(manifest)).hexdigest()


def _is_hex_sha256(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _capture_single_attempt(
    playwright_obj: Any,
    base_url: str,
    page_name: str,
    out_png: Path,
    *,
    width: int,
    height: int,
    theme: str,
    full_page: bool,
) -> dict[str, int]:
    """Execute one fresh-browser capture attempt for a single page."""
    url = f"{base_url}/{page_name}"
    browser = None
    context = None
    console_errs: list[str] = []
    ext_reqs: list[str] = []
    http_errs: list[str] = []
    try:
        browser = playwright_obj.chromium.launch(
            headless=True,
            args=list(CONTAINER_SAFE_CHROMIUM_ARGS),
        )
        context = browser.new_context(
            viewport={"width": width, "height": height},
            device_scale_factor=1,
        )
        page = context.new_page()
        page.on("pageerror", lambda exc: console_errs.append(str(exc)))
        page.on(
            "console",
            lambda msg: console_errs.append(msg.text) if msg.type == "error" else None,
        )
        page.on(
            "request",
            lambda req: ext_reqs.append(req.url)
            if not req.url.startswith(f"{base_url}/")
            and not req.url.startswith("data:")
            and not req.url.startswith("blob:")
            else None,
        )
        page.on(
            "response",
            lambda resp: http_errs.append(f"{resp.status} {resp.url}")
            if resp.status >= 400
            else None,
        )

        page.goto(url, wait_until="networkidle", timeout=30_000)
        page.evaluate(
            "(t) => document.documentElement.setAttribute('data-theme', t)",
            theme,
        )
        if page_name == "studio/index.html":
            page.wait_for_selector("#root h1, #root h2", timeout=15_000)
        page.wait_for_timeout(200)
        page.screenshot(path=str(out_png), full_page=full_page)

        if console_errs:
            raise RuntimeError(f"Console errors on {page_name}: {console_errs}")
        if ext_reqs:
            raise RuntimeError(f"External network requests on {page_name}: {ext_reqs}")
        if http_errs:
            raise RuntimeError(f"HTTP >= 400 responses on {page_name}: {http_errs}")

        return {
            "console_errors": len(console_errs),
            "external_requests": len(ext_reqs),
            "http_errors": len(http_errs),
        }
    finally:
        if context is not None:
            with contextlib.suppress(Exception):
                context.close()
        if browser is not None:
            with contextlib.suppress(Exception):
                browser.close()


def _capture_single_page(
    playwright_obj: Any,
    base_url: str,
    page_name: str,
    out_png: Path,
    *,
    width: int,
    height: int,
    theme: str,
    full_page: bool,
    max_attempts: int = 3,
) -> dict[str, int]:
    """Capture a single page using a fresh Chromium browser instance per attempt."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return _capture_single_attempt(
                playwright_obj,
                base_url,
                page_name,
                out_png,
                width=width,
                height=height,
                theme=theme,
                full_page=full_page,
            )
        except Exception as exc:
            last_exc = exc
            if attempt >= max_attempts:
                raise RuntimeError(
                    f"Failed to capture {page_name} after {max_attempts} attempts: {exc}"
                ) from exc

    raise RuntimeError(f"Failed to capture {page_name}: {last_exc}")


def capture_snapshots(
    site_dir: Path = DEFAULT_SITE_DIR,
    out_dir: Path = DEFAULT_OUT_DIR,
    *,
    width: int = 1280,
    height: int = 800,
    theme: str = "light",
    full_page: bool = False,
    max_attempts: int = 3,
) -> dict[str, Any]:
    """Serve `site_dir` locally and capture PNG snapshots of the 4 flagship pages."""
    site_path = Path(site_dir).resolve()
    out_path = Path(out_dir).resolve()

    if not site_path.is_dir():
        raise FileNotFoundError(f"Site directory not found: {site_path}")
    missing_pages = [
        page_name for _, page_name in FLAGSHIP_PAGES if not (site_path / page_name).is_file()
    ]
    if missing_pages:
        raise FileNotFoundError(
            f"Missing flagship HTML pages in {site_path}: {', '.join(missing_pages)}"
        )

    # Lazy Playwright import so --verify-only and unit tests stay 100% pure-stdlib.
    from playwright.sync_api import sync_playwright

    out_path.mkdir(parents=True, exist_ok=True)

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(site_path), **kwargs)

        def log_message(self, format: str, *args: Any) -> None:
            pass

    class ReusableThreadingTCPServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    httpd = ReusableThreadingTCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    base_url = f"http://127.0.0.1:{port}"
    server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    server_thread.start()

    snapshots: list[dict[str, Any]] = []
    try:
        with sync_playwright() as p:
            for slug, page_name in FLAGSHIP_PAGES:
                filename = f"{slug}.png"
                png_path = out_path / filename
                checks = _capture_single_page(
                    p,
                    base_url,
                    page_name,
                    png_path,
                    width=width,
                    height=height,
                    theme=theme,
                    full_page=full_page,
                    max_attempts=max_attempts,
                )
                raw = png_path.read_bytes()
                png_w, png_h = read_png_dimensions(raw)
                snapshots.append(
                    {
                        "slug": slug,
                        "page": page_name,
                        "filename": filename,
                        "width": png_w,
                        "height": png_h,
                        "bytes": len(raw),
                        "sha256": hashlib.sha256(raw).hexdigest(),
                        "console_errors": checks["console_errors"],
                        "external_requests": checks["external_requests"],
                        "http_errors": checks["http_errors"],
                    }
                )
    finally:
        httpd.shutdown()
        httpd.server_close()

    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "contract": CONTRACT_ID,
        "viewport": {"width": width, "height": height},
        "theme": theme,
        "full_page": full_page,
        "snapshots": snapshots,
    }
    manifest["manifest_sha256"] = sign_manifest(manifest)

    manifest_path = out_path / MANIFEST_FILENAME
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def verify_snapshots(out_dir: Path = DEFAULT_OUT_DIR) -> tuple[bool, list[str]]:
    """Verify `manifest.json` and all 4 flagship PNGs using pure Python stdlib."""
    out_path = Path(out_dir).resolve()
    manifest_path = out_path / MANIFEST_FILENAME
    errors: list[str] = []

    if not manifest_path.is_file():
        return False, [f"Manifest not found: {manifest_path}"]

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, [f"Invalid manifest JSON ({manifest_path}): {exc}"]

    if not isinstance(manifest, dict):
        return False, ["Manifest root must be a JSON object"]

    recorded_manifest_sha = manifest.get("manifest_sha256")
    if not _is_hex_sha256(recorded_manifest_sha):
        errors.append("Manifest missing valid 64-hex manifest_sha256")
    else:
        expected_manifest_sha = sign_manifest(manifest)
        if recorded_manifest_sha != expected_manifest_sha:
            errors.append(
                f"Manifest SHA-256 mismatch: recorded={recorded_manifest_sha[:16]} "
                f"expected={expected_manifest_sha[:16]}"
            )

    snapshots = manifest.get("snapshots")
    if not isinstance(snapshots, list):
        errors.append("Manifest 'snapshots' must be a list")
        return False, errors

    expected_pages = {page_name for _, page_name in FLAGSHIP_PAGES}
    seen_pages: set[str] = set()

    for idx, entry in enumerate(snapshots):
        if not isinstance(entry, dict):
            errors.append(f"Snapshot entry #{idx} is not a JSON object")
            continue

        page_name = entry.get("page")
        filename = entry.get("filename")
        if not isinstance(page_name, str) or not page_name:
            errors.append(f"Snapshot entry #{idx} missing valid 'page'")
            continue
        if page_name in seen_pages:
            errors.append(f"Duplicate snapshot entry for page '{page_name}'")
        seen_pages.add(page_name)

        if not isinstance(filename, str) or not filename or Path(filename).name != filename:
            errors.append(f"Snapshot '{page_name}' has invalid filename: {filename!r}")
            continue

        png_path = out_path / filename
        if not png_path.is_file():
            errors.append(f"Missing screenshot PNG for '{page_name}': {png_path}")
            continue

        raw = png_path.read_bytes()
        expected_bytes = entry.get("bytes")
        if not isinstance(expected_bytes, int) or expected_bytes <= 0 or len(raw) != expected_bytes:
            errors.append(
                f"Byte size mismatch for '{filename}': actual={len(raw)} recorded={expected_bytes}"
            )

        expected_sha = entry.get("sha256")
        actual_sha = hashlib.sha256(raw).hexdigest()
        if not _is_hex_sha256(expected_sha) or actual_sha != expected_sha:
            errors.append(
                f"SHA-256 mismatch for '{filename}': actual={actual_sha[:16]} "
                f"recorded={str(expected_sha)[:16]}"
            )

        try:
            actual_w, actual_h = read_png_dimensions(raw)
        except ValueError as exc:
            errors.append(f"Corrupt PNG '{filename}': {exc}")
        else:
            rec_w = entry.get("width")
            rec_h = entry.get("height")
            if rec_w != actual_w or rec_h != actual_h:
                errors.append(
                    f"PNG IHDR dimension mismatch for '{filename}': "
                    f"actual={actual_w}x{actual_h} recorded={rec_w}x{rec_h}"
                )

        for zero_field in ("console_errors", "external_requests", "http_errors"):
            if zero_field in entry and entry[zero_field] != 0:
                errors.append(
                    f"Snapshot '{filename}' recorded non-zero {zero_field}={entry[zero_field]}"
                )

    missing_required = sorted(expected_pages - seen_pages)
    if missing_required:
        errors.append(f"Missing required flagship pages in manifest: {', '.join(missing_required)}")

    return len(errors) == 0, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Capture or verify flagship portfolio visual snapshots."
    )
    parser.add_argument(
        "--out-dir",
        default=str(DEFAULT_OUT_DIR),
        help="Output directory for PNG screenshots and manifest.json (default: docs/screenshots).",
    )
    parser.add_argument(
        "--site-dir",
        default=str(DEFAULT_SITE_DIR),
        help="Built static site directory to serve during capture (default: site).",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Verify existing manifest.json and PNGs using pure stdlib without Playwright.",
    )
    parser.add_argument(
        "--viewport",
        default="1280x800",
        help="Viewport dimensions in WIDTHxHEIGHT format (default: 1280x800).",
    )
    parser.add_argument(
        "--theme",
        choices=("light", "dark"),
        default="light",
        help="Theme attribute to set before capture (default: light).",
    )
    parser.add_argument(
        "--full-page",
        action="store_true",
        help="Capture full scrollable page height instead of viewport clip.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="emit_json",
        help="Emit machine-readable JSON output.",
    )
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir)

    if args.verify_only:
        ok, errors = verify_snapshots(out_dir=out_dir)
        if args.emit_json:
            print(json.dumps({"ok": ok, "out_dir": str(out_dir), "errors": errors}, indent=2))
        elif ok:
            manifest = json.loads((out_dir / MANIFEST_FILENAME).read_text(encoding="utf-8"))
            print(
                f"Visual Snapshots Verify PASS: {len(manifest['snapshots'])} PNGs "
                f"manifest_sha256={manifest['manifest_sha256'][:16]}"
            )
        else:
            print(f"Visual Snapshots Verify FAIL ({len(errors)} error(s)):", file=sys.stderr)
            for err in errors:
                print(f"  - {err}", file=sys.stderr)
        return 0 if ok else 1

    try:
        width, height = parse_viewport(args.viewport)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    manifest = capture_snapshots(
        site_dir=Path(args.site_dir),
        out_dir=out_dir,
        width=width,
        height=height,
        theme=args.theme,
        full_page=args.full_page,
    )
    ok, errors = verify_snapshots(out_dir=out_dir)
    if args.emit_json:
        print(json.dumps({"ok": ok, "manifest": manifest, "errors": errors}, indent=2))
    elif ok:
        print(
            f"Visual Snapshots Capture PASS: {len(manifest['snapshots'])} PNGs "
            f"({width}x{height}, theme={args.theme}) "
            f"manifest_sha256={manifest['manifest_sha256'][:16]}"
        )
    else:
        print(f"Visual Snapshots Capture FAIL ({len(errors)} error(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
