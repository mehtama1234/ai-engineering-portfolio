#!/usr/bin/env python3
"""Deterministic Playwright Chromium US-Letter PDF exporter for Signal Desk docs.

Serves docs/ locally over 127.0.0.1 using ThreadingTCPServer and renders 7 crisp,
print-ready US Letter PDFs directly from the compiled zero-CDN HTML pages:
  - docs/EXECUTIVE_PORTFOLIO_SHEET_2027.pdf
  - docs/career-kit/pdfs/JF05_AI_Platform_Inference_Resume.pdf
  - docs/career-kit/pdfs/JF06_GPU_Kernels_Compilers_Resume.pdf
  - docs/career-kit/pdfs/JF08_Robotics_Physical_AI_Resume.pdf
  - docs/career-kit/pdfs/JF09_AI_Security_Risk_Resume.pdf
  - docs/career-kit/pdfs/JF10_Clinical_Regulated_AI_Resume.pdf
  - docs/career-kit/pdfs/JF11_Forward_Deployed_Architect_Resume.pdf

Emits an LF-only manifest at docs/career-kit/pdfs/pdf_manifest.json containing
filename, path, source, bytes, and sha256 for all 7 PDFs.
"""

from __future__ import annotations

import functools
import hashlib
import http.server
import json
import socketserver
import sys
import threading
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
MANIFEST_PATH = DOCS_DIR / "career-kit" / "pdfs" / "pdf_manifest.json"
MIN_PDF_BYTES = 10 * 1024

PDF_TARGETS: tuple[dict[str, str], ...] = (
    {
        "source": "executive-sheet.html",
        "output": "docs/EXECUTIVE_PORTFOLIO_SHEET_2027.pdf",
    },
    {
        "source": "career-kit/resume-builder.html?track=JF05",
        "output": "docs/career-kit/pdfs/JF05_AI_Platform_Inference_Resume.pdf",
    },
    {
        "source": "career-kit/resume-builder.html?track=JF06",
        "output": "docs/career-kit/pdfs/JF06_GPU_Kernels_Compilers_Resume.pdf",
    },
    {
        "source": "career-kit/resume-builder.html?track=JF08",
        "output": "docs/career-kit/pdfs/JF08_Robotics_Physical_AI_Resume.pdf",
    },
    {
        "source": "career-kit/resume-builder.html?track=JF09",
        "output": "docs/career-kit/pdfs/JF09_AI_Security_Risk_Resume.pdf",
    },
    {
        "source": "career-kit/resume-builder.html?track=JF10",
        "output": "docs/career-kit/pdfs/JF10_Clinical_Regulated_AI_Resume.pdf",
    },
    {
        "source": "career-kit/resume-builder.html?track=JF11",
        "output": "docs/career-kit/pdfs/JF11_Forward_Deployed_Architect_Resume.pdf",
    },
)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Static file handler that suppresses routine HTTP access logs."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


class ReusableThreadingTCPServer(socketserver.ThreadingTCPServer):
    """ThreadingTCPServer with address reuse and daemon worker threads."""

    allow_reuse_address = True
    daemon_threads = True


def start_docs_server(
    docs_dir: Path = DOCS_DIR,
) -> tuple[ReusableThreadingTCPServer, int, threading.Thread]:
    """Start a local 127.0.0.1 HTTP server serving docs_dir on an ephemeral port."""
    handler = functools.partial(QuietHandler, directory=str(docs_dir))
    server = ReusableThreadingTCPServer(("127.0.0.1", 0), handler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port, thread


def compute_sha256(path: Path) -> str:
    """Compute lowercase SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def write_lf_json(path: Path, payload: dict[str, Any]) -> None:
    """Write deterministic LF-only JSON to disk."""
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    text = text.replace("\r\n", "\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def export_pdfs(
    repo_root: Path = REPO_ROOT,
    manifest_path: Path = MANIFEST_PATH,
) -> dict[str, Any]:
    """Render all 7 target PDFs using Playwright Chromium and emit pdf_manifest.json."""
    from playwright.sync_api import sync_playwright

    docs_dir = repo_root / "docs"
    server, port, thread = start_docs_server(docs_dir)
    base_url = f"http://127.0.0.1:{port}"
    entries: list[dict[str, Any]] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--disable-dev-shm-usage", "--no-sandbox", "--disable-gpu"],
            )
            try:
                for target in PDF_TARGETS:
                    source_rel = target["source"]
                    output_rel = target["output"]
                    out_path = repo_root / output_rel
                    out_path.parent.mkdir(parents=True, exist_ok=True)

                    context = browser.new_context(
                        viewport={"width": 1280, "height": 900},
                        device_scale_factor=1,
                    )
                    page = context.new_page()
                    url = f"{base_url}/{source_rel}"
                    response = page.goto(url, wait_until="networkidle", timeout=30000)
                    if response is None or response.status != 200:
                        status = response.status if response is not None else 0
                        raise RuntimeError(f"Failed to load {url}: HTTP {status}")

                    page.wait_for_load_state("load", timeout=15000)
                    page.evaluate(
                        "() => document.fonts ? document.fonts.ready : Promise.resolve()"
                    )
                    page.evaluate(
                        "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
                    )
                    page.emulate_media(media="print")
                    page.pdf(
                        path=str(out_path),
                        format="Letter",
                        print_background=True,
                        prefer_css_page_size=True,
                    )
                    context.close()

                    if not out_path.is_file():
                        raise RuntimeError(f"Expected PDF was not created: {output_rel}")
                    raw_head = out_path.read_bytes()[:5]
                    if raw_head != b"%PDF-":
                        raise RuntimeError(
                            f"Invalid PDF header in {output_rel}: {raw_head!r}"
                        )
                    size_bytes = out_path.stat().st_size
                    if size_bytes <= MIN_PDF_BYTES:
                        raise RuntimeError(
                            f"PDF too small ({size_bytes} bytes <= {MIN_PDF_BYTES}): {output_rel}"
                        )

                    sha256 = compute_sha256(out_path)
                    entries.append(
                        {
                            "filename": out_path.name,
                            "path": output_rel,
                            "source": f"docs/{source_rel}",
                            "bytes": size_bytes,
                            "sha256": sha256,
                        }
                    )
                    print(
                        f"[OK] {output_rel} ({size_bytes:,} bytes, sha256={sha256[:12]}...)"
                    )
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    manifest: dict[str, Any] = {
        "schema": "ai_engineering_portfolio.print_pdf_manifest.v1",
        "format": "Letter",
        "total_pdfs": len(entries),
        "pdfs": entries,
    }
    write_lf_json(manifest_path, manifest)
    print(
        f"[OK] Wrote {manifest_path.relative_to(repo_root)} ({len(entries)} PDFs verified)"
    )
    return manifest


def main() -> int:
    try:
        export_pdfs()
    except Exception as exc:  # noqa: BLE001
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
