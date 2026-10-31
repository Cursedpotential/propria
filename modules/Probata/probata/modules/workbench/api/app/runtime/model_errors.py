"""HTTP answers for failed model calls, shared by the classification, sentiment and comparison routes.

Byline: Claude Code · Opus 5.5 · 2026-09-25 (unusable reply → 502 naming the model; provider rate limit → 429)
Byline: Claude Code · Opus 5.5 · 2026-10-31 (LiteLLM errors keep their own status and text)
"""

from __future__ import annotations

from fastapi import HTTPException

from app.service.litellm_client import LlmError
from app.service.model_replies import ModelReplyError

MODEL_CALL_ERRORS = (ModelReplyError, LlmError)


def model_call_http_error(error: Exception) -> HTTPException:
    """Translate a MODEL_CALL_ERRORS failure into the HTTP answer the client should see."""
    if isinstance(error, LlmError):
        return HTTPException(status_code=error.status_code, detail=error.detail)
    return HTTPException(status_code=502, detail=str(error))
