"""
market_data/registry.py

The single swap point: get_provider() returns whichever MarketDataProvider
config.MARKET_DATA_PROVIDER names, constructed once and reused (providers
may hold their own HTTP session / cache state worth keeping warm).

Everything that wants market data through the abstraction calls
get_provider() rather than importing a provider class directly -- that's
what makes "replace Yahoo with a broker API" a one-line config change
instead of a search-and-replace across the codebase.
"""

import config
from market_data.provider import MarketDataProvider
from market_data.providers.yahoo import YahooProvider

_PROVIDERS: dict[str, type[MarketDataProvider]] = {
    "yahoo": YahooProvider,
}

_instance: MarketDataProvider | None = None


def get_provider() -> MarketDataProvider:
    global _instance
    if _instance is None:
        name = config.MARKET_DATA_PROVIDER
        if name not in _PROVIDERS:
            raise ValueError(
                f"unknown market data provider {name!r} in config.MARKET_DATA_PROVIDER -- "
                f"available: {sorted(_PROVIDERS)}"
            )
        _instance = _PROVIDERS[name]()
    return _instance


def reset_provider() -> None:
    """Drop the cached instance so the next get_provider() call re-reads
    config.MARKET_DATA_PROVIDER. Used by tests; not called in production."""
    global _instance
    _instance = None
