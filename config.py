"""
Central configuration for Trader Pilot.

This is the one file you should need to edit to change what the tool watches
or how strict its rules are. Every other module imports its settings from
here rather than hard-coding numbers, so if you want to experiment (e.g.
"what if I required volume > 1.5x average instead of 1.2x?") this is where
you do it.
"""

import os

# --- What to watch ---------------------------------------------------------

# NIFTY 50 index, Yahoo Finance ticker. Included in every report as a market
# backdrop (individual stocks tend to follow the index intraday).
INDEX_TICKER = "^NSEI"

# NSE stocks to generate signals for. Format is SYMBOL.NS (the ".NS" suffix
# tells yfinance/Yahoo this trades on the National Stock Exchange of India).
# Add/remove tickers freely -- these are just liquid large-caps to start with.
WATCHLIST = [
    "RELIANCE.NS",
    "TCS.NS",
    "HDFCBANK.NS",
    "INFY.NS",
    "ICICIBANK.NS",
]

# --- Data pull ---------------------------------------------------------

# Candle size. yfinance limits how far back it will give you intraday data:
# intervals under 1 hour (like this one) are only available for the last
# ~60 days. That's still plenty of candles to compute 14-20 period indicators
# and find recent swing highs/lows.
INTERVAL = "15m"

# How far back to pull on each call. "60d" is the max yfinance allows for
# a 15m interval -- pulling the max gives indicators (which need a warm-up
# window, e.g. RSI needs 14+ prior candles) as much history as possible.
PERIOD = "60d"

# --- Indicator parameters ---------------------------------------------------

RSI_PERIOD = 14  # standard RSI lookback (Wilder's original default)

MACD_FAST = 12  # fast EMA span
MACD_SLOW = 26  # slow EMA span
MACD_SIGNAL = 9  # EMA span of the MACD line itself, used as the signal line

SMA_PERIOD = 20  # simple moving average window

VOLUME_AVG_PERIOD = 20  # rolling window for "average volume" comparisons
VOLUME_SPIKE_MULTIPLIER = 1.2  # volume must exceed 1.2x its rolling average
# to count as "rising/elevated volume" in the rule engine.

# --- Market structure --------------------------------------------------

# A candle counts as a swing high/low if it's the highest/lowest point among
# itself and this many candles on *each* side. Higher = fewer, more
# significant swings; lower = more, noisier swings.
SWING_LOOKAROUND = 3

# --- Signal rule thresholds --------------------------------------------

# RSI crossing above this level (from at/below it) is treated as bullish
# momentum turning on. 55 is above the "50 = neutral" midpoint but well
# below the traditional "70 = overbought" line, so it flags a shift in
# momentum before the move is exhausted.
RSI_BULLISH_CROSS = 55

# Mirror of the above for bearish momentum: RSI crossing below this level
# (from at/above it). 45 sits below neutral, symmetric with 55.
RSI_BEARISH_CROSS = 45

# --- Paper trade stop/target placement ----------------------------------

# Small buffer added beyond a support/resistance level when using it as a
# stop, so the stop isn't sitting exactly on a price other traders are also
# watching. Expressed as a fraction of price (0.001 = 0.1%).
LEVEL_BUFFER_PCT = 0.001

# If no support/resistance level is found within a reasonable distance of
# entry (rare -- e.g. very early in a session with few swings formed yet),
# fall back to a fixed percentage stop/target instead of leaving the trade
# unprotected. The report always states explicitly when this fallback is
# used, rather than silently substituting it.
FALLBACK_STOP_PCT = 0.005  # 0.5% stop
FALLBACK_TARGET_PCT = 0.01  # 1.0% target

# --- In-trade management (journal/trade_manager.py) ---------------------

# "R" (or "R-multiple") measures a trade's progress relative to what was
# originally risked: if entry-to-stop distance was 5 and price has since
# moved 5 in your favor, that's "1R" of progress. Once a trade has moved
# this many R in its favor, the stop is moved to breakeven (entry price) --
# past this point the trade can no longer turn into a loss, only a smaller
# win or a scratch (breakeven exit).
BREAKEVEN_TRIGGER_R = 1.0

# Once price has covered this fraction of the distance from entry to the
# ORIGINAL target, take partial profit ("scale out") on part of the
# position rather than waiting for the full target and risking giving the
# gain back. 0.5 = halfway to target.
SCALE_OUT_TRIGGER_PCT_TO_TARGET = 0.5

# Fraction of the (paper) position closed when a scale-out fires. 0.5 =
# take half off, let the rest continue toward the original target.
SCALE_OUT_POSITION_PCT = 0.5

# --- Storage (Supabase) ---------------------------------------------------

# Postgres-backed storage via Supabase's REST layer (PostgREST) -- replaced
# the old local storage/journal.db SQLite file. Set these in the
# environment before starting the server or CLI; the schema itself lives in
# supabase/migrations/0001_init.sql and must be run once in the Supabase
# SQL Editor (PostgREST has no way to run DDL). The service_role key (not
# anon) is used everywhere here since this process is the trusted backend --
# see that migration file for the RLS lockdown that key bypasses.
SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")

# --- Dashboard (dashboard/app.py) ----------------------------------------

# Local-only port for the dashboard's Flask backend. Chosen to avoid 5000
# (macOS AirPlay Receiver commonly grabs it) and 3000/8080 (common
# collisions with other local dev tooling).
DASHBOARD_PORT = 5057

# How long a cached ticker snapshot is served before the next request
# triggers a fresh yfinance pull for that ticker (dashboard/cache.py). Well
# under the 15-minute candle interval -- so price still visibly moves as
# the current candle forms -- and far above "every second", so this never
# hammers Yahoo's free endpoint just because a browser tab is open.
DASHBOARD_REFRESH_SECONDS = 60

# ===========================================================================
# TraderPilot AI extended-analysis parameters (indicators_ext/, analysis/,
# risk/). Additive only -- nothing above this line changed, and the CLI
# reads nothing below it.
# ===========================================================================

# --- Extended indicator parameters (indicators_ext/) ----------------------

EMA_FAST_PERIOD = 20  # fast trend EMA
EMA_SLOW_PERIOD = 50  # slow trend EMA; the 20/50 pair is the classic gauge
EMA_LONG_PERIOD = 200  # long-term trend line, daily-timeframe only (scanner/long_term.py) --
# not part of indicators_ext.registry.enrich()'s universal bundle, since a
# "200-period EMA" on 15m candles is ~4 trading days, not a genuine
# long-term signal; wiring it in unconditionally would be honestly
# computed but misleadingly labeled on intraday charts.

ATR_PERIOD = 14  # Wilder's default lookback for Average True Range

ADX_PERIOD = 14  # Wilder's default for ADX / +DI / -DI
ADX_CHOP_THRESHOLD = 20  # ADX below this = "no real trend" (chop) context

BOLLINGER_PERIOD = 20  # SMA window for the band midline
BOLLINGER_STD = 2.0  # band width in standard deviations

KELTNER_PERIOD = 20  # EMA window for the channel midline
KELTNER_ATR_MULT = 2.0  # channel width in ATRs

DONCHIAN_PERIOD = 20  # highest-high / lowest-low lookback

ICHIMOKU_TENKAN = 9  # fast turn line
ICHIMOKU_KIJUN = 26  # base line; also the cloud's forward shift
ICHIMOKU_SENKOU_B = 52  # slow cloud boundary

STOCH_RSI_PERIOD = 14  # RSI lookback AND stochastic window over that RSI
STOCH_RSI_SMOOTH_K = 3  # SMA smoothing of the raw %K
STOCH_RSI_SMOOTH_D = 3  # SMA smoothing of %K into %D

CCI_PERIOD = 20  # Commodity Channel Index lookback

MFI_PERIOD = 14  # Money Flow Index lookback

SUPERTREND_PERIOD = 10  # ATR lookback for the Supertrend bands
SUPERTREND_MULT = 3.0  # band distance in ATRs

PSAR_STEP = 0.02  # Parabolic SAR acceleration step (Wilder's default)
PSAR_MAX_STEP = 0.2  # acceleration cap

VOLATILITY_PERIOD = 20  # window for realized-volatility gauges

VOLUME_PROFILE_BINS = 24  # price bins for the candle-approximated profile

# --- Market structure, smart-money concepts, and patterns (structure_ext/,
# patterns/) ----------------------------------------------------------------

# Two levels count as "equal" (equal highs/lows, double tops/bottoms,
# pattern symmetry) when they're within this fraction of price of each
# other. 0.002 = 0.2%.
STRUCT_EQ_TOLERANCE_PCT = 0.002

# An "impulse" (the strong move that validates an order block or flag pole)
# must cover at least this many ATRs within OB_IMPULSE_CANDLES candles.
OB_IMPULSE_ATR_MULT = 1.5
OB_IMPULSE_CANDLES = 3

# How many recent candles candlestick-pattern detection reports on. Older
# hits exist in the data but aren't actionable context for "now".
CANDLE_PATTERN_LOOKBACK = 10

# A candle body smaller than this fraction of its full range is a "doji"
# (indecision); a body larger than CANDLE_STRONG_BODY_PCT is a "strong"
# candle for engulfing/soldier-style patterns.
CANDLE_DOJI_BODY_PCT = 0.10
CANDLE_STRONG_BODY_PCT = 0.60

# Chart-pattern geometry: a fitted swing-line is "flat" when its slope over
# the pattern's span moves price less than this fraction; two lines
# "converge" when their slopes differ by more than it.
PATTERN_FLAT_SLOPE_PCT = 0.001

# Maximum number of swing points a chart pattern may span -- keeps
# detections recent and intraday-relevant instead of stitching together
# structures from weeks ago.
PATTERN_MAX_SWINGS = 12

# A chart pattern's vertical extent (top-to-neckline, channel height, cup
# depth) must be at least this fraction of price to be reported -- filters
# out "patterns" drawn on micro-noise that merely fell inside the equality
# tolerance. 0.004 = 0.4%.
PATTERN_MIN_DEPTH_PCT = 0.004

# --- Risk management defaults (risk/) --------------------------------------
# Fallbacks only: the dashboard's Settings page stores per-user overrides in
# the local settings table (userdata/store.py). The CLI reads none of these.

DEFAULT_CAPITAL = 100_000.0  # paper capital the calculators size against
DEFAULT_RISK_PCT_PER_TRADE = 0.01  # risk 1% of capital per trade
DEFAULT_MAX_DAILY_LOSS_PCT = 0.03  # stop trading after losing 3% in a day
DEFAULT_MAX_OPEN_TRADES = 3

ATR_STOP_MULT = 1.5  # ATR-based stop distance, in ATRs
TRAIL_ATR_MULT = 2.0  # trailing-stop distance, in ATRs
MIN_STOP_ATR_FRACTION = 0.5  # a stop nearer than half an ATR is inside noise

# --- Confluence engine (analysis/confluence.py) ----------------------------

# Per-family score cap: six correlated momentum oscillators all nodding
# along must not fake six independent confirmations.
CONFLUENCE_FAMILY_CAP = 2.0

# Confidence bands (evidence agreement, NOT probability of profit):
CONFIDENCE_HIGH = 70  # >= this % agreement -> "high"
CONFIDENCE_MODERATE = 55  # >= this -> "moderate", else "low"

# WAIT vs NO TRADE: with ADX below ADX_CHOP_THRESHOLD *and* relative volume
# below this, conditions for a trade can't develop -- stand aside entirely.
NO_TRADE_RVOL = 0.8

# --- Market data provider (market_data/) -----------------------------------

# The active MarketDataProvider (market_data/registry.py). "yahoo" is the
# only shipped implementation -- free and keyless, keeping the project's
# "must remain completely free" rule. Swapping this to a future provider
# (a broker API, a paid data vendor) changes nothing outside market_data/
# and does NOT affect cli.py/pipeline.py, which keep their own direct,
# always-free wire to data/fetch.py regardless of this setting -- see
# market_data/__init__.py for why.
MARKET_DATA_PROVIDER = "yahoo"

# --- Market Scanner (scanner/) ----------------------------------------------

# Concurrent worker threads for scanning the universe. Fetching is I/O-bound
# (network-dominated, ~0.9s/ticker measured), so threading -- not asyncio,
# which would require rewriting data/fetch.py's synchronous yfinance calls --
# is the right tool. Kept modest to stay a good citizen of Yahoo's free,
# keyless endpoint even at the largest configured universe size.
SCANNER_CONCURRENCY = 10

# Opportunity-score bands (scanner/scoring.py). Chosen so the five example
# scores from the spec each land in their intended label exactly:
# 92->Very Strong, 84->Strong, 73->Watchlist Candidate, 58->Neutral, <50->Avoid.
SCANNER_SCORE_VERY_STRONG = 85
SCANNER_SCORE_STRONG = 75
SCANNER_SCORE_WATCHLIST_CANDIDATE = 60
SCANNER_SCORE_NEUTRAL = 50

# Strategy-tag thresholds (scanner/tags.py) -- every tag is a boolean over
# an already-computed value, never a new indicator.
SCANNER_LOW_RISK_ATR_PCT_MAX = 0.02  # ATR under 2% of price = "Low Risk"
SCANNER_HIGH_VOLUME_RVOL_MIN = 1.5  # relative volume above this = "High Volume"
SCANNER_PULLBACK_EMA_PROXIMITY_PCT = 0.015  # within 1.5% of EMA20/50 = "Pullback" candidate

# Market-cap tag cutoffs (INR), an approximation of SEBI's ranking-based
# large/mid/small-cap methodology using fixed thresholds instead of a live
# "top 100 / next 150 / rest" universe ranking -- documented as an
# approximation because Yahoo's free tier has no bulk ranking feed to rank
# against; fixed cutoffs are the honest, buildable alternative.
SCANNER_LARGE_CAP_MIN_INR = 20_000 * 10**7  # >= ~20,000 Cr
SCANNER_MID_CAP_MIN_INR = 5_000 * 10**7  # >= ~5,000 Cr, below large-cap

# How often a full scan is allowed to re-run against the same universe --
# same candle-boundary-aware philosophy as market_data.cache.CandleCache,
# applied at the whole-universe level so concurrent dashboard loads share
# one scan instead of each triggering their own.
SCANNER_RESULT_TTL_SECONDS = 45

# --- Market Regime Detection (regime/) --------------------------------------

BANKNIFTY_TICKER = "^NSEBANK"
VIX_TICKER = "^INDIAVIX"

# India VIX bands used to classify today's volatility regime. These are a
# reasonable, commonly-cited split (VIX has historically spent most of its
# time in the low-teens), NOT an official NSE/exchange-defined threshold --
# documented as a judgment call, the same honesty precedent
# SCANNER_LARGE_CAP_MIN_INR's fixed-cutoff approximation already set.
VIX_LOW_MAX = 13.0  # at/below this = "Low" volatility
VIX_ELEVATED_MAX = 25.0  # above this = "High" volatility; between the two = "Normal"

# ADX at/above this (well above ADX_CHOP_THRESHOLD, which only asks "is
# there a trend at all") marks a *strong* trend day for regime
# classification, vs. a "weak" one that clears the chop bar but isn't
# emphatic.
REGIME_ADX_STRONG_THRESHOLD = 30

# Window (minutes) after the session open used to measure "opening
# strength" -- the % move from session open to price at the end of this
# window, and whether price later reverses back through that opening range
# (the Trend Day / Mean Reversion Day distinction).
REGIME_OPENING_WINDOW_MINUTES = 30

# The opening move must reach at least this % magnitude to be classified as
# a "strong open" at all (Trend Day or Mean Reversion Day); below this, the
# day type is reported as "Undetermined" rather than forcing a call on a
# move too small to mean anything.
REGIME_OPENING_STRENGTH_THRESHOLD = 0.003  # 0.3%

# How often the whole-market regime read is allowed to recompute. Set well
# above DASHBOARD_REFRESH_SECONDS because a regime read includes a full
# universe pass (for the breadth proxy) -- recomputing it on every single
# ticker analysis would be wasteful; "what kind of day is it" also doesn't
# meaningfully change candle-to-candle the way a single ticker's price does.
REGIME_RESULT_TTL_SECONDS = 300

# Universe breadth (% of the scanned universe trending up minus % trending
# down) beyond this magnitude counts as directional evidence in the
# confluence engine's market_context family -- this is an approximation of
# NSE-wide advance/decline breadth computed from TraderPilot's OWN scanned
# universe (not the real exchange, which has no free data feed for it), and
# is labeled "universe breadth" everywhere for that reason.
REGIME_BREADTH_SIGNIFICANT_PCT = 20.0

# --- Trade Quality / Star Rating (scanner/quality.py) -----------------------

# An "Elite" (5-star) setup's first target must clear at least this
# risk-reward ratio -- a high evidence score alone isn't enough if the
# reward on offer doesn't justify the risk.
ELITE_MIN_RISK_REWARD = 1.5

# A support/resistance level sitting closer than this many ATRs from entry,
# against the trade's own direction (e.g. resistance just above a BUY),
# disqualifies a setup from "Elite" -- room to run matters as much as the
# evidence behind the entry.
ELITE_LEVEL_BUFFER_ATR = 1.0

# A single counter-argument Evidence item with weight at or above this
# disqualifies a setup from "Elite" -- one strong piece of disagreeing
# evidence is a real warning sign, no matter how good everything else looks.
ELITE_MAX_COUNTER_WEIGHT = 1.0
