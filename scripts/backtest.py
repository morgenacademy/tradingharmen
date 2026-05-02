"""Simple backtest using IBKR historical data + SMA crossover.

Run example:
    python scripts/backtest.py --symbol AAPL --exchange SMART --currency USD --years 3
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import click
import pandas as pd

from tradingharmen.connection import ibkr_connection
from tradingharmen.data import SymbolSpec, fetch_historical_bars
from tradingharmen.strategies import Signal, SMACrossover


def backtest_signals(close: pd.Series, signals: pd.Series) -> pd.DataFrame:
    """Long-only backtest: fully invested when in a position, flat otherwise."""
    position = pd.Series(0, index=close.index)
    in_pos = 0
    for i, sig in enumerate(signals):
        if sig == Signal.BUY:
            in_pos = 1
        elif sig == Signal.SELL:
            in_pos = 0
        position.iloc[i] = in_pos

    daily_ret = close.pct_change().fillna(0.0)
    strat_ret = position.shift(1).fillna(0) * daily_ret
    equity = (1 + strat_ret).cumprod()
    return pd.DataFrame({
        "close": close,
        "position": position,
        "daily_ret": daily_ret,
        "strat_ret": strat_ret,
        "equity": equity,
    })


def metrics(df: pd.DataFrame) -> dict[str, float]:
    rets = df["strat_ret"]
    ann_factor = 252.0
    sharpe = (rets.mean() / rets.std() * (ann_factor ** 0.5)) if rets.std() > 0 else 0.0
    cagr = df["equity"].iloc[-1] ** (ann_factor / max(len(df), 1)) - 1
    running_max = df["equity"].cummax()
    drawdown = df["equity"] / running_max - 1
    return {
        "final_equity": float(df["equity"].iloc[-1]),
        "cagr": float(cagr),
        "sharpe": float(sharpe),
        "max_drawdown": float(drawdown.min()),
    }


async def run(symbol: str, exchange: str, currency: str, years: int, fast: int, slow: int) -> None:
    spec = SymbolSpec(symbol, exchange, currency)
    duration = f"{years} Y"
    async with ibkr_connection() as ib:
        bars = await fetch_historical_bars(ib, spec, duration=duration, bar_size="1 day")
    strat = SMACrossover(fast=fast, slow=slow)
    sigs = strat.signals(bars["close"])
    bt = backtest_signals(bars["close"], sigs)
    m = metrics(bt)

    print(f"\n=== Backtest {symbol} ({duration}, SMA {fast}/{slow}) ===")
    for k, v in m.items():
        print(f"  {k:>15}: {v:.4f}")

    out_dir = Path("data")
    out_dir.mkdir(exist_ok=True)
    bt.to_csv(out_dir / f"backtest_{symbol}_{fast}_{slow}.csv")

    try:
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(10, 5))
        bt["equity"].plot(ax=ax, label="strategy")
        (bars["close"] / bars["close"].iloc[0]).plot(ax=ax, label="buy & hold", alpha=0.6)
        ax.set_title(f"{symbol} — SMA {fast}/{slow}")
        ax.legend()
        ax.grid(True, alpha=0.3)
        fig.tight_layout()
        out_path = out_dir / f"backtest_{symbol}_{fast}_{slow}.png"
        fig.savefig(out_path, dpi=120)
        print(f"\nEquity curve saved to {out_path}")
    except Exception as exc:
        logging.warning("Could not render plot: %s", exc)


@click.command()
@click.option("--symbol", default="AAPL")
@click.option("--exchange", default="SMART")
@click.option("--currency", default="USD")
@click.option("--years", default=3, type=int)
@click.option("--fast", default=20, type=int)
@click.option("--slow", default=50, type=int)
def main(symbol: str, exchange: str, currency: str, years: int, fast: int, slow: int) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(run(symbol, exchange, currency, years, fast, slow))


if __name__ == "__main__":
    main()
