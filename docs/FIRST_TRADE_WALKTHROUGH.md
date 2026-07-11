# First Trade Walkthrough

This document walks through one complete, hypothetical trade from start to finish, using TraderPilot AI exactly as designed. It's meant to be read alongside the actual application — open each page as you read.

**Note on numbers:** the specific prices and scores below are a representative, illustrative example. Your own results will use real, live data and will differ.

## Step 1 — Scanner: finding a candidate

You open TraderPilot AI. It lands on the **Market Scanner** (`/`) — the application's home page. Under "Top Intraday Opportunities," a card catches your eye:

> **HCLTECH.NS** — Score 79 · *Strong Setup* · **BUY**
> Entry ₹1168.06 · Stop ₹1168.28 · Target ₹1179.59 · RR ≈ 1.5
> Tags: `High Volume` `Large Cap` `Low Risk`
> *"EMA20 (1156.79) crossed above EMA50 (1155.20) this candle."*

This card is a read-only scan result — it has not touched your Journal in any way. It's simply ranking evidence across the ~164-symbol Scanner Universe.

## Step 2 — Scanner Detail: reading the full picture

You click the card, landing on `/scanner/HCLTECH.NS?mode=intraday`. This page shows:

- A candlestick chart with VWAP, moving averages, and support/resistance overlays, plus the entry/stop/target lines drawn directly on it.
- A confidence gauge reading **79%**, labeled "high."
- A reasoning panel listing **reasons** (e.g., "RSI at 62.8 shows buyers firmly in charge of recent candles," "Volume ratio is 1.4x the recent average — real participation") and **counter-arguments** (e.g., "CCI at 96.37" — noted, but not disqualifying on its own).
- An **invalidation list** (e.g., "A close below the slow EMA (1155.20) removes the trend argument").
- An "Explain Like I'm New" card and an 8-step trade-plan checklist, written in plain language.

You read the reasoning panel fully — not just the headline score — to understand *why* the evidence leans bullish, and what would prove it wrong.

## Step 3 — Trade Analysis: the real, journal-writing check

The Scanner's view is read-only and separate from your personal watchlist. Since `HCLTECH.NS` is also on your own Default watchlist, you already know from the Dashboard that the exact same BUY condition genuinely fired on the live rule engine — meaning this signal has *already* been logged automatically to your Journal, with entry, stop, target, and the full explanation text saved at that moment. (If it weren't on your watchlist, visiting `/analysis/HCLTECH.NS` — Trade Analysis — is what would trigger that same real, journal-writing evaluation.)

## Step 4 — Entry

The trade plan states the entry (near ₹1168.06, the price at analysis time) and the beginner checklist spells out the discipline explicitly: *"Wait until price reaches the entry zone. Confirm that volume remains above its recent average. Enter only after that confirmation."* You do not chase a price that has already run away from this zone.

## Step 5 — Stop-loss

₹1168.28 — the tightest of the four computed stop candidates (ATR / swing / support-resistance / EMA) that still clears the ATR-based "noise floor" (at least half an ATR away from entry, so ordinary candle noise won't trigger it prematurely). The app names the exact basis for this stop, not just the number.

## Step 6 — Target

T1 at ₹1179.59, drawn from the nearest real, confirmed resistance level above current price — not an arbitrary percentage. Risk-reward for this target is shown alongside it (≈1.5).

## Step 7 — Trade management

The management-plan panel states the exact breakeven trigger price (once price has moved 1R in favor) and the exact scale-out trigger price (50% of the way to T1). From here, `journal/trade_manager.py` automatically evaluates this on every new candle without you doing anything — moving the live stop to entry once the breakeven trigger is touched, and marking 50% of the position closed once the scale-out trigger is touched.

## Step 8 — Exit

The trade eventually closes when a later candle's range touches either the (possibly moved) stop or the original target. The Journal's `signals` row updates its status to `HIT_TARGET` or `HIT_STOP`, with the outcome price and timestamp recorded.

## Step 9 — Journal: reviewing what happened

You open the **Journal** page, find the now-closed `HCLTECH.NS` trade, and open its detail view. The event timeline shows entry → any breakeven move → any scale-out → the final close, each with its own plain-English explanation. You write a note: *"Followed the plan exactly, no hesitation."* You tag no mistakes (none occurred), set emotion to `calm`, mark "followed plan: yes," and rate it 5/5.

## Step 10 — Analytics: the weekly review

At the end of the week, you open **Analytics**. The equity curve reflects this trade's contribution to the week's cumulative R. The daily calendar heatmap shows the day it closed. The "by mistake tag" breakdown table shows a growing "(no mistakes tagged)" bucket alongside whatever tagged mistakes occurred on other trades that week — letting you compare, in real numbers, how disciplined trades performed against undisciplined ones.

---

## Summary of the path

```
Market Scanner  →  Scanner Detail (read-only preview)
      │
      ▼
Trade Analysis (the real, journal-writing evaluation)
      │
      ▼
Entry price set  →  Stop-loss computed  →  Target computed
      │
      ▼
Automated trade management (breakeven, scale-out)
      │
      ▼
Exit (stop or target hit)
      │
      ▼
Journal (notes, mistake tags, emotion, rating)
      │
      ▼
Analytics (equity curve, calendar, breakdown tables)
```

For the full conceptual explanation of every term used above, see [GLOSSARY.md](GLOSSARY.md). For the complete page-by-page reference, see [USER_GUIDE.md § Complete Platform Tour](USER_GUIDE.md#complete-platform-tour).
