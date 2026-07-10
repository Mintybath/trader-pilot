# market_data/ -- the pluggable market-data layer for TraderPilot AI.
#
# The trading engine (indicators/, structure/, signals/, journal/, risk/,
# analytics/, analysis/) never imports this package and never will -- it
# consumes plain pandas DataFrames handed to it by pipeline.py, exactly as
# before this package existed. market_data/ exists for everything ABOVE
# that boundary: symbol search, quotes, metadata, and any future capability
# that needs to know it's talking to "a market data provider" rather than
# hardcoding yfinance calls inline.
#
# data/fetch.py (the original, tested, network-touching Yahoo binding) is
# intentionally left untouched -- see providers/yahoo.py's module docstring
# for why it's reused rather than duplicated.
