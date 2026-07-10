"""
tests/test_market_data.py

market_data/session.py's candle-boundary math and market_data/cache.py's
CandleCache are pure/deterministic (no network) and fully unit-testable
with hand-computed expectations, in the same injectable-clock style
tests/test_dashboard_cache.py already established for TTLCache.

YahooProvider's network-touching methods (get_history, get_quote,
get_metadata, search_symbol) are verified live rather than mocked here,
consistent with this project's stated no-mocked-data philosophy (see
tests/test_fetch.py's docstring) -- what IS tested here is the provider's
pure mapping logic (asset_type_from_quote_type) and the registry's
swap/singleton behavior.
"""

from datetime import datetime

import pytest

from market_data import registry
from market_data.cache import CandleCache
from market_data.provider import MarketDataProvider
from market_data.session import IST, is_market_open, is_trading_day, next_candle_close
from market_data.types import AssetType, Quote, SymbolInfo, asset_type_from_quote_type


def ist(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=IST)


# --- session.py: is_market_open / is_trading_day ----------------------------


def test_market_open_boundaries_are_inclusive():
    assert is_market_open(ist("2026-07-10 09:15:00")) is True  # Friday, exactly open
    assert is_market_open(ist("2026-07-10 09:14:59")) is False
    assert is_market_open(ist("2026-07-10 15:30:00")) is True  # exactly close
    assert is_market_open(ist("2026-07-10 15:30:01")) is False


def test_market_closed_on_weekend():
    assert is_market_open(ist("2026-07-11 10:00:00")) is False  # Saturday
    assert is_trading_day(ist("2026-07-12 10:00:00")) is False  # Sunday


def test_naive_datetime_assumed_ist():
    # A naive datetime (no tzinfo) is treated as already-IST, matching
    # data/fetch.py's own tz-aware-IST convention.
    naive = datetime(2026, 7, 10, 9, 15, 0)
    assert is_market_open(naive) is True


# --- session.py: next_candle_close -------------------------------------------


def test_next_close_15m_mid_session():
    assert next_candle_close("15m", ist("2026-07-10 09:20:00")) == ist("2026-07-10 09:30:00")
    # exactly AT a close boundary -> the NEXT one, not the same instant
    assert next_candle_close("15m", ist("2026-07-10 09:30:00")) == ist("2026-07-10 09:45:00")


def test_next_close_15m_last_candle_of_day():
    assert next_candle_close("15m", ist("2026-07-10 15:16:00")) == ist("2026-07-10 15:30:00")


def test_next_close_60m_has_a_shortened_final_candle():
    # 375-minute session isn't evenly divisible by 60: the 6th hourly
    # candle closes at 15:15, and a shortened final candle closes exactly
    # at 15:30, matching what real exchange/data-provider candles do.
    assert next_candle_close("60m", ist("2026-07-10 15:00:00")) == ist("2026-07-10 15:15:00")
    assert next_candle_close("60m", ist("2026-07-10 15:20:00")) == ist("2026-07-10 15:30:00")


def test_next_close_outside_market_hours_is_next_sessions_first_candle():
    assert next_candle_close("15m", ist("2026-07-10 15:31:00")) == ist("2026-07-13 09:30:00")  # Fri close -> Mon
    assert next_candle_close("15m", ist("2026-07-10 06:00:00")) == ist("2026-07-10 09:30:00")  # before today's open
    assert next_candle_close("15m", ist("2026-07-11 12:00:00")) == ist("2026-07-13 09:30:00")  # Saturday


def test_next_close_1d():
    assert next_candle_close("1d", ist("2026-07-10 10:00:00")) == ist("2026-07-10 15:30:00")
    assert next_candle_close("1d", ist("2026-07-10 16:00:00")) == ist("2026-07-13 15:30:00")


def test_next_close_rejects_unsupported_interval():
    with pytest.raises(ValueError):
        next_candle_close("3m", ist("2026-07-10 10:00:00"))


# --- cache.py: CandleCache ----------------------------------------------------


def test_candle_cache_reuses_data_within_the_same_candle_window():
    clock = [ist("2026-07-10 09:20:00")]
    calls = []

    cache = CandleCache(refresh_buffer_seconds=10, now_fn=lambda: clock[0])
    compute = lambda: calls.append(1) or len(calls)  # noqa: E731

    first = cache.get_or_refresh("A.NS", "15m", compute)
    clock[0] = ist("2026-07-10 09:25:00")  # still before the 09:30 close
    second = cache.get_or_refresh("A.NS", "15m", compute)

    assert first == second == 1
    assert len(calls) == 1  # compute() only ran once


def test_candle_cache_respects_the_publish_lag_buffer():
    clock = [ist("2026-07-10 09:20:00")]
    calls = []
    cache = CandleCache(refresh_buffer_seconds=10, now_fn=lambda: clock[0])
    compute = lambda: calls.append(1) or len(calls)  # noqa: E731

    cache.get_or_refresh("A.NS", "15m", compute)
    clock[0] = ist("2026-07-10 09:30:05")  # 5s past close -- inside the 10s buffer
    cache.get_or_refresh("A.NS", "15m", compute)
    assert len(calls) == 1  # still cached

    clock[0] = ist("2026-07-10 09:30:11")  # 11s past close -- buffer cleared
    cache.get_or_refresh("A.NS", "15m", compute)
    assert len(calls) == 2  # now recomputes


def test_candle_cache_different_symbol_interval_keys_are_independent():
    clock = [ist("2026-07-10 09:20:00")]
    calls_a, calls_b = [], []
    cache = CandleCache(now_fn=lambda: clock[0])

    cache.get_or_refresh("A.NS", "15m", lambda: calls_a.append(1))
    cache.get_or_refresh("A.NS", "60m", lambda: calls_b.append(1))
    cache.get_or_refresh("A.NS", "15m", lambda: calls_a.append(1))  # same key again

    assert len(calls_a) == 1
    assert len(calls_b) == 1


def test_candle_cache_stays_cached_all_weekend_once_the_final_candle_is_fetched():
    clock = [ist("2026-07-10 15:20:00")]  # Friday, 15:15-15:30 candle still forming
    calls = []
    cache = CandleCache(now_fn=lambda: clock[0])
    compute = lambda: calls.append(1)  # noqa: E731

    cache.get_or_refresh("A.NS", "15m", compute)  # call 1: everything through ~15:15
    assert len(calls) == 1

    clock[0] = ist("2026-07-10 15:31:00")  # after the session's final candle closed
    cache.get_or_refresh("A.NS", "15m", compute)  # call 2: legitimately picks up 15:15-15:30
    assert len(calls) == 2

    clock[0] = ist("2026-07-12 12:00:00")  # Sunday
    cache.get_or_refresh("A.NS", "15m", compute)
    assert len(calls) == 2  # no candle was due all weekend after Friday's close


# --- types.py: asset type mapping --------------------------------------------


def test_asset_type_mapping_covers_all_known_quote_types():
    assert asset_type_from_quote_type("EQUITY") == AssetType.EQUITY
    assert asset_type_from_quote_type("etf") == AssetType.ETF  # case-insensitive
    assert asset_type_from_quote_type("INDEX") == AssetType.INDEX
    assert asset_type_from_quote_type("CRYPTOCURRENCY") == AssetType.CRYPTOCURRENCY
    assert asset_type_from_quote_type("FUTURE") == AssetType.FUTURE


def test_asset_type_defaults_to_unknown_rather_than_raising():
    assert asset_type_from_quote_type("SOMETHING_NEW") == AssetType.UNKNOWN
    assert asset_type_from_quote_type(None) == AssetType.UNKNOWN


# --- provider.py / registry.py -----------------------------------------------


def test_get_provider_returns_yahoo_by_default():
    registry.reset_provider()
    provider = registry.get_provider()
    assert provider.name == "yahoo"
    assert isinstance(provider, MarketDataProvider)
    assert provider.supports_watchlist_sync is False
    assert provider.get_watchlist() == []  # no account/login on the free tier


def test_get_provider_is_a_singleton():
    registry.reset_provider()
    assert registry.get_provider() is registry.get_provider()


def test_get_provider_rejects_unknown_name(monkeypatch):
    import config

    registry.reset_provider()
    monkeypatch.setattr(config, "MARKET_DATA_PROVIDER", "not_a_real_provider")
    with pytest.raises(ValueError, match="unknown market data provider"):
        registry.get_provider()
    registry.reset_provider()  # don't leak the broken state into other tests


def test_symbol_info_and_quote_are_plain_dataclasses():
    # Sanity check on the shared result shapes every provider must return.
    info = SymbolInfo(symbol="TCS.NS", name="Tata Consultancy", exchange="NSE",
                       asset_type=AssetType.EQUITY, currency=None, country=None, recent_price=None)
    assert info.symbol == "TCS.NS"
    quote = Quote(symbol="TCS.NS", price=100.0, change_pct=0.01, currency="INR", as_of="2026-01-01T00:00:00Z")
    assert quote.price == 100.0
