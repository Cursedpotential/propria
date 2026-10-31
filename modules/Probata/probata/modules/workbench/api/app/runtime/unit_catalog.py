"""Read the hosted logical-unit projection through the existing actor-bound BFF.

Inputs: authenticated browser queries. Outputs: native catalog JSON. Effects: fixed
Intake reads only; credentials and server-selected matter never enter the browser.
"""

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from app.runtime.intake_connection import connection

router = APIRouter(prefix="/api/unit-catalog", tags=["logical-units"])
FILTERS = {"limit", "after", "source_kind", "platform", "medium", "device", "account", "category", "unit_id", "date_from", "date_to"}


@router.get("")
async def list_units(request: Request) -> Response:
    """Forward bounded read filters using the current trusted dataset actor/case binding.

    Inputs: same-origin authenticated query. Output: upstream JSON with real status.
    Effects: one fixed-origin hosted GET; use for logical categories after registration.
    """
    url, headers = connection(request)
    if any(k not in FILTERS | {"mode"} for k in request.query_params):
        raise HTTPException(422, "Unsupported logical-unit filter")
    if any(len(v) > 512 for _, v in request.query_params.multi_items()):
        raise HTTPException(422, "Logical-unit filter exceeds bound")
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            result = await client.get(url + "/context/unit-catalog", headers=headers,
                                      params=[(k, v) for k, v in request.query_params.multi_items() if k != "mode"])
        if len(result.content) > 4 * 1024 * 1024:
            raise HTTPException(502, "Logical-unit page exceeds response bound; select a narrower unit")
        return Response(result.content, status_code=result.status_code, media_type="application/json",
                        headers={"Cache-Control": "no-store"})
    except httpx.HTTPError:
        raise HTTPException(503, "Logical-unit catalog is unavailable") from None
