from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd
from ib_async import IB, Stock, util

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class SymbolSpec:
    """Specifies an instrument as IBKR identifies it.

    Examples:
        SymbolSpec("ASML", "AEB", "EUR")          # ASML on Euronext Amsterdam
        SymbolSpec("AAPL", "SMART", "USD")        # Apple, smart-routed US
        SymbolSpec("HEIA", "AEB", "EUR")          # Heineken on AEB
    """

    symbol: str
    exchange: str = "SMART"
    currency: str = "USD"

    def to_contract(self) -> Stock:
        return Stock(self.symbol, self.exchange, self.currency)


async def fetch_historical_bars(
    ib: IB,
    spec: SymbolSpec,
    duration: str = "2 Y",
    bar_size: str = "1 day",
    what_to_show: str = "TRADES",
    use_rth: bool = True,
) -> pd.DataFrame:
    """Fetch historical OHLCV bars for one symbol.

    `duration` follows IBKR format: "30 D", "6 M", "2 Y", "10 Y".
    Returns a DataFrame indexed by date with columns open/high/low/close/volume.
    """
    contract = spec.to_contract()
    await ib.qualifyContractsAsync(contract)
    bars = await ib.reqHistoricalDataAsync(
        contract,
        endDateTime="",
        durationStr=duration,
        barSizeSetting=bar_size,
        whatToShow=what_to_show,
        useRTH=use_rth,
        formatDate=1,
    )
    if not bars:
        raise ValueError(f"No data returned for {spec}")
    df = util.df(bars)
    df = df.set_index("date")
    return df[["open", "high", "low", "close", "volume"]]
