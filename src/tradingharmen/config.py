from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def _bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw is not None else default


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw is not None else default


@dataclass(frozen=True)
class Config:
    ibkr_host: str
    ibkr_port: int
    ibkr_client_id: int
    live: bool
    max_position_pct: float
    max_daily_loss_pct: float
    kill_switch: bool

    @property
    def mode(self) -> str:
        return "LIVE" if self.live else "PAPER"


def load_config() -> Config:
    return Config(
        ibkr_host=os.getenv("IBKR_HOST", "127.0.0.1"),
        ibkr_port=_int("IBKR_PORT", 4002),
        ibkr_client_id=_int("IBKR_CLIENT_ID", 1),
        live=_bool("LIVE", False),
        max_position_pct=_float("MAX_POSITION_PCT", 0.05),
        max_daily_loss_pct=_float("MAX_DAILY_LOSS_PCT", 0.02),
        kill_switch=_bool("KILL_SWITCH", False),
    )
