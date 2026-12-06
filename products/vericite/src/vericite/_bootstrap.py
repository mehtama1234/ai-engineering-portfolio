"""Idempotent stdlib sys.path bootstrap for VeriCite wrapped packages."""

from __future__ import annotations

from pathlib import Path
import sys

WRAPPED_PACKAGES: tuple[str, ...] = (
    "hybrid-rag-eval",
    "chunk-provenance",
    "citation-verifier",
    "context-budgeter",
    "lineage-guard",
)

PRODUCT_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = PRODUCT_ROOT.parent.parent


def bootstrap_packages() -> list[Path]:
    """Ensure all wrapped package src directories are present on sys.path."""
    added: list[Path] = []
    for slug in WRAPPED_PACKAGES:
        pkg_src = REPO_ROOT / "packages" / slug / "src"
        if not pkg_src.is_dir():
            raise FileNotFoundError(f"Wrapped package source directory not found: {pkg_src}")
        pkg_str = str(pkg_src)
        if pkg_str not in sys.path:
            sys.path.insert(0, pkg_str)
            added.append(pkg_src)
    return added
