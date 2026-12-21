"""Deliver only revalidated library objects. The Platform API never relays their bytes."""
import os
import uuid
from urllib.parse import urlsplit

from fastapi import HTTPException
from fastapi.responses import RedirectResponse

from server.temporal_bridge import BridgeError, execute


async def worker_info(action, pin=None, *, timeout=100, **params):
    queue = os.environ.get("PROPRIA_VAULT_WORKER_QUEUE", "").strip()
    if not queue:
        raise HTTPException(503, "Cell file worker unavailable")
    payload = {"action": action, **params}
    if pin is not None:
        payload["pin"] = pin
    try:
        return await execute("sms_vault_info_workflow", payload, f"vault-{uuid.uuid4().hex}",
                             timeout=timeout, env={**os.environ, "PROPRIA_WORKSPACE_WORKFLOW_QUEUE": queue})
    except BridgeError as exc:
        raise HTTPException(exc.http_status, "The file worker could not verify this revision") from exc


def _pin(move):
    return {k: move[k] for k in ("cell", "package", "membership_revision", "operation", "library")} | {
        "manifest_sha256": move["manifest"]["sha256"],
    }


async def verify_head(move, operations):
    # A bounded set of IDs fits the worker's command pipe even for large Packages.
    ids = list(dict.fromkeys(operations))
    if not ids:
        raise HTTPException(409, "No files selected for verification")
    for start in range(0, len(ids), 500):
        if await worker_info("head", _pin(move), members=ids[start:start + 500]) is not True:
            raise HTTPException(409, "The vault changed since placement")
    return True


def redirect(token):
    from cryptography.fernet import InvalidToken
    from server.studio.vault_links import link_cipher, transfer_path

    try:
        path = transfer_path(link_cipher().decrypt(token.encode(), ttl=60).decode())
    except (InvalidToken, ValueError, AttributeError) as exc:
        raise HTTPException(502, "The revision link expired or is invalid") from exc
    return transfer_redirect(path)


def transfer_redirect(path):
    base = urlsplit(os.environ.get("PROPRIA_SEAFILE_PUBLIC_URL", ""))
    if (base.scheme != "https" or not base.hostname or base.username or base.password
            or base.path not in ("", "/") or base.query or base.fragment):
        raise HTTPException(503, "Invalid vault endpoint")
    return RedirectResponse(f"https://{base.netloc}{path}", status_code=307,
                            headers={"Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer"})


async def member_redirect(move, operation):
    return redirect(await worker_info("member", _pin(move), members=[operation]))


async def vault_file_redirect(move, operation):
    if any(m["operation"] == operation and m["association_ids"] for m in move["members"]):
        return await member_redirect(move, operation)
    return redirect(await worker_info("vault_file", _pin(move), members=[operation]))
