"""Isolate existing source-reader unit tests from unrelated main-app dependencies."""

import pytest


@pytest.fixture(autouse=True)
def reader_unit_scope(monkeypatch):
    """Use the existing synthetic unit-test scope without engine/network verification.

    Inputs: pytest patches. Output: bounded reader fixture. Effects: test-only settings
    and dependency stub; choose only when running existing source-browser unit tests.
    Placement/browsing tests independently verify that preparation has no scope gate.
    """
    from app.config import settings
    from app.runtime import operating_mode

    monkeypatch.setattr(settings, "proffer_matter_id", "11111111-1111-4111-8111-111111111111")
    monkeypatch.setattr(settings, "proffer_court_case_id", "22222222-2222-4222-8222-222222222222")

    async def verified_scope(_mode):
        """Return no external scope I/O in this source-reader unit fixture."""
        return None

    monkeypatch.setattr(operating_mode, "verify_case_scope", verified_scope)
