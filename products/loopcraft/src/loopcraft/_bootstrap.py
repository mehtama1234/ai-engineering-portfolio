"""Deterministic stdlib-only sys.path bootstrap for LoopCraft's wrapped packages."""

from __future__ import annotations

import sys
from pathlib import Path

WRAPPED_PACKAGES: tuple[str, ...] = (
    "voice-turn-latency",
    "bio-assay-loop",
    "grid-forecast-dispatch",
    "ats-skill-mapper",
    "portfolio-proof-cli",
)


def find_repo_root(start: Path | None = None) -> Path:
    """Resolve the monorepo root containing ``packages/``."""
    anchor = (start or Path(__file__)).resolve()
    for parent in anchor.parents:
        if (parent / "packages").is_dir():
            return parent
    return anchor.parents[4]


def find_product_root(start: Path | None = None) -> Path:
    """Resolve ``products/loopcraft`` directory."""
    anchor = (start or Path(__file__)).resolve()
    return anchor.parents[2]


def bootstrap_packages(repo_root: Path | None = None) -> Path:
    """Idempotently prepend all wrapped package ``src/`` directories to ``sys.path``."""
    root = (repo_root or find_repo_root()).resolve()
    packages_dir = root / "packages"
    for slug in WRAPPED_PACKAGES:
        src_dir = packages_dir / slug / "src"
        if not src_dir.is_dir():
            raise FileNotFoundError(
                f"Wrapped package source directory not found: {src_dir}"
            )
        src_str = str(src_dir)
        if src_str not in sys.path:
            sys.path.insert(0, src_str)
    return root
