# Byline: Claude Code · Sonnet · 2026-11-29 (TASK-261)
"""Run Platform API operations in this process (the Workbench is mounted in the Platform API), with the HTTP error mapping callers already rely on.

Never imports app.service/app.runtime — repo is the lowest SDK-touching layer
(see tests/test_structure.py).
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError


class SpineError(Exception):
    """Raised when a spine call fails — connection error or non-2xx status."""

    def __init__(self, detail: str, status_code: int = 502):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def _http_error(exc: HTTPException) -> SpineError:
    """Map a Platform handler's HTTPException to the SpineError the HTTP path produced."""
    detail = exc.detail if isinstance(exc.detail, str) else json.dumps(exc.detail)
    return SpineError(detail, exc.status_code)


def _validation_error(exc: ValidationError) -> SpineError:
    """Map a request-body validation failure to FastAPI's 422 detail."""
    return SpineError(json.dumps(exc.errors(include_url=False), default=str), 422)


def call(operation: Callable[[], Any]) -> Any:
    """Run one Platform operation in process and return its JSON-shaped result."""
    try:
        result = operation()
    except HTTPException as exc:
        raise _http_error(exc) from None
    except ValidationError as exc:
        raise _validation_error(exc) from None
    return jsonable_encoder(result)


async def acall(operation: Callable[[], Awaitable[Any]]) -> Any:
    """Await one Platform operation in process and return its JSON-shaped result."""
    try:
        result = await operation()
    except HTTPException as exc:
        raise _http_error(exc) from None
    except ValidationError as exc:
        raise _validation_error(exc) from None
    return jsonable_encoder(result)
