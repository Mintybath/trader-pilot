"""
tests/test_fetch.py

data/fetch.py talks to the network, so (consistent with this project's
no-mocked-data philosophy) fetch_ohlcv() itself is verified live rather
than unit tested. The one piece of fetch.py that IS pure, deterministic
logic with no network involved is the period-vs-interval history limit
check, which is tested directly here.
"""

import pytest

from data.fetch import FetchError, _check_period_within_interval_limit, _period_to_days


def test_period_to_days_parses_common_formats():
    assert _period_to_days("60d") == 60
    assert _period_to_days("7d") == 7
    assert _period_to_days("2mo") == 60
    assert _period_to_days("1y") == 365


def test_period_to_days_returns_none_for_unrecognized_format():
    assert _period_to_days("max") is None
    assert _period_to_days("garbage") is None


def test_check_period_allows_period_at_exactly_the_documented_limit():
    # 60d is exactly Yahoo's documented cap for 15m data -- should not raise.
    _check_period_within_interval_limit("15m", "60d")


def test_check_period_rejects_period_beyond_the_60_day_limit():
    with pytest.raises(FetchError, match="60-day"):
        _check_period_within_interval_limit("15m", "90d")


def test_check_period_rejects_1m_beyond_its_tighter_7_day_limit():
    # 1-minute candles have an even tighter Yahoo limit (7 days) than the
    # other intraday intervals (60 days) -- confirm it's enforced separately.
    with pytest.raises(FetchError, match="7-day"):
        _check_period_within_interval_limit("1m", "14d")


def test_check_period_allows_daily_interval_with_long_period():
    # "1d" isn't in the intraday limits table at all -- no documented cap,
    # so even a multi-year period should pass through untouched.
    _check_period_within_interval_limit("1d", "5y")


def test_check_period_skips_check_for_unrecognized_period_format():
    # "max" doesn't parse to a day count -- we don't guess at validating
    # it, we let yfinance itself be the source of truth for formats this
    # tool doesn't explicitly understand.
    _check_period_within_interval_limit("15m", "max")
