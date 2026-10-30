"""Read explicitly enrolled rebuild units without consulting legacy processing data.

Inputs: bounded classification filters and opaque cursor. Outputs: canonical units.
Effects: authenticated engine read only; no enrollment, processing or local fallback.
"""

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Query, Response

from app.service.placement import placement_request
from app.service.proffer_errors import ProfferError

REBUILD_ID = "intake-probata-rebuild-20261029"
router = APIRouter(prefix="/workspace", tags=["workspace"])
Filter = Annotated[str | None, Query(min_length=1, max_length=256)]


@router.get("/units")
async def list_workspace_units(
    response: Response,
    semantic_domain: Filter = None,
    source_type: Filter = None,
    device_id: Filter = None,
    account_id: Filter = None,
    owner_perspective: Filter = None,
    after: Annotated[str | None, Query(min_length=1, max_length=4096)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict:
    """List the current rebuild's recognized units before optional processing.

    Inputs: exact classification filters, cursor and page size. Outputs: bounded
    canonical page. Effects: one authenticated read. The build scope is server
    owned; old unit marks, runs and context projections are never consulted.
    A dependency failure is an error, never a successful empty catalog.
    """
    filters = {
        "rebuild_id": REBUILD_ID,
        "semantic_domain": semantic_domain,
        "source_type": source_type,
        "device_id": device_id,
        "account_id": account_id,
        "owner_perspective": owner_perspective,
        "after": after,
        "limit": limit,
    }
    query = urlencode({key: value for key, value in filters.items() if value is not None})
    response.headers["Cache-Control"] = "no-store"
    try:
        page = await placement_request("GET", f"/units?{query}")
    except ProfferError as error:
        raise HTTPException(error.status_code, error.detail) from None
    if (
        not isinstance(page, dict)
        or page.get("rebuild_id") != REBUILD_ID
        or not isinstance(page.get("items"), list)
        or len(page["items"]) > limit
        or "next_cursor" not in page
        or not (page["next_cursor"] is None or isinstance(page["next_cursor"], str))
    ):
        raise HTTPException(502, "Active unit catalog returned an invalid rebuild page")
    return page
