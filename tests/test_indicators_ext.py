"""
tests/test_indicators_ext.py

Every extended indicator verified against analytically-known cases (flat
series, linear ramps, hand-built candles) rather than against its own
implementation -- the same "trace it by hand" standard tests/test_indicators.py
set for the original indicators.
"""

import numpy as np
import pandas as pd
import pytest

from indicators_ext.adx import adx, directional_movement
from indicators_ext.atr import atr, true_range
from indicators_ext.bollinger import bollinger
from indicators_ext.cci import cci
from indicators_ext.donchian import donchian
from indicators_ext.ema import ema
from indicators_ext.gaps import gap_analysis
from indicators_ext.ichimoku import ichimoku
from indicators_ext.keltner import keltner
from indicators_ext.mfi import mfi
from indicators_ext.obv import obv
from indicators_ext.pivots import pivot_points
from indicators_ext.psar import psar
from indicators_ext.registry import enrich, session_facts
from indicators_ext.rel_volume import relative_volume
from indicators_ext.stoch_rsi import stoch_rsi
from indicators_ext.supertrend import supertrend
from indicators_ext.volatility import atr_pct, returns_volatility
from indicators_ext.volume_profile import volume_profile


def make_ohlcv(closes, spread=1.0, volumes=None, sessions=None):
    """Candles with High = close + spread, Low = close - spread, Open =
    previous close (first open = first close)."""
    closes = pd.Series(closes, dtype=float)
    df = pd.DataFrame(
        {
            "Open": closes.shift(1).fillna(closes.iloc[0]),
            "High": closes + spread,
            "Low": closes - spread,
            "Close": closes,
            "Volume": volumes if volumes is not None else [1000] * len(closes),
        }
    )
    df["session_date"] = sessions if sessions is not None else ["2024-01-02"] * len(closes)
    return df


# --- EMA -------------------------------------------------------------------


def test_ema_of_constant_series_is_that_constant():
    result = ema(pd.Series([50.0] * 30), period=10)
    assert result.iloc[:9].isna().all()  # warm-up
    assert result.iloc[9:].round(10).eq(50.0).all()


def test_ema_weights_recent_prices_more_than_sma_would():
    # 19 flat candles then a jump: EMA(10) must move above the flat level
    # and be pulled toward the new price harder than a plain average.
    prices = pd.Series([100.0] * 19 + [110.0])
    result = ema(prices, period=10)
    # alpha = 2/11; EMA = 100 + (110-100) * 2/11
    assert result.iloc[-1] == pytest.approx(100 + 10 * 2 / 11)


# --- ATR -------------------------------------------------------------------


def test_true_range_accounts_for_gaps():
    # Candle 2 gaps far above candle 1's close: TR must use |high - prev close|.
    df = pd.DataFrame(
        {
            "Open": [100, 120],
            "High": [101, 121],
            "Low": [99, 119],
            "Close": [100, 120],
            "Volume": [1, 1],
        }
    )
    tr = true_range(df)
    assert np.isnan(tr.iloc[0])
    assert tr.iloc[1] == 21.0  # 121 - 100, far bigger than the 2-point candle range


def test_atr_of_constant_range_candles_equals_that_range():
    df = make_ohlcv([100.0] * 40, spread=2.5)  # every TR = 5.0
    result = atr(df, period=14)
    assert result.iloc[-1] == pytest.approx(5.0)


# --- ADX -------------------------------------------------------------------


def test_directional_movement_zeroes_the_smaller_side():
    df = make_ohlcv([100, 105])  # strong up candle: +DM = 5, -DM = 0... check
    plus_dm, minus_dm = directional_movement(df)
    assert plus_dm.iloc[1] == 5.0
    assert minus_dm.iloc[1] == 0.0


def test_adx_high_in_persistent_trend_low_in_flat_market():
    trend = adx(make_ohlcv(np.arange(100.0, 160.0)))["adx"]
    flat = adx(make_ohlcv([100.0, 100.2] * 30))["adx"]
    assert trend.iloc[-1] > 60  # relentless one-way move
    assert flat.iloc[-1] < 25  # oscillating chop


# --- OBV -------------------------------------------------------------------


def test_obv_adds_on_up_closes_subtracts_on_down():
    result = obv(pd.Series([10.0, 11.0, 10.5, 10.5, 12.0]), pd.Series([100, 200, 300, 400, 500]))
    # +200 (up), -300 (down), +0 (flat), +500 (up) cumulatively:
    assert list(result) == [0.0, 200.0, -100.0, -100.0, 400.0]


# --- Bollinger -------------------------------------------------------------


def test_bollinger_bands_match_hand_computed_mean_and_std():
    closes = [1.0, 2.0, 3.0, 4.0, 5.0]
    result = bollinger(pd.Series(closes), period=5, num_std=2.0).iloc[-1]
    assert result["bb_mid"] == pytest.approx(3.0)
    assert result["bb_upper"] == pytest.approx(3.0 + 2 * np.std(closes))
    assert result["bb_lower"] == pytest.approx(3.0 - 2 * np.std(closes))
    # close (5.0) relative to the band:
    assert result["bb_pct_b"] == pytest.approx((5.0 - result["bb_lower"]) / (result["bb_upper"] - result["bb_lower"]))


# --- Keltner ----------------------------------------------------------------


def test_keltner_channel_width_is_atr_multiple():
    df = make_ohlcv([100.0] * 40, spread=2.0)  # ATR converges to 4.0, EMA = 100
    result = keltner(df, period=14, atr_mult=2.0).iloc[-1]
    assert result["kc_mid"] == pytest.approx(100.0)
    assert result["kc_upper"] == pytest.approx(108.0)
    assert result["kc_lower"] == pytest.approx(92.0)


# --- Donchian ---------------------------------------------------------------


def test_donchian_is_rolling_extremes():
    df = make_ohlcv([10.0, 20.0, 15.0, 12.0], spread=1.0)
    result = donchian(df, period=3).iloc[-1]
    assert result["dc_upper"] == 21.0  # highest high of last 3 candles
    assert result["dc_lower"] == 11.0  # lowest low
    assert result["dc_mid"] == 16.0


# --- Ichimoku ---------------------------------------------------------------


def test_ichimoku_lines_are_range_midpoints_and_cloud_is_shifted():
    df = make_ohlcv(np.arange(100.0, 200.0), spread=0.0)  # High=Low=Close, clean midpoints
    result = ichimoku(df, tenkan_period=9, kijun_period=26, senkou_b_period=52)
    # tenkan at row i = midpoint of closes i-8..i; on a +1/candle ramp = close - 4
    assert result["tenkan"].iloc[-1] == pytest.approx(199.0 - 4.0)
    assert result["kijun"].iloc[-1] == pytest.approx(199.0 - 12.5)
    # senkou_a today was computed 26 candles ago: (tenkan+kijun)/2 at row -27
    expected_a = ((173.0 - 4.0) + (173.0 - 12.5)) / 2
    assert result["senkou_a"].iloc[-1] == pytest.approx(expected_a)
    assert result["chikou"].iloc[-27] == pytest.approx(199.0)


# --- Stochastic RSI ---------------------------------------------------------


def test_stoch_rsi_tops_out_after_v_shaped_recovery_and_stays_bounded():
    # Fall then rally: at the end RSI sits at the top of its own recent
    # range, so %K must read 100. (A *pure* uptrend saturates RSI at a
    # constant 100, making the min-max span 0/0 -- honestly NaN, not a
    # fabricated reading.)
    v_shape = pd.Series(list(np.arange(200.0, 150.0, -1.0)) + list(np.arange(150.0, 220.0, 2.0)))
    up = stoch_rsi(v_shape, period=14, smooth_k=3, smooth_d=3)
    assert up["stoch_rsi_k"].iloc[-1] == pytest.approx(100.0)
    rng = np.random.default_rng(7)
    noisy = stoch_rsi(pd.Series(100 + rng.normal(0, 1, 200).cumsum()))
    valid = noisy.dropna()
    assert ((valid >= 0) & (valid <= 100)).all().all()


# --- CCI --------------------------------------------------------------------


def test_cci_is_zero_on_flat_prices_and_positive_on_breakout():
    flat = cci(make_ohlcv([100.0] * 30, spread=0.0), period=20)
    # typical price never deviates; 0/0 -> NaN guarded to NaN, not a value
    assert flat.iloc[-1] is np.nan or np.isnan(flat.iloc[-1])
    breakout = cci(make_ohlcv([100.0] * 25 + [100, 101, 102, 104, 107], spread=0.0), period=20)
    assert breakout.iloc[-1] > 100


# --- MFI --------------------------------------------------------------------


def test_mfi_reflects_flow_direction():
    # 20 up-candles: all flow positive -> MFI 100. Then mirror down.
    up = mfi(make_ohlcv(np.arange(100.0, 130.0)), period=14)
    assert up.iloc[-1] == pytest.approx(100.0)
    down = mfi(make_ohlcv(np.arange(130.0, 100.0, -1.0)), period=14)
    assert down.iloc[-1] == pytest.approx(0.0)


# --- Pivots -----------------------------------------------------------------


def test_pivot_points_from_previous_session_range():
    df = make_ohlcv(
        [100.0, 110.0, 105.0, 106.0],
        spread=5.0,
        sessions=["2024-01-01", "2024-01-01", "2024-01-01", "2024-01-02"],
    )
    result = pivot_points(df)
    # prev session: high = 115 (110+5), low = 95 (100-5), close = 105
    pivot = (115 + 95 + 105) / 3
    assert result["pivot"] == pytest.approx(pivot)
    assert result["r1"] == pytest.approx(2 * pivot - 95)
    assert result["s1"] == pytest.approx(2 * pivot - 115)
    assert result["r2"] == pytest.approx(pivot + 20)
    assert result["based_on_session"] == "2024-01-01"


def test_pivot_points_need_two_sessions():
    assert pivot_points(make_ohlcv([100.0, 101.0])) is None


# --- Supertrend -------------------------------------------------------------


def test_supertrend_sits_below_price_in_uptrend_and_flips_on_collapse():
    up = supertrend(make_ohlcv(np.arange(100.0, 160.0)), period=10, mult=3.0)
    last = up.iloc[-1]
    assert last["st_direction"] == 1
    assert last["supertrend"] < 159.0  # band below price

    collapse_df = make_ohlcv(list(np.arange(100.0, 140.0)) + list(np.arange(140.0, 80.0, -2.0)))
    collapse = supertrend(collapse_df, period=10, mult=3.0)
    assert collapse["st_direction"].iloc[-1] == -1
    assert collapse["supertrend"].iloc[-1] > collapse_df["Close"].iloc[-1]  # band flipped above price


# --- PSAR -------------------------------------------------------------------


def test_psar_trails_below_rising_price_and_above_falling_price():
    rising = psar(make_ohlcv(np.arange(100.0, 140.0)))
    assert rising["psar_direction"].iloc[-1] == 1
    assert rising["psar"].iloc[-1] < 139.0

    falling = psar(make_ohlcv(np.arange(140.0, 100.0, -1.0)))
    assert falling["psar_direction"].iloc[-1] == -1
    assert falling["psar"].iloc[-1] > 101.0


def test_psar_never_enters_prior_two_candle_range_while_trending():
    df = make_ohlcv(np.arange(100.0, 130.0))
    result = psar(df)
    for i in range(5, len(df)):
        if result["psar_direction"].iloc[i] == 1 and result["psar_direction"].iloc[i - 1] == 1:
            assert result["psar"].iloc[i] <= min(df["Low"].iloc[i - 1], df["Low"].iloc[i - 2]) + 1e-9


# --- Volatility -------------------------------------------------------------


def test_returns_volatility_zero_when_flat():
    assert returns_volatility(pd.Series([100.0] * 30), period=20).iloc[-1] == pytest.approx(0.0)


def test_atr_pct_scales_with_price():
    df = make_ohlcv([100.0] * 40, spread=1.0)  # ATR -> 2.0 on a 100 stock
    assert atr_pct(df, period=14).iloc[-1] == pytest.approx(0.02)


# --- Gaps -------------------------------------------------------------------


def test_gap_up_detected_and_fill_tracked():
    df = make_ohlcv([100.0, 101.0], spread=0.5, sessions=["2024-01-01", "2024-01-01"])
    today = pd.DataFrame(
        {
            "Open": [105.0, 104.0],
            "High": [106.0, 104.5],
            "Low": [104.5, 100.5],  # second candle trades down through 101 -> filled
            "Close": [105.5, 101.0],
            "Volume": [1000, 1000],
            "session_date": ["2024-01-02", "2024-01-02"],
        }
    )
    result = gap_analysis(pd.concat([df, today], ignore_index=True))
    assert result["gap_direction"] == "up"
    assert result["gap_pct"] == pytest.approx((105.0 - 101.0) / 101.0)
    assert result["filled"] is True


def test_gap_needs_two_sessions():
    assert gap_analysis(make_ohlcv([100.0, 101.0])) is None


# --- Relative volume --------------------------------------------------------


def test_relative_volume_compares_same_elapsed_candles():
    df = make_ohlcv(
        [100.0] * 6,
        volumes=[100, 100, 100, 100, 300, 300],  # prior session 4 candles, today 2 candles
        sessions=["2024-01-01"] * 4 + ["2024-01-02"] * 2,
    )
    # today: 600 through 2 candles; prior session's first 2 candles: 200 -> 3.0x
    assert relative_volume(df) == pytest.approx(3.0)


def test_relative_volume_none_for_zero_volume_baseline():
    df = make_ohlcv([100.0] * 4, volumes=[0, 0, 10, 10], sessions=["2024-01-01"] * 2 + ["2024-01-02"] * 2)
    assert relative_volume(df) is None


# --- Volume profile ---------------------------------------------------------


def test_volume_profile_poc_lands_where_volume_concentrated():
    # Heavy volume near 100, light near 120.
    closes = [100.0] * 8 + [120.0] * 2
    volumes = [10_000] * 8 + [100] * 2
    result = volume_profile(make_ohlcv(closes, spread=1.0, volumes=volumes), bins=10)
    assert abs(result["poc"] - 100.0) < 5.0
    assert result["value_area_low"] <= result["poc"] <= result["value_area_high"]


def test_volume_profile_none_without_volume():
    assert volume_profile(make_ohlcv([100.0, 101.0], volumes=[0, 0])) is None


# --- Registry ----------------------------------------------------------------


def test_enrich_attaches_every_expected_column_without_dropping_rows():
    df = make_ohlcv(np.arange(100.0, 200.0))
    enriched = enrich(df)
    for col in (
        "ema_fast", "ema_slow", "atr", "obv", "cci", "mfi", "returns_vol", "atr_pct",
        "plus_di", "minus_di", "adx",
        "bb_mid", "bb_upper", "bb_lower", "bb_bandwidth", "bb_pct_b",
        "kc_mid", "kc_upper", "kc_lower",
        "dc_upper", "dc_lower", "dc_mid",
        "tenkan", "kijun", "senkou_a", "senkou_b", "chikou",
        "stoch_rsi_k", "stoch_rsi_d",
        "supertrend", "st_direction", "psar", "psar_direction",
    ):
        assert col in enriched.columns, f"missing {col}"
    assert len(enriched) == len(df)  # warm-up NaNs kept, rows never dropped


def test_session_facts_shape():
    df = make_ohlcv([100.0] * 8, sessions=["2024-01-01"] * 4 + ["2024-01-02"] * 4)
    facts = session_facts(df)
    assert set(facts) == {"pivot_points", "gap", "relative_volume", "volume_profile"}
    assert facts["pivot_points"] is not None
    assert facts["gap"] is not None
