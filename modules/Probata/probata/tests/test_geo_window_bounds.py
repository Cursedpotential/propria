"""Verify Geo API window-span and timeout safety bounds prevent OOM-killing surreal-analysis."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest
from fastapi import HTTPException

from server.geo import max_window_days, query_timeout_seconds, validate_window_span


def test_validate_window_span_rejects_seven_year_range() -> None:
    start = datetime(2017, 9, 20, 0, 0, tzinfo=UTC)
    end = datetime(2024, 8, 5, 0, 0, tzinfo=UTC)
    with pytest.raises(HTTPException) as exc:
        validate_window_span(start, end, require_bounds=True)
    assert exc.value.status_code == 400
    assert "366-day safety limit" in str(exc.value.detail)


def test_validate_window_span_allows_one_year_and_respects_env_override() -> None:
    start = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
    end = datetime(2024, 12, 31, 0, 0, tzinfo=UTC)
    validate_window_span(start, end, require_bounds=True)

    with pytest.raises(HTTPException) as exc:
        validate_window_span(start, end, require_bounds=True, env={"PROPRIA_GEO_MAX_WINDOW_DAYS": "90"})
    assert exc.value.status_code == 400
    assert "90-day safety limit" in str(exc.value.detail)


def test_validate_window_span_rejects_unbounded_when_required() -> None:
    with pytest.raises(HTTPException) as exc:
        validate_window_span(None, None, require_bounds=True)
    assert exc.value.status_code == 400


def test_configurable_window_and_timeout_helpers() -> None:
    assert max_window_days({}) == 366
    assert max_window_days({"PROPRIA_GEO_MAX_WINDOW_DAYS": "180"}) == 180
    assert query_timeout_seconds({}) == 30.0
    assert query_timeout_seconds({"PROPRIA_GEO_QUERY_TIMEOUT_SECONDS": "12.5"}) == 12.5
    assert asyncio.iscoroutinefunction(asyncio.wait_for)
