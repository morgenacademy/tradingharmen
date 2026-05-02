from __future__ import annotations

import asyncio
import logging
import sys

import click

from .config import load_config
from .connection import ibkr_connection
from .data import SymbolSpec, fetch_historical_bars
from .execution import buy_with_bracket, fetch_account_snapshot
from .risk import RiskRejection, require_live_confirmation
from .strategies import Signal, SMACrossover

log = logging.getLogger(__name__)


async def run_once(symbol: str, exchange: str, currency: str, fast: int, slow: int) -> int:
    cfg = load_config()
    strategy = SMACrossover(fast=fast, slow=slow)
    spec = SymbolSpec(symbol, exchange, currency)

    async with ibkr_connection(cfg) as ib:
        accounts = ib.managedAccounts()
        if not accounts:
            log.error("No managed accounts on this connection")
            return 2
        account = accounts[0]

        bars = await fetch_historical_bars(ib, spec, duration="6 M", bar_size="1 day")
        signal = strategy.latest_signal(bars["close"])
        last_price = float(bars["close"].iloc[-1])
        log.info(
            "%s: latest_signal=%s, last_close=%.2f (mode=%s)",
            spec.symbol, signal.value, last_price, cfg.mode,
        )

        if signal != Signal.BUY:
            log.info("No entry signal; nothing to do.")
            return 0

        snapshot = await fetch_account_snapshot(ib, account)
        try:
            result = await buy_with_bracket(
                ib, spec,
                account_snapshot=snapshot,
                config=cfg,
                last_price=last_price,
            )
        except RiskRejection as exc:
            log.warning("Trade rejected by risk gate: %s", exc)
            return 1

        log.info("Bracket placed. parent=%s tp=%s sl=%s",
                 result.parent.order.orderId,
                 result.take_profit.order.orderId,
                 result.stop_loss.order.orderId)
        await asyncio.sleep(2)  # let initial fills propagate to logs
        return 0


@click.command()
@click.option("--symbol", default="AAPL", help="Ticker symbol to trade")
@click.option("--exchange", default="SMART", help="IBKR exchange (SMART, AEB, NASDAQ)")
@click.option("--currency", default="USD", help="Instrument currency (USD, EUR)")
@click.option("--fast", default=20, type=int, help="Fast SMA window")
@click.option("--slow", default=50, type=int, help="Slow SMA window")
@click.option(
    "--i-mean-it",
    is_flag=True,
    default=False,
    help="Required when LIVE=true. Without it, live trading is refused.",
)
def main(symbol: str, exchange: str, currency: str, fast: int, slow: int, i_mean_it: bool) -> None:
    """Run one strategy evaluation cycle and place a bracket order if BUY signal."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    cfg = load_config()
    require_live_confirmation(cfg, i_mean_it)
    rc = asyncio.run(run_once(symbol, exchange, currency, fast, slow))
    sys.exit(rc)


if __name__ == "__main__":
    main()
