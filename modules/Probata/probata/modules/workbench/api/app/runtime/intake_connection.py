"""Bind a Workbench request to the fixed hosted Intake service.

Inputs: an authenticated browser request. Outputs: the configured Intake origin and
the trusted actor/case headers. Effects: environment and mounted-credential reads only.
"""

import os
from urllib.parse import urlsplit

from fastapi import HTTPException, Request

from app.runtime.analysis import _actor_headers
from app.service.matter_mode import configured_court_case_id, configured_matter_id
from app.service.proffer import _service_authorization_headers


def connection(request: Request) -> tuple[str, dict]:
    """Bind trusted actor/case and the fixed Intake service without accepting client credentials.

    Input: authenticated request. Output: configured service origin and headers.
    Effects: mounted credential read only; reject Dev without silently changing scope.
    Use this for every Intake read made by the unit catalog and context reader routes.
    """
    mode = request.query_params.get("mode", "LIVE")
    if mode != "LIVE":
        raise HTTPException(409, "Intake Dev isolation is not available; the selected mode was not changed")
    url = os.environ.get("INTAKE_DISCOVERY_INDEX_URL", "").rstrip("/")
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.query or parsed.fragment:
        raise HTTPException(503, "The Intake service is not configured")
    headers = {**_service_authorization_headers(), **_actor_headers(request),
               "X-Propria-Operating-Mode": "LIVE",
               "X-Propria-Matter-Id": str(configured_matter_id("LIVE")),
               "X-Propria-Court-Case-Id": str(configured_court_case_id("LIVE"))}
    headers["X-Propria-Subject"] = headers["X-authentik-uid"]
    if request.headers.get("Idempotency-Key"):
        if len(request.headers["Idempotency-Key"]) > 512:
            raise HTTPException(422, "Idempotency-Key exceeds its bound")
        headers["Idempotency-Key"] = request.headers["Idempotency-Key"]
    return url, headers
