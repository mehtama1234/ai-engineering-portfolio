"""Deterministic stdlib-only sys.path bootstrap for InferLens wrapped packages."""

from __future__ import annotations

import sys
from pathlib import Path

WRAPPED_PACKAGES: tuple[str, ...] = (
    "kv-cache-planner",
    "batch-slo-sim",
    "quant-tradeoff-lab",
    "routing-fallback-sim",
    "serving-cost-model",
)


def find_repo_root() -> Path:
    """Locate the repository root containing `packages/<slug>/src`."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "packages" / "kv-cache-planner" / "src").is_dir():
            return parent
    return here.parents[4]


def ensure_package_paths() -> Path:
    """Idempotently add InferLens and all 5 wrapped package src dirs to sys.path."""
    repo_root = find_repo_root()
    product_src = Path(__file__).resolve().parents[1]
    candidates = [product_src] + [
        repo_root / "packages" / slug / "src" for slug in WRAPPED_PACKAGES
    ]
    for path in candidates:
        path_str = str(path)
        if path.is_dir() and path_str not in sys.path:
            sys.path.insert(0, path_str)
    return repo_root
