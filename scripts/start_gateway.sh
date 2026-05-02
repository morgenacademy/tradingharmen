#!/usr/bin/env bash
# Helper to start IBKR Gateway in headless paper-trading mode.
#
# Prerequisites:
#   1. Download IBKR Gateway from https://www.interactivebrokers.com/en/trading/ibgateway-stable.php
#   2. Install it in the default location.
#   3. Log in once manually with your paper credentials so 2FA is registered.
#
# This script is a thin wrapper — adjust the path below if your install differs.

set -euo pipefail

GATEWAY_PATH="${IBKR_GATEWAY_PATH:-$HOME/Jts/ibgateway/latest/ibgateway}"

if [[ ! -x "$GATEWAY_PATH" ]]; then
  echo "IBKR Gateway not found at $GATEWAY_PATH" >&2
  echo "Set IBKR_GATEWAY_PATH or install Gateway first." >&2
  exit 1
fi

echo "Starting IBKR Gateway from $GATEWAY_PATH"
echo "Default paper port: 4002 (Gateway) / 7497 (TWS)"
exec "$GATEWAY_PATH"
