"""
patterns/candlesticks.py

Classic candlestick patterns, detected mechanically over the last
CANDLE_PATTERN_LOOKBACK candles. Definitions (body = |close - open|,
range = high - low, upper/lower wick = distance from body to high/low):

  doji              : body < CANDLE_DOJI_BODY_PCT of range -- indecision.
  hammer            : lower wick >= 2x body, upper wick <= body, after a
                      down-move (close below the close 3 candles ago).
  shooting star     : mirror of hammer, after an up-move.
  bullish engulfing : down candle then an up candle whose body fully
                      engulfs the previous body.
  bearish engulfing : mirror.
  bullish/bearish harami : a strong candle followed by a small body fully
                      inside it (potential exhaustion pause).
  morning star      : strong down candle, small-body pause, then a strong
                      up candle closing past the midpoint of the first.
  evening star      : mirror.
  three white soldiers / three black crows : three consecutive strong
                      same-direction bodies, each closing beyond the last.

"Strong" = body > CANDLE_STRONG_BODY_PCT of range. "After a down/up-move"
matters: a hammer in an uptrend is just a candle.
"""

import pandas as pd

from config import CANDLE_DOJI_BODY_PCT, CANDLE_PATTERN_LOOKBACK, CANDLE_STRONG_BODY_PCT


def _candle(df: pd.DataFrame, i: int) -> dict:
    o, h, l, c = (float(df[k].iloc[i]) for k in ("Open", "High", "Low", "Close"))
    rng = h - l
    body = abs(c - o)
    return {
        "open": o, "high": h, "low": l, "close": c,
        "range": rng,
        "body": body,
        "body_pct": body / rng if rng > 0 else 0.0,
        "upper_wick": h - max(o, c),
        "lower_wick": min(o, c) - l,
        "up": c > o,
        "down": c < o,
    }


def _hit(df: pd.DataFrame, i: int, name: str, direction: str, detail: str) -> dict:
    ts = df.index[i]
    return {
        "pattern": name,
        "direction": direction,
        "pos": i,
        "time": ts.isoformat() if hasattr(ts, "isoformat") else str(ts),
        "detail": detail,
    }


def candlestick_patterns(df: pd.DataFrame, lookback: int = CANDLE_PATTERN_LOOKBACK) -> list[dict]:
    """All pattern hits whose *final* candle falls in the last `lookback`
    candles, oldest first. Multiple patterns can legitimately share candles
    (an engulfing candle can also complete a morning star)."""
    hits = []
    start = max(2, len(df) - lookback)

    for i in range(start, len(df)):
        c0 = _candle(df, i)
        c1 = _candle(df, i - 1)
        c2 = _candle(df, i - 2)
        if c0["range"] == 0:
            continue
        downtrend_before = i >= 3 and c0["close"] < float(df["Close"].iloc[i - 3])
        uptrend_before = i >= 3 and c0["close"] > float(df["Close"].iloc[i - 3])

        if c0["body_pct"] < CANDLE_DOJI_BODY_PCT:
            hits.append(_hit(df, i, "doji", "neutral", f"body is {c0['body_pct']:.0%} of the candle's range"))

        # "Little to no opposite wick" is measured against the candle's
        # RANGE, not its body -- a textbook hammer's body is tiny, so any
        # body-relative cap would reject the cleanest examples.
        if c0["lower_wick"] >= 2 * c0["body"] and c0["upper_wick"] <= 0.15 * c0["range"] and c0["body"] > 0 and downtrend_before:
            hits.append(_hit(df, i, "hammer", "bullish", f"lower wick {c0['lower_wick']:.2f} vs body {c0['body']:.2f} after a decline"))

        if c0["upper_wick"] >= 2 * c0["body"] and c0["lower_wick"] <= 0.15 * c0["range"] and c0["body"] > 0 and uptrend_before:
            hits.append(_hit(df, i, "shooting_star", "bearish", f"upper wick {c0['upper_wick']:.2f} vs body {c0['body']:.2f} after an advance"))

        if c1["down"] and c0["up"] and c0["close"] > c1["open"] and c0["open"] < c1["close"]:
            hits.append(_hit(df, i, "bullish_engulfing", "bullish", f"up body {c0['open']:.2f}->{c0['close']:.2f} engulfs prior down body"))

        if c1["up"] and c0["down"] and c0["close"] < c1["open"] and c0["open"] > c1["close"]:
            hits.append(_hit(df, i, "bearish_engulfing", "bearish", f"down body {c0['open']:.2f}->{c0['close']:.2f} engulfs prior up body"))

        if c1["body_pct"] > CANDLE_STRONG_BODY_PCT and c0["body"] < c1["body"] * 0.5:
            inside = max(c0["open"], c0["close"]) < max(c1["open"], c1["close"]) and min(c0["open"], c0["close"]) > min(c1["open"], c1["close"])
            if inside:
                direction = "bullish" if c1["down"] else "bearish"
                hits.append(_hit(df, i, f"{direction}_harami", direction, "small body inside the prior strong body"))

        if (
            c2["down"] and c2["body_pct"] > CANDLE_STRONG_BODY_PCT
            and c1["body_pct"] < CANDLE_DOJI_BODY_PCT * 3
            and c0["up"] and c0["close"] > (c2["open"] + c2["close"]) / 2
        ):
            hits.append(_hit(df, i, "morning_star", "bullish", f"recovery close {c0['close']:.2f} above midpoint of the sell-off candle"))

        if (
            c2["up"] and c2["body_pct"] > CANDLE_STRONG_BODY_PCT
            and c1["body_pct"] < CANDLE_DOJI_BODY_PCT * 3
            and c0["down"] and c0["close"] < (c2["open"] + c2["close"]) / 2
        ):
            hits.append(_hit(df, i, "evening_star", "bearish", f"reversal close {c0['close']:.2f} below midpoint of the rally candle"))

        if all(c["up"] and c["body_pct"] > CANDLE_STRONG_BODY_PCT for c in (c2, c1, c0)) and c0["close"] > c1["close"] > c2["close"]:
            hits.append(_hit(df, i, "three_white_soldiers", "bullish", "three strong consecutive up closes"))

        if all(c["down"] and c["body_pct"] > CANDLE_STRONG_BODY_PCT for c in (c2, c1, c0)) and c0["close"] < c1["close"] < c2["close"]:
            hits.append(_hit(df, i, "three_black_crows", "bearish", "three strong consecutive down closes"))

    return hits
