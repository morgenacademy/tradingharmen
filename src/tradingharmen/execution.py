from __future__ import annotations

import logging
from dataclasses import dataclass

from ib_async import IB, LimitOrder, MarketOrder, StopOrder, Trade

from .config import Config
from .data import SymbolSpec
from .risk import AccountSnapshot, check_pretrade, position_size

log = logging.getLogger(__name__)


@dataclass
class BracketResult:
    parent: Trade
    take_profit: Trade
    stop_loss: Trade


async def fetch_account_snapshot(ib: IB, account: str) -> AccountSnapshot:
    summary = await ib.accountSummaryAsync(account)
    values = {row.tag: float(row.value) for row in summary if _is_float(row.value)}
    return AccountSnapshot(
        net_liquidation=values.get("NetLiquidation", 0.0),
        cash=values.get("TotalCashValue", 0.0),
        realized_pnl_today=values.get("RealizedPnL", 0.0),
        unrealized_pnl=values.get("UnrealizedPnL", 0.0),
    )


def _is_float(s: str) -> bool:
    try:
        float(s)
        return True
    except (TypeError, ValueError):
        return False


async def buy_with_bracket(
    ib: IB,
    spec: SymbolSpec,
    *,
    account_snapshot: AccountSnapshot,
    config: Config,
    last_price: float,
    stop_loss_pct: float = 0.05,
    take_profit_pct: float = 0.10,
) -> BracketResult:
    """Place a bracket order: market entry + stop-loss + take-profit.

    Risk gates run before any order is sent. Raises RiskRejection if blocked.
    """
    contract = spec.to_contract()
    await ib.qualifyContractsAsync(contract)

    qty = position_size(account_snapshot, last_price, config)
    if qty == 0:
        raise ValueError(
            f"position_size = 0 for {spec.symbol} at {last_price}; budget too small"
        )
    notional = qty * last_price
    check_pretrade(account_snapshot, notional, config)

    stop_price = round(last_price * (1 - stop_loss_pct), 2)
    take_price = round(last_price * (1 + take_profit_pct), 2)

    log.info(
        "Placing bracket on %s: qty=%d, entry≈%.2f, TP=%.2f, SL=%.2f, mode=%s",
        spec.symbol, qty, last_price, take_price, stop_price, config.mode,
    )

    parent = MarketOrder("BUY", qty, transmit=False)
    parent.orderId = ib.client.getReqId()

    take_profit = LimitOrder(
        "SELL", qty, take_price,
        parentId=parent.orderId, transmit=False,
    )
    stop_loss = StopOrder(
        "SELL", qty, stop_price,
        parentId=parent.orderId, transmit=True,
    )

    parent_trade = ib.placeOrder(contract, parent)
    tp_trade = ib.placeOrder(contract, take_profit)
    sl_trade = ib.placeOrder(contract, stop_loss)

    return BracketResult(parent=parent_trade, take_profit=tp_trade, stop_loss=sl_trade)
