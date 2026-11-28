#!/usr/bin/env python3
"""Run a single parameterized AI jobs ATS refresh/ingestion cycle."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from ai_jobs.cycle_runner import main

if __name__ == "__main__":
    raise SystemExit(main())
