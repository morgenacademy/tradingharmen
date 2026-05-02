"""Strategy protocol and shared types."""
from __future__ import annotations

from enum import Enum
from typing import Protocol

import pandas as pd


class Signal(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class Strategy(Protocol):
    """All strategies expose a `latest_signal(close)` and `signals(close)`.

    Strategies that need OHLC instead of just close can extend this with
    a `latest_signal_ohlc(df)` method; runners check for it via hasattr.
    """

    name: str

    def signals(self, close: pd.Series) -> pd.Series: ...

    def latest_signal(self, close: pd.Series) -> Signal: ...
