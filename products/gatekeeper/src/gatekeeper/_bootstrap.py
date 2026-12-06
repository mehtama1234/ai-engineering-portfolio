"""Deterministic stdlib-only sys.path bootstrap for Gatekeeper wrapped packages."""

from __future__ import annotations

import sys
from pathlib import Path

WRAPPED_PACKAGES: tuple[str, ...] = (
    "eval-gate",
    "llm-judge-calib",
    "trace-replay-diff",
    "drift-sentinel",
    "redteam-harness",
)


def find_repo_root() -> Path:
    """Locate the monorepo root containing the ``packages/`` directory."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "packages").is_dir():
            return parent
    # Fallback: products/gatekeeper/src/gatekeeper/_bootstrap.py -> 4 levels up
    return here.parents[4]


def find_product_root() -> Path:
    """Locate ``products/gatekeeper`` directory."""
    return Path(__file__).resolve().parents[2]


def bootstrap_packages() -> list[Path]:
    """Idempotently prepend ``packages/<slug>/src`` for all wrapped packages to ``sys.path``."""
    repo_root = find_repo_root()
    added: list[Path] = []
    for slug in WRAPPED_PACKAGES:
        pkg_src = repo_root / "packages" / slug / "src"
        if not pkg_src.is_dir():
            raise FileNotFoundError(
                f"Wrapped package source directory not found: {pkg_src}"
            )
        pkg_str = str(pkg_src)
        if pkg_str not in sys.path:
            sys.path.insert(0, pkg_str)
            added.append(pkg_src)
    return added
