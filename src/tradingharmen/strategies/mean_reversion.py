"""Z-score based mean reversion on liquid stocks/ETFs.

Buys when price drops well below its rolling mean (oversold), sells
when it reverts back to the mean. Designed for end-of-day evaluation
on liquid US large-caps and ETFs — not for illiquid microcaps.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ..indicators import zscore
from .base import Signal


@dataclass(frozen=True)
class MeanReversion:
    window: int = 20
    entry_z: float = -2.0   # buy when z-score <= entry_z (oversold)
    exit_z: float = 0.0     # sell when z-score >= exit_z (reverted to mean)
    name: str = "mean_reversion"

    def __post_init__(self) -> None:
        if self.window < 5:
            raise ValueError(f"window must be >= 5, got {self.window}")
        if self.entry_z >= self.exit_z:
            raise ValueError(
                f"entry_z ({self.entry_z}) must be < exit_z ({self.exit_z})"
            )

    def signals(self, close: pd.Series) -> pd.Series:
        if len(close) < self.window + 1:
            return pd.Series([Signal.HOLD] * len(close), index=close.index)
        z = zscore(close, self.window)
        out = pd.Series(Signal.HOLD, index=close.index)
        out[z <= self.entry_z] = Signal.BUY
        out[z >= self.exit_z] = Signal.SELL
        # Suppress consecutive duplicate signals (only fire on transition)
        same_as_prev = out == out.shift(1)
        out[same_as_prev] = Signal.HOLD
        return out

    def latest_signal(self, close: pd.Series) -> Signal:
        return self.signals(close).iloc[-1]
