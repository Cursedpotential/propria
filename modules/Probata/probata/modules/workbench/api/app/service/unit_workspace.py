"""Relay authenticated workspace selections and resolve their exact original versions.

Inputs: authenticated subject, exact unit/revision/receipt. Outputs: verified workspace
or source preview. Effects: Superindex/placement reads and allowlisted object HEAD only.
"""

import os
import re
from pathlib import Path
from urllib.parse import quote, urlsplit

import httpx

from app.repo.object_store_client import SOURCE_ROOTS
from app.service.placement import placement_request
from app.service.source_inspection import SourceInspectionError, preview_source
from app.types.source_inspection import SourceInspectionRequest


def workspace_headers(subject: str) -> dict[str, str]:
    """Read the dedicated BFF credential and attach only the middleware-verified subject.

    Inputs: trusted subject. Output: server-only headers. Effects: bounded secret read.
    Choose for the workspace relay; browser-supplied identity headers are never forwarded.
    """
    path = Path(os.environ.get("PROPRIA_WORKSPACE_SERVICE_TOKEN_FILE", ""))
    if not path.is_absolute() or not path.is_file() or not 32 <= path.stat().st_size <= 4098:
        raise SourceInspectionError(503, "Workspace service authentication is not configured")
    token = path.read_text(encoding="utf-8").rstrip("\r\n")
    if not re.fullmatch(r"[A-Za-z0-9._~+/=-]{32,4096}", token):
        raise SourceInspectionError(503, "Workspace service authentication is invalid")
    if not subject or len(subject) > 512 or any(ord(c) < 32 for c in subject):
        raise SourceInspectionError(401, "Authenticated workspace subject is unavailable")
    return {"Authorization": "Bearer " + token, "X-Propria-Subject": subject}


async def workspace_request(
    subject: str,
    unit_id: str,
    revision: str,
    receipt_id: str,
    *,
    publish: bool = False,
    mode: str = "LIVE",
) -> dict:
    """Read or prepare one exact workspace through the existing Superindex API.

    Inputs: trusted subject and exact selection. Output: verified manifest and pointers.
    Effects: one bounded authenticated HTTP call; choose POST only for explicit prepare/retry.
    """
    if (
        not re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}", unit_id)
        or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}", receipt_id)
        or not re.fullmatch(r"[1-9][0-9]{0,18}", revision)
        or int(revision) > 2**63 - 1
        or mode not in {"LIVE", "DEV"}
    ):
        raise SourceInspectionError(422, "Invalid exact workspace selection")
    if publish and mode == "DEV":
        raise SourceInspectionError(409, "Development workspace writes require isolated storage")
    base = os.environ.get("PROPRIA_WORKSPACE_URL", "").rstrip("/")
    url = urlsplit(base)
    if (
        url.scheme not in {"http", "https"}
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
        or url.path
    ):
        raise SourceInspectionError(503, "Workspace service origin is not configured")
    headers = workspace_headers(subject)
    try:
        async with httpx.AsyncClient(timeout=60, follow_redirects=False) as client:
            response = await client.request(
                "POST" if publish else "GET",
                f"{base}/workspaces/units/{quote(unit_id, safe='')}/revisions/{revision}",
                params={"receipt_id": receipt_id, "mode": mode},
                headers=headers,
            )
        data = response.json()
    except (httpx.HTTPError, ValueError):
        raise SourceInspectionError(
            503, "Workspace unavailable; preserve selection and retry"
        ) from None
    if response.status_code != 200:
        raise SourceInspectionError(
            response.status_code if 400 <= response.status_code < 600 else 502,
            "Workspace preparation/readback failed; preserve the same revision and retry",
        )
    manifest = data.get("manifest", {}) if isinstance(data, dict) else {}
    if (
        not isinstance(data, dict)
        or data.get("status") != "verified"
        or not isinstance(manifest, dict)
        or manifest.get("unit_id") != unit_id
        or manifest.get("revision") != revision
        or manifest.get("pg_manifest_ref") != receipt_id
        or not isinstance(data.get("members"), list)
    ):
        raise SourceInspectionError(502, "Workspace response did not confirm the exact selection")
    return data


async def workspace_original(
    subject: str,
    unit_id: str,
    revision: str,
    receipt_id: str,
    member_id: str,
    *,
    mode="LIVE",
):
    """Bind a persisted source pointer to its PG receipt and configured read-only source root.

    Inputs: exact package/member and trusted actor. Output: provider-verified preview descriptor.
    Effects: workspace, PG and HEAD reads; no source bytes copied into SurrealFS.
    Choose before streaming an original, preserving provider version and acquisition identity.
    """
    workspace = await workspace_request(subject, unit_id, revision, receipt_id, mode=mode)
    pointers = [m for m in workspace["members"] if m.get("member_id") == member_id]
    if len(pointers) != 1 or len(pointers[0].get("originals", [])) != 1:
        raise SourceInspectionError(409, "Selected member has no single resolved original")
    original = pointers[0]["originals"][0]
    receipt = await placement_request("GET", f"/receipts/{receipt_id}", mode=mode)
    members = [m for m in receipt.get("members", []) if m.get("member_id") == member_id]
    if (
        receipt.get("unit_id") != unit_id
        or receipt.get("receipt_id") != receipt_id
        or len(members) != 1
        or members[0].get("verified") is not True
    ):
        raise SourceInspectionError(409, "Original receipt no longer confirms this package member")
    location = members[0].get("location", {})
    if any(
        location.get(a) != original.get(b)
        for a, b in (
            ("provider", "provider"),
            ("bucket", "bucket"),
            ("key", "key"),
            ("version_id", "provider_version_id"),
        )
    ):
        raise SourceInspectionError(409, "Original source pins differ from the workspace")
    matches = [
        root
        for root in SOURCE_ROOTS.values()
        if root.scheme == original["provider"]
        and root.bucket == original["bucket"]
        and original["key"].startswith(root.key_prefix)
    ]
    if not matches:
        raise SourceInspectionError(403, "Original is outside the configured source roots")
    root = max(matches, key=lambda item: len(item.key_prefix))
    key = original["key"][len(root.key_prefix) :]
    request = SourceInspectionRequest(
        root_id=root.root_id,
        key=key,
        source_ref=root.source_ref(key),
        expected_byte_length=members[0]["bytes"],
        expected_provider_version_id=original["provider_version_id"],
    )
    from starlette.concurrency import run_in_threadpool

    return await run_in_threadpool(preview_source, request, mode=mode)
