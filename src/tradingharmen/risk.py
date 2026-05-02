from __future__ import annotations

import logging
from dataclasses import dataclass

from .config import Config

log = logging.getLogger(__name__)


class RiskRejection(Exception):
    """Raised when a proposed trade violates a risk gate."""


@dataclass(frozen=True)
class AccountSnapshot:
    net_liquidation: float
    cash: float
    realized_pnl_today: float
    unrealized_pnl: float

    @property
    def total_pnl_today(self) -> float:
        return self.realized_pnl_today + self.unrealized_pnl


def position_size(
    account: AccountSnapshot,
    price: float,
    config: Config,
) -> int:
    """Calculate the number of shares to buy given risk constraints.

    Returns 0 if the budget is too small to buy a single share.
    """
    if price <= 0:
        raise ValueError(f"price must be positive, got {price}")
    budget = account.net_liquidation * config.max_position_pct
    shares = int(budget // price)
    return max(shares, 0)


def check_pretrade(
    account: AccountSnapshot,
    proposed_notional: float,
    config: Config,
) -> None:
    """Run all pre-trade risk gates. Raises RiskRejection on violation."""
    if config.kill_switch:
        raise RiskRejection("KILL_SWITCH is active; refusing to trade")

    if proposed_notional <= 0:
        raise RiskRejection(f"non-positive notional: {proposed_notional}")

    max_notional = account.net_liquidation * config.max_position_pct
    if proposed_notional > max_notional * 1.001:  # 0.1% tolerance for rounding
        raise RiskRejection(
            f"notional {proposed_notional:.2f} exceeds max position "
            f"{max_notional:.2f} ({config.max_position_pct:.0%} of NetLiq)"
        )

    daily_loss_limit = -account.net_liquidation * config.max_daily_loss_pct
    if account.total_pnl_today < daily_loss_limit:
        raise RiskRejection(
            f"daily loss {account.total_pnl_today:.2f} breaches limit {daily_loss_limit:.2f}"
        )

    if proposed_notional > account.cash:
        raise RiskRejection(
            f"insufficient cash: need {proposed_notional:.2f}, have {account.cash:.2f}"
        )


def require_live_confirmation(config: Config, confirm_flag: bool) -> None:
    """Guard for live trading. Refuses to start if LIVE=true without explicit --i-mean-it flag."""
    if config.live and not confirm_flag:
        raise RuntimeError(
            "LIVE=true is set but --i-mean-it was not passed. "
            "Refusing to start to prevent accidental live trading."
        )
