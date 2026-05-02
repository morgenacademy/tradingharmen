"""Watchlist of instruments evaluated by the daily runner.

Keep this small (10-20 names) for a starter portfolio. Liquid, low-spread
US large-caps and a few EU names are a sensible default for a small account.
"""
from __future__ import annotations

from .data import SymbolSpec

# US large-caps (eligible for fractional shares at IBKR)
US_WATCHLIST: list[SymbolSpec] = [
    SymbolSpec("AAPL", "SMART", "USD"),
    SymbolSpec("MSFT", "SMART", "USD"),
    SymbolSpec("GOOGL", "SMART", "USD"),
    SymbolSpec("AMZN", "SMART", "USD"),
    SymbolSpec("NVDA", "SMART", "USD"),
    SymbolSpec("META", "SMART", "USD"),
    SymbolSpec("SPY", "SMART", "USD"),  # S&P 500 ETF
    SymbolSpec("QQQ", "SMART", "USD"),  # Nasdaq-100 ETF
]

# AEX names (no fractional shares — only useful with larger capital)
EU_WATCHLIST: list[SymbolSpec] = [
    SymbolSpec("ASML", "AEB", "EUR"),
    SymbolSpec("HEIA", "AEB", "EUR"),
    SymbolSpec("INGA", "AEB", "EUR"),
    SymbolSpec("UNA", "AEB", "EUR"),
]

DEFAULT_WATCHLIST: list[SymbolSpec] = US_WATCHLIST
