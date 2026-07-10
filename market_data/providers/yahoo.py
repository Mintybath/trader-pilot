"""
market_data/providers/yahoo.py

The default (and only shipped) MarketDataProvider -- free, keyless Yahoo
Finance data via yfinance, satisfying this project's "must remain
completely free" rule.

get_history() delegates to data.fetch.fetch_ohlcv() rather than
reimplementing the yfinance call: that function is the original, tested,
carefully-guarded (period-vs-interval limit check, honest-failure-on-empty)
binding pipeline.py already relies on. Duplicating its logic here would
create two sources of truth for "how do we call yfinance" -- this class is
a thin adapter, not a second implementation.

get_quote/get_metadata/search_symbol are genuinely new capability this
project didn't have before, built on yfinance's `Ticker.fast_info` (cheap
last-price reads) and `Search` (Yahoo's free, keyless fuzzy search endpoint
-- covers equities, ETFs, indices, crypto, futures, currencies by their
`quoteType`).
"""

from datetime import datetime, timezone

import pandas as pd
import yfinance as yf

from data.fetch import FetchError, fetch_ohlcv
from market_data.provider import MarketDataProvider
from market_data.types import Quote, SymbolInfo, asset_type_from_quote_type


class YahooProvider(MarketDataProvider):
    name = "yahoo"
    supports_watchlist_sync = False  # no account/login on the free tier

    def get_history(self, symbol: str, interval: str, period: str) -> pd.DataFrame:
        return fetch_ohlcv(symbol, interval=interval, period=period)

    def get_quote(self, symbol: str) -> Quote:
        try:
            fast_info = yf.Ticker(symbol).fast_info
            price = float(fast_info["lastPrice"])
        except Exception as e:
            raise FetchError(f"could not fetch a quote for '{symbol}': {e}") from e

        prev_close = fast_info.get("previousClose")
        change_pct = (price - prev_close) / prev_close if prev_close else None

        market_cap = fast_info.get("marketCap")
        return Quote(
            symbol=symbol,
            price=price,
            change_pct=change_pct,
            currency=fast_info.get("currency"),
            as_of=datetime.now(timezone.utc).isoformat(),
            market_cap=float(market_cap) if market_cap else None,
            asset_type=asset_type_from_quote_type(fast_info.get("quoteType")),
        )

    def get_metadata(self, symbol: str) -> SymbolInfo:
        # Reuse search rather than yf.Ticker(...).info: .info is Yahoo's
        # heaviest, slowest endpoint and scrapes a page meant for full
        # profile display; search's quote payload already carries
        # name/exchange/asset-type, which is all this project shows.
        matches = self.search_symbol(symbol, limit=5)
        exact = next((m for m in matches if m.symbol.upper() == symbol.upper()), None)
        if exact is not None:
            return exact
        if matches:
            return matches[0]
        raise FetchError(f"no metadata found for '{symbol}'")

    def search_symbol(self, query: str, limit: int = 10) -> list[SymbolInfo]:
        try:
            results = yf.Search(query, max_results=limit, enable_fuzzy_query=True).quotes
        except Exception as e:
            raise FetchError(f"symbol search failed for '{query}': {e}") from e

        out = []
        for r in results:
            out.append(
                SymbolInfo(
                    symbol=r.get("symbol", ""),
                    name=r.get("longname") or r.get("shortname"),
                    exchange=r.get("exchDisp") or r.get("exchange"),
                    asset_type=asset_type_from_quote_type(r.get("quoteType")),
                    # Yahoo's search payload does not include currency,
                    # country, or a live price -- left honestly absent
                    # rather than guessed. A follow-up get_quote() call
                    # fills in price once a specific symbol is selected.
                    currency=None,
                    country=None,
                    recent_price=None,
                )
            )
        return out
