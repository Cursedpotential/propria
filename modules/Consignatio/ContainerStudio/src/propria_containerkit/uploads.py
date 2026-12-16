"""Upload batches: files Matt uploads straight to B2, placed by him into a container as one package of the type he picks.

> _Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload)_

Matt, 2026-11-23 10:03: "I also need an upload button.  That will handle large file and directories and zips". 10:24:
"... we might be able to skip the detection process and the candidate process and just allow me to place it in the in
the container and select what it is". Landing: ``salem-data/uploads/<date>/<batch>/`` (his pick). 09:00: "shouldn't all
of that be handled [by] temporal?"

What this module does (records only; it never touches B2 and never runs a detector):

* ``UploadStore.create_batch``: Matt's batch, with his placement chosen up front (an existing container or the name of
  a new one, the package type from the format registry, the package name). Every name and the type are checked here,
  before a byte moves.
* ``plan_file`` / ``add_file`` / ``complete_file`` / ``abort_file``: one row per uploaded file (``cs_meta``
  ``upload_file``), keyed by its path inside the batch. Folder paths are kept as they were picked; a ZIP is one file.
* ``seal``: no more files; every file must be complete or aborted (a package stays whole).
* ``files_page`` / ``record_hashes``: the Temporal workflow reads the complete files and records the original-file
  SHA-256 it streamed back from B2. Each hashed file becomes one saved observation (``cs_occurrence``, enumeration ID =
  the batch ID) with its exact ``b2://`` locator, B2 version, size and ``sha256``: the shape a saved enumeration has, so
  the existing selection path (``membership_api.run_blocks``) adopts it, pinned, with no Unity lookup needed.
* ``placement_blocks`` / ``record_outcome``: the block request the place step runs, and the batch's outcome.

The batch ID doubles as the enumeration ID of its observations. Nothing here creates a candidate.
"""
from __future__ import annotations

import re
from datetime import UTC, datetime

from .locations import upload_storage_bucket, upload_storage_scheme
from .membership import MembershipError, fingerprint, package_folder
from .pins import primary_uri
from .workspace import digest_id, utcnow

BATCH_KIND = "upload_batch"
FILE_KIND = "upload_file"
LANDING_ROOT = "uploads/"
MAX_KEY_LENGTH = 1024
#: B2's largest object (10 TB); a bigger file is refused before a multipart upload is started.
MAX_FILE_BYTES = 10 * 10**12
BATCH_ID = re.compile(r"^upl_[0-9a-f]{32}$")
FILE_ID = re.compile(r"^upf_[0-9a-f]{32}$")
_UNSAFE = re.compile(r"[\x00-\x1f\x7f\\]")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
#: Batch states. open: files are being added; sealed: complete, the workflow is hashing; placing: the place step is
#: running; placed: the package is in the container; failed: the workflow stopped (``error`` says why); aborted.
STATES = ("open", "sealed", "placing", "placed", "failed", "aborted")


def batch_id_for(actor: str, request_key: str) -> str:
    """The batch ID of one create request: the same caller and request key give the same batch. Pure."""
    return "upl_" + digest_id("upload-batch", actor, request_key)


def file_id_for(batch_id: str, relative_path: str) -> str:
    """The file ID of one path inside a batch: re-adding the same path finds the same row (resume). Pure."""
    return "upf_" + digest_id("upload-file", batch_id, relative_path)


def landing_prefix(batch_id: str, created_at: str) -> str:
    """``uploads/<YYYY-MM-DD>/<batch_id>/`` for a batch created at ``created_at`` (UTC ISO time). Pure."""
    day = datetime.fromisoformat(created_at).astimezone(UTC).strftime("%Y-%m-%d")
    return f"{LANDING_ROOT}{day}/{batch_id}/"


def check_relative_path(value) -> str:
    """The file's path inside the batch, exactly as picked, or MembershipError 422 ``invalid_path``. Pure.

    Refused, never rewritten: empty, a leading '/', an empty, '.' or '..' segment, a backslash, NUL, CR, LF or any other
    control character, or surrounding spaces. The full key length is checked by ``object_key``.
    """
    if not isinstance(value, str) or not value or value != value.strip() or value.startswith("/") \
            or _UNSAFE.search(value) or any(part in ("", ".", "..") for part in value.split("/")):
        raise MembershipError("invalid_path", "A file path must be relative, with no empty, '.' or '..' part, no "
                              "backslash and no control character", 422, path=value)
    return value


def object_key(prefix: str, relative_path: str) -> str:
    """The B2 key of one file: the batch's landing prefix plus its path; refused over 1024 characters (UTF-8). Pure."""
    key = prefix + check_relative_path(relative_path)
    if len(key.encode("utf-8")) > MAX_KEY_LENGTH:
        raise MembershipError("path_too_long", f"The file's key would be longer than {MAX_KEY_LENGTH} bytes", 422,
                              path=relative_path)
    return key


class UploadStore:
    """Upload batch and file records in Container Studio's working database (``cs_meta``, ``cs_occurrence``)."""

    def __init__(self, workspace):
        self.ws = workspace

    # -- batches ---------------------------------------------------------------------------------------------------

    def batch(self, batch_id: str) -> dict:
        """One batch row, or MembershipError 404 ``batch_not_found``."""
        row = self.ws._read("cs_meta", batch_id) if isinstance(batch_id, str) and BATCH_ID.match(batch_id) else None
        if not row or row.get("kind") != BATCH_KIND:
            raise MembershipError("batch_not_found", "Unknown upload batch", 404)
        return self.ws._strip(row) if hasattr(self.ws, "_strip") else row

    def _save(self, row: dict) -> dict:
        row = row | {"updated_at": utcnow()}
        self.ws._write("cs_meta", row["unit_id"], row)
        return row

    def create_batch(self, request: dict, *, actor: str, principal: str = "", package_types=None) -> dict:
        """Record Matt's upload batch with its placement chosen up front; nothing is uploaded or placed yet.

        Inputs: ``request`` ``{request_key, container_id | container_label, package_type, package_label}``; ``actor``
        and ``principal`` are the signed-in caller's (the host checks he is Matt before calling); ``package_types`` is a
        ``package_types.PackageTypes`` over the format registry. Output: the batch row (``batch_id``,
        ``landing_prefix`` ``uploads/<date>/<batch_id>/``, ``state`` open). Refuses (MembershipError): a missing or
        reused request key, both or neither container fields, an unknown or not-created container (404), a container or
        package name the name guard refuses or another record already has (422/409), a package type the registry does
        not know (422). The same request key with the same request returns the same batch.
        """
        key = request.get("request_key")
        if not isinstance(key, str) or not key.strip() or len(key) > 256 or not actor:
            raise MembershipError("invalid_command", "Request key and a signed-in caller are required", 422)
        allowed = {"request_key", "container_id", "container_label", "package_type", "package_label"}
        if set(request) - allowed:
            raise MembershipError("invalid_command", "Unknown fields: " + ", ".join(sorted(set(request) - allowed)), 422)
        bid = batch_id_for(actor, key)
        digest = fingerprint({k: request.get(k) for k in sorted(allowed)})
        old = self.ws._read("cs_meta", bid)
        if old:
            if old.get("fingerprint") != digest:
                raise MembershipError("idempotency_key_reused", "This request key already names another batch")
            return self.ws._strip(old) if hasattr(self.ws, "_strip") else old
        container_id, label = request.get("container_id"), request.get("container_label")
        if bool(container_id) == bool(label):
            raise MembershipError("invalid_command", "Name an existing container_id or a new container_label, not both",
                                  422)
        from .naming import check_name, check_unique
        if container_id:
            if not isinstance(container_id, str) or not self.ws.get_created_container(container_id):
                raise MembershipError("container_not_found", "Unknown container", 404, container_id=container_id)
        else:
            check_name(label, "container")
            check_unique(self.ws, label, "container", kind="container")
        name = package_folder(request.get("package_label"))
        if not name:
            raise MembershipError("invalid_package_name", "Name the package (its folder takes the same name)", 422)
        check_unique(self.ws, name, "package", kind="package")
        chosen = package_types.resolve(request.get("package_type")) if package_types is not None else None
        if not chosen:
            raise MembershipError("unknown_package_type", "Pick a package type from GET /api/package-types", 422,
                                  package_type=request.get("package_type"))
        now = utcnow()
        row = {"unit_id": bid, "batch_id": bid, "kind": BATCH_KIND, "fingerprint": digest, "state": "open",
               "created_at": now, "created_by": actor, "created_principal": principal or "",
               "storage_scheme": upload_storage_scheme(), "bucket": upload_storage_bucket(),
               "landing_prefix": landing_prefix(bid, now),
               "container_id": container_id or None, "container_label": label or None,
               "package_type": chosen, "package_label": name, "attempt": 0,
               "workflow_id": None, "outcome": None, "error": None}
        return self._save(row)

    # -- files -----------------------------------------------------------------------------------------------------

    def _open_batch(self, batch_id: str) -> dict:
        batch = self.batch(batch_id)
        if batch["state"] != "open":
            raise MembershipError("batch_closed", f"This batch is {batch['state']}; files can no longer change", 409)
        return batch

    def file(self, batch_id: str, file_id: str) -> dict:
        """One file row of a batch, or MembershipError 404 ``file_not_found``."""
        row = self.ws._read("cs_meta", file_id) if isinstance(file_id, str) and FILE_ID.match(file_id) else None
        if not row or row.get("kind") != FILE_KIND or row.get("batch_id") != batch_id:
            raise MembershipError("file_not_found", "Unknown file in this batch", 404)
        return self.ws._strip(row) if hasattr(self.ws, "_strip") else row

    def plan_file(self, batch_id: str, *, relative_path, size, content_type) -> dict:
        """Check one file before its multipart upload is started; return its key and any existing row (resume).

        Output: ``{batch, file_id, key, existing}``; ``existing`` is the stored row when the same path was added before
        (the host returns its upload instead of starting another). Refuses: a closed batch (409), a bad path (422), a
        size that is not a whole number from 0 to 10 TB (422), the same path with a different size (409).
        """
        batch = self._open_batch(batch_id)
        if type(size) is not int or size < 0 or size > MAX_FILE_BYTES:
            raise MembershipError("invalid_size", "size must be a whole number of bytes from 0 to 10 TB", 422)
        if content_type is not None and (not isinstance(content_type, str) or len(content_type) > 255
                                         or _UNSAFE.search(content_type)):
            raise MembershipError("invalid_content_type", "content_type must be a short plain string", 422)
        key = object_key(batch["landing_prefix"], relative_path)
        fid = file_id_for(batch_id, relative_path)
        existing = self.ws._read("cs_meta", fid)
        if existing and existing.get("size") != size:
            raise MembershipError("path_taken", "This path is already in the batch with another size", 409,
                                  file_id=fid)
        return {"batch": batch, "file_id": fid, "key": key, "existing": existing}

    def add_file(self, batch_id: str, *, relative_path: str, size: int, content_type: str | None, key: str,
                 upload_id: str | None, part_size: int, part_count: int, version_id: str | None = None) -> dict:
        """Record one file whose upload the host has started (``upload_id``) or, for an empty file, already written
        (``version_id``, state complete). Output: the row."""
        fid = file_id_for(batch_id, relative_path)
        row = {"unit_id": fid, "file_id": fid, "kind": FILE_KIND, "batch_id": batch_id, "relative_path": relative_path,
               "key": key, "size": size, "content_type": content_type, "upload_id": upload_id,
               "part_size": part_size, "part_count": part_count, "created_at": utcnow(),
               "state": "complete" if version_id else "uploading", "version_id": version_id, "etag": None,
               "sha256": None}
        return self._save(row)

    def complete_file(self, batch_id: str, file_id: str, *, version_id: str, etag: str | None, size: int) -> dict:
        """Mark a file complete with the B2 version CompleteMultipartUpload gave; refuses a size other than declared."""
        self._open_batch(batch_id)
        row = self.file(batch_id, file_id)
        if row["state"] == "complete":
            return row
        if row["state"] != "uploading":
            raise MembershipError("file_closed", f"This file is {row['state']}", 409)
        if size != row["size"]:
            raise MembershipError("size_mismatch", f"B2 holds {size} bytes; {row['size']} were declared", 409)
        if not version_id or version_id == "null":
            raise MembershipError("no_version", "B2 returned no object version; the bucket must keep versions", 502)
        return self._save(row | {"state": "complete", "version_id": version_id, "etag": etag,
                                 "completed_at": utcnow()})

    def abort_file(self, batch_id: str, file_id: str) -> dict:
        """Mark a file aborted (its multipart upload was aborted); a complete file cannot be aborted (409)."""
        self._open_batch(batch_id)
        row = self.file(batch_id, file_id)
        if row["state"] == "complete":
            raise MembershipError("file_complete", "This file is already uploaded; it stays in the batch", 409)
        return self._save(row | {"state": "aborted", "aborted_at": utcnow()})

    def files(self, batch_id: str, *, after: str = "", limit: int = 500, state: str | None = None,
              unhashed: bool = False) -> list[dict]:
        """A page of a batch's file rows ordered by file ID (read-only); ``unhashed`` leaves out rows with a sha256."""
        query = ("SELECT * FROM cs_meta WHERE kind = $kind AND batch_id = $batch AND unit_id > $after "
                 + ("AND state = $state " if state else "") + ("AND !sha256 " if unhashed else "")
                 + "ORDER BY unit_id LIMIT $limit;")
        rows = self.ws._query(query, {"kind": FILE_KIND, "batch": batch_id, "after": after, "state": state,
                                      "limit": limit}) or []
        return [self.ws._strip(r) if hasattr(self.ws, "_strip") else r for r in rows]

    def counts(self, batch_id: str) -> dict:
        """How many files and bytes the batch holds in each state (read-only)."""
        out: dict[str, dict] = {}
        after = ""
        while True:
            page = self.files(batch_id, after=after, limit=1000)
            for row in page:
                slot = out.setdefault(row["state"], {"files": 0, "bytes": 0, "hashed": 0})
                slot["files"] += 1
                slot["bytes"] += int(row.get("size") or 0)
                slot["hashed"] += 1 if row.get("sha256") else 0
            if len(page) < 1000:
                return out
            after = page[-1]["unit_id"]

    # -- seal, hash, place -----------------------------------------------------------------------------------------

    def seal(self, batch_id: str, *, actor: str, workflow_id: str) -> dict:
        """Close the batch for the workflow: every file complete or aborted, at least one complete (else 409).

        A batch already sealed, or failed and being started again, keeps its files and returns with ``attempt`` raised
        by one (the place step's request keys are derived from it). A placed batch is returned as it is.
        """
        batch = self.batch(batch_id)
        if batch["created_by"] != actor:
            raise MembershipError("not_your_batch", "Only the person who created the batch can complete it", 403)
        if batch["state"] in ("placed", "sealed", "placing"):
            return batch
        if batch["state"] == "aborted":
            raise MembershipError("batch_closed", "This batch was aborted", 409)
        counts = self.counts(batch_id)
        if counts.get("uploading"):
            raise MembershipError("files_incomplete", f"{counts['uploading']['files']} file(s) are still uploading; "
                                  "finish or abort them first", 409, uploading=counts["uploading"]["files"])
        if not counts.get("complete"):
            raise MembershipError("empty_batch", "The batch has no uploaded file", 409)
        return self._save(batch | {"state": "sealed", "sealed_at": utcnow(), "workflow_id": workflow_id,
                                   "attempt": int(batch.get("attempt") or 0) + 1, "error": None})

    def abort_batch(self, batch_id: str, *, actor: str) -> dict:
        """Close an open batch without placing it. Its uploaded objects stay in B2 under the landing prefix."""
        batch = self._open_batch(batch_id)
        if batch["created_by"] != actor:
            raise MembershipError("not_your_batch", "Only the person who created the batch can abort it", 403)
        return self._save(batch | {"state": "aborted", "aborted_at": utcnow()})

    def files_page(self, batch_id: str, *, after: str = "", limit: int = 100) -> dict:
        """The workflow's page of complete files still to hash: ``{files: [{file_id, bucket, key, version_id, size}],
        next}``.

        A file whose sha256 is already recorded (an earlier attempt hashed it) is left out, so a retry hashes only what
        is missing. References only (no names beyond the key); ``next`` is the cursor for the next page or None.
        Refuses a batch that is not sealed (409): the workflow hashes only a closed batch.
        """
        batch = self.batch(batch_id)
        if batch["state"] not in ("sealed", "placing"):
            raise MembershipError("batch_not_sealed", f"This batch is {batch['state']}, not sealed", 409)
        if not 1 <= limit <= 500:
            raise MembershipError("invalid_page_size", "Page size must be 1-500", 422)
        rows = self.files(batch_id, after=after, limit=limit + 1, state="complete", unhashed=True)
        page = rows[:limit]
        return {"batch_id": batch_id,
                "files": [{"file_id": r["file_id"], "bucket": batch["bucket"], "key": r["key"],
                           "version_id": r["version_id"], "size": r["size"]} for r in page],
                "next": page[-1]["file_id"] if len(rows) > limit else None}

    def record_hashes(self, batch_id: str, hashes: list[dict]) -> dict:
        """Record the original-file SHA-256 of each hashed file and save it as one observation.

        Input: ``[{file_id, sha256, size, version_id}]`` from the workflow's hash Activity (it streamed the exact B2
        version). Each must match its row's version and size, else MembershipError 409 ``hash_mismatch`` and nothing of
        that call is written. Output: ``{recorded, already}``. Effects: the file row gains ``sha256``; one
        ``cs_occurrence`` row per file (enumeration ID = batch ID, ``b2://`` locator, version, size, ``sha256``). A file
        already recorded with the same hash is skipped; a different hash for it is refused.
        """
        batch = self.batch(batch_id)
        if batch["state"] not in ("sealed", "placing"):
            raise MembershipError("batch_not_sealed", f"This batch is {batch['state']}, not sealed", 409)
        planned, already = [], 0
        for item in hashes:
            row = self.file(batch_id, item.get("file_id"))
            digest = item.get("sha256")
            if (row["state"] != "complete" or not isinstance(digest, str) or not _SHA256.match(digest)
                    or item.get("size") != row["size"] or item.get("version_id") != row["version_id"]):
                raise MembershipError("hash_mismatch", "A hash does not match its uploaded file's version and size",
                                      409, file_id=row["file_id"])
            if row.get("sha256"):
                if row["sha256"] != digest:
                    raise MembershipError("hash_mismatch", "This file already has a different recorded hash", 409,
                                          file_id=row["file_id"])
                already += 1
                continue
            planned.append((row, digest))
        observations = []
        for row, digest in planned:
            # Older batches predate the saved scheme and retain their original URI convention.
            uri = primary_uri(batch["bucket"], row["key"], scheme=batch.get("storage_scheme"))
            oid = digest_id("upload-observation", batch_id, row["file_id"])
            meta = {"sha256": digest, "hash_basis": "b2_version_stream_sha256", "upload_batch_id": batch_id,
                    "upload_file_id": row["file_id"], "content_type": row.get("content_type"),
                    "b2_etag": row.get("etag"), "uploaded_by": batch["created_by"]}
            observations.append((oid, {
                "unit_id": oid, "enumeration_id": batch_id, "container_id": None, "package_id": None, "uri": uri,
                "path": row["relative_path"], "role": "support", "kind": "file", "selectable": True,
                "payload": {"uri": uri, "path": row["relative_path"], "kind": "file", "size": row["size"],
                            "version_id": row["version_id"], "sha256": digest, "metadata": meta}}))
        if observations:
            self.ws._write_many("cs_occurrence", observations)
        for row, digest in planned:
            self._save(row | {"sha256": digest, "hashed_at": utcnow(),
                              "observation_id": digest_id("upload-observation", batch_id, row["file_id"])})
        return {"recorded": len(planned), "already": already}

    def placement_blocks(self, batch_id: str) -> tuple[dict, dict]:
        """The batch and the block request the place step runs (``membership_api.run_blocks``).

        Refuses (409 ``not_hashed``) while any complete file has no recorded hash: nothing is adopted without the
        original-file hash. The container block is the existing container at its current revision, or a new one with
        the name Matt typed; the one selection block is every hashed file of the batch, named and typed as he chose.
        """
        batch = self.batch(batch_id)
        if batch["state"] not in ("sealed", "placing"):
            raise MembershipError("batch_not_sealed", f"This batch is {batch['state']}, not sealed", 409)
        counts = self.counts(batch_id).get("complete") or {}
        if not counts.get("files") or counts.get("hashed") != counts.get("files"):
            raise MembershipError("not_hashed", f"{counts.get('files', 0) - counts.get('hashed', 0)} uploaded file(s) "
                                  "have no recorded hash yet", 409)
        if batch.get("container_id"):
            head = self.ws.get_created_container(batch["container_id"])
            if not head:
                raise MembershipError("container_not_found", "The chosen container no longer exists", 404)
            container = {"block": "container", "mode": "existing", "container_id": batch["container_id"],
                         "expected_membership_revision": head["membership_revision"]}
        else:
            container = {"block": "container", "mode": "create", "label": batch["container_label"]}
        selection = {"block": "selection", "label": batch["package_label"], "package_format": batch["package_type"],
                     "enumeration_id": batch_id, "exclude_member_ids": []}
        return batch, {"blocks": [container, selection]}

    def note(self, batch_id: str, **fields) -> dict:
        """Record fields on the batch without changing its state (the Unity index refresh's summary)."""
        return self._save(self.batch(batch_id) | fields)

    def mark(self, batch_id: str, state: str, **fields) -> dict:
        """Set the batch's state (one of ``STATES``) with its outcome or error."""
        if state not in STATES:
            raise ValueError(f"unknown batch state {state}")
        batch = self.batch(batch_id)
        if batch["state"] == "placed" and state != "placed":
            # A placed batch stays placed: a late failure report (a lost Activity answer) never hides the package.
            raise MembershipError("batch_placed", "This batch is already placed", 409,
                                  outcome=batch.get("outcome"))
        return self._save(batch | {"state": state} | fields)


__all__ = [
    "BATCH_KIND",
    "FILE_KIND",
    "LANDING_ROOT",
    "MAX_FILE_BYTES",
    "UploadStore",
    "batch_id_for",
    "check_relative_path",
    "file_id_for",
    "landing_prefix",
    "object_key",
]
