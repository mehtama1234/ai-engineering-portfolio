"""Stdlib-only idempotent sys.path bootstrap for EdgeGuard's 5 wrapped packages."""

from __future__ import annotations

import sys
from pathlib import Path

WRAPPED_PACKAGES: tuple[str, ...] = (
    "sim2real-envelope",
    "sensor-fault-abort",
    "accel-roofline-calc",
    "edge-thermal-budget",
    "fleet-telemetry-pack",
)


def find_repo_root(start: Path | None = None) -> Path:
    """Resolve the repository root containing the ``packages/`` directory."""
    here = (start or Path(__file__)).resolve()
    for candidate in here.parents:
        if (candidate / "packages").is_dir():
            return candidate
    parents = here.parents
    if len(parents) > 4:
        return parents[4]
    return parents[-1]


def ensure_packages_on_path(repo_root: Path | None = None) -> Path:
    """Idempotently prepend ``packages/<slug>/src`` for every wrapped package."""
    root = find_repo_root() if repo_root is None else Path(repo_root).resolve()
    for slug in WRAPPED_PACKAGES:
        pkg_src = root / "packages" / slug / "src"
        if pkg_src.is_dir():
            src_str = str(pkg_src)
            if src_str not in sys.path:
                sys.path.insert(0, src_str)
    return root


REPO_ROOT: Path = ensure_packages_on_path()
