# server/ -- FastAPI presentation layer for TraderPilot AI. Routes are thin
# JSON adapters over pipeline.py, analysis/, analytics/, and journal/ --
# exactly the role dashboard/app.py (Flask) used to play, with the same
# "no business logic in routes" rule.
