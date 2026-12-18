"""Prepare and reopen private workspaces from exact adopted Studio receipts."""

import logging
import re
from urllib.parse import quote, urlencode

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from app.repo.object_store_client import SOURCE_ROOTS
from app.service.source_inspection import SourceInspectionError, preview_source
from app.types.source_inspection import SourceInspectionRequest
from app.types.source_roots import in_configured_root


log = logging.getLogger(__name__)
STUDIO_AUTHORITY = "container_studio_placement_receipt"


async def authorize_workspace_source(reader, unit_id: str, revision: str, receipt_id: str) -> dict:
    """Authorize every member from the existing Studio receipt read, before dispatch."""
    if (
        not re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}", unit_id)
        or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}", receipt_id)
        or not re.fullmatch(r"[1-9][0-9]{0,18}", revision)
        or int(revision) > 2**63 - 1
    ):
        raise SourceInspectionError(422, "Invalid exact workspace selection")
    try:
        snapshot = await reader.workspace_snapshot(unit_id, revision, receipt_id)
    except HTTPException as error:
        raise SourceInspectionError(error.status_code, error.detail) from None
    plan_id = snapshot.get("studio_receipt_ref")
    relocation_id = snapshot.get("unit_metadata", {}).get("relocation_receipt_id")
    if (
        snapshot.get("unit_id") != unit_id or snapshot.get("revision") != revision
        or not plan_id or receipt_id not in (plan_id, relocation_id)
        or snapshot.get("authority_kind") != STUDIO_AUTHORITY or not snapshot.get("members")
    ):
        raise SourceInspectionError(409, "Studio no longer confirms the selected workspace")
    for member in snapshot["members"]:
        originals = member.get("originals", [])
        if len(originals) != 1:
            raise SourceInspectionError(409, "Studio did not confirm one exact version for each member")
        original = originals[0]
        if not in_configured_root(
            f"{original['provider']}://{original['bucket']}/{quote(original['key'], safe='/')}?"
            + urlencode({"versionId": original["provider_version_id"]})
        ):
            raise SourceInspectionError(403, "Workspace source is outside the configured source roots")
    return snapshot


async def intake_workspace(subject: str, unit_id: str, revision: str, receipt_id: str, snapshot: dict, *, publish: bool) -> dict:
    """Use the existing actor binding, Temporal dispatcher and pointer projector."""
    from casebible_index.surrealfs_api import open_or_prepare_workspace

    try:
        return await open_or_prepare_workspace(
            subject, unit_id, revision, receipt_id, prepare=publish, accepted_unit=snapshot,
        )
    except HTTPException as error:
        log.warning("workspace %s/%s failed: %s", unit_id, revision, error.status_code)
        raise SourceInspectionError(error.status_code, "Workspace preparation/readback failed; preserve the same revision and retry") from None


async def _open_workspace(reader, subject: str, unit_id: str, revision: str, receipt_id: str, *, publish: bool) -> tuple[dict, dict]:
    if not subject or len(subject) > 512 or any(ord(c) < 32 for c in subject):
        raise SourceInspectionError(401, "Authenticated workspace subject is unavailable")
    snapshot = await authorize_workspace_source(reader, unit_id, revision, receipt_id)
    plan_id = snapshot["studio_receipt_ref"]
    data = await intake_workspace(subject, unit_id, revision, plan_id, snapshot, publish=publish)
    manifest = data.get("manifest", {})
    if (
        data.get("status") != "verified"
        or manifest.get("unit_id") != unit_id
        or manifest.get("revision") != revision
        or manifest.get("studio_receipt_ref") != plan_id
        or not isinstance(data.get("members"), list)
    ):
        raise SourceInspectionError(502, "Workspace response did not confirm the exact selection")
    return data, snapshot


async def workspace_request(reader, subject: str, unit_id: str, revision: str, receipt_id: str, *, publish: bool = False) -> dict:
    """Prepare or reopen only a current verified Studio package revision."""
    workspace, _ = await _open_workspace(reader, subject, unit_id, revision, receipt_id, publish=publish)
    return workspace


async def workspace_original(reader, subject: str, unit_id: str, revision: str, receipt_id: str, member_id: str):
    """Return the source reader pin for one verified workspace member."""
    _, snapshot = await _open_workspace(reader, subject, unit_id, revision, receipt_id, publish=False)
    matching = [member for member in snapshot["members"] if member["member_id"] == member_id]
    if len(matching) != 1:
        raise SourceInspectionError(404, "Selected member is not in the Studio placement receipt")
    member = matching[0]
    original = member["originals"][0]
    roots = [
        root for root in SOURCE_ROOTS.values()
        if root.scheme == original["provider"] and root.bucket == original["bucket"]
        and original["key"].startswith(root.key_prefix)
    ]
    if not roots:
        raise SourceInspectionError(403, "Original is outside the configured source roots")
    root = max(roots, key=lambda value: len(value.key_prefix))
    key = original["key"][len(root.key_prefix):]
    request = SourceInspectionRequest(
        root_id=root.root_id, key=key, source_ref=root.source_ref(key),
        expected_byte_length=member["byte_length"], expected_provider_version_id=original["provider_version_id"],
    )
    return await run_in_threadpool(preview_source, request, mode="LIVE")
