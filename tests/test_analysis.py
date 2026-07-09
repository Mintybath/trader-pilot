"""
tests/test_analysis.py

Confluence scoring, verdict logic, narrative determinism, trade-plan math,
and a full engine integration run on a synthetic snapshot (no network).
"""

import numpy as np
import pandas as pd
import pytest

from analysis.confluence import BEAR, BULL, NEUTRAL, Evidence, collect_evidence, decide, score
from analysis.engine import analyze
from analysis.narrative import build_narrative
from analysis.trade_plan import build_targets, expected_holding_time
from config import CONFLUENCE_FAMILY_CAP
from journal.store import connect
from pipeline import TickerSnapshot, build_indicators
from signals.rules import evaluate


def _ev(id, family, direction, weight=1.0):
    return Evidence(id=id, family=family, direction=direction, weight=weight, sentence=f"{id} sentence (42.0)")


# --- scoring -------------------------------------------------------------------


def test_family_cap_limits_correlated_evidence():
    # Five momentum bulls at weight 1.0 must score the family cap, not 5.0.
    evidence = [_ev(f"m{i}", "momentum", BULL) for i in range(5)]
    bull, bear, families = score(evidence)
    assert bull == CONFLUENCE_FAMILY_CAP
    assert bear == 0.0
    assert families["momentum"]["bull"] == 5.0  # raw sum preserved for display


def test_score_sums_across_families():
    evidence = [_ev("m", "momentum", BULL), _ev("t", "trend", BULL), _ev("v", "volume", BEAR)]
    bull, bear, _ = score(evidence)
    assert bull == 2.0
    assert bear == 1.0


# --- verdict -------------------------------------------------------------------


def test_rule_buy_is_never_overridden():
    evidence = [_ev("t", "trend", BEAR, 2.0)]  # evidence disagrees...
    conf = decide("BUY", evidence, adx_value=30.0, rvol=1.5)
    assert conf.verdict == "BUY"  # ...but the rules' trigger stands
    assert conf.confidence == 0  # with honestly-zero agreement
    assert conf.confidence_band == "low"


def test_high_confidence_buy_when_evidence_agrees():
    evidence = [_ev("m", "momentum", BULL), _ev("t", "trend", BULL), _ev("s", "structure", BULL)]
    conf = decide("BUY", evidence, adx_value=30.0, rvol=1.5)
    assert conf.confidence == 100
    assert conf.confidence_band == "high"


def test_wait_upgrades_to_no_trade_only_when_choppy_and_dead():
    evidence = [_ev("m", "momentum", NEUTRAL)]
    chop_dead = decide("WAIT", evidence, adx_value=12.0, rvol=0.4)
    assert chop_dead.verdict == "NO_TRADE"
    assert "ADX" in chop_dead.no_trade_reason and "relative volume" in chop_dead.no_trade_reason

    chop_active = decide("WAIT", evidence, adx_value=12.0, rvol=1.4)
    assert chop_active.verdict == "WAIT"
    trending_dead = decide("WAIT", evidence, adx_value=30.0, rvol=0.4)
    assert trending_dead.verdict == "WAIT"


# --- narrative -------------------------------------------------------------------


def test_narrative_splits_reasons_and_counters_by_verdict_side():
    evidence = [_ev("bull1", "trend", BULL, 1.2), _ev("bear1", "momentum", BEAR, 1.0), _ev("n1", "volatility", NEUTRAL, 0.5)]
    conf = decide("BUY", evidence, adx_value=30.0, rvol=1.2)
    narrative = build_narrative(conf)

    assert narrative["reasons"] == ["bull1 sentence (42.0)"]
    assert narrative["counter_arguments"] == ["bear1 sentence (42.0)"]
    assert narrative["neutral_observations"] == ["n1 sentence (42.0)"]
    assert "BUY because:" in narrative["summary"]
    assert "not probability of profit" in narrative["headline"]


def test_narrative_is_deterministic():
    evidence = [_ev("a", "trend", BULL), _ev("b", "momentum", BEAR), _ev("c", "volume", BULL, 0.7)]
    conf1 = decide("WAIT", evidence, adx_value=25.0, rvol=1.0)
    conf2 = decide("WAIT", list(evidence), adx_value=25.0, rvol=1.0)
    assert build_narrative(conf1) == build_narrative(conf2)


# --- trade plan -------------------------------------------------------------------


def _plan_df():
    # Zigzag leaving confirmed resistance swings above the final price.
    anchors = [100, 108, 102, 112, 105, 116, 108, 110]
    closes = []
    for a, b in zip(anchors, anchors[1:]):
        closes.extend(np.linspace(a, b, 5, endpoint=False))
    closes.append(float(anchors[-1]))
    closes = pd.Series(closes)
    return pd.DataFrame(
        {
            "Open": closes.shift(1).fillna(closes.iloc[0]),
            "High": closes + 0.2,
            "Low": closes - 0.2,
            "Close": closes,
            "Volume": [1000] * len(closes),
            "session_date": ["2024-01-02"] * len(closes),
        }
    )


def test_targets_use_structure_first_then_flagged_fallbacks():
    df = _plan_df()
    entry = float(df["Close"].iloc[-1])  # 110, below the 112.2/116.2 swing highs
    targets = build_targets("BUY", entry, df, stop_price=entry - 2.0)

    assert len(targets) == 3
    assert targets[0]["structural"] is True
    assert targets[0]["price"] == pytest.approx(112.2)
    prices = [t["price"] for t in targets]
    assert prices == sorted(prices)  # monotonic ladder
    fallbacks = [t for t in targets if not t["structural"]]
    for t in fallbacks:
        assert "non-structural" in t["basis"]
    for t in targets:
        assert t["rr"] > 0


def test_expected_holding_time_math():
    est = expected_holding_time(entry_price=100.0, first_target=104.0, atr_value=0.5, interval_minutes=15)
    assert est["candles"] == 8.0
    assert est["hours"] == 2.0
    assert "not a promise" in est["note"]
    assert expected_holding_time(100.0, None, 0.5, 15) is None
    assert expected_holding_time(100.0, 104.0, None, 15) is None


# --- engine integration (no network) ------------------------------------------------


def _synthetic_snapshot(ticker="TEST.NS"):
    rng = np.random.default_rng(3)
    steps = rng.normal(0.05, 0.4, 400)
    closes = pd.Series(100 + steps.cumsum())
    idx = pd.date_range("2024-01-02 09:15", periods=400, freq="15min")
    raw = pd.DataFrame(
        {
            "Open": closes.shift(1).fillna(closes.iloc[0]).values,
            "High": (closes + 0.3).values,
            "Low": (closes - 0.3).values,
            "Close": closes.values,
            "Volume": rng.integers(500, 5000, 400),
        },
        index=idx,
    )
    raw["session_date"] = idx.date
    df = build_indicators(raw)

    result = evaluate(df)
    current_price = float(df["Close"].iloc[-1])
    from structure.levels import nearest_levels
    from structure.swings import classify_trend

    return TickerSnapshot(
        ticker=ticker,
        current_price=current_price,
        trend=classify_trend(df),
        levels=nearest_levels(df, current_price),
        df=df,
        rule_result=result,
        explanation="synthetic explanation",
    )


def test_engine_produces_complete_result():
    conn = connect(":memory:")
    snap = _synthetic_snapshot()
    result = analyze(conn, snap)

    assert result.error is None
    assert result.confluence.verdict in ("BUY", "SELL", "WAIT", "NO_TRADE")
    assert 0 <= result.confluence.confidence <= 100
    assert result.stops is not None and result.stops["candidates"]
    assert result.narrative["headline"]
    assert result.candle_ts is not None
    # Every reason quotes its computed data: a number, or for the swing-
    # structure classification, the actual swing-label sequence.
    for sentence in result.narrative["reasons"]:
        has_number = any(ch.isdigit() for ch in sentence)
        has_labels = any(tag in sentence for tag in ("HH", "HL", "LH", "LL"))
        assert has_number or has_labels, sentence


def test_engine_enrichment_is_memoized_per_candle():
    conn = connect(":memory:")
    snap = _synthetic_snapshot(ticker="MEMO.NS")
    r1 = analyze(conn, snap)
    r2 = analyze(conn, snap)
    assert r1.enriched_df is r2.enriched_df  # same object: cache hit


def test_engine_narrative_deterministic_for_same_snapshot():
    conn = connect(":memory:")
    snap = _synthetic_snapshot(ticker="DET.NS")
    assert analyze(conn, snap).narrative == analyze(conn, snap).narrative
