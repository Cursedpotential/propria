"""Open authenticated workspace selections and resolve their exact original versions.

Inputs: authenticated subject, exact unit/revision/receipt. Outputs: verified workspace
or source preview. Effects: placement reads, Intake's workspace code in this process and
allowlisted object HEAD only.

Byline: Claude Code · Opus 5.5 · 2026-11-05: the HTTP relay to the Superindex's /workspaces
(PROPRIA_WORKSPACE_URL) is replaced by an in-process call to Intake's workspace code, which the
Probata Platform API image installs (one Probata backend, plan D7).
"""

import logging
import re
from urllib.parse import quote, urlencode

from app.repo.object_store_client import SOURCE_ROOTS
from app.service.placement import placement_request
from app.service.source_inspection import SourceInspectionError, preview_source
from app.types.source_inspection import SourceInspectionRequest
from app.types.source_roots import in_configured_root


log = logging.getLogger(__name__)


def workspace_subject(subject: str) -> str:
    """Check the middleware-verified subject before any workspace work.

    Inputs: trusted subject. Output: the same subject. Effects: none. Browser-supplied
    identity headers are never used; only the identity middleware's subject reaches Intake.
    """
    if not subject or len(subject) > 512 or any(ord(c) < 32 for c in subject):
        raise SourceInspectionError(401, "Authenticated workspace subject is unavailable")
    return subject


async def intake_workspace(
    subject: str, unit_id: str, revision: str, receipt_id: str, unit: dict, receipt: dict,
    *, publish: bool,
) -> dict:
    """Open or prepare one workspace with Intake's own code, in this process.

    Inputs: checked subject and exact selection. Output: Intake's readback. Effects: what Intake's
    open_or_prepare_workspace does (Temporal start on prepare, SurrealDB reads). Intake's HTTP
    errors keep their status; the message stays the relay's generic one and the detail is logged.
    """
    from casebible_index.surrealfs_api import open_or_prepare_workspace
    from casebible_index.projections.placement_unit_bridge import accepted_from_placement
    from casebible_index.projections.surrealfs_units import UnitProjectionError
    from fastapi import HTTPException

    try:
        return await open_or_prepare_workspace(
            subject, unit_id, revision, receipt_id, prepare=publish,
            accepted_unit=accepted_from_placement(unit, receipt),
        )
    except UnitProjectionError as error:
        raise SourceInspectionError(409, str(error)) from None
    except HTTPException as error:
        log.warning("workspace %s/%s failed: %s %s", unit_id, revision, error.status_code, error.detail)
        raise SourceInspectionError(
            error.status_code if 400 <= error.status_code < 600 else 502,
            "Workspace preparation/readback failed; preserve the same revision and retry",
        ) from None


async def authorize_workspace_source(unit_id: str, revision: str, receipt_id: str, *, mode: str) -> tuple[dict, dict]:
    """Apply the existing operator application's configured source roots before workspace access.

    Inputs: exact catalog selection after middleware authentication. Output: verified unit and receipt.
    Effects: two authoritative placement reads. This is source-root authorization, not an
    actor-home ACL or evidence admission; use before both read and preparation dispatch.
    """
    unit = await placement_request("GET", f"/units/{unit_id}", mode=mode)
    receipt = await placement_request("GET", f"/receipts/{receipt_id}", mode=mode)
    members = receipt.get("members")
    if (
        unit.get("unit_id") != unit_id
        or unit.get("identity_verified") is not True
        or type(unit.get("revision")) is not int
        or str(unit["revision"]) != revision
        or receipt.get("receipt_id") != receipt_id
        or receipt.get("unit_id") != unit_id
        or receipt.get("member_revision") != unit.get("member_revision")
        or receipt.get("content_version") != unit.get("content_version")
        or receipt.get("home") != unit.get("final_home")
        or not isinstance(members, list)
        or not members
        or members != unit.get("final_members")
    ):
        raise SourceInspectionError(409, "Catalog no longer confirms the selected workspace")
    for member in members:
        if not isinstance(member, dict) or member.get("verified") is not True:
            raise SourceInspectionError(409, "Catalog source verification is unavailable")
        location = member.get("location", {}) if isinstance(member, dict) else {}
        key = location.get("key")
        version = location.get("version_id")
        if (
            not isinstance(key, str)
            or not isinstance(version, str)
            or not version
            or not in_configured_root(
                f"{location.get('provider')}://{location.get('bucket')}/{quote(key, safe='/')}?"
                + urlencode({"versionId": version})
            )
        ):
            raise SourceInspectionError(403, "Workspace source is outside the configured source roots")
    return unit, receipt


async def workspace_request(
    subject: str,
    unit_id: str,
    revision: str,
    receipt_id: str,
    *,
    publish: bool = False,
    mode: str = "LIVE",
) -> dict:
    """Read or prepare one exact workspace with Intake's workspace code.

    Inputs: trusted subject and exact selection. Output: verified manifest and pointers.
    Effects: placement reads, then Intake's open or prepare; choose publish only for prepare/retry.
    """
    if (
        not re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}", unit_id)
        or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}", receipt_id)
        or not re.fullmatch(r"[1-9][0-9]{0,18}", revision)
        or int(revision) > 2**63 - 1
        or mode != "LIVE"
    ):
        raise SourceInspectionError(422, "Invalid exact workspace selection")
    if publish and mode == "DEV":
        raise SourceInspectionError(409, "Development workspace writes require isolated storage")
    subject = workspace_subject(subject)
    unit, receipt = await authorize_workspace_source(unit_id, revision, receipt_id, mode=mode)
    data = await intake_workspace(subject, unit_id, revision, receipt_id, unit, receipt, publish=publish)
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
