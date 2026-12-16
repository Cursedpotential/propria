"""The upload workflow's Container Studio steps, run as child steps of the Go worker (``modules/engine/studioupload``).

> _Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload)_

Matt, 2026-11-23 09:00: "shouldn't all of that be handled [by] temporal?"; 10:24: place the upload straight into the
container with the type he selects, no detector and no candidate. ``ContainerStudioUploadPlaceWorkflow`` reads the
batch's files, hashes the saved upload objects in Go, and calls these steps (``python -m server.pystep <step>``) for everything
that touches Container Studio's working database, as ``server/studio/steps.py`` does for approvals:

- ``container_studio_upload_files_step``   ``{batch_id, after, limit}`` -> a page of complete files (references)
- ``container_studio_upload_hashes_step``  ``{batch_id, hashes}``       -> the SHA-256s recorded, observations saved
- ``container_studio_upload_place_step``   ``{batch_id}``               -> ``{status, body}``: the package placed
- ``container_studio_upload_failed_step``  ``{batch_id, error}``        -> the batch marked failed with the reason
- ``unity_files_refresh_upload_step``      ``{batch_id}``               -> hashed Studio occurrences verified
  for the batch, or the historical B2 landing-prefix index refreshed

Errors use the approval steps' classes: ``ProposalInvalid`` (final) for a bad request, ``ProposalConfiguration``
(final) for a missing setting, ``ProposalActivityFailed`` final for the kit's 400/403/404/409/422 refusals and retried
otherwise (database unavailable).
"""

from __future__ import annotations

import os
import re
import sys
from typing import Any

from server.studio.steps import (
    ERROR_CONFIGURATION,
    ERROR_FAILED,
    ERROR_INVALID,
    _error,
    _is_refusal,
    _membership_store,
    _refusal,
    _runner,
)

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
    """Record the original-file SHA-256 the Go Activity streamed from each file's exact upload object version.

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
    is then ``failed``. Effects: Container Studio's create/adopt code, its ``.CELL/`` home and SurrealFS view.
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
    uploaded objects stay with their saved provider and completing the batch again starts a new attempt.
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


INDEX_STEP = "unity_files_refresh_upload_step"
#: Where the one writer of casevault.index.files lives in the worker image (deploy/docker/proffer-worker/Dockerfile);
#: a checkout uses modules/Consignatio/casebible/tools.
TOOLS_DIR_ENV = "UNITY_REFRESH_TOOLS_DIR"
DEFAULT_TOOLS_DIR = "/opt/casebible-tools"
_LANDING = re.compile(r"uploads/\d{4}-\d{2}-\d{2}/upl_[0-9a-f]{32}/")


def _upload_document(scheme: str) -> dict[str, str]:
    """Load credentials for the provider recorded on the batch."""
    from dataclasses import asdict
    from casebible_index.object_store import ObjectStoreError, StoreCredentials, configured_credentials

    try:
        credentials = configured_credentials(scheme)
        if not isinstance(credentials, StoreCredentials):
            raise ObjectStoreError("The upload signer requires S3-compatible storage")
        return asdict(credentials)
    except ObjectStoreError as exc:
        raise _error(str(exc), ERROR_CONFIGURATION, True) from exc


def s3_listing(client, bucket: str, prefix: str):
    """Yield the current version of every object under ``prefix`` as the refresh's LIVE rows (a live S3 listing).

    Inputs: an S3 client, bucket, prefix. Output: ``{key, object_version_id, size, sha1, media_type, modtime}`` per
    object (delete markers and older versions left out; sha1 and media_type are not in an S3 listing and stay None).
    Effects: ListObjectVersions pages only.
    """
    request = {"Bucket": bucket, "Prefix": prefix, "MaxKeys": 1000}
    while True:
        page = client.list_object_versions(**request)
        for version in page.get("Versions", []):
            if version.get("IsLatest"):
                modified = version.get("LastModified")
                yield {"key": version["Key"], "object_version_id": version.get("VersionId"),
                       "size": version.get("Size"), "sha1": None, "media_type": None,
                       "modtime": modified.isoformat() if hasattr(modified, "isoformat") else modified}
        if not page.get("IsTruncated"):
            return
        request["KeyMarker"] = page.get("NextKeyMarker")
        request["VersionIdMarker"] = page.get("NextVersionIdMarker")


def _refresher():
    """Import the one writer of casevault.index.files (``unity_files_refresh_b2``) from its tools folder."""
    folder = os.environ.get(TOOLS_DIR_ENV) or DEFAULT_TOOLS_DIR
    if not os.path.isfile(os.path.join(folder, "unity_files_refresh_b2.py")):
        raise _error(f"unity_files_refresh_b2.py is not in {folder}; set {TOOLS_DIR_ENV}", ERROR_CONFIGURATION, True)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import unity_files_refresh_b2

    return unity_files_refresh_b2


def _verify_studio_upload_index(uploads, batch: dict, scheme: str, prefix: str) -> dict:
    """Read back each completed upload from the same occurrence index used by adoption."""
    from propria_containerkit.pins import primary_uri

    batch_id, bucket = batch["batch_id"], batch["bucket"]
    indexed, after = 0, ""
    while True:
        files = uploads.files(batch_id, after=after, limit=500, state="complete")
        if not files:
            break
        observations = uploads.ws._query(
            "SELECT unit_id, uri, payload FROM cs_occurrence "
            "WHERE enumeration_id = $batch AND selectable = true AND unit_id IN $observations;",
            {"batch": batch_id, "observations": [row.get("observation_id") for row in files]},
        ) or []
        by_id = {item["unit_id"]: item for item in observations}
        for row in files:
            observation = by_id.get(row.get("observation_id")) or {}
            payload = observation.get("payload") or {}
            version, digest = row.get("version_id"), row.get("sha256")
            locator = primary_uri(bucket, row["key"], scheme=scheme)
            if (not row["key"].startswith(prefix) or not isinstance(version, str) or version in ("", "null")
                    or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                    or observation.get("uri") != locator or payload.get("uri") != locator
                    or (payload.get("version_id"), payload.get("size"), payload.get("sha256"))
                    != (version, row["size"], digest)):
                raise _error(f"Upload file {row['file_id']} is missing its exact indexed Studio occurrence",
                             ERROR_FAILED, False)
            indexed += 1
        if len(files) < 500:
            break
        after = files[-1]["unit_id"]
    if not indexed:
        raise _error("The sealed upload has no indexed complete files", ERROR_FAILED, True)
    summary = {"index": "cs_occurrence", "storage_scheme": scheme, "bucket": bucket,
               "prefix": prefix, "indexed": indexed}
    uploads.note(batch_id, upload_index=summary)
    return summary


def unity_files_refresh_upload_step(request: dict[str, Any]) -> dict[str, Any]:
    """Verify the sealed batch index before adoption under the existing Activity name.

    Studio uses saved hashed occurrences for non-B2 uploads. Historical B2
    batches retain their original per-prefix Unity refresh.
    """
    batch_id = _batch(request, {"batch_id"})
    from propria_containerkit.uploads import UploadStore

    with _membership_store() as store:
        uploads = UploadStore(store.ws)
        batch = _kit(lambda: uploads.batch(batch_id))
        prefix = batch.get("landing_prefix") or ""
        if (batch.get("state") not in ("sealed", "placing", "placed") or not _LANDING.fullmatch(prefix)
                or not prefix.endswith(batch_id + "/")):
            raise _error("only a sealed batch's own landing prefix uploads/<date>/<batch_id>/ is indexed",
                         ERROR_FAILED, True)
        scheme = batch.get("storage_scheme")
        if not scheme:
            raise _error("The upload batch has no saved storage provider", ERROR_CONFIGURATION, True)
        if scheme != "b2":
            return _kit(lambda: _verify_studio_upload_index(uploads, batch, scheme, prefix))

    import boto3
    import pyarrow as pa
    from botocore.config import Config

    # This step already runs DuckDB single-threaded inside a bounded child process.
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    refresher = _refresher()
    creds = _upload_document(scheme)
    client = boto3.client("s3", endpoint_url=creds["endpoint_url"], region_name=creds["region"],
                          aws_access_key_id=creds["access_key_id"], aws_secret_access_key=creds["secret_access_key"],
                          config=Config(signature_version="s3v4", s3={"addressing_style": "path"}))
    opts = {"AWS_ACCESS_KEY_ID": creds["access_key_id"], "AWS_SECRET_ACCESS_KEY": creds["secret_access_key"],
            "AWS_ENDPOINT_URL": creds["endpoint_url"], "AWS_REGION": creds["region"],
            "AWS_S3_ALLOW_UNSAFE_RENAME": "true"}
    scratch = os.environ.get("TMPDIR")
    if not scratch:  # the step runner sets it to this call's private scratch on disk; never fall back to tmpfs /tmp
        raise _error("TMPDIR is not set: run this step through the worker's step runner", ERROR_CONFIGURATION, True)
    work_db = os.path.join(scratch, "unity_files_refresh.duckdb")
    try:
        summary = refresher.refresh(s3_listing(client, batch["bucket"], prefix), opts, prefix=prefix,
                                    work_db=work_db, log=lambda *args, **kwargs: None, quality_s3=client)
    except SystemExit as stop:  # the script's own refusals (another writer, a lost commit): retried, nothing hidden
        raise _error(f"Unity index refresh refused: {stop}", ERROR_FAILED, False) from None
    with _membership_store() as store:
        _kit(lambda: UploadStore(store.ws).note(batch_id, unity_index=summary))
    return summary


__all__ = ["container_studio_upload_failed_step", "container_studio_upload_files_step",
           "container_studio_upload_hashes_step", "container_studio_upload_place_step", "s3_listing",
           "unity_files_refresh_upload_step"]
