"""
scanner/snapshot.py

get_scan_snapshot() mirrors pipeline.get_ticker_snapshot()'s READ-ONLY
portion exactly -- fetch, build_indicators, classify_trend, nearest_levels,
evaluate, explain -- reusing every one of those functions unchanged. It
takes NO database connection (structurally cannot touch the journal) and
never calls log_signal / evaluate_open_trades / signal_already_logged.

This is the one piece of the scanner that matters most for correctness:
the scanner evaluates 150+ candidates the user never explicitly added to a
real watchlist. If it used pipeline.get_ticker_snapshot() directly, any of
those candidates firing a BUY/SELL on the current candle would silently
get written into the user's real paper-trading journal -- corrupting
win-rate/R-multiple analytics with phantom trades nobody decided to track.
The existing watchlist/CLI flow (pipeline.get_ticker_snapshot, called from
server/routers/analysis.py and cli.py) remains the ONLY path that ever
journals a signal. This function fetches through market_data's provider
abstraction (not data.fetch directly) since it's new, presentation-layer
code -- consistent with how server/routers/candles.py's display-only pull
was migrated in the market-data-layer redesign.
"""

from pipeline import FetchError, TickerSnapshot, build_indicators
from market_data.cache import CandleCache
from market_data.registry import get_provider
from signals.explain import GlossaryTracker, explain
from signals.rules import evaluate
from structure.levels import nearest_levels
from structure.swings import classify_trend


def get_scan_snapshot(
    ticker: str, interval: str, period: str, cache: CandleCache | None = None
) -> TickerSnapshot:
    """
    Read-only equivalent of pipeline.get_ticker_snapshot() for one ticker
    at an arbitrary interval/period, with no journal side effects at all.
    `closed_trades`/`trade_actions`/`already_logged`/`newly_logged`/
    `stop_target` are left at their TickerSnapshot defaults (empty/False/
    None) since there is no open-trade evaluation or signal logging here.

    `cache`, when provided (scanner/engine.py passes its shared instance
    during a scan), makes the fetch candle-boundary-aware -- scanning the
    same ticker repeatedly within one candle window reuses the cached
    history instead of re-fetching. Omitting it (the default, used by
    ad-hoc/test calls) fetches directly every time.
    """
    try:
        if cache is not None:
            raw = cache.get_or_refresh(
                ticker, interval, lambda: get_provider().get_history(ticker, interval=interval, period=period)
            )
        else:
            raw = get_provider().get_history(ticker, interval=interval, period=period)
    except FetchError as e:
        return TickerSnapshot(ticker=ticker, error=f"could not fetch data ({e})")

    df = build_indicators(raw)
    if len(df) < 2:
        return TickerSnapshot(ticker=ticker, error="not enough data yet after indicator warm-up.")

    current_price = df["Close"].iloc[-1]
    trend = classify_trend(df)
    levels = nearest_levels(df, current_price)

    result = evaluate(df)
    glossary = GlossaryTracker()
    explanation = explain(ticker, result, trend, levels, glossary)

    return TickerSnapshot(
        ticker=ticker,
        current_price=current_price,
        trend=trend,
        levels=levels,
        df=df,
        rule_result=result,
        explanation=explanation,
    )
