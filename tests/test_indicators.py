"""
tests/test_indicators.py

Every indicator is checked two ways where practical:
  1. Against a tiny hand-computed example (worked out in the comments right
     next to the assertion, so you can re-derive it yourself with a
     calculator).
  2. Against an independent, deliberately naive/unoptimized reference
     implementation (plain Python loops, not pandas) run over a longer
     synthetic series -- two differently-written implementations agreeing
     is strong evidence the vectorized version in indicators/ is correct,
     and it exercises the "warm-up then steady state" behavior a 5-6 row
     example can't.
"""

import math

import numpy as np
import pandas as pd
import pytest

from indicators.macd import macd
from indicators.moving_average import sma
from indicators.rsi import rsi
from indicators.volume import volume_ratio
from indicators.vwap import vwap


# ---------------------------------------------------------------------------
# RSI
# ---------------------------------------------------------------------------


def test_rsi_matches_hand_calculation():
    # closes: 44.00, 44.25, 44.50, 43.75, 44.65, 45.10  (period=3)
    #
    # deltas:      -,  0.25,  0.25, -0.75,  0.90,  0.45
    # gain:         -,  0.25,  0.25,  0.00,  0.90,  0.45
    # loss:         -,  0.00,  0.00,  0.75,  0.00,  0.00
    #
    # Wilder seed (mean of first 3 gains/losses, i.e. indices 1-3):
    #   avg_gain[3] = (0.25 + 0.25 + 0.00) / 3 = 0.16666667
    #   avg_loss[3] = (0.00 + 0.00 + 0.75) / 3 = 0.25
    #   RS[3] = 0.16666667 / 0.25 = 0.66666667
    #   RSI[3] = 100 - 100 / (1 + 0.66666667) = 40.0
    #
    #   avg_gain[4] = (0.16666667*2 + 0.90) / 3 = 0.41111111
    #   avg_loss[4] = (0.25*2 + 0.00) / 3        = 0.16666667
    #   RS[4] = 2.46666667  ->  RSI[4] = 100 - 100/3.46666667 = 71.15384615
    #
    #   avg_gain[5] = (0.41111111*2 + 0.45) / 3 = 0.42407407
    #   avg_loss[5] = (0.16666667*2 + 0.00) / 3 = 0.11111111
    #   RS[5] = 3.81666667  ->  RSI[5] = 100 - 100/4.81666667 = 79.23875433
    closes = pd.Series([44.00, 44.25, 44.50, 43.75, 44.65, 45.10])

    result = rsi(closes, period=3)

    assert result.iloc[:3].isna().all()
    assert result.iloc[3] == pytest.approx(40.0, abs=1e-4)
    assert result.iloc[4] == pytest.approx(71.15384615, abs=1e-4)
    assert result.iloc[5] == pytest.approx(79.23875433, abs=1e-4)


def _naive_rsi(closes: list[float], period: int) -> list[float]:
    """Independent, unoptimized reference implementation (plain loops)."""
    n = len(closes)
    result = [float("nan")] * n
    gains = [0.0] * n
    losses = [0.0] * n

    for i in range(1, n):
        change = closes[i] - closes[i - 1]
        gains[i] = max(change, 0.0)
        losses[i] = max(-change, 0.0)

    if n < period + 1:
        return result

    avg_gain = sum(gains[1 : period + 1]) / period
    avg_loss = sum(losses[1 : period + 1]) / period
    result[period] = 100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)

    for i in range(period + 1, n):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        result[i] = 100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)

    return result


def test_rsi_matches_independent_reference_over_longer_series():
    # A deterministic (no randomness) wavy-plus-trend series, long enough to
    # exercise RSI-14's full warm-up and steady-state behavior.
    closes = [100 + 10 * math.sin(i / 3) + 0.2 * i for i in range(50)]

    expected = _naive_rsi(closes, period=14)
    actual = rsi(pd.Series(closes), period=14)

    for i in range(len(closes)):
        if math.isnan(expected[i]):
            assert math.isnan(actual.iloc[i])
        else:
            assert actual.iloc[i] == pytest.approx(expected[i], abs=1e-6)


# ---------------------------------------------------------------------------
# MACD
# ---------------------------------------------------------------------------


def test_macd_matches_hand_calculation():
    # closes: 10, 11, 12, 11, 13, 14   fast=2, slow=3, signal=2
    #
    # EMA span=2 -> k=2/3:
    #   ema_fast = [10, 10.66666667, 11.55555556, 11.18518519,
    #               12.39506173, 13.46502058]
    # EMA span=3 -> k=1/2:
    #   ema_slow = [10, 10.5, 11.25, 11.125, 12.0625, 13.03125]
    #
    # macd_line = ema_fast - ema_slow
    #           = [0, 0.16666667, 0.30555556, 0.06018519, 0.33256173, 0.43377058]
    #
    # signal (EMA span=2, k=2/3) of macd_line:
    #   sig[0] = 0
    #   sig[1] = 0.16666667*2/3 + 0*1/3           = 0.11111111
    #   sig[2] = 0.30555556*2/3 + 0.11111111*1/3  = 0.24074074
    #   sig[3] = 0.06018519*2/3 + 0.24074074*1/3  = 0.12037037
    #   sig[4] = 0.33256173*2/3 + 0.12037037*1/3  = 0.26183128
    #   sig[5] = 0.43377058*2/3 + 0.26183128*1/3  = 0.37645748
    #
    # histogram[5] = 0.43377058 - 0.37645748 = 0.05731310
    closes = pd.Series([10.0, 11.0, 12.0, 11.0, 13.0, 14.0])

    result = macd(closes, fast=2, slow=3, signal=2)

    assert result["macd_line"].iloc[5] == pytest.approx(0.43377058, abs=1e-4)
    assert result["signal_line"].iloc[5] == pytest.approx(0.37645748, abs=1e-4)
    assert result["histogram"].iloc[5] == pytest.approx(0.05731310, abs=1e-4)


def _naive_ema(values: list[float], span: int) -> list[float]:
    """Independent, unoptimized reference EMA (adjust=False semantics)."""
    k = 2 / (span + 1)
    result = [values[0]]
    for v in values[1:]:
        result.append(v * k + result[-1] * (1 - k))
    return result


def test_macd_matches_independent_reference_over_longer_series():
    closes = [100 + 8 * math.sin(i / 4) + 0.15 * i for i in range(60)]

    ema_fast = _naive_ema(closes, span=12)
    ema_slow = _naive_ema(closes, span=26)
    expected_macd_line = [f - s for f, s in zip(ema_fast, ema_slow)]
    expected_signal = _naive_ema(expected_macd_line, span=9)

    result = macd(pd.Series(closes), fast=12, slow=26, signal=9)

    for i in range(len(closes)):
        assert result["macd_line"].iloc[i] == pytest.approx(expected_macd_line[i], abs=1e-6)
        assert result["signal_line"].iloc[i] == pytest.approx(expected_signal[i], abs=1e-6)


# ---------------------------------------------------------------------------
# VWAP
# ---------------------------------------------------------------------------


def test_vwap_resets_at_each_new_session():
    # Session A, 3 candles:
    #   row1: H=10,L=8,C=9,V=100  -> typical=9.0,  cum_pv=900,  cum_vol=100  -> vwap=9.0
    #   row2: H=11,L=9,C=10,V=200 -> typical=10.0, cum_pv=2900, cum_vol=300  -> vwap=9.66667
    #   row3: H=12,L=10,C=11,V=100-> typical=11.0, cum_pv=4000, cum_vol=400  -> vwap=10.0
    # Session B, 2 candles (VWAP must reset -- ignore session A's totals):
    #   row4: H=20,L=18,C=19,V=50  -> typical=19.0, cum_pv=950,  cum_vol=50  -> vwap=19.0
    #   row5: H=21,L=19,C=20,V=150 -> typical=20.0, cum_pv=3950, cum_vol=200 -> vwap=19.75
    df = pd.DataFrame(
        {
            "High": [10, 11, 12, 20, 21],
            "Low": [8, 9, 10, 18, 19],
            "Close": [9, 10, 11, 19, 20],
            "Volume": [100, 200, 100, 50, 150],
            "session_date": ["2024-01-02"] * 3 + ["2024-01-03"] * 2,
        }
    )

    result = vwap(df)

    expected = [9.0, 9.66666667, 10.0, 19.0, 19.75]
    for i, exp in enumerate(expected):
        assert result.iloc[i] == pytest.approx(exp, abs=1e-4)


# ---------------------------------------------------------------------------
# SMA
# ---------------------------------------------------------------------------


def test_sma_matches_hand_calculation():
    # closes: 10, 20, 30, 40, 50  (period=3)
    # sma[2] = (10+20+30)/3 = 20
    # sma[3] = (20+30+40)/3 = 30
    # sma[4] = (30+40+50)/3 = 40
    closes = pd.Series([10.0, 20.0, 30.0, 40.0, 50.0])

    result = sma(closes, period=3)

    assert result.iloc[:2].isna().all()
    assert result.iloc[2] == pytest.approx(20.0)
    assert result.iloc[3] == pytest.approx(30.0)
    assert result.iloc[4] == pytest.approx(40.0)


# ---------------------------------------------------------------------------
# Volume ratio
# ---------------------------------------------------------------------------


def test_volume_ratio_matches_hand_calculation():
    # volumes: 100, 200, 150, 300, 400, 100, 500  (period=3, baseline
    # excludes the current bar via shift(1))
    #
    # baseline[3] = mean(vol[0..2]) = (100+200+150)/3 = 150.0
    #   ratio[3] = 300 / 150.0 = 2.0
    # baseline[4] = mean(vol[1..3]) = (200+150+300)/3 = 216.66667
    #   ratio[4] = 400 / 216.66667 = 1.84615385
    # baseline[5] = mean(vol[2..4]) = (150+300+400)/3 = 283.33333
    #   ratio[5] = 100 / 283.33333 = 0.35294118
    # baseline[6] = mean(vol[3..5]) = (300+400+100)/3 = 266.66667
    #   ratio[6] = 500 / 266.66667 = 1.875
    volumes = pd.Series([100, 200, 150, 300, 400, 100, 500])

    result = volume_ratio(volumes, period=3)

    assert result.iloc[:3].isna().all()
    assert result.iloc[3] == pytest.approx(2.0, abs=1e-6)
    assert result.iloc[4] == pytest.approx(1.84615385, abs=1e-4)
    assert result.iloc[5] == pytest.approx(0.35294118, abs=1e-4)
    assert result.iloc[6] == pytest.approx(1.875, abs=1e-6)
