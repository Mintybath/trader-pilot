"""
indicators_ext/volume_profile.py

Volume profile -- how much volume traded at each *price* (not each time).
Approximated from OHLCV candles by assigning each candle's volume to the
price bin containing its typical price ((H+L+C)/3) -- the standard
candle-data approximation, honest about being one (true profiles need tick
data this project deliberately doesn't use).

Outputs the classic landmarks:
  poc              : point of control -- the price with the most volume
  value_area_low/high : the tightest price band holding ~70% of volume
"""

import pandas as pd

from config import VOLUME_PROFILE_BINS

VALUE_AREA_PCT = 0.70


def volume_profile(df: pd.DataFrame, bins: int = VOLUME_PROFILE_BINS) -> dict | None:
    """
    {"bins": [{"price_low", "price_high", "volume"}...], "poc",
    "value_area_low", "value_area_high"} over all candles in `df`, or None
    when there is no traded volume (e.g. an index).
    """
    if df.empty or df["Volume"].sum() == 0:
        return None

    typical = (df["High"] + df["Low"] + df["Close"]) / 3
    lo, hi = float(df["Low"].min()), float(df["High"].max())
    if lo == hi:
        return None

    step = (hi - lo) / bins
    bin_index = ((typical - lo) / step).astype(int).clip(0, bins - 1)
    by_bin = df["Volume"].groupby(bin_index).sum()

    volumes = [float(by_bin.get(i, 0.0)) for i in range(bins)]
    total = sum(volumes)
    poc_bin = max(range(bins), key=lambda i: volumes[i])

    # Value area: grow outward from the POC, always absorbing the larger
    # neighbor, until ~70% of total volume is inside -- the textbook method.
    lo_bin = hi_bin = poc_bin
    covered = volumes[poc_bin]
    while covered < VALUE_AREA_PCT * total and (lo_bin > 0 or hi_bin < bins - 1):
        below = volumes[lo_bin - 1] if lo_bin > 0 else -1.0
        above = volumes[hi_bin + 1] if hi_bin < bins - 1 else -1.0
        if above >= below:
            hi_bin += 1
            covered += volumes[hi_bin]
        else:
            lo_bin -= 1
            covered += volumes[lo_bin]

    return {
        "bins": [
            {"price_low": lo + i * step, "price_high": lo + (i + 1) * step, "volume": volumes[i]}
            for i in range(bins)
        ],
        "poc": lo + (poc_bin + 0.5) * step,
        "value_area_low": lo + lo_bin * step,
        "value_area_high": lo + (hi_bin + 1) * step,
    }
