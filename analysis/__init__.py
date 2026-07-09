# analysis/ -- the TraderPilot AI reasoning layer. engine.py orchestrates:
# it calls pipeline.get_ticker_snapshot() UNCHANGED for the core (fetch,
# base indicators, BUY/SELL/WAIT rules, journal writes), then enriches with
# indicators_ext/structure_ext/patterns, scores the evidence (confluence),
# and renders a deterministic narrative. Nothing here is an "AI" in the
# generative sense: every sentence is bound to a computed number, and the
# same inputs always produce the same text.
