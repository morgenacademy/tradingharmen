from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from ib_async import IB

from .config import Config, load_config

log = logging.getLogger(__name__)


class IBKRConnectionError(RuntimeError):
    pass


@asynccontextmanager
async def ibkr_connection(config: Config | None = None):
    """Async context manager that yields a connected IB client.

    Reconnects up to 3 times with exponential backoff on transient errors.
    """
    cfg = config or load_config()
    ib = IB()
    delay = 2.0
    last_err: Exception | None = None
    for attempt in range(1, 4):
        try:
            log.info(
                "Connecting to IBKR Gateway %s:%s (clientId=%s, mode=%s, attempt=%d)",
                cfg.ibkr_host, cfg.ibkr_port, cfg.ibkr_client_id, cfg.mode, attempt,
            )
            await ib.connectAsync(
                host=cfg.ibkr_host,
                port=cfg.ibkr_port,
                clientId=cfg.ibkr_client_id,
                timeout=10,
            )
            break
        except Exception as exc:
            last_err = exc
            log.warning("Connect attempt %d failed: %s", attempt, exc)
            if attempt == 3:
                raise IBKRConnectionError(
                    f"Could not connect to IBKR Gateway after 3 attempts: {exc}"
                ) from exc
            await asyncio.sleep(delay)
            delay *= 2
    try:
        yield ib
    finally:
        if ib.isConnected():
            ib.disconnect()


async def smoke_test() -> None:
    """Connect, list accounts, print summary, disconnect.

    Run as: `python -m tradingharmen.connection`
    Requires IBKR Gateway running and logged into a paper account.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    async with ibkr_connection() as ib:
        accounts = ib.managedAccounts()
        print(f"Connected. Managed accounts: {accounts}")
        for acct in accounts:
            summary = await ib.accountSummaryAsync(acct)
            net_liq = next(
                (row.value for row in summary if row.tag == "NetLiquidation"),
                "n/a",
            )
            currency = next(
                (row.currency for row in summary if row.tag == "NetLiquidation"),
                "",
            )
            print(f"  {acct}: NetLiquidation={net_liq} {currency}")


def main() -> None:
    asyncio.run(smoke_test())


if __name__ == "__main__":
    main()
