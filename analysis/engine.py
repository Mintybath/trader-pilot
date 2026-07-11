"""
analysis/engine.py

The one orchestrator for a full TraderPilot AI analysis. The sequence:

  1. pipeline.get_ticker_snapshot()  -- UNCHANGED existing code: fetch,
     base indicators, BUY/SELL/WAIT rules, explanation, journal writes.
     (Still the only place a paper trade is ever created.)
  2. indicators_ext.registry.enrich() on the snapshot's DataFrame --
     memoized per ticker until a new candle closes.
  3. structure_ext detectors + pattern recognition.
  4. Confluence scoring -> verdict/confidence (analysis/confluence.py).
  5. Trade plan: stops (risk/stops.py), targets/holding time/invalidations
     (analysis/trade_plan.py), position sizing (risk/position.py),
     management plan (risk/management.py).
  6. Narrative rendering (analysis/narrative.py).
  7. Audit row in analysis_snapshots (userdata/store.py), one per candle.

Steps 2-7 are read-only with respect to trading state.
"""

from dataclasses import dataclass, field

import pandas as pd

import config
from analysis.confluence import Confluence, collect_evidence, decide
from analysis.narrative import build_narrative
from analysis.trade_plan import build_targets, expected_holding_time, invalidations
from indicators_ext.registry import enrich, session_facts
from patterns.candlesticks import candlestick_patterns
from patterns.chart_patterns import chart_patterns
from pipeline import TickerSnapshot
from regime.classifier import RegimeResult
from risk.management import management_plan
from risk.position import position_size
from risk.stops import stop_candidates
from structure_ext.bos_choch import structure_events
from structure_ext.fvg import fair_value_gaps
from structure_ext.liquidity import liquidity_zones
from structure_ext.order_blocks import order_blocks
from structure_ext.swing_points import recent_labels, swing_points
from structure_ext.trendlines import trendlines
from structure_ext.zones import supply_demand_zones

_INTERVAL_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "60m": 60, "1h": 60, "1d": 375}


@dataclass
class AnalysisResult:
    ticker: str
    error: str | None = None
    snapshot: TickerSnapshot | None = None
    enriched_df: pd.DataFrame | None = None
    facts: dict = field(default_factory=dict)
    structure: dict = field(default_factory=dict)
    candle_hits: list = field(default_factory=list)
    pattern_hits: list = field(default_factory=list)
    confluence: Confluence | None = None
    stops: dict | None = None
    targets: list = field(default_factory=list)
    holding_time: dict | None = None
    invalidation_list: list = field(default_factory=list)
    position: dict | None = None
    management: dict | None = None
    narrative: dict | None = None
    candle_ts: str | None = None
    interval: str = config.INTERVAL


# Enrichment memo: {(ticker, interval): (last_candle_ts, enriched_df, derived_dict)}.
# Keyed on interval as well as ticker -- the market scanner analyzes the
# same ticker at multiple intervals (15m intraday, 1d swing) within one
# running process, and a memo keyed on ticker alone would silently serve
# one interval's cached enrichment to the other. A new candle on either
# interval is the only thing that invalidates its own entry (see plan §12).
_enrichment_memo: dict[tuple[str, str], tuple] = {}


def _enriched_and_derived(ticker: str, interval: str, df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    last_ts = df.index[-1].isoformat() if hasattr(df.index[-1], "isoformat") else str(df.index[-1])
    memo_key = (ticker, interval)
    memo = _enrichment_memo.get(memo_key)
    if memo is not None and memo[0] == last_ts and len(memo[1]) == len(df):
        return memo[1], memo[2]

    enriched = enrich(df)
    points = swing_points(enriched)
    derived = {
        "facts": session_facts(enriched),
        "points": points,
        "structure": {
            "labels": recent_labels(points),
            "events": structure_events(enriched, points),
            "liquidity": liquidity_zones(enriched, points),
            "order_blocks": order_blocks(enriched, enriched["atr"]),
            "fvgs": fair_value_gaps(enriched),
            "zones": supply_demand_zones(enriched, points),
            "trendlines": trendlines(enriched, points),
        },
        "candle_hits": candlestick_patterns(enriched),
        "pattern_hits": chart_patterns(enriched, points),
    }
    _enrichment_memo[memo_key] = (last_ts, enriched, derived)
    return enriched, derived


def analyze(
    conn,
    snapshot: TickerSnapshot,
    settings: dict | None = None,
    interval: str = config.INTERVAL,
    regime: RegimeResult | None = None,
) -> AnalysisResult:
    """
    Full analysis from an already-fetched TickerSnapshot (callers get one
    from dashboard.cache.SnapshotCache so yfinance stays throttled).
    `settings` are the user's stored values (userdata.store.get_settings);
    None falls back to config defaults. `interval` identifies which
    timeframe `snapshot.df` was actually fetched at -- it defaults to
    config.INTERVAL (today's only caller, server/routers/analysis.py,
    doesn't pass it and gets that identical default) but callers analyzing
    a different timeframe (e.g. the market scanner's swing/daily mode)
    must pass the real one so the enrichment memo and holding-time math
    don't mix up two intervals for the same ticker.

    `regime` is TraderPilot's market-wide regime.engine.get_regime() read,
    computed ONCE per request by the caller (which has a real db
    connection) and passed in as plain data -- deliberately NOT fetched
    here, since `conn` is sometimes None on the scanner's read-only path
    (see scanner/engine.py's own comment on why `conn=None` is
    intentional there) and regime detection's universe-breadth proxy needs
    a real connection to read the scanner universe. Absent, evidence
    collection simply contributes no market_context evidence.
    """
    if snapshot.error:
        return AnalysisResult(ticker=snapshot.ticker, error=snapshot.error)

    settings = settings or {}
    capital = settings.get("capital", config.DEFAULT_CAPITAL)
    risk_pct = settings.get("risk_pct_per_trade", config.DEFAULT_RISK_PCT_PER_TRADE)

    df = snapshot.df
    enriched, derived = _enriched_and_derived(snapshot.ticker, interval, df)
    facts, structure = derived["facts"], derived["structure"]

    evidence = collect_evidence(
        enriched, snapshot.trend, facts, structure, derived["pattern_hits"] + derived["candle_hits"], regime=regime
    )
    last = enriched.iloc[-1]
    adx_value = float(last["adx"]) if pd.notna(last.get("adx")) else None
    conf = decide(snapshot.rule_result.signal, evidence, adx_value, facts.get("relative_volume"))

    entry = float(snapshot.current_price)
    # Stops/targets are computed for the verdict direction; for WAIT and
    # NO_TRADE they're computed for the currently-leaning side so the trader
    # can pre-plan -- clearly labeled hypothetical by the verdict itself.
    direction = conf.verdict if conf.verdict in ("BUY", "SELL") else (
        "BUY" if conf.bull_score >= conf.bear_score else "SELL"
    )

    stops = stop_candidates(direction, entry, enriched, snapshot.levels, derived["points"])
    result = AnalysisResult(
        ticker=snapshot.ticker,
        snapshot=snapshot,
        enriched_df=enriched,
        facts=facts,
        structure=structure,
        candle_hits=derived["candle_hits"],
        pattern_hits=derived["pattern_hits"],
        confluence=conf,
        stops=stops,
        interval=interval,
    )
    ts = df.index[-1]
    result.candle_ts = ts.isoformat() if hasattr(ts, "isoformat") else str(ts)

    if stops["recommended_price"] is not None:
        stop = stops["recommended_price"]
        result.targets = build_targets(direction, entry, enriched, stop)
        first_target = result.targets[0]["price"] if result.targets else None
        interval_minutes = _INTERVAL_MINUTES.get(interval, 15)
        result.holding_time = expected_holding_time(entry, first_target, stops["atr"], interval_minutes)
        result.invalidation_list = invalidations(direction, stops, structure["events"], enriched)
        try:
            result.position = position_size(entry, stop, capital=capital, risk_pct=risk_pct).__dict__
        except ValueError as e:
            result.position = {"error": str(e)}
        if first_target is not None:
            result.management = management_plan(direction, entry, stop, first_target, stops["atr"])

    result.narrative = build_narrative(conf)
    return result


def audit_payload(result: AnalysisResult) -> dict:
    """The compact JSON stored in analysis_snapshots -- enough to later
    check 'what did the engine say at this candle' without re-serializing
    the entire analysis."""
    return {
        "verdict": result.confluence.verdict,
        "confidence": result.confluence.confidence,
        "bull_score": result.confluence.bull_score,
        "bear_score": result.confluence.bear_score,
        "entry": float(result.snapshot.current_price),
        "stop": result.stops.get("recommended_price") if result.stops else None,
        "targets": [t["price"] for t in result.targets],
        "reasons": result.narrative["reasons"][:5] if result.narrative else [],
    }
