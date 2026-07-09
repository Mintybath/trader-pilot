"""
server/serializers.py

Turn pipeline.py's dataclasses / pandas DataFrames into plain JSON-safe
dicts. Ported verbatim from the retired Flask dashboard/app.py -- pure
formatting, no decisions. This is the only place the web layer touches
pandas objects.
"""

from pipeline import IndexSnapshot, TickerSnapshot


def safe_float(value) -> float | None:
    return None if value is None else float(value)


def serialize_levels(levels: dict | None) -> dict | None:
    if levels is None:
        return None
    return {
        "support": [float(p) for p in levels["support"]],
        "resistance": [float(p) for p in levels["resistance"]],
    }


def serialize_rule_result(result) -> dict | None:
    if result is None:
        return None
    return {
        "signal": result.signal,
        "buy_conditions": result.buy_conditions,
        "sell_conditions": result.sell_conditions,
        "values": {k: safe_float(v) for k, v in result.values.items()},
    }


def serialize_ticker_snapshot(snap: TickerSnapshot) -> dict:
    if snap.error:
        return {"ticker": snap.ticker, "error": snap.error}
    return {
        "ticker": snap.ticker,
        "error": None,
        "current_price": safe_float(snap.current_price),
        "trend": snap.trend,
        "levels": serialize_levels(snap.levels),
        "rule_result": serialize_rule_result(snap.rule_result),
        "explanation": snap.explanation,
        "closed_trades": snap.closed_trades,
        "trade_actions": snap.trade_actions,
        "already_logged": snap.already_logged,
        "newly_logged": snap.newly_logged,
        "stop_target": snap.stop_target,
    }


def serialize_index_snapshot(snap: IndexSnapshot) -> dict:
    if snap.error:
        return {"ticker": snap.ticker, "error": snap.error}
    return {
        "ticker": snap.ticker,
        "error": None,
        "current_price": safe_float(snap.current_price),
        "trend": snap.trend,
        "levels": serialize_levels(snap.levels),
    }


def serialize_candles(df, sessions: int) -> list[dict]:
    """
    One dict per candle, limited to the most recent `sessions` trading
    day(s) (using the same session_date column indicators/vwap.py resets
    on -- see data/fetch.py). Session-based rather than a raw candle count:
    charting libraries space intraday bars by real elapsed time, and NSE's
    ~17-hour overnight gap between sessions would otherwise squeeze the
    actual candles into a tiny cluster on a mostly-empty chart.

    Volume must be explicitly cast to int: pandas gives it numpy.int64,
    which Python's json encoder can't serialize directly.
    """
    recent_sessions = sorted(df["session_date"].unique())[-sessions:]
    trimmed = df[df["session_date"].isin(recent_sessions)]
    indicator_cols = [c for c in ("rsi", "vwap", "sma", "macd_line", "signal_line", "vol_ratio") if c in trimmed.columns]

    rows = []
    for ts, row in trimmed.iterrows():
        candle = {
            "time": int(ts.timestamp()),
            "open": float(row["Open"]),
            "high": float(row["High"]),
            "low": float(row["Low"]),
            "close": float(row["Close"]),
            "volume": int(row["Volume"]),
        }
        for col in indicator_cols:
            candle[col] = float(row[col])
        rows.append(candle)
    return rows
