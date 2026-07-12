"""
tests/test_day_verdict.py

scanner.day_verdict.day_recommendation() -- the market-wide "Today's
Recommendation" (TRADE/NO_TRADE) banner. Pure aggregation over
constructed ScanResult-shaped stubs and RegimeResult fixtures, no network.
"""

from types import SimpleNamespace

from regime.classifier import RegimeResult
from scanner.day_verdict import day_recommendation


def _result(ticker, stars, star_label, error=None):
    return SimpleNamespace(ticker=ticker, stars=stars, star_label=star_label, error=error)


def test_no_trade_when_nothing_reaches_excellent():
    results = [_result("A.NS", 3, "Good"), _result("B.NS", 2, "Weak")]
    rec = day_recommendation(results)
    assert rec.verdict == "NO_TRADE"
    assert rec.best_ticker == "A.NS"
    assert rec.best_stars == 3
    assert "A.NS" in rec.reason


def test_trade_when_at_least_one_result_reaches_excellent():
    results = [_result("A.NS", 3, "Good"), _result("B.NS", 4, "Excellent")]
    rec = day_recommendation(results)
    assert rec.verdict == "TRADE"
    assert rec.best_ticker == "B.NS"
    assert rec.best_stars == 4


def test_trade_when_a_result_reaches_elite():
    results = [_result("A.NS", 5, "Elite")]
    rec = day_recommendation(results)
    assert rec.verdict == "TRADE"
    assert rec.best_label == "Elite"


def test_no_trade_when_every_result_errored():
    results = [_result("A.NS", 0, "Ignore", error="fetch failed"), _result("B.NS", 0, "Ignore", error="fetch failed")]
    rec = day_recommendation(results)
    assert rec.verdict == "NO_TRADE"
    assert rec.best_ticker is None
    assert "usable scan results" in rec.reason.lower()


def test_no_trade_when_scan_list_is_empty():
    rec = day_recommendation([])
    assert rec.verdict == "NO_TRADE"
    assert rec.best_ticker is None


def test_errored_results_are_excluded_from_the_best_pick():
    results = [
        _result("BAD.NS", 5, "Elite", error="fetch failed"),  # would win if not excluded
        _result("A.NS", 3, "Good"),
    ]
    rec = day_recommendation(results)
    assert rec.best_ticker == "A.NS"
    assert rec.verdict == "NO_TRADE"


# --- regime context is supporting color, never the sole trigger --------------------


def test_regime_context_appended_to_the_reason_when_available():
    regime = RegimeResult(direction_label="Range Bound", volatility_label="Low", day_type_label="Undetermined")
    rec = day_recommendation([_result("A.NS", 2, "Weak")], regime=regime)
    assert "Range Bound" in rec.reason
    assert "Low volatility" in rec.reason


def test_regime_context_omitted_when_regime_errored():
    regime = RegimeResult(error="could not fetch India VIX")
    rec = day_recommendation([_result("A.NS", 2, "Weak")], regime=regime)
    assert "Today's regime" not in rec.reason


def test_regime_context_omitted_when_regime_is_none():
    rec = day_recommendation([_result("A.NS", 2, "Weak")], regime=None)
    assert "Today's regime" not in rec.reason


def test_a_strong_setup_still_recommends_trade_regardless_of_regime():
    # Elite advisor mission: a good setup is a good setup -- regime is
    # context, never a veto on an already-qualifying result.
    regime = RegimeResult(direction_label="Range Bound", volatility_label="High", day_type_label="Undetermined")
    rec = day_recommendation([_result("A.NS", 4, "Excellent")], regime=regime)
    assert rec.verdict == "TRADE"
