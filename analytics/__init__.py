# analytics/ -- performance analytics computed from the paper-trade journal
# (journal/store.py rows + pipeline.compute_r_multiple) and the user's trade
# notes. Everything is measured in R (multiples of initial risk) because
# that's what the journal actually records -- this tool has no share counts
# or rupee P&L, and the analytics never pretend otherwise.
