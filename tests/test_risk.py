"""
tests/test_risk.py

Position sizing, stop engineering, and management-plan math against
hand-computed values.
"""

import numpy as np
import pandas as pd
import pytest

from config import (
    ATR_STOP_MULT,
    BREAKEVEN_TRIGGER_R,
    SCALE_OUT_POSITION_PCT,
    SCALE_OUT_TRIGGER_PCT_TO_TARGET,
)
from indicators_ext.registry import enrich
from risk.management import management_plan
from risk.position import daily_loss_status, open_exposure_status, position_size
from risk.stops import stop_candidates


# --- position sizing -----------------------------------------------------------


def test_position_size_fixed_fractional_math():
    # 100k capital, 1% risk = 1000 budget; stop distance 5 -> 200 shares.
    plan = position_size(entry_price=500.0, stop_price=495.0, capital=100_000, risk_pct=0.01)
    assert plan.shares == 200
    assert plan.risk_amount == pytest.approx(1000.0)
    assert plan.risk_pct == pytest.approx(0.01)
    assert plan.capital_allocated == pytest.approx(100_000.0)
    assert plan.capped_by_capital is False


def test_position_size_capped_by_affordability():
    # Tight stop implies 10000 shares, but capital only buys 100.
    plan = position_size(entry_price=1000.0, stop_price=999.0, capital=100_000, risk_pct=0.1)
    assert plan.shares == 100
    assert plan.capped_by_capital is True
    assert "capital" in plan.note


def test_position_size_zero_when_stop_too_wide():
    plan = position_size(entry_price=100.0, stop_price=50.0, capital=1_000, risk_pct=0.01)
    assert plan.shares == 0
    assert "too wide" in plan.note


def test_position_size_rejects_stop_at_entry():
    with pytest.raises(ValueError):
        position_size(entry_price=100.0, stop_price=100.0)


# --- daily loss / exposure guards -------------------------------------------------


def test_daily_loss_breached_after_three_full_losses():
    status = daily_loss_status([-1.0, -1.0, -1.0], capital=100_000, risk_pct=0.01, max_daily_loss_pct=0.03)
    assert status["breached"] is True
    assert status["realized_loss_pct"] == pytest.approx(0.03)
    assert "stop for the day" in status["note"]


def test_daily_loss_reports_remaining_budget():
    status = daily_loss_status([-1.0, 0.5], risk_pct=0.01, max_daily_loss_pct=0.03)
    # Net -0.5R -> 0.5% lost, 2.5% budget left -> 2 full-risk trades.
    assert status["breached"] is False
    assert status["remaining_trades_at_full_risk"] == 2


def test_open_exposure_at_limit():
    assert open_exposure_status(3, max_open_trades=3)["at_limit"] is True
    assert open_exposure_status(1, max_open_trades=3)["at_limit"] is False


# --- stop candidates ----------------------------------------------------------------


def _trending_df():
    closes = pd.Series(np.linspace(100, 130, 120))
    df = pd.DataFrame(
        {
            "Open": closes.shift(1).fillna(closes.iloc[0]),
            "High": closes + 0.5,
            "Low": closes - 0.5,
            "Close": closes,
            "Volume": [1000] * 120,
            "session_date": ["2024-01-02"] * 120,
        }
    )
    return enrich(df)


def test_stop_candidates_for_buy_sit_below_entry_with_bases():
    df = _trending_df()
    entry = float(df["Close"].iloc[-1])
    levels = {"support": [entry - 2.0], "resistance": [entry + 3.0]}

    result = stop_candidates("BUY", entry, df, levels)

    assert result["recommended"] is not None
    for cand in result["candidates"].values():
        assert cand["price"] < entry
        assert cand["basis"]  # every candidate explains itself
    atr_stop = result["candidates"]["atr"]
    assert atr_stop["price"] == pytest.approx(entry - ATR_STOP_MULT * result["atr"], rel=1e-6)


def test_recommended_stop_is_tightest_beyond_noise_floor():
    df = _trending_df()
    entry = float(df["Close"].iloc[-1])
    levels = {"support": [entry - 2.0], "resistance": [entry + 3.0]}

    result = stop_candidates("BUY", entry, df, levels)

    rec = result["candidates"][result["recommended"]]
    noise_floor = 0.5 * result["atr"]
    viable = [c for c in result["candidates"].values() if c["distance"] >= noise_floor]
    assert rec["distance"] == min(c["distance"] for c in viable)


def test_wrong_side_candidates_are_dropped():
    df = _trending_df()  # strong uptrend: slow EMA is far BELOW price
    entry = float(df["Close"].iloc[-1])
    # For a SELL at this price, the EMA (below entry) is on the wrong side.
    result = stop_candidates("SELL", entry, df, {"support": [entry - 3.0], "resistance": []})
    assert "ema" not in result["candidates"]


def test_stop_candidates_rejects_bad_direction():
    with pytest.raises(ValueError):
        stop_candidates("HOLD", 100.0, _trending_df(), {"support": [], "resistance": []})


# --- management plan -----------------------------------------------------------------


def test_management_plan_uses_trade_manager_thresholds():
    plan = management_plan("BUY", entry_price=100.0, stop_price=95.0, target_price=110.0, atr_value=2.0)

    assert plan["initial_r"] == pytest.approx(5.0)
    assert plan["breakeven_trigger"] == pytest.approx(100.0 + BREAKEVEN_TRIGGER_R * 5.0)
    assert plan["scale_out_trigger"] == pytest.approx(100.0 + SCALE_OUT_TRIGGER_PCT_TO_TARGET * 10.0)
    assert plan["scale_out_pct"] == SCALE_OUT_POSITION_PCT
    assert plan["trailing"]["distance"] == pytest.approx(4.0)
    assert len(plan["steps"]) == 4


def test_management_plan_mirrors_for_sell():
    plan = management_plan("SELL", entry_price=100.0, stop_price=105.0, target_price=90.0, atr_value=None)
    assert plan["breakeven_trigger"] == pytest.approx(95.0)
    assert plan["scale_out_trigger"] == pytest.approx(95.0)
    assert plan["trailing"] is None
