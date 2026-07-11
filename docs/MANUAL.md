# TraderPilot AI — Complete Technical & User Manual

*Version: reflects the codebase as of this document's generation. TraderPilot AI is a local-first, deterministic (non-LLM) trading analysis and education tool for NSE (Indian stock market) instruments.*

---

## Table of Contents

1. Executive Summary
2. Complete Feature List
3. Complete User Journey
4. Page-by-Page Documentation
5. Trading Engine
6. Market Data
7. Trade Workflow
8. Every Indicator
9. Pattern Recognition
10. Risk Management
11. Scanner
12. Analytics
13. Journal
14. Settings
15. Technical Architecture
16. Limitations
17. Future Roadmap
18. Beginner Guide
19. Complete Example
20. Explain Like I'm 18

---

# 1. Executive Summary

## What this application is

TraderPilot AI is a **local-only desktop web application** for learning and practicing disciplined, rule-based intraday and swing trading on the Indian stock market (NSE). It runs entirely on the user's own machine — a Python FastAPI backend on `127.0.0.1:5057` serving a React single-page application — with no cloud services, no external database, no user accounts, and no telemetry of any kind.

At its core, TraderPilot AI does five things:

1. **Fetches** free, ~15–20 minute delayed market data from Yahoo Finance (via the `yfinance` Python library) for NSE stocks, ETFs, and the NIFTY 50 index.
2. **Computes** a large, fixed set of technical indicators, market-structure features (support/resistance, swing highs/lows, break-of-structure, liquidity zones, order blocks, fair value gaps, supply/demand zones), and pattern detections (candlestick and chart patterns) — all using textbook, hand-verifiable mathematical formulas.
3. **Evaluates** an explicit, unchanging rule engine (`signals/rules.py`) that decides BUY, SELL, or WAIT for each candle, and layers a broader "confluence" scoring system on top that expresses *how much of the computed evidence agrees* with that decision (a "confidence" score).
4. **Journals** every fired signal to a local SQLite database, then manages the resulting "paper trade" candle-by-candle — moving stops to breakeven, recommending partial profit-taking, and closing on stop or target — so a user can see, after the fact, whether the rule engine's decisions would have worked.
5. **Explains** every single number and decision in plain English, tied explicitly to the computed value that produced it, so a complete beginner can follow the reasoning without prior trading knowledge.

There is a command-line interface (`cli.py`) that predates the web UI and still works identically — `python cli.py report` — and a full-featured web dashboard (FastAPI + React) that is a read-mostly presentation layer on top of the exact same underlying logic. Both interfaces call into the same shared orchestration module (`pipeline.py`), so there is never a risk of the CLI and the dashboard disagreeing about what a signal means.

## What problem it solves

Most retail traders learning technical analysis have no reliable way to know whether the "rules" they've read about in books or videos (RSI crossovers, moving average crossovers, breakout patterns, and so on) actually produce a sensible edge on the specific instruments they intend to trade, without either (a) risking real money to find out, or (b) paying for a subscription-based charting/backtesting platform. TraderPilot AI solves this by:

- Implementing a **transparent, auditable, deterministic** rule engine — every single number displayed can be traced back through the code to a formula, with no hidden weighting, no machine learning, and no black-box scoring.
- **Logging every signal automatically** to a local paper-trading journal the moment it fires, and tracking that paper trade through to its stop or target outcome — so the user builds a real, falsifiable track record of "what would have happened" over time.
- **Explaining every decision in plain English**, with a built-in glossary, so a user is learning *why* a signal fired (or didn't), not just seeing a colored arrow.
- Running entirely for free, entirely locally, with no signup and no ongoing cost.

## Who it is designed for

- **Retail traders in India** who trade or want to trade NSE-listed equities and want to test rule-based decision-making before committing real capital.
- **Beginners with zero trading background** — the application's "Explain Like I'm New" and "Learn" features, onboarding flow, and glossary are explicitly designed to teach concepts (trend, support/resistance, RSI, stop-loss placement, position sizing) from first principles.
- **Intermediate traders** who want a disciplined, rule-following co-pilot to keep them honest (the Journal's mistake-tagging and Analytics' win-rate/R-multiple tracking are aimed squarely at combating impulsive, undisciplined trading).
- **Developers** who want a fully transparent, locally-run, open example of how to build a technical-analysis engine without an LLM or cloud dependency.

It is explicitly **not** designed for institutional traders, algorithmic/high-frequency traders, options traders, or anyone needing real-time (sub-minute) data or automated order execution.

## What it does NOT do

This list is deliberately blunt, because the application's own design philosophy insists on never overstating its capability:

- It **never places, modifies, or cancels a real trade**. There is no broker integration anywhere in the codebase. "Trades" are rows in a local SQLite table (`signals`), nothing more.
- It **never guarantees, predicts, or promises profit**. Every confidence score, every scanner ranking, and every piece of generated narrative text is required (as a matter of code review discipline enforced throughout the project) to use language like "evidence favors buyers" or "this setup meets your selected rules" — never "this will go up" or "this trade will work."
- It does **not use a large language model or any generative AI**. All "AI reasoning" is deterministic template-filling over pre-computed numeric values (see Section 5 and 20 for exactly how this works). This is a specific, deliberate architectural choice, not an oversight.
- It does **not use real-time data**. Yahoo Finance's free, keyless endpoint is 15–20 minutes delayed.
- It does **not support options, futures (beyond what Yahoo happens to return in symbol search), or leveraged instruments** in any specialized way — the indicator/signal engine treats every symbol as a plain price series.
- It does **not have user accounts, multi-user support, or any server-side state beyond the single local SQLite file**.
- It does **not send any data anywhere**. The only network traffic the application ever generates is outbound HTTPS requests to Yahoo Finance for market data.

## Why the architecture was chosen

Several architectural decisions recur throughout the codebase and are worth explaining up front, because they explain almost every other design choice documented in this manual:

- **"Never rewrite the trading engine."** As the application grew from a simple CLI tool into a full web platform with a dashboard, extended indicators, market structure detection, a scanner, and a market-data-provider abstraction, the original CLI's core modules (`indicators/`, `signals/`, `journal/`, `structure/`, `data/fetch.py`, `pipeline.py`) were **never modified**. Every new capability was built in new, additive packages (`indicators_ext/`, `structure_ext/`, `patterns/`, `analysis/`, `risk/`, `analytics/`, `scanner/`, `market_data/`, `userdata/`, `server/`) that *import and reuse* the original modules rather than duplicating or replacing their logic. This means `python cli.py report` produces byte-for-byte identical output today to what it produced before any of the web dashboard, scanner, or market-data-provider work began — verified after every single change throughout the project's history.
- **"Never hallucinate."** Every number shown to the user — every indicator value, every pattern detection, every sentence of explanatory narrative — must be traceable to an actual computed value. The confluence engine's `Evidence` objects are built *with* their sentences pre-filled at the moment the underlying value is read, structurally preventing a sentence from existing without a number behind it.
- **Zero cloud, zero cost, zero telemetry.** The whole system binds only to `127.0.0.1`, uses only free/keyless data sources, and has no analytics, crash reporting, or usage tracking of any kind.
- **The scanner must never corrupt the paper-trading journal.** When the Market Scanner module was added — which evaluates ~164 tickers per scan cycle, far more than a user's deliberately curated watchlist — a dedicated read-only analysis path (`scanner/snapshot.py`) was built that structurally cannot write to the journal (it doesn't even accept a database connection as a parameter). This was verified live, repeatedly, during development: full concurrent scans of the entire universe leave the journal completely untouched.
- **Reuse over rebuild, everywhere.** When new capability was needed, the default was always to find and reuse an existing function, dataclass, or cache primitive rather than write a parallel implementation. Examples appear throughout this manual: the market scanner's "swing mode" reuses the *exact same* confluence analysis pipeline as intraday mode, just fed a different interval/period; the beginner-explanation glossary reuses the original CLI's `GLOSSARY` dictionary rather than duplicating definitions; the "Scanner Universe" is implemented as just another row in the existing multi-watchlist system, not a new concept.

---

# 2. Complete Feature List

Features are grouped by the module/subsystem that implements them. For each feature: Purpose, Inputs, Outputs, Internal logic, Dependencies, Limitations.

## 2.1 Data Fetching & Market Data Layer

### Feature: OHLCV candle fetching
- **Purpose:** Pull Open/High/Low/Close/Volume price history for any supported ticker.
- **Inputs:** ticker symbol (e.g. `RELIANCE.NS`, `^NSEI`), interval (`1m`/`2m`/`5m`/`15m`/`30m`/`90m`/`60m`/`1h`/`1d`/`1wk`/`1mo`), period (how far back, e.g. `60d`, `2y`).
- **Outputs:** a pandas DataFrame indexed by timestamp (tz-aware, IST) with columns `Open, High, Low, Close, Volume, session_date`.
- **Internal logic:** `data/fetch.py`'s `fetch_ohlcv()` first checks the requested period against Yahoo's documented per-interval history limits (`MAX_INTRADAY_PERIOD_DAYS`) *before* making any network call, raising a specific `FetchError` if violated rather than letting Yahoo silently return nothing. It then calls `yfinance.Ticker(ticker).history(...)`, drops the irrelevant Dividends/Stock Splits columns, and tags every row with its `session_date` (used to reset VWAP daily).
- **Dependencies:** `yfinance` package, live network access to Yahoo Finance.
- **Limitations:** 15–20 minute delay; intraday intervals under 1 hour capped at 60 days of history (1-minute candles capped at 7 days); a bad ticker or network failure raises an explicit, user-visible error rather than silently returning stale data.

### Feature: MarketDataProvider abstraction
- **Purpose:** Decouple every consumer of market data from the specific vendor (Yahoo) so a future provider (a broker API, a paid vendor) could be swapped in without touching any analysis code.
- **Inputs:** N/A (this is an architectural interface, not a user-facing feature).
- **Outputs:** N/A.
- **Internal logic:** `market_data/provider.py` defines an abstract base class `MarketDataProvider` with five methods: `get_history()`, `get_quote()`, `get_metadata()`, `search_symbol()`, `get_watchlist()`. `market_data/providers/yahoo.py`'s `YahooProvider` is the only implementation shipped. `market_data/registry.py`'s `get_provider()` returns a singleton instance chosen by `config.MARKET_DATA_PROVIDER` (currently always `"yahoo"`).
- **Dependencies:** `data/fetch.py` (delegated to for `get_history`), `yfinance`'s `Ticker.fast_info` and `Search` classes.
- **Limitations:** **Deliberately NOT used by `cli.py`/`pipeline.py`** — the original CLI and its core paper-trading path keep a direct, hardwired connection to `data/fetch.py`, always Yahoo, regardless of this setting. This preserves the CLI's "always free, zero config" guarantee: if a future paid provider were configured for the dashboard, the CLI would never accidentally require an API key.

### Feature: Candle-boundary-aware caching
- **Purpose:** Avoid re-fetching market data more often than a new candle could possibly exist, while still feeling responsive.
- **Inputs:** ticker, interval, a compute function that performs the actual fetch.
- **Outputs:** a cached or freshly-fetched DataFrame.
- **Internal logic:** `market_data/cache.py`'s `CandleCache` computes (via `market_data/session.py`'s `next_candle_close()`) exactly when the next candle for a given interval *should* close, given NSE's 09:15–15:30 IST trading session. It only re-fetches once wall-clock time has passed that computed close time plus a small publish-lag buffer (10 seconds by default). Outside market hours, nothing re-fetches at all — the cache correctly waits for the next session's opening candle.
- **Dependencies:** `market_data/session.py`.
- **Limitations:** No exchange holiday calendar — a holiday is treated as a trading day, so the cache may wait for a candle that never arrives (the safe failure mode: stale-but-correct cached data is served, not an incorrect fetch).

### Feature: Quote lookups (price, change %, market cap, asset type)
- **Purpose:** Cheap, single-value price/metadata reads (used by the scanner for tagging, not for chart data).
- **Inputs:** ticker symbol.
- **Outputs:** a `Quote` object: `{symbol, price, change_pct, currency, as_of, market_cap, asset_type}`.
- **Internal logic:** `YahooProvider.get_quote()` reads `yfinance.Ticker(symbol).fast_info` (a lightweight endpoint), computing `change_pct` from `lastPrice` vs `previousClose`.
- **Dependencies:** `yfinance` fast_info.
- **Limitations:** `fast_info`'s `quoteType` field unreliably reports most ETFs as `EQUITY` rather than `ETF` (a confirmed Yahoo quirk) — the scanner supplements this with its own curated ETF list for that specific case.

### Feature: Symbol metadata lookup
- **Purpose:** Full descriptive info (name, exchange, asset type) for one already-known symbol.
- **Inputs:** ticker symbol.
- **Outputs:** a `SymbolInfo` object: `{symbol, name, exchange, asset_type, currency, country, recent_price}`.
- **Internal logic:** Reuses `search_symbol()` internally (Yahoo's `.info` endpoint is deliberately avoided as too slow/heavy) and picks the exact-match result.
- **Dependencies:** Symbol search (below).
- **Limitations:** `currency`, `country`, and `recent_price` are always `None` from search results — Yahoo's search payload doesn't include them, and the app never guesses.

### Feature: Global symbol search
- **Purpose:** Fuzzy search across equities, ETFs, indices, crypto, and futures by ticker or company name.
- **Inputs:** free-text query (e.g. "reliance", "nifty", "bitcoin"), result limit.
- **Outputs:** a list of `SymbolInfo` objects.
- **Internal logic:** Calls `yfinance.Search(query, enable_fuzzy_query=True)`, which hits Yahoo's free, keyless `/v1/finance/search` endpoint (server-side fuzzy/typo-tolerant matching). Maps each result's raw `quoteType` string to the app's internal `AssetType` enum via `asset_type_from_quote_type()`.
- **Dependencies:** `yfinance.Search`.
- **Limitations:** Search ranking is entirely Yahoo's own relevance score — the app never re-ranks to prefer NSE listings, so a US ADR or a different exchange's listing of the same company can outrank the intended NSE stock.

## 2.2 Indicators (Original CLI Set)

The five original indicators (`indicators/`), computed for every watchlist ticker on every CLI report and dashboard analysis:

- **RSI** (Relative Strength Index) — `indicators/rsi.py`
- **MACD** (Moving Average Convergence Divergence) — `indicators/macd.py`
- **SMA** (Simple Moving Average) — `indicators/moving_average.py`
- **VWAP** (Volume Weighted Average Price) — `indicators/vwap.py`
- **Volume ratio** — `indicators/volume.py`

Full mathematical detail for each is in Section 8.

## 2.3 Extended Indicators

18 additional indicators (`indicators_ext/`), computed for every ticker analyzed through the web dashboard (not the CLI): EMA (fast/slow), ATR, ADX (+DI/-DI), OBV, Bollinger Bands, Keltner Channels, Donchian Channels, Ichimoku Cloud, Stochastic RSI, CCI, MFI, Pivot Points, Supertrend, Parabolic SAR, realized volatility / ATR%, gap analysis, relative volume, volume profile. Full detail in Section 8.

## 2.4 Market Structure

- **Trend classification** (`structure/swings.py`) — uptrend/downtrend/range from swing high/low sequences.
- **Support/resistance levels** (`structure/levels.py`) — nearest confirmed swing highs/lows to current price.
- **Swing point labeling** (`structure_ext/swing_points.py`) — HH/HL/LH/LL classification of every confirmed swing.
- **Break of Structure / Change of Character** (`structure_ext/bos_choch.py`) — trend-continuation vs. trend-reversal structural events.
- **Liquidity zones** (`structure_ext/liquidity.py`) — clusters of equal/near-equal swing highs or lows.
- **Order blocks** (`structure_ext/order_blocks.py`) — rule-based "last opposite candle before an impulsive move."
- **Fair value gaps** (`structure_ext/fvg.py`) — three-candle price imbalances.
- **Supply/demand zones** (`structure_ext/zones.py`) — price bands around swing extremes.
- **Trendlines & channels** (`structure_ext/trendlines.py`) — least-squares fitted lines through recent swings.

Full detail in Section 5 and 9.

## 2.5 Pattern Recognition

- **9 candlestick patterns**: doji, hammer, shooting star, bullish/bearish engulfing, bullish/bearish harami, morning star, evening star, three white soldiers, three black crows.
- **11 chart patterns**: double top, double bottom, head and shoulders, inverse head and shoulders, ascending triangle, descending triangle, symmetrical triangle, rectangle, bull flag, bear flag, cup and handle.

Full detail in Section 9.

## 2.6 Signal Engine & Confluence Scoring

- **Rule-based BUY/SELL/WAIT trigger** (`signals/rules.py`) — the single, unchanging, four-condition rule engine that is the *only* thing that ever writes a signal to the journal.
- **Confluence scoring** (`analysis/confluence.py`) — 24+ pieces of evidence collected across 6 families (momentum, trend, volume, volatility, structure, patterns), family-capped, producing a 0–100 confidence score.
- **Verdict escalation to NO TRADE** — when the market is genuinely untradeable (choppy + dead volume), the confluence engine can override a plain WAIT with an explicit NO_TRADE verdict, explained.
- **Deterministic narrative generation** (`analysis/narrative.py`) — reasons/counter-arguments/neutral observations, sorted by evidence weight, composed purely from pre-built Evidence sentences.

Full detail in Section 5.

## 2.7 Risk Management & Trade Planning

- **Position sizing** (`risk/position.py`) — fixed-fractional sizing from capital, risk %, and stop distance.
- **Daily loss guard** (`risk/position.py`) — tracks today's realized R and flags when the configured daily loss limit is breached.
- **Open exposure guard** (`risk/position.py`) — flags when the configured max concurrent open trades is reached.
- **Stop-loss engine** (`risk/stops.py`) — computes 4 stop candidates (ATR, swing, support/resistance, EMA) and recommends the tightest one beyond the noise floor.
- **Target ladder** (`analysis/trade_plan.py`) — up to 3 targets from real resistance/support structure, falling back to R-multiple projections only when structure runs out (explicitly flagged as such).
- **Expected holding time** (`analysis/trade_plan.py`) — ATR-pace estimate of candles-to-target, explicitly labeled "a pace estimate, not a promise of arrival."
- **In-trade management plan** (`risk/management.py`) — breakeven trigger, scale-out trigger, trailing-stop distance, all mirroring the same thresholds the journal's automated trade manager actually acts on.
- **In-trade automated management** (`journal/trade_manager.py`) — the ONLY module that actually moves a live paper trade's stop, scales it out, or closes it, evaluated on every new candle.

Full detail in Section 10.

## 2.8 Journal (Paper Trading Log)

- **Automatic signal logging** — every fired BUY/SELL writes a row to the `signals` table, idempotently (never double-logs the same candle).
- **Automatic outcome tracking** (`journal/evaluator.py`) — walks each open trade's subsequent candles, closing it on stop or target hit.
- **Automated in-trade actions** (`journal/trade_manager.py`) — breakeven moves and partial scale-outs, logged to a separate `trade_events` table.
- **R-multiple computation** (`pipeline.py`'s `compute_r_multiple()`) — display-only computation of a closed trade's result relative to its initial risk.
- **User trade notes** (`userdata/store.py`) — free-text notes, mistake tags (from a fixed 10-item vocabulary), emotion tags (6-item vocabulary), a "followed plan" boolean, and a 1–5 self-rating, attachable to any trade.

Full detail in Section 13.

## 2.9 Analytics

- **Summary statistics** (`analytics/metrics.py`) — win rate, net R, average R, average win/loss R, profit factor, expectancy, per-trade Sharpe ratio (only shown with ≥20 closed trades), max drawdown, best/worst R, win/loss streaks.
- **Equity curve** (`analytics/equity.py`) — cumulative R over time, in outcome order.
- **R distribution histogram** (`analytics/equity.py`) — zero-aligned bins of realized R.
- **Daily calendar** (`analytics/calendar.py`) — per-day trade count and net R.
- **Performance breakdowns** (`analytics/breakdown.py`) — by ticker, by signal direction (BUY/SELL), by which rule condition fired, and by mistake tag.

Full detail in Section 12.

## 2.10 Market Scanner

- **Curated 164-symbol default universe** (`scanner/universe_seed.py`) — NIFTY 50 (complete) + liquid subsets of NIFTY Next 50, NIFTY Midcap 100, and major NSE ETFs.
- **User-extensible universe** (`scanner/universe.py`) — add/remove any symbol via the exact same multi-watchlist mechanism as personal watchlists.
- **Read-only scan snapshot** (`scanner/snapshot.py`) — a journal-safe re-implementation of the fetch→indicators→rules→explain pipeline that structurally cannot write a trade.
- **Opportunity scoring** (`scanner/scoring.py`) — 0–100 score with five labeled bands (Very Strong Setup / Strong Setup / Watchlist Candidate / Neutral / Avoid).
- **Strategy tags** (`scanner/tags.py`) — 14 tags (Momentum, Breakout, Reversal, Pullback, Trend Following, Mean Reversion, Low Risk, High Volume, Large/Mid/Small Cap, ETF, Index, Crypto), each a boolean over already-computed values.
- **Three scan modes**: Intraday (15m, full confluence pipeline), Swing (daily, same pipeline), Long Term (daily thesis, separate from the BUY/SELL trigger).
- **Long-term investment thesis** (`scanner/long_term.py`) — accumulation zone, support/resistance, thesis points, risk factors, holding horizon, exit zones, position-scaling guidance.
- **Concurrent scanning** (`scanner/engine.py`) — `ThreadPoolExecutor`-based, 10 workers by default, with candle-boundary-aware and quote-level caching.
- **Beginner explanation layer** (`scanner/beginner.py`) — "Explain Like I'm New" (4-question format), an 8-step trade-plan checklist, and "Learn" Q&A cards, per scanned ticker.
- **Filter composition** (`scanner/filters.py`) — AND-semantics combination of any strategy tags.
- **Dashboard aggregation endpoint** — Top Intraday/Swing/Long-Term Opportunities, Most Active, Highest Relative Volume, Recent Breakouts, Potential Reversals — computed from just 3 underlying scans, not 7.

Full detail in Section 11.

## 2.11 Frontend / UI Features

- **Global symbol search** (⌘K-style) in the topbar, navigable to any ticker's analysis page.
- **8-step animated onboarding** flow, shown once on first launch, replayable from Settings.
- **Dark-only glass-morphism design system** with animated canvas background (gradient mesh, floating orbs, grid, noise, pointer-tracked lighting).
- **Candlestick chart** (lightweight-charts) with VWAP/SMA overlays, support/resistance lines, entry/stop/target lines.
- **Stale-while-revalidate query layer** with visibility-aware polling (pauses when the browser tab is hidden).
- **NSE market-hours status pill**, computed client-side from the same session rules the backend cache uses.
- **Multi-watchlist management UI** — create/rename/delete lists, add/remove/pin/reorder items (backend fully built; a dedicated multi-list management page was not built as a separate UI screen — see Section 16).
- **Responsive skeleton loading states everywhere** — the application is designed to never show a blank screen.

---

# 3. Complete User Journey

This section walks through the application from the very first launch, in the exact order a new user would experience it.

## Step 0: Starting the application

The user runs `python -m server.main` from the project root (or, when built for production, opens `dashboard/frontend/dist/` served by the same FastAPI process). The server binds to `127.0.0.1:5057` only — it is never reachable from another machine. The user opens `http://127.0.0.1:5057` in a browser.

## Step 1: First load — the Onboarding Gate

On every page load, `App.jsx`'s `OnboardingGate` component checks two things in order: a `localStorage` flag (`tp_onboarded`) for instant boot, and, if that's absent, a call to `GET /api/v1/settings` to check the durable `onboarding_complete` flag stored in the local SQLite database. If onboarding has never been completed, the user is redirected to `/onboarding` regardless of what URL they tried to visit.

## Step 2: The Onboarding flow (8 steps)

A full-screen glass card with an animated SVG illustration for each step, progress dots, keyboard/click navigation, and a Skip button always available:

1. **Select a ticker** — explains NSE `.NS` ticker symbols and why the NIFTY index never gets a trade signal (no traded volume to evaluate).
2. **Choose a timeframe** — explains the default 15-minute candle and Yahoo's history limits per interval.
3. **Run the analysis** — an animated pipeline diagram (fetch → indicators → structure → patterns → rules → explanation), stressing that everything is computed, nothing invented.
4. **Read the confidence** — an animated gauge, explicitly teaching "confidence = evidence agreement, NOT probability of profit."
5. **Review the stop loss** — illustrates the four stop-loss candidates (ATR, swing, support, EMA) and how the recommended one is chosen.
6. **Review the risk** — an interactive mini position-size calculator (capital × risk % ÷ stop distance).
7. **Track the trade** — an animated open-trade card showing breakeven moves and scale-outs.
8. **Journal the outcome** — shows how outcomes get logged and how mistake tags feed analytics.

The final card carries the standing disclaimer: *"Paper analysis only. Free data, delayed ~15-20 minutes. TraderPilot AI never executes trades and never guarantees or predicts profits. Not financial advice."* Completing (or skipping) onboarding sets `onboarding_complete: true` in the settings table and the `tp_onboarded` flag in `localStorage`.

## Step 3: Landing on the Market Scanner

The user arrives at `/` — the **Market Scanner**, the application's landing page. This immediately begins fetching `GET /api/v1/scanner/dashboard`, which triggers three concurrent full-universe scans (intraday, swing, long-term) across the ~164-symbol default universe. While this runs (which can take anywhere from under a second, if cached, to well over a minute on a cold start with a large universe), every section of the page shows skeleton-loading placeholder cards — never a blank screen. As each section resolves, real opportunity cards populate: Top Intraday Opportunities, Top Swing Opportunities, Top Long-Term Opportunities, Most Active Stocks, Highest Relative Volume, Recent Breakouts, and Potential Reversals.

Below the curated sections is a "Browse the full universe" panel: a mode switch (Intraday / Swing / Long Term) and a row of strategy-filter chips (Momentum, Breakout, Reversal, Pullback, Trend Following, Mean Reversion, Low Risk, High Volume, Large/Mid/Small Cap, ETF, Index, Crypto) that combine with AND logic.

## Step 4: Clicking into a card

Every `OpportunityCard` is a link to `/scanner/{ticker}?mode={mode}`. For intraday/swing modes, this loads the **Scanner Detail** page: a candlestick chart, a confidence gauge with the score and verdict, a full trade plan (entry/stop/targets/RR/holding time), a reasoning panel (reasons/counter-arguments/invalidations, every line citing a computed value), an "Explain Like I'm New" card answering the four required questions, a trade-plan checklist, and a "Learn" Q&A section. For long-term mode, the page instead shows an accumulation zone, investment thesis, risk factors, potential exit zones, and suggested position-scaling guidance.

## Step 5: Exploring the rest of the app via the sidebar

The left sidebar (collapsible) lists, in order: Market Scanner, Dashboard, Market Overview, Watchlist, Trade Analysis, Journal, Analytics, Settings, Help.

- **Dashboard** (moved off the root route when the Scanner became the landing page) shows the NIFTY index backdrop, a compact signal grid for the user's actual Default watchlist, open paper trades, account-level risk-guard status, and headline win-rate/net-R stats.
- **Market Overview** shows a larger NIFTY chart plus a heat-map style grid of the watchlist's session performance.
- **Watchlist** lets the user add/remove/reorder tickers in their personal (Default) watchlist, distinct from the Scanner's own universe.
- **Trade Analysis** is the single-ticker deep-dive page — identical in spirit to the Scanner Detail page but reading from `/api/v1/analysis/{ticker}`, the CLI's own always-15-minute, journal-writing analysis path.
- **Journal** lists open and closed paper trades, with a detail drawer for reviewing/annotating any trade.
- **Analytics** shows the full performance-statistics suite.
- **Settings** lets the user configure capital, risk %, daily loss limit, max open trades, refresh cadence, and replay onboarding.
- **Help** is a static glossary and limitations page.

## Step 6: The global search bar

Present in the topbar on every non-onboarding page: a debounced, fuzzy symbol search (`⌘K`-style placeholder text) that calls `GET /api/v1/symbols/search`. Selecting a result navigates directly to `/analysis/{ticker}` and records the ticker in "recently viewed" — this is the one mechanism that lets a user jump to *any* tradable symbol, not just their curated watchlist or the scanner universe.

## Step 7: Ongoing use

Once past first-run, the typical loop is: open the app (lands on Market Scanner) → scan for opportunities or check the existing watchlist → click into a candidate → read the full analysis and beginner explanation → (if a real BUY/SELL signal has actually fired on the watchlist, not just the scanner) the trade is already logged in the Journal automatically → manage/monitor via Dashboard and Journal as the session progresses → review outcomes and tag mistakes in the Journal after they close → periodically check Analytics for the emerging track record.

---

# 4. Page-by-Page Documentation

For every page: Purpose, Widgets/Charts/Buttons, Actions, API calls, what updates live, what is cached, and how data flows.

## 4.1 Onboarding (`/onboarding`)

- **Purpose:** First-run education; explains the eight core concepts before the user sees any real data.
- **Widgets:** 8 animated SVG illustrations (pure CSS/SVG + Framer Motion, no external images), progress-dot navigation, Skip/Back/Next buttons.
- **Actions:** Next / Back / jump to any step via dots / Skip (all end in the same place: mark onboarding complete and navigate to `/`).
- **API calls:** `PUT /api/v1/settings` with `{onboarding_complete: true}` on completion or skip.
- **Live updates:** None — this page has no live/polled data.
- **Cached:** N/A.
- **Data flow:** Purely local component state until the final completion call.

## 4.2 Market Scanner (`/`)

- **Purpose:** The landing page; continuously ranks the configured universe by evidence quality across three timeframes.
- **Widgets:** 7 horizontally-scrollable rows of `OpportunityCard`s (Top Intraday, Top Swing, Top Long-Term, Most Active, Highest Relative Volume, Recent Breakouts, Potential Reversals); a "Browse the full universe" panel with a 3-way mode switch and a `FilterBar` of composable strategy-tag chips; a freshness badge; a manual "Rescan" button.
- **Charts:** None directly (cards show numeric fields, not charts).
- **Buttons:** Rescan (forces a fresh dashboard scan), mode-switch buttons (Intraday/Swing/Long Term), filter-chip toggle buttons.
- **API calls:** `GET /api/v1/scanner/dashboard` (the 7 curated sections, one combined call), `GET /api/v1/scanner/filters` (available filter names), `GET /api/v1/scanner/{mode}?filters=...` (the full-universe browse panel, refetched whenever the mode or filter selection changes).
- **What updates live:** The dashboard scan polls every 90 seconds (`refreshMs: 90_000`) with a 60-second staleness threshold; the browse panel polls independently on the same 90-second cadence, keyed by its own mode+filter combination so switching modes doesn't reuse stale data.
- **What is cached:** Client-side: the query layer caches each distinct query key (dashboard, and one per mode+filter combination visited) for its TTL. Server-side: `market_data.cache.CandleCache` (candle-boundary-aware, shared across all scan requests) and a 6-hour `TTLCache` for Quote lookups (market cap / asset type).
- **Data flow:** Card click → `/scanner/{ticker}?mode={mode}` (client-side route, no full reload) → Scanner Detail page.

## 4.3 Scanner Detail (`/scanner/:ticker`)

- **Purpose:** Full single-ticker detail behind a scanner card click, for all three modes.
- **Widgets (intraday/swing):** candlestick chart (`ChartPanel`) with VWAP/SMA/support-resistance/entry-stop-target overlays, a confidence gauge + score + verdict card, a trade-plan card (entry/stop/targets/RR/holding time), a reasoning panel (reasons ✓ / counter-arguments ✗ / invalidations ⚠), an "Explain Like I'm New" card, a trade-plan checklist card, a "Learn" Q&A card, a mode switcher (Intraday/Swing/Long Term, all pointing at the same ticker).
- **Widgets (long-term):** current price + trend tag, accumulation zone, holding-horizon note, investment-thesis panel (supporting evidence ✓ / risk factors ⚠), potential exit-zones table, suggested position-scaling list.
- **API calls:** `GET /api/v1/scanner/{ticker}?mode={mode}` (the full analysis + scanner scoring + beginner content in one response); `GET /api/v1/candles/{ticker}?interval=...` for the chart (intraday/swing only).
- **What updates live:** Manual refresh button only (30-second TTL, no automatic polling on this page — it's a detail view, not a monitoring surface).
- **What is cached:** Server-side, the ticker-detail endpoint reuses the *exact same shared `CandleCache`* the scan orchestrator fills — clicking into a card that was just scanned does not trigger a duplicate live fetch.
- **Data flow:** Mode-switch links change the URL's `?mode=` query param, which re-triggers the detail query for the new mode against the same ticker.

## 4.4 Dashboard (`/dashboard`)

- **Purpose:** At-a-glance view of the user's own watchlist, open paper trades, and account risk status — the CLI's own always-15-minute analysis path, not the scanner.
- **Widgets:** NIFTY index hero card (price, trend), a grid of mini signal cards for each Default-watchlist ticker (price, session change %, verdict tag, sparkline), an open-paper-trades list, a risk-guards card (daily loss status, open-exposure status), win-rate and net-R stat tiles.
- **API calls:** `GET /api/v1/market/overview`, `GET /api/v1/journal/open`, `GET /api/v1/analytics/summary`, `GET /api/v1/risk/status`.
- **What updates live:** Overview polls every 60 seconds; open trades every 90 seconds.
- **What is cached:** `dashboard.cache.SnapshotCache` (60-second TTL by default, `DASHBOARD_REFRESH_SECONDS`), shared across all requests for the same ticker.
- **Data flow:** Ticker signal cards link to `/analysis/{ticker}` (Trade Analysis), not the scanner detail page.

## 4.5 Market Overview (`/market`)

- **Purpose:** A wider view of the NIFTY index plus a heat-strip of the whole watchlist by session change and relative volume.
- **Widgets:** A larger candlestick chart of `^NSEI`, a grid of heat-colored tiles (green/red intensity by session change %) each showing price, change %, verdict, RVOL, and a sparkline.
- **API calls:** `GET /api/v1/market/overview`, `GET /api/v1/candles/^NSEI?...` for the chart.
- **What updates live:** Same 45–90 second cadence as Dashboard's overview data.
- **What is cached:** Same `SnapshotCache` as Dashboard (they share the underlying cache since both call the same overview endpoint).

## 4.6 Watchlist (`/watchlist`)

- **Purpose:** Manage the user's personal (Default) watchlist — distinct from the Scanner's own universe.
- **Widgets:** An add-ticker input + button, a list of rows each showing ticker, price, change %, verdict tag, trend, sparkline, up/down reorder buttons, and a remove button.
- **API calls:** `GET /api/v1/watchlist`, `POST /api/v1/watchlist` (add), `DELETE /api/v1/watchlist/{ticker}` (remove), `PATCH /api/v1/watchlist/order` (reorder); `GET /api/v1/market/overview` for the live price/signal data shown per row.
- **What updates live:** Overview data on its normal poll cadence; the watchlist membership itself only refetches after a mutation.
- **What is cached:** The legacy flat `/api/v1/watchlist` endpoint is a thin wrapper over the "Default" list in the newer multi-watchlist backend — no separate cache of its own beyond the client query layer.
- **Note:** This is the CLI's own watchlist (`config.WATCHLIST`, migrated into a DB-backed "Default" list on first run). It is a *different* list from the Scanner's "Scanner Universe" — adding a ticker here does not add it to the scanner's universe, and vice versa.

## 4.7 Trade Analysis (`/analysis/:ticker`)

- **Purpose:** The original, core per-ticker deep-dive page — full confluence analysis at the CLI's fixed 15-minute interval, with journal-writing side effects.
- **Widgets:** Ticker picker (jumps between watchlist tickers), interval picker for the *chart display only* (5m/15m/60m/1d — note this only changes what the chart shows, not what interval the analysis itself runs at, which is always `config.INTERVAL` = 15m), candlestick chart with overlays, verdict card + confidence gauge, trade-plan card, reasoning panel, indicator matrix (every computed indicator's current value), structure & patterns panel, in-trade management plan panel, the raw plain-English explanation from `signals/explain.py`.
- **API calls:** `GET /api/v1/analysis/{ticker}` (full analysis — this is the call that can write a new signal to the journal if the rule engine fires), `GET /api/v1/candles/{ticker}?interval=...`.
- **What updates live:** Poll cadence is derived from the actual candle-close schedule for the selected chart interval (`lib/marketClock.js`'s `msUntilNextClose()`), not a flat timer — a 5-minute chart polls far more often than a 60-minute one.
- **What is cached:** Server-side `SnapshotCache` (60s); the analysis engine's own in-process enrichment memo, keyed by `(ticker, interval)`, which only recomputes when a genuinely new candle has closed.
- **Data flow:** Every visit records the ticker in "recently viewed" (`POST /api/v1/watchlist/recent/{ticker}`), regardless of how the user navigated there (search, a link, or direct URL) — this is the one funnel every entry point passes through.

## 4.8 Journal (`/journal`)

- **Purpose:** Review open and closed paper trades; attach notes and mistake tags.
- **Widgets:** Open-trades list (clickable rows), closed-trades history table (timestamp, ticker, side, entry, outcome, R-multiple), a trade-detail drawer with an event timeline and a notes editor (free text, mistake-tag chips, emotion dropdown, followed-plan yes/no, 1–5 star rating).
- **API calls:** `GET /api/v1/journal/open`, `GET /api/v1/journal/history`, `GET /api/v1/journal/trade/{id}`, `POST /api/v1/journal/trade/{id}/notes`.
- **What updates live:** Open trades poll every 90 seconds; history is refetched on navigation and after any note is saved.
- **What is cached:** No server-side cache — journal reads are cheap local SQLite queries.

## 4.9 Analytics (`/analytics`)

- **Purpose:** The full performance-statistics suite over the closed-trade history.
- **Widgets:** Stat tiles (win rate, net R, profit factor, avg R, max drawdown, Sharpe/trade, best/worst streak), an equity-curve SVG chart, an R-distribution histogram, a daily-calendar heatmap, three breakdown tables (by ticker, by rule condition, by mistake tag).
- **API calls:** `GET /api/v1/analytics/summary`, `/equity`, `/calendar`, `/distribution`, `/breakdown`.
- **What updates live:** 60-second TTL, no automatic polling (a static-analysis page).
- **What is cached:** Nothing server-side beyond normal SQLite query cost; client query layer TTL only.

## 4.10 Settings (`/settings`)

- **Purpose:** Configure account-level parameters used by the risk engine and refresh scheduling; replay onboarding.
- **Widgets:** Numeric inputs for capital, risk % per trade, max daily loss %, max open trades, refresh cadence (seconds); a "Replay onboarding" button.
- **API calls:** `GET /api/v1/settings`, `PUT /api/v1/settings`.
- **What updates live:** N/A — settings are read once and written on save.
- **Validation:** Every field is validated both client-side (HTML number inputs) and, authoritatively, server-side against a fixed whitelist (`userdata.store.SETTING_SPECS`) with type and range checks — an unknown key or an out-of-range value is rejected with a 422 error, never silently clamped or ignored.

## 4.11 Help (`/help`)

- **Purpose:** Static glossary, "how this works," and known-limitations reference.
- **Widgets:** Glossary term list (reused from `signals/explain.py`'s `GLOSSARY`), limitations list, disclaimer text.
- **API calls:** `GET /api/v1/meta/config` (for the disclaimer text and threshold values shown for reference).
- **What updates live:** Nothing — fully static content.

---

# 5. Trading Engine

This section explains, component by component, exactly how a signal, its confidence score, and its full trade plan are generated. This is the technical heart of the application.

## 5.1 The core pipeline (`pipeline.py`)

Every analysis — whether from the CLI, the Dashboard, or Trade Analysis — starts with `pipeline.get_ticker_snapshot(conn, ticker, glossary)`:

1. **Fetch**: `data/fetch.fetch_ohlcv(ticker)` pulls the latest OHLCV data at `config.INTERVAL` (15m) over `config.PERIOD` (60 days).
2. **Build base indicators**: `pipeline.build_indicators(df)` attaches RSI, SMA, VWAP, volume ratio, and MACD (line + signal), then **drops every row with any NaN value** — this is why a freshly-fetched dataset always has some initial candles trimmed off (the "warm-up" period each indicator needs before it produces a valid first value).
3. **Classify trend & levels**: `structure.swings.classify_trend(df)` and `structure.levels.nearest_levels(df, current_price)`.
4. **Evaluate open trades**: `journal.evaluator.evaluate_open_trades()` — checks any already-open paper trade against the new candles (see Section 10.7).
5. **Evaluate the rule engine**: `signals.rules.evaluate(df)` — the actual BUY/SELL/WAIT decision (Section 5.2).
6. **Explain**: `signals.explain.explain()` — builds the plain-English paragraph.
7. **Log**: if the rule fired BUY or SELL and this exact candle timestamp hasn't already been logged for this ticker, `journal.store.log_signal()` writes a new row to the `signals` table, with stop/target computed via `journal.stop_target.compute_stop_target()`.

This is the *only* function in the entire codebase that ever writes a new paper trade. The Market Scanner deliberately does **not** call this function — it uses a read-only equivalent (`scanner/snapshot.py`) that omits steps 4 and 7 entirely.

## 5.2 The rule engine (`signals/rules.py`) — the actual trigger

This is deliberately the simplest, most auditable piece of the entire application: plain boolean AND logic, no scoring, no weights.

**BUY fires when ALL four conditions hold on the current (most recent) candle:**
1. `rsi_cross_up` — RSI was ≤ 55 on the previous candle and is > 55 now (a *fresh* cross, not RSI merely sitting high).
2. `above_vwap` — Close > VWAP.
3. `volume_elevated` — this candle's volume ÷ its 20-candle rolling average > 1.2×.
4. `macd_bullish` — MACD line > its signal line.

**SELL is the exact mirror:** RSI crossing below 45 (from ≥ 45), Close < VWAP, the same elevated-volume check, MACD line < signal line.

If not all four conditions on either side hold, the result is **WAIT**. Structurally, BUY and SELL can never both fire on the same candle (above-VWAP and below-VWAP are mutually exclusive).

This exact rule engine, with these exact thresholds (`RSI_BULLISH_CROSS=55`, `RSI_BEARISH_CROSS=45`, `VOLUME_SPIKE_MULTIPLIER=1.2`), is what the CLI has always used and is what actually writes to the journal — regardless of anything the confluence engine (below) says.

## 5.3 The confluence engine (`analysis/confluence.py`) — confidence and context

The confluence engine runs *only* in the web dashboard/scanner (never in the plain CLI report), and it never overrides the rule engine's BUY/SELL/WAIT decision — it contextualizes it.

### Evidence collection

`collect_evidence()` reads the last candle's full set of extended indicators, structure, and pattern detections, and builds a list of typed `Evidence` objects. Each has: `id`, `family` (one of `momentum`, `trend`, `volume`, `volatility`, `structure`, `patterns`), `direction` (bull/bear/neutral), `weight`, `sentence` (already-composed, value-bound text), `value`. **A sentence physically cannot exist without a real number behind it** — the code reads the value first, and only if it's present does it build the corresponding Evidence object.

The 24 evidence sources checked (grouped by family):

- **Momentum**: RSI level, MACD line vs signal, Stochastic RSI %K vs %D, CCI extremes.
- **Trend**: swing-structure classification, EMA20/EMA50 cross or stack, ADX + directional index, Supertrend direction, Parabolic SAR direction, Ichimoku cloud position.
- **Volume**: candle volume ratio, session relative volume, OBV trend/divergence, MFI extremes.
- **Volatility**: Bollinger %B (stretched beyond bands), Bollinger bandwidth squeeze detection.
- **Structure**: most recent BoS/CHoCH event, VWAP position, daily pivot position, nearby unfilled fair value gap, fresh untested supply/demand zone, trendline channel direction, unfilled session gap.
- **Patterns**: every detected candlestick or chart pattern becomes one Evidence item (direction taken from the pattern's own bullish/bearish classification).

### Scoring with family caps

`score()` sums each family's evidence weight separately for the bull and bear side, then **caps each family's contribution at `CONFLUENCE_FAMILY_CAP` (2.0)** before summing across families. This is the mechanism that prevents six correlated momentum oscillators (RSI, MACD, Stochastic RSI, CCI all agreeing) from masquerading as six independent confirmations — they're capped as one family's worth of evidence.

### The verdict

- If the rule engine fired BUY or SELL, that verdict is used as-is. Confidence = (aligned-side capped score ÷ total capped score) × 100, rounded.
- If the rule engine returned WAIT, the confluence engine checks whether the market is *genuinely untradeable*: ADX below `ADX_CHOP_THRESHOLD` (20) **and** relative volume below `NO_TRADE_RVOL` (0.8). If both hold, the verdict is upgraded to **NO_TRADE**, with an explicit explanation. Otherwise it stays WAIT.
- Confidence bands: ≥70 = "high", ≥55 = "moderate", else "low" (independent of the 0–100 confidence number's exact value — these are just display labels for the raw number).

**The confidence score is evidence agreement, never a probability of profit.** This exact phrasing is embedded in the API response (`confidence_note`) and repeated throughout the UI and onboarding.

## 5.4 Narrative generation (`analysis/narrative.py`)

Purely mechanical text assembly: given the Confluence result, sorts its Evidence items by weight, splits them into "reasons" (evidence agreeing with the verdict's direction), "counter-arguments" (evidence disagreeing), and "neutral observations" (evidence that's neither). No new sentences are ever generated here — this module only sorts and selects sentences that were already built during evidence collection. This structurally guarantees the "never fabricate" rule: the renderer has no vocabulary of its own.

## 5.5 Trade planning (`analysis/trade_plan.py`)

- **Targets** (`build_targets()`): walks the real support/resistance ladder (`structure.levels.nearest_levels`, up to 3 levels) in the trade's direction. A level closer than 0.25R to entry is skipped (too close to be a meaningful target). Once real structure runs out, up to 3 targets total are filled with R-multiple projections (1.5R, 2.5R, 3.5R) — but these are explicitly flagged `structural: false` and their `basis` text says "no further structure on this side; flagged as non-structural."
- **Expected holding time** (`expected_holding_time()`): distance to the first target ÷ current ATR gives "candles to target at current pace," converted to hours using the actual interval. Explicitly worded "a pace estimate, not a promise of arrival."
- **Invalidations** (`invalidations()`): concrete, checkable statements — a close through the swing-based stop level, a close through the slow EMA, a fresh change-of-character event against the trade's direction, or shrinking volume on follow-through candles.

## 5.6 Risk & position sizing (`risk/`)

Covered in full in Section 10.

## 5.7 The audit trail (`analysis_snapshots` table)

Every full analysis run (from the web dashboard, Trade Analysis, or the scanner) writes a compact audit row — ticker, interval, candle timestamp, verdict, confidence, and a JSON payload of the key numbers — to `userdata.store`'s `analysis_snapshots` table, deduplicated per `(ticker, interval, candle_ts)`. This is read-only history; it is never used to make a decision, only to record what the engine said at the time.

---

# 6. Market Data

## Where data comes from

Exclusively Yahoo Finance, via the `yfinance` Python package, which scrapes/calls Yahoo's free, keyless public endpoints. No API key exists anywhere in the codebase. No other data vendor is integrated.

## How often it refreshes

Multiple layers, each described in detail elsewhere in this manual:
- **Server-side snapshot cache** (`dashboard.cache.SnapshotCache`): 60 seconds by default (`DASHBOARD_REFRESH_SECONDS`).
- **Server-side candle cache** (`market_data.cache.CandleCache`): candle-boundary-aware — only refreshes once the *actual* next candle for the selected interval should have closed (plus a 10-second publish-lag buffer), never on a flat timer.
- **Client-side polling**: derived from the same candle-close math (`lib/marketClock.js`), so a 5-minute chart polls far more aggressively than a 60-minute one, and nothing polls during closed-market hours until the next session's opening candle is due.
- **Scanner universe-level cache**: `SCANNER_RESULT_TTL_SECONDS` = 45 seconds is the *intended* ceiling for how often a full re-scan of the universe is allowed, though the actual mechanism enforcing this is the shared per-ticker `CandleCache`, not a separate universe-level timer.

## How caching works

Two distinct cache primitives exist, deliberately not merged:
1. **`dashboard.cache.TTLCache`** — a generic, injectable-clock, string-keyed cache used for the core pipeline snapshot path and for quote lookups. Simple elapsed-time expiry.
2. **`market_data.cache.CandleCache`** — purpose-built for OHLCV history: keyed by `(symbol, interval)`, expiry is computed from real NSE session math rather than elapsed time.

## How the MarketDataProvider works

See Section 2.1 and Section 15. In short: an abstract interface with one concrete implementation (Yahoo), used by every *new* piece of code (symbol search, quotes, the scanner's fetch path, the dashboard's non-default-interval chart pulls) but deliberately *not* used by the original CLI/pipeline path, which keeps its own direct, hardwired Yahoo connection.

## Supported assets

Anything Yahoo Finance's free tier covers and reports a recognizable `quoteType` for: NSE equities (`SYMBOL.NS`), the NIFTY 50 index (`^NSEI`), NSE-listed ETFs, and — via the symbol search endpoint only, not the curated scanner universe — global equities, crypto (`BTC-USD` style), currencies, and futures. The application's *own* curated defaults (watchlist, scanner universe) are exclusively NSE instruments; nothing prevents a user from manually adding a non-NSE symbol via search, but the intraday rule engine's assumptions (NSE session hours, `.NS`-suffix conventions) are not validated against non-NSE symbols.

## Watchlists

Three distinct watchlist-shaped concepts exist and are *not* interchangeable:
1. **`config.WATCHLIST`** — the original, static, code-level list (5 tickers) that seeds the CLI and is the CLI's only source of truth (it is completely unaffected by anything a user does in the UI).
2. **The "Default" list** — a database-backed, user-editable watchlist, one-time migrated from `config.WATCHLIST` on first run. This is what the Watchlist page and Dashboard show.
3. **The "Favorites" list** — an empty, protected, user-editable list created alongside Default, for symbols the user wants to flag as favorites (no dedicated management page was built for this in the current UI — the backend endpoints exist).
4. **The "Scanner Universe" list** — a separate, protected, user-editable watchlist, seeded once from the 164-symbol curated default, that the Market Scanner actually iterates over.

All four are backed by the *same* underlying multi-watchlist SQLite schema (`watchlists` / `watchlist_items` tables) — "Scanner Universe" and "Favorites" are simply protected-by-name special rows in the same table Default and any user-created custom list use.

## Search

See Section 2.1. Fuzzy, keyless, Yahoo-hosted; covers equities/ETFs/indices/crypto/futures by whatever `quoteType` Yahoo reports.

## Current limitations

- 15–20 minute data delay (Yahoo free tier, not adjustable).
- No live/streaming/WebSocket data anywhere in the system — this is a deliberate choice (see Section 16), not a missing feature.
- 60-day cap on sub-hourly intraday history (7 days for 1-minute candles) — a hard Yahoo limit.
- No exchange holiday calendar in the candle-boundary cache — a holiday is treated as a trading day.
- ETF classification via `fast_info` is unreliable (reports as EQUITY); worked around only for the curated scanner universe's known ETF list.
- No real-time rate-limit backoff strategy beyond the honest-failure-and-surface-the-error pattern — heavy usage (e.g., large/frequent scanner scans) can and does trigger Yahoo's free-tier "Too Many Requests" rate limiting, which the application surfaces verbatim to the user rather than retrying silently or substituting stale data.

---

# 7. Trade Workflow

How a trader is expected to actually use this software, session by session. This describes *intended* usage; the application does not enforce any of these steps — it is a decision-support tool, not a workflow-enforcing system.

## Pre-market

1. Open the app; the Market Scanner has likely already run a background scan (or run a fresh one via Rescan) — review Top Intraday and Top Swing Opportunities to get a sense of which watchlist/universe names have real evidence behind them as the session is about to open.
2. Check the Dashboard's risk-guards card to confirm today's account state is clean (no daily-loss breach carried over, exposure at zero).
3. Review any names flagged under "Recent Breakouts" or "Potential Reversals" from the prior session's final candles.

## Market open (09:15 IST)

1. As the first few 15-minute candles form, revisit the Scanner or Trade Analysis for watchlist names — early candles are the noisiest (the rule engine's fresh-cross requirement means most signals, if any, will not fire in the very first candle or two).
2. If a real BUY/SELL fires on a watchlist ticker (visible on Dashboard, Trade Analysis, or the CLI report), it is *already* logged to the Journal automatically — the user's job at this point is only to decide whether to act on it in real life (this application never executes anything).

## During trades

1. Open the Journal's "Open paper trades" section to see any currently-tracked signal.
2. The application's own `journal/trade_manager.py` automatically evaluates every open trade on every new candle — moving the stop to breakeven once price has moved 1R in favor, recommending a 50% scale-out once price has covered 50% of the distance to target, and closing the trade fully on stop or target hit. The user does not need to do anything for this tracking to happen; it happens every time any part of the app calls into `pipeline.get_ticker_snapshot` for that ticker (dashboard polling, CLI report, or a Trade Analysis page view).

## Trade management

Refer to the in-trade management plan panel on Trade Analysis or the Scanner Detail page — it states, in plain English, the exact breakeven trigger price, the scale-out trigger price, and the trailing-stop distance for the current setup, all computed from the same thresholds the automated trade manager itself uses.

## After market close (15:30 IST)

1. Any trade that closed (hit stop or target) during the session appears in the Journal's history table with its realized R-multiple.
2. Review the day's outcomes; for any closed trade, open its detail drawer and attach a note, mistake tag(s) if applicable, an emotion tag, whether the plan was followed, and a 1–5 discipline rating.

## Trade review

Using the Journal's per-trade event timeline (entry → any breakeven move → any scale-out → close) alongside the notes just attached, reconstruct exactly what happened and why, in the trade's own words (the explanation text saved at entry time, verbatim).

## Weekly review

Open Analytics. Check the daily calendar heatmap for the week's pattern, the equity curve's slope, and — most importantly — the "by mistake tag" breakdown table: this is the feature specifically designed to answer "which specific undisciplined behavior is actually costing me R," by showing net R and win rate sliced by every mistake tag ever attached.

## Monthly review

Same Analytics page, viewed over a longer accumulated history; once 20+ trades have closed, the per-trade Sharpe ratio becomes available (deliberately withheld below that sample size to avoid a meaningless statistic). Cross-reference the "by ticker" and "by rule condition" breakdowns to see whether performance is concentrated in specific names or specific trigger conditions.

---

# 8. Every Indicator

For each indicator: what it measures, why traders use it, how this application uses it, when it matters, when to ignore it.

### RSI (Relative Strength Index) — `indicators/rsi.py`, period 14, Wilder's smoothing
- **Measures:** How aggressively a stock has been bought or sold recently, 0–100.
- **Why traders use it:** Above ~70 traditionally "overbought" (may pull back), below ~30 "oversold" (may bounce).
- **How this app uses it:** The rule engine's actual trigger condition is a *fresh cross* of 55 (bullish) or 45 (bearish) — not RSI merely sitting above/below those levels. The confluence engine separately treats RSI ≥ 60 as bullish momentum evidence, ≤ 40 as bearish, and the 40–60 band as neutral (weight 0.5).
- **When it matters:** Most useful confirming a fresh momentum shift, per this app's specific "cross" design.
- **When to ignore it:** In a strong, established trend, RSI can stay "overbought" or "oversold" for extended periods without reversing — the app's fresh-cross design partially guards against chasing a stretched RSI reading, but it is not immune to whipsaw in choppy markets.

### MACD — `indicators/macd.py`, 12/26/9 EMA spans
- **Measures:** The relationship between a fast and slow EMA of price, plus a signal line (EMA of the MACD line itself).
- **Why traders use it:** MACD line crossing above/below its signal line is a classic momentum-shift signal.
- **How this app uses it:** Direct rule-engine input (MACD line vs. signal line, no threshold). Confluence treats the gap's sign as bullish/bearish momentum evidence.
- **When it matters:** Confirming, alongside RSI/volume/VWAP, that a move has real short-term momentum.
- **When to ignore it:** In a sideways/choppy market, MACD generates frequent, low-value crossovers — exactly the condition the confluence engine's ADX-based NO_TRADE check is designed to catch and flag.

### SMA (Simple Moving Average) — `indicators/moving_average.py`, period 20
- **Measures:** Plain average of the last 20 closes.
- **Why traders use it:** A steadier reference line than faster indicators.
- **How this app uses it:** Overlaid on every chart for visual reference; not a direct rule-engine input.
- **When it matters / ignore:** General context only in this app; the extended EMA20/50 pair is what the confluence engine actually reasons about for trend.

### VWAP (Volume Weighted Average Price) — `indicators/vwap.py`
- **Measures:** Today's average traded price, weighted by volume, resetting every session.
- **Why traders use it:** Price above VWAP suggests today's average buyer is in control; below suggests the average seller is.
- **How this app uses it:** Direct rule-engine input (above/below, no buffer). Confluence treats it as structural evidence (weight 0.8).
- **When it matters:** Intraday only — VWAP is explicitly a same-session concept.
- **When to ignore it:** Early in a session, VWAP is unstable (few candles contributing to the weighted average) — the app doesn't specially flag this, so early-session VWAP readings should be treated cautiously by the user.

### Volume ratio — `indicators/volume.py`, 20-candle rolling average
- **Measures:** Current candle's volume ÷ its trailing 20-candle average.
- **Why traders use it:** A move on 2× normal volume is more meaningful than the same move on 0.5× volume.
- **How this app uses it:** Direct rule-engine input (must exceed 1.2× to count as "elevated"). Also feeds the confluence engine, the scanner's "High Volume" tag, and the "Most Active Stocks" scanner section.
- **When it matters:** Confirming genuine participation behind a price move.
- **When to ignore it:** The index (`^NSEI`) has no real traded volume in Yahoo's data, so this ratio (and the entire volume-dependent rule condition) is meaningless there — which is exactly why the index never receives a BUY/SELL signal in this application.

### EMA Fast/Slow (20/50) — `indicators_ext/ema.py`
- **Measures:** Exponentially-weighted moving averages, reacting faster to recent price than SMA.
- **Why traders use it:** The 20/50 cross is a classic trend-change signal; price above a rising 20 above a rising 50 is textbook short-term bullish alignment.
- **How this app uses it:** Confluence evidence for a fresh cross (weight 1.2) or a stacked alignment (weight 1.0); also drives the scanner's "Pullback" tag (price within 1.5% of EMA20/50 during a confirmed trend) and "Momentum" tag (trend + EMA alignment together).
- **When it matters:** Trend confirmation and pullback-entry timing.
- **When to ignore it:** In a genuinely range-bound market, EMA crosses whipsaw frequently and carry little signal.

### EMA Long (200) — `indicators_ext/ema.py`, daily-only
- **Measures:** The long-term (200-trading-day) trend line.
- **Why traders use it:** Price above the 200-day average is the textbook definition of a long-term uptrend among investors.
- **How this app uses it:** Exclusively in the Scanner's Long-Term mode (`scanner/long_term.py`) — deliberately excluded from the universal intraday indicator bundle, because a "200-period EMA" computed on 15-minute candles represents only ~4 trading days, not a genuine long-term signal.
- **When it matters:** Long-term investment thesis building only.
- **When to ignore it:** Never shown or used in intraday/swing contexts in this app.

### ATR (Average True Range) — `indicators_ext/atr.py`, Wilder-smoothed, period 14
- **Measures:** How much a stock typically moves per candle, accounting for overnight/session gaps (true range = max of high-low, |high-prev close|, |low-prev close|).
- **Why traders use it:** The standard yardstick for stop-loss sizing and volatility-aware position sizing.
- **How this app uses it:** One of the four stop-loss candidates (`ATR_STOP_MULT` = 1.5×), the trailing-stop distance (`TRAIL_ATR_MULT` = 2×), the "noise floor" test for which stop candidate is trustworthy, the expected-holding-time pace estimate, and the scanner's "Low Risk" tag (ATR as % of price).
- **When it matters:** Every stop-loss and holding-time calculation in the app depends on it.
- **When to ignore it:** During the indicator's own warm-up period (fewer than 14 candles of history), ATR is undefined (NaN) and every downstream calculation that depends on it is honestly withheld rather than guessed.

### ADX / +DI / -DI — `indicators_ext/adx.py`, Wilder, period 14
- **Measures:** Trend *strength* (ADX), direction-agnostic, plus which direction is currently winning (+DI vs -DI).
- **Why traders use it:** Distinguishing a real trend from chop.
- **How this app uses it:** The `ADX_CHOP_THRESHOLD` (20) gates the confluence engine's WAIT-vs-NO_TRADE decision, the scanner's "Trend Following" tag, and is itself confluence evidence (weight 0.9 when trending, 0.8 when confirming chop).
- **When it matters:** Filtering out low-conviction setups in a choppy market — this is one of the app's most-used indicators for that purpose.
- **When to ignore it:** ADX is a lagging indicator by construction; a market can begin trending before ADX confirms it.

### OBV (On-Balance Volume) — `indicators_ext/obv.py`
- **Measures:** A running cumulative total, adding volume on up-closes and subtracting on down-closes.
- **Why traders use it:** Its absolute value is meaningless; its *direction relative to price* matters — rising OBV while price is flat suggests quiet accumulation; a price advance without OBV confirmation suggests thin participation.
- **How this app uses it:** Confluence evidence comparing OBV's 5-candle trend against price's own 5-candle trend, flagging agreement (confirms) or disagreement (divergence warning) at different weights.
- **When it matters:** Spotting when a price move lacks real volume behind it.
- **When to ignore it:** Needs at least 6 candles of history to compute the comparison; withheld before that.

### Bollinger Bands — `indicators_ext/bollinger.py`, period 20, 2 standard deviations
- **Measures:** An SMA midline with an envelope of ± N standard deviations; %B locates price inside that envelope (1.0 = at upper band, 0 = at lower).
- **Why traders use it:** Price outside the bands = statistically stretched; a narrowing bandwidth ("squeeze") often precedes a volatility expansion.
- **How this app uses it:** Confluence evidence when %B is outside [0,1] (stretched, weight 0.6), and a squeeze detector (bandwidth in the tightest 20% of its own recent range, weight 0.7). Also drives the scanner's "Mean Reversion" tag.
- **When it matters:** Identifying stretched, potentially-reverting conditions, and pre-breakout compression.
- **When to ignore it:** In a strong trend, price can "walk the band" for extended periods without reverting — being outside the bands is not itself a reversal signal.

### Keltner Channels — `indicators_ext/keltner.py`, period 20, 2× ATR
- **Measures:** An EMA midline with an envelope of ± a multiple of ATR (volatility-based rather than standard-deviation-based).
- **Why traders use it:** Steadier than Bollinger Bands; Bollinger Bands sitting entirely *inside* the Keltner Channel is the classic technical "squeeze" setup.
- **How this app uses it:** Computed and available in the indicator matrix and chart overlays; not currently a direct confluence-evidence input on its own (the Bollinger squeeze detector serves that role).
- **When it matters:** Cross-referencing against Bollinger Bands for squeeze confirmation.

### Donchian Channels — `indicators_ext/donchian.py`, period 20
- **Measures:** The simple highest-high / lowest-low of the trailing N candles.
- **Why traders use it:** The oldest breakout signal in trend-following history (Turtle Traders) — a close beyond the channel signals a new extreme.
- **How this app uses it:** Computed and shown in the indicator matrix; available for chart overlay.
- **When it matters:** Breakout confirmation context.

### Ichimoku Cloud — `indicators_ext/ichimoku.py`, 9/26/52
- **Measures:** Five lines derived from rolling high/low midpoints: Tenkan (fast), Kijun (base), Senkou A/B (the "cloud," projected forward), Chikou (lagging line, projected backward).
- **Why traders use it:** Price above the cloud = bullish regime; below = bearish; inside = transition — a single-glance regime read.
- **How this app uses it:** Confluence evidence: price above the cloud top (bullish), below the cloud bottom (bearish), or inside (neutral, transitional).
- **When it matters:** Regime classification, particularly on daily/swing timeframes.
- **When to ignore it:** The cloud's forward/backward shifts mean the most recent 26 candles' cloud values are not yet "final" in the same sense as other indicators — a fast-moving intraday chart can make the cloud feel laggy.

### Stochastic RSI — `indicators_ext/stoch_rsi.py`, period 14, smoothed 3/3
- **Measures:** Where the current RSI sits within its own recent high-low range — a "stochastic of RSI," more sensitive than plain RSI.
- **Why traders use it:** Useful for timing entries within an already-established trend (RSI alone can stay in a broad range for a long time; Stochastic RSI amplifies the smaller swings within it).
- **How this app uses it:** Confluence evidence when %K crosses above/below %D with room to run (not already at the 80/20 extremes, which are instead flagged as "stretched, late to chase/press").
- **When it matters:** Fine-tuning entry timing.
- **When to ignore it:** Very noisy at short lookback periods; the app already applies smoothing (3/3) to reduce this.

### CCI (Commodity Channel Index) — `indicators_ext/cci.py`, period 20
- **Measures:** How far the typical price ((H+L+C)/3) has strayed from its own moving average, scaled by mean absolute deviation.
- **Why traders use it:** Beyond ±100 marks unusually strong directional pressure.
- **How this app uses it:** Confluence evidence when |CCI| exceeds 100 (weight 0.6).
- **When it matters:** Confirming an unusually strong directional push alongside other momentum evidence.

### MFI (Money Flow Index) — `indicators_ext/mfi.py`, period 14
- **Measures:** A "volume-weighted RSI" — the ratio of positive to total money flow (typical price × volume, classed as positive/negative by whether typical price rose or fell) over the lookback window.
- **Why traders use it:** Overbought/oversold reading that specifically accounts for volume, not just price.
- **How this app uses it:** Confluence evidence at the 80/20 extremes (bearish/bullish respectively, weight 0.5).
- **When it matters:** As a volume-aware complement to RSI.

### Supertrend — `indicators_ext/supertrend.py`, ATR period 10, multiplier 3
- **Measures:** An ATR-based trailing band that flips sides (below price in an uptrend, above in a downtrend) when price closes through it.
- **Why traders use it:** Unambiguous binary trend state — you're on one side of the line or the other.
- **How this app uses it:** Confluence evidence (weight 0.8) for trend direction, and shown as a chart overlay candidate.
- **When it matters:** Simple, glance-able trend confirmation.
- **When to ignore it:** Like all trailing-band systems, whipsaws in choppy conditions — this is exactly the kind of condition the ADX-based chop filter is meant to catch elsewhere in the system.

### Parabolic SAR — `indicators_ext/psar.py`, step 0.02, max 0.2
- **Measures:** A series of accelerating dots below (uptrend) or above (downtrend) price, flipping when touched.
- **Why traders use it:** A trailing-stop reference and trend gauge — explicitly *not* meant as a standalone reversal signal in this app.
- **How this app uses it:** Confluence evidence (weight 0.5, the lowest of the trend-family indicators) for trend direction.
- **When it matters:** Cross-reference only; the app deliberately weights it lightly.

### Pivot Points — `indicators_ext/pivots.py`, classic floor-trader formula
- **Measures:** Fixed daily support/resistance levels (Pivot, R1–R3, S1–S3) computed once from the *previous* session's high/low/close.
- **Why traders use it:** Widely-watched levels — because many participants watch the same formula, price often reacts near them regardless of "true" significance.
- **How this app uses it:** Confluence evidence (weight 0.4, the lightest structural evidence) for whether price trades above/below the daily pivot.
- **When it matters:** Early in a session when swing-based support/resistance hasn't yet formed for the day.

### Relative Volume (RVOL) — `indicators_ext/rel_volume.py`
- **Measures:** Today's cumulative volume through the current candle, compared to the *same elapsed candle count* on prior sessions (time-of-day aware, unlike the plain volume ratio).
- **Why traders use it:** Avoids the systematic bias of comparing a half-finished session's total against full-day historical averages.
- **How this app uses it:** Confluence evidence at both extremes (very active or very dead), the confluence engine's NO_TRADE gate (`NO_TRADE_RVOL` = 0.8), and the scanner's "High Volume" tag and "Highest Relative Volume" dashboard section.
- **When it matters:** Session-level participation context, distinct from any single candle's volume ratio.

### Gap Analysis — `indicators_ext/gaps.py`
- **Measures:** Whether today's session opened away from the prior session's close, by how much, and whether that gap has since been "filled" (price traded back through the prior close).
- **Why traders use it:** Unfilled gaps often act as a magnet; a large gap changes what "normal" movement looks like for the rest of the day.
- **How this app uses it:** Confluence evidence (neutral direction, weight 0.6) when a gap remains unfilled.
- **When it matters:** Early-session context, particularly after a significant overnight news event.

### Realized Volatility / ATR% — `indicators_ext/volatility.py`
- **Measures:** Rolling standard deviation of candle-to-candle % returns, and ATR expressed as a % of price.
- **Why traders use it:** Cross-instrument comparability (a ₹50 ATR means something very different on a ₹200 stock than a ₹5,000 one).
- **How this app uses it:** The scanner's "Low Risk" tag (`ATR_PCT_MAX` = 2%).
- **When it matters:** Comparing volatility across differently-priced instruments.

### Volume Profile — `indicators_ext/volume_profile.py`, 24 price bins
- **Measures:** How much volume traded at each price level (approximated from candle data via each candle's typical price — the standard, honestly-labeled approximation absent tick data), producing a Point of Control (POC, the price with the most volume) and a Value Area (the tightest band holding ~70% of volume).
- **Why traders use it:** POC and value-area edges are watched as high-interest price levels.
- **How this app uses it:** Available as a session fact in the analysis payload; used as a fallback accumulation-zone basis in the Scanner's Long-Term mode when no fresh demand zone has formed.
- **When it matters:** Long-term/positional analysis more than fast intraday decisions, given it's a full-history aggregate.

---

# 9. Pattern Recognition

All pattern detection is rule-based (explicit geometric/numeric conditions), never machine-learned. Every detected pattern reports the exact candle indices or swing-point coordinates that formed it.

## Candlestick patterns (`patterns/candlesticks.py`)

Detected over the most recent `CANDLE_PATTERN_LOOKBACK` (10) candles. Body = |close−open|; range = high−low; a body under `CANDLE_DOJI_BODY_PCT` (10%) of range is "doji-like"; over `CANDLE_STRONG_BODY_PCT` (60%) is "strong."

- **Doji** — body under 10% of range: indecision, neither side in control.
- **Hammer** — lower wick ≥ 2× body, upper wick ≤ 15% of range, **only after a preceding decline**: potential bottoming.
- **Shooting Star** — the mirror of Hammer, only after a preceding advance: potential topping.
- **Bullish Engulfing** — a down candle followed by an up candle whose body fully engulfs the prior body: a fast reversal in buyer/seller control.
- **Bearish Engulfing** — the mirror.
- **Bullish/Bearish Harami** — a strong candle followed by a small body fully contained inside it: potential exhaustion pause.
- **Morning Star** — a strong down candle, an indecision candle, then a strong up candle closing past the midpoint of the first: three-candle bottoming pattern.
- **Evening Star** — the mirror.
- **Three White Soldiers** — three consecutive strong up-closes, each higher than the last: sustained buying pressure.
- **Three Black Crows** — the mirror.

**Why it matters:** Each detected pattern becomes one Evidence item in the confluence engine (its direction from its own bullish/bearish classification), and is listed in the reasoning panel with the exact detail sentence describing the geometry that triggered it. **How it affects recommendations:** it's one of six evidence families, capped the same way as any other family — a candlestick pattern alone cannot dominate the confidence score.

## Chart patterns (`patterns/chart_patterns.py`)

All built from the *same* confirmed swing-point sequence `structure_ext/swing_points.py` produces (which itself derives from `structure/swings.py`'s original fractal swing definition) — never a second, separate swing detector. A significance filter (`PATTERN_MIN_DEPTH_PCT`, 0.4% of price) discards patterns whose vertical extent is too small to be meaningful, and geometry uses an "equal" tolerance of 0.2% (`STRUCT_EQ_TOLERANCE_PCT`) and a "flat slope" tolerance of 0.1% price-per-candle (`PATTERN_FLAT_SLOPE_PCT`).

- **Double Top** — two near-equal swing highs with a swing low (the neckline) between them: bearish reversal setup.
- **Double Bottom** — the mirror: bullish.
- **Head and Shoulders** — three consecutive swing highs where the middle is the highest and the two shoulders are near-equal, with a neckline drawn through the lows between them: bearish reversal.
- **Inverse Head and Shoulders** — the mirror: bullish.
- **Ascending Triangle** — flat resistance, rising support (from least-squares-fitted lines through the last 4 relevant swings): bullish-leaning consolidation.
- **Descending Triangle** — the mirror: bearish-leaning.
- **Symmetrical Triangle** — both lines converging (falling highs, rising lows): neutral, breakout-direction-agnostic consolidation.
- **Rectangle** — both lines flat: a defined range.
- **Bull Flag** — an impulsive up-move (≥ `OB_IMPULSE_ATR_MULT`, 1.5 ATRs, within `OB_IMPULSE_CANDLES`, 3 candles) followed by a shallow (≤ 50% retrace) drift, holding above/near the pole's start: continuation setup.
- **Bear Flag** — the mirror.
- **Cup and Handle** — a swing high (left rim), a decline to a low, a recovery to a near-equal swing high (right rim) spanning ≥ 15 candles, then a shallow handle pullback (≤ 40% of cup depth): bullish continuation.

**How detection works, precisely:** each pattern's function receives the recent swing points (capped at `PATTERN_MAX_SWINGS`, 12, to keep detections recent rather than stitching together weeks-old structure), applies its specific geometric test, and — if the pattern qualifies — returns the exact swing coordinates (`time`, `price`, `kind`) that formed it.

**Why it matters / how it affects recommendations:** exactly the same as candlestick patterns — each hit becomes one Evidence item in the `patterns` family, weighted 0.8, capped the same way as any other evidence family.

---

# 10. Risk Management

Every calculation, explained precisely.

## Position sizing (`risk/position.py::position_size`)

**Fixed-fractional sizing** — the industry-standard discipline framework. Given `entry_price`, `stop_price`, `capital`, and `risk_pct`:

```
stop_distance = |entry_price - stop_price|
risk_budget   = capital * risk_pct
risk_shares   = floor(risk_budget / stop_distance)
affordable_shares = floor(capital / entry_price)   -- no margin anywhere in this tool
shares = min(risk_shares, affordable_shares)
```

If `shares` comes out to 0, the note explicitly says the stop is too wide for the current risk budget — position size is never silently rounded up to 1 share. If capital-affordability caps the size below what the risk budget would allow, the note says so explicitly rather than silently under-reporting the actual risk taken.

## Capital allocation

Reported alongside position size: `shares × entry_price` in absolute terms and as a % of total capital (`allocation_pct`) — a transparency figure, not a separate limit.

## Daily loss guard (`risk/position.py::daily_loss_status`)

Given the day's list of realized R-multiples (from today's closed trades) and the configured `risk_pct` and `max_daily_loss_pct`:

```
realized_r = sum(today's R values)
realized_loss_pct = -realized_r * risk_pct   (only if realized_r is negative; 0 otherwise)
breached = realized_loss_pct >= max_daily_loss_pct
remaining_trades_at_full_risk = floor((max_daily_loss_pct - realized_loss_pct) / risk_pct)
```

When breached, the note explicitly states: *"the disciplined action is to stop for the day — revenge trades are how bad days become bad weeks."*

## Open exposure guard

Simply: `open_trade_count >= max_open_trades`. When at the limit, the note says a new signal should be passed on, not squeezed in.

## Stop-loss engine (`risk/stops.py::stop_candidates`)

Computes up to four candidates for a given direction and entry price:

1. **ATR stop** — `entry ± ATR_STOP_MULT (1.5) × ATR`. Basis text: "1.5 x ATR beyond entry — outside one normal candle's noise."
2. **Swing stop** — just beyond (0.1% buffer) the last confirmed swing low (for a BUY) or high (for a SELL).
3. **Support/Resistance stop** — the *exact same stop* `journal/stop_target.compute_stop_target()` computes for real journal entries — reused verbatim, not recalculated separately.
4. **EMA stop** — just beyond the slow EMA (50-period).

Any candidate that would sit on the *wrong side* of entry (e.g., an EMA above a BUY's entry) is discarded — a stop must protect, not merely reference a number.

**Recommendation logic:** among candidates whose distance from entry is at least `MIN_STOP_ATR_FRACTION` (0.5) × ATR (the "noise floor" — anything tighter risks being stopped out by ordinary candle-to-candle noise, not a real reversal), the *tightest* one is recommended. If none clear the noise floor, the nearest candidate is used anyway, explicitly flagged as not clearing it.

## Trailing stop

`TRAIL_ATR_MULT` (2×) ATR, applied only *after* the breakeven trigger has fired (see `risk/management.py`) — the trailing distance is wider than the initial ATR stop, since by that point the trade has already proven itself.

## Breakeven

Once price has moved `BREAKEVEN_TRIGGER_R` (1.0) R in the trade's favor, the live stop moves to the entry price. Past this point, the trade can no longer become a loss — only a smaller win or a scratch (breakeven exit). This is not just a planning-stage recommendation: `journal/trade_manager.py` automatically executes this move on any real open paper trade the moment the trigger price is reached on a new candle.

## Scaling out

Once price has covered `SCALE_OUT_TRIGGER_PCT_TO_TARGET` (50%) of the distance from entry to the *original* target, `SCALE_OUT_POSITION_PCT` (50%) of the (paper) position is marked closed at the current price, logged as a partial-profit event, while the remainder continues toward the original target. Also automatically executed by `journal/trade_manager.py` on real open trades.

## Risk-Reward (RR)

Computed per target: `reward ÷ risk`, where risk is the distance from entry to the recommended stop, and reward is the distance from entry to that specific target. Shown for every target in the ladder (T1/T2/T3), not just an aggregate.

## In-trade management plan (`risk/management.py::management_plan`)

A *planning-stage preview* of what `journal/trade_manager.py` will actually do, computed from the exact same config thresholds, presented as an 8-part step list (entry, breakeven trigger price, scale-out trigger price and %, trailing-stop distance once active). This is what powers the "In-trade management plan" panel and the beginner trade-plan checklist's steps 7–8.

---

# 11. Scanner

## How the scanner works, end to end

1. **Universe**: `scanner/universe.py::get_scan_universe(conn)` returns the current "Scanner Universe" watchlist's ticker list (164 by default, user-editable).
2. **Per-ticker snapshot**: for each ticker, `scanner/snapshot.py::get_scan_snapshot()` fetches OHLCV (via the shared `market_data.registry.get_provider()`, through the shared `CandleCache`), builds the *original, unmodified* base indicators (`pipeline.build_indicators`), classifies trend and levels, and evaluates the *unmodified* rule engine — **with no database connection accepted**, so it structurally cannot write a signal to the journal.
3. **Full analysis**: `analysis/engine.py::analyze()` (the exact same function Trade Analysis uses) runs on that snapshot — extended indicators, structure, patterns, confluence scoring, trade planning.
4. **Scoring**: `scanner/scoring.py::opportunity_score()` converts the resulting `Confluence` into a 0–100 score (see below).
5. **Tagging**: `scanner/tags.py::derive_tags()` computes the applicable strategy tags from already-computed values.
6. **Concurrency**: all of the above runs for every ticker in the universe **concurrently** via a `ThreadPoolExecutor` (`SCANNER_CONCURRENCY` = 10 workers) — fetching is network/I/O-bound, so threading (not asyncio, which would require rewriting the synchronous `yfinance` calls) is the effective lever. Measured: ~0.9 seconds per ticker sequentially, dominated by network fetch; a 164-ticker scan completes in well under a minute cold, and near-instantly (sub-second) on a repeat scan within the same candle window thanks to the shared `CandleCache`.
7. **Filtering & ranking**: results are filtered by the selected strategy tags (AND semantics) and sorted by score, descending.

## How scores are calculated

`scanner/scoring.py::opportunity_score(confluence)`:
- If the verdict is **BUY** or **SELL**: score = confluence's confidence number directly (already an evidence-agreement percentage).
- If the verdict is **WAIT**: score = `min(45, confidence × 0.5)` — deliberately capped well under the "Neutral" band, because strong evidence that *nothing is happening* is not an opportunity, no matter how "confident" that non-signal is.
- If the verdict is **NO_TRADE**: score = 0, always.

Bands (`label_for_score`): ≥85 "Very Strong Setup", ≥75 "Strong Setup", ≥60 "Watchlist Candidate", ≥50 "Neutral", below 50 "Avoid."

For **Long-Term mode**, which has no BUY/SELL/WAIT verdict at all (see Section 5 and 9's discussion of the separate thesis path), the score is instead the ratio of thesis (supporting) evidence points to total (thesis + risk) evidence points, scaled to 0–100 — a name with 4 supporting thesis points and 0 risk factors scores 100; a name with only risk factors scores 0.

## How rankings work

Simple descending sort by score within each mode/filter combination. There is no separate "ranking algorithm" beyond the score itself — the score *is* the rank.

## How filtering works

Every strategy filter name corresponds exactly to a tag `derive_tags()` can produce. Selecting multiple filters is a set intersection (AND): a ticker must have *every* selected tag to appear in the filtered results. Selecting zero filters shows everything.

## Why one stock ranks above another — worked explanation

Two stocks with the same BUY verdict can have very different scores because their *confidence* differs — and confidence is entirely a function of how much of the 24-source, 6-family-capped evidence set agrees with that verdict. A stock where RSI, MACD, EMA alignment, ADX, volume, and a bullish candlestick pattern *all* point the same direction will score higher than one where the rule engine's four specific trigger conditions technically fired but several *other* pieces of evidence (say, price still below its slow EMA, or a bearish divergence in OBV) are pulling the other way. The family cap specifically prevents a stock from scoring artificially high just because several *correlated* momentum indicators (which tend to move together) all happen to agree — only genuinely *independent* families of evidence (momentum AND trend AND volume AND structure, etc.) can push the score into the higher bands.

## The strategy tags, precisely

| Tag | Condition |
|---|---|
| Trend Following | ADX ≥ 20 (a real trend exists) |
| Momentum | Trend Following, AND fast/slow EMA aligned with the confluence-leaning direction |
| Pullback | Trend Following, AND current price within 1.5% of the fast EMA |
| Breakout | Most recent structure event is a bullish/bearish Break of Structure, AND candle volume ratio > 1.2× |
| Reversal | Most recent structure event is a Change of Character (the mirror of Breakout's BoS check) |
| Mean Reversion | Bollinger %B outside [0, 1] (price stretched beyond the bands) |
| Low Risk | ATR as % of price ≤ 2% |
| High Volume | Session relative volume OR candle volume ratio ≥ 1.5× |
| Large / Mid / Small Cap | Market cap ≥ ₹20,000 Cr / ≥ ₹5,000 Cr / below, an approximation of SEBI's ranking-based methodology using fixed cutoffs |
| ETF | Ticker is in the curated ETF seed list (supplements Yahoo's unreliable `fast_info` classification) |
| Index / Crypto | From the live `Quote.asset_type` field (Yahoo's `quoteType`) |

## The Dashboard's 7 sections, precisely

Computed from just **3** underlying scans (intraday, swing, long-term) — not 7 separate scans:
- **Top Intraday / Swing / Long-Term Opportunities** — the top 12 by score, from each respective scan.
- **Most Active Stocks** — the intraday scan's results sorted by raw candle volume ratio, descending, top 8.
- **Highest Relative Volume** — the intraday scan's results sorted by raw session relative volume, descending, top 8.
- **Recent Breakouts** — the intraday scan's results filtered to those carrying the "Breakout" tag, top 8.
- **Potential Reversals** — the intraday scan's results filtered to those carrying the "Reversal" tag, top 8.

---

# 12. Analytics

Every chart, metric, and statistic, and how to interpret it. All figures are expressed in **R** (multiples of initial risk), never currency — the journal has no share-count concept, so a rupee P&L would have to be invented, which this application refuses to do.

## Stat tiles (`analytics/metrics.py::summary`)

- **Win rate** — wins ÷ closed trades. *Interpretation caveat displayed by the app itself:* win rate alone doesn't tell the whole story — a 40%-win-rate system that wins big and loses small can still be profitable, and vice versa.
- **Net R** — sum of every closed trade's R-multiple.
- **Profit factor** — gross winning R ÷ gross losing R (as a positive number). Above 1.0 means winners outweighed losers in aggregate.
- **Average R (expectancy)** — net R ÷ number of closed trades; the average result per trade, the single best "is this system working" number.
- **Average win R / average loss R** — the average size of winners vs. losers separately.
- **Max drawdown** — the largest peak-to-trough decline of the cumulative-R equity curve.
- **Sharpe ratio (per trade)** — mean R ÷ standard deviation of R, **only computed and shown once ≥20 closed trades exist**, and explicitly labeled "not annualized" — annualizing a handful of paper trades would be numerology, not statistics.
- **Best win streak / worst loss streak** — longest consecutive run of winning or losing trades.
- **Current streak** — the ongoing run at the time of viewing.

## Equity curve (`analytics/equity.py::equity_curve`)

A running cumulative sum of realized R, plotted in outcome order (by closing timestamp, not entry timestamp). A rising line = the system has been net profitable in R terms so far; a falling line = net losing. **This is not a rupee P&L chart** — there is no share-count data anywhere in this application to convert R into currency.

## R distribution histogram (`analytics/equity.py::r_distribution`)

Zero-aligned bins (0.5R wide by default) of every closed trade's realized R — a losing trade never shares a bin with a winning one, since bins are aligned exactly at zero. Shows the *shape* of outcomes: a system with many small losses and a few large wins looks very different from one with steady small wins and occasional large losses, even at the same win rate.

## Daily calendar (`analytics/calendar.py::daily_calendar`)

Per calendar day (grouped by outcome date, i.e. when a trade actually closed): trade count, win count, loss count, net R. Rendered as a heat-colored grid on the Analytics page.

## Breakdown tables (`analytics/breakdown.py`)

- **By ticker** — net R, win rate, trade count per symbol. Reveals whether performance is concentrated in a few names.
- **By signal type (BUY vs SELL)** — reveals whether the rule engine performs asymmetrically long vs. short.
- **By rule condition** — since `rule_fired` is stored as a comma-separated list of the specific conditions that triggered each signal, this slices performance by *which combination of conditions* tends to work. (Given the rule engine requires all four conditions simultaneously, in practice this mostly reveals patterns across a fixed set, but the underlying data supports finer analysis if the rule engine is ever loosened.)
- **By mistake tag** — net R and win rate sliced by every mistake tag ever attached to a trade in the Journal, **including an explicit "(no mistakes tagged)" bucket** for comparison. This is the single most actionable table in the whole app: it directly answers "how much is my own undisciplined behavior costing me, in R."

---

# 13. Journal

## Every field, explained

### The `signals` table (machine-written only)
- `timestamp` — the candle timestamp the signal fired on (ISO 8601).
- `ticker`, `signal_type` (BUY/SELL).
- `entry_price` — the close of the candle the signal fired on.
- `stop_price` — the **live** stop; may be moved to breakeven by the automated trade manager.
- `original_stop_price` — the stop as first computed at entry, **never changes**; used to compute R (initial risk) correctly even after a breakeven move.
- `target_price` — never trails; fixed at entry.
- `rule_fired` — comma-separated list of which specific rule conditions were true (e.g. `rsi_cross_up,above_vwap,volume_elevated,macd_bullish`).
- `explanation` — the full plain-English paragraph, saved verbatim at entry time.
- `status` — OPEN, HIT_TARGET, or HIT_STOP.
- `outcome_timestamp`, `outcome_price`.

### The `trade_events` table (machine-written only)
- `event_type` — MOVE_STOP_TO_BREAKEVEN or SCALE_OUT.
- `timestamp`, `price`, `position_pct` (for scale-outs, the % of position closed), `explanation`.

### The `trade_notes` table (user-written)
- `note` — free text.
- `mistake_tags` — comma-separated, from the fixed 10-item vocabulary (below).
- `emotion` — one of the fixed 6-item vocabulary (below).
- `followed_plan` — boolean.
- `rating` — 1–5 self-review score.

## Every mistake tag

`chased_entry`, `ignored_stop`, `moved_stop_wider`, `oversized`, `counter_trend`, `no_plan`, `exited_early`, `revenge_trade`, `boredom_trade`, `ignored_no_trade`.

This vocabulary is **fixed and closed** — a user cannot type an arbitrary tag — specifically so `analytics/breakdown.py::by_mistake_tag()` can aggregate honestly rather than fuzzy-matching free text.

## Every emotion tag

`calm`, `confident`, `anxious`, `fomo`, `frustrated`, `bored`.

## How journal entries influence analytics

Every closed trade (real, machine-written `signals` rows only — the scanner's read-only analysis never contributes here) feeds `pipeline.compute_r_multiple()`, whose output is the raw data for every Analytics statistic. Mistake tags attached via `trade_notes` feed `analytics/breakdown.py::by_mistake_tag()` specifically — no other analytics computation reads note content.

---

# 14. Settings

Every configurable option, and exactly what it affects. All settings are stored in the local `settings` table, validated against a fixed whitelist (`userdata.store.SETTING_SPECS`) — an unknown key or an out-of-range value is rejected outright, never silently clamped.

| Setting | Type | Range | Default | Affects |
|---|---|---|---|---|
| `capital` | float | ₹1,000 – ₹1,000,000,000 | ₹100,000 | The base capital every position-size calculation (Trade Analysis, Scanner detail, the standalone position-size calculator) sizes against. |
| `risk_pct_per_trade` | float | 0.1% – 5% | 1% | The fraction of capital risked per trade in the fixed-fractional position-sizing formula; also the unit the daily-loss guard's "remaining trades" figure is expressed in. |
| `max_daily_loss_pct` | float | 0.5% – 20% | 3% | The threshold at which the daily-loss guard flags "stop trading for today." |
| `max_open_trades` | int | 1 – 20 | 3 | The threshold at which the open-exposure guard flags "at the limit." |
| `refresh_seconds` | int | 15 – 3600 | 30 | The client-side polling floor — the UI will never poll more frequently than this, though actual polling is usually paced slower by the candle-close-aware scheduler. |
| `onboarding_complete` | bool | — | false | Whether the onboarding gate redirects to `/onboarding`. |
| `reduced_motion` | bool | — | false | (Present in the schema; governs decorative-animation intensity.) |

Note: **`config.py`'s constants (indicator periods, rule thresholds, risk defaults, scanner tuning) are a separate, code-level configuration surface, not exposed in the Settings UI at all.** Changing them requires editing the file directly and restarting the server — this is a deliberate distinction between "per-user, UI-editable preferences" (the `settings` table) and "system-wide, code-level tuning" (`config.py`).

---

# 15. Technical Architecture

## Folder structure

```
trader pilot/
├── cli.py                  # Original CLI entry point -- UNTOUCHED throughout the project's growth
├── pipeline.py              # Shared fetch->indicators->rules->explain->journal orchestration
├── config.py                 # Single source of truth for every tunable threshold
├── data/fetch.py               # The ONLY file that calls yfinance directly for OHLCV history
├── indicators/                  # Original 5 indicators (RSI, MACD, SMA, VWAP, volume ratio)
├── signals/                      # rules.py (the trigger), explain.py (plain-English generation)
├── structure/                     # Original trend/support-resistance from swing points
├── journal/                        # store.py (SQLite), evaluator.py, trade_manager.py, stop_target.py
├── indicators_ext/                  # 18 extended indicators, additive, never touching indicators/
├── structure_ext/                    # BoS/CHoCH, liquidity, order blocks, FVG, zones, trendlines
├── patterns/                          # Candlestick + chart pattern detection
├── analysis/                           # engine.py (orchestrator), confluence.py, narrative.py, trade_plan.py
├── risk/                                # position.py, stops.py, management.py
├── analytics/                            # metrics.py, equity.py, calendar.py, breakdown.py
├── market_data/                           # provider.py, registry.py, session.py, cache.py, types.py, providers/yahoo.py
├── scanner/                                 # universe(_seed).py, snapshot.py, scoring.py, tags.py, engine.py, filters.py, long_term.py, beginner.py
├── userdata/store.py                         # watchlists, settings, trade_notes, analysis_snapshots (additive SQLite tables)
├── server/                                    # FastAPI app: main.py, deps.py, serializers.py, errors.py, schemas.py, routers/
├── dashboard/
│   ├── cache.py                                 # Generic TTLCache/SnapshotCache, reused across the whole backend
│   └── frontend/                                 # Vite + React 19 SPA
│       └── src/
│           ├── app/Shell.jsx                        # Sidebar, topbar, page-transition shell
│           ├── design/tokens.css                     # The entire design system as CSS custom properties
│           ├── effects/Background.jsx                 # Canvas-based animated backdrop
│           ├── pages/                                  # One file per route
│           ├── ui/                                      # Shared components (cards, gauges, filter bar, etc.)
│           ├── charts/ChartPanel.jsx                     # lightweight-charts candlestick wiring
│           ├── state/store.js                             # zustand UI-state stores
│           └── lib/{api.js,query.js,marketClock.js}          # API client, SWR-style query layer, session math
├── tests/                                        # 290 tests across ~24 files
└── storage/journal.db                              # The one local SQLite file everything persists to
```

## Backend

**FastAPI**, mounted entirely under `/api/v1/*`, plus a legacy unversioned `/api/watchlist`, `/api/snapshot/{ticker}`, `/api/candles/{ticker}`, `/api/journal/open`, `/api/journal/history` surface preserved for backward compatibility with the original dashboard build. Binds to `127.0.0.1` only, hardcoded — never configurable to `0.0.0.0`. Security headers (CSP, `X-Content-Type-Options`, `Referrer-Policy`) applied to every response via middleware. Static file serving is path-traversal-guarded (resolves and checks every requested asset path stays within the built frontend's `dist/` directory) and falls back to `index.html` for client-side routes.

Routers (all under `/api/v1`): `meta` (health, public config), `watchlist` (legacy flat CRUD + full multi-list CRUD), `symbols` (search), `market` (overview), `analysis` (single-ticker full analysis), `candles` (chart data), `journal` (open/history/detail/notes), `analytics` (summary/equity/calendar/distribution/breakdown), `risk` (position-size calculator/status), `settings` (get/put), `scanner` (filters/universe/intraday/swing/long-term/dashboard/ticker-detail).

Every route is a "thin adapter": parse/validate → call a service function → serialize. No business logic lives in a route handler anywhere in the codebase — this is an enforced convention, not just a guideline.

## Frontend

**Vite + React 19**, `react-router-dom` (HashRouter — no server-side routing config needed), `zustand` for tiny UI-state stores, `framer-motion` for animation, `lightweight-charts` for candlesticks. No CSS framework — a hand-built design system (`design/tokens.css`) of CSS custom properties (dark-only glass-morphism, one accent gradient, semantic buy/sell/wait colors). Self-hosted variable fonts (Inter, JetBrains Mono) — zero CDN dependencies anywhere, including fonts, matching the "fully local" requirement.

A hand-built ~100-line query layer (`lib/query.js`) provides stale-while-revalidate caching, in-flight request deduplication, exponential-backoff retry, and visibility-aware polling (pauses entirely when the browser tab is hidden) — deliberately not a dependency like React Query, to keep the bundle minimal and the behavior fully auditable.

## Database

A **single local SQLite file** (`storage/journal.db`), no external database of any kind. Tables: `signals`, `trade_events` (original journal schema, untouched); `watchlist` (original flat table, kept for backward compatibility, migrated once into the newer schema); `settings`, `trade_notes`, `analysis_snapshots`, `watchlists`, `watchlist_items`, `recently_viewed` (all additive). All schema creation uses `CREATE TABLE IF NOT EXISTS` plus small guarded migration functions (checking a column or table's existence before altering) — there is no formal migration framework; schema evolution is hand-written and idempotent.

## API

REST, JSON, versioned under `/api/v1`. Errors always return a typed envelope: `{"error": {"code": "...", "message": "...", "retryable": bool}}` — never a raw 500 HTML page or an unhandled stack trace to the client (full tracebacks go to the local server log only).

## Data flow (a full analysis request)

```
Browser: GET /api/v1/analysis/{ticker}
  -> server/routers/analysis.py
    -> dashboard.cache.SnapshotCache.get_or_refresh(ticker)   [60s TTL]
       -> pipeline.get_ticker_snapshot(conn, ticker, glossary)
          -> data/fetch.fetch_ohlcv(ticker)                    [network, or cached]
          -> pipeline.build_indicators(df)                      [RSI/MACD/SMA/VWAP/vol ratio]
          -> structure.swings.classify_trend / levels.nearest_levels
          -> journal.evaluator.evaluate_open_trades              [may write trade_events]
          -> signals.rules.evaluate(df)                            [the actual trigger]
          -> signals.explain.explain(...)
          -> journal.store.log_signal(...) IF a new BUY/SELL fired  [writes signals table]
    -> analysis.engine.analyze(conn, snapshot, settings, interval)
       -> indicators_ext.registry.enrich(df)                        [memoized per (ticker, interval, candle_ts)]
       -> structure_ext.* + patterns.*
       -> analysis.confluence.collect_evidence + decide
       -> risk.stops.stop_candidates, analysis.trade_plan.build_targets, risk.position.position_size, risk.management.management_plan
       -> analysis.narrative.build_narrative
       -> userdata.store.record_analysis(...)                        [audit row]
    -> server/serializers.serialize_analysis(result)
  -> JSON response
```

## Caching (summary — full detail in Sections 4 and 6)

Four distinct caches, each with a distinct purpose: `dashboard.cache.SnapshotCache` (60s, core pipeline path), `market_data.cache.CandleCache` (candle-boundary-aware, shared by the scanner and non-default-interval chart pulls), an in-process `TTLCache` for 6-hour Quote lookups, and `analysis/engine.py`'s own in-process enrichment memo (exact, keyed by candle timestamp, not time-based at all).

## Refresh logic

Three layers: server-side caching (above) bounds actual network traffic regardless of client request volume; client-side polling cadence is derived from real candle-close schedules (`lib/marketClock.js`) rather than flat timers, and pauses when the tab is hidden; a manual refresh button plus a visible "data age" freshness badge exists on every data-bearing page so staleness is always honestly shown, never hidden.

## Dependencies

**Python:** `yfinance`, `pandas`, `numpy`, `fastapi`, `uvicorn[standard]`, `pytest`, `httpx` (test-only). **Frontend:** `react`, `react-dom`, `react-router-dom`, `zustand`, `framer-motion`, `lightweight-charts`, `@fontsource-variable/inter`, `@fontsource-variable/jetbrains-mono`, `vite`, `oxlint`. No LLM library, no cloud SDK, no analytics/telemetry package anywhere.

---

# 16. Limitations

Stated plainly, as the project's own internal discipline requires.

- **15–20 minute data delay.** Yahoo Finance's free, keyless tier is not real-time. This tool is explicitly for learning and testing signal *logic*, not live execution.
- **No broker integration, no order execution, ever.** There is no code path anywhere in this repository that can place, modify, or cancel a real trade. "Trades" are exclusively local SQLite rows.
- **No profit guarantee, ever, anywhere.** Confidence scores, opportunity scores, and every generated sentence describe *evidence*, never a prediction or a promise.
- **60-day cap on sub-hourly intraday history** (7 days for 1-minute candles) — a hard Yahoo limit, not a bug.
- **The NIFTY index (`^NSEI`) never receives a trading signal** — Yahoo reports zero traded volume for it, and the rule engine's volume condition needs a real reading to evaluate honestly, so the app shows it as market-backdrop context only.
- **When a single candle's range touches both a stop and a target**, plain OHLC data cannot determine which was hit first — the journal conservatively assumes the stop was hit first (understating paper performance in the safer direction to be wrong).
- **No position-sizing, fees, slippage, or tax modeling** in the actual journal — analytics are expressed purely in R (risk multiples), never currency, because there is no share-count data in the journal to convert with.
- **No trend-reversal exit rule** in the automated trade manager — it only exits on stop, target, or breakeven; it does not close a trade early just because the structural trend classification flips against it (a deliberate scope-control decision to keep the rule set small and hand-verifiable).
- **No exchange holiday calendar** anywhere in the session/caching math — a holiday is treated as a trading day.
- **ETF classification via Yahoo's `fast_info` is unreliable** (reports most ETFs as plain equities); worked around only for the scanner's own curated ETF list, not for arbitrary user-searched symbols.
- **Market-cap-based Large/Mid/Small Cap tagging uses fixed rupee cutoffs**, an approximation of SEBI's actual ranking-based (top 100 / next 150 / rest) methodology — not the literal official classification.
- **No live rate-limit backoff/retry strategy.** Heavy usage (particularly large or frequent scanner scans) can and does trigger Yahoo's free-tier "Too Many Requests" limiting; the app surfaces this honestly rather than retrying silently or substituting fake data, but it does not currently implement exponential backoff or request throttling beyond the caching layers already described.
- **The curated Scanner Universe (164 symbols) and personal Watchlists are separate, non-interchangeable concepts** that can confuse a new user — adding a ticker to one does not affect the other.
- **No dedicated UI for managing custom watchlists or "Favorites"** beyond the single "Default" list the Watchlist page exposes, even though the backend fully supports creating, renaming, and deleting arbitrary additional lists.
- **No WebSockets** anywhere — a deliberate choice (see Section 17), not a gap, but worth stating: nothing in this application pushes data to the client; everything is polled.
- **Single-user, single-machine only.** No authentication, no multi-user support, no concept of "accounts" beyond the one local SQLite file.
- **No automated tests exercise live network paths** (by design, matching the project's stated philosophy) — fetch/search/quote correctness against real Yahoo responses was verified manually during development, not continuously in CI.

---

# 17. Future Roadmap

Improvements that fit naturally into the existing architecture, without requiring any rewrite of the protected core:

- **A dedicated multi-watchlist management page** — the backend (`create_watchlist`, `rename_watchlist`, pin/reorder endpoints) is fully built and tested; only a frontend page is missing.
- **NSE holiday calendar integration** in `market_data/session.py` — a small, self-contained addition (a static, periodically-updated holiday list, the same "curated snapshot" honesty pattern already used for the scanner universe).
- **Backtesting / verdict-accuracy analytics** — `userdata.store`'s `analysis_snapshots` audit table already captures every verdict the engine has ever produced at every candle; a new `analytics`-style module could compare those historical verdicts against what price actually did afterward, with zero schema changes needed.
- **Multi-market support** — the exchange-specific assumptions (NSE session hours, `.NS` suffix conventions) are already isolated in `config.py` and `market_data/session.py`; a second market (e.g., US equities) would be a new config profile plus a second session-rules module, following the same `MarketDataProvider` abstraction pattern.
- **A broker-API `MarketDataProvider` implementation** (e.g., Zerodha, Upstox) — the abstraction (`market_data/provider.py`) already anticipates this; a new provider class registered in `market_data/registry.py` would extend live-data quality without touching any analysis code. (Actual order execution remains explicitly out of scope regardless.)
- **Optional local-LLM narrative polish** — explicitly discussed and deliberately deferred during design: a local (Ollama-style) model could someday *rephrase*, but never *generate*, the already-value-bound evidence sentences, preserving the zero-hallucination guarantee while improving prose variety.
- **Exchange-ranked (not fixed-cutoff) cap-size classification**, if a suitable free bulk-ranking data source is ever found.
- **Exponential backoff / adaptive request pacing** for the scanner's concurrent fetch path, to better respect Yahoo's rate limits during very large or very frequent scans.
- **Desktop packaging** (e.g., a thin pywebview/Tauri wrapper around the existing localhost server) — the application is already fully local-first, so this would be a packaging layer only, not an architecture change.

---

# 18. Beginner Guide

*Pretend you have never traded before. Here is exactly how to use this application from Day 1.*

## Day 1: Just look, don't act

1. Launch the app. Go through the 8-step onboarding fully — it is short and specifically written for someone with zero background.
2. Land on the Market Scanner. Don't try to understand every number yet. Just click into one card that shows a "Strong Setup" or "Very Strong Setup" label.
3. On the detail page, read the **"Explain Like I'm New"** card first, before anything else on the page. It answers exactly four questions in plain English: what happened, why it matters, what you'd do, and what would prove the idea wrong.
4. Open the **"Learn"** section on the same page and read every card. These are short, self-contained explanations of the specific concepts (VWAP, support/resistance, why the stop is where it is) that this particular setup involves.

## Which pages to use first

- **Market Scanner** (`/`) and its detail pages — this is where the beginner-friendly explanations live, and it's the intended starting point.
- **Help** (`/help`) — the glossary, if you hit an unfamiliar term anywhere else in the app.
- **Settings** (`/settings`) — set your (paper) capital and risk % once, early on, since every position-size number elsewhere in the app depends on it.

## Which pages can be ignored initially

- **Analytics** — meaningless with zero or very few trades logged; come back once you have at least a handful of closed trades in the Journal.
- **Market Overview** and **Dashboard** — these are monitoring surfaces for someone already actively tracking a personal watchlist; not essential in the first week.
- **Trade Analysis's interval picker and indicator matrix** — dense, technical detail meant for someone already comfortable with the basics; the Scanner Detail page's simpler layout covers the same ground more gently.

## Common beginner mistakes, and how this app tries to prevent them

- **Mistake: treating "confidence" as "chance of winning."** The app repeats, everywhere the number appears, that confidence is evidence agreement, not a probability of profit. Read that phrase until it's automatic.
- **Mistake: chasing a price that's already moved.** The Scanner's own beginner content includes a specific "why you should avoid chasing the price" explanation, and the trade-plan checklist's first step is always "wait until price reaches the entry zone" — not "buy right now."
- **Mistake: moving your stop-loss wider after you're already in a losing position.** This is one of the ten fixed mistake tags in the Journal (`moved_stop_wider`) — specifically so it can be tracked and, over time, shown to be costing real R in the Analytics breakdown.
- **Mistake: risking too much on one trade.** Position sizing is never left to guesswork — it is computed for you from your capital and risk % and the actual stop distance, every time.
- **Mistake: not knowing when a trade idea has been proven wrong.** Every analysis includes explicit "invalidations" — concrete, checkable price levels that, if crossed, mean the original idea is no longer valid. Read this section every time, not just the entry/stop/target.
- **Mistake: over-trading in a choppy market.** The app's NO_TRADE verdict exists specifically to say "conditions here can't support a trade today" — when you see it, the disciplined action is to do nothing, and the app tells you so directly.

---

# 19. Complete Example

*A complete hypothetical trade, walked through every step, using the application exactly as designed.*

**Scanner.** A user opens the Market Scanner on a weekday morning. Under "Top Intraday Opportunities," a card for `HCLTECH.NS` shows: score 79, label "Strong Setup," verdict BUY, entry ₹1168.06, stop ₹1168.28 (recommended stop basis note visible), target ₹1179.59, RR ~1.5, tags `[High Volume, Large Cap, Low Risk]`, and a one-line reason summary: *"EMA20 (1156.79) crossed above EMA50 (1155.20) this candle."*

**Candidate found.** The user clicks the card, landing on `/scanner/HCLTECH.NS?mode=intraday`.

**Analysis.** The Scanner Detail page shows the full picture: a candlestick chart with VWAP/SMA/support-resistance overlays and the plan's entry/stop/target lines drawn on it; a confidence gauge reading 79%, labeled "high"; the full reasoning panel listing every reason (e.g., "RSI at 62.8 shows buyers firmly in charge of recent candles," "Volume ratio is 1.4x the recent average — real participation") and every counter-argument (e.g., "CCI at 96.37" — noted but not disqualifying); the invalidation list (e.g., "A close below the slow EMA (1155.20) removes the trend argument").

**Entry.** The trade-plan card states the entry zone (near the current price), the recommended stop (₹1168.28, computed via whichever of the four candidates — ATR/swing/support/EMA — came out tightest beyond the noise floor, with the specific basis named), and the target ladder (T1/T2/T3 with individual RR figures). The beginner checklist spells this out as: *"Wait until price reaches the entry zone (near 1168.06). Confirm that volume remains above its recent average... Enter only after that confirmation... Immediately place the suggested stop-loss at 1168.28..."*

*(Because the user's actual watchlist also contains HCLTECH.NS and this exact BUY condition genuinely fired on the live 15-minute rule engine, this signal was **also independently logged to the real paper-trading Journal** the moment `pipeline.get_ticker_snapshot()` last processed this ticker — the Scanner's own read is a parallel, read-only view of the same underlying evidence, not the thing that created the journal entry.)*

**Stop Loss.** ₹1168.28, chosen because it was the tightest of the four computed candidates that still cleared the ATR-based noise floor (at least half an ATR away from entry) — meaning it's close enough to keep risk small, but not so close that ordinary candle noise would trigger it.

**Target.** T1 at ₹1179.59, derived from the nearest real resistance level the swing-structure detector has confirmed above current price — not an arbitrary percentage.

**Trade Management.** The management plan panel states the exact breakeven trigger price (1R in favor) and the exact scale-out trigger price (50% of the way to T1). From this point forward, if this were a real logged journal trade, `journal/trade_manager.py` automatically checks these conditions on every new candle and executes them without the user doing anything — moving the live stop to entry once the breakeven trigger price is touched, marking 50% of the position closed once the scale-out trigger is touched.

**Exit.** The trade eventually closes when a later candle's range touches either the (possibly-moved) stop or the original target. `journal/evaluator.py` determines this from the plain OHLC data (conservatively assuming the stop was hit first if a single candle's range spans both). The `signals` row's `status` becomes `HIT_TARGET` or `HIT_STOP`, with `outcome_price` and `outcome_timestamp` recorded.

**Journal.** The user opens the Journal, finds the now-closed HCLTECH.NS trade, and opens its detail drawer. The event timeline shows: entry, the breakeven move (if it happened), the scale-out (if it happened), and the final close. The user writes a note ("followed the plan exactly, no hesitation"), tags no mistakes (since none occurred), sets emotion to "calm," marks "followed plan: yes," and rates it 5/5.

**Weekly Review.** At the end of the week, the user opens Analytics. The equity curve shows this trade's contribution to the week's cumulative R. The daily calendar heatmap shows the day it closed. The "by mistake tag" table shows a growing "(no mistakes tagged)" bucket alongside whatever tagged mistakes occurred on other trades that week — a direct, numeric comparison of disciplined vs. undisciplined trades' actual R outcomes.

---

# 20. Explain Like I'm 18

*Same information, zero jargon. If you've never traded a single share in your life, start here.*

## What even is this thing?

Imagine a really smart spreadsheet that watches Indian stocks all day, does a bunch of math on the price and how many shares are being traded, and then says: "Hey, right now the evidence leans toward this stock going up" or "leans toward going down" or "honestly, nothing interesting is happening, don't bother." It writes down every time it thinks something's happening, and later checks whether it would have worked out — like keeping score in a video game, except the "game" is fake trading with fake money. It never actually buys or sells anything real. It's a practice tool.

## Why "evidence," not "prediction"?

Nobody — not this app, not a professional trader, not anyone — can actually know for certain what a stock's price will do next. What you *can* do is look at a bunch of clues (is the price trending up? are more people than usual buying it right now? is it near a price level where it's bounced before?) and see how many of those clues agree with each other. If ten different clues all point the same direction, that's *stronger evidence* than if only one does. That's all "confidence" means in this app — how many clues agree, not "how sure we are it'll work."

## The clues, explained like you're new

- **Trend** = is the stock climbing, falling, or just wobbling sideways? Imagine looking at the last hour of price movement zoomed out — if each little dip is higher than the last dip, and each little bump is higher than the last bump, that's an uptrend. Simple as that.
- **Volume** = how many shares changed hands. If a stock's price jumps but almost nobody actually traded it, that jump doesn't mean much — like a rumor nobody's actually acting on. If the price jumps AND a ton of people are buying, that's a real move.
- **Support** = a price level the stock has bounced *up* off of before, like a floor. **Resistance** = a price level it's bounced *down* off of before, like a ceiling. Traders watch these because if a stock stopped falling at ₹100 once, a bunch of people are watching ₹100 again, and that can become a self-fulfilling thing.
- **The stop-loss** = the price where, if the stock drops to it, you admit the idea was wrong and you get out, so you don't lose more than you planned. This app calculates that number for you using math (usually based on how much the stock normally wiggles around, or the nearest floor/ceiling), and always tells you WHY that specific number was picked.
- **The target** = where you'd consider taking profit, again based on a real ceiling the stock has hit before — not a random guess.

## Why the app never says "this will go up"

Because that would be lying. Nobody knows. Instead it says things like "current evidence favors buyers" — which is an honest, provable statement (you can go check the actual numbers it's talking about), versus "this stock will go up," which nobody can honestly promise.

## How to actually use it, step by step, on Day 1

1. Open the app. Click through the little intro tutorial — it's short.
2. You'll land on the **Market Scanner** — think of it as a leaderboard of stocks, ranked by how much evidence currently agrees on a direction. Higher score = more clues pointing the same way, not "more likely to make you money."
3. Click on a stock card that catches your eye.
4. On the page that opens, scroll straight to the box that says **"Explain Like I'm New."** It answers four simple questions: What happened? Why does it matter? What would I actually do? What would prove this idea wrong? Read that before anything else.
5. Scroll to the **"Learn"** box below it — it's a mini FAQ specifically about the concepts THIS stock's setup is using.
6. Notice the little numbered checklist — that's literally a step-by-step "what to do if you were actually trading this," written in plain instructions.

## What NOT to worry about yet

Ignore the giant table of 30 indicator numbers on the detailed pages at first — that's for later, once you already understand the basics. Ignore the "Analytics" page until you've got a handful of trades logged; a chart of zero trades doesn't tell you anything.

## The single most important habit this app is trying to teach you

Every trade that fires for real gets logged automatically. Later, you go back and label WHY it went the way it did — did you follow the plan, or did you chase the price, or move your stop wider because you got scared? That label matters, because months later, the app can show you, in cold hard numbers, exactly how much each of your bad habits has actually cost you. That's the whole point: not to predict the market, but to make YOU more disciplined by holding up a mirror to your own decisions.

## One thing to always remember

This app can never lose real money for you and can never make real money for you, because it never touches a real brokerage account. It's a flight simulator, not a plane. Use it to build good habits before you ever risk anything real — and even then, remember: nothing here is financial advice, and nothing here is a guarantee.
