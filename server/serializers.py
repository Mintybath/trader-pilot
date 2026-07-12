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
        "blocked_reason": snap.blocked_reason,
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


# ---------------------------------------------------------------------------
# Extended serialization: analysis/engine.py's AnalysisResult -> JSON.
# Same rule as above: pure formatting, no decisions.
# ---------------------------------------------------------------------------

# The indicator matrix shown in the UI: column -> display label.
MATRIX_COLUMNS = {
    "rsi": "RSI",
    "macd_line": "MACD line",
    "signal_line": "MACD signal",
    "vwap": "VWAP",
    "sma": "SMA20",
    "ema_fast": "EMA20",
    "ema_slow": "EMA50",
    "atr": "ATR",
    "adx": "ADX",
    "plus_di": "+DI",
    "minus_di": "-DI",
    "obv": "OBV",
    "cci": "CCI",
    "mfi": "MFI",
    "stoch_rsi_k": "StochRSI %K",
    "stoch_rsi_d": "StochRSI %D",
    "bb_upper": "Bollinger upper",
    "bb_mid": "Bollinger mid",
    "bb_lower": "Bollinger lower",
    "bb_pct_b": "Bollinger %B",
    "kc_upper": "Keltner upper",
    "kc_lower": "Keltner lower",
    "dc_upper": "Donchian upper",
    "dc_lower": "Donchian lower",
    "tenkan": "Ichimoku tenkan",
    "kijun": "Ichimoku kijun",
    "senkou_a": "Cloud A",
    "senkou_b": "Cloud B",
    "supertrend": "Supertrend",
    "st_direction": "Supertrend dir",
    "psar": "PSAR",
    "vol_ratio": "Volume ratio",
    "atr_pct": "ATR %",
    "returns_vol": "Returns vol",
}


def _clean(value):
    """Recursively make analysis dicts JSON-safe (numpy scalars -> python,
    NaN -> None)."""
    import math

    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if hasattr(value, "item"):  # numpy scalar
        value = value.item()
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return value


def serialize_evidence(e) -> dict:
    return {
        "id": e.id,
        "family": e.family,
        "direction": "bullish" if e.direction > 0 else "bearish" if e.direction < 0 else "neutral",
        "weight": e.weight,
        "sentence": e.sentence,
        "value": safe_float(e.value),
    }


def indicator_matrix(df) -> dict:
    """Last-candle value for every known indicator column (None while a
    slow indicator is still warming up)."""
    import pandas as pd

    last = df.iloc[-1]
    out = {}
    for col, label in MATRIX_COLUMNS.items():
        if col in df.columns:
            v = last[col]
            out[col] = {"label": label, "value": float(v) if pd.notna(v) else None}
    return out


def serialize_analysis(result) -> dict:
    """analysis/engine.py's AnalysisResult -> the /api/v1/analysis payload."""
    if result.error:
        return {"ticker": result.ticker, "error": result.error}

    snap = result.snapshot
    conf = result.confluence
    return _clean(
        {
            "ticker": result.ticker,
            "error": None,
            "interval": result.interval,
            "candle_ts": result.candle_ts,
            "current_price": safe_float(snap.current_price),
            "trend": snap.trend,
            "levels": serialize_levels(snap.levels),
            "rule_result": serialize_rule_result(snap.rule_result),
            "explanation": snap.explanation,
            "verdict": conf.verdict,
            "confidence": conf.confidence,
            "confidence_band": conf.confidence_band,
            "confidence_note": "Confidence measures evidence agreement, not probability of profit.",
            "scores": {
                "bull": conf.bull_score,
                "bear": conf.bear_score,
                "families": conf.family_scores,
            },
            "no_trade_reason": conf.no_trade_reason,
            "evidence": [serialize_evidence(e) for e in conf.evidence],
            "narrative": result.narrative,
            "stops": result.stops,
            "targets": result.targets,
            "holding_time": result.holding_time,
            "invalidations": result.invalidation_list,
            "position": result.position,
            "management": result.management,
            "indicators": indicator_matrix(result.enriched_df),
            "session_facts": result.facts,
            "structure": result.structure,
            "candlestick_patterns": result.candle_hits,
            "chart_patterns": result.pattern_hits,
            "journal": {
                "already_logged": snap.already_logged,
                "newly_logged": snap.newly_logged,
                "stop_target": snap.stop_target,
                "closed_trades": snap.closed_trades,
                "trade_actions": snap.trade_actions,
                "blocked_reason": snap.blocked_reason,
            },
        }
    )


# ---------------------------------------------------------------------------
# Scanner serialization: scanner.engine.ScanResult / scanner.long_term.
# LongTermResult -> JSON. Same rule as above: pure formatting, no decisions.
# ---------------------------------------------------------------------------


def serialize_scan_result(r) -> dict:
    """scanner.engine.ScanResult -> one opportunity card's worth of JSON."""
    if r.error:
        return {"ticker": r.ticker, "mode": r.mode, "error": r.error}
    return _clean(
        {
            "ticker": r.ticker,
            "mode": r.mode,
            "error": None,
            "score": r.score,
            "label": r.label,
            "stars": r.stars,
            "star_label": r.star_label,
            "elite_gate": r.elite_gate,
            "why_not_elite": r.why_not_elite,
            "verdict": r.verdict,
            "company_name": r.company_name,
            "current_price": safe_float(r.current_price),
            "entry": safe_float(r.entry),
            "stop": safe_float(r.stop),
            "stop_basis": r.stop_basis,
            "targets": r.targets,
            "risk_reward": safe_float(r.risk_reward),
            "confidence": r.confidence,
            "holding_time": r.holding_time,
            "invalidation": r.invalidation,
            "capital_required": safe_float(r.capital_required),
            "estimated_max_loss": safe_float(r.estimated_max_loss),
            "vol_ratio": safe_float(r.vol_ratio),
            "relative_volume": safe_float(r.relative_volume),
            "volume_confirmation": r.volume_confirmation,
            "vwap_status": r.vwap_status,
            "trend_status": r.trend_status,
            "momentum_status": r.momentum_status,
            "reason_summary": r.reason_summary,
            "tags": r.tags,
            "why_higher_than_next": r.why_higher_than_next,
        }
    )


def serialize_long_term_result(lt) -> dict:
    """scanner.long_term.LongTermResult -> JSON."""
    if lt.error:
        return {"ticker": lt.ticker, "error": lt.error}
    return _clean(
        {
            "ticker": lt.ticker,
            "error": None,
            "current_price": safe_float(lt.current_price),
            "trend": lt.trend,
            "support": lt.support,
            "resistance": lt.resistance,
            "accumulation_zone": lt.accumulation_zone,
            "thesis_points": lt.thesis_points,
            "risk_factors": lt.risk_factors,
            "holding_horizon": lt.holding_horizon,
            "exit_zones": lt.exit_zones,
            "position_scaling": lt.position_scaling,
            "candle_ts": lt.candle_ts,
        }
    )


def serialize_regime(regime) -> dict:
    """regime.classifier.RegimeResult -> JSON."""
    return _clean(
        {
            "direction_label": regime.direction_label,
            "volatility_label": regime.volatility_label,
            "day_type_label": regime.day_type_label,
            "direction_reasons": regime.direction_reasons,
            "volatility_reasons": regime.volatility_reasons,
            "day_type_reasons": regime.day_type_reasons,
            "suggested_strategies": regime.suggested_strategies,
            "caution_strategies": regime.caution_strategies,
            "universe_breadth": safe_float(regime.universe_breadth),
            "vix_value": safe_float(regime.vix_value),
            "nifty_trend": regime.nifty_trend,
            "banknifty_trend": regime.banknifty_trend,
            "adx_nifty": safe_float(regime.adx_nifty),
            "error": regime.error,
        }
    )


def serialize_day_recommendation(rec) -> dict:
    """scanner.day_verdict.DayRecommendation -> JSON."""
    return _clean(
        {
            "verdict": rec.verdict,
            "reason": rec.reason,
            "best_ticker": rec.best_ticker,
            "best_stars": rec.best_stars,
            "best_label": rec.best_label,
        }
    )
