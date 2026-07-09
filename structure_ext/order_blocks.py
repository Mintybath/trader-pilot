"""
structure_ext/order_blocks.py

Order blocks, rule-based: the last opposite-direction candle immediately
before an impulsive move. The (institutional-flow) story is that the final
down-candle before a violent rally is where large buy orders were filled;
price returning to that candle's range often finds interest again. Whatever
one thinks of the story, the *definition* here is mechanical:

  bullish OB : a down-close candle followed within OB_IMPULSE_CANDLES
               candles by a net upward move of >= OB_IMPULSE_ATR_MULT ATRs.
  bearish OB : the mirror.

"Mitigated" = price has since traded back into the block's range.
"""

import pandas as pd

from config import OB_IMPULSE_ATR_MULT, OB_IMPULSE_CANDLES
from indicators_ext.atr import atr


def order_blocks(df: pd.DataFrame, atr_series: pd.Series | None = None) -> list[dict]:
    """
    {"type": "bullish"|"bearish", "top": float, "bottom": float (the block
     candle's full range), "pos": row, "time": timestamp,
     "impulse_move": float (the qualifying move in price units),
     "mitigated": bool} -- oldest first.
    """
    atr_series = atr_series if atr_series is not None else atr(df)
    closes = df["Close"].to_numpy()
    opens = df["Open"].to_numpy()
    highs = df["High"].to_numpy()
    lows = df["Low"].to_numpy()
    atr_values = atr_series.to_numpy()

    blocks = []
    n = len(df)
    for i in range(n - 1):
        if pd.isna(atr_values[i]) or atr_values[i] == 0:
            continue
        window_end = min(i + OB_IMPULSE_CANDLES, n - 1)
        threshold = OB_IMPULSE_ATR_MULT * atr_values[i]
        ts = df.index[i]
        time_str = ts.isoformat() if hasattr(ts, "isoformat") else str(ts)

        down_candle = closes[i] < opens[i]
        up_candle = closes[i] > opens[i]
        move_up = closes[i + 1 : window_end + 1].max(initial=closes[i]) - closes[i]
        move_down = closes[i] - closes[i + 1 : window_end + 1].min(initial=closes[i])

        if down_candle and move_up >= threshold:
            top, bottom = float(highs[i]), float(lows[i])
            mitigated = bool((lows[window_end + 1 :] <= top).any())
            blocks.append(
                {"type": "bullish", "top": top, "bottom": bottom, "pos": i, "time": time_str,
                 "impulse_move": float(move_up), "mitigated": mitigated}
            )
        elif up_candle and move_down >= threshold:
            top, bottom = float(highs[i]), float(lows[i])
            mitigated = bool((highs[window_end + 1 :] >= bottom).any())
            blocks.append(
                {"type": "bearish", "top": top, "bottom": bottom, "pos": i, "time": time_str,
                 "impulse_move": float(move_down), "mitigated": mitigated}
            )

    return blocks
