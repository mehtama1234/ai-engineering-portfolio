"""Idempotent stdlib-only sys.path bootstrap for PilotPulse wrapped packages."""

from __future__ import annotations

from pathlib import Path
import sys

WRAPPED_PACKAGES: tuple[str, ...] = (
    "workflow-roi-calc",
    "adoption-rework-sim",
    "ai-prd-scorer",
    "rollout-gatekeeper",
    "tco-build-vs-buy",
)


def find_repo_root() -> Path:
    """Resolve the monorepo root containing ``packages/``."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "packages").is_dir():
            return parent
    return here.parents[4]


REPO_ROOT: Path = find_repo_root()
PRODUCT_ROOT: Path = Path(__file__).resolve().parents[2]


def ensure_packages_on_path() -> list[str]:
    """Ensure all 5 wrapped package ``src/`` directories are on ``sys.path``."""
    added: list[str] = []
    for slug in WRAPPED_PACKAGES:
        pkg_src = REPO_ROOT / "packages" / slug / "src"
        if not pkg_src.is_dir():
            raise FileNotFoundError(
                f"Expected wrapped package source directory at {pkg_src}"
            )
        src_str = str(pkg_src)
        if src_str not in sys.path:
            sys.path.insert(0, src_str)
            added.append(src_str)
    return added
