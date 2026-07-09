# structure_ext/ -- extended market-structure analysis for TraderPilot AI.
# Every module here starts from the SAME swing primitive the original
# structure/swings.py defines (find_swing_highs / find_swing_lows) -- there
# is exactly one definition of "a swing" in this project. All outputs are
# plain dicts/lists so the API can serialize them without translation, and
# every reported feature carries the concrete prices/timestamps that formed
# it -- nothing is asserted without its coordinates.
