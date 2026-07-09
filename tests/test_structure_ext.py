"""
tests/test_structure_ext.py

Structure detectors verified on synthetic zigzag fixtures where the
expected swings, breaks, and zones are known by construction.
"""

import numpy as np
import pandas as pd

from structure_ext.bos_choch import structure_events
from structure_ext.fvg import fair_value_gaps
from structure_ext.liquidity import liquidity_zones
from structure_ext.order_blocks import order_blocks
from structure_ext.swing_points import recent_labels, swing_points
from structure_ext.trendlines import trendlines
from structure_ext.zones import supply_demand_zones


def zigzag(anchors, steps=4, spread=0.05):
    """OHLC whose closes interpolate linearly between `anchors`, `steps`
    candles per segment. Every direction change lands exactly on an anchor,
    so the confirmed swing points are known by construction."""
    closes = []
    for a, b in zip(anchors, anchors[1:]):
        closes.extend(np.linspace(a, b, steps, endpoint=False))
    closes.append(float(anchors[-1]))
    closes = pd.Series(closes)
    return pd.DataFrame(
        {
            "Open": closes.shift(1).fillna(closes.iloc[0]),
            "High": closes + spread,
            "Low": closes - spread,
            "Close": closes,
            "Volume": [1000] * len(closes),
            "session_date": ["2024-01-02"] * len(closes),
        }
    )


# --- Swing labeling ---------------------------------------------------------


def test_swing_points_label_higher_highs_and_higher_lows():
    df = zigzag([100, 105, 102, 108, 104, 111, 107])
    points = swing_points(df)

    highs = [p for p in points if p["kind"] == "high"]
    lows = [p for p in points if p["kind"] == "low"]
    assert [round(p["price"] - 0.05, 2) for p in highs] == [105, 108, 111]
    assert [p["label"] for p in highs] == [None, "HH", "HH"]
    assert [round(p["price"] + 0.05, 2) for p in lows] == [102, 104]
    assert [p["label"] for p in lows] == [None, "HL"]
    assert recent_labels(points) == ["HH", "HL", "HH"]


# --- BoS / CHoCH -------------------------------------------------------------


def test_uptrend_breaks_print_bos_then_collapse_prints_choch():
    df = zigzag([100, 105, 102, 108, 104, 112, 101])
    events = structure_events(df)

    bullish = [e for e in events if e["direction"] == "bullish"]
    bearish = [e for e in events if e["direction"] == "bearish"]
    # Rally legs broke the 105 and 108 swing highs in-trend:
    assert [e["event"] for e in bullish] == ["BOS", "BOS"]
    # The final collapse below the 104 higher-low is the character change:
    assert bearish[0]["event"] == "CHOCH"
    assert bearish[0]["level"] == 104 - 0.05  # the swing low's Low


# --- Liquidity ---------------------------------------------------------------


def test_equal_highs_form_a_liquidity_cluster():
    df = zigzag([100, 110, 104, 110.05, 103])
    zones = [z for z in liquidity_zones(df) if z["side"] == "above"]

    assert len(zones) == 1
    assert zones[0]["touches"] == 2
    assert abs(zones[0]["price"] - 110.075) < 0.1  # mean of the two swing Highs
    assert zones[0]["swept"] is False  # price never traded back above


def test_single_level_is_not_liquidity():
    df = zigzag([100, 110, 104, 120, 103])  # two very different highs
    assert [z for z in liquidity_zones(df) if z["side"] == "above"] == []


# --- Fair value gaps ---------------------------------------------------------


def _candles(rows):
    df = pd.DataFrame(rows, columns=["Open", "High", "Low", "Close"])
    df["Volume"] = 1000
    df["session_date"] = "2024-01-02"
    return df


def test_bullish_fvg_between_candle1_high_and_candle3_low():
    df = _candles(
        [
            (100, 101, 99, 100.5),
            (101, 106, 100.5, 105.5),  # the displacement candle
            (105.5, 107, 103, 106.5),  # low 103 > candle1 high 101 -> gap [101, 103]
            (106.5, 107, 104, 105),  # never returns below 103
        ]
    )
    gaps = fair_value_gaps(df)
    assert len(gaps) == 1
    assert gaps[0]["type"] == "bullish"
    assert (gaps[0]["bottom"], gaps[0]["top"]) == (101.0, 103.0)
    assert gaps[0]["filled"] is False


def test_fvg_marked_filled_when_price_rebalances():
    df = _candles(
        [
            (100, 101, 99, 100.5),
            (101, 106, 100.5, 105.5),
            (105.5, 107, 103, 106.5),
            (106.5, 106.5, 100.5, 101),  # trades back through the whole gap
        ]
    )
    assert fair_value_gaps(df)[0]["filled"] is True


# --- Order blocks -------------------------------------------------------------


def test_last_down_candle_before_rally_is_bullish_order_block():
    # 20 flat candles (ATR warm-up), one down candle, then a violent rally.
    closes = [100.0] * 20 + [99.0] + [104.0, 108.0, 112.0]
    df = _candles(
        [(c_prev, max(c_prev, c) + 0.5, min(c_prev, c) - 0.5, c) for c_prev, c in zip([closes[0]] + closes[:-1], closes)]
    )
    blocks = [b for b in order_blocks(df) if b["type"] == "bullish"]
    assert len(blocks) == 1
    assert blocks[0]["pos"] == 20  # the down candle
    assert blocks[0]["impulse_move"] >= 5.0


# --- Supply/demand zones -------------------------------------------------------


def test_swing_high_creates_supply_zone_and_tests_are_counted():
    df = zigzag([100, 110, 104, 109.98, 103])  # second high revisits the first zone
    zones = [z for z in supply_demand_zones(df) if z["type"] == "supply"]
    first = zones[0]
    assert first["top"] >= first["bottom"]
    assert first["tests"] >= 1  # the revisit
    assert first["fresh"] is False


# --- Trendlines ----------------------------------------------------------------


def test_rising_zigzag_yields_rising_support_and_channel():
    df = zigzag([100, 104, 101, 105, 102, 106, 103, 107, 104, 108, 105])
    result = trendlines(df)

    assert result["support"]["slope"] > 0
    assert result["resistance"]["slope"] > 0
    assert result["support"]["residual_pct"] < 0.01  # swings actually sit on the line
    assert result["channel"] is not None
    assert result["channel"]["direction"] == "rising"


def test_trendlines_none_without_enough_swings():
    df = zigzag([100, 105])
    result = trendlines(df)
    assert result["support"] is None and result["resistance"] is None
