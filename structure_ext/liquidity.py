"""
structure_ext/liquidity.py

Liquidity zones -- clusters of (near-)equal swing highs or equal swing
lows. The reasoning: stops accumulate just beyond obvious equal levels
(everyone who bought the double-bottom has a stop under it), so these
levels often get swept before a real move. Reported purely as "here is a
cluster of N equal swings at price X" -- the trader draws the conclusion.
"""

import pandas as pd

from config import STRUCT_EQ_TOLERANCE_PCT
from structure_ext.swing_points import swing_points


def liquidity_zones(
    df: pd.DataFrame,
    points: list[dict] | None = None,
    tolerance_pct: float = STRUCT_EQ_TOLERANCE_PCT,
) -> list[dict]:
    """
    {"side": "above"|"below" (relative to equal highs vs equal lows),
     "price": cluster mean, "touches": count, "times": [swing timestamps],
     "swept": True once price has traded through the level after forming}

    Greedy clustering over same-kind swings ordered by price: a swing joins
    the current cluster while it's within tolerance of the cluster mean.
    Only clusters of 2+ swings qualify -- one level is just a level.
    """
    points = points if points is not None else swing_points(df)
    zones = []

    for kind, side, extreme in (("high", "above", "High"), ("low", "below", "Low")):
        swings = sorted((p for p in points if p["kind"] == kind), key=lambda p: p["price"])
        cluster: list[dict] = []

        def flush(cluster: list[dict]) -> None:
            if len(cluster) < 2:
                return
            price = sum(p["price"] for p in cluster) / len(cluster)
            last_pos = max(p["pos"] for p in cluster)
            after = df.iloc[last_pos + 1 :]
            swept = bool((after[extreme] > price).any()) if kind == "high" else bool((after[extreme] < price).any())
            zones.append(
                {
                    "side": side,
                    "price": price,
                    "touches": len(cluster),
                    "times": [p["time"] for p in sorted(cluster, key=lambda p: p["pos"])],
                    "swept": swept,
                }
            )

        for p in swings:
            if cluster and abs(p["price"] - cluster[-1]["price"]) / cluster[-1]["price"] <= tolerance_pct:
                cluster.append(p)
            else:
                flush(cluster)
                cluster = [p]
        flush(cluster)

    return sorted(zones, key=lambda z: z["price"])
