"""
market_data/provider.py

MarketDataProvider -- the abstraction the rest of the application (symbol
search, quotes, the candle cache) programs against instead of any specific
vendor. There is exactly one concrete implementation today
(providers/yahoo.py), but nothing outside providers/ knows that: swapping
in a broker API later means writing one new class here and flipping
config.MARKET_DATA_PROVIDER, not touching a single call site.

Deliberately NOT used by pipeline.py/cli.py -- see market_data/__init__.py
and providers/yahoo.py for why the CLI's signal-generation path keeps its
direct, always-free wire to data.fetch.fetch_ohlcv.
"""

from abc import ABC, abstractmethod

import pandas as pd

from market_data.types import Quote, SymbolInfo


class MarketDataProvider(ABC):
    """
    name: a short machine-readable identifier (e.g. "yahoo"), used as the
    registry key and shown in the UI so a user always knows which source is
    live.

    supports_watchlist_sync: whether this provider has its OWN server-side
    watchlist concept (e.g. a broker account's saved list). False for
    unauthenticated market-data-only providers like Yahoo's free tier. This
    is unrelated to TraderPilot's local, DB-backed multi-watchlist system
    (userdata/store.py), which works identically regardless of which
    provider is active -- get_watchlist() is provider-native sync, nothing
    else.
    """

    name: str
    supports_watchlist_sync: bool = False

    @abstractmethod
    def get_history(self, symbol: str, interval: str, period: str) -> pd.DataFrame:
        """OHLCV candles for `symbol`. Must return the same contract
        data/fetch.fetch_ohlcv already established: a DataFrame indexed by
        tz-aware timestamp with columns Open, High, Low, Close, Volume,
        session_date. Raises FetchError-compatible exceptions on failure --
        never returns an empty/partial frame silently."""

    @abstractmethod
    def get_quote(self, symbol: str) -> Quote:
        """A single current price reading for `symbol`."""

    @abstractmethod
    def get_metadata(self, symbol: str) -> SymbolInfo:
        """Descriptive info for one already-known symbol (name, exchange,
        asset type, currency, country where available)."""

    @abstractmethod
    def search_symbol(self, query: str, limit: int = 10) -> list[SymbolInfo]:
        """Fuzzy symbol/company-name search across whatever asset classes
        this provider covers."""

    def get_watchlist(self) -> list[str]:
        """This provider's own server-side watchlist, if it has one. Base
        implementation returns an empty list -- override only if
        supports_watchlist_sync is also set True."""
        return []
