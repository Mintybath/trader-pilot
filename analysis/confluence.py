"""
analysis/confluence.py

Signal engine v2: evidence collection + confluence scoring + verdict.

The original rule engine (signals/rules.py) remains the PRIMARY TRIGGER --
it alone decides BUY/SELL/WAIT and it alone writes to the journal, exactly
as before. What this module adds around it:

  * Evidence: every indicator/structure/pattern reading becomes a typed
    Evidence item whose sentence is built WITH its numbers at collection
    time -- a sentence physically cannot exist without its value.
  * Confluence: evidence is grouped into families (momentum, trend, volume,
    volatility, structure, patterns) with a per-family score cap, so six
    correlated oscillators can't impersonate six independent confirmations.
  * Confidence: the % of capped evidence weight agreeing with the verdict's
    direction. This is EVIDENCE AGREEMENT, never probability of profit.
  * NO TRADE: a WAIT is upgraded to NO TRADE when the market itself is
    untradeable (ADX below chop threshold AND relative volume dead) --
    "nothing to wait for here today" vs "watching for a trigger".
"""

from dataclasses import dataclass, field

import pandas as pd

from config import (
    ADX_CHOP_THRESHOLD,
    CONFIDENCE_HIGH,
    CONFIDENCE_MODERATE,
    CONFLUENCE_FAMILY_CAP,
    NO_TRADE_RVOL,
    REGIME_BREADTH_SIGNIFICANT_PCT,
    VOLUME_SPIKE_MULTIPLIER,
)
from regime.classifier import RegimeResult

FAMILIES = ("momentum", "trend", "volume", "volatility", "structure", "patterns", "market_context")

BULL, BEAR, NEUTRAL = 1, -1, 0


@dataclass
class Evidence:
    id: str
    family: str  # one of FAMILIES
    direction: int  # BULL / BEAR / NEUTRAL
    weight: float
    sentence: str  # built with the actual numbers, at collection time
    value: float | None = None  # headline number, for the UI's matrix view


@dataclass
class Confluence:
    verdict: str  # BUY / SELL / WAIT / NO_TRADE
    confidence: int  # 0-100 evidence agreement
    confidence_band: str  # high / moderate / low
    bull_score: float
    bear_score: float
    family_scores: dict
    evidence: list[Evidence] = field(default_factory=list)
    no_trade_reason: str | None = None


def _val(row: pd.Series, col: str) -> float | None:
    v = row.get(col)
    return float(v) if v is not None and pd.notna(v) else None


def collect_evidence(
    df: pd.DataFrame,
    trend: str,
    facts: dict,
    structure: dict,
    pattern_hits: list[dict],
    regime: RegimeResult | None = None,
) -> list[Evidence]:
    """
    Read the last candle of the enriched DataFrame plus the structure/
    pattern detections into Evidence items. Every item is guarded: no
    value, no evidence -- absence of data is silence, never a guess.

    `structure` is analysis/engine.py's dict: {"labels", "events",
    "liquidity", "order_blocks", "fvgs", "zones", "trendlines"}.

    `regime` (regime.engine.get_regime(), appended last and keyword-
    defaulted so no existing positional caller breaks) is TraderPilot's
    market-wide "what kind of day is this" read, shared across every
    ticker analysis -- when present and error-free it contributes 1-2
    `market_context` evidence items comparing THIS ticker's own trend
    against the broader regime. Absent or errored, it silently contributes
    nothing (same graceful-degradation convention as every other optional
    input here).
    """
    last = df.iloc[-1]
    prev = df.iloc[-2] if len(df) >= 2 else last
    close = float(last["Close"])
    items: list[Evidence] = []

    def add(id: str, family: str, direction: int, weight: float, sentence: str, value: float | None = None):
        items.append(Evidence(id=id, family=family, direction=direction, weight=weight, sentence=sentence, value=value))

    # ---- momentum ----------------------------------------------------------
    rsi = _val(last, "rsi")
    if rsi is not None:
        if rsi >= 60:
            add("rsi", "momentum", BULL, 1.0, f"RSI at {rsi:.1f} shows buyers firmly in charge of recent candles.", rsi)
        elif rsi <= 40:
            add("rsi", "momentum", BEAR, 1.0, f"RSI at {rsi:.1f} shows sellers dominating recent candles.", rsi)
        else:
            add("rsi", "momentum", NEUTRAL, 0.5, f"RSI at {rsi:.1f} is in the neutral zone -- momentum undecided.", rsi)

    macd_line, signal_line = _val(last, "macd_line"), _val(last, "signal_line")
    if macd_line is not None and signal_line is not None:
        gap = macd_line - signal_line
        direction = BULL if gap > 0 else BEAR if gap < 0 else NEUTRAL
        side = "above" if gap > 0 else "below"
        add("macd", "momentum", direction, 1.0,
            f"MACD line ({macd_line:.3f}) is {side} its signal line ({signal_line:.3f}).", gap)

    k, d = _val(last, "stoch_rsi_k"), _val(last, "stoch_rsi_d")
    if k is not None and d is not None:
        if k > d and k < 80:
            add("stoch_rsi", "momentum", BULL, 0.7, f"Stochastic RSI %K ({k:.0f}) is above %D ({d:.0f}) with room overhead.", k)
        elif k < d and k > 20:
            add("stoch_rsi", "momentum", BEAR, 0.7, f"Stochastic RSI %K ({k:.0f}) is below %D ({d:.0f}) with room below.", k)
        elif k >= 80:
            add("stoch_rsi", "momentum", NEUTRAL, 0.5, f"Stochastic RSI at {k:.0f} is stretched -- late to chase.", k)
        elif k <= 20:
            add("stoch_rsi", "momentum", NEUTRAL, 0.5, f"Stochastic RSI at {k:.0f} is washed out -- late to press shorts.", k)

    cci_v = _val(last, "cci")
    if cci_v is not None and abs(cci_v) > 100:
        direction = BULL if cci_v > 0 else BEAR
        side = "upside" if cci_v > 0 else "downside"
        add("cci", "momentum", direction, 0.6, f"CCI at {cci_v:.0f} marks unusually strong {side} pressure.", cci_v)

    # ---- trend --------------------------------------------------------------
    labels = structure.get("labels") or []
    seq = " -> ".join(labels[-4:]) if labels else "n/a"
    if trend == "uptrend":
        add("swing_trend", "trend", BULL, 1.2,
            f"Swing structure prints higher highs and higher lows (recent swings: {seq}) -- an uptrend by definition.")
    elif trend == "downtrend":
        add("swing_trend", "trend", BEAR, 1.2,
            f"Swing structure prints lower highs and lower lows (recent swings: {seq}) -- a downtrend by definition.")
    elif trend == "range":
        add("swing_trend", "trend", NEUTRAL, 0.8,
            f"Swing structure is range-bound (recent swings: {seq}) -- neither side making progress.")

    ema_f, ema_s = _val(last, "ema_fast"), _val(last, "ema_slow")
    if ema_f is not None and ema_s is not None:
        prev_f, prev_s = _val(prev, "ema_fast"), _val(prev, "ema_slow")
        crossed_up = prev_f is not None and prev_s is not None and prev_f <= prev_s and ema_f > ema_s
        crossed_down = prev_f is not None and prev_s is not None and prev_f >= prev_s and ema_f < ema_s
        if crossed_up:
            add("ema_cross", "trend", BULL, 1.2, f"EMA20 ({ema_f:.2f}) just crossed above EMA50 ({ema_s:.2f}) this candle.")
        elif crossed_down:
            add("ema_cross", "trend", BEAR, 1.2, f"EMA20 ({ema_f:.2f}) just crossed below EMA50 ({ema_s:.2f}) this candle.")
        elif ema_f > ema_s and close > ema_f:
            add("ema_stack", "trend", BULL, 1.0,
                f"Price ({close:.2f}) > EMA20 ({ema_f:.2f}) > EMA50 ({ema_s:.2f}) -- textbook bullish alignment.")
        elif ema_f < ema_s and close < ema_f:
            add("ema_stack", "trend", BEAR, 1.0,
                f"Price ({close:.2f}) < EMA20 ({ema_f:.2f}) < EMA50 ({ema_s:.2f}) -- textbook bearish alignment.")

    adx_v, plus_di, minus_di = _val(last, "adx"), _val(last, "plus_di"), _val(last, "minus_di")
    if adx_v is not None and plus_di is not None and minus_di is not None:
        if adx_v >= ADX_CHOP_THRESHOLD:
            direction = BULL if plus_di > minus_di else BEAR
            leader = "+DI" if plus_di > minus_di else "-DI"
            add("adx", "trend", direction, 0.9,
                f"ADX at {adx_v:.0f} confirms a real trend, led by {leader} ({max(plus_di, minus_di):.0f} vs {min(plus_di, minus_di):.0f}).",
                adx_v)
        else:
            add("adx", "trend", NEUTRAL, 0.8, f"ADX at {adx_v:.0f} (< {ADX_CHOP_THRESHOLD}) says there is no real trend to lean on.", adx_v)

    st_dir = _val(last, "st_direction")
    st_line = _val(last, "supertrend")
    if st_dir is not None and st_line is not None:
        if st_dir > 0:
            add("supertrend", "trend", BULL, 0.8, f"Supertrend is in uptrend mode, supporting from {st_line:.2f} below.", st_line)
        else:
            add("supertrend", "trend", BEAR, 0.8, f"Supertrend is in downtrend mode, capping from {st_line:.2f} above.", st_line)

    psar_dir = _val(last, "psar_direction")
    psar_v = _val(last, "psar")
    if psar_dir is not None and psar_v is not None:
        if psar_dir > 0:
            add("psar", "trend", BULL, 0.5, f"Parabolic SAR dots trail below price at {psar_v:.2f}.", psar_v)
        else:
            add("psar", "trend", BEAR, 0.5, f"Parabolic SAR dots sit above price at {psar_v:.2f}.", psar_v)

    senkou_a, senkou_b = _val(last, "senkou_a"), _val(last, "senkou_b")
    if senkou_a is not None and senkou_b is not None:
        cloud_top, cloud_bottom = max(senkou_a, senkou_b), min(senkou_a, senkou_b)
        if close > cloud_top:
            add("ichimoku", "trend", BULL, 0.7, f"Price ({close:.2f}) trades above the Ichimoku cloud ({cloud_bottom:.2f}-{cloud_top:.2f}).")
        elif close < cloud_bottom:
            add("ichimoku", "trend", BEAR, 0.7, f"Price ({close:.2f}) trades below the Ichimoku cloud ({cloud_bottom:.2f}-{cloud_top:.2f}).")
        else:
            add("ichimoku", "trend", NEUTRAL, 0.5, f"Price ({close:.2f}) is inside the Ichimoku cloud ({cloud_bottom:.2f}-{cloud_top:.2f}) -- transition zone.")

    # ---- volume -------------------------------------------------------------
    vol_ratio = _val(last, "vol_ratio")
    if vol_ratio is not None:
        candle_up = close >= float(last["Open"])
        if vol_ratio > VOLUME_SPIKE_MULTIPLIER:
            direction = BULL if candle_up else BEAR
            side = "up" if candle_up else "down"
            add("vol_ratio", "volume", direction, 1.0,
                f"This candle's volume is {vol_ratio:.1f}x its recent average on an {side}-close -- real participation.", vol_ratio)
        elif vol_ratio < 0.7:
            add("vol_ratio", "volume", NEUTRAL, 0.6, f"Volume at {vol_ratio:.1f}x average -- moves here lack conviction.", vol_ratio)

    rvol = facts.get("relative_volume")
    if rvol is not None:
        if rvol >= 1.5:
            add("rvol", "volume", NEUTRAL, 0.8, f"Session relative volume is {rvol:.1f}x -- unusually active, moves can extend.", rvol)
        elif rvol <= NO_TRADE_RVOL:
            add("rvol", "volume", NEUTRAL, 0.8, f"Session relative volume is only {rvol:.1f}x -- a quiet tape that rarely follows through.", rvol)

    if "obv" in df.columns and len(df) >= 6:
        obv_now, obv_then = _val(last, "obv"), _val(df.iloc[-6], "obv")
        price_then = float(df["Close"].iloc[-6])
        if obv_now is not None and obv_then is not None:
            obv_rising, price_rising = obv_now > obv_then, close > price_then
            if obv_rising and price_rising:
                add("obv", "volume", BULL, 0.6, "OBV is rising with price over the last 5 candles -- volume confirms the advance.")
            elif not obv_rising and not price_rising:
                add("obv", "volume", BEAR, 0.6, "OBV is falling with price over the last 5 candles -- volume confirms the decline.")
            elif price_rising and not obv_rising:
                add("obv_div", "volume", BEAR, 0.7, "Price is up over 5 candles but OBV is not -- the advance lacks volume behind it.")
            else:
                add("obv_div", "volume", BULL, 0.7, "Price is down over 5 candles but OBV holds up -- selling lacks volume behind it.")

    mfi_v = _val(last, "mfi")
    if mfi_v is not None:
        if mfi_v >= 80:
            add("mfi", "volume", BEAR, 0.5, f"MFI at {mfi_v:.0f} -- money flow overbought.", mfi_v)
        elif mfi_v <= 20:
            add("mfi", "volume", BULL, 0.5, f"MFI at {mfi_v:.0f} -- money flow oversold.", mfi_v)

    # ---- volatility -----------------------------------------------------------
    pct_b, bandwidth = _val(last, "bb_pct_b"), _val(last, "bb_bandwidth")
    if pct_b is not None:
        if pct_b > 1.0:
            add("bb", "volatility", NEUTRAL, 0.6, f"Close is outside the upper Bollinger band (%B {pct_b:.2f}) -- stretched, chasing is late.", pct_b)
        elif pct_b < 0.0:
            add("bb", "volatility", NEUTRAL, 0.6, f"Close is outside the lower Bollinger band (%B {pct_b:.2f}) -- stretched, pressing is late.", pct_b)
    if bandwidth is not None and "bb_bandwidth" in df.columns:
        recent_bw = df["bb_bandwidth"].dropna().tail(50)
        if len(recent_bw) >= 20 and bandwidth <= recent_bw.quantile(0.2):
            add("squeeze", "volatility", NEUTRAL, 0.7,
                f"Bollinger bandwidth ({bandwidth:.4f}) is in the tightest fifth of its recent range -- a squeeze that often precedes expansion.",
                bandwidth)

    gap = facts.get("gap")
    if gap is not None and gap["gap_direction"] != "none" and not gap["filled"]:
        side = "above" if gap["gap_direction"] == "up" else "below"
        add("gap", "structure", NEUTRAL, 0.6,
            f"Today's {gap['gap_pct']:+.2%} opening gap is unfilled -- the prior close ({gap['prev_close']:.2f}) remains a magnet {('below' if side == 'above' else 'above')}.")

    # ---- structure -------------------------------------------------------------
    events = structure.get("events") or []
    if events:
        last_event = events[-1]
        direction = BULL if last_event["direction"] == "bullish" else BEAR
        name = "break of structure" if last_event["event"] == "BOS" else "change of character"
        add("bos_choch", "structure", direction, 1.2,
            f"Most recent structure event: {last_event['direction']} {name} through {last_event['level']:.2f} ({last_event['time']}).")

    vwap = _val(last, "vwap")
    if vwap is not None:
        if close > vwap:
            add("vwap", "structure", BULL, 0.8, f"Price ({close:.2f}) holds above VWAP ({vwap:.2f}) -- today's average buyer is in profit.", vwap)
        else:
            add("vwap", "structure", BEAR, 0.8, f"Price ({close:.2f}) sits below VWAP ({vwap:.2f}) -- today's average buyer is underwater.", vwap)

    pivots = facts.get("pivot_points")
    if pivots is not None:
        if close > pivots["pivot"]:
            add("pivot", "structure", BULL, 0.4, f"Trading above the daily pivot ({pivots['pivot']:.2f}).")
        else:
            add("pivot", "structure", BEAR, 0.4, f"Trading below the daily pivot ({pivots['pivot']:.2f}).")

    open_fvgs = [g for g in (structure.get("fvgs") or []) if not g["filled"]]
    if open_fvgs:
        nearest = min(open_fvgs, key=lambda g: min(abs(close - g["top"]), abs(close - g["bottom"])))
        add("fvg", "structure", NEUTRAL, 0.4,
            f"An unfilled {nearest['type']} fair value gap sits at {nearest['bottom']:.2f}-{nearest['top']:.2f} ({nearest['time']}).")

    fresh_zones = [z for z in (structure.get("zones") or []) if z["fresh"]]
    for z in fresh_zones[-2:]:
        if z["type"] == "demand" and close > z["top"]:
            add(f"zone_{z['pos']}", "structure", BULL, 0.4, f"A fresh demand zone at {z['bottom']:.2f}-{z['top']:.2f} sits untested below.")
        elif z["type"] == "supply" and close < z["bottom"]:
            add(f"zone_{z['pos']}", "structure", BEAR, 0.4, f"A fresh supply zone at {z['bottom']:.2f}-{z['top']:.2f} looms untested above.")

    lines = structure.get("trendlines") or {}
    channel = lines.get("channel")
    if channel and lines.get("support") and lines.get("resistance"):
        lo, hi = lines["support"]["end"]["price"], lines["resistance"]["end"]["price"]
        if channel["direction"] == "rising":
            add("channel", "structure", BULL, 0.5,
                f"Swing highs and lows both fit a rising channel, currently spanning {lo:.2f}-{hi:.2f}.")
        elif channel["direction"] == "falling":
            add("channel", "structure", BEAR, 0.5,
                f"Swing highs and lows both fit a falling channel, currently spanning {lo:.2f}-{hi:.2f}.")

    # ---- patterns ----------------------------------------------------------------
    for hit in pattern_hits:
        if hit.get("direction") == "bullish":
            direction = BULL
        elif hit.get("direction") == "bearish":
            direction = BEAR
        else:
            continue
        label = hit["pattern"].replace("_", " ")
        anchor = hit.get("time") or (hit["swings"][0]["time"] if hit.get("swings") else "")
        add(f"pattern_{hit['pattern']}", "patterns", direction, 0.8,
            f"A {label} has formed ({anchor}) -- a {hit['direction']} pattern by its textbook definition.")

    # ---- market context (regime) ------------------------------------------------
    if regime is not None and not regime.error:
        bullish_regime = regime.direction_label in ("Strong Bull Trend", "Weak Bull Trend")
        bearish_regime = regime.direction_label in ("Strong Bear Trend", "Weak Bear Trend")
        strong_regime = regime.direction_label.startswith("Strong")
        regime_weight = 1.0 if strong_regime else 0.6
        backdrop = f"NIFTY: {regime.nifty_trend}, BANKNIFTY: {regime.banknifty_trend}"

        if bullish_regime and trend == "uptrend":
            add("regime_direction", "market_context", BULL, regime_weight,
                f"Today's market regime is {regime.direction_label} ({backdrop}) -- this stock's own uptrend aligns with it.")
        elif bearish_regime and trend == "downtrend":
            add("regime_direction", "market_context", BEAR, regime_weight,
                f"Today's market regime is {regime.direction_label} ({backdrop}) -- this stock's own downtrend aligns with it.")
        elif bullish_regime and trend == "downtrend":
            add("regime_direction", "market_context", NEUTRAL, 0.8,
                f"Today's market regime is {regime.direction_label} ({backdrop}) but this stock is trending down -- swimming against the broader market.")
        elif bearish_regime and trend == "uptrend":
            add("regime_direction", "market_context", NEUTRAL, 0.8,
                f"Today's market regime is {regime.direction_label} ({backdrop}) but this stock is trending up -- swimming against the broader market.")
        # Range Bound contributes no directional evidence -- there's nothing
        # for a single stock's trend to agree or disagree with.

        if regime.universe_breadth is not None:
            if regime.universe_breadth >= REGIME_BREADTH_SIGNIFICANT_PCT:
                add("regime_breadth", "market_context", BULL, 0.5,
                    f"Universe breadth is {regime.universe_breadth:+.0f} -- more of today's scanned universe is trending up than down.")
            elif regime.universe_breadth <= -REGIME_BREADTH_SIGNIFICANT_PCT:
                add("regime_breadth", "market_context", BEAR, 0.5,
                    f"Universe breadth is {regime.universe_breadth:+.0f} -- more of today's scanned universe is trending down than up.")

    return items


def score(evidence: list[Evidence]) -> tuple[float, float, dict]:
    """Bull and bear scores with the per-family cap applied, plus the
    per-family breakdown {family: {"bull", "bear"}} (pre-cap raw sums are
    capped per side per family)."""
    family_scores = {f: {"bull": 0.0, "bear": 0.0} for f in FAMILIES}
    for e in evidence:
        if e.direction == BULL:
            family_scores[e.family]["bull"] += e.weight
        elif e.direction == BEAR:
            family_scores[e.family]["bear"] += e.weight

    bull = sum(min(s["bull"], CONFLUENCE_FAMILY_CAP) for s in family_scores.values())
    bear = sum(min(s["bear"], CONFLUENCE_FAMILY_CAP) for s in family_scores.values())
    return bull, bear, family_scores


def decide(
    rule_signal: str,
    evidence: list[Evidence],
    adx_value: float | None,
    rvol: float | None,
) -> Confluence:
    """
    Verdict + confidence. rule_signal is signals/rules.py's output and is
    never overridden when it fires -- confluence only contextualizes it.
    """
    bull, bear, family_scores = score(evidence)
    total = bull + bear

    if rule_signal in ("BUY", "SELL"):
        verdict = rule_signal
        aligned = bull if rule_signal == "BUY" else bear
        confidence = int(round(100 * aligned / total)) if total > 0 else 50
        no_trade_reason = None
    else:
        choppy = adx_value is not None and adx_value < ADX_CHOP_THRESHOLD
        dead = rvol is not None and rvol < NO_TRADE_RVOL
        if choppy and dead:
            verdict = "NO_TRADE"
            no_trade_reason = (
                f"ADX at {adx_value:.0f} (below {ADX_CHOP_THRESHOLD}: no trend) and relative volume at "
                f"{rvol:.1f}x (below {NO_TRADE_RVOL}: no participation) -- conditions for a trade cannot "
                "develop in a market this quiet. Standing aside IS the disciplined position."
            )
        else:
            verdict = "WAIT"
            no_trade_reason = None
        confidence = int(round(100 * max(bull, bear) / total)) if total > 0 else 0

    band = "high" if confidence >= CONFIDENCE_HIGH else "moderate" if confidence >= CONFIDENCE_MODERATE else "low"

    return Confluence(
        verdict=verdict,
        confidence=confidence,
        confidence_band=band,
        bull_score=bull,
        bear_score=bear,
        family_scores=family_scores,
        evidence=evidence,
        no_trade_reason=no_trade_reason,
    )
