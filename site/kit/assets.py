"""Tidy a course site's assets folder when it moves onto the kit.

    from kit.assets import remove_old_assets      # or: import assets; assets.remove_old_assets(...)
    remove_old_assets(SITE / "assets", keep=lambda name: name.startswith("qr-") or name == "icon.svg")

Removes the old house files (stylesheets, scripts) at the top of the folder. Folders are kept: they hold
drawings other scripts make (for example iso-25d/), and unlinking one raised IsADirectoryError.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, List


def remove_old_assets(folder: Path, keep: Callable[[str], bool] = lambda name: False) -> List[str]:
    """Delete the files directly in `folder` whose name `keep` rejects; leave every subfolder alone.
    Creates the folder if it is missing. Returns the names removed, sorted."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    gone = []
    for old in sorted(folder.iterdir()):
        if old.is_dir() or keep(old.name):
            continue
        old.unlink()
        gone.append(old.name)
    return gone
