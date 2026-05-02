from __future__ import annotations

import pandas as pd

from tradingharmen.regime import is_uptrend


def _series(values) -> pd.Series:
    idx = pd.date_range("2025-01-01", periods=len(values), freq="D")
    return pd.Series(values, index=idx, dtype=float)


class TestIsUptrend:
    def test_too_short_is_false(self):
        assert is_uptrend(_series([100.0] * 50), window=200) is False

    def test_rising_above_sma(self):
        # Prices rising → last close above 200-day SMA
        prices = list(range(1, 251))
        assert is_uptrend(_series(prices), window=200) is True

    def test_falling_below_sma(self):
        prices = list(range(250, 0, -1))
        assert is_uptrend(_series(prices), window=200) is False

    def test_flat_at_sma_is_false(self):
        prices = [100.0] * 250
        assert is_uptrend(_series(prices), window=200) is False
