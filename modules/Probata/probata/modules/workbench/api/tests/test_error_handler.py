"""Escaped errors answer with their real status and message, never a bare 500.

Byline: Claude Code · Opus 5.5 · 2026-10-31
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.runtime import errors
from app.service.litellm_client import LlmError
from app.service.matter_mode import MatterModeError
from app.service.proffer_errors import ProfferError


def _client(raiser) -> TestClient:
    app = FastAPI()
    errors.install(app)

    @app.get("/boom")
    async def boom():
        raise raiser

    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize(
    "error",
    [
        ProfferError("Proffer starter is not configured", 503),
        MatterModeError("canonical matter identity is not configured; set PROFFER_MATTER_ID", 503),
        LlmError("LITELLM_BASE_URL is not set", 503),
    ],
)
def test_status_errors_keep_their_status_and_text(error) -> None:
    response = _client(error).get("/boom")
    assert response.status_code == 503
    assert response.json() == {"detail": error.detail}


def test_an_unexpected_exception_is_a_500_that_names_the_cause() -> None:
    response = _client(KeyError("PROFFER_MATTER_ID")).get("/boom")
    assert response.status_code == 500
    assert "KeyError" in response.json()["detail"] and "PROFFER_MATTER_ID" in response.json()["detail"]
