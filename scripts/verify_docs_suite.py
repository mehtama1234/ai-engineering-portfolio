"""Deterministic Docs Suite Integrity & SHA-256 Receipt Gate.

Verifies all 5 compiled zero-CDN Signal Desk HTML apps in docs/ and writes
(or checks via --check) docs/manifest.json with LF-normalized byte counts
and SHA-256 receipts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = REPO_ROOT / "docs" / "manifest.json"
EXPANSION_SQLITE_PATH = REPO_ROOT / "data" / "canonical" / "expansion.sqlite"
EXPECTED_EXPANSION_SQLITE_SHA256 = (
    "8A7F48965217673224AEAE78CCDD8FCE76746F4A915D877748116C3655BC095B"
)

SCHEMA_VERSION = "ai_engineering_portfolio.docs_manifest.v1"

DOCS_SUITE_PAGES: tuple[str, ...] = (
    "docs/index.html",
    "docs/tour.html",
    "docs/architecture.html",
    "docs/evidence.html",
    "docs/career-kit/index.html",
)

BANNED_CLICHES: tuple[str, ...] = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

EXTERNAL_CDN_PATTERNS: tuple[str, ...] = (
    r"<script\b[^>]*\bsrc\s*=\s*[\"']?https?://",
    r"<link\b[^>]*\bhref\s*=\s*[\"']?https?://",
    r"https?://cdn\.",
    r"https?://unpkg\.com",
    r"https?://cdn\.jsdelivr\.net",
    r"https?://cdnjs\.cloudflare\.com",
    r"https?://fonts\.googleapis\.com",
    r"https?://fonts\.gstatic\.com",
    r"<script[^>]+src=",
    r"<link[^>]+rel=[\"']stylesheet[\"'][^>]+href=[\"']https?://",
)


def normalize_lf_bytes(raw: bytes) -> bytes:
    """Normalize CRLF line endings to LF for cross-OS deterministic hashing."""
    return raw.replace(b"\r\n", b"\n")


def compute_file_sha256_upper(path: Path) -> str:
    """Compute exact raw SHA-256 hex digest (uppercase) for binary files."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def check_expansion_sqlite_unmodified(repo_root: Path = REPO_ROOT) -> bool:
    """Verify data/canonical/expansion.sqlite exists and matches its canonical SHA-256."""
    db_path = repo_root / "data" / "canonical" / "expansion.sqlite"
    if not db_path.is_file():
        return False
    return compute_file_sha256_upper(db_path) == EXPECTED_EXPANSION_SQLITE_SHA256


def inspect_page(rel_path: str, repo_root: Path = REPO_ROOT) -> tuple[dict[str, Any], list[str]]:
    """Inspect one compiled docs HTML page and return (manifest_entry, errors)."""
    full_path = repo_root / rel_path
    errors: list[str] = []

    if not full_path.is_file():
        errors.append(f"Missing page: {rel_path}")
        return (
            {
                "path": rel_path,
                "bytes": 0,
                "sha256": "",
                "zero_cdn": False,
                "zero_cliches": False,
            },
            errors,
        )

    raw_bytes = full_path.read_bytes()
    normalized = normalize_lf_bytes(raw_bytes)
    if len(normalized) == 0:
        errors.append(f"Empty page: {rel_path}")

    text = normalized.decode("utf-8")
    lower_text = text.lower()

    cdn_hits = [
        pattern
        for pattern in EXTERNAL_CDN_PATTERNS
        if re.search(pattern, text, flags=re.IGNORECASE)
    ]
    if cdn_hits:
        errors.append(f"External CDN/script/link tag detected in {rel_path}: {cdn_hits}")

    cliche_hits = [cliche for cliche in BANNED_CLICHES if cliche in lower_text]
    if cliche_hits:
        errors.append(f"Banned cliches detected in {rel_path}: {cliche_hits}")

    entry = {
        "path": rel_path,
        "bytes": len(normalized),
        "sha256": hashlib.sha256(normalized).hexdigest(),
        "zero_cdn": len(cdn_hits) == 0,
        "zero_cliches": len(cliche_hits) == 0,
    }
    return entry, errors


def build_manifest(repo_root: Path = REPO_ROOT) -> tuple[dict[str, Any], list[str]]:
    """Inspect all 5 docs suite pages and build the manifest dictionary."""
    pages: list[dict[str, Any]] = []
    errors: list[str] = []

    for rel_path in DOCS_SUITE_PAGES:
        entry, page_errors = inspect_page(rel_path, repo_root=repo_root)
        pages.append(entry)
        errors.extend(page_errors)

    sqlite_ok = check_expansion_sqlite_unmodified(repo_root=repo_root)
    if not sqlite_ok:
        errors.append(
            "data/canonical/expansion.sqlite is missing or SHA-256 does not match "
            f"{EXPECTED_EXPANSION_SQLITE_SHA256}"
        )

    manifest: dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_pages": len(pages),
        "all_zero_cdn": all(p["zero_cdn"] for p in pages),
        "all_zero_cliches": all(p["zero_cliches"] for p in pages),
        "expansion_sqlite_unmodified": sqlite_ok,
        "pages": pages,
    }
    return manifest, errors


def write_manifest(manifest: dict[str, Any], manifest_path: Path = MANIFEST_PATH) -> None:
    """Write docs/manifest.json with strict LF line endings."""
    payload = json.dumps(manifest, indent=2) + "\n"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)


def verify_manifest(
    repo_root: Path = REPO_ROOT, manifest_path: Path = MANIFEST_PATH
) -> list[str]:
    """Verify existing docs/manifest.json matches disk state and integrity rules."""
    errors: list[str] = []

    if not manifest_path.is_file():
        return [f"Missing manifest file: {manifest_path}"]

    raw_manifest = manifest_path.read_bytes()
    if b"\r\n" in raw_manifest:
        errors.append(f"{manifest_path} contains CRLF line endings; expected LF only")

    try:
        recorded = json.loads(raw_manifest.decode("utf-8"))
    except json.JSONDecodeError as exc:
        return [f"Invalid JSON in {manifest_path}: {exc}"]

    live_manifest, live_errors = build_manifest(repo_root=repo_root)
    errors.extend(live_errors)

    if recorded.get("schema") != SCHEMA_VERSION:
        errors.append(
            f"Manifest schema mismatch: expected {SCHEMA_VERSION}, got {recorded.get('schema')}"
        )
    if recorded.get("total_pages") != len(DOCS_SUITE_PAGES):
        errors.append(
            f"Manifest total_pages mismatch: expected {len(DOCS_SUITE_PAGES)}, "
            f"got {recorded.get('total_pages')}"
        )
    if recorded.get("all_zero_cdn") is not True:
        errors.append("Manifest all_zero_cdn must be true")
    if recorded.get("all_zero_cliches") is not True:
        errors.append("Manifest all_zero_cliches must be true")
    if recorded.get("expansion_sqlite_unmodified") is not True:
        errors.append("Manifest expansion_sqlite_unmodified must be true")

    recorded_pages = recorded.get("pages")
    if recorded_pages != live_manifest["pages"]:
        errors.append("Manifest pages do not match live disk state:")
        rec_by_path = {
            p.get("path"): p for p in (recorded_pages or []) if isinstance(p, dict)
        }
        for live_page in live_manifest["pages"]:
            path = live_page["path"]
            rec_page = rec_by_path.get(path)
            if rec_page != live_page:
                errors.append(f"  - {path}: recorded={rec_page} live={live_page}")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify docs/ zero-CDN HTML suite and generate or check docs/manifest.json."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify existing docs/manifest.json matches disk without rewriting it.",
    )
    args = parser.parse_args(argv)

    if args.check:
        errors = verify_manifest()
        if errors:
            for err in errors:
                print(f"[FAIL] {err}", file=sys.stderr)
            return 1
        print(
            f"[OK] Verified {MANIFEST_PATH.relative_to(REPO_ROOT)}: "
            f"{len(DOCS_SUITE_PAGES)} pages, all_zero_cdn=true, "
            "all_zero_cliches=true, expansion_sqlite_unmodified=true."
        )
        return 0

    manifest, errors = build_manifest()
    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    write_manifest(manifest)
    print(
        f"[OK] Wrote {MANIFEST_PATH.relative_to(REPO_ROOT)}: "
        f"{manifest['total_pages']} pages verified and hashed (LF-normalized)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
