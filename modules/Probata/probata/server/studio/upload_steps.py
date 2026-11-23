"""The upload workflow's Container Studio steps, run as child steps of the Go worker (``modules/engine/studioupload``).

> _Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload)_

Matt, 2026-11-23 09:00: "shouldn't all of that be handled [by] temporal?"; 10:24: place the upload straight into the
container with the type he selects, no detector and no candidate. ``ContainerStudioUploadPlaceWorkflow`` reads the
batch's files, hashes each one from B2 in Go, and calls these steps (``python -m server.pystep <step>``) for everything
that touches Container Studio's working database, as ``server/studio/steps.py`` does for approvals:

- ``container_studio_upload_files_step``   ``{batch_id, after, limit}`` -> a page of complete files (references)
- ``container_studio_upload_hashes_step``  ``{batch_id, hashes}``       -> the SHA-256s recorded, observations saved
- ``container_studio_upload_place_step``   ``{batch_id}``               -> ``{status, body}``: the package placed
- ``container_studio_upload_failed_step``  ``{batch_id, error}``        -> the batch marked failed with the reason

Errors use the approval steps' classes: ``ProposalInvalid`` (final) for a bad request, ``ProposalConfiguration``
(final) for a missing setting, ``ProposalActivityFailed`` final for the kit's 400/403/404/409/422 refusals and retried
otherwise (database unavailable).
"""

from __future__ import annotations

import re
from typing import Any

from server.studio.steps import ERROR_INVALID, _error, _is_refusal, _membership_store, _refusal, _runner

FILES_STEP = "container_studio_upload_files_step"
HASHES_STEP = "container_studio_upload_hashes_step"
PLACE_STEP = "container_studio_upload_place_step"
FAILED_STEP = "container_studio_upload_failed_step"
_BATCH = re.compile(r"upl_[0-9a-f]{32}")
_FILE = re.compile(r"upf_[0-9a-f]{32}")


def _batch(request: dict[str, Any], keys: set[str]) -> str:
    """The batch ID of a request with exactly ``keys``, or ``ProposalInvalid``. Pure."""
    batch_id = request.get("batch_id")
    if set(request) != keys or not (isinstance(batch_id, str) and _BATCH.fullmatch(batch_id)):
        raise _error(f"this upload step accepts exactly {sorted(keys)} with an upload batch ID", ERROR_INVALID, True)
    return batch_id


def _kit(call):
    """Run one kit call, mapping its refusals to the step error classes."""
    try:
        return call()
    except Exception as exc:
        if _is_refusal(exc):
            raise _refusal(exc) from None
        raise


def container_studio_upload_files_step(request: dict[str, Any]) -> dict[str, Any]:
    """A page of the sealed batch's complete files: ``{batch_id, files: [{file_id, bucket, key, version_id, size}],
    next}`` (``UploadStore.files_page``). Inputs: ``{batch_id, after, limit}`` (limit 1-500). Read-only."""
    batch_id = _batch(request, {"batch_id", "after", "limit"})
    after, limit = request["after"], request["limit"]
    if not (after == "" or (isinstance(after, str) and _FILE.fullmatch(after))) or type(limit) is not int:
        raise _error("after must be '' or a file ID and limit a whole number", ERROR_INVALID, True)
    from propria_containerkit.uploads import UploadStore

    with _membership_store() as store:
        return _kit(lambda: UploadStore(store.ws).files_page(batch_id, after=after, limit=limit))


def container_studio_upload_hashes_step(request: dict[str, Any]) -> dict[str, Any]:
    """Record the original-file SHA-256 the Go Activity streamed from each file's exact B2 version.

    Inputs: ``{batch_id, hashes: [{file_id, sha256, size, version_id}]}`` (at most 500). Output: ``{recorded,
    already}``. Effects: ``UploadStore.record_hashes``: the file rows gain ``sha256`` and each becomes one saved
    observation (``b2://`` locator, version, size, hash). A hash that does not match its file is a final refusal.
    """
    batch_id = _batch(request, {"batch_id", "hashes"})
    hashes = request["hashes"]
    if not isinstance(hashes, list) or not 1 <= len(hashes) <= 500 or not all(
            isinstance(h, dict) and set(h) == {"file_id", "sha256", "size", "version_id"} for h in hashes):
        raise _error("hashes must be 1-500 objects of file_id, sha256, size and version_id", ERROR_INVALID, True)
    from propria_containerkit.uploads import UploadStore

    with _membership_store() as store:
        return _kit(lambda: UploadStore(store.ws).record_hashes(batch_id, hashes))


def container_studio_upload_place_step(request: dict[str, Any]) -> dict[str, Any]:
    """Place the hashed batch into its container as one package (``ProposalRunner.place_upload``).

    Inputs: ``{batch_id}``. Output: ``{status, body}`` with references only: ``batch_id``, ``container_id``,
    ``package_id``, ``membership_revision``, ``membership_revision_id``, ``receipt_id``, ``files`` and, when the
    placement failed, ``error``. A failed placement is an outcome (its status in the answer), not an error; the batch
    is then ``failed``. Effects: Container Studio's create/adopt code, its ``.propria/`` home and SurrealFS view.
    """
    batch_id = _batch(request, {"batch_id"})
    with _runner() as runner:
        status, body = _kit(lambda: runner.place_upload(batch_id))
    keys = ("batch_id", "container_id", "package_id", "membership_revision", "membership_revision_id", "receipt_id",
            "files", "idempotent")
    out = {k: body.get(k) for k in keys if body.get(k) is not None}
    if status != 200:
        out["error"] = body.get("error") or {"message": f"Container Studio answered {status}"}
    return {"status": status, "body": out}


def container_studio_upload_failed_step(request: dict[str, Any]) -> dict[str, Any]:
    """Mark the batch failed with the reason the workflow stopped (a hash that could not be taken, for example).

    Inputs: ``{batch_id, error: {code, message}}``. Output: ``{batch_id, state}``. Nothing is adopted or removed; the
    uploaded objects stay in B2 and completing the batch again starts a new attempt.
    """
    batch_id = _batch(request, {"batch_id", "error"})
    reason = request["error"]
    if not (isinstance(reason, dict) and set(reason) <= {"code", "message", "file_id"}
            and all(isinstance(v, str) and len(v) <= 4000 for v in reason.values())):
        raise _error("error must be {code, message[, file_id]} strings", ERROR_INVALID, True)
    from propria_containerkit.uploads import UploadStore

    with _membership_store() as store:
        row = _kit(lambda: UploadStore(store.ws).mark(batch_id, "failed", error=reason))
    return {"batch_id": batch_id, "state": row["state"]}


__all__ = ["container_studio_upload_failed_step", "container_studio_upload_files_step",
           "container_studio_upload_hashes_step", "container_studio_upload_place_step"]
