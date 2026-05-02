#!/usr/bin/env python
"""Cron/systemd entry point for the daily evaluation.

Usage (cron, runs at 22:00 NL time):
    0 22 * * 1-5 cd /path/to/tradingharmen && .venv/bin/python scripts/daily_run.py >> logs/daily.log 2>&1

Add `--i-mean-it` argument when LIVE=true.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Allow running directly without `pip install -e .`
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tradingharmen.daily import main  # noqa: E402


if __name__ == "__main__":
    main(i_mean_it="--i-mean-it" in sys.argv)
