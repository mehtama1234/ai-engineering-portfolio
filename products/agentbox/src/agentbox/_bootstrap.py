"""Idempotent stdlib sys.path bootstrap for AgentBox wrapped packages."""

from __future__ import annotations

import sys
from pathlib import Path

WRAPPED_PACKAGES: tuple[str, ...] = (
    "agent-policy-box",
    "tool-contract-lint",
    "idempotent-runner",
    "mcp-perm-proxy",
    "trajectory-scorer",
)

PRODUCT_ROOT: Path = Path(__file__).resolve().parents[2]
REPO_ROOT: Path = PRODUCT_ROOT.parent.parent


def bootstrap_packages() -> tuple[str, ...]:
    """Ensure all wrapped package src directories are present on sys.path."""
    added: list[str] = []
    for slug in WRAPPED_PACKAGES:
        pkg_src = REPO_ROOT / "packages" / slug / "src"
        if pkg_src.is_dir():
            path_str = str(pkg_src)
            if path_str not in sys.path:
                sys.path.insert(0, path_str)
                added.append(path_str)
    return tuple(added)
