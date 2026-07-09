"""
server/errors.py

One typed error envelope for the whole API -- no route ever leaks a raw
traceback or an HTML error page:

    {"error": {"code": "FETCH_FAILED", "message": "...", "retryable": true}}

data/fetch.py's honest-failure philosophy carries through: a fetch failure
is surfaced as exactly that, never papered over with stale or fake data.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from data.fetch import FetchError

log = logging.getLogger("traderpilot")


def envelope(code: str, message: str, status: int, retryable: bool = False) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "retryable": retryable}},
    )


class NotFoundError(Exception):
    """Raised by routes/services when a requested resource doesn't exist."""


def register(app: FastAPI) -> None:
    @app.exception_handler(FetchError)
    async def fetch_error(request: Request, exc: FetchError):
        # Upstream (yfinance) trouble, not a client mistake: 502, retryable.
        return envelope("FETCH_FAILED", str(exc), status=502, retryable=True)

    @app.exception_handler(ValueError)
    async def value_error(request: Request, exc: ValueError):
        # Store-level validation (unknown setting key, bad ticker format,
        # bad mistake tag...) -- the client's input was wrong: 422.
        return envelope("VALIDATION", str(exc), status=422)

    @app.exception_handler(NotFoundError)
    async def not_found(request: Request, exc: NotFoundError):
        return envelope("NOT_FOUND", str(exc), status=404)

    @app.exception_handler(RequestValidationError)
    async def request_validation(request: Request, exc: RequestValidationError):
        return envelope("VALIDATION", str(exc.errors()[:3]), status=422)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        # Full traceback to the local log only; a generic message to the
        # client -- internals are never serialized out, even on localhost.
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return envelope("INTERNAL", "unexpected server error -- see the server log", status=500)
