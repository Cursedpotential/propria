"""Authenticated shared placement transport with no local authority or filesystem fallback.

Inputs: bounded route and JSON contracts. Outputs: backend records or actionable errors.
Effects: engine HTTP only. Choose for Sources catalog/placement and processing admission.
"""

import os
from typing import Any
from urllib.parse import quote

from app.service.proffer_errors import ProfferError
from app.types.placement import AdmissionRequest


async def placement_request(method: str, path: str, body: dict | None = None, *, mode: str = "LIVE") -> dict[str, Any]:
    """Relay one shared service operation using the existing service authentication.

    Inputs: fixed placement path and optional typed JSON. Output: backend JSON.
    Effects: one HTTP request, no local state. Choose over local marks or organizer moves.
    """
    from app.service import proffer
    kwargs = {"json": body} if body is not None else {}
    response = await proffer._request(method, f"/reference-import/placement{path}", headers={"X-Propria-Operating-Mode": mode}, **kwargs)
    payload = proffer._json_payload(response, "placement response")
    if not isinstance(payload, dict):
        raise ProfferError("Placement service returned an invalid record; recheck dependency status", 502)
    return payload


async def admitted_source(proof: AdmissionRequest | None, source_ref: str) -> str:
    """Require completed exact proof and match the one selected pinned processing member.

    Inputs: receipt proof and requested final source reference. Output: verified reference.
    Effects: backend admission read/verification; no dispatch. Choose before every single start.
    """
    if proof is None:
        raise ProfferError("Verified placement proof is required. Open Sources placement to register, review and verify the selected unit.", 409)
    if len(proof.member_ids) != 1:
        raise ProfferError("A single processing request must select one exact member; submit package members separately with the same receipt.", 409)
    payload = await placement_request("POST", "/admission", proof.model_dump(mode="json"))
    receipt = payload.get("receipt", {})
    expected = proof.model_dump(exclude={"member_ids"})
    if not isinstance(receipt, dict) or any(receipt.get(key) != value for key, value in expected.items()):
        raise ProfferError("Placement admission returned different receipt pins; re-read the selected operation", 502)
    members = payload.get("members")
    if not isinstance(members, list) or len(members) != 1 or not isinstance(members[0], dict) or members[0].get("member_id") != proof.member_ids[0] or members[0].get("verified") is not True:
        raise ProfferError("Placement admission did not verify the exact selected member", 502)
    location = members[0].get("location", {})
    primary = (os.environ.get("PROPRIA_PRIMARY_STORAGE_SCHEME") or "b2").strip().lower()
    accepted_schemes = {"b2", "gdrive", "linode", "s3", primary}
    provider = location.get("provider") if isinstance(location, dict) else None
    if not isinstance(location, dict) or provider not in accepted_schemes or not all(isinstance(location.get(key), str) and location[key] for key in ("bucket", "key", "version_id")):
        raise ProfferError("Placement admission has no exact retained B2 member reference", 502)
    escaped_key = quote(location["key"], safe="/!~*'()")
    escaped_version = quote(location["version_id"], safe="!~*'()")
    pinned = f"{provider}://{location['bucket']}/{escaped_key}?versionId={escaped_version}"
    if source_ref != pinned:
        raise ProfferError("Processing source_ref differs from the receipt's exact final member. Refresh placement proof in Sources.", 409)
    return pinned
