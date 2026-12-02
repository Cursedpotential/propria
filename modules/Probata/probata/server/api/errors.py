"""One error shape for the platform API's /v1 operations: JSON ``{error, detail}`` with the HTTP status.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C). ``error`` is a short code from the status; ``detail`` is
the message. Routes outside /v1 keep FastAPI's own shape until the Workbench routes are folded in.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

CODES = {400: "bad_request", 401: "unauthenticated", 403: "forbidden", 404: "not_found", 409: "conflict",
         422: "invalid", 502: "upstream_failed", 503: "unavailable", 504: "timeout"}


def code(status: int) -> str:
    """The ``error`` code for an HTTP status."""
    return CODES.get(status, "error")


def register_error_shape(app: FastAPI) -> None:
    """Give every /v1 error the ``{error, detail}`` body."""

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):  # noqa: ANN202
        if not request.url.path.startswith("/v1/"):
            return await http_exception_handler(request, exc)
        return JSONResponse({"error": code(exc.status_code), "detail": exc.detail}, status_code=exc.status_code,
                            headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _invalid(request: Request, exc: RequestValidationError):  # noqa: ANN202
        if not request.url.path.startswith("/v1/"):
            return await request_validation_exception_handler(request, exc)
        return JSONResponse({"error": "invalid", "detail": exc.errors()}, status_code=422)
