# Glossary

Every trading term and application-specific term used anywhere in TraderPilot AI, in one place. Terms are grouped by category; within a category they're alphabetical.

## Core concepts

| Term | Meaning |
|---|---|
| **Verdict** | The engine's conclusion for a ticker at the current candle: one of **BUY**, **SELL**, **WAIT**, or **NO_TRADE**. See below. |
| **BUY / SELL** | The rule engine's actual trigger fired — all four of its specific conditions were true on this candle (see [USER_GUIDE.md § Every Indicator](USER_GUIDE.md#every-indicator) and `signals/rules.py`). This is the only thing that ever logs a paper trade to the Journal. |
| **WAIT** | No trigger fired, but the market isn't classified as untradeable either — "watching for a setup," not "nothing is possible here." |
| **NO_TRADE** | The engine's explicit judgment that conditions themselves are poor for trading right now — specifically, low trend strength (ADX below 20) *and* low relative volume (below 0.8×) at the same time. Distinct from WAIT: WAIT means "no trigger yet," NO_TRADE means "even if something triggered, today's conditions are too choppy/quiet to trust it." |
| **Confidence** | A 0–100 score expressing how much of the computed evidence (indicators, structure, patterns) agrees with the verdict's direction. **It is never a probability of profit** — see [USER_GUIDE.md § Understanding Confidence vs Probability](USER_GUIDE.md#understanding-confidence-vs-probability). |
| **Confluence** | The practice of looking at many independent pieces of evidence together rather than any single indicator alone. TraderPilot's confluence engine (`analysis/confluence.py`) is what produces the confidence score. |
| **Evidence** | One computed fact (an indicator reading, a structural event, a detected pattern) that leans bullish, bearish, or neutral, and carries a weight. Every sentence of explanation in the app is built from one of these — nothing is ever invented. |
| **Evidence family** | Evidence is grouped into six families — momentum, trend, volume, volatility, structure, patterns — and each family's contribution to the confidence score is capped, so several correlated indicators (e.g. RSI, MACD, and Stochastic RSI all agreeing) can't inflate the score beyond what one independent family's worth of agreement should count for. |
| **Rule engine** | The specific, fixed set of four AND-conditions per side (`signals/rules.py`) that is the *only* code path that can log a real signal to the journal. Simple, auditable, and unrelated to the confidence score's calculation. |
| **Narrative / explanation** | The plain-English paragraph accompanying every analysis, assembled purely by selecting and sorting pre-built Evidence sentences — never generated freeform. |

## Price and volume indicators

See [USER_GUIDE.md § Every Indicator](USER_GUIDE.md#every-indicator) for full detail on how each is used.

| Term | Meaning |
|---|---|
| **RSI** (Relative Strength Index) | 0–100 scale measuring how aggressively a stock has been bought or sold recently. Traditionally, above ~70 is "overbought," below ~30 is "oversold." |
| **MACD** (Moving Average Convergence Divergence) | Compares a fast EMA of price to a slower one, plus a signal line. The MACD line crossing above its signal line suggests strengthening short-term bullish momentum. |
| **SMA** (Simple Moving Average) | A plain average of the last N closing prices. |
| **EMA** (Exponential Moving Average) | Like an SMA, but weights recent candles more heavily, so it reacts faster to new price action. |
| **VWAP** (Volume Weighted Average Price) | Today's average traded price, weighted by volume, resetting every session. Price above VWAP suggests today's average buyer is in control. |
| **Volume ratio** | The current candle's volume divided by its trailing 20-candle average. Above 1.0 means more participation than usual. |
| **Relative Volume (RVOL)** | Today's cumulative volume through the current candle, compared to the same elapsed time on prior sessions — a time-of-day-aware alternative to the plain volume ratio. |
| **ATR** (Average True Range) | How much a stock typically moves per candle, accounting for gaps. The main yardstick behind stop-loss sizing and holding-time estimates. |
| **ADX** (Average Directional Index) | Trend *strength*, 0–100, independent of direction. Below ~20 is considered choppy. |
| **OBV** (On-Balance Volume) | A running cumulative total that adds volume on up-closes and subtracts on down-closes — its *direction relative to price* matters, not its absolute value. |
| **Bollinger Bands / %B** | A moving-average midline with bands at a multiple of standard deviation around it; %B locates price within that envelope. |
| **Keltner Channels** | Similar to Bollinger Bands, but the envelope width is based on ATR instead of standard deviation. |
| **Donchian Channels** | The highest high and lowest low of the trailing N candles. |
| **Ichimoku Cloud** | A five-line system (Tenkan, Kijun, Senkou A/B "cloud," Chikou) used to read trend regime at a glance. |
| **Stochastic RSI** | A "stochastic of RSI" — where the current RSI sits within its own recent high/low range; more sensitive than plain RSI. |
| **CCI** (Commodity Channel Index) | Measures how far price has strayed from its own moving average, scaled by average deviation. |
| **MFI** (Money Flow Index) | A volume-weighted version of RSI. |
| **Pivot Points** | Fixed daily support/resistance levels computed from the previous session's high/low/close. |
| **Supertrend** | An ATR-based trailing line that flips sides when price closes through it — a simple, binary trend gauge. |
| **Parabolic SAR** | A series of accelerating dots that trail price, used as a trend/trailing-stop reference. |
| **Realized volatility / ATR%** | ATR expressed as a percentage of price, letting volatility be compared fairly across differently-priced stocks. |
| **Volume Profile** | An approximation of how much volume traded at each price level, producing a Point of Control (the busiest price) and a Value Area. |

## Market structure

| Term | Meaning |
|---|---|
| **Trend** | Classified from swing highs/lows: higher highs + higher lows = uptrend; lower highs + lower lows = downtrend; anything else = range. |
| **Support / Resistance** | Price levels where the stock previously stopped falling (support) or rising (resistance), based on confirmed swing points. |
| **Swing high / low** | A local price peak/trough confirmed by the candles around it — the basic building block every structure detector uses. |
| **Break of Structure (BoS)** | A close beyond the latest swing extreme in the trend's own direction — treated as trend-continuation evidence. |
| **Change of Character (CHoCH)** | The first close through the swing point that had been protecting the trend — the earliest objective warning that a reversal may be starting. |
| **Liquidity zone** | A cluster of equal or near-equal swing highs or lows, often watched as an area where stop orders are likely to be resting. |
| **Order block** | The last opposite-direction candle before an impulsive move — a rule-based marker for where significant buying/selling interest may have been filled. |
| **Fair Value Gap (FVG)** | A three-candle price imbalance where price skipped a band entirely; often revisited ("filled") later. |
| **Supply / demand zone** | A price band around a swing extreme, flagged as an area of prior significant selling (supply) or buying (demand) interest. |
| **Trendline / channel** | A line fitted through recent swing points via linear regression, used to describe the current slope of price action. |

## Patterns

| Term | Meaning |
|---|---|
| **Candlestick pattern** | A short (1–3 candle) price-action shape — e.g. Doji, Hammer, Engulfing, Morning/Evening Star — detected from candle geometry. |
| **Chart pattern** | A larger, multi-swing price shape — e.g. Double Top, Head and Shoulders, Triangle, Flag, Cup and Handle — detected from the confirmed swing-point sequence. |

## Trade planning and risk

| Term | Meaning |
|---|---|
| **Entry** | The price at which a trade plan assumes you enter — always the current close at the time of analysis. |
| **Stop-loss (stop)** | The price at which a trade idea is considered wrong and the position should be exited to limit loss. TraderPilot computes four candidates (ATR, swing, support/resistance, EMA) and recommends the tightest one that still clears a volatility-based "noise floor." |
| **Target** | A price at which profit could be taken, derived from real support/resistance structure where possible. |
| **Risk-Reward ratio (RR)** | Reward (distance from entry to target) divided by risk (distance from entry to stop) for a given target. |
| **R / R-multiple** | A trade's result expressed relative to what was originally risked. If you risked 5 points and the trade is up 5 points, that's "+1R." All of TraderPilot's analytics are expressed in R, never currency. |
| **Position size** | The number of shares a trade would use, computed from account capital, risk % per trade, and the stop distance. |
| **Risk % per trade** | The fraction of total capital you're willing to lose if a single trade's stop is hit — a Settings value. |
| **Capital allocation** | The rupee amount and percentage of capital a computed position size represents. |
| **Daily loss limit** | A configured ceiling (as a % of capital) on how much you're willing to lose across all trades in one day; once reached, the app flags that the disciplined action is to stop trading for the day. |
| **Max open trades** | A configured ceiling on how many paper trades can be open at once. |
| **Breakeven** | Moving a trade's live stop to its entry price once the trade has moved a set amount (1R by default) in its favor, so the trade can no longer become a loss. |
| **Scale out** | Closing part of a position (50% by default) once price has covered part of the distance to target (50% by default), while letting the rest run toward the original target. |
| **Trailing stop** | A stop that follows price at a fixed ATR-based distance once a trade is past its breakeven trigger. |
| **Invalidation** | A concrete, checkable condition (e.g., "a close below the slow EMA") that, if it happens, means the original trade idea no longer holds — distinct from simply hitting the stop. |
| **Expected holding time** | An ATR-pace estimate of how many candles/hours a trade might take to reach its first target — explicitly labeled a pace estimate, not a promise. |

## Journal and analytics

| Term | Meaning |
|---|---|
| **Journal** | The local, SQLite-backed log of every real (non-scanner) signal the rule engine has fired, plus its outcome. |
| **Open trade** | A logged signal whose outcome hasn't yet been determined (status `OPEN`). |
| **Trade event** | An automated in-trade action — moving to breakeven or scaling out — recorded separately from the trade's main entry/exit record. |
| **Mistake tag** | One of ten fixed labels (e.g. `chased_entry`, `moved_stop_wider`, `revenge_trade`) you can attach to a closed trade to flag your own behavior for later analysis. |
| **Emotion tag** | One of six fixed labels (`calm`, `confident`, `anxious`, `fomo`, `frustrated`, `bored`) describing how you felt during a trade. |
| **Win rate** | The percentage of closed trades that were profitable (positive R). |
| **Profit factor** | Gross winning R divided by gross losing R. |
| **Expectancy** | The average R result per trade — net R divided by the number of closed trades. |
| **Max drawdown** | The largest peak-to-trough decline seen on the cumulative-R equity curve. |
| **Equity curve** | A running cumulative sum of realized R, plotted in the order trades closed. |

## Market data and application terms

| Term | Meaning |
|---|---|
| **Ticker** | A stock's trading symbol, e.g. `RELIANCE.NS` (the `.NS` suffix marks NSE-listed instruments). |
| **Candle / OHLCV** | One time period's Open, High, Low, Close, and Volume data point. |
| **Interval** | The time period each candle represents — TraderPilot's core engine defaults to `15m` (15-minute candles). |
| **Watchlist** | A user-managed list of tickers. TraderPilot has multiple: the "Default" personal watchlist, "Favorites," and the Scanner's own "Scanner Universe" — all distinct lists. |
| **Scanner Universe** | The (default ~164-symbol) set of tickers the Market Scanner evaluates every scan — separate from your personal watchlist. |
| **Opportunity score** | The Scanner's 0–100 ranking number for a ticker in a given mode, derived from the confidence score (see [USER_GUIDE.md § Scanner](USER_GUIDE.md#scanner)). |
| **Strategy tag** | A boolean label (Momentum, Breakout, Pullback, Low Risk, High Volume, etc.) the Scanner attaches to a result, computed from already-known values — used for filtering. |
| **Paper trade** | A simulated trade recorded only in the local database — no real money or broker order is ever involved. |
| **Snapshot cache** | A short-lived (60-second default) server-side cache preventing redundant market-data fetches. |
| **Candle-boundary-aware cache** | A cache that only refetches once a new candle should genuinely exist, based on real NSE session timing, rather than on a flat timer. |
| **Market regime** | TraderPilot's market-wide "what kind of day is this" read, computed once and shared across every ticker's analysis — not a per-ticker concept. |
| **Direction label** | One of Strong/Weak Bull Trend, Strong/Weak Bear Trend, or Range Bound — from NIFTY and BANKNIFTY's own trend agreement plus ADX. |
| **Volatility label** | High, Normal, or Low — classified from India VIX, with NIFTY's own ATR% shown for cross-reference. |
| **Day type** | Trend Day, Mean Reversion Day, or Undetermined — whether the session's opening move held or reversed back through its own range. |
| **Universe breadth** | TraderPilot's own honest approximation of advance/decline breadth: the % of the scanned universe trending up minus the % trending down. Explicitly *not* real NSE-wide breadth (no free data source exists for that) — always labeled "universe breadth," never "NSE A/D." |
| **India VIX** | An index measuring the market's expected near-term volatility; used here only to classify today's volatility regime, via `^INDIAVIX`. |
