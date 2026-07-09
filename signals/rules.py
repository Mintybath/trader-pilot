"""
signals/rules.py

The rule engine -- turns already-computed indicator values into one of
three explicit signals: BUY, SELL, or WAIT. Each rule is a fixed, small
list of conditions checked with plain boolean logic (AND), not a scoring
formula -- there is no "70% bullish" style output. A BUY needs every BUY
condition true; if even one is false, it doesn't fire. That's deliberate:
a rule you can read top to bottom and verify by hand beats a cleverer one
you have to trust blindly.
"""

from dataclasses import dataclass

import pandas as pd

from config import RSI_BEARISH_CROSS, RSI_BULLISH_CROSS, VOLUME_SPIKE_MULTIPLIER


@dataclass
class RuleResult:
    """
    The full, inspectable output of evaluating the rules against one candle.

    signal          : "BUY", "SELL", or "WAIT"
    buy_conditions  : dict[str, bool] -- every BUY condition and whether it
                       held on this candle (all True <=> signal == "BUY")
    sell_conditions : dict[str, bool] -- the SELL mirror
    values          : dict[str, float] -- the raw indicator numbers behind
                       the conditions, so an explanation can quote actual
                       values ("RSI is 58.3") instead of just true/false.

    Both condition dicts are always populated, even on a fired signal --
    that way a WAIT is just as legible as a BUY or SELL: you can see
    exactly which condition(s) on *each* side were missing.
    """

    signal: str
    buy_conditions: dict
    sell_conditions: dict
    values: dict


def evaluate(df: pd.DataFrame) -> RuleResult:
    """
    Evaluate the BUY/SELL/WAIT rules against the latest candle in `df`.

    Requires df to already have these columns computed (see indicators/):
        Close, vwap, rsi, macd_line, signal_line, vol_ratio
    and at least 2 rows -- the RSI-crossing condition needs the previous
    candle to know whether the cross just happened on *this* candle, rather
    than RSI simply already sitting above/below the threshold.

    BUY fires when ALL of:
        rsi_cross_up    : RSI was <= RSI_BULLISH_CROSS last candle and is
                          > RSI_BULLISH_CROSS now -- momentum just turned
                          bullish (a fresh cross, not "RSI happens to be
                          high").
        above_vwap      : Close > VWAP -- today's buyers are, on average,
                          paying more than the session's volume-weighted
                          average price, i.e. currently in control.
        volume_elevated : vol_ratio > VOLUME_SPIKE_MULTIPLIER -- this move
                          has real participation behind it, not a couple of
                          quiet trades nudging the price.
        macd_bullish    : macd_line > signal_line -- short-term momentum is
                          pulling above longer-term momentum.

    SELL is the exact mirror (RSI crossing down, below VWAP, macd_line <
    signal_line). volume_elevated is shared, since a real move can be
    elevated-volume in either direction.

    Structurally, BUY and SELL can never both fire on the same candle
    (above_vwap and below_vwap are mutually exclusive), so if neither does,
    the result is WAIT.
    """
    if len(df) < 2:
        raise ValueError("evaluate() needs at least 2 candles (current + previous)")

    current = df.iloc[-1]
    previous = df.iloc[-2]

    rsi_cross_up = previous["rsi"] <= RSI_BULLISH_CROSS and current["rsi"] > RSI_BULLISH_CROSS
    rsi_cross_down = previous["rsi"] >= RSI_BEARISH_CROSS and current["rsi"] < RSI_BEARISH_CROSS

    above_vwap = current["Close"] > current["vwap"]
    below_vwap = current["Close"] < current["vwap"]

    volume_elevated = current["vol_ratio"] > VOLUME_SPIKE_MULTIPLIER

    macd_bullish = current["macd_line"] > current["signal_line"]
    macd_bearish = current["macd_line"] < current["signal_line"]

    buy_conditions = {
        "rsi_cross_up": bool(rsi_cross_up),
        "above_vwap": bool(above_vwap),
        "volume_elevated": bool(volume_elevated),
        "macd_bullish": bool(macd_bullish),
    }
    sell_conditions = {
        "rsi_cross_down": bool(rsi_cross_down),
        "below_vwap": bool(below_vwap),
        "volume_elevated": bool(volume_elevated),
        "macd_bearish": bool(macd_bearish),
    }

    values = {
        "close": current["Close"],
        "vwap": current["vwap"],
        "rsi": current["rsi"],
        "rsi_prev": previous["rsi"],
        "macd_line": current["macd_line"],
        "signal_line": current["signal_line"],
        "vol_ratio": current["vol_ratio"],
    }

    if all(buy_conditions.values()):
        signal = "BUY"
    elif all(sell_conditions.values()):
        signal = "SELL"
    else:
        signal = "WAIT"

    return RuleResult(
        signal=signal,
        buy_conditions=buy_conditions,
        sell_conditions=sell_conditions,
        values=values,
    )
