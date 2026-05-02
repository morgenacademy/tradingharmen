from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import pandas as pd


class Signal(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass(frozen=True)
class SMACrossover:
    """Simple SMA crossover baseline strategy.

    BUY when the fast SMA crosses above the slow SMA.
    SELL when it crosses below. Otherwise HOLD.
    """

    fast: int = 20
    slow: int = 50

    def __post_init__(self) -> None:
        if self.fast >= self.slow:
            raise ValueError(f"fast ({self.fast}) must be < slow ({self.slow})")
        if self.fast < 2:
            raise ValueError(f"fast must be >= 2, got {self.fast}")

    def signals(self, close: pd.Series) -> pd.Series:
        """Return a Series of Signal values aligned to `close`'s index."""
        if len(close) < self.slow + 1:
            return pd.Series([Signal.HOLD] * len(close), index=close.index)
        fast_ma = close.rolling(self.fast).mean()
        slow_ma = close.rolling(self.slow).mean()
        diff = fast_ma - slow_ma
        prev = diff.shift(1)
        out = pd.Series(Signal.HOLD, index=close.index)
        out[(prev <= 0) & (diff > 0)] = Signal.BUY
        out[(prev >= 0) & (diff < 0)] = Signal.SELL
        return out

    def latest_signal(self, close: pd.Series) -> Signal:
        return self.signals(close).iloc[-1]
