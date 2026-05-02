# tradingharmen

Geautomatiseerd aandelen-trading via Interactive Brokers (IBKR), in Python.

Doel: een veilige, testbare basis om strategieën te ontwikkelen, backtesten en
(uiteindelijk) live te draaien tegen wereldwijde aandelenmarkten — US, EU én AEX.

---

## Waarom Interactive Brokers en niet MetaTrader 5?

| Eis | MetaTrader 5 | Interactive Brokers |
|---|---|---|
| Echte aandelen (cash equities) | Zelden, meestal CFDs | Ja, overal |
| AEX-toegang | Vrijwel niet | Ja |
| US-toegang | Beperkt | Ja, alle exchanges |
| Officiële Python API | Lokale terminal-bridge | Ja, robuust |
| Geschikt voor server-deployment | Beperkt | Ja |

MT5 is sterk voor forex en CFDs, maar voor echte aandelen op meerdere markten
is IBKR de standaard. Zie ook het onderzoeksdocument in
`/root/.claude/plans/kun-jij-traden-aandelen-compiled-shamir.md`.

---

## Requirements

- Python 3.11+
- IBKR account (paper of live) — open een [paper account](https://www.interactivebrokers.com/en/trading/free-demo.php) gratis zonder storting.
- IBKR Gateway of TWS, lokaal draaiend en ingelogd.

---

## Setup

```bash
# 1. Maak een virtual env aan
python -m venv .venv
source .venv/bin/activate

# 2. Installeer in editable mode mét dev-dependencies
pip install -e ".[dev]"

# 3. Kopieer env-template
cp .env.example .env
# Open .env en vul je IBKR Gateway-poort in (paper Gateway = 4002).

# 4. Start IBKR Gateway (handmatig of via helper-script)
./scripts/start_gateway.sh
```

Belangrijk over de Gateway:
- Bij eerste login moet je 2FA accepteren via je telefoon.
- Vink in de Gateway-config bij **API → Settings** aan: "Enable ActiveX and
  Socket Clients" en zet de **Socket port** op `4002` (paper) / `4001` (live).
- "Read-Only API" UIT als je orders wilt plaatsen.

---

## Smoke-test

Verifieer dat je connectie werkt:

```bash
python -m tradingharmen.connection
```

Verwachte output:
```
Connected. Managed accounts: ['DUH123456']
  DUH123456: NetLiquidation=1000000.0 USD
```

(Paper accounts beginnen typisch met `DU` of `DUH`.)

---

## Backtesten

```bash
python scripts/backtest.py --symbol AAPL --years 3 --fast 20 --slow 50
python scripts/backtest.py --symbol ASML --exchange AEB --currency EUR --years 3
```

Output:
- Console: final_equity, CAGR, Sharpe, max drawdown
- `data/backtest_<symbol>_<fast>_<slow>.csv`: equity-curve data
- `data/backtest_<symbol>_<fast>_<slow>.png`: plot

---

## Eén strategie-cyclus draaien (paper)

```bash
python -m tradingharmen.runner --symbol AAPL --fast 20 --slow 50
```

Dit:
1. Haalt 6 maanden dagelijkse bars op
2. Berekent het laatste SMA-crossover signaal
3. Bij `BUY`: plaatst een bracket order (entry + stop-loss + take-profit)
4. Bij `HOLD` of `SELL`: doet niets

Risk gates blokkeren de trade als:
- `KILL_SWITCH=true`
- positie > `MAX_POSITION_PCT` van NetLiquidation
- daily PnL < `-MAX_DAILY_LOSS_PCT` × NetLiquidation
- onvoldoende cash

## Daily run — alle strategieën over de hele watchlist

Voor productiegebruik: één keer per dag na US-close (~22:00 NL):

```bash
python scripts/daily_run.py
```

Dit doet per run:
1. Verbinding met IBKR Gateway
2. **Regime-filter**: check SPY > 200-day SMA. Als nee: geen nieuwe long-entries.
3. Voor elk symbool in de watchlist en elke strategie:
   - SMA-crossover: trend-volgend, lange-termijn signaal
   - Mean reversion: koop oversold (z-score ≤ -2), verkoop bij terugkeer naar mean
4. Bij BUY-signaal: **volatility-targeted sizing** via ATR — risk/trade = 0.5% van NetLiq, stop = 2× ATR.
   Notional gecapped op `MAX_POSITION_PCT`.
5. Bij SELL-signaal op een gehouden positie: market-sell.
6. Idempotent: bestaande posities worden overgeslagen, dubbele runs zijn veilig.

### Cron-setup (Linux/Mac)

```cron
# Dagelijks om 22:00 NL tijd, ma-vr
0 22 * * 1-5 cd /pad/naar/tradingharmen && .venv/bin/python scripts/daily_run.py >> logs/daily.log 2>&1
```

### Watchlist aanpassen

Bewerk `src/tradingharmen/watchlist.py`. Default is 8 US large-caps + ETFs (fractional-eligible). EU-aandelen staan klaar maar zijn pas zinvol bij groter kapitaal (geen fractional).

---

## Live trading

**Pas activeren na consistente paper-resultaten.**

```bash
# In .env:
LIVE=true
IBKR_PORT=4001  # live Gateway port

# Starten — let op de verplichte flag:
python -m tradingharmen.runner --symbol AAPL --i-mean-it
```

Zonder `--i-mean-it` weigert het script te starten als `LIVE=true` staat. Dit
voorkomt accidentele live trades.

---

## Tests

```bash
pytest
```

Tests dekken risk gates en strategie-signalen — geen netwerk-afhankelijkheid,
draaien overal.

---

## Project layout

```
src/tradingharmen/
├── config.py       # env-loading
├── connection.py   # IBKR client wrapper + smoke-test entry point
├── data.py         # historische bars ophalen
├── strategies/
│   └── moving_average.py   # SMA crossover baseline
├── risk.py         # position sizing + pre-trade gates
├── execution.py    # bracket orders
└── runner.py       # CLI entry point
tests/              # unit tests
scripts/            # backtest + Gateway starter
```

---

## Roadmap

- [x] Fase 1: scaffolding + IBKR connectie
- [x] Fase 2: data + backtest
- [x] Fase 3: risk gates + bracket orders (paper)
- [x] Fase 4: volatility sizing + index trend filter + mean reversion + daily scheduler
- [ ] Fase 5: live met klein kapitaal, dagelijkse equity-rapportage
- [ ] Fase 6: VPS-deployment voor 24/7 monitoring
- [ ] Fase 7: optionele LLM-filter (FinBERT-sentiment of nieuws-event detection)
