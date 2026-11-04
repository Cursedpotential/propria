"""One place that turns an escaped error into the real status and message.

Errors are never hidden (owner, 2026-10-31): a missing setting or failed step answers with its true status and
the text that names what to fix, never a bare 500.

Byline: Claude Code · Opus 5.5 · 2026-10-31
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.repo.mcp_client import McpError
from app.repo.opencode_client import OpenCodeError
from app.repo.spine_client import SpineError
from app.service.chat_gateway import ChatGatewayError
from app.service.copilot import CopilotError
from app.service.litellm_client import LlmError
from app.service.matter_mode import MatterModeError
from app.service.promote import PromoteError
from app.service.proffer_errors import ProfferError
from app.service.run_events import RunEventsError
from app.service.runs import RunsError
from app.service.tools import ToolsError
from app.service.upload import UploadError

logger = logging.getLogger("workbench")

# Every error type that already carries a ``status_code`` and a ``detail`` naming what to fix.
STATUS_ERRORS: tuple[type[Exception], ...] = (
    ProfferError,
    MatterModeError,
    LlmError,
    ChatGatewayError,
    ToolsError,
    McpError,
    SpineError,
    CopilotError,
    OpenCodeError,
    RunsError,
    RunEventsError,
    PromoteError,
    UploadError,
)


async def status_error_handler(_request: Request, error: Exception) -> JSONResponse:
    """Answer a status-carrying error with its own status and ``{"detail": message}``.

    Inputs: any STATUS_ERRORS instance that escaped a route. Output: JSON with the error's real status code and
    text. Side effects: none. Pick over per-route try/except for errors a route did not translate itself.
    """
    status = getattr(error, "status_code", 500)
    detail = getattr(error, "detail", None) or str(error) or type(error).__name__
    return JSONResponse({"detail": detail}, status_code=status if isinstance(status, int) else 500)


async def unexpected_error_handler(request: Request, error: Exception) -> JSONResponse:
    """Answer an unexpected exception with a 500 that carries its type and message, and log the traceback."""
    logger.error("unhandled error on %s %s", request.method, request.url.path, exc_info=error)
    return JSONResponse({"detail": f"{type(error).__name__}: {error}".strip(": ")}, status_code=500)


def install(app: FastAPI) -> None:
    """Register the error handlers on *app*; call once after the app is created."""
    for error_type in STATUS_ERRORS:
        app.add_exception_handler(error_type, status_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
