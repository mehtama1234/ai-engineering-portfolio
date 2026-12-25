#!/usr/bin/env python3
"""Fail if a compiled studio is published in site/.

The studio (web/) is built with a private design kit. Its compiled bundle carries that kit and must not
be published in this public repository, so the build writes it to web/dist (gitignored) instead.
This check fails if site/studio exists on disk or is tracked by git, or if any published page links to it.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
LINK = re.compile(r"""(?:href|src)=["'](?:\./)?studio/""")


def problems() -> list[str]:
    out: list[str] = []
    if (SITE / "studio").exists():
        out.append("site/studio exists")
    try:
        tracked = subprocess.run(["git", "ls-files", "site/studio"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        tracked = ""
    if tracked.strip():
        out.append(f"site/studio is tracked by git ({len(tracked.splitlines())} files)")
    for page in sorted(SITE.rglob("*.html")):
        if LINK.search(page.read_text(encoding="utf-8", errors="replace")):
            out.append(f"{page.relative_to(ROOT)} links to studio/")
    return out


def main() -> int:
    found = problems()
    for p in found:
        print(f"FAIL: {p}")
    if found:
        return 1
    print("PASS: no compiled studio in site/, and no page links to one")
    return 0


if __name__ == "__main__":
    sys.exit(main())
