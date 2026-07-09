"""
dashboard/app.py

Flask JSON API for the Trader Pilot dashboard -- read-only, localhost-only.
Every route is a thin JSON adapter over pipeline.py (the exact same
orchestration cli.py uses) and journal/store.py directly. No signal,
indicator, or journal logic lives in this file -- it only fetches,
serializes, and serves.

No POST/PUT/DELETE anywhere: this dashboard can only ever look at data, the
same as the CLI. Binds to 127.0.0.1 only, never 0.0.0.0 -- "no hosting"
applies here just as much as everywhere else in this project.
"""

from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

import config
from dashboard.cache import SnapshotCache
from journal.store import connect, get_all_trades, get_open_trades, get_trade_events
from pipeline import IndexSnapshot, TickerSnapshot, compute_r_multiple
from signals.explain import GlossaryTracker

FRONTEND_DIST = Path(__file__).parent / "frontend" / "dist"

app = Flask(__name__)
_cache = SnapshotCache()


# ---------------------------------------------------------------------------
# Serialization: turn pipeline.py's dataclasses / pandas DataFrames into
# plain JSON-safe dicts. This is the ONLY new logic in this file -- pure
# formatting, no decisions.
# ---------------------------------------------------------------------------


def _safe_float(value) -> float | None:
    return None if value is None else float(value)


def _serialize_levels(levels: dict | None) -> dict | None:
    if levels is None:
        return None
    return {
        "support": [float(p) for p in levels["support"]],
        "resistance": [float(p) for p in levels["resistance"]],
    }


def _serialize_rule_result(result) -> dict | None:
    if result is None:
        return None
    return {
        "signal": result.signal,
        "buy_conditions": result.buy_conditions,
        "sell_conditions": result.sell_conditions,
        "values": {k: _safe_float(v) for k, v in result.values.items()},
    }


def _serialize_ticker_snapshot(snap: TickerSnapshot) -> dict:
    if snap.error:
        return {"ticker": snap.ticker, "error": snap.error}
    return {
        "ticker": snap.ticker,
        "error": None,
        "current_price": _safe_float(snap.current_price),
        "trend": snap.trend,
        "levels": _serialize_levels(snap.levels),
        "rule_result": _serialize_rule_result(snap.rule_result),
        "explanation": snap.explanation,
        "closed_trades": snap.closed_trades,
        "trade_actions": snap.trade_actions,
        "already_logged": snap.already_logged,
        "newly_logged": snap.newly_logged,
        "stop_target": snap.stop_target,
    }


def _serialize_index_snapshot(snap: IndexSnapshot) -> dict:
    if snap.error:
        return {"ticker": snap.ticker, "error": snap.error}
    return {
        "ticker": snap.ticker,
        "error": None,
        "current_price": _safe_float(snap.current_price),
        "trend": snap.trend,
        "levels": _serialize_levels(snap.levels),
    }


def _serialize_candles(df, sessions: int) -> list[dict]:
    """
    One dict per candle, limited to the most recent `sessions` trading
    day(s) (using the same session_date column indicators/vwap.py resets
    on -- see data/fetch.py). Deliberately session-based rather than a raw
    candle count: charting libraries space intraday bars by real elapsed
    time, and NSE's ~17-hour overnight gap between sessions would otherwise
    squeeze the actual candles into a tiny cluster with a mostly-empty
    chart -- 30 *candles* can still span a real 25-hour window and cross
    that gap. A whole trading session has no such gap (continuous 15m
    candles, 9:15-15:30 IST), so this is also what keeps the chart visually
    full rather than mostly whitespace.

    Volume must be explicitly cast to int: pandas gives it numpy.int64,
    which (unlike numpy.float64) Python's json encoder can't serialize
    directly.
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


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/api/watchlist")
def api_watchlist():
    return jsonify({"index": config.INDEX_TICKER, "tickers": config.WATCHLIST})


@app.get("/api/snapshot/<ticker>")
def api_snapshot(ticker: str):
    if ticker == config.INDEX_TICKER:
        snap = _cache.get_index_snapshot(ticker)
        return jsonify(_serialize_index_snapshot(snap))

    conn = connect()
    # A fresh GlossaryTracker per snapshot computation (not shared across
    # requests): the dashboard shows one ticker's explanation at a time
    # rather than cli.py's scan-through-the-whole-watchlist report, so
    # every ticker's panel should get full glossary definitions rather than
    # tapering off based on which OTHER tickers happened to be viewed
    # earlier. Cached snapshots (see dashboard/cache.py) still reuse the
    # exact same already-computed text for repeat requests within the TTL.
    glossary = GlossaryTracker()
    snap = _cache.get_ticker_snapshot(conn, ticker, glossary)
    return jsonify(_serialize_ticker_snapshot(snap))


@app.get("/api/candles/<ticker>")
def api_candles(ticker: str):
    sessions = request.args.get("sessions", default=1, type=int)

    if ticker == config.INDEX_TICKER:
        snap = _cache.get_index_snapshot(ticker)
    else:
        conn = connect()
        snap = _cache.get_ticker_snapshot(conn, ticker, GlossaryTracker())

    if snap.error or snap.df is None:
        return jsonify({"ticker": ticker, "error": snap.error or "no data", "candles": []})

    open_trade = None
    if ticker != config.INDEX_TICKER:
        conn = connect()
        open_trades = get_open_trades(conn, ticker=ticker)
        if open_trades:
            latest = open_trades[0]
            open_trade = {
                "entry_price": latest["entry_price"],
                "stop_price": latest["stop_price"],
                "target_price": latest["target_price"],
                "signal_type": latest["signal_type"],
            }

    return jsonify(
        {
            "ticker": ticker,
            "error": None,
            "candles": _serialize_candles(snap.df, sessions),
            "levels": _serialize_levels(snap.levels),
            "open_trade": open_trade,
        }
    )


@app.get("/api/journal/open")
def api_journal_open():
    conn = connect()
    trades = get_open_trades(conn)
    return jsonify([{**t, "events": get_trade_events(conn, t["id"])} for t in trades])


@app.get("/api/journal/history")
def api_journal_history():
    conn = connect()
    closed = [t for t in get_all_trades(conn) if t["status"] != "OPEN"]
    return jsonify([{**t, "r_multiple": compute_r_multiple(t)} for t in closed])


@app.get("/")
def serve_index():
    if not (FRONTEND_DIST / "index.html").exists():
        return jsonify(
            {
                "error": "frontend not built yet -- run `npm run build` in dashboard/frontend, "
                "or use the dashboard-dev launch.json config for hot-reload development."
            }
        ), 501
    return send_from_directory(FRONTEND_DIST, "index.html")


@app.get("/<path:asset_path>")
def serve_static_asset(asset_path: str):
    if (FRONTEND_DIST / asset_path).is_file():
        return send_from_directory(FRONTEND_DIST, asset_path)
    return jsonify({"error": "not found"}), 404


def main() -> None:
    app.run(host="127.0.0.1", port=config.DASHBOARD_PORT, debug=True)


if __name__ == "__main__":
    # Run as `python -m dashboard.app` from the project root, not
    # `python dashboard/app.py` directly -- a directly-run script puts its
    # own directory (dashboard/) on sys.path instead of the project root,
    # which breaks `import config`, `import pipeline`, and every
    # `from journal...` / `from signals...` import in this file.
    main()
