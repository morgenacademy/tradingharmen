"""Daily evaluation runner.

Designed to be invoked once per day after US close (~22:00 NL time)
by cron, systemd timer or any other scheduler. Idempotent: running
it twice on the same day produces no extra orders for symbols that
were already triggered (existing positions are skipped).

Workflow per run:
  1. Connect to IBKR
  2. Check market regime (SPY > 200-day SMA → long allowed)
  3. Fetch account snapshot
  4. Fetch existing positions (so we don't double-up)
  5. For each (symbol, strategy) in the matrix:
        a. Fetch history
        b. Compute latest signal
        c. If BUY and not held and regime allows: size with ATR, place bracket
        d. If SELL and held: close position
  6. Log all decisions
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass

from ib_async import IB, MarketOrder

from .config import Config, load_config
from .connection import ibkr_connection
from .data import SymbolSpec, fetch_historical_bars
from .execution import buy_with_bracket, fetch_account_snapshot
from .indicators import atr
from .regime import regime_allows_long
from .risk import RiskRejection, require_live_confirmation, volatility_position_size
from .strategies import MeanReversion, SMACrossover, Signal
from .strategies.base import Strategy
from .watchlist import DEFAULT_WATCHLIST

log = logging.getLogger(__name__)

DEFAULT_STRATEGIES: list[Strategy] = [
    SMACrossover(fast=20, slow=50),
    MeanReversion(window=20, entry_z=-2.0, exit_z=0.0),
]


@dataclass
class Decision:
    symbol: str
    strategy: str
    signal: Signal
    action: str  # "PLACED", "SKIPPED_HELD", "SKIPPED_REGIME", "SKIPPED_RISK", "CLOSED", "NONE"
    reason: str = ""


async def held_symbols(ib: IB) -> set[str]:
    positions = ib.positions()
    return {p.contract.symbol for p in positions if p.position != 0}


async def evaluate_one(
    ib: IB,
    spec: SymbolSpec,
    strategy: Strategy,
    *,
    config: Config,
    long_allowed: bool,
    held: set[str],
    snapshot,
) -> Decision:
    bars = await fetch_historical_bars(ib, spec, duration="1 Y", bar_size="1 day")
    sig = strategy.latest_signal(bars["close"])

    if sig == Signal.BUY:
        if spec.symbol in held:
            return Decision(spec.symbol, strategy.name, sig, "SKIPPED_HELD",
                            "already long")
        if not long_allowed:
            return Decision(spec.symbol, strategy.name, sig, "SKIPPED_REGIME",
                            "regime filter blocks new longs")
        atr_value = float(atr(bars["high"], bars["low"], bars["close"]).iloc[-1])
        last_price = float(bars["close"].iloc[-1])
        qty = volatility_position_size(snapshot, last_price, atr_value, config)
        if qty == 0:
            return Decision(spec.symbol, strategy.name, sig, "SKIPPED_RISK",
                            f"size=0 (price={last_price:.2f}, atr={atr_value:.2f})")
        try:
            await buy_with_bracket(
                ib, spec,
                account_snapshot=snapshot,
                config=config,
                last_price=last_price,
            )
        except RiskRejection as exc:
            return Decision(spec.symbol, strategy.name, sig, "SKIPPED_RISK", str(exc))
        return Decision(spec.symbol, strategy.name, sig, "PLACED",
                        f"qty estimate via vol-size at {last_price:.2f}")

    if sig == Signal.SELL:
        if spec.symbol not in held:
            return Decision(spec.symbol, strategy.name, sig, "NONE", "not held")
        # Close the position with a market order at next open
        position = next(
            (p for p in ib.positions() if p.contract.symbol == spec.symbol),
            None,
        )
        if position is None or position.position == 0:
            return Decision(spec.symbol, strategy.name, sig, "NONE", "no live position")
        contract = spec.to_contract()
        await ib.qualifyContractsAsync(contract)
        order = MarketOrder("SELL", abs(position.position))
        ib.placeOrder(contract, order)
        return Decision(spec.symbol, strategy.name, sig, "CLOSED",
                        f"market sell {abs(position.position)} shares")

    return Decision(spec.symbol, strategy.name, sig, "NONE")


async def run_daily(
    watchlist: Sequence[SymbolSpec] = DEFAULT_WATCHLIST,
    strategies: Sequence[Strategy] = DEFAULT_STRATEGIES,
) -> list[Decision]:
    cfg = load_config()
    decisions: list[Decision] = []
    async with ibkr_connection(cfg) as ib:
        accounts = ib.managedAccounts()
        if not accounts:
            log.error("No managed accounts on connection")
            return decisions
        account = accounts[0]

        long_allowed = await regime_allows_long(ib)
        snapshot = await fetch_account_snapshot(ib, account)
        held = await held_symbols(ib)

        log.info(
            "Daily run: account=%s, mode=%s, NetLiq=%.2f, held=%s, long_allowed=%s",
            account, cfg.mode, snapshot.net_liquidation, sorted(held), long_allowed,
        )

        for spec in watchlist:
            for strat in strategies:
                try:
                    decision = await evaluate_one(
                        ib, spec, strat,
                        config=cfg,
                        long_allowed=long_allowed,
                        held=held,
                        snapshot=snapshot,
                    )
                except Exception as exc:
                    log.exception("Error evaluating %s/%s", spec.symbol, strat.name)
                    decision = Decision(
                        spec.symbol, strat.name, Signal.HOLD, "ERROR", str(exc)
                    )
                decisions.append(decision)
                log.info(
                    "%-6s %-18s %-4s → %-15s %s",
                    spec.symbol, strat.name, decision.signal.value,
                    decision.action, decision.reason,
                )
    return decisions


def main(i_mean_it: bool = False) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    cfg = load_config()
    require_live_confirmation(cfg, i_mean_it)
    decisions = asyncio.run(run_daily())
    placed = sum(1 for d in decisions if d.action in {"PLACED", "CLOSED"})
    log.info("Daily run complete: %d actions placed across %d evaluations",
             placed, len(decisions))


if __name__ == "__main__":
    import sys
    main(i_mean_it="--i-mean-it" in sys.argv)
