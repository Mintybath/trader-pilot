# Feature Reference

Every implemented feature in TraderPilot AI, with its purpose, internal mechanics, inputs, outputs, limitations, and an example. Features are grouped by subsystem. For page-by-page UI documentation, see [USER_GUIDE.md § Complete Platform Tour](USER_GUIDE.md#complete-platform-tour).

---

## Market data

### OHLCV candle fetching
- **Purpose:** Retrieve Open/High/Low/Close/Volume price history for a ticker.
- **How it works:** `data/fetch.py`'s `fetch_ohlcv()` validates the requested history period against Yahoo's documented per-interval limits *before* any network call, then calls `yfinance.Ticker(ticker).history(...)`.
- **Inputs:** ticker symbol, interval (`15m` by default for the core engine), period (`60d` by default).
- **Outputs:** a timestamped OHLCV table, tagged with each row's session date.
- **Limitations:** 15–20 minute delay; intraday intervals under 1 hour capped at 60 days of history; 1-minute candles capped at 7 days.
- **Example:** analyzing `RELIANCE.NS` on the Trade Analysis page triggers a fetch of its last 60 days of 15-minute candles.

### Symbol search
- **Purpose:** Find any tradable symbol by ticker or company name.
- **How it works:** Calls Yahoo Finance's free, keyless fuzzy search endpoint via `yfinance.Search`.
- **Inputs:** free-text query, result limit.
- **Outputs:** a list of matching symbols with name, exchange, and asset type.
- **Limitations:** Ranking is entirely Yahoo's own relevance score — it doesn't specially prefer NSE listings, so a differently-listed version of a company can outrank the intended NSE stock.
- **Example:** typing "reliance" in the topbar search returns `RELIANCE.NS` among other matches.

### Candle-boundary-aware caching
- **Purpose:** Avoid refetching data more often than a new candle could exist, while staying responsive.
- **How it works:** Computes the exact time the next candle for a given interval should close (from real NSE session hours) and only refetches after that point plus a short buffer.
- **Inputs:** ticker, interval.
- **Outputs:** cached or freshly-fetched data.
- **Limitations:** No exchange holiday calendar — a holiday is treated as a trading day (safe failure: stale-but-correct data is served).
- **Example:** scanning the same ticker twice within one 15-minute candle window returns the cached result instantly on the second scan.

---

## Watchlists

### Personal watchlist ("Default")
- **Purpose:** Track a curated set of tickers you personally follow.
- **How it works:** A database-backed list, seeded once from `config.WATCHLIST` on first run, editable via the Watchlist page.
- **Inputs:** ticker to add/remove, reorder actions.
- **Outputs:** the Watchlist page's table, and the Dashboard/Market Overview's per-ticker cards.
- **Limitations:** Separate from the Scanner Universe (below) — the two lists never sync automatically.
- **Example:** adding `HDFCBANK.NS` here makes it appear on your Dashboard's signal grid.

### Scanner Universe
- **Purpose:** The (larger, curated) set of tickers the Market Scanner evaluates every scan.
- **How it works:** A separate, protected watchlist (seeded from ~164 default NSE symbols spanning NIFTY 50, NIFTY Next 50, NIFTY Midcap 100, and major ETFs), editable via the Scanner API.
- **Inputs:** ticker to add/remove.
- **Outputs:** the pool of tickers every Market Scanner scan runs against.
- **Limitations:** Cannot be deleted as a list (protected), though individual tickers can be added/removed freely.
- **Example:** removing a ticker you're not interested in from the universe means it stops appearing in scan results, without affecting your personal watchlist.

### Favorites
- **Purpose:** A second protected, user-editable watchlist for flagging favorite symbols.
- **How it works:** Same underlying multi-watchlist schema as Default and Scanner Universe.
- **Limitations:** No dedicated management page exists in the current UI for this list — it's reachable via the API but not a distinct sidebar page.

### Recently viewed
- **Purpose:** Track tickers you've recently opened for analysis, regardless of which list (if any) they belong to.
- **How it works:** Every visit to a ticker's Trade Analysis page records it, capped to a fixed recent count.
- **Example:** searching for and opening `WIPRO.NS` once adds it to your recently-viewed list even if you never add it to any watchlist.

---

## Trading engine

### Rule-based signal trigger
- **Purpose:** Decide BUY, SELL, or WAIT for a ticker on its current candle.
- **How it works:** Four AND-combined conditions per side (RSI fresh-cross, price vs. VWAP, elevated volume, MACD line vs. signal) — see [USER_GUIDE.md § Every Indicator](USER_GUIDE.md#every-indicator) for the exact thresholds.
- **Inputs:** the latest computed indicator values for a candle.
- **Outputs:** BUY, SELL, or WAIT; if BUY/SELL, a new row in the Journal.
- **Limitations:** All four conditions must be true simultaneously — a near-miss on one condition produces no signal at all, with no partial credit.
- **Example:** RSI crosses above 55, price is above VWAP, volume is 1.4× average, and MACD is bullish → a BUY signal fires and logs to the Journal.

### Confluence scoring / confidence
- **Purpose:** Express how much independent evidence agrees with a verdict.
- **How it works:** Collects up to 24 pieces of evidence across six families (momentum, trend, volume, volatility, structure, patterns), caps each family's contribution, and computes confidence as the aligned share of the total capped score.
- **Inputs:** the full extended-indicator/structure/pattern bundle for the current candle.
- **Outputs:** a 0–100 confidence number and a high/moderate/low band.
- **Limitations:** Never a probability of profit — purely a measure of evidence agreement. Only runs in the web app, not the plain CLI.
- **Example:** a BUY with RSI, MACD, EMA alignment, ADX, and a bullish engulfing pattern all agreeing scores higher than a BUY where only the four rule-engine conditions technically fired.

### NO_TRADE detection
- **Purpose:** Explicitly flag when the market itself is too choppy/quiet to trust any setup.
- **How it works:** When the rule engine returns WAIT, checks whether ADX is below 20 *and* relative volume is below 0.8× simultaneously; if so, upgrades the verdict to NO_TRADE.
- **Limitations:** Only ever applies on top of a WAIT — never overrides an actual BUY/SELL trigger.
- **Example:** a stock drifting sideways on thin volume shows NO_TRADE rather than a plain WAIT, explicitly telling you conditions aren't worth watching closely right now.

### Trade plan generation
- **Purpose:** Turn a verdict into a concrete, actionable plan.
- **How it works:** Computes up to three targets from real support/resistance structure (falling back to R-multiple projections, explicitly flagged as non-structural, once real structure runs out), an ATR-based expected holding time, and a list of concrete invalidation conditions.
- **Outputs:** entry, target ladder with per-target risk-reward, expected holding time, invalidation list.
- **Limitations:** Holding time is explicitly labeled "a pace estimate, not a promise of arrival."

### Deterministic narrative
- **Purpose:** Explain a verdict in plain English.
- **How it works:** Sorts the same Evidence objects used for scoring into reasons (agreeing), counter-arguments (disagreeing), and neutral observations — never generates new sentences.
- **Limitations:** Cannot express anything beyond what's already been computed — this is a deliberate constraint, not a shortcoming.

---

## Market structure and pattern detection

See [USER_GUIDE.md § Every Indicator](USER_GUIDE.md#every-indicator) and the Scanner/Trade Analysis pages' Structure and Patterns panels for full lists. All structure detectors (trend, support/resistance, Break of Structure/Change of Character, liquidity zones, order blocks, fair value gaps, supply/demand zones, trendlines) and pattern detectors (9 candlestick patterns, 11 chart patterns) are rule-based geometric/numeric tests over the same underlying confirmed swing-point sequence — never machine-learned.

---

## Risk management

### Position sizing
- **Purpose:** Compute how many shares a trade would use.
- **How it works:** Fixed-fractional sizing — `min(risk budget ÷ stop distance, capital ÷ entry price)`, floored to a whole share count.
- **Inputs:** capital, risk % per trade, entry price, stop price.
- **Outputs:** share count, capital allocated, % of capital allocated.
- **Limitations:** No margin/leverage modeling — position size is capped at what capital can outright afford.
- **Example:** ₹100,000 capital, 1% risk, entry ₹500, stop ₹490 → risk budget ₹1,000 ÷ ₹10 stop distance = 100 shares (assuming affordable).

### Stop-loss engine
- **Purpose:** Recommend a defensible stop-loss price.
- **How it works:** Computes four candidates (ATR-multiple, last swing, support/resistance, EMA), discards any on the wrong side of entry, and recommends the tightest one that still clears a volatility-based noise floor.
- **Limitations:** If no candidate clears the noise floor, the nearest one is used anyway, explicitly flagged as not clearing it.

### Target ladder & risk-reward
- **Purpose:** Identify realistic profit-taking levels and quantify the trade's reward relative to its risk.
- **How it works:** Walks the nearest real support/resistance levels in the trade's direction; computes reward ÷ risk per target.

### In-trade management (breakeven, scale-out, trailing stop)
- **Purpose:** Automate disciplined trade management as a paper trade progresses.
- **How it works:** On every new candle, checks whether price has moved 1R in favor (moves stop to breakeven) or covered 50% of the distance to target (marks 50% of the position scaled out); a trailing stop (2× ATR) applies once past breakeven.
- **Outputs:** automated `trade_events` rows, and matching plain-English explanations.
- **Limitations:** No trend-reversal exit rule — the automated manager only ever exits on stop, target, or breakeven; it doesn't close a trade early just because the structural trend classification flips.

### Live Trade Assistant (thesis status)
- **Purpose:** A plain-English, purely informational read of whether an open trade's original trend context still holds — without adding any new auto-exit behavior.
- **How it works:** `journal.trade_manager.thesis_status()` compares the trend classification recorded at the moment a signal was logged (`signals.trend_at_entry`, a nullable column populated going forward) against the ticker's current trend, freshly read. Returns one of "improving" (trend has strengthened in the trade's favor since entry), "weakening" (trend has flipped against the position, or a directional entry has cooled to a range), "unchanged" (no meaningful change), or "unknown" (no entry-time trend recorded, e.g. a trade logged before this feature shipped, or current data couldn't be read).
- **Outputs:** shown on the Dashboard's open-trades panel, the Journal's open-trades list, and a trade's detail drawer.
- **Limitations:** Purely descriptive — it never closes a trade, moves a stop, or writes a `trade_events` row; the automated manager above remains the only thing that can act. Only available for trades logged after this feature shipped (older open trades honestly report "unknown" rather than a guessed status).
- **Example:** a BUY logged with `trend_at_entry: "uptrend"` shows "weakening" once the ticker's current trend reads "downtrend," with the specific flip named in plain English.

### Daily loss guard / open exposure guard
- **Purpose:** Flag when you've hit your own configured risk limits, and — when breached — actually stop new signals from being journaled.
- **How it works:** Sums today's realized R across closed trades against `max_daily_loss_pct`; counts open trades against `max_open_trades`. This is the one real hard gate in the app: `pipeline.get_ticker_snapshot()` — the only code path that ever journals a signal — checks both limits *before* logging, using your real account settings, for every ticker on every run (CLI and web alike). If either is breached, the rule engine's trigger is **not** journaled, and the reason is surfaced explicitly (`blocked_reason`) rather than silently doing nothing.
- **Outputs:** a status flag (`/api/v1/risk/status`) and, when breached at signal time, an explicit "not journaled" message naming which limit was hit and by how much.
- **Limitations:** Only these two limits are hard-gated. Sector exposure and leverage are **not** — this app has no sector metadata anywhere and never models margin/leverage (position sizing is always capped at cash-affordable shares), so gating either would be a fake control with nothing real behind it.
- **Example:** three full -1R losses today at 1% risk each reach a 3% daily loss limit exactly; a fourth ticker's BUY trigger that candle still fires and is fully explained, but is not added to the Journal, with the explanation stating the daily loss limit was already reached.

---

## Journal

### Automatic signal logging
- **Purpose:** Record every real trigger, automatically.
- **How it works:** `pipeline.get_ticker_snapshot()` writes a new `signals` row the moment the rule engine fires, idempotently (never double-logs the same candle).
- **Limitations:** Only the core analysis path (Trade Analysis / CLI) can trigger this — the Scanner never does.

### Outcome tracking
- **Purpose:** Determine whether an open trade hit its stop or target.
- **How it works:** Walks each open trade's subsequent candles; if a single candle's range spans both stop and target, conservatively assumes the stop was hit first.

### Trade notes
- **Purpose:** Let you record your own reflection on a trade.
- **Inputs:** free text, mistake tags (10 fixed options), an emotion tag (6 fixed options), a followed-plan boolean, a 1–5 rating.
- **Outputs:** feeds the Analytics "by mistake tag" breakdown.
- **Limitations:** the mistake-tag and emotion vocabularies are fixed and closed — you cannot invent your own tag (by design, so aggregation stays honest rather than fuzzy-matching free text).

---

## Analytics

All figures in R-multiples only (see [GLOSSARY.md](GLOSSARY.md#risk-and-r-multiples) if unfamiliar). Covers: win rate, net R, profit factor, expectancy, average win/loss R, max drawdown, Sharpe ratio (shown only once ≥20 closed trades exist), streaks, an equity curve, an R-distribution histogram, a daily calendar heatmap, and breakdowns by ticker, signal direction, rule condition, and mistake tag. See [USER_GUIDE.md § Analytics](USER_GUIDE.md#analytics) for full detail on each.

### Personal Coach
- **Purpose:** Turn the journal into actionable coaching — real auto-detection where the data genuinely supports it, honest reliance on your own mistake tags everywhere else.
- **How it works:** `analytics/coach.py`'s `counter_trend_rate()` compares each closed trade's direction against its recorded `trend_at_entry` (only present for trades logged after the Live Trade Assistant shipped) to auto-detect counter-trend entries — the one pattern this app infers without any manual tagging. `mistake_trend()` adds a recency dimension to the existing mistake-tag breakdown, splitting each tag's trades into the most-recent 10 vs. the 10 before that to show whether a habit is improving or worsening. `top_coaching_insight()` picks the single most costly pattern (by net R) across both to headline.
- **Outputs:** a headline insight (or an honest "nothing found is costing you R yet"), the counter-trend read, and a per-tag improving/worsening/steady trend.
- **Limitations:** Only counter-trend entries are auto-detected. Patterns like "entering too early," "oversized positions," or "moved stop wider" have no reliable signal anywhere in the stored data (no position-size or post-entry price-excursion tracking exists in this journal) — the Coach reports on those exactly as self-tagged, never fabricating a detection that isn't really there. The trend comparison needs at least one trade in each of the two 10-trade windows to report anything beyond "not enough history yet."
- **Example:** "3 of your last 8 trades with recorded entry-trend data were entered against the prevailing trend, for a combined net -2.40R (vs. +1.10R from 5 with-trend trades)."

---

## Market Regime Detection

### Regime classification
- **Purpose:** Answer "what kind of day is this, market-wide?" before evaluating any individual stock.
- **How it works:** `regime/engine.py` fetches NIFTY and BANKNIFTY daily trend, India VIX, NIFTY's own intraday ADX/ATR%, and a universe-breadth figure, then `regime/classifier.py` derives three independent reads: a direction label (Strong/Weak Bull/Bear Trend, or Range Bound), a volatility label (High/Normal/Low), and a day-type label (Trend Day/Mean Reversion Day/Undetermined). A day can honestly carry several of these at once.
- **Inputs:** live NIFTY/BANKNIFTY/India VIX data, the Scanner Universe's own trend snapshots.
- **Outputs:** the three labels, plain-English reasoning for each, and a small set of suggested/caution strategy tags (reusing the Scanner's existing tag vocabulary).
- **Limitations:** Universe breadth is TraderPilot's own honest approximation of advance/decline breadth (computed from its own ~164-symbol universe) — real NSE-wide breadth and institutional participation proxies (e.g. delivery %) have no free data source and are not computed or estimated. Volatility bands are a documented judgment call, not an official exchange definition.
- **Example:** ADX at 19, just below the chop threshold, with NIFTY and BANKNIFTY both technically uptrending → "Range Bound," since there's no real trend to lean on regardless of direction.

### Market context evidence
- **Purpose:** Let an individual stock's analysis account for the broader market's condition, without ever overriding the rule engine's trigger.
- **How it works:** `analysis/confluence.py`'s `collect_evidence()` compares a ticker's own trend against the regime's direction label and the universe breadth figure, contributing 0–2 `market_context` evidence items — capped by the same per-family mechanism every other evidence family uses, so this can never dominate the confidence score on its own.
- **Limitations:** Contributes nothing when the regime itself is Range Bound (there's nothing for a single stock's trend to agree or disagree with) or when regime data couldn't be fetched at all — degrades silently rather than guessing.

---

## Scanner

### Concurrent universe scanning
- **Purpose:** Evaluate the full Scanner Universe quickly.
- **How it works:** `ThreadPoolExecutor` with 10 concurrent workers (network I/O-bound fetching), sharing the same candle cache as the rest of the app.
- **Limitations:** A cold scan of ~164 tickers can take up to roughly a minute; repeat scans within the same candle window are much faster.

### Opportunity scoring & ranking
- **Purpose:** Rank scanned tickers by evidence quality.
- **How it works:** BUY/SELL verdicts score by confidence directly; WAIT is capped at `min(45, confidence × 0.5)`; NO_TRADE always scores 0. Results sort by score, descending.

### Trade Quality / Star Rating
- **Purpose:** Replace a bare 0–100 score with an explicit, gated ★☆☆☆☆–★★★★★ quality label, so a high score alone can't claim the top rating without also clearing a concrete evidence-quality bar.
- **How it works:** `scanner/quality.py` maps the same score bands used for score labels onto stars 1–4 (Ignore/Weak/Good/Excellent). The 5th star ("Elite") requires an *additional* explicit gate on top of a ≥85 score: trend-family evidence agrees with the verdict, volume-family evidence agrees, today's market regime agrees, the first target's risk-reward clears 1.5:1, no opposing support/resistance level sits within 1 ATR of entry, and no single counter-argument carries enough weight to count as a major warning sign. A family with no evidence at all (e.g. `market_context` on a Range Bound day) counts as agreeing, not failing, since there's nothing to disagree with.
- **Outputs:** `stars`, `star_label`, and — for results in the Elite score band — `elite_gate` (a pass/fail breakdown of all six conditions) and, if one failed, `why_not_elite` naming exactly which one.
- **Limitations:** A high score with a poor risk-reward or a level sitting right in the way will cap at 4-star "Excellent," never 5-star "Elite," no matter how strong the raw evidence agreement is — this is by design, not a bug.
- **Example:** a 92-scored BUY setup with only 0.3–0.6:1 risk-reward on its targets (below the 1.5:1 bar) and resistance sitting inside 1 ATR of entry stays at 4 stars, with `why_not_elite` naming the risk-reward shortfall.

### Why this stock?
- **Purpose:** Explain why one scan result ranks above the very next one in the same sorted list.
- **How it works:** After a scan sorts its results by score, each result (except the last) is compared to its immediate successor: which evidence families contributed the most additional bull/bear weight, translated into one comparative sentence (e.g. "scored higher than TICKER on trend alignment and volume confirmation"). Falls back to a confidence-percentage comparison when no single family clearly favors the higher-ranked result.
- **Limitations:** Only ever compares two results from the exact same scan (same mode, same universe, same candle window) — never claims one ticker will outperform another, only that more evidence currently agrees. Not available on the single-ticker detail route, only within a full ranked scan.

### Strategy tags & filtering
- **Purpose:** Let you narrow scan results to a specific style of setup.
- **How it works:** 14 boolean tags (Momentum, Breakout, Reversal, Pullback, Trend Following, Mean Reversion, Low Risk, High Volume, Large/Mid/Small Cap, ETF, Index, Crypto), each derived from already-computed values; multiple selected filters combine with AND logic.

### Day-Level Recommendation (NO TRADE Engine)
- **Purpose:** Answer "should I even be looking for trades today?" as one market-wide call, distinct from any single ticker's own verdict.
- **How it works:** `scanner/day_verdict.py::day_recommendation()` takes the combined intraday + swing scan results, excludes any errored tickers, and finds the single best star rating reached. TRADE if that best result is 4+ stars (Excellent/Elite); otherwise NO_TRADE. The reason names the best-available result either way, plus today's regime as supporting context (never the sole trigger — a qualifying setup is never vetoed by a poor regime read).
- **Outputs:** `verdict` ("TRADE"/"NO_TRADE"), `reason`, and the specific `best_ticker`/`best_stars`/`best_label` found.
- **Limitations:** Purely an aggregation over already-computed scan results — no new fetch, no new scoring. If every ticker in the universe errors (e.g. total data outage), it reports that honestly as NO_TRADE with the specific reason, rather than guessing.
- **Example:** on a day where the best result anywhere in the universe is 3 stars ("Good"), the banner reads "No scanned result reached Excellent or better today (best: TICKER at 3 star(s), 'Good')... Standing aside is the disciplined choice."

### Three scan modes
- **Intraday** — 15-minute candles, the full confluence pipeline.
- **Swing** — daily candles, the same pipeline.
- **Long-Term** — a separate investment-thesis path (accumulation zone, thesis points, risk factors, no BUY/SELL/WAIT verdict at all).

### Beginner explanation layer
- **Purpose:** Make a scan result understandable with no trading background.
- **How it works:** "Explain Like I'm New" (answers what happened / why it matters / what you'd do / what would prove it wrong), an 8-step trade-plan checklist, and a "Learn" Q&A section — all built from the same already-computed values as the rest of the analysis.

---

## Onboarding

- **Purpose:** Teach first-time users the core concepts before they see real data.
- **How it works:** An 8-step full-screen flow (ticker selection, timeframes, running an analysis, confidence, stop-loss, risk, trade tracking, journaling), skippable at any point, replayable from Settings.
- **Outputs:** sets `onboarding_complete` in Settings.

## Settings

See [API_REFERENCE.md § Settings](API_REFERENCE.md#settings) for the exact configurable keys, types, and ranges (capital, risk % per trade, max daily loss %, max open trades, refresh cadence, onboarding/motion flags).
