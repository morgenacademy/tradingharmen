from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tradingharmen.strategies import Signal, SMACrossover


def _series(values) -> pd.Series:
    idx = pd.date_range("2025-01-01", periods=len(values), freq="D")
    return pd.Series(values, index=idx, dtype=float)


class TestSMACrossoverConstruction:
    def test_invalid_fast_slow(self):
        with pytest.raises(ValueError, match="fast.*<.*slow"):
            SMACrossover(fast=50, slow=20)

    def test_fast_too_small(self):
        with pytest.raises(ValueError, match="fast must be >= 2"):
            SMACrossover(fast=1, slow=20)


class TestSMACrossoverSignals:
    def test_too_short_returns_all_hold(self):
        strat = SMACrossover(fast=5, slow=10)
        s = strat.signals(_series([100.0] * 5))
        assert (s == Signal.HOLD).all()

    def test_uptrend_produces_buy(self):
        # Steadily rising series → fast crosses above slow once
        strat = SMACrossover(fast=3, slow=5)
        # Start flat, then rise — guarantees a single upward crossover
        prices = [100.0] * 5 + list(np.linspace(101, 130, 20))
        s = strat.signals(_series(prices))
        assert (s == Signal.BUY).any()
        assert not (s == Signal.SELL).any()

    def test_downtrend_produces_sell(self):
        strat = SMACrossover(fast=3, slow=5)
        prices = [100.0] * 5 + list(np.linspace(99, 70, 20))
        s = strat.signals(_series(prices))
        assert (s == Signal.SELL).any()
        assert not (s == Signal.BUY).any()

    def test_inverted_v_produces_buy_then_sell(self):
        strat = SMACrossover(fast=3, slow=8)
        # Flat → up → down ensures both crossovers happen.
        # Without the flat prefix the fast MA starts above the slow MA
        # and there's no upward crossover to detect.
        flat = [100.0] * 10
        up = list(np.linspace(101, 130, 20))
        down = list(np.linspace(129, 70, 20))
        s = strat.signals(_series(flat + up + down))
        assert (s == Signal.BUY).any()
        assert (s == Signal.SELL).any()
        first_buy = s[s == Signal.BUY].index[0]
        first_sell = s[s == Signal.SELL].index[0]
        assert first_buy < first_sell

    def test_latest_signal_returns_scalar(self):
        strat = SMACrossover(fast=3, slow=5)
        prices = [100.0] * 5 + list(np.linspace(101, 130, 20))
        sig = strat.latest_signal(_series(prices))
        assert isinstance(sig, Signal)
