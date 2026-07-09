# userdata/ -- the dashboard's user-owned data: watchlist, settings, trade
# notes, and the analysis audit trail. Additive tables in the SAME local
# SQLite file the journal uses (storage/journal.db); the journal's own
# tables and journal/store.py are untouched. Machine-written trade records
# stay machine-written -- nothing here can create or alter a signal row.
