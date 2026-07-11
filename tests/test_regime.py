"""
tests/test_regime.py

Deterministic tests for regime/classifier.py and regime/inputs.py (pure
logic, hand-built inputs, no network) plus analysis/confluence.py's new
market_context evidence family -- matching this project's established
convention (see tests/test_scanner.py's docstring): pure logic gets
hand-verified unit tests; regime/engine.py's live fetch/orchestration was
verified live during implementation rather than unit tested.
"""

import pandas as pd
import pytest

from analysis.confluence import BEAR, BULL, NEUTRAL, collect_evidence
from regime.classifier import (
    RegimeResult,
    classify_day_type,
    classify_direction,
    classify_volatility,
    suggested_strategies,
)
from regime.inputs import opening_strength, universe_breadth


# --- classify_direction --------------------------------------------------------


def test_strong_bull_trend_when_both_indices_uptrend_and_adx_strong():
    label, reasons = classify_direction("uptrend", "uptrend", adx_value=35.0)
    assert label == "Strong Bull Trend"
    assert "35" in reasons[0]


def test_weak_bull_trend_when_both_indices_uptrend_but_adx_only_clears_chop():
    label, reasons = classify_direction("uptrend", "uptrend", adx_value=22.0)
    assert label == "Weak Bull Trend"


def test_strong_bear_trend_when_both_indices_downtrend_and_adx_strong():
    label, reasons = classify_direction("downtrend", "downtrend", adx_value=40.0)
    assert label == "Strong Bear Trend"


def test_weak_bear_trend_when_both_indices_downtrend_and_adx_moderate():
    label, reasons = classify_direction("downtrend", "downtrend", adx_value=25.0)
    assert label == "Weak Bear Trend"


def test_range_bound_when_adx_below_chop_threshold():
    label, reasons = classify_direction("uptrend", "uptrend", adx_value=15.0)
    assert label == "Range Bound"
    assert "chop threshold" in reasons[0]


def test_range_bound_when_indices_disagree_even_with_strong_adx():
    label, reasons = classify_direction("uptrend", "downtrend", adx_value=35.0)
    assert label == "Range Bound"
    assert "disagree" in reasons[0]


def test_range_bound_when_adx_unavailable():
    label, reasons = classify_direction("uptrend", "uptrend", adx_value=None)
    assert label == "Range Bound"
    assert "unavailable" in reasons[0]


# --- classify_volatility --------------------------------------------------------


def test_high_volatility_above_elevated_band():
    label, reasons = classify_volatility(vix_value=28.0, nifty_atr_pct=0.015)
    assert label == "High"
    assert "28.0" in reasons[0]
    assert "1.50%" in reasons[1]


def test_low_volatility_at_or_below_low_band():
    label, reasons = classify_volatility(vix_value=12.0, nifty_atr_pct=None)
    assert label == "Low"
    assert len(reasons) == 1  # no ATR cross-reference line when ATR% is unavailable


def test_normal_volatility_between_bands():
    label, reasons = classify_volatility(vix_value=16.0, nifty_atr_pct=None)
    assert label == "Normal"


def test_normal_volatility_when_vix_unavailable():
    label, reasons = classify_volatility(vix_value=None, nifty_atr_pct=None)
    assert label == "Normal"
    assert "unavailable" in reasons[0]


# --- classify_day_type -----------------------------------------------------------


def test_trend_day_when_strong_open_holds():
    label, reasons = classify_day_type(opening_strength_pct=0.006, reversed_through_open=False)
    assert label == "Trend Day"


def test_mean_reversion_day_when_strong_open_reverses():
    label, reasons = classify_day_type(opening_strength_pct=-0.005, reversed_through_open=True)
    assert label == "Mean Reversion Day"


def test_undetermined_when_open_move_too_small():
    label, reasons = classify_day_type(opening_strength_pct=0.001, reversed_through_open=False)
    assert label == "Undetermined"


def test_undetermined_when_opening_data_unavailable():
    label, reasons = classify_day_type(opening_strength_pct=None, reversed_through_open=False)
    assert label == "Undetermined"
    assert "Not enough" in reasons[0]


# --- suggested_strategies ---------------------------------------------------------


def test_strong_bull_trend_suggests_trend_following_momentum_breakout():
    suggested, caution = suggested_strategies("Strong Bull Trend", "Normal")
    assert set(suggested) == {"Trend Following", "Momentum", "Breakout"}
    assert caution == []


def test_range_bound_suggests_mean_reversion_and_cautions_breakout():
    suggested, caution = suggested_strategies("Range Bound", "Normal")
    assert "Mean Reversion" in suggested
    assert "Breakout" in caution


def test_high_volatility_adds_low_risk_and_cautions_breakout_on_top_of_direction():
    suggested, caution = suggested_strategies("Weak Bull Trend", "High")
    assert "Low Risk" in suggested
    assert "Breakout" in caution
    # doesn't duplicate a caution the direction mapping already listed
    assert caution.count("Breakout") == 1


# --- regime/inputs.py: opening_strength -------------------------------------------


def _intraday_df(opens, highs, lows, closes, sessions):
    return pd.DataFrame(
        {
            "Open": opens,
            "High": highs,
            "Low": lows,
            "Close": closes,
            "Volume": [1000] * len(opens),
            "session_date": sessions,
        }
    )


def test_opening_strength_up_move_that_holds():
    # 15m candles, 30-minute window = 2 candles. Session opens at 100, the
    # opening window closes at 102 (a genuine +2% move), and nothing in the
    # remainder trades back down through the window's own low (99.5).
    df = _intraday_df(
        opens=[100, 101, 102, 103],
        highs=[101, 102.5, 103, 104],
        lows=[99.5, 101, 101.5, 102.5],
        closes=[101, 102, 102.5, 103.5],
        sessions=["2024-01-02"] * 4,
    )
    pct, reversed_through = opening_strength(df, interval_minutes=15)
    assert pct == pytest.approx((102 - 100) / 100)
    assert reversed_through is False


def test_opening_strength_up_move_that_reverses():
    df = _intraday_df(
        opens=[100, 101, 102, 90],
        highs=[101, 102.5, 103, 100],
        lows=[99.5, 101, 101.5, 89],  # remainder trades below the window's low (99.5)
        closes=[101, 102, 95, 90],
        sessions=["2024-01-02"] * 4,
    )
    pct, reversed_through = opening_strength(df, interval_minutes=15)
    assert pct == pytest.approx((102 - 100) / 100)
    assert reversed_through is True


def test_opening_strength_none_when_session_too_short():
    df = _intraday_df(opens=[100], highs=[101], lows=[99], closes=[100.5], sessions=["2024-01-02"])
    pct, reversed_through = opening_strength(df, interval_minutes=15)
    assert pct is None
    assert reversed_through is False


def test_opening_strength_none_with_no_sessions():
    df = _intraday_df(opens=[], highs=[], lows=[], closes=[], sessions=[])
    pct, reversed_through = opening_strength(df, interval_minutes=15)
    assert pct is None


# --- regime/inputs.py: universe_breadth -------------------------------------------


class _FakeSnapshot:
    def __init__(self, trend, error=None):
        self.trend = trend
        self.error = error


def test_universe_breadth_all_uptrend_is_positive_100():
    snaps = [_FakeSnapshot("uptrend") for _ in range(5)]
    assert universe_breadth(snaps) == 100.0


def test_universe_breadth_all_downtrend_is_negative_100():
    snaps = [_FakeSnapshot("downtrend") for _ in range(5)]
    assert universe_breadth(snaps) == -100.0


def test_universe_breadth_mixed():
    snaps = [_FakeSnapshot("uptrend")] * 6 + [_FakeSnapshot("downtrend")] * 2 + [_FakeSnapshot("range")] * 2
    # (6 - 2) / 10 * 100 = 40
    assert universe_breadth(snaps) == pytest.approx(40.0)


def test_universe_breadth_none_when_every_snapshot_errored():
    snaps = [_FakeSnapshot(None, error="fetch failed") for _ in range(3)]
    assert universe_breadth(snaps) is None


def test_universe_breadth_excludes_errored_snapshots_from_the_denominator():
    snaps = [_FakeSnapshot("uptrend"), _FakeSnapshot("uptrend"), _FakeSnapshot(None, error="fetch failed")]
    # denominator is 2 usable snapshots, not 3
    assert universe_breadth(snaps) == 100.0


# --- analysis/confluence.py: market_context integration --------------------------


def _regime(direction_label="Strong Bull Trend", breadth=None, error=None) -> RegimeResult:
    return RegimeResult(
        direction_label=direction_label,
        nifty_trend="uptrend",
        banknifty_trend="uptrend",
        universe_breadth=breadth,
        error=error,
    )


def _bare_df():
    # Minimal one-row-ish frame collect_evidence can read .iloc[-1]/.iloc[-2] from.
    return pd.DataFrame({"Open": [100.0, 101.0], "Close": [100.0, 101.0]})


def test_no_market_context_evidence_when_regime_is_none():
    evidence = collect_evidence(_bare_df(), "uptrend", {}, {}, [], regime=None)
    assert not any(e.family == "market_context" for e in evidence)


def test_no_market_context_evidence_when_regime_has_an_error():
    evidence = collect_evidence(_bare_df(), "uptrend", {}, {}, [], regime=_regime(error="fetch failed"))
    assert not any(e.family == "market_context" for e in evidence)


def test_bullish_regime_agreeing_with_ticker_uptrend_is_bull_evidence():
    evidence = collect_evidence(_bare_df(), "uptrend", {}, {}, [], regime=_regime("Strong Bull Trend"))
    hits = [e for e in evidence if e.id == "regime_direction"]
    assert len(hits) == 1
    assert hits[0].direction == BULL
    assert hits[0].family == "market_context"
    assert hits[0].weight == 1.0  # "Strong" regime -> full weight


def test_weak_regime_agreement_carries_less_weight_than_strong():
    evidence = collect_evidence(_bare_df(), "uptrend", {}, {}, [], regime=_regime("Weak Bull Trend"))
    hit = next(e for e in evidence if e.id == "regime_direction")
    assert hit.direction == BULL
    assert hit.weight == 0.6


def test_bullish_regime_against_ticker_downtrend_is_neutral_not_bearish():
    evidence = collect_evidence(_bare_df(), "downtrend", {}, {}, [], regime=_regime("Strong Bull Trend"))
    hit = next(e for e in evidence if e.id == "regime_direction")
    assert hit.direction == NEUTRAL
    assert "swimming against" in hit.sentence


def test_range_bound_regime_contributes_no_directional_evidence():
    evidence = collect_evidence(_bare_df(), "uptrend", {}, {}, [], regime=_regime("Range Bound"))
    assert not any(e.id == "regime_direction" for e in evidence)


def test_significant_positive_breadth_is_bull_evidence():
    evidence = collect_evidence(_bare_df(), "range", {}, {}, [], regime=_regime("Range Bound", breadth=45.0))
    hit = next(e for e in evidence if e.id == "regime_breadth")
    assert hit.direction == BULL
    assert hit.family == "market_context"


def test_significant_negative_breadth_is_bear_evidence():
    evidence = collect_evidence(_bare_df(), "range", {}, {}, [], regime=_regime("Range Bound", breadth=-30.0))
    hit = next(e for e in evidence if e.id == "regime_breadth")
    assert hit.direction == BEAR


def test_insignificant_breadth_contributes_no_evidence():
    evidence = collect_evidence(_bare_df(), "range", {}, {}, [], regime=_regime("Range Bound", breadth=5.0))
    assert not any(e.id == "regime_breadth" for e in evidence)
