from __future__ import annotations

import pytest

from tradingharmen.config import Config
from tradingharmen.risk import (
    AccountSnapshot,
    RiskRejection,
    check_pretrade,
    position_size,
    require_live_confirmation,
    volatility_position_size,
)


def make_config(**overrides) -> Config:
    base = dict(
        ibkr_host="127.0.0.1",
        ibkr_port=4002,
        ibkr_client_id=1,
        live=False,
        max_position_pct=0.05,
        max_daily_loss_pct=0.02,
        kill_switch=False,
    )
    base.update(overrides)
    return Config(**base)


def make_account(**overrides) -> AccountSnapshot:
    base = dict(
        net_liquidation=10_000.0,
        cash=10_000.0,
        realized_pnl_today=0.0,
        unrealized_pnl=0.0,
    )
    base.update(overrides)
    return AccountSnapshot(**base)


class TestPositionSize:
    def test_basic_sizing(self):
        cfg = make_config(max_position_pct=0.10)
        acct = make_account(net_liquidation=10_000)
        # Budget = 1000, price = 100 -> 10 shares
        assert position_size(acct, price=100.0, config=cfg) == 10

    def test_floor_when_indivisible(self):
        cfg = make_config(max_position_pct=0.10)
        acct = make_account(net_liquidation=10_000)
        # Budget = 1000, price = 333.33 -> 3 shares (1000//333.33 = 3)
        assert position_size(acct, price=333.33, config=cfg) == 3

    def test_zero_when_too_expensive(self):
        cfg = make_config(max_position_pct=0.05)
        acct = make_account(net_liquidation=1_000)  # budget = 50
        assert position_size(acct, price=200.0, config=cfg) == 0

    def test_negative_price_rejected(self):
        cfg = make_config()
        acct = make_account()
        with pytest.raises(ValueError):
            position_size(acct, price=-1.0, config=cfg)


class TestPretradeChecks:
    def test_happy_path(self):
        cfg = make_config()
        acct = make_account()
        # Within 5% of 10k = 500
        check_pretrade(acct, proposed_notional=400.0, config=cfg)  # no raise

    def test_kill_switch_blocks(self):
        cfg = make_config(kill_switch=True)
        acct = make_account()
        with pytest.raises(RiskRejection, match="KILL_SWITCH"):
            check_pretrade(acct, proposed_notional=100.0, config=cfg)

    def test_oversize_rejected(self):
        cfg = make_config(max_position_pct=0.05)
        acct = make_account(net_liquidation=10_000)  # max = 500
        with pytest.raises(RiskRejection, match="exceeds max position"):
            check_pretrade(acct, proposed_notional=600.0, config=cfg)

    def test_daily_loss_breach(self):
        cfg = make_config(max_daily_loss_pct=0.02)  # max loss = -200
        acct = make_account(net_liquidation=10_000, realized_pnl_today=-250.0)
        with pytest.raises(RiskRejection, match="daily loss"):
            check_pretrade(acct, proposed_notional=100.0, config=cfg)

    def test_insufficient_cash(self):
        cfg = make_config(max_position_pct=0.50)  # max = 5000
        acct = make_account(net_liquidation=10_000, cash=100.0)
        with pytest.raises(RiskRejection, match="insufficient cash"):
            check_pretrade(acct, proposed_notional=400.0, config=cfg)

    def test_zero_notional_rejected(self):
        cfg = make_config()
        acct = make_account()
        with pytest.raises(RiskRejection, match="non-positive"):
            check_pretrade(acct, proposed_notional=0.0, config=cfg)


class TestVolatilityPositionSize:
    def test_basic_sizing(self):
        cfg = make_config(max_position_pct=1.0)  # disable notional cap
        acct = make_account(net_liquidation=10_000)
        # risk_budget = 10000 * 0.005 = 50
        # stop_distance = 2.0 * 2.0 = 4.0
        # raw_shares = 50 // 4 = 12
        qty = volatility_position_size(acct, price=100.0, atr_value=2.0, config=cfg)
        assert qty == 12

    def test_higher_atr_reduces_size(self):
        cfg = make_config(max_position_pct=1.0)
        acct = make_account(net_liquidation=10_000)
        low_vol = volatility_position_size(acct, price=100, atr_value=1.0, config=cfg)
        high_vol = volatility_position_size(acct, price=100, atr_value=5.0, config=cfg)
        assert low_vol > high_vol

    def test_notional_cap_overrides(self):
        # Vol-sizing wants more shares than the notional cap allows
        cfg = make_config(max_position_pct=0.05)  # max 500 budget
        acct = make_account(net_liquidation=10_000)
        # raw_shares would be 50 // (0.5*2) = 50, but notional cap = 500/100 = 5
        qty = volatility_position_size(acct, price=100, atr_value=0.5, config=cfg)
        assert qty == 5

    def test_negative_atr_rejected(self):
        cfg = make_config()
        acct = make_account()
        with pytest.raises(ValueError, match="atr_value must be positive"):
            volatility_position_size(acct, price=100, atr_value=-1, config=cfg)


class TestLiveConfirmation:
    def test_paper_always_ok(self):
        cfg = make_config(live=False)
        require_live_confirmation(cfg, confirm_flag=False)  # no raise

    def test_live_requires_flag(self):
        cfg = make_config(live=True)
        with pytest.raises(RuntimeError, match="--i-mean-it"):
            require_live_confirmation(cfg, confirm_flag=False)

    def test_live_with_flag_ok(self):
        cfg = make_config(live=True)
        require_live_confirmation(cfg, confirm_flag=True)  # no raise
