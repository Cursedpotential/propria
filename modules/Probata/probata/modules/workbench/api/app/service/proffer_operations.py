"""Read durable import history inside the Platform API deployment."""

from __future__ import annotations

import asyncio
import json
from urllib.parse import quote, urlencode

from app.service import proffer
from app.types.proffer_operations import (
    ProfferOperationDetail,
    ProfferOperationLifecycle,
    ProfferOperationListResponse,
)


async def _read_history(path: str) -> dict:
    try:
        process = await asyncio.create_subprocess_exec(
            "proffer-history", path, stdout=asyncio.subprocess.PIPE,
        )
    except OSError as error:
        raise proffer.ProfferError("Import history reader could not start", 503) from error
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=18)
    except (TimeoutError, asyncio.CancelledError) as error:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()
        if isinstance(error, asyncio.CancelledError):
            raise
        raise proffer.ProfferError("Import history read timed out", 504) from error
    if process.returncode:
        raise proffer.ProfferError("Import history reader could not load durable records", 503)
    try:
        response = json.loads(stdout)
        status, payload = response["status"], response["payload"]
        if not isinstance(status, int) or not isinstance(payload, dict):
            raise ValueError("invalid response")
    except (ValueError, TypeError, KeyError) as error:
        raise proffer.ProfferError("Import history reader returned an invalid response") from error
    if status >= 400:
        detail = payload.get("detail")
        raise proffer.ProfferError(
            detail if isinstance(detail, str) else "Import history read failed", status, payload=payload,
        )
    return payload


async def list_operations(
    *,
    status: ProfferOperationLifecycle | None,
    cursor: str | None,
    limit: int,
) -> ProfferOperationListResponse:
    params: dict[str, str | int] = {"limit": limit}
    if status:
        params["status"] = status
    if cursor:
        params["cursor"] = cursor
    payload = await _read_history("/reference-import/operations?" + urlencode(params))
    return proffer._validated(ProfferOperationListResponse, payload, "import history")


async def operation(preview_handle: str) -> ProfferOperationDetail:
    payload = await _read_history("/reference-import/operations/" + quote(preview_handle, safe=""))
    result = proffer._validated(ProfferOperationDetail, payload, "import operation")
    if result.preview_handle != preview_handle:
        raise proffer.ProfferError("Import operation correlation failed", 502)
    return result
