"""
structure_ext/fvg.py

Fair Value Gaps (FVG) -- the classic three-candle imbalance:

  bullish FVG : candle 1's High < candle 3's Low. The middle candle moved
                so fast that a price band was skipped entirely; that band
                [candle1.High, candle3.Low] is the gap.
  bearish FVG : mirror -- candle 1's Low > candle 3's High.

Price frequently returns to "rebalance" these bands, which is why traders
mark them. A gap is "filled" once any later candle trades fully back
through it. Purely mechanical -- no interpretation baked in.
"""

import pandas as pd


def fair_value_gaps(df: pd.DataFrame) -> list[dict]:
    """
    All FVGs in `df`, oldest first:
      {"type": "bullish"|"bearish", "top": float, "bottom": float,
       "pos": middle-candle row, "time": middle-candle timestamp,
       "filled": bool}
    """
    highs = df["High"].to_numpy()
    lows = df["Low"].to_numpy()
    gaps = []

    for i in range(2, len(df)):
        ts = df.index[i - 1]
        time_str = ts.isoformat() if hasattr(ts, "isoformat") else str(ts)

        if highs[i - 2] < lows[i]:  # bullish imbalance
            top, bottom = float(lows[i]), float(highs[i - 2])
            filled = bool((lows[i + 1 :] <= bottom).any())
            gaps.append({"type": "bullish", "top": top, "bottom": bottom, "pos": i - 1, "time": time_str, "filled": filled})
        elif lows[i - 2] > highs[i]:  # bearish imbalance
            top, bottom = float(lows[i - 2]), float(highs[i])
            filled = bool((highs[i + 1 :] >= top).any())
            gaps.append({"type": "bearish", "top": top, "bottom": bottom, "pos": i - 1, "time": time_str, "filled": filled})

    return gaps
