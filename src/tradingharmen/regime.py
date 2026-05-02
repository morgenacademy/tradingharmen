"""Market-regime filter.

Long entries are only allowed when the broad index is above its
200-day moving average. This single rule has historically reduced
drawdowns dramatically across decades of US equity data, with minor
return cost. See e.g. Faber (2007) "A Quantitative Approach to
Tactical Asset Allocation".
"""
from __future__ import annotations

import logging

import pandas as pd
from ib_async import IB

from .data import SymbolSpec, fetch_historical_bars

log = logging.getLogger(__name__)


# Reference indices per region. SPY is the default for US-driven decisions;
# for AEX-focused trading, swap to EWN or use AEX index directly.
DEFAULT_REGIME_SYMBOL = SymbolSpec("SPY", "SMART", "USD")


def is_uptrend(close: pd.Series, window: int = 200) -> bool:
    """True when the most recent close is above its `window`-day SMA."""
    if len(close) < window:
        return False
    sma = close.rolling(window).mean()
    return bool(close.iloc[-1] > sma.iloc[-1])


async def regime_allows_long(
    ib: IB,
    *,
    reference: SymbolSpec = DEFAULT_REGIME_SYMBOL,
    window: int = 200,
) -> bool:
    """Fetch the reference index and return True if it's in an uptrend."""
    bars = await fetch_historical_bars(
        ib, reference, duration="1 Y", bar_size="1 day"
    )
    up = is_uptrend(bars["close"], window=window)
    log.info(
        "Regime filter: %s close=%.2f, %d-day SMA=%.2f → long_allowed=%s",
        reference.symbol,
        bars["close"].iloc[-1],
        window,
        bars["close"].rolling(window).mean().iloc[-1],
        up,
    )
    return up
