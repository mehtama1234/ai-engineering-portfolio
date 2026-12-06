"""Deterministic stdlib-only sys.path bootstrap for DataForge wrapped packages."""

from __future__ import annotations

import sys
from pathlib import Path

WRAPPED_PACKAGES: tuple[str, ...] = (
    "pref-pair-auditor",
    "dpo-rlhf-sim",
    "synth-data-filter",
    "leakage-detector",
    "ablation-ledger",
)

PRODUCT_ROOT: Path = Path(__file__).resolve().parents[2]
REPO_ROOT: Path = PRODUCT_ROOT.parent.parent


def bootstrap_packages() -> list[Path]:
    """Idempotently add each wrapped package's src directory to sys.path."""
    added: list[Path] = []
    for slug in WRAPPED_PACKAGES:
        pkg_src = REPO_ROOT / "packages" / slug / "src"
        if not pkg_src.is_dir():
            raise FileNotFoundError(
                f"Wrapped package source directory not found: {pkg_src}"
            )
        pkg_str = str(pkg_src)
        if pkg_str not in sys.path:
            sys.path.insert(0, pkg_str)
            added.append(pkg_src)
    return added
