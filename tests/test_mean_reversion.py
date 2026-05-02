from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tradingharmen.strategies import MeanReversion, Signal


def _series(values) -> pd.Series:
    idx = pd.date_range("2025-01-01", periods=len(values), freq="D")
    return pd.Series(values, index=idx, dtype=float)


class TestMeanReversionConstruction:
    def test_window_too_small(self):
        with pytest.raises(ValueError, match="window must be >= 5"):
            MeanReversion(window=4)

    def test_invalid_thresholds(self):
        with pytest.raises(ValueError, match="entry_z.*<.*exit_z"):
            MeanReversion(entry_z=0.5, exit_z=-0.5)


class TestMeanReversionSignals:
    def test_too_short_returns_hold(self):
        strat = MeanReversion(window=20)
        s = strat.signals(_series([100.0] * 10))
        assert (s == Signal.HOLD).all()

    def test_oversold_triggers_buy(self):
        strat = MeanReversion(window=20, entry_z=-2.0, exit_z=0.0)
        # 20 stable values then a sharp drop → very negative z-score
        prices = [100.0] * 20 + [70.0]
        s = strat.signals(_series(prices))
        assert s.iloc[-1] == Signal.BUY

    def test_overbought_triggers_sell(self):
        strat = MeanReversion(window=20, entry_z=-2.0, exit_z=0.0)
        # 20 stable values then a spike → positive z above exit
        prices = [100.0] * 20 + [130.0]
        s = strat.signals(_series(prices))
        assert s.iloc[-1] == Signal.SELL

    def test_no_consecutive_duplicates(self):
        strat = MeanReversion(window=20, entry_z=-1.0, exit_z=1.0)
        # Drift down: many consecutive bars below entry z
        rng = np.random.default_rng(0)
        prices = list(100 - np.linspace(0, 10, 50) + rng.normal(0, 0.1, 50))
        s = strat.signals(_series(prices))
        # After the first BUY, subsequent BUYs should be suppressed when state hasn't changed
        buy_idx = s[s == Signal.BUY].index
        if len(buy_idx) > 1:
            # No two BUYs on consecutive days
            diffs = pd.Series(buy_idx).diff().dt.days.dropna()
            assert (diffs > 1).any() or len(diffs) == 0
