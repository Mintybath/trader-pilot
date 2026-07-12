# TraderPilot AI — User Guide

The complete, comprehensive manual for TraderPilot AI. This single document covers everything from installation to advanced daily usage. Shorter, focused references (API, troubleshooting, glossary, etc.) live alongside it in [`/docs`](README.md) — see the [README](README.md) for the full map.

## Table of contents

1. [Welcome](#welcome)
2. [Installation](#installation)
3. [First Launch](#first-launch)
4. [Complete Platform Tour](#complete-platform-tour)
5. [Feature Reference](#feature-reference)
6. [Trading Workflow](#trading-workflow)
7. [Every Indicator](#every-indicator)
8. [Scanner](#scanner)
9. [Risk Management](#risk-management)
10. [Journal](#journal)
11. [Analytics](#analytics)
12. [Beginner Guide](#beginner-guide)
13. [Complete Example](#complete-example)
14. [Keyboard Shortcuts](#keyboard-shortcuts)
15. [Troubleshooting](#troubleshooting)
16. [Architecture](#architecture)

---

# Welcome

## What TraderPilot is

TraderPilot AI is a local, deterministic trading-analysis and paper-trading copilot for the Indian stock market (NSE). It fetches free, delayed market data, computes a large set of technical indicators and structural/pattern detections, applies an explicit rule engine to decide BUY/SELL/WAIT/NO_TRADE, logs every real signal to a local journal, manages the resulting paper trade candle-by-candle, and explains every decision in plain English tied to an actual computed value.

## Who it is built for

- **Retail traders learning technical analysis**, who want to test rule-based decision-making before risking real capital.
- **Complete beginners with zero trading background** — the onboarding flow, beginner explanation layer, and this guide are built to teach from first principles.
- **Intermediate traders** who want a disciplined co-pilot and a journal that holds them accountable to their own mistakes.
- **Developers** interested in a fully transparent, local example of a technical-analysis engine with no AI model involved.

It is not designed for institutional or high-frequency trading, options/derivatives strategies, or anyone needing real-time execution-grade data.

## What problems it solves

Most people learning technical analysis have no cheap, transparent way to find out whether the rules they've read about actually behave sensibly on the specific stocks they care about — without either risking real money or paying for a subscription platform. TraderPilot AI solves this by being: transparent (every number traces to a formula you can read), automatically self-logging (every real signal is journaled and tracked to its outcome, building a falsifiable track record), plain-English explained, and free.

## What it does NOT do

- It never places, modifies, or cancels a real trade. There is no broker integration anywhere.
- It never guarantees or predicts profit.
- It does not use a large language model or any generative AI. Everything is deterministic, computed code.
- It does not use real-time data (Yahoo Finance's free tier is delayed ~15–20 minutes).
- It does not model fees, slippage, taxes, or currency P&L — all analytics are in R-multiples.
- It has no user accounts, no multi-user support, and no server-side state beyond your local SQLite file.
- It sends no data anywhere except its own requests to Yahoo Finance for market data.

## Why it never guarantees profitable trades

No system — this one included — can know the future. TraderPilot AI's design philosophy is built around never implying otherwise: every piece of generated text is required to describe *evidence* ("evidence favors buyers," "this setup meets your selected rules") rather than a prediction ("this trade will work"). This isn't a legal disclaimer bolted on afterward — it's enforced structurally: the narrative-generation code (`analysis/narrative.py`) has no vocabulary of its own; it can only select and arrange sentences that were already built from real computed values elsewhere in the pipeline. It is architecturally incapable of inventing a claim.

## How the recommendation engine works

Two layers work together:

1. **The rule engine** (`signals/rules.py`) — a small, fixed set of four AND-combined conditions per side. This is the *only* thing that ever writes a real signal to your journal. It is deliberately simple: no weights, no scoring, just plain boolean logic you could hand-verify on a calculator.
2. **The confluence engine** (`analysis/confluence.py`) — runs in the web app on top of the rule engine's decision, gathering up to 24 additional pieces of evidence (other indicators, market structure, candlestick/chart patterns) into six weighted, capped families, to answer: *how much independent evidence agrees with this verdict?* That answer becomes the confidence score.

Neither layer ever "learns" from outcomes, adapts its own weights, or uses any statistical model trained on historical data. Every threshold (RSI levels, ADX cutoffs, ATR multipliers, and so on) is a fixed constant in [`config.py`](../config.py), set once by a developer and unchanged at runtime.

## Understanding Confidence vs Probability

This is the single most important concept to internalize before using TraderPilot AI.

**Confidence** (0–100) measures **evidence agreement** — of everything the app is capable of computing (24 sources across 6 families: momentum, trend, volume, volatility, structure, patterns), how much of it points the same direction as the verdict. A confidence of 85 means *most of the evidence agrees*. It does **not** mean *"this trade has an 85% chance of working."*

**Probability of profit** would require statistically validated, backtested win-rate data conditioned on the exact evidence pattern seen — something this application deliberately does not claim to have, because building and validating that kind of model is a fundamentally different (and much harder, much more failure-prone) undertaking than "count how much evidence agrees." Claiming a probability without that validation would be dishonest, so the application simply never does it.

A practical way to think about it: confidence tells you how *internally consistent* the current picture is — many independent signals telling the same story, versus a mixed, contradictory one. It does not, and cannot, tell you what the market will actually do next.

The family-capping mechanism specifically defends this honesty: if RSI, MACD, Stochastic RSI, and CCI (four momentum oscillators that tend to move together) all agree, that only counts as roughly one family's worth of independent confirmation — not four — because they're not truly four independent opinions.

## Understanding BUY / WAIT / SELL / NO TRADE

| Verdict | Meaning |
|---|---|
| **BUY** | The rule engine's four bullish conditions are *all* true on the current candle. This is a real trigger — it logs a signal to your Journal. |
| **SELL** | The mirror of BUY — all four bearish conditions are true. |
| **WAIT** | No trigger fired, but conditions aren't classified as bad either. The engine is actively watching; nothing to act on yet. |
| **NO_TRADE** | A stronger statement than WAIT: the market itself is currently judged untradeable — trend strength is weak (ADX below 20) *and* participation is thin (relative volume below 0.8×) at the same time. Even if something were to trigger under these conditions, it likely wouldn't be trustworthy. |

**Key distinction:** WAIT and NO_TRADE can both mean "no signal fired," but they say different things about *why*. WAIT is neutral ("nothing yet"). NO_TRADE is a specific, evidence-based warning ("conditions themselves are poor right now — don't force a trade").

---

# Installation

This section explains every step from cloning the repository to a fully running application. For a condensed version, see [QUICK_START.md](QUICK_START.md).

## Prerequisites

| Requirement | Why |
|---|---|
| Python 3.10+ | The codebase uses modern type-hint syntax (`str \| None`) requiring 3.10+. |
| Node.js 18+ and npm | Needed once, to build the React frontend. |
| Internet access | To install dependencies and to fetch live (delayed) market data at runtime. |

No API keys, accounts, or paid services are required anywhere.

## Backend

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

`requirements.txt` installs exactly seven packages: `yfinance`, `pandas`, `numpy`, `pytest`, `fastapi`, `uvicorn[standard]`, and `httpx` (test-only, for FastAPI's `TestClient`). See [ARCHITECTURE.md § Dependencies](ARCHITECTURE.md#dependencies).

## Frontend

```bash
cd dashboard/frontend
npm install
npm run build
cd ../..
```

This installs the frontend's dependencies (React 19, `react-router-dom`, `zustand`, `framer-motion`, `lightweight-charts`, self-hosted fonts) and produces a static production build at `dashboard/frontend/dist/`. You only need to repeat this step if you change the frontend source code — the built server serves this static output directly from then on.

## Database

No setup required. TraderPilot AI uses a single local SQLite file, `storage/journal.db`, created automatically the first time the server (or the CLI) runs. There is no database server to install, configure, or start.

## Environment variables

**None are required or used.** TraderPilot AI has no environment-variable-based configuration. Every tunable value lives in [`config.py`](../config.py) (code-level thresholds — indicator periods, rule conditions, risk defaults) or in the `settings` database table (user-editable values reachable from the Settings page). There are no `.env` files anywhere in this project.

## Starting the server

From the project root, with your virtual environment activated:

```bash
python -m server.main
```

You should see Uvicorn log a line like `Uvicorn running on http://127.0.0.1:5057`. This single command starts the whole backend — there is no separate process to launch for the database or for market data.

## Launching the frontend

If you've already run `npm run build` (see above), you don't need to do anything further — the backend serves the built frontend automatically. Just open your browser.

If you're actively developing the frontend and want hot-reload, run the backend as above in one terminal, then in a second terminal:

```bash
cd dashboard/frontend
npm run dev
```

and open the Vite dev server's URL instead of the backend's. Vite proxies `/api/*` requests to the backend automatically (see `vite.config.js`), so nothing else needs to be configured.

## Expected localhost ports

| Port | What's there | When |
|---|---|---|
| **5057** | The FastAPI backend, serving both the API and (if built) the frontend | Always, whenever `python -m server.main` is running |
| **5173** | The Vite frontend dev server (hot reload) | Only when you've run `npm run dev` for frontend development |

For normal use, you only ever need port 5057. Open **http://127.0.0.1:5057**.

## Common startup issues

See [TROUBLESHOOTING.md § Installation](TROUBLESHOOTING.md#installation) and [§ Starting the server](TROUBLESHOOTING.md#starting-the-server) for detailed fixes. In short:

- `ModuleNotFoundError` on server start → you're not running from the project root, or your virtualenv isn't activated.
- A JSON "frontend not built yet" message in the browser → run `npm run build` in `dashboard/frontend`.
- Port already in use → another instance is already running; find and stop it, or check nothing else on your machine uses port 5057.

---

# First Launch

*(Screenshot placeholders are noted below — insert an actual screenshot of each described screen when preparing this guide for distribution.)*

## Onboarding

**[Screenshot: onboarding step 1 — Select a ticker]**

The very first thing you see is a full-screen, 8-step onboarding flow. It cannot be skipped past entirely without at least seeing the disclaimer at the end (though every individual step can be skipped). The eight steps are:

1. **Select a ticker** — explains NSE `.NS` ticker symbols and why the NIFTY index itself never receives a trade signal.
2. **Choose a timeframe** — explains the default 15-minute candle and Yahoo's history limits per interval.
3. **Run the analysis** — an animated diagram of the fetch → indicators → structure → patterns → rules → explanation pipeline, stressing that everything is computed, nothing invented.
4. **Read the confidence** — teaches "confidence = evidence agreement, NOT probability of profit" (see [Understanding Confidence vs Probability](#understanding-confidence-vs-probability) above).
5. **Review the stop-loss** — illustrates the four stop-loss candidates and how the recommended one is chosen.
6. **Review the risk** — an interactive mini position-size calculator.
7. **Track the trade** — shows how breakeven moves and scale-outs appear on an open trade.
8. **Journal the outcome** — shows how outcomes are logged and how mistake tags feed analytics, ending with the standing disclaimer: *"Paper analysis only. Free data, delayed ~15-20 minutes. TraderPilot AI never executes trades and never guarantees or predicts profits. Not financial advice."*

You can navigate with the Next/Back buttons, the progress dots, or the arrow keys (see [Keyboard Shortcuts](#keyboard-shortcuts)). Completing or skipping onboarding is remembered — it won't show again on future visits (you can replay it any time from **Settings**).

## Dashboard

**[Screenshot: Dashboard page]**

After onboarding, you're taken to the **Market Scanner** by default (the application's landing page — see below). The **Dashboard** (a separate page, reachable from the sidebar) shows the NIFTY index, a compact signal grid for your own personal watchlist, any currently open paper trades, and your account-level risk-guard status.

## First analysis

Click into any ticker (via the topbar search, a watchlist row, or a Scanner card) to open **Trade Analysis** or **Scanner Detail**. You'll see a candlestick chart, a verdict and confidence gauge, a full plain-English reasoning panel, and a complete trade plan. Read [Trading Workflow](#trading-workflow) below for how to work through this page methodically.

## Watchlists

The **Watchlist** page manages your personal "Default" list — separate from the Scanner's own universe (see [Scanner](#scanner)). Add tickers you personally want to track here.

## Scanner

The **Market Scanner** is the landing page — a continuously-ranked view of the broader ~164-symbol default universe, split into Intraday, Swing, and Long-Term opportunities, plus filterable browsing by strategy tag.

## Journal

Every real signal that fires (from Trade Analysis or the CLI, never from the Scanner) is automatically logged here. Review open and closed trades, and attach notes/mistake tags/ratings after they close.

## Analytics

Once you have closed trades, this page turns your Journal into win rate, net R, an equity curve, and breakdown tables — the feedback loop that makes practicing on this platform worthwhile.

## Settings

Configure your paper capital, risk % per trade, daily loss limit, max open trades, and refresh cadence — every number the risk engine and position sizing calculations depend on.

---

# Complete Platform Tour

Every page, in sidebar order. For each: purpose, sidebar location, what every card/chart/button/toggle means, what updates automatically vs. manually, and how information flows to other pages.

## Market Scanner (`/`, sidebar: "Market Scanner")

**Purpose:** The landing page. Continuously ranks the Scanner Universe (default ~164 NSE symbols) by evidence quality across three timeframes.

**Today's Recommendation banner:** the very first thing on the page — a single, prominent TRADE or NO_TRADE call for the whole day, distinct from any one ticker's own verdict. TRADE when at least one scanned result (across both intraday and swing scans) reaches 4+ stars (Excellent or Elite); otherwise NO_TRADE, naming the single best-available result found and today's broader regime as supporting context. This is never forced — on a day with nothing worth trading, it says so plainly, matching the "if the evidence isn't strong enough, recommend NO TRADE" philosophy. See [Scanner § The Day-Level Recommendation](#the-day-level-recommendation) below.

**Regime banner:** just below it, a compact read of today's market-wide conditions — a direction label (e.g. "Strong Bull Trend" or "Range Bound"), a volatility label (from India VIX), a day-type label (Trend Day / Mean Reversion Day / Undetermined), the reasoning behind each, universe breadth, and which strategies today's conditions favor or caution against. See [Scanner § Market Regime Detection](#market-regime-detection) below.

**Cards:** Seven horizontally-scrollable rows — Top Intraday Opportunities, Top Swing Opportunities, Top Long-Term Opportunities, Most Active Stocks, Highest Relative Volume, Recent Breakouts, Potential Reversals. Each card shows: ticker, score, label band (Very Strong Setup / Strong Setup / Watchlist Candidate / Neutral / Avoid), verdict, entry/stop/target (where applicable), risk-reward, and strategy tags.

**Below the curated rows:** a "browse the full universe" panel with a 3-way mode switch (Intraday/Swing/Long Term) and a row of toggleable strategy-tag filter chips (Momentum, Breakout, Reversal, Pullback, Trend Following, Mean Reversion, Low Risk, High Volume, Large/Mid/Small Cap, ETF, Index, Crypto). Selecting multiple filters combines them with AND logic — a result must match every selected tag.

**Buttons:** a manual rescan action; mode-switch buttons; filter-chip toggles.

**What updates automatically:** the dashboard scan and the browse panel each poll on a ~90-second cadence.

**What's cached:** results are backed by the shared candle cache and a 6-hour quote cache — repeat scans within the same candle window are near-instant.

**Flow to other pages:** clicking any card navigates to Scanner Detail for that ticker/mode.

## Scanner Detail (`/scanner/:ticker`, reached via card click, not in the sidebar directly)

**Purpose:** Full single-ticker detail behind a Scanner card.

**Intraday/Swing mode:** candlestick chart with VWAP/SMA/support-resistance/entry-stop-target overlays; a confidence gauge; a trade-plan card (entry/stop/targets/RR/holding time); a reasoning panel (reasons ✓ / counter-arguments ✗ / invalidations ⚠); an "Explain Like I'm New" card; a trade-plan checklist; a "Learn" Q&A card; a mode switcher.

**Long-term mode:** current price and trend, an accumulation zone, a holding-horizon note, an investment-thesis panel (supporting evidence ✓ / risk factors ⚠), potential exit zones, and suggested position-scaling guidance.

**What updates automatically:** nothing polls continuously on this page (it's a detail view); a manual refresh re-fetches.

**Flow to other pages:** the mode switcher changes which analysis (intraday/swing/long-term) is shown for the same ticker without leaving the page.

## Dashboard (`/dashboard`, sidebar: "Dashboard")

**Purpose:** At-a-glance view of your own watchlist, open paper trades, and account risk status.

**Cards:** a NIFTY index hero card (price, trend); a grid of mini signal cards, one per Default-watchlist ticker (price, session change %, verdict tag, sparkline); an open-paper-trades list; a risk-guards card (daily-loss status, open-exposure status); win-rate/net-R stat tiles.

**What updates automatically:** the overview data polls roughly every 60 seconds; open trades roughly every 90 seconds.

**Flow to other pages:** clicking a ticker's signal card opens Trade Analysis (not Scanner Detail) for that ticker — this is the CLI's own always-15-minute analysis path.

## Market Overview (`/market`, sidebar: "Market Overview")

**Purpose:** A wider single view of the NIFTY index plus a heat-strip of your whole watchlist.

**Cards:** a larger NIFTY candlestick chart; a grid of heat-colored tiles (color intensity reflects session change %) each showing price, change %, verdict, relative volume, and a sparkline.

**What updates automatically:** shares the same ~60-90 second cadence as Dashboard's overview data.

## Watchlist (`/watchlist`, sidebar: "Watchlist")

**Purpose:** Manage your personal Default watchlist.

**Widgets:** an add-ticker input and button; rows for each ticker showing price, change %, verdict, trend, a sparkline, up/down reorder buttons, and a remove button.

**Buttons:** add, remove, reorder (up/down per row).

**What updates automatically:** price/signal data on the normal poll cadence; the list of tickers itself only refetches after you add/remove/reorder.

**Note:** This is a different list from the Scanner Universe — see [Scanner § Scanner Universe vs. your Watchlist](#scanner).

## Trade Analysis (`/analysis` or `/analysis/:ticker`, sidebar: "Trade Analysis")

**Purpose:** The core, original per-ticker deep-dive — the CLI's own fixed-15-minute-interval analysis, with journal-writing side effects. This is the *only* web page (besides the CLI itself) that can log a real signal.

**Widgets:** a ticker picker; a chart-display interval picker (5m/15m/60m/1d — note: this only changes what the *chart* displays, not the interval the underlying analysis itself runs at, which is always the app's configured core interval, 15 minutes); the candlestick chart with overlays; a verdict card with confidence gauge; a trade-plan card; the reasoning panel; an indicator matrix (every computed indicator's current value); a structure & patterns panel; the in-trade management plan panel; the raw explanation paragraph.

**What updates automatically:** poll cadence is derived from the actual candle-close schedule of the *selected chart interval*, not a flat timer.

**Data flow:** every visit records the ticker as "recently viewed," regardless of how you navigated there.

## Journal (`/journal`, sidebar: "Journal")

**Purpose:** Review open and closed paper trades; attach notes and mistake tags.

**Widgets:** an open-trades list; a closed-trades history table (timestamp, ticker, side, entry, outcome, R-multiple); a trade-detail view with an event timeline (entry → any breakeven move → any scale-out → close) and a notes editor (free text, mistake-tag chips, emotion dropdown, followed-plan toggle, 1–5 rating).

**What updates automatically:** open trades poll roughly every 90 seconds; history refetches on navigation and after saving a note.

## Analytics (`/analytics`, sidebar: "Analytics")

**Purpose:** The full performance-statistics suite over your closed-trade history, in R-multiples.

**Widgets:** stat tiles (win rate, net R, profit factor, average R, max drawdown, Sharpe/trade once ≥20 trades exist, best/worst streak); an equity-curve chart; an R-distribution histogram; a daily-calendar heatmap; three breakdown tables (by ticker, by rule condition, by mistake tag).

**What updates automatically:** nothing polls continuously (a static-analysis page); refetches on navigation.

## Settings (`/settings`, sidebar: "Settings")

**Purpose:** Configure account-level parameters and replay onboarding.

**Widgets:** numeric inputs for capital, risk % per trade, max daily loss %, max open trades, refresh cadence (seconds); a "Replay onboarding" action.

**What each setting affects:** see [Risk Management](#risk-management) below and [API_REFERENCE.md § Settings](API_REFERENCE.md#settings) for exact ranges.

**Validation:** both client-side and, authoritatively, server-side against a fixed whitelist — an unknown key or out-of-range value is rejected outright, never silently clamped.

## Help (`/help`, sidebar: "Help")

**Purpose:** An in-app searchable Help Center — glossary, feature guides, FAQ, and troubleshooting, without leaving the application. See [Help Integration](#help-integration-inside-the-app) below.

---

# Feature Reference

The full catalog of every implemented feature — purpose, internal mechanics, inputs, outputs, limitations, and an example for each — lives in the standalone [FEATURE_REFERENCE.md](FEATURE_REFERENCE.md) document, organized by subsystem: market data, watchlists, trading engine, structure/patterns, risk management, journal, analytics, scanner, and onboarding/settings.

---

# Trading Workflow

How to actually use the platform during a trading day, step by step. None of these steps are enforced by the software — TraderPilot AI is a decision-support tool, not a workflow-enforcing system.

## Pre-market preparation

Open the app before the 09:15 IST session start. Review the Market Scanner's Top Intraday and Top Swing sections for evidence that's already built up from the prior session's final candles. Check the Dashboard's risk-guards card to confirm your account state is clean (no daily-loss breach carried over, no open exposure left dangling).

## Building a watchlist

Use the **Watchlist** page to curate the specific names you personally intend to trade. Use the topbar search to find and add any NSE ticker. Keep this list focused — it's what appears on your Dashboard, not the (much larger) Scanner Universe.

## Running the scanner

Use the **Market Scanner** to look more broadly than your own watchlist — across the curated ~164-symbol universe — for evidence-backed setups you might not otherwise have looked at. Use the strategy-tag filters to narrow to a style that fits your plan for the day (e.g., `Breakout` + `High Volume`, or `Low Risk` + `Pullback`).

## Choosing candidates

Favor higher-scored cards (Strong Setup / Very Strong Setup) but always open the detail view before deciding anything — the score is a summary, not the full picture.

## Opening Trade Analysis

For any candidate that's also on (or that you add to) your personal watchlist, open **Trade Analysis** to get the real, journal-writing evaluation. This is the page (along with the CLI) that can actually log a signal to your Journal.

## Reading the explanation

Read the full reasoning panel — reasons, counter-arguments, and invalidations — not just the headline verdict. Every sentence there is bound to an actual computed value; none of it is generic filler.

## Understanding confidence

Re-read [Understanding Confidence vs Probability](#understanding-confidence-vs-probability) as often as you need to. Confidence tells you how much evidence agrees, never what will happen.

## Understanding support and resistance

Support and resistance levels come from confirmed swing highs/lows in the actual price history — not round numbers or arbitrary percentages. A stop or target that sits at one of these levels is doing so because price has objectively reacted there before, not because the app picked a nice-looking number.

## Understanding indicators

See [Every Indicator](#every-indicator) below for what each one measures and how this app specifically uses it.

## Reading the trade plan

The trade plan gives you entry, a recommended stop with its basis explicitly named, up to three targets each with their own risk-reward ratio, and an expected holding-time estimate (explicitly labeled a pace estimate, not a promise).

## Planning the trade

Decide, before anything else, your position size (see [Risk Management](#risk-management)) and confirm it against your daily-loss and open-exposure guards on the Dashboard.

## Managing the trade

Once a signal is logged, the automated trade manager (`journal/trade_manager.py`) evaluates it on every new candle — you don't have to do anything for the breakeven move or scale-out to happen; it happens automatically whenever any part of the app processes new data for that ticker. Monitor it via the Journal's open-trades list.

## Closing the trade

The trade closes automatically when a candle's range touches its (possibly moved) stop or its original target — no manual action is required to record this.

## Reviewing the journal

After close, open the trade's detail view, write a note, tag any mistakes honestly, set your emotion at the time, mark whether you followed the plan, and rate the trade 1–5.

## Weekly review

Open **Analytics**. Check the daily calendar for the week's pattern, the equity curve's slope, and — most importantly — the "by mistake tag" table, which directly answers "how much is my own undisciplined behavior costing me, in R."

## Monthly review

Same Analytics page over a longer accumulated history. Once you have 20+ closed trades, the Sharpe ratio (per trade, not annualized) becomes available. Cross-reference the "by ticker" and "by rule condition" breakdowns to see whether performance concentrates in specific names or specific trigger combinations.

---

# Every Indicator

For each: what it measures, why traders use it, how TraderPilot uses it, how much weight it carries in the confidence engine, when to ignore it, and a common beginner mistake.

### RSI (Relative Strength Index)
- **Measures:** How aggressively a stock has been bought/sold recently, 0–100.
- **Why traders use it:** Above ~70 traditionally "overbought," below ~30 "oversold."
- **How TraderPilot uses it:** The rule engine's actual trigger is a *fresh cross* of 55 (bullish) or 45 (bearish) — not merely sitting above/below those levels. The confluence engine separately weighs RSI ≥60 as bullish, ≤40 as bearish.
- **Weight:** One vote within the "momentum" evidence family (capped alongside MACD, Stochastic RSI, and CCI).
- **When to ignore:** In a strong trend, RSI can stay stretched for a long time without reversing.
- **Beginner mistake:** Assuming "RSI is high" alone means "sell now" — TraderPilot deliberately requires a *fresh cross*, not a static reading, to reduce this exact mistake.

### MACD
- **Measures:** A fast EMA of price vs. a slower one, plus a signal line.
- **Why traders use it:** The MACD line crossing its signal line suggests a momentum shift.
- **How TraderPilot uses it:** Direct rule-engine input (line vs. signal, no threshold). Also momentum-family evidence.
- **Weight:** Momentum family.
- **When to ignore:** In sideways/choppy markets it generates frequent, low-value crossovers — the ADX-based NO_TRADE check is designed to catch exactly this condition.
- **Beginner mistake:** Trading every crossover regardless of trend context.

### SMA (Simple Moving Average)
- **Measures:** A plain average of the last 20 closes.
- **How TraderPilot uses it:** Chart overlay only; not a direct rule-engine or confluence input (the EMA20/50 pair serves that purpose instead).

### VWAP
- **Measures:** Today's volume-weighted average price, resetting each session.
- **Why traders use it:** Price above VWAP suggests today's average buyer is in control.
- **How TraderPilot uses it:** Direct rule-engine input (above/below, no buffer). Structural evidence in confluence.
- **When to ignore:** Early in a session, VWAP is unstable — few candles have contributed to the weighted average yet.
- **Beginner mistake:** Treating VWAP the same on a daily/swing chart — it's an intraday-only concept.

### Volume ratio
- **Measures:** Current candle's volume ÷ its 20-candle trailing average.
- **How TraderPilot uses it:** Direct rule-engine input (must exceed 1.2× to count as "elevated"). Also feeds the Scanner's "High Volume" tag.
- **When to ignore:** Meaningless on the NIFTY index, which has no real traded volume in Yahoo's data — this is exactly why the index never gets a signal.

### EMA Fast/Slow (20/50)
- **Measures:** Exponentially-weighted moving averages that react faster to recent price than SMA.
- **How TraderPilot uses it:** Confluence evidence for a fresh cross or a stacked alignment; drives the Scanner's "Pullback" and "Momentum" tags.
- **When to ignore:** In a genuinely range-bound market, crosses whipsaw frequently.

### EMA Long (200)
- **Measures:** The long-term (200-period) trend line.
- **How TraderPilot uses it:** Exclusively in Scanner Long-Term mode, computed on daily candles. Deliberately excluded from the intraday indicator bundle, since a "200-period EMA" on 15-minute candles represents only a few trading days, not a genuine long-term signal.

### ATR (Average True Range)
- **Measures:** Typical movement per candle, accounting for gaps.
- **How TraderPilot uses it:** The basis for stop-loss sizing, the trailing-stop distance, the "noise floor" test, holding-time pace estimates, and the Scanner's "Low Risk" tag.
- **Weight:** Not itself a directional evidence source — it's the yardstick behind risk calculations.

### ADX / +DI / -DI
- **Measures:** Trend strength (direction-agnostic) and which direction currently leads.
- **How TraderPilot uses it:** Gates the WAIT-vs-NO_TRADE decision (below 20 = potential chop), drives the "Trend Following" tag, and is trend-family evidence.
- **When to ignore:** ADX is a lagging indicator — a trend can begin before ADX confirms it.

### OBV (On-Balance Volume)
- **Measures:** A cumulative running total, adding volume on up-closes, subtracting on down-closes.
- **How TraderPilot uses it:** Compares OBV's short-term trend against price's own trend, flagging agreement or divergence.
- **Beginner mistake:** Reading OBV's absolute level — only its *direction relative to price* matters.

### Bollinger Bands / %B
- **Measures:** An SMA midline with a standard-deviation envelope; %B locates price within it.
- **How TraderPilot uses it:** Flags stretched conditions (%B outside [0,1]) and squeeze conditions (tight bandwidth); drives the "Mean Reversion" tag.
- **When to ignore:** In a strong trend, price can "walk the band" without reverting.

### Keltner Channels
- **Measures:** An EMA midline with an ATR-based envelope.
- **How TraderPilot uses it:** Computed and shown for chart/cross-reference context alongside Bollinger Bands (the classic "squeeze" setup is Bollinger Bands sitting inside Keltner Channels).

### Donchian Channels
- **Measures:** The highest high / lowest low of the trailing N candles.
- **How TraderPilot uses it:** Shown in the indicator matrix and available as a chart overlay; breakout-context reference.

### Ichimoku Cloud
- **Measures:** A five-line system for regime classification (Tenkan, Kijun, Senkou A/B, Chikou).
- **How TraderPilot uses it:** Confluence evidence — price above/below/inside the cloud.
- **When to ignore:** The cloud's forward projection means the most recent candles' cloud values aren't yet "final" the way other indicators are.

### Stochastic RSI
- **Measures:** Where RSI sits within its own recent range — more sensitive than plain RSI.
- **How TraderPilot uses it:** Confluence evidence on a %K/%D cross, distinguishing "room to run" from "already at an extreme."

### CCI (Commodity Channel Index)
- **Measures:** How far price has strayed from its own moving average.
- **How TraderPilot uses it:** Confluence evidence when |CCI| exceeds 100.

### MFI (Money Flow Index)
- **Measures:** A volume-weighted version of RSI.
- **How TraderPilot uses it:** Confluence evidence at the 80/20 extremes.

### Pivot Points
- **Measures:** Fixed daily support/resistance from the prior session's high/low/close.
- **How TraderPilot uses it:** Lightly weighted structural confluence evidence — useful early in a session before swing-based levels have formed for the day.

### Relative Volume (RVOL)
- **Measures:** Today's cumulative volume vs. the same elapsed time on prior sessions (time-of-day aware).
- **How TraderPilot uses it:** Confluence evidence at both extremes, the NO_TRADE gate, and the Scanner's "High Volume" tag and "Highest Relative Volume" section.

### Gap analysis
- **Measures:** Whether today's session opened away from the prior close, and whether that gap has since filled.
- **How TraderPilot uses it:** Neutral-direction confluence evidence when a gap remains unfilled.

### Realized volatility / ATR%
- **Measures:** ATR as a percentage of price — comparable across differently-priced stocks.
- **How TraderPilot uses it:** The Scanner's "Low Risk" tag.

### Volume Profile
- **Measures:** An approximation of volume traded at each price level, producing a Point of Control and Value Area.
- **How TraderPilot uses it:** Available as a session fact; used as a fallback accumulation-zone basis in Long-Term mode.

### Supertrend
- **Measures:** An ATR-based trailing line that flips sides on a close through it.
- **How TraderPilot uses it:** Confluence evidence for trend direction.
- **When to ignore:** Whipsaws in choppy conditions, like any trailing-band system.

### Parabolic SAR
- **Measures:** Accelerating trailing dots.
- **How TraderPilot uses it:** Confluence evidence, weighted the lightest among trend indicators — explicitly not meant as a standalone signal.

---

# Scanner

## Market Regime Detection

Before individual stocks are ranked, TraderPilot reads the broader market: NIFTY and BANKNIFTY's own daily trend, India VIX, NIFTY's intraday ADX and ATR%, and a **universe breadth** figure (the % of the Scanner Universe trending up minus the % trending down — TraderPilot's own honest approximation of advance/decline breadth, since real NSE-wide breadth has no free data source). From these, three independent reads are produced:

- **Direction:** Strong Bull Trend, Weak Bull Trend, Strong Bear Trend, Weak Bear Trend, or Range Bound.
- **Volatility:** High, Normal, or Low (from India VIX).
- **Day type:** Trend Day, Mean Reversion Day, or Undetermined.

A day can honestly be several of these at once (e.g. "Strong Bull Trend" + "Trend Day" + "Low Volatility"). Each carries its own plain-English reasoning, shown in the banner at the top of the Market Scanner. The regime also suggests which strategy tags fit today's conditions (favor) and which to be cautious with (caution) — reusing the same strategy-tag vocabulary the filters use.

This same regime read feeds a `market_context` evidence family in every individual stock's confluence score (see [Understanding Confidence vs Probability](#understanding-confidence-vs-probability)) — when a stock's own trend agrees with the broader regime, that counts as additional, capped evidence; when the regime is Range Bound, it contributes no directional evidence at all, since there's nothing for a single stock's trend to agree or disagree with.

## How stocks are scanned

Every scan iterates the current Scanner Universe (see [Scanner Universe vs. your Watchlist](#scanner) below), fetching data and running the *same full analysis engine* Trade Analysis uses (extended indicators, structure, patterns, confluence) — for every ticker, concurrently, via a thread pool of 10 workers.

## How rankings work

Results within a mode/filter combination sort purely by descending score — there is no separate ranking algorithm beyond the score itself.

## How filters work

Every filter corresponds to a strategy tag (see below). Selecting multiple filters requires a result to match *all* of them (AND logic), never any (OR).

## How strategy profiles (tags) work

| Tag | Condition |
|---|---|
| Trend Following | ADX ≥ 20 |
| Momentum | Trend Following, and fast/slow EMA aligned with the confluence-leaning direction |
| Pullback | Trend Following, and price within 1.5% of the fast EMA |
| Breakout | Latest structure event is a Break of Structure in the confluence direction, and volume ratio > 1.2× |
| Reversal | Latest structure event is a Change of Character |
| Mean Reversion | Bollinger %B outside [0, 1] |
| Low Risk | ATR as % of price ≤ 2% |
| High Volume | Relative volume or candle volume ratio ≥ 1.5× |
| Large / Mid / Small Cap | Market cap ≥ ₹20,000 Cr / ≥ ₹5,000 Cr / below |
| ETF | Ticker is in the curated ETF list |
| Index / Crypto | From the live asset-type classification |

## How scores are calculated

- **BUY/SELL verdict:** score = confidence, directly.
- **WAIT verdict:** score = `min(45, confidence × 0.5)` — deliberately capped under the "Neutral" band, because strong agreement that *nothing is happening* isn't an opportunity.
- **NO_TRADE verdict:** score = 0, always.
- **Long-Term mode** (no BUY/SELL/WAIT verdict at all): score = the ratio of thesis (supporting) points to total (thesis + risk) points, scaled to 0–100.

Score bands: ≥85 "Very Strong Setup," ≥75 "Strong Setup," ≥60 "Watchlist Candidate," ≥50 "Neutral," below 50 "Avoid."

## How confidence is calculated

See [Understanding Confidence vs Probability](#understanding-confidence-vs-probability) and [Every Indicator](#every-indicator) above — the same confluence engine that powers Trade Analysis powers every Scanner result.

## Why one stock ranks above another

Two stocks with the identical BUY verdict can score very differently because their *confidence* differs — how much of the wider, six-family evidence set agrees. A stock where momentum, trend, volume, and structure all independently point the same direction outranks one where the bare rule-engine trigger fired but other evidence (say, price still below its slow EMA) is pulling the other way. The per-family cap specifically prevents several *correlated* indicators from faking broad agreement.

## The Day-Level Recommendation

Separate from any single ticker's own verdict, the Market Scanner homepage also answers "should I even be looking for trades today?" as a single, prominent banner:

- **TRADE** — at least one result across the intraday and swing scans reaches 4 stars (Excellent) or 5 stars (Elite). The banner names the specific best-available setup and, when available, today's broader regime as supporting context.
- **NO_TRADE** — nothing in either scan reached Excellent or better. The banner states the best result that *was* found (so you can see exactly how close it came) and explains that standing aside is the disciplined choice today, not a failure of the scan.

A strong individual setup always wins — the day-level regime read is shown as *context* for the recommendation, never a veto on a result that already clears the star bar on its own merits. If every ticker in the universe fails to fetch (e.g. a rate-limited data source), the banner honestly reports that instead of guessing.

## Scanner Universe vs. your Watchlist

These are two separate, non-interchangeable lists:

- **Your personal watchlist ("Default")** — what the Dashboard, Market Overview, and Watchlist pages show. You curate this yourself.
- **Scanner Universe** — a separate, larger, curated list (~164 tickers by default: NIFTY 50 in full, plus liquid subsets of NIFTY Next 50, NIFTY Midcap 100, and major ETFs) that the Market Scanner evaluates. Also user-editable, via the Scanner's own API.

Adding a ticker to one does not affect the other.

**Critical safety property:** scanning — even the entire universe, repeatedly — never writes anything to your paper-trading Journal. The Scanner's analysis path is structurally read-only (it doesn't even accept a database connection). Only Trade Analysis (or the CLI) can log a real signal.

---

# Risk Management

## Position sizing

Fixed-fractional sizing: `shares = min(floor(risk_budget ÷ stop_distance), floor(capital ÷ entry_price))`, where `risk_budget = capital × risk_pct`. If this comes out to 0, the app says so explicitly rather than rounding up to 1 share.

## Risk per trade

Set in **Settings** as `risk_pct_per_trade` (0.1%–5%, default 1%) — the fraction of capital you're willing to lose if a single trade's stop is hit.

## Daily loss limits

Set in **Settings** as `max_daily_loss_pct` (0.5%–20%, default 3%). The app sums today's realized R across closed trades; once the resulting loss % reaches this limit, it flags the breach and states explicitly that the disciplined action is to stop trading for the day.

**This limit is actually enforced, not just displayed.** Once your daily loss limit (or your max open trades limit) is reached, any new BUY/SELL trigger that fires afterward is **not** added to the Journal — the rule engine's conditions are still evaluated and fully explained, but the signal is deliberately not logged, and the explanation states exactly why ("daily loss limit reached" or "max open trades reached", with the specific numbers). This is the one place in the app where a configured limit changes what actually happens, rather than only what's displayed.

## Risk-reward ratio

Computed per target: `(target − entry) ÷ (entry − stop)` for a BUY (mirrored for a SELL). Shown for every target in the ladder, not just an aggregate figure.

## Stop-loss selection

Four candidates are computed:

1. **ATR stop** — 1.5× ATR beyond entry.
2. **Swing stop** — just beyond the last confirmed swing low/high.
3. **Support/Resistance stop** — the same stop the original journal's own stop/target logic computes.
4. **EMA stop** — just beyond the slow (50-period) EMA.

Any candidate on the wrong side of entry is discarded. Among the remaining candidates that clear a volatility-based "noise floor" (at least half an ATR from entry — anything tighter risks being stopped out by ordinary candle noise), the tightest one is recommended. If none clear the floor, the nearest is used anyway, explicitly flagged as such.

## Target calculation

Up to three targets, walked from the real support/resistance ladder in the trade's direction (a level closer than 0.25R to entry is skipped as too close to be meaningful). Once real structure runs out, remaining targets fall back to R-multiple projections (1.5R, 2.5R, 3.5R), explicitly flagged as non-structural.

## Breakeven

Once price has moved 1.0R in the trade's favor, the live stop automatically moves to the entry price — the trade can no longer become a loss, only a smaller win or a scratch. Executed automatically by the trade manager on real open trades.

## Scaling out

Once price has covered 50% of the distance from entry to the original target, 50% of the (paper) position is marked closed at the current price, while the remainder continues toward the original target. Also automated.

## Trade invalidation

Concrete, checkable statements distinct from the stop price itself — e.g., a close through the slow EMA, or a fresh Change of Character against the trade's direction. These describe when the *original idea* is no longer valid, even if the stop hasn't technically been hit yet.

## Trailing stop

Once a trade is past its breakeven trigger, a 2× ATR trailing distance applies.

## Open exposure and account guards

`max_open_trades` (Settings, 1–20, default 3) — flags when you're at your configured concurrent-trade limit.

---

# Journal

## Every field

**Machine-written (`signals` table):** timestamp, ticker, signal type (BUY/SELL), entry price, live stop price, the original (never-changing) stop price used for R calculation, the fixed target price, which rule conditions fired, the saved explanation text, status (OPEN/HIT_TARGET/HIT_STOP), and the outcome price/timestamp.

**Machine-written (`trade_events` table):** automated breakeven-move and scale-out events, each with its own timestamp, price, and explanation.

**User-written (`trade_notes` table):** free-text note, mistake tags, an emotion tag, a followed-plan yes/no, and a 1–5 rating.

## Every mistake tag

`chased_entry`, `ignored_stop`, `moved_stop_wider`, `oversized`, `counter_trend`, `no_plan`, `exited_early`, `revenge_trade`, `boredom_trade`, `ignored_no_trade`. This vocabulary is fixed — you cannot type an arbitrary tag, so the Analytics breakdown can aggregate honestly.

## Every emotion tag

`calm`, `confident`, `anxious`, `fomo`, `frustrated`, `bored`.

## How analytics are generated from the journal

Every closed, machine-written signal feeds the R-multiple calculation that underlies every Analytics statistic. Mistake tags attached via notes feed specifically the "by mistake tag" breakdown table — no other analytics computation reads note content.

## How to review mistakes

Open a closed trade's detail view, read its saved entry-time explanation alongside your own note, and be honest in your mistake tags — the Analytics "by mistake tag" table is only as useful as the honesty of what you tag.

---

# Analytics

All figures in R-multiples (never currency — there's no share-count data in the journal to convert with).

## Every graph

- **Equity curve** — running cumulative R over time, in the order trades closed. Rising = net profitable so far; falling = net losing.
- **R distribution histogram** — zero-aligned bins of every closed trade's realized R, showing the *shape* of your outcomes (many small losses with a few big wins looks very different from steady small wins with occasional big losses, even at an identical win rate).
- **Daily calendar heatmap** — per-day trade count and net R.

## Every metric

- **Win rate** — % of closed trades with positive R. *The app's own caveat:* alone, this doesn't tell the whole story — a 40%-win-rate system that wins big and loses small can still be profitable.
- **Net R** — sum of every closed trade's R.
- **Profit factor** — gross winning R ÷ gross losing R.
- **Expectancy (average R)** — net R ÷ number of closed trades. The single best "is this working" number.
- **Average win / loss R** — average size of winners and losers, separately.
- **Max drawdown** — largest peak-to-trough decline on the equity curve.
- **Sharpe ratio (per trade)** — mean R ÷ standard deviation of R, shown only once ≥20 closed trades exist, and explicitly labeled "not annualized."
- **Streaks** — longest winning/losing run, and the current one.

## Breakdown tables

- **By ticker** — reveals whether performance concentrates in a few names.
- **By signal type** — BUY vs. SELL, revealing directional asymmetry.
- **By rule condition** — which specific combination of trigger conditions tends to work.
- **By mistake tag** — the single most actionable table: net R and win rate for every mistake tag ever used, including an explicit "(no mistakes tagged)" bucket for direct comparison.

## Personal Coach

Below the breakdown tables, the Personal Coach analyzes your journal for recurring patterns and headlines the single most costly one:

- **Highest-impact pattern** — whichever pattern (auto-detected or self-tagged) has cost you the most net R is called out explicitly, by name, with the exact R impact and trade count. If nothing found is currently costing you R, it says so plainly rather than manufacturing a concern.
- **Counter-trend entries (auto-detected)** — the one pattern this app detects automatically rather than relying on your own tagging: it compares each closed trade's direction against the trend that was recorded at the moment it was logged (only available for trades logged after this feature shipped — older trades are honestly excluded, never guessed). Reports how many of your trades were entered against the prevailing trend and what that's cost you in R, compared to trades that went with the trend.
- **Is a tagged habit improving or worsening?** — for every mistake tag you've ever applied, compares your most recent 10 tagged trades' average R against the 10 before that, labeling the trend "improving," "worsening," or "steady." This answers a question the plain mistake-tag breakdown can't: not just "has this cost me R overall," but "am I getting better or worse at it lately."
- **Everything else stays honest self-report.** Patterns like "entering too early," "oversized positions," or "moved stop wider" have no reliable signal anywhere in the stored data to infer automatically (there's no position-size or post-entry price-excursion tracking in this journal) — the Coach reports on those exactly as you tagged them, never fabricating a detection that isn't really there.

## How to improve based on analytics

1. Start with the "by mistake tag" table. If one tag dominates your losing R, that's the single highest-leverage behavior to fix — no indicator change will help as much as not doing that thing.
2. Check expectancy, not just win rate. A lower win rate with a healthy average-win/average-loss ratio can still be a good system.
3. Use the equity curve's shape, not just its endpoint — a smooth climb and a volatile one with the same net R suggest very different levels of consistency.
4. Use the "by rule condition" and "by ticker" tables to notice if your edge is concentrated somewhere specific, and consider whether to lean into that or investigate why other conditions/tickers underperform.

---

# Beginner Guide

*Assume you've never traded before.*

## What even is this app?

A smart spreadsheet that watches stocks, does math on price and volume, and tells you "evidence currently leans toward this going up," "leans down," or "nothing worth watching right now." It writes down every time it thinks something's happening and later checks whether it would have worked — like keeping score in a practice game, except the game is fake money, so nothing real is ever at risk.

## Why "evidence," never "prediction"

Nobody can know for certain what a stock will do next — not this app, not a professional trader. What you *can* do is look at clues (is it trending? is unusual volume showing up? is it near a price where it's bounced before?) and see how many agree. More agreement is *stronger evidence*, not a guarantee.

## The core ideas, in plain language

- **Trend** — is the price climbing, falling, or wobbling sideways? If each dip is higher than the last, and each bump is higher than the last, that's an uptrend.
- **Volume** — how many shares changed hands. A price jump with barely any trading behind it doesn't mean much; the same jump with heavy trading is a real move.
- **Support** — a price a stock has bounced *up* off of before, like a floor. **Resistance** — a price it's bounced *down* off of before, like a ceiling.
- **Stop-loss** — the price where, if it's reached, you admit the idea was wrong and exit, so you don't lose more than planned. TraderPilot computes this for you and always says exactly why that number was chosen.
- **Target** — a realistic profit-taking price, based on a real ceiling the stock has hit before, not a guess.

## How to actually use it, step by step, on day one

1. Go through the intro tutorial fully — it's short and built for zero background.
2. Open the **Market Scanner** — a leaderboard ranked by how much evidence agrees on a direction. Higher score = more agreement, *not* "more likely to make money."
3. Click a card. Read the **"Explain Like I'm New"** box first — it answers what happened, why it matters, what you'd do, and what would prove the idea wrong.
4. Read the **"Learn"** box below it for a mini-FAQ on the specific concepts this setup uses.
5. Notice the numbered checklist — a literal step-by-step "what to do if you were actually trading this."

## What to ignore at first

The dense indicator-matrix tables on the detail pages (that's for later); the Analytics page (meaningless with zero trades — come back once you have a handful).

## Common beginner mistakes and how the app tries to prevent them

- **Treating "confidence" as "chance of winning."** Repeated everywhere the number appears: confidence is evidence agreement, not a probability of profit.
- **Chasing a price that's already moved.** The trade-plan checklist's first step is always to wait for the entry zone, not to buy immediately.
- **Widening a stop after you're already losing.** This is a specific, trackable mistake tag (`moved_stop_wider`) so the Analytics can eventually show you what it's cost you.
- **Risking too much on one trade.** Position size is always computed for you from your actual capital and risk %, never left to guesswork.
- **Not knowing when an idea is proven wrong.** Every analysis includes explicit invalidations — concrete levels that, if crossed, mean the idea no longer holds. Read this section every time.
- **Over-trading in a choppy market.** The NO_TRADE verdict exists specifically to tell you "conditions here can't support a trade today" — when you see it, the disciplined move is to do nothing.

---

# Complete Example

A full worked example lives in the standalone document [FIRST_TRADE_WALKTHROUGH.md](FIRST_TRADE_WALKTHROUGH.md), tracing one hypothetical trade through: Scanner → candidate selected → Trade Analysis → entry → stop-loss → target → trade management → exit → Journal → Analytics, explaining every decision and every page visited along the way.

---

# Keyboard Shortcuts

TraderPilot AI has a small number of real, implemented keyboard shortcuts — this list is exhaustive; there is no global command palette or app-wide shortcut system.

| Context | Key | Action |
|---|---|---|
| Onboarding | → (Right Arrow) | Next step |
| Onboarding | ← (Left Arrow) | Previous step |
| Onboarding | Enter | Finish onboarding (on the final step) |
| Onboarding | Esc | Skip / finish onboarding immediately |
| Symbol search (topbar) | ↓ / ↑ | Move through search results |
| Symbol search (topbar) | Enter | Select the highlighted result |
| Symbol search (topbar) | Esc | Close the search dropdown |
| Watchlist "add ticker" field | Enter | Submit the ticker |

---

# Troubleshooting

The full troubleshooting reference lives in [TROUBLESHOOTING.md](TROUBLESHOOTING.md), covering installation problems, server startup issues, rate limiting, stale data, journal questions, and settings validation errors. See also [FAQ.md](FAQ.md) for conceptual questions.

---

# Architecture

A full technical breakdown — frontend, backend, database, market data provider, trading engine, risk engine, journal, caching, refresh logic, API, and folder structure — lives in the standalone [ARCHITECTURE.md](ARCHITECTURE.md) document.

---

# Help Integration (inside the app)

TraderPilot AI includes a built-in **Help & Documentation** page, reachable from the sidebar ("Help"). It provides:

- **Search** across all in-app help content.
- **Categories** — Getting Started, Platform Tour, Trading Workflow, Every Indicator, Scanner, Risk Management, Journal & Analytics, Troubleshooting, FAQ, and Glossary.
- **Feature guides** — condensed, in-app versions of this guide's key sections.
- **A link to replay the interactive onboarding walkthrough** at any time.
- **The full trading-terminology glossary** and a **troubleshooting** reference.

This means a user never has to leave the running application to find an answer — the same material documented across `/docs` is also reachable live, in-app, in a searchable form.
