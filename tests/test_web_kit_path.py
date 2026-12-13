"""The studio's design-kit location must be repo-relative (or set by SIGNAL_DESK_UI_PATH), never a machine path."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_tsconfig_kit_paths_are_repo_relative():
    paths = json.loads((ROOT / "web/tsconfig.json").read_text())["compilerOptions"]["paths"]
    kit = {k: v for k, v in paths.items() if "signal-desk-ui" in k}
    assert kit, "expected design-kit path mappings"
    for targets in kit.values():
        for t in targets:
            assert t.startswith("./vendor/signal-desk-ui/"), t


def test_vite_fallback_is_repo_relative():
    src = (ROOT / "web/vite.config.ts").read_text()
    assert "resolve(__dirname, 'vendor/signal-desk-ui')" in src
    assert not re.search(r"['\"]/(home|Users|tmp)/", src)


def test_vendor_checkout_is_gitignored():
    assert "/web/vendor/" in (ROOT / ".gitignore").read_text().splitlines()
