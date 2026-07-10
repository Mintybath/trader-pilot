# scanner/ -- the Market Scanner: continuously evaluates a broad universe of
# liquid Indian stocks/ETFs, ranks setups by evidence quality, and surfaces
# them as intraday/swing/long-term opportunities. Every number shown is
# computed by the SAME analysis machinery TradeAnalysis uses per ticker
# (analysis/, indicators_ext/, structure_ext/, patterns/, risk/) -- this
# package only orchestrates running it across many tickers, scores/tags the
# results, and composes plain-English explanations. Nothing here invents an
# indicator, a rule, or a claim that isn't traceable to a computed value.
#
# Critical invariant: the scanner NEVER writes to the paper-trading journal.
# It uses scanner/snapshot.py's read-only TickerSnapshot constructor (no db
# connection, cannot call log_signal/evaluate_open_trades) instead of
# pipeline.get_ticker_snapshot(), so scanning 150+ candidates never pollutes
# the journal with phantom "trades" for tickers the user never actually
# added to a real watchlist. The existing watchlist/CLI flow is the only
# path that ever journals a signal -- unchanged by this package.
