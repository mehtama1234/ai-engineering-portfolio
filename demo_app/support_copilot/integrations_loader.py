"""Loader for the four repository integration adapters.

Uses importlib.util.spec_from_file_location so hyphenated directories under
integrations/ can be loaded without modifying any integration source file.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[2]

_INTEGRATION_PATHS: dict[str, str] = {
    "support_copilot_agentbox_sidecar": "integrations/agentbox-mcp-sidecar/sidecar.py",
    "support_copilot_gatekeeper_action": "integrations/gatekeeper-action/entrypoint.py",
    "support_copilot_inferlens_proxy": "integrations/inferlens-proxy/proxy.py",
    "support_copilot_trustplane_middleware": "integrations/trustplane-middleware/middleware.py",
}


def _load_integration(module_name: str) -> ModuleType:
    if module_name in sys.modules:
        return sys.modules[module_name]
    rel_path = _INTEGRATION_PATHS[module_name]
    full_path = REPO_ROOT / rel_path
    if not full_path.exists():
        raise FileNotFoundError(f"Integration module not found: {full_path}")
    spec = importlib.util.spec_from_file_location(module_name, full_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {full_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


def load_agentbox_sidecar() -> ModuleType:
    return _load_integration("support_copilot_agentbox_sidecar")


def load_gatekeeper_action() -> ModuleType:
    return _load_integration("support_copilot_gatekeeper_action")


def load_inferlens_proxy() -> ModuleType:
    return _load_integration("support_copilot_inferlens_proxy")


def load_trustplane_middleware() -> ModuleType:
    return _load_integration("support_copilot_trustplane_middleware")
