# Trader Pilot

A local, zero-cost tool for learning intraday trading by testing a rule-based
signal system on paper. No broker account, no API keys, no real money, no
hosting -- everything runs on your machine and every number it prints traces
back to a specific calculation you can read in the code.

**This is not financial advice and does not place real trades.** It pulls
free, ~15-20 minute delayed NSE data via [`yfinance`](https://github.com/ranaroussi/yfinance),
computes a handful of standard indicators, applies a small set of explicit
BUY/SELL/WAIT rules, and logs what *would* have happened to a local file so
you can see whether the logic actually works before ever risking money on it.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Running it

```bash
python cli.py report
```

This is a manual, one-shot command -- run it whenever you want a fresh
check (a natural cadence is roughly every 15-30 minutes during NSE market
hours, 9:15 AM - 3:30 PM IST, matching the 15-minute candle interval this
tool uses). There's no background process or scheduler; each run:

1. Pulls fresh 15-minute candles for NIFTY (`^NSEI`) and your watchlist.
2. Computes RSI, MACD, VWAP, a moving average, and a volume-vs-average ratio.
3. Detects the current trend and the two nearest support/resistance levels.
4. Checks the BUY/SELL/WAIT rules against the latest candle and prints a
   full plain-English explanation either way.
5. If a signal fires, logs entry/stop/target to `storage/journal.db` (SQLite).
6. Walks any already-open paper trades candle-by-candle through the new
   data, letting the trade manager decide: hold, move the stop to
   breakeven, scale out part of the position, or exit fully on stop/target.
7. Prints a summary of every signal logged so far and how it performed.

## TraderPilot AI — the web dashboard

A local-first trading copilot UI on top of the exact same pipeline the CLI
uses -- same signals, same explanations, same journal, no separate logic.
On top of that shared core it adds a deterministic analysis layer: 30+
extended indicators (`indicators_ext/`), market structure detections
(`structure_ext/` -- BoS/CHoCH, liquidity zones, order blocks, fair value
gaps, supply/demand zones, trendlines/channels), candlestick and chart
patterns (`patterns/`), a confluence engine with an honest confidence score
(`analysis/` -- confidence = evidence agreement, never probability of
profit), stop/target/position-size engineering (`risk/`), and journal
analytics in R (`analytics/`). Every sentence of every explanation is
generated from an actual computed value -- there is no LLM and nothing is
ever invented.

Pages: animated onboarding, Dashboard, Market Overview, Watchlist (add/
remove/reorder), Trade Analysis (chart + verdict + full reasoning),
Journal (trade reviews with mistake tags), Analytics, Settings, Help.

**One-time setup:**

```bash
cd dashboard/frontend
npm install
npm run build     # produces dashboard/frontend/dist/, served by FastAPI
```

**Day-to-day use** (one command, from the project root):

```bash
python -m server.main
```

Then open `http://127.0.0.1:5057`. Binds to localhost only (hardcoded) --
same "no hosting" rule as everything else here. No telemetry, no tracking,
no API keys; the only outbound traffic is the yfinance pull, throttled by
[`dashboard/cache.py`](dashboard/cache.py) to at most one fetch per ticker
per `DASHBOARD_REFRESH_SECONDS` (60s by default, configurable in
`config.py`) no matter how many tabs are polling.

**Frontend development** (hot reload, only needed if you're changing the
React code): run the FastAPI backend as above in one terminal, then in
another:

```bash
cd dashboard/frontend
npm run dev
```

and open `http://localhost:5173` instead -- Vite's dev server proxies
`/api/*` to the backend (see `vite.config.js`), so no CORS setup is needed
either way. `.claude/launch.json` has both configured (`traderpilot` and
`dashboard-dev`) if you're driving this through Claude Code's preview
tools.

`pipeline.py` is the shared orchestration both `cli.py` and the dashboard
call into -- fetch, indicators, structure, rules, explanation, journal all
happen in exactly one place regardless of which interface you're using.
The dashboard's own tables (watchlist, settings, trade notes, analysis
audit trail) live in the same local `storage/journal.db`, added by
`userdata/store.py` without touching the journal's schema. The full REST
surface lives under `/api/v1` (see `server/routers/`).

## Configuration

Everything you'd want to tweak lives in [`config.py`](config.py): the
watchlist, the candle interval, every indicator period, and every rule
threshold -- each with a comment explaining what it controls. Nothing is
hard-coded elsewhere.

## The rules (plain-language summary)

Rules are deliberately simple and readable end to end in
[`signals/rules.py`](signals/rules.py) -- there's no scoring formula, just
plain AND logic. A signal only fires when *every* condition on its side is
true:

**BUY** fires when all of:
- RSI just crossed above 55 (a fresh momentum shift, not RSI merely *being* high)
- Price is above VWAP (today's buyers are, on average, in control)
- Volume is more than 1.2x its recent average (real participation, not a quiet drift)
- MACD line is above its signal line (short-term momentum confirms)

**SELL** is the exact mirror (RSI crossing below 45, price below VWAP,
elevated volume, MACD line below signal line).

**WAIT** is everything else -- and the report always explains exactly which
condition(s) were missing on both the bullish and bearish side, so a
non-signal is just as legible as a fired one.

Stops and targets are placed using the nearest support/resistance levels
(a buy's stop sits just below the nearest support, its target at the
nearest resistance), falling back to a fixed 0.5%/1% only when no level has
formed nearby yet -- see [`journal/stop_target.py`](journal/stop_target.py).

## In-trade management (the trade manager)

Once a signal is logged as an open paper position, [`journal/trade_manager.py`](journal/trade_manager.py)
checks it on every new candle close (not every tick -- this tool only ever
sees closed candles) and decides one of four things, using the same
plain-threshold style as the entry rules -- no scoring, no black box:

- **Hold** -- the default, when no threshold below is met.
- **Move stop to breakeven** -- once price has moved 1.0R in the trade's
  favor (R = the amount originally risked, i.e. entry-to-original-stop
  distance), the stop moves to entry price. Past this point the trade can
  no longer turn into a loss, only a smaller win or a scratch.
- **Scale out** -- once price has covered 50% of the distance from entry to
  the original target, half the (paper) position is marked closed at the
  current price, logged as a partial-profit event, while the rest continues
  toward the original target.
- **Full exit** -- the original stop-or-target mechanic, now checked
  against the *live* stop, which may already sit at breakeven.

Every action is explained in the same plain-English, glossary-backed style
as entry signals (via `signals/explain.py`'s `explain_trade_action()`), and
recorded in a `trade_events` table (separate from the main `signals` row)
so a trade's full history -- entry, any breakeven move, any scale-out, and
its eventual close -- can be reviewed later. All three thresholds live in
[`config.py`](config.py) (`BREAKEVEN_TRIGGER_R`, `SCALE_OUT_TRIGGER_PCT_TO_TARGET`,
`SCALE_OUT_POSITION_PCT`).

Each run replays a trade's full candle history since entry from scratch --
this is what makes it safe to run repeatedly: an action already logged
(checked via `trade_event_exists`) never fires twice, the same idempotency
guarantee `signal_already_logged` gives entry signals.

## Field glossary

The CLI defines each term inline the first couple of times it appears in a
report run. For reference, here's the full list:

| Term | Meaning |
|---|---|
| **RSI** (Relative Strength Index) | 0-100 scale measuring how aggressively a stock has been bought or sold recently. Above ~70 = traditionally overbought, below ~30 = oversold. |
| **VWAP** (Volume Weighted Average Price) | Today's average traded price, weighted by volume at each price. Resets every session. Price above it suggests buyers are in control today. |
| **MACD** | Compares a fast EMA of price to a slower one. The fast line crossing above its own signal line suggests strengthening short-term bullish momentum. |
| **SMA** (Simple Moving Average) | Plain average of the last N closes -- a steadier reference line than the faster-moving EMA-based MACD. |
| **Volume ratio** | Current candle's volume divided by the average of the prior 20 candles. Above 1.0 = more participation than usual. |
| **Trend** | Higher highs + higher lows = uptrend; lower highs + lower lows = downtrend; anything else = range. |
| **Support / resistance** | Price levels where a stock has previously stopped falling (support) or rising (resistance), taken from confirmed swing highs/lows. |
| **R / R-multiple** | A trade's progress relative to what was originally risked. If risk was 5 (entry to stop) and price has moved 5 in your favor, that's "1R" -- lets you compare trades regardless of price or stop distance. |

## Tests

Every indicator, structure-detection, rule, and journal function is tested
against hand-computed or independently cross-checked values:

```bash
pytest tests/ -v
```

## Known limitations

- **Data is delayed 15-20 minutes** and free-tier yfinance can occasionally
  fail a request or change shape upstream -- the tool surfaces fetch
  failures explicitly rather than silently substituting stale or fake data.
- **NIFTY (`^NSEI`) has no traded volume** in Yahoo's data (it's an index,
  not a traded instrument), so it's shown as market-backdrop context
  (price/trend/levels) only -- it never gets a BUY/SELL signal.
- **yfinance intraday history is capped at 60 days** for the 15-minute
  interval this tool uses (1-minute candles are capped even tighter, at 7
  days). This is a hard limit on Yahoo's free data, not a bug here. Asking
  Yahoo for more than that doesn't truncate gracefully -- it silently
  returns nothing at all, which would otherwise look identical to a typo'd
  ticker or a network outage. [`data/fetch.py`](data/fetch.py) checks the
  requested `PERIOD` against `INTERVAL` *before* making any network call
  and fails immediately with a specific message if it's ever misconfigured
  beyond Yahoo's limit for that interval.
- **When a single candle's range touches both a stop and a target**, plain
  OHLC data can't tell which was hit first -- the journal conservatively
  assumes the stop was hit first, which may understate paper performance
  (the safer direction to be wrong in while learning).
- **This has no concept of position sizing, fees, slippage, or taxes.** It
  only tests whether the entry/stop/target logic would have worked on
  price alone. Scale-out events are logged as a *recommendation* (take X%
  off here) for you to learn from, not an actual partial fill that changes
  P&L math -- there's no share count anywhere in this tool to partially
  close.
- **No trend-reversal exit rule (yet).** The trade manager only exits on
  stop/target/breakeven -- it doesn't currently close a trade early just
  because `structure/swings.py`'s trend call flips against it. Deferred as
  a possible future rule, not built to keep the initial rule set small and
  easy to verify by hand.

## What this deliberately does not do

No order execution, no broker integration, no live trading of any kind --
by design. This is an analysis-and-logging tool for learning to read
rule-based signals, not a trading system to point at a real account.
