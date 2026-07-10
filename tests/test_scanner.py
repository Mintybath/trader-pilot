"""
tests/test_scanner.py

Deterministic tests for the scanner package: scoring bands, tag
derivation, filter matching, universe management, and the engine's
ScanResult mapping -- all built from constructed objects, no network,
matching this project's established convention (pure logic gets
hand-verified unit tests; live fetch paths -- scanner/snapshot.py,
scanner/long_term.py's actual network calls, scanner/engine.py's
concurrent orchestration -- were verified live during implementation, see
git history, the same "verified live rather than unit tested" split
tests/test_fetch.py's own docstring documents for data/fetch.py).
"""

import pandas as pd
import pytest

from analysis.confluence import BEAR, BULL, Confluence, Evidence
from analysis.engine import AnalysisResult
from journal.store import connect
from pipeline import TickerSnapshot
from scanner.beginner import explain_like_new, learn_section, trade_plan_checklist
from scanner.engine import ScanResult, to_scan_result
from scanner.filters import STRATEGY_FILTERS, matches, validate_filters
from scanner.scoring import label_for_score, opportunity_score
from scanner.tags import derive_tags
from scanner.universe import add_to_universe, get_scan_universe, remove_from_universe
from scanner.universe_seed import DEFAULT_SCAN_UNIVERSE, MAJOR_ETFS
from userdata.store import PROTECTED_LIST_NAMES, SCANNER_UNIVERSE_LIST_NAME, ensure_schema, list_watchlists


def _confluence(verdict, confidence, bull=0.0, bear=0.0) -> Confluence:
    return Confluence(
        verdict=verdict,
        confidence=confidence,
        confidence_band="high" if confidence >= 70 else "moderate" if confidence >= 55 else "low",
        bull_score=bull,
        bear_score=bear,
        family_scores={},
        evidence=[],
    )


# --- scoring.py ----------------------------------------------------------------


def test_score_bands_reproduce_the_spec_examples_exactly():
    # 92->Very Strong, 84->Strong, 73->Watchlist Candidate, 58->Neutral, <50->Avoid
    assert label_for_score(92) == "Very Strong Setup"
    assert label_for_score(84) == "Strong Setup"
    assert label_for_score(73) == "Watchlist Candidate"
    assert label_for_score(58) == "Neutral"
    assert label_for_score(49) == "Avoid"


def test_score_band_boundaries():
    assert label_for_score(85) == "Very Strong Setup"
    assert label_for_score(84) == "Strong Setup"
    assert label_for_score(75) == "Strong Setup"
    assert label_for_score(74) == "Watchlist Candidate"
    assert label_for_score(60) == "Watchlist Candidate"
    assert label_for_score(59) == "Neutral"
    assert label_for_score(50) == "Neutral"
    assert label_for_score(0) == "Avoid"


def test_buy_sell_score_equals_confidence_directly():
    assert opportunity_score(_confluence("BUY", 92)) == 92
    assert opportunity_score(_confluence("SELL", 84)) == 84


def test_wait_score_is_capped_well_under_neutral_even_at_high_confidence():
    # A WAIT is evidence of nothing happening, not an opportunity -- must
    # never be able to outrank a real BUY/SELL, or even reach "Neutral".
    score = opportunity_score(_confluence("WAIT", 95))
    assert score < 50
    assert label_for_score(score) == "Avoid"


def test_no_trade_always_scores_zero():
    assert opportunity_score(_confluence("NO_TRADE", 99)) == 0
    assert label_for_score(0) == "Avoid"


# --- filters.py -----------------------------------------------------------------


def test_validate_filters_accepts_known_and_rejects_unknown():
    assert validate_filters(["Breakout", "Low Risk"]) == {"Breakout", "Low Risk"}
    with pytest.raises(ValueError, match="unknown filter"):
        validate_filters(["Not A Real Filter"])


def test_matches_is_and_semantics():
    tags = {"Breakout", "High Volume", "Large Cap"}
    assert matches(tags, {"Breakout", "High Volume"}) is True
    assert matches(tags, {"Breakout", "Low Risk"}) is False
    assert matches(tags, set()) is True  # no filters selected = show everything


def test_reversal_is_a_registered_filter():
    assert "Reversal" in STRATEGY_FILTERS


# --- tags.py --------------------------------------------------------------------


def _synthetic_df(rows=60, base=100.0, adx=25.0, vol_ratio=1.0, bb_pct_b=0.5, atr_pct=0.01, ema_fast=None, ema_slow=None):
    idx = pd.date_range("2024-01-02 09:15", periods=rows, freq="15min")
    df = pd.DataFrame(
        {
            "Open": base, "High": base + 1, "Low": base - 1, "Close": base, "Volume": 1000,
            "adx": adx, "vol_ratio": vol_ratio, "bb_pct_b": bb_pct_b, "atr_pct": atr_pct,
            "ema_fast": ema_fast if ema_fast is not None else base, "ema_slow": ema_slow if ema_slow is not None else base,
        },
        index=idx,
    )
    return df


def _analysis_result(ticker="TEST.NS", verdict="BUY", bull=2.0, bear=0.5, df=None, structure=None, facts=None, current_price=100.0):
    snap = TickerSnapshot(ticker=ticker, current_price=current_price, trend="uptrend")
    return AnalysisResult(
        ticker=ticker,
        snapshot=snap,
        enriched_df=df if df is not None else _synthetic_df(),
        confluence=_confluence(verdict, 80, bull, bear),
        structure=structure or {},
        facts=facts or {},
    )


def test_tags_large_mid_small_cap_from_market_cap():
    from market_data.types import AssetType, Quote

    result = _analysis_result(df=_synthetic_df(adx=10))  # not trending, isolates cap tags
    large = Quote(symbol="X", price=1, change_pct=None, currency="INR", as_of="now", market_cap=25_000 * 10**7)
    mid = Quote(symbol="X", price=1, change_pct=None, currency="INR", as_of="now", market_cap=8_000 * 10**7)
    small = Quote(symbol="X", price=1, change_pct=None, currency="INR", as_of="now", market_cap=1_000 * 10**7)

    assert "Large Cap" in derive_tags(result, large)
    assert "Mid Cap" in derive_tags(result, mid)
    assert "Small Cap" in derive_tags(result, small)


def test_etf_tag_from_seed_list_not_quote():
    etf_ticker = MAJOR_ETFS[0]
    result = _analysis_result(ticker=etf_ticker, df=_synthetic_df(adx=10))
    assert "ETF" in derive_tags(result, quote=None)  # no quote needed -- seed-list membership is enough


def test_trend_following_and_momentum_require_adx_and_ema_alignment():
    trending_aligned = _analysis_result(bull=2.0, bear=0.0, df=_synthetic_df(adx=30, ema_fast=105, ema_slow=100))
    tags = derive_tags(trending_aligned, None)
    assert "Trend Following" in tags
    assert "Momentum" in tags

    choppy = _analysis_result(df=_synthetic_df(adx=10))
    assert "Trend Following" not in derive_tags(choppy, None)


def test_pullback_requires_price_near_ema():
    near = _analysis_result(current_price=100.5, df=_synthetic_df(adx=30, ema_fast=100.0, ema_slow=95))
    assert "Pullback" in derive_tags(near, None)

    far = _analysis_result(current_price=130.0, df=_synthetic_df(adx=30, ema_fast=100.0, ema_slow=95))
    assert "Pullback" not in derive_tags(far, None)


def test_breakout_needs_bos_and_volume_spike():
    structure = {"events": [{"event": "BOS", "direction": "bullish", "level": 99, "time": "t"}]}
    with_volume = _analysis_result(structure=structure, df=_synthetic_df(vol_ratio=1.5, adx=10))
    assert "Breakout" in derive_tags(with_volume, None)

    without_volume = _analysis_result(structure=structure, df=_synthetic_df(vol_ratio=0.5, adx=10))
    assert "Breakout" not in derive_tags(without_volume, None)


def test_reversal_fires_on_choch_mirroring_breakout_on_bos():
    structure = {"events": [{"event": "CHOCH", "direction": "bearish", "level": 99, "time": "t"}]}
    result = _analysis_result(structure=structure, df=_synthetic_df(adx=10))
    assert "Reversal" in derive_tags(result, None)


def test_mean_reversion_when_outside_bollinger_bands():
    stretched = _analysis_result(df=_synthetic_df(bb_pct_b=1.2, adx=10))
    assert "Mean Reversion" in derive_tags(stretched, None)

    inside = _analysis_result(df=_synthetic_df(bb_pct_b=0.5, adx=10))
    assert "Mean Reversion" not in derive_tags(inside, None)


def test_low_risk_and_high_volume_thresholds():
    calm = _analysis_result(df=_synthetic_df(atr_pct=0.01, adx=10))
    assert "Low Risk" in derive_tags(calm, None)

    volatile = _analysis_result(df=_synthetic_df(atr_pct=0.05, adx=10))
    assert "Low Risk" not in derive_tags(volatile, None)

    active = _analysis_result(df=_synthetic_df(vol_ratio=2.0, adx=10))
    assert "High Volume" in derive_tags(active, None)


def test_no_tags_for_errored_result():
    errored = AnalysisResult(ticker="BAD.NS", error="could not fetch")
    assert derive_tags(errored, None) == set()


# --- engine.py: to_scan_result mapping -------------------------------------------


def test_to_scan_result_maps_error_through():
    errored = AnalysisResult(ticker="BAD.NS", error="fetch failed")
    r = to_scan_result(errored, "intraday", None)
    assert r.error == "fetch failed"
    assert r.ticker == "BAD.NS"


def test_to_scan_result_populates_score_label_and_fields():
    result = _analysis_result(verdict="BUY", bull=2.0, bear=0.2, current_price=150.0)
    result.stops = {"recommended_price": 145.0, "recommended": "atr", "note": "n"}
    result.targets = [{"price": 160.0, "basis": "b", "rr": 3.0, "structural": True}]
    result.narrative = {"reasons": ["RSI is strong (65.0)."], "headline": "h"}
    result.invalidation_list = ["A close below 140 invalidates this."]

    r = to_scan_result(result, "intraday", None)
    assert r.verdict == "BUY"
    assert r.entry == 150.0
    assert r.stop == 145.0
    assert r.stop_basis == "atr"
    assert r.risk_reward == 3.0
    assert r.invalidation == "A close below 140 invalidates this."
    assert r.reason_summary == "RSI is strong (65.0)."
    assert r.trend_status == "uptrend"
    assert r.mode == "intraday"
    assert isinstance(r.score, int)


# --- scanner/universe.py --------------------------------------------------------


@pytest.fixture
def conn():
    c = connect(":memory:")
    ensure_schema(c)
    return c


def test_universe_seeded_and_protected(conn):
    universe = get_scan_universe(conn)
    assert set(universe) == set(DEFAULT_SCAN_UNIVERSE)

    names = {w["name"] for w in list_watchlists(conn)}
    assert SCANNER_UNIVERSE_LIST_NAME in names
    assert SCANNER_UNIVERSE_LIST_NAME in PROTECTED_LIST_NAMES


def test_universe_add_remove_round_trip(conn):
    add_to_universe(conn, "zomato.ns")
    assert "ZOMATO.NS" in get_scan_universe(conn)
    assert remove_from_universe(conn, "ZOMATO.NS") is True
    assert "ZOMATO.NS" not in get_scan_universe(conn)
    assert remove_from_universe(conn, "ZOMATO.NS") is False


def test_universe_has_no_duplicates_and_reasonable_size():
    assert len(DEFAULT_SCAN_UNIVERSE) == len(set(DEFAULT_SCAN_UNIVERSE))
    assert 150 <= len(DEFAULT_SCAN_UNIVERSE) <= 200


# --- beginner.py ------------------------------------------------------------------


def test_checklist_empty_without_a_fired_verdict():
    wait_result = _analysis_result(verdict="WAIT")
    assert trade_plan_checklist(wait_result) == []

    no_trade_result = _analysis_result(verdict="NO_TRADE")
    assert trade_plan_checklist(no_trade_result) == []


def test_checklist_populated_and_value_bound_for_buy():
    result = _analysis_result(verdict="BUY", current_price=100.0)
    result.stops = {"recommended_price": 95.0, "recommended": "swing", "note": "n"}
    result.targets = [{"price": 110.0, "basis": "b", "rr": 2.0, "structural": True}]
    result.position = {"risk_pct": 0.01, "risk_amount": 1000.0, "shares": 100, "capital_allocated": 10000.0,
                        "allocation_pct": 0.1, "stop_distance": 5.0, "capped_by_capital": False, "note": "n"}
    result.management = {"breakeven_trigger": 105.0, "scale_out_trigger": 108.0, "scale_out_pct": 0.5,
                          "trailing": None, "initial_r": 5.0, "steps": []}
    result.invalidation_list = ["A close below 94 invalidates this idea."]

    steps = trade_plan_checklist(result)
    assert len(steps) == 8
    assert "100.00" in steps[0]  # entry zone
    assert "95.00" in steps[3]  # stop-loss step
    assert "1.00%" in steps[4]  # risk %
    assert "110.00" in steps[5]  # target 1
    assert "105.00" in steps[6]  # breakeven
    assert "invalidates" in steps[7].lower()


def test_explain_like_new_covers_all_four_questions_and_never_promises():
    result = _analysis_result(verdict="WAIT")
    result.invalidation_list = []
    explanation = explain_like_new(result)
    assert set(explanation) == {"what_happened", "why_it_matters", "what_to_do", "what_would_invalidate_it"}
    full_text = " ".join(explanation.values()).lower()
    for forbidden in ("will go up", "will go down", "guaranteed to", "this trade will work"):
        assert forbidden not in full_text


def test_explain_like_new_none_for_errored_result():
    errored = AnalysisResult(ticker="BAD.NS", error="x")
    assert explain_like_new(errored) is None


def test_learn_section_only_includes_answered_cards():
    result = _analysis_result(verdict="WAIT")
    result.stops = None
    cards = learn_section(result)
    assert all(c["answer"] for c in cards)
    assert any("confidence" in c["question"].lower() for c in cards)
