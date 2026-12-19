"""Authenticated Workbench caller for Holdings."""

from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlencode

import httpx
from pydantic import BaseModel, Field

from app.config import settings


class HoldingsSearchError(RuntimeError):
    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status = status
        self.code = code


class OccurrenceRef(BaseModel):
    occurrence_id: str
    observation_id: str
    provider: str
    account: str
    root: str
    native_id: str | None
    version: str | None


class SearchHit(BaseModel):
    occurrence_ref: OccurrenceRef
    match: Literal["name", "body"]
    path: str
    filename: str
    content_id: str | None = None
    score: float | None = None
    size: int | None = None
    media_type: str | None = None
    copy_quality: str | None = None
    snippet: str | None = None
    source_coordinates: dict[str, Any] | None = None
    availability: str | None = None


class SearchPage(BaseModel):
    items: list[SearchHit]
    next_cursor: str | None
    coverage: Literal["complete", "partial", "unknown"]
    generation: str


class ReadRange(BaseModel):
    content_range: str = Field(pattern=r"^bytes [0-9]+-[0-9]+/[0-9]+$")
    content_length: int = Field(ge=1, le=65536)
    encoding: Literal["base64"]
    data: str = Field(max_length=87384)
    range_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


_SEARCH_MODES = {"names": "name", "vectors": "body", "both": "both"}
_UPSTREAM_ERRORS = {
    (403, "forbidden"),
    (404, "not_found"),
    (409, "stale_version"),
    (409, "stale_cursor"),
    (416, "invalid_range"),
    (422, "invalid_query"),
    (501, "unsupported_capability"),
    (503, "incomplete_index"),
    (503, "unavailable"),
}


async def request_operation(operation: Literal["search", "browse", "read", "metadata"], *, subject: str,
                            payload: dict[str, Any]) -> Any:
    """Delegate authorization to Holdings using the authenticated Workbench subject."""
    if not subject:
        raise HoldingsSearchError(401, "auth_required")
    if not settings.holdings_api_url or not settings.holdings_workbench_token_file:
        raise HoldingsSearchError(503, "unavailable")
    try:
        token = Path(settings.holdings_workbench_token_file).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as error:
        raise HoldingsSearchError(503, "unavailable") from error
    if len(token) < 32:
        raise HoldingsSearchError(503, "unavailable")

    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=False, trust_env=False) as client:
            response = await client.post(
                f"{settings.holdings_api_url.rstrip('/')}/v1/holdings/{operation}",
                headers={"Authorization": f"Bearer {token}"},
                json={**payload, "subject": subject},
            )
        if not response.is_success:
            detail = response.json()
            code = detail.get("code") if isinstance(detail, dict) else None
            if isinstance(code, str) and (response.status_code, code) in _UPSTREAM_ERRORS:
                raise HoldingsSearchError(response.status_code, code)
            raise HoldingsSearchError(502, "holdings_upstream_error")
        return response.json()
    except httpx.TimeoutException as error:
        raise HoldingsSearchError(504, "holdings_timeout") from error
    except (httpx.HTTPError, ValueError) as error:
        raise HoldingsSearchError(502, "holdings_upstream_error") from error


async def search(
    *, subject: str, query: str, kind: str, limit: int, quality: str, cursor: str | None
) -> dict[str, Any]:
    payload = await request_operation("search", subject=subject, payload={
        "query": query, "mode": _SEARCH_MODES[kind], "limit": limit, "quality": quality, "cursor": cursor,
    })
    try:
        page = SearchPage.model_validate(payload)
    except ValueError as error:
        raise HoldingsSearchError(502, "holdings_upstream_error") from error

    items = []
    for hit in page.items:
        row = hit.model_dump()
        query_args = urlencode({"occurrence_id": hit.occurrence_ref.occurrence_id,
                                "observation_id": hit.occurrence_ref.observation_id})
        row["open_url"] = f"/api/intake/discovery/holdings/read?{query_args}"
        items.append({**row, "id": hit.occurrence_ref.occurrence_id, "rel": hit.path, "name": hit.filename,
                      "kind": "content_hit" if hit.match == "body" else "file",
                      "source_ref": hit.occurrence_ref.model_dump()})
    return {"backend": "holdings", "items": items, "count": len(items), "scope": "external", "quality": quality,
            "coverage": page.coverage, "complete": page.coverage == "complete", "generation": page.generation,
            "has_more": page.next_cursor is not None, "next_cursor": page.next_cursor,
            "query_scope": {"kind": kind, "query": query, "parent": None, "scope": "external"}}
