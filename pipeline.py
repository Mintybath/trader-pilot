"""
pipeline.py

Shared orchestration: fetch -> compute indicators -> detect structure ->
evaluate the rule engine -> explain -> touch the paper trade journal. This
is the one place that sequence lives. Both cli.py (formats it to terminal
text) and dashboard/app.py (formats it to JSON) call the exact same
functions here, so there is a single source of truth for "what happens when
we process a ticker" -- neither interface reimplements it.
"""

from dataclasses import dataclass, field
from datetime import date

import pandas as pd

import config
from data.fetch import FetchError, fetch_ohlcv
from indicators.macd import macd
from indicators.moving_average import sma
from indicators.rsi import rsi
from indicators.volume import volume_ratio
from indicators.vwap import vwap
from journal.evaluator import evaluate_open_trades
from journal.store import get_all_trades, get_open_trades, log_signal, signal_already_logged
from journal.stop_target import compute_stop_target
from risk.position import daily_loss_status, open_exposure_status
from signals.explain import GlossaryTracker, explain
from signals.rules import RuleResult, evaluate
from structure.levels import nearest_levels
from structure.swings import classify_trend
from userdata.store import get_settings


def build_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Attach every indicator column to a raw OHLCV DataFrame and drop the
    warm-up rows where any of them are still NaN, so downstream code always
    sees fully-formed values.

    Not used for the index ticker (see get_index_snapshot) -- an index has
    no real traded volume, which would make volume_ratio a 0/0 NaN on every
    row and wipe out the whole DataFrame here.
    """
    df = df.copy()
    df["rsi"] = rsi(df["Close"])
    df["sma"] = sma(df["Close"])
    df["vwap"] = vwap(df)
    df["vol_ratio"] = volume_ratio(df["Volume"])
    df = df.join(macd(df["Close"]))
    return df.dropna()


@dataclass
class TickerSnapshot:
    """
    Everything that resulted from processing one watchlist ticker on this
    run. `error` is set (and everything else left at its default) when the
    fetch failed or there wasn't enough data -- callers should check it
    first, the same way cli.py's original early-return did.
    """

    ticker: str
    error: str | None = None
    current_price: float | None = None
    trend: str | None = None
    levels: dict | None = None
    df: pd.DataFrame | None = None
    rule_result: RuleResult | None = None
    explanation: str | None = None
    closed_trades: list = field(default_factory=list)
    trade_actions: list = field(default_factory=list)
    entry_timestamp: str | None = None
    already_logged: bool = False
    newly_logged: bool = False
    stop_target: dict | None = None
    blocked_reason: str | None = None  # set when the rule engine fired but a risk limit blocked journaling it


@dataclass
class IndexSnapshot:
    """Market-backdrop-only snapshot for the index ticker -- no rule
    evaluation, no journal activity (see get_index_snapshot for why)."""

    ticker: str
    error: str | None = None
    current_price: float | None = None
    trend: str | None = None
    levels: dict | None = None
    df: pd.DataFrame | None = None


def _risk_gate_block_reason(conn) -> str | None:
    """
    Real, hard enforcement of the two risk limits that are genuinely
    checkable today (daily loss %, max concurrent open trades) -- the ONLY
    place in the app that can prevent a rule-engine trigger from being
    journaled. Reuses risk.position's existing, previously advisory-only
    daily_loss_status()/open_exposure_status() calculators verbatim (no new
    risk math), against the account's real settings (userdata.store) --
    read here directly rather than threaded through every caller, so the
    gate can never be silently bypassed by a call site that forgot to pass
    settings. Sector exposure and leverage are deliberately NOT gated: no
    sector metadata exists anywhere in this codebase, and this app never
    models margin/leverage (position sizing is always capped at
    cash-affordable shares) -- a fake gate on a limit that can't actually
    be evaluated would be worse than no gate at all.

    Returns a human-readable block reason, or None if the signal may be
    journaled.
    """
    settings = get_settings(conn)
    today = date.today().isoformat()
    todays_r = [
        r
        for t in get_all_trades(conn)
        if t["status"] != "OPEN" and (t["outcome_timestamp"] or "").startswith(today)
        for r in [compute_r_multiple(t)]
        if r is not None
    ]

    loss_status = daily_loss_status(
        todays_r,
        capital=settings["capital"],
        risk_pct=settings["risk_pct_per_trade"],
        max_daily_loss_pct=settings["max_daily_loss_pct"],
    )
    if loss_status["breached"]:
        return (
            "Signal met all conditions but was not journaled: today's daily loss limit is already reached "
            f"({loss_status['realized_loss_pct']:.2%} lost vs the {loss_status['limit_pct']:.2%} limit). "
            f"{loss_status['note']}"
        )

    exposure_status = open_exposure_status(len(get_open_trades(conn)), settings["max_open_trades"])
    if exposure_status["at_limit"]:
        return (
            "Signal met all conditions but was not journaled: max open trades already reached "
            f"({exposure_status['open_trades']}/{exposure_status['max_open_trades']}). {exposure_status['note']}"
        )

    return None


def get_ticker_snapshot(conn, ticker: str, glossary: GlossaryTracker) -> TickerSnapshot:
    """
    Fetch, compute, signal, log, and evaluate for one watchlist stock --
    the logic that used to be inline in cli.py's process_ticker(), now
    returning structured data instead of a formatted string.
    """
    try:
        raw = fetch_ohlcv(ticker)
    except FetchError as e:
        return TickerSnapshot(ticker=ticker, error=f"could not fetch data ({e})")

    df = build_indicators(raw)
    if len(df) < 2:
        return TickerSnapshot(ticker=ticker, error="not enough data yet after indicator warm-up.")

    current_price = df["Close"].iloc[-1]
    trend = classify_trend(df)
    levels = nearest_levels(df, current_price)

    closed_trades, trade_actions = evaluate_open_trades(conn, ticker, df, glossary)

    result = evaluate(df)
    explanation = explain(ticker, result, trend, levels, glossary)

    snapshot = TickerSnapshot(
        ticker=ticker,
        current_price=current_price,
        trend=trend,
        levels=levels,
        df=df,
        rule_result=result,
        explanation=explanation,
        closed_trades=closed_trades,
        trade_actions=trade_actions,
    )

    if result.signal in ("BUY", "SELL"):
        entry_timestamp = df.index[-1].isoformat()
        snapshot.entry_timestamp = entry_timestamp

        if signal_already_logged(conn, ticker, entry_timestamp):
            snapshot.already_logged = True
        else:
            blocked = _risk_gate_block_reason(conn)
            if blocked:
                snapshot.blocked_reason = blocked
            else:
                conditions = result.buy_conditions if result.signal == "BUY" else result.sell_conditions
                rule_fired = ",".join(name for name, held in conditions.items() if held)
                stop_target = compute_stop_target(result.signal, current_price, levels)

                log_signal(
                    conn,
                    timestamp=entry_timestamp,
                    ticker=ticker,
                    signal_type=result.signal,
                    entry_price=current_price,
                    stop_price=stop_target["stop"],
                    target_price=stop_target["target"],
                    rule_fired=rule_fired,
                    explanation=explanation,
                    trend_at_entry=trend,
                )
                snapshot.newly_logged = True
                snapshot.stop_target = stop_target

    return snapshot


def get_index_snapshot(ticker: str) -> IndexSnapshot:
    """
    Market-backdrop-only handling for the NIFTY index: trend and nearest
    support/resistance from raw price data, no BUY/SELL signal. Indices
    don't get a signal because Yahoo reports zero traded volume for them
    (see data/fetch.py), and the rule engine's volume condition needs a
    real reading -- so there's nothing honest to compute there. Mirrors
    what used to be inline in cli.py's process_index().
    """
    try:
        raw = fetch_ohlcv(ticker)
    except FetchError as e:
        return IndexSnapshot(ticker=ticker, error=f"could not fetch data ({e})")

    if len(raw) < 2:
        return IndexSnapshot(ticker=ticker, error="not enough data pulled yet.")

    current_price = raw["Close"].iloc[-1]
    trend = classify_trend(raw)
    levels = nearest_levels(raw, current_price)

    return IndexSnapshot(ticker=ticker, current_price=current_price, trend=trend, levels=levels, df=raw)


def compute_r_multiple(trade: dict) -> float | None:
    """
    How many R a closed trade achieved: (outcome - entry) / initial_R for a
    BUY, mirrored for a SELL, where initial_R = |entry - original_stop|
    (the same R concept journal/trade_manager.py uses for in-trade
    decisions -- this is a display-only computation for the history view,
    never used to make a decision, which is why it lives here rather than
    in trade_manager.py).

    Returns None for still-OPEN trades (no outcome yet) or the degenerate
    case where initial R was zero (entry == original stop).
    """
    if trade["outcome_price"] is None:
        return None

    initial_r = abs(trade["entry_price"] - trade["original_stop_price"])
    if initial_r == 0:
        return None

    if trade["signal_type"] == "BUY":
        raw_gain = trade["outcome_price"] - trade["entry_price"]
    else:
        raw_gain = trade["entry_price"] - trade["outcome_price"]

    return raw_gain / initial_r
