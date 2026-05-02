from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tradingharmen.indicators import atr, sma, true_range, zscore


def _ohlc(n: int = 30) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    close = pd.Series(100 + rng.standard_normal(n).cumsum(), name="close")
    high = close + rng.uniform(0.1, 1.0, size=n)
    low = close - rng.uniform(0.1, 1.0, size=n)
    return pd.DataFrame({"high": high, "low": low, "close": close})


class TestTrueRange:
    def test_first_value_is_high_low(self):
        # No previous close → only high-low contributes
        df = _ohlc(5)
        tr = true_range(df["high"], df["low"], df["close"])
        assert abs(tr.iloc[0] - (df["high"].iloc[0] - df["low"].iloc[0])) < 1e-9

    def test_always_non_negative(self):
        df = _ohlc(50)
        tr = true_range(df["high"], df["low"], df["close"])
        assert (tr.dropna() >= 0).all()


class TestATR:
    def test_basic_atr_positive(self):
        df = _ohlc(100)
        a = atr(df["high"], df["low"], df["close"], window=14)
        assert a.iloc[-1] > 0
        assert not a.iloc[-1] != a.iloc[-1]  # not NaN

    def test_higher_volatility_yields_higher_atr(self):
        idx = pd.date_range("2025-01-01", periods=50, freq="D")
        flat_close = pd.Series([100.0] * 50, index=idx)
        flat_high = flat_close + 0.5
        flat_low = flat_close - 0.5

        rng = np.random.default_rng(0)
        vol_close = pd.Series(100 + rng.standard_normal(50) * 5, index=idx)
        vol_high = vol_close + 3
        vol_low = vol_close - 3

        flat_atr = atr(flat_high, flat_low, flat_close).iloc[-1]
        vol_atr = atr(vol_high, vol_low, vol_close).iloc[-1]
        assert vol_atr > flat_atr * 2


class TestZScore:
    def test_constant_series_zscore_is_nan_or_zero(self):
        s = pd.Series([100.0] * 30)
        z = zscore(s, window=20).dropna()
        # std=0 produces NaN/inf; we just want no crash and bounded output
        finite = z[np.isfinite(z)]
        if len(finite) > 0:
            assert (finite.abs() < 1e-6).all()

    def test_extreme_outlier_has_high_z(self):
        s = pd.Series([100.0] * 19 + [200.0])
        z = zscore(s, window=20)
        assert z.iloc[-1] > 3


class TestSMA:
    def test_known_values(self):
        s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        result = sma(s, window=3).tolist()
        assert pd.isna(result[0]) and pd.isna(result[1])
        assert result[2] == pytest.approx(2.0)
        assert result[3] == pytest.approx(3.0)
        assert result[4] == pytest.approx(4.0)
