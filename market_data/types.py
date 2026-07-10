"""
market_data/types.py

Provider-agnostic result shapes. Every MarketDataProvider implementation
returns these -- callers (routers, future UI) never see a provider's raw
response format, which is the entire point of the abstraction: swapping
Yahoo for a broker API later changes zero lines outside providers/.

Fields a provider's free/unauthenticated tier genuinely cannot supply are
left `None` rather than guessed -- the same "never fabricate" discipline
signals/explain.py already applies to trading explanations applies here to
data about the instrument itself.
"""

from dataclasses import dataclass
from enum import Enum


class AssetType(str, Enum):
    EQUITY = "equity"
    ETF = "etf"
    INDEX = "index"
    CRYPTOCURRENCY = "crypto"
    FUTURE = "future"
    CURRENCY = "currency"
    MUTUALFUND = "mutualfund"
    UNKNOWN = "unknown"


# Yahoo's `quoteType` field (and most other vendors' equivalents) uses
# different spellings than our enum -- one small, explicit map instead of
# scattering string comparisons through provider code.
_QUOTE_TYPE_MAP = {
    "EQUITY": AssetType.EQUITY,
    "ETF": AssetType.ETF,
    "INDEX": AssetType.INDEX,
    "CRYPTOCURRENCY": AssetType.CRYPTOCURRENCY,
    "FUTURE": AssetType.FUTURE,
    "CURRENCY": AssetType.CURRENCY,
    "MUTUALFUND": AssetType.MUTUALFUND,
}


def asset_type_from_quote_type(quote_type: str | None) -> AssetType:
    """Map a raw provider `quoteType` string to our AssetType, defaulting to
    UNKNOWN rather than raising -- an unrecognized type is a fact worth
    showing the user, not a reason to hide the search result."""
    if quote_type is None:
        return AssetType.UNKNOWN
    return _QUOTE_TYPE_MAP.get(quote_type.upper(), AssetType.UNKNOWN)


@dataclass
class SymbolInfo:
    """One symbol-search or metadata-lookup result."""

    symbol: str
    name: str | None
    exchange: str | None
    asset_type: AssetType
    currency: str | None
    country: str | None
    recent_price: float | None


@dataclass
class Quote:
    """A single point-in-time price reading."""

    symbol: str
    price: float
    change_pct: float | None
    currency: str | None
    as_of: str  # ISO 8601 timestamp
