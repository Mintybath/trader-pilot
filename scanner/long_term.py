"""
scanner/long_term.py

Daily-timeframe "investment thesis" analysis -- deliberately NOT the
intraday/swing rule engine. A long-term view isn't a paper day-trade
signal; it's a slower, accumulation-oriented read of the daily chart, so
this path never touches signals/rules.py's BUY/SELL trigger and never
journals anything (same read-only guarantee as scanner/snapshot.py -- no
db connection is even accepted here).

Everything is computed by the SAME reused building blocks as the rest of
the app: pipeline.build_indicators, indicators_ext.registry.enrich (plus
ema_long/EMA200, daily-only -- see indicators_ext/ema.py), structure.*,
structure_ext.*, and analysis.trade_plan.build_targets for the exit-zone
ladder (never an invented price target). Thesis/risk-factor sentences
follow the exact "no sentence without a bound value" discipline
analysis/confluence.py and analysis/narrative.py already established.
"""

from dataclasses import dataclass, field

import pandas as pd

from analysis.trade_plan import build_targets
from config import ADX_CHOP_THRESHOLD, EMA_LONG_PERIOD
from indicators_ext.ema import ema_long
from indicators_ext.registry import enrich
from market_data.cache import CandleCache
from market_data.registry import get_provider
from pipeline import FetchError, build_indicators
from structure.levels import nearest_levels
from structure.swings import classify_trend
from structure_ext.swing_points import swing_points
from structure_ext.zones import supply_demand_zones

LONG_TERM_INTERVAL = "1d"
LONG_TERM_PERIOD = "2y"
TRADING_DAYS_PER_WEEK = 5


@dataclass
class LongTermResult:
    ticker: str
    error: str | None = None
    current_price: float | None = None
    trend: str | None = None
    support: list = field(default_factory=list)
    resistance: list = field(default_factory=list)
    accumulation_zone: dict | None = None
    thesis_points: list = field(default_factory=list)
    risk_factors: list = field(default_factory=list)
    holding_horizon: dict | None = None
    exit_zones: list = field(default_factory=list)
    position_scaling: list = field(default_factory=list)
    candle_ts: str | None = None


def _evidence(df: pd.DataFrame, trend: str) -> tuple[list[str], list[str]]:
    """Value-bound thesis (bullish) and risk (bearish/caution) sentences --
    mirrors analysis/confluence.py's discipline (a sentence only exists if
    its number does) at a lighter, narrative weight appropriate for a
    long-term read rather than a scored verdict."""
    last = df.iloc[-1]
    close = float(last["Close"])
    thesis, risk = [], []

    if trend == "uptrend":
        thesis.append(
            "The daily chart is in a confirmed uptrend -- each recent swing high and swing low "
            "has printed higher than the one before it, the textbook definition of buyers staying in control."
        )
    elif trend == "downtrend":
        risk.append(
            "The daily chart is in a confirmed downtrend -- swing highs and lows have been printing "
            "lower, meaning sellers have been in control on this timeframe, not buyers."
        )
    else:
        risk.append(
            "The daily chart is currently range-bound rather than trending -- there's no confirmed "
            "long-term direction yet for a thesis to lean on."
        )

    ema200 = last.get("ema_long")
    if pd.notna(ema200):
        if close > ema200:
            thesis.append(
                f"Price ({close:.2f}) is above its {EMA_LONG_PERIOD}-day moving average ({float(ema200):.2f}) "
                "-- the long-term trend line many investors watch. Trading above it is the standard definition "
                "of a long-term uptrend."
            )
        else:
            risk.append(
                f"Price ({close:.2f}) is below its {EMA_LONG_PERIOD}-day moving average ({float(ema200):.2f}) "
                "-- the long-term trend context is not yet confirmed bullish."
            )

    ema_slow = last.get("ema_slow")
    if pd.notna(ema_slow) and pd.notna(ema200):
        if close > ema_slow > ema200:
            thesis.append(
                f"The medium-term average ({float(ema_slow):.2f}) also sits above the long-term one, "
                "confirming the medium- and long-term trends agree rather than conflict."
            )

    adx = last.get("adx")
    if pd.notna(adx):
        if adx >= ADX_CHOP_THRESHOLD:
            thesis.append(
                f"ADX is at {float(adx):.0f}, confirming this is a real, measurable trend rather than "
                "sideways drift."
            )
        else:
            risk.append(
                f"ADX is at {float(adx):.0f} (below {ADX_CHOP_THRESHOLD}), meaning the trend -- whatever "
                "its direction -- is not yet strongly established."
            )

    rsi = last.get("rsi")
    if pd.notna(rsi) and rsi >= 70:
        risk.append(
            f"RSI is at {float(rsi):.0f}, in overbought territory on the daily chart -- a pause or "
            "pullback here would not be unusual before any further advance."
        )

    if len(df) >= 6:
        obv_now, obv_then = last.get("obv"), df["obv"].iloc[-6]
        price_then = float(df["Close"].iloc[-6])
        if pd.notna(obv_now) and pd.notna(obv_then):
            obv_rising, price_rising = obv_now > obv_then, close > price_then
            if price_rising and obv_rising:
                thesis.append(
                    "On-balance volume has risen alongside price over the last several sessions -- "
                    "the advance has real buying volume behind it, not just a handful of quiet trades."
                )
            elif price_rising and not obv_rising:
                risk.append(
                    "Price has risen recently but on-balance volume has not kept pace -- the advance "
                    "may be running on lighter participation than the price move suggests."
                )

    return thesis, risk


def analyze_long_term(ticker: str, cache: CandleCache | None = None) -> LongTermResult:
    """`cache`, when provided, makes the daily fetch candle-boundary-aware
    (a new daily candle only closes once a day) -- see get_scan_snapshot's
    docstring for the same pattern."""
    try:
        if cache is not None:
            raw = cache.get_or_refresh(
                ticker,
                LONG_TERM_INTERVAL,
                lambda: get_provider().get_history(ticker, interval=LONG_TERM_INTERVAL, period=LONG_TERM_PERIOD),
            )
        else:
            raw = get_provider().get_history(ticker, interval=LONG_TERM_INTERVAL, period=LONG_TERM_PERIOD)
    except FetchError as e:
        return LongTermResult(ticker=ticker, error=f"could not fetch daily data ({e})")

    df = build_indicators(raw)
    if len(df) < EMA_LONG_PERIOD:
        return LongTermResult(
            ticker=ticker,
            error=f"not enough daily history yet for a long-term read (need {EMA_LONG_PERIOD}+ trading days).",
        )

    df = enrich(df)
    df["ema_long"] = ema_long(df["Close"])

    current_price = float(df["Close"].iloc[-1])
    trend = classify_trend(df)
    levels = nearest_levels(df, current_price)
    points = swing_points(df)
    zones = supply_demand_zones(df, points)

    thesis_points, risk_factors = _evidence(df, trend)

    # Accumulation zone: the nearest fresh demand zone below price, or the
    # highest support level as an honest fallback when no zone has formed.
    fresh_demand = [z for z in zones if z["type"] == "demand" and z["fresh"] and z["top"] <= current_price]
    if fresh_demand:
        zone = max(fresh_demand, key=lambda z: z["top"])
        accumulation_zone = {"low": zone["bottom"], "high": zone["top"], "basis": f"fresh demand zone ({zone['time']})"}
    elif levels["support"]:
        support_price = levels["support"][0]
        accumulation_zone = {
            "low": support_price * 0.99,
            "high": support_price * 1.01,
            "basis": f"nearest confirmed support ({support_price:.2f})",
        }
    else:
        accumulation_zone = None

    # Exit-zone ladder: reuse the same structural target-ladder logic the
    # intraday/swing plan uses, referenced against the accumulation zone
    # (not a tight stop -- long-term investing doesn't use one) purely so
    # each level's reward can be expressed relative to something concrete.
    reference_low = accumulation_zone["low"] if accumulation_zone else current_price * 0.95
    raw_targets = build_targets("BUY", current_price, df, stop_price=reference_low)
    exit_zones = [{"price": t["price"], "basis": t["basis"], "structural": t["structural"]} for t in raw_targets]

    holding_horizon = None
    if exit_zones:
        # Paced against the FARTHEST exit zone, not the nearest -- a
        # long-term horizon should reflect the fuller structural distance
        # this thesis is framed around, not the first, closest level (which
        # reads more like a swing-trade timeframe than an investment one).
        atr = df["atr"].iloc[-1] if "atr" in df.columns and pd.notna(df["atr"].iloc[-1]) else None
        if atr and atr > 0:
            distance = abs(exit_zones[-1]["price"] - current_price)
            trading_days = distance / atr
            weeks_low = (trading_days * 0.5) / TRADING_DAYS_PER_WEEK
            weeks_high = (trading_days * 1.5) / TRADING_DAYS_PER_WEEK
            holding_horizon = {
                "weeks_low": round(max(4, weeks_low)),
                "weeks_high": round(max(8, weeks_high)),
                "note": (
                    f"~{max(4, round(weeks_low))}-{max(8, round(weeks_high))} weeks to the farthest potential "
                    f"exit zone at the current ATR pace ({atr:.2f}/day) -- a pace estimate, not a promise of "
                    "arrival, and real moves rarely travel in a straight line."
                ),
            }

    position_scaling = []
    if accumulation_zone:
        position_scaling.append(
            f"Consider building the position in 2-3 tranches within the accumulation zone "
            f"({accumulation_zone['low']:.2f}-{accumulation_zone['high']:.2f}) rather than a single lump sum, "
            "so an early dip doesn't leave the full position committed at the least favorable price."
        )
    if exit_zones:
        position_scaling.append(
            "Consider scaling out partially near each potential exit zone rather than waiting for a single "
            "target -- locking in some gains as the thesis plays out rather than risking giving it all back."
        )
    if levels["support"]:
        position_scaling.append(
            f"Revisit this thesis if price closes below {levels['support'][0]:.2f} on a weekly basis -- "
            "that would break the support structure this plan depends on."
        )

    ts = df.index[-1]
    return LongTermResult(
        ticker=ticker,
        current_price=current_price,
        trend=trend,
        support=levels["support"],
        resistance=levels["resistance"],
        accumulation_zone=accumulation_zone,
        thesis_points=thesis_points,
        risk_factors=risk_factors,
        holding_horizon=holding_horizon,
        exit_zones=exit_zones,
        position_scaling=position_scaling,
        candle_ts=ts.isoformat() if hasattr(ts, "isoformat") else str(ts),
    )
