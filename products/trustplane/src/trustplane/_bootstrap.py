"""Deterministic stdlib-only bootstrap for resolving wrapped workspace packages."""

from __future__ import annotations

import sys
from pathlib import Path

WRAPPED_PACKAGES: tuple[str, ...] = (
    "prompt-inject-shield",
    "pii-redaction-gate",
    "model-card-auditor",
    "policy-as-tests",
    "incident-runbook-gen",
    "clinical-hitl-gate",
    "consent-lineage-kit",
    "safety-case-builder",
    "regulated-audit-pack",
    "triage-abstention-lab",
)


def repo_root() -> Path:
    """Return the monorepo root containing ``packages/`` and ``products/``."""
    return Path(__file__).resolve().parents[4]


def product_root() -> Path:
    """Return the ``products/trustplane`` directory."""
    return Path(__file__).resolve().parents[2]


def ensure_packages_on_path(slugs: tuple[str, ...] = WRAPPED_PACKAGES) -> list[str]:
    """Idempotently add each wrapped package's ``src`` directory to ``sys.path``."""
    root = repo_root()
    added: list[str] = []
    for slug in slugs:
        pkg_src = root / "packages" / slug / "src"
        if pkg_src.is_dir():
            pkg_str = str(pkg_src)
            if pkg_str not in sys.path:
                sys.path.insert(0, pkg_str)
                added.append(pkg_str)
    return added
