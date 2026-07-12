"""
tests/test_scanner_quality.py

Deterministic tests for scanner/quality.py's star rating and the
Elite-gate logic -- constructed Confluence/AnalysisResult objects, no
network, matching this project's established convention (see
tests/test_scanner.py's docstring).
"""

from types import SimpleNamespace

import pytest

from analysis.confluence import BEAR, BULL, Confluence, Evidence
from analysis.engine import AnalysisResult
from scanner.quality import _stars_for_score, compare_to_next, star_rating


def _confluence(verdict, confidence=80, family_scores=None, evidence=None) -> Confluence:
    return Confluence(
        verdict=verdict,
        confidence=confidence,
        confidence_band="high" if confidence >= 70 else "moderate" if confidence >= 55 else "low",
        bull_score=0.0,
        bear_score=0.0,
        family_scores=family_scores or {},
        evidence=evidence or [],
    )


def _snapshot(current_price=100.0, levels=None):
    return SimpleNamespace(current_price=current_price, levels=levels or {"support": [], "resistance": []})


def _elite_ready_result(overrides: dict | None = None) -> AnalysisResult:
    """A BUY result that clears every Elite condition by default; each test
    overrides exactly one field to knock out exactly one gate condition."""
    family_scores = {
        "trend": {"bull": 3.0, "bear": 0.0},
        "volume": {"bull": 2.0, "bear": 0.0},
        "market_context": {"bull": 1.0, "bear": 0.0},
    }
    evidence = [Evidence(id="rsi", family="momentum", direction=BULL, weight=1.0, sentence="x")]
    result = AnalysisResult(
        ticker="TEST.NS",
        snapshot=_snapshot(current_price=100.0, levels={"support": [90.0], "resistance": [120.0]}),
        confluence=_confluence("BUY", confidence=90, family_scores=family_scores, evidence=evidence),
        stops={"atr": 2.0, "recommended_price": 95.0},
        targets=[{"price": 110.0, "rr": 2.0, "structural": True}],
    )
    overrides = overrides or {}
    for key, value in overrides.items():
        setattr(result, key, value)
    return result


# --- _stars_for_score boundaries --------------------------------------------------


def test_star_score_boundaries():
    assert _stars_for_score(85) == 5
    assert _stars_for_score(84) == 4
    assert _stars_for_score(75) == 4
    assert _stars_for_score(74) == 3
    assert _stars_for_score(60) == 3
    assert _stars_for_score(59) == 2
    assert _stars_for_score(50) == 2
    assert _stars_for_score(49) == 1
    assert _stars_for_score(0) == 1


def test_below_elite_score_band_skips_gating_entirely():
    result = _elite_ready_result()
    rating = star_rating(result, score=80)  # 4-star band, below the Elite threshold
    assert rating.stars == 4
    assert rating.label == "Excellent"
    assert rating.elite_gate == {}
    assert rating.why_not_elite is None


# --- Elite gate: the happy path ---------------------------------------------------


def test_all_conditions_passing_earns_five_stars_elite():
    result = _elite_ready_result()
    rating = star_rating(result, score=90)
    assert rating.stars == 5
    assert rating.label == "Elite"
    assert all(rating.elite_gate.values())
    assert rating.why_not_elite is None


def test_sell_side_all_conditions_passing_also_earns_elite():
    family_scores = {
        "trend": {"bull": 0.0, "bear": 3.0},
        "volume": {"bull": 0.0, "bear": 2.0},
        "market_context": {"bull": 0.0, "bear": 1.0},
    }
    result = AnalysisResult(
        ticker="TEST.NS",
        snapshot=_snapshot(current_price=100.0, levels={"support": [80.0], "resistance": [110.0]}),
        confluence=_confluence("SELL", confidence=90, family_scores=family_scores),
        stops={"atr": 2.0, "recommended_price": 105.0},
        targets=[{"price": 90.0, "rr": 2.0, "structural": True}],
    )
    rating = star_rating(result, score=90)
    assert rating.stars == 5
    assert rating.label == "Elite"


# --- Elite gate: each condition individually knocked out --------------------------


def test_trend_disagreement_blocks_elite():
    result = _elite_ready_result()
    result.confluence.family_scores["trend"] = {"bull": 0.0, "bear": 2.0}
    rating = star_rating(result, score=90)
    assert rating.stars == 4
    assert rating.elite_gate["trend_agrees"] is False
    assert "trend" in rating.why_not_elite.lower()


def test_volume_disagreement_blocks_elite():
    result = _elite_ready_result()
    result.confluence.family_scores["volume"] = {"bull": 0.0, "bear": 2.0}
    rating = star_rating(result, score=90)
    assert rating.stars == 4
    assert rating.elite_gate["volume_agrees"] is False
    assert "volume" in rating.why_not_elite.lower()


def test_regime_disagreement_blocks_elite():
    result = _elite_ready_result()
    result.confluence.family_scores["market_context"] = {"bull": 0.0, "bear": 1.0}
    rating = star_rating(result, score=90)
    assert rating.stars == 4
    assert rating.elite_gate["regime_agrees"] is False
    assert "regime" in rating.why_not_elite.lower()


def test_range_bound_regime_with_no_evidence_does_not_block_elite():
    # An empty market_context family (e.g. Range Bound regime day) has
    # nothing to disagree with -- must count as agreeing, not failing.
    result = _elite_ready_result()
    result.confluence.family_scores["market_context"] = {}
    rating = star_rating(result, score=90)
    assert rating.stars == 5
    assert rating.elite_gate["regime_agrees"] is True


def test_poor_risk_reward_blocks_elite():
    result = _elite_ready_result(overrides={"targets": [{"price": 101.0, "rr": 1.2, "structural": True}]})
    rating = star_rating(result, score=90)
    assert rating.stars == 4
    assert rating.elite_gate["risk_reward_acceptable"] is False
    assert "risk-reward" in rating.why_not_elite.lower()


def test_no_targets_blocks_elite_on_risk_reward():
    result = _elite_ready_result(overrides={"targets": []})
    rating = star_rating(result, score=90)
    assert rating.stars == 4
    assert rating.elite_gate["risk_reward_acceptable"] is False


def test_nearby_opposing_resistance_blocks_elite():
    # entry 100, ATR 2.0, buffer = ELITE_LEVEL_BUFFER_ATR(1.0) * 2.0 = 2.0 --
    # resistance at 101 is only 1 away, inside the buffer.
    result = _elite_ready_result()
    result.snapshot.levels["resistance"] = [101.0]
    rating = star_rating(result, score=90)
    assert rating.stars == 4
    assert rating.elite_gate["no_nearby_opposing_level"] is False
    assert "close to entry" in rating.why_not_elite.lower()


def test_distant_resistance_does_not_block_elite():
    result = _elite_ready_result()
    result.snapshot.levels["resistance"] = [130.0]  # far beyond the 2.0-point buffer
    rating = star_rating(result, score=90)
    assert rating.stars == 5


def test_strong_counter_argument_blocks_elite():
    result = _elite_ready_result()
    result.confluence.evidence.append(
        Evidence(id="counter", family="momentum", direction=BEAR, weight=1.0, sentence="a strong disagreeing signal")
    )
    rating = star_rating(result, score=90)
    assert rating.stars == 4
    assert rating.elite_gate["no_major_warning_signal"] is False
    assert "warning" in rating.why_not_elite.lower()


def test_weak_counter_argument_does_not_block_elite():
    result = _elite_ready_result()
    result.confluence.evidence.append(
        Evidence(id="counter", family="momentum", direction=BEAR, weight=0.5, sentence="a minor disagreeing signal")
    )
    rating = star_rating(result, score=90)
    assert rating.stars == 5  # below ELITE_MAX_COUNTER_WEIGHT (1.0)


def test_non_buy_sell_verdict_at_elite_score_band_caps_at_excellent():
    # Structurally shouldn't happen (scanner.scoring caps WAIT well under
    # this band, NO_TRADE always scores 0) -- guarded defensively anyway.
    result = _elite_ready_result(overrides={"confluence": _confluence("WAIT", confidence=95)})
    rating = star_rating(result, score=90)
    assert rating.stars == 4
    assert rating.label == "Excellent"
    assert rating.elite_gate == {}


# --- compare_to_next ---------------------------------------------------------------


def _scan_result_stub(ticker, verdict="BUY", confidence=80, family_scores=None, error=None):
    return SimpleNamespace(ticker=ticker, verdict=verdict, confidence=confidence, family_scores=family_scores or {}, error=error)


def test_compare_to_next_names_the_strongest_favoring_family():
    a = _scan_result_stub("A.NS", family_scores={"trend": {"bull": 3.0}, "volume": {"bull": 0.5}})
    b = _scan_result_stub("B.NS", family_scores={"trend": {"bull": 1.0}, "volume": {"bull": 0.5}})
    sentence = compare_to_next(a, b)
    assert "B.NS" in sentence
    assert "trend" in sentence


def test_compare_to_next_falls_back_to_confidence_when_no_family_favors_a():
    a = _scan_result_stub("A.NS", confidence=80, family_scores={"trend": {"bull": 1.0}})
    b = _scan_result_stub("B.NS", confidence=70, family_scores={"trend": {"bull": 2.0}})
    sentence = compare_to_next(a, b)
    assert "80%" in sentence and "70%" in sentence


def test_compare_to_next_none_when_result_errored():
    a = _scan_result_stub("A.NS", error="fetch failed")
    b = _scan_result_stub("B.NS")
    assert compare_to_next(a, b) is None


def test_compare_to_next_none_for_wait_verdict():
    a = _scan_result_stub("A.NS", verdict="WAIT")
    b = _scan_result_stub("B.NS")
    assert compare_to_next(a, b) is None
