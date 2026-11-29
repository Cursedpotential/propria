"""One journaled B2 upload to a checked absent key, for trusted broker callers."""

import base64
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException, HTTPSConnection
import json
import os
import re
import ssl
import stat
from typing import BinaryIO, Callable, ContextManager, Protocol
from urllib.parse import quote, unquote, urlencode, urlsplit

from holdings_access import AccessError, Occurrence, Root, open_b2_version, open_occurrence, verify_exact_media
from holdings_operation_client import (
    CompletionReceipt, HoldingsOperationClient, HoldingsOperationError, HoldingsOperationUncertain, _completion_digest,
)


_AUTH_ORIGIN = "https://api.backblazeb2.com"
_API = "/b2api/v4"
_UPLOAD_PATH = f"{_API}/b2_upload_file"
_SINGLE_UPLOAD_BYTES = 5_000_000_000
_JSON_BYTES = 1024 * 1024
_CHUNK = 1024 * 1024
_TIMEOUT = 30
_STEP = "write_one"
_EFFECT = "b2_put_new_version"
_CONDITION = "checked_before_effect"
_REQUIRED_CAPABILITIES = frozenset({"listFiles", "readFiles", "writeFiles"})
_WRITER_CAPABILITIES = _REQUIRED_CAPABILITIES | {"listBuckets", "deleteFiles"}
_SHA256 = re.compile(r"[0-9a-f]{64}")
_NATIVE_ID = re.compile(r"[A-Za-z0-9_.-]{1,1024}")
_HEADER_TOKEN = re.compile(r"[!-~]{1,4096}")


@dataclass(frozen=True)
class B2PutBinding:
    """An admitted journal root and its verified physical credential mapping."""

    root: Root
    bucket_name: str
    bucket_id: str
    locator_prefix: str
    writer_capabilities: frozenset[str]
    application_key_id: str = field(repr=False)
    application_key: str = field(repr=False)


@dataclass(frozen=True, repr=False)
class B2PutEvidence:
    """Redacted request and actual response fields, keyed by journal attempt and phase."""

    operation_id: str
    attempt_id: str
    phase: str
    root: Root
    bucket_id: str
    request_key: str
    provider_call: str
    status_code: int
    observed_at: str
    response: tuple[tuple[str, str | int], ...]
    request_size: int | None = None
    request_sha1: str | None = None
    prepared_sha256: str | None = None
    grant_reference: str | None = None
    candidate_reference: str | None = None
    requested_file_id: str | None = None
    verified_size: int | None = None
    verified_sha256: str | None = None


class B2PutEvidenceStore(Protocol):
    """Persist immutable phase records, discoverable by admitted operation and attempt."""

    def record(self, evidence: B2PutEvidence) -> str: ...

    def read(self, reference: str) -> B2PutEvidence: ...

    def find(self, operation_id: str, attempt_id: str, phase: str) -> tuple[str, B2PutEvidence] | None: ...


@dataclass(frozen=True, repr=False)
class StoredB2PutOutcome:
    """An already applied operation confirmed by journal and evidence readback."""

    operation: dict
    event: dict


class StoredB2PutRejection(AccessError):
    """A prior destination conflict confirmed from the journal and its evidence."""

    def __init__(self, operation: dict):
        super().__init__("conflict")
        self.operation = operation
        self.operation_id = operation["operation_id"]


class B2PutReplayCleanupError(AccessError):
    """Spool cleanup failed after an earlier terminal outcome was verified."""

    def __init__(self, outcome: StoredB2PutOutcome | StoredB2PutRejection):
        super().__init__("spool_cleanup_failed")
        self.operation_id = outcome.operation["operation_id"]
        self.outcome = outcome


class HoldingsB2PutUncertain(HoldingsOperationUncertain):
    """Reconcile the journal and the provider before considering any further effect."""

    def __init__(
        self, operation_id, reason, *, upload_attempted_here, native_file_id=None,
        native_file_id_verified=False, event=None,
    ):
        super().__init__("status", operation_id)
        self.reason = reason
        self.upload_attempted_here = upload_attempted_here
        self.native_file_id = native_file_id
        self.native_file_id_verified = native_file_id_verified
        self.event = event


def _matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _key_parts(key):
    if not isinstance(key, str):
        raise AccessError("invalid_path")
    try:
        size = len(key.encode("utf-8"))
    except UnicodeError:
        raise AccessError("invalid_path") from None
    parts = key.split("/")
    if size > 1024 or len(parts) > 32 or any(not part or part in (".", "..") for part in parts):
        raise AccessError("invalid_path")
    if any(ord(char) < 32 or ord(char) == 127 or char == "\\" for char in key):
        raise AccessError("invalid_path")
    return parts


def _validate_binding(binding, locator):
    if not isinstance(binding, B2PutBinding) or not isinstance(binding.root, Root) or binding.root.provider != "b2":
        raise AccessError("unsupported_capability")
    if (
        not _matches(_NATIVE_ID, binding.bucket_id) or not isinstance(binding.bucket_name, str)
        or not binding.bucket_name or not isinstance(binding.locator_prefix, str)
        or not isinstance(binding.writer_capabilities, frozenset)
        or not _REQUIRED_CAPABILITIES <= binding.writer_capabilities <= _WRITER_CAPABILITIES
        or not _matches(_HEADER_TOKEN, binding.application_key_id) or ":" in binding.application_key_id
        or not _matches(_HEADER_TOKEN, binding.application_key)
    ):
        raise AccessError("forbidden")
    _key_parts(locator)
    if binding.locator_prefix:
        # A nested root cannot authorize the ancestor checks required here.
        raise AccessError("unsupported_capability")


def _validate_spool(prepared):
    try:
        info = os.fstat(prepared.fileno())
        if (
            not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077
            or info.st_nlink != 0 or info.st_size != 0 or prepared.tell() != 0
        ):
            raise AccessError("invalid_request")
    except (OSError, ValueError, AttributeError):
        raise AccessError("retryable_io") from None


def _prepare(source: BinaryIO, prepared: BinaryIO, maximum: int) -> tuple[int, str, str]:
    """Consume a complete ingress body once and rewind its owned spool."""
    sha256 = hashlib.sha256()
    sha1 = hashlib.sha1(usedforsecurity=False)
    count = 0
    try:
        while True:
            limit = min(_CHUNK, maximum - count + 1)
            chunk = source.read(limit)
            if not isinstance(chunk, bytes) or len(chunk) > limit:
                raise AccessError("invalid_request")
            if not chunk:
                break
            if len(chunk) > maximum - count:
                raise AccessError("upload_too_large")
            sha256.update(chunk)
            sha1.update(chunk)
            if prepared.write(chunk) != len(chunk):
                raise AccessError("retryable_io")
            count += len(chunk)
        prepared.flush()
        if os.fstat(prepared.fileno()).st_size != count:
            raise AccessError("retryable_io")
        prepared.seek(0)
    except (OSError, ValueError, TypeError):
        raise AccessError("retryable_io") from None
    return count, sha256.hexdigest(), sha1.hexdigest()


def _url(value, *, upload=False):
    try:
        if not isinstance(value, str) or any(ord(char) <= 32 or ord(char) == 127 for char in value):
            raise ValueError
        url = urlsplit(value)
        hostname = url.hostname or ""
        if (
            url.scheme != "https" or url.username is not None or url.password is not None
            or url.port not in (None, 443) or url.fragment
        ):
            raise ValueError
        if upload:
            if not hostname.endswith((".backblaze.com", ".backblazeb2.com")) or (
                url.path != _UPLOAD_PATH and not url.path.startswith(_UPLOAD_PATH + "/")
            ):
                raise ValueError
        elif not hostname.endswith(".backblazeb2.com") or url.path not in ("", "/") or url.query:
            raise ValueError
    except ValueError:
        raise AccessError("unavailable") from None
    return url


def _json_object(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError
        output[key] = value
    return output


def _request_json(url, target, authorization, *, prepared=None, length=None, sha1=None, locator=None):
    """Make one direct HTTPS exchange. Upload callers supply a fixed-length binary body."""
    headers = {"Authorization": authorization, "Accept": "application/json", "Accept-Encoding": "identity"}
    method = "GET"
    if prepared is not None:
        method = "POST"
        headers.update({
            "Content-Type": "application/octet-stream",
            "Content-Length": str(length),
            "X-Bz-File-Name": quote(locator, safe=""),
            "X-Bz-Content-Sha1": sha1,
        })
    connection = None
    try:
        connection = HTTPSConnection(url.hostname, timeout=_TIMEOUT, context=ssl.create_default_context())
        connection.request(method, target, body=prepared, headers=headers, encode_chunked=False)
        with connection.getresponse() as response:
            if response.status != 200 or response.headers.get_content_type() != "application/json":
                raise AccessError("unavailable")
            raw = response.read(_JSON_BYTES + 1)
            if len(raw) > _JSON_BYTES or (response.length is not None and response.length != 0):
                raise AccessError("unavailable")
        payload = json.loads(raw.decode("utf-8"), object_pairs_hook=_json_object)
        if not isinstance(payload, dict):
            raise AccessError("unavailable")
        return payload
    except (HTTPException, OSError, ValueError, RecursionError):
        raise AccessError("retryable_io") from None
    finally:
        if connection is not None:
            try:
                connection.close()
            except OSError:
                # Closing a transport after its complete response must not erase the receipt.
                pass


def _authorize(binding):
    basic = base64.b64encode(f"{binding.application_key_id}:{binding.application_key}".encode("ascii")).decode("ascii")
    grant = _request_json(_url(_AUTH_ORIGIN), f"{_API}/b2_authorize_account", "Basic " + basic)
    try:
        api = grant["apiInfo"]["storageApi"]
        allowed = api["allowed"]
        buckets = [(item["id"], item["name"]) for item in allowed["buckets"]]
        capabilities = set(allowed["capabilities"])
        prefix = allowed["namePrefix"]
        if buckets != [(binding.bucket_id, binding.bucket_name)] or capabilities != binding.writer_capabilities:
            raise AccessError("forbidden")
        if prefix not in (None, ""):
            raise AccessError("unsupported_capability")
        if not _matches(_HEADER_TOKEN, grant["authorizationToken"]) or not _matches(_NATIVE_ID, grant["accountId"]):
            raise AccessError("unavailable")
        grant_response = (
            ("accountId", grant["accountId"]), ("authorizedBucketId", buckets[0][0]),
            ("authorizedBucketName", buckets[0][1]),
            ("authorizedCapabilities", ",".join(sorted(capabilities))),
        )
        return _url(api["apiUrl"]), _url(api["downloadUrl"]), grant["authorizationToken"], grant_response
    except (KeyError, TypeError):
        raise AccessError("unavailable") from None


def _upload_url(api, token, bucket_id):
    query = urlencode({"bucketId": bucket_id})
    ticket = _request_json(api, f"{_API}/b2_get_upload_url?{query}", token)
    if ticket.get("bucketId") != bucket_id or not _matches(_HEADER_TOKEN, ticket.get("authorizationToken")):
        raise AccessError("unavailable")
    return _url(ticket.get("uploadUrl"), upload=True), ticket["authorizationToken"]


def _first_visible(api, token, bucket_id, prefix):
    query = urlencode({"bucketId": bucket_id, "startFileName": prefix, "prefix": prefix, "maxFileCount": 1})
    page = _request_json(api, f"{_API}/b2_list_file_names?{query}", token)
    files = page.get("files")
    if not isinstance(files, list) or len(files) > 1 or "nextFileName" not in page:
        raise AccessError("unavailable")
    if not files:
        if page["nextFileName"] is not None:
            raise AccessError("unavailable")
        return None
    entry = files[0]
    if (
        not isinstance(entry, dict) or entry.get("bucketId") != bucket_id or entry.get("action") != "upload"
        or not isinstance(entry.get("fileName"), str) or not entry["fileName"].startswith(prefix)
        or not _matches(_NATIVE_ID, entry.get("fileId"))
    ):
        raise AccessError("unavailable")
    return entry


def _destination_collision(api, token, bucket_id, locator):
    parts = locator.split("/")
    for depth in range(1, len(parts)):
        ancestor = "/".join(parts[:depth])
        entry = _first_visible(api, token, bucket_id, ancestor)
        if entry is not None and entry["fileName"] == ancestor:
            return ancestor, entry
    if len(locator.encode("utf-8")) < 1024:
        prefix = locator + "/"
        child = _first_visible(api, token, bucket_id, prefix)
        if child is not None:
            return prefix, child
    current = _first_visible(api, token, bucket_id, locator)
    if current is not None and current["fileName"] == locator:
        return locator, current
    return None


def _put_intent(binding, client_operation_id, locator, length, sha256):
    return {
        "contract_version": "holdings-operation-v1", "client_operation_id": client_operation_id,
        "action": "put", "recursive": False,
        "destination": {
            "provider": "b2", "account": binding.root.account, "root": binding.root.root,
            "locator": locator, "expected": {"state": "absent"},
        },
        "payload": {"sha256": sha256, "size": length},
        "steps": [{
            "step_id": _STEP, "effect_mode": _EFFECT, "target": "destination",
            "required_conditional_strength": _CONDITION, "coverage_scope": "single_object",
            "expected_members": 1,
        }],
    }


def _uploaded_version(reply, binding, account_id, locator, length, sha1):
    file_id = reply.get("fileId")
    size = reply.get("contentLength")
    if (
        reply.get("bucketId") != binding.bucket_id or reply.get("accountId") != account_id
        or reply.get("fileName") != locator or reply.get("action") != "upload"
        or not _matches(_NATIVE_ID, file_id) or reply.get("contentSha1") != sha1
        or not (type(size) is int and size == length or isinstance(size, str) and size == str(length))
    ):
        raise AccessError("unavailable")
    return file_id


def _upload_response(reply):
    fields = []
    for name in ("fileId", "fileName", "bucketId", "accountId", "action", "contentLength", "contentSha1"):
        value = reply.get(name)
        if type(value) is int and 0 <= value < 1 << 64:
            fields.append((name, value))
        elif isinstance(value, str) and len(value) <= 1024:
            try:
                size = len(value.encode("utf-8"))
            except UnicodeError:
                continue
            if size <= 1024 and all(ord(character) >= 32 and ord(character) != 127 for character in value):
                fields.append((name, value))
    return tuple(fields)


def _verify_upload(file_id, binding, locator, length, sha256, download, token):
    row = Occurrence(file_id, binding.root, file_id, file_id)
    media = open_occurrence(
        "holdings-b2-put", frozenset({binding.root}), row, file_id,
        lambda occurrence, byte_range: open_b2_version(
            f"https://{download.hostname}", token, occurrence.version, locator, byte_range,
        ),
    )
    actual, count = verify_exact_media(media, length)
    if (actual, count) != (sha256, length):
        raise AccessError("conflict")
    observed = [
        ("fileId", media.body.headers.get("X-Bz-File-Id")),
        ("fileName", unquote(media.body.headers.get("X-Bz-File-Name", ""))),
    ]
    if media.content_length is not None:
        observed.append(("contentLength", media.content_length))
    return tuple(observed), actual, count


def _evidence_reference(store, evidence):
    try:
        reference = store.record(evidence)
        if (
            not _valid_reference(reference) or store.read(reference) != evidence
            or store.find(evidence.operation_id, evidence.attempt_id, evidence.phase) != (reference, evidence)
        ):
            raise ValueError
        return reference
    except Exception:
        raise AccessError("unavailable") from None


def _valid_reference(reference):
    return (
        isinstance(reference, str) and 0 < len(reference.encode("utf-8")) <= 2048
        and not any(char in reference for char in "\0\r\n")
    )


def _read_evidence(store, operation_id, attempt_id, phase, binding, locator):
    reference, evidence = store.find(operation_id, attempt_id, phase)
    if (
        not _valid_reference(reference) or not isinstance(evidence, B2PutEvidence)
        or (evidence.operation_id, evidence.attempt_id, evidence.phase) != (operation_id, attempt_id, phase)
        or evidence.root != binding.root or evidence.bucket_id != binding.bucket_id
        or evidence.request_key != locator or evidence.status_code != 200 or store.read(reference) != evidence
    ):
        raise ValueError
    return reference, evidence


def _stored_outcome(journal, store, reserved, intent, binding, locator, length, sha256, sha1):
    operation_id = reserved["operation_id"]
    try:
        page = journal.status(operation_id, after_sequence=0, limit=1, expected_intent=intent)
        op = page["operation"]
        attempt_id = op.get("attempt_id")
        if (
            op["fingerprint"] != reserved["fingerprint"] or op["scope"] != reserved["scope"]
            or op["revision"] != reserved["revision"] or op.get("effect_state") != "provider_succeeded"
            or not _matches(_SHA256, op.get("completion_digest"))
            or op.get("active_step") != 0 or not attempt_id or op["last_event_sequence"] != 1
            or page["next_after_sequence"] is not None or len(page["events"]) != 1
        ):
            raise ValueError
        progress, = op["steps"]
        coverage = {"scope": "single_object", "expected_members": 1, "verified_members": 1, "complete": True}
        if (
            progress["step_id"] != _STEP or progress["claimed"] is not True or progress["complete"] is not True
            or type(progress["verified_result_count"]) is not int or progress["verified_result_count"] != 1
            or not _matches(_SHA256, progress.get("last_checkpoint_digest"))
            or json.dumps(progress["coverage"], sort_keys=True) != json.dumps(coverage, sort_keys=True)
        ):
            raise ValueError
        grant_ref, grant = _read_evidence(store, operation_id, attempt_id, "upload_grant", binding, locator)
        candidate_ref, candidate = _read_evidence(store, operation_id, attempt_id, "upload_candidate", binding, locator)
        read_ref, read = _read_evidence(store, operation_id, attempt_id, "upload_exact_read", binding, locator)
        authorization = dict(grant.response)
        account_id = authorization.get("accountId")
        if (
            grant.provider_call != "b2_authorize_account" or len(authorization) != len(grant.response)
            or not _matches(_NATIVE_ID, account_id)
            or authorization.get("authorizedBucketId") != binding.bucket_id
            or authorization.get("authorizedBucketName") != binding.bucket_name
            or authorization.get("authorizedCapabilities") != ",".join(sorted(binding.writer_capabilities))
        ):
            raise ValueError
        response = dict(candidate.response)
        if (
            candidate.provider_call != "b2_upload_file" or len(response) != len(candidate.response)
            or candidate.grant_reference != grant_ref
            or type(candidate.request_size) is not int or candidate.request_size != length
            or candidate.request_sha1 != sha1 or candidate.prepared_sha256 != sha256
        ):
            raise ValueError
        file_id = _uploaded_version(response, binding, account_id, locator, length, sha1)
        headers = dict(read.response)
        if (
            read.provider_call != "b2_download_file_by_id" or read.candidate_reference != candidate_ref
            or len(headers) != len(read.response) or read.requested_file_id != file_id
            or type(read.verified_size) is not int or read.verified_size != length or read.verified_sha256 != sha256
            or headers.get("fileId") != file_id or headers.get("fileName") != locator
            or ("contentLength" in headers and (
                type(headers["contentLength"]) is not int or headers["contentLength"] != length
            ))
        ):
            raise ValueError
        event = page["events"][0]["event"]
        stored = datetime.fromisoformat(read.observed_at)
        if stored.utcoffset() is None or read.observed_at != stored.isoformat():
            raise ValueError
        # The journal's Go encoder writes UTC and trims fractional trailing zeros.
        observed_at = stored.astimezone(timezone.utc).isoformat(timespec="microseconds")[:-6].rstrip("0").rstrip(".") + "Z"
        expected = _verified_event(binding, locator, file_id, length, sha256, observed_at, read_ref)
        if json.dumps(event, sort_keys=True, allow_nan=False) != json.dumps(expected, sort_keys=True, allow_nan=False):
            raise ValueError
        return StoredB2PutOutcome(op, event)
    except Exception:
        raise HoldingsB2PutUncertain(
            operation_id, "stored_outcome_unconfirmed", upload_attempted_here=False,
        ) from None


def _stored_collision(journal, store, reserved, intent, binding, locator):
    operation_id = reserved["operation_id"]
    try:
        page = journal.status(operation_id, after_sequence=0, limit=1, expected_intent=intent)
        op = page["operation"]
        attempt_id = op.get("attempt_id")
        evidence_ref = op.get("outcome_evidence_ref")
        if (
            op["fingerprint"] != reserved["fingerprint"] or op["scope"] != reserved["scope"]
            or op["revision"] != reserved["revision"] or op["revision"] < 3
            or op.get("effect_state") != "rejected" or op.get("error_code") != "destination_exists"
            or not attempt_id or attempt_id != reserved.get("attempt_id") or op.get("active_step") != 0
            or op["last_event_sequence"] != 0 or page["events"] or page["next_after_sequence"] is not None
            or not _valid_reference(evidence_ref)
        ):
            raise ValueError
        completion = {
            "attempt_id": attempt_id, "step_id": _STEP, "expected_revision": op["revision"] - 1,
            "outcome": "rejected", "error_code": "destination_exists", "evidence_ref": evidence_ref,
            "verified_no_effect": True,
        }
        if op.get("completion_digest") != reserved.get("completion_digest") or (
            op.get("completion_digest") != _completion_digest(completion)
        ):
            raise ValueError
        progress, = op["steps"]
        if (
            progress["step_id"] != _STEP or progress["claimed"] is not True or progress["complete"] is not False
            or type(progress["verified_result_count"]) is not int or progress["verified_result_count"] != 0
            or progress.get("last_checkpoint_digest")
        ):
            raise ValueError

        evidence = store.read(evidence_ref)
        if (
            not isinstance(evidence, B2PutEvidence)
            or (evidence.operation_id, evidence.attempt_id, evidence.phase)
            != (operation_id, attempt_id, "precondition_collision")
            or evidence.root != binding.root or evidence.bucket_id != binding.bucket_id
            or evidence.provider_call != "b2_list_file_names" or evidence.status_code != 200
            or store.find(operation_id, attempt_id, "precondition_collision") != (evidence_ref, evidence)
        ):
            raise ValueError
        item = dict(evidence.response)
        requested, found = evidence.request_key, item.get("fileName")
        if (
            len(item) != len(evidence.response) or item.get("bucketId") != binding.bucket_id
            or item.get("action") != "upload" or not _matches(_NATIVE_ID, item.get("fileId"))
            or not isinstance(requested, str) or not isinstance(found, str)
        ):
            raise ValueError
        if requested == locator + "/":
            matches_collision = found.startswith(requested)
        else:
            matches_collision = found == requested and (requested == locator or locator.startswith(requested + "/"))
        if not matches_collision:
            raise ValueError
        return StoredB2PutRejection(op)
    except Exception:
        raise HoldingsB2PutUncertain(
            operation_id, "stored_rejection_unconfirmed", upload_attempted_here=False,
        ) from None


def _mark_uncertain(journal, operation_id, reference, reason, *, attempted, native_file_id=None, verified=False):
    try:
        journal.complete(operation_id, outcome="uncertain", error_code=reason, **reference)
    except Exception:
        pass
    raise HoldingsB2PutUncertain(
        operation_id, reason, upload_attempted_here=attempted, native_file_id=native_file_id,
        native_file_id_verified=verified,
    ) from None


def _verified_event(binding, locator, file_id, size, sha256, observed_at, evidence_ref):
    return {
        "sequence": 1, "step_id": _STEP, "effect_mode": _EFFECT, "kind": "present",
        "observed_at": observed_at,
        "after": {
            "provider": "b2", "account": binding.root.account, "root": binding.root.root, "locator": locator,
            "native_id": file_id, "version": file_id, "version_source": "b2_file_id", "kind": "file",
            "size": size, "digests": [{
                "algorithm": "sha256", "value": sha256, "scope": "full",
                "source": "b2_download_file_by_id", "verified": True,
            }],
        },
        "provider_receipt": {
            "status_code": 200, "conditional_strength": _CONDITION, "evidence_ref": evidence_ref,
        },
        "verification": {"provider_verified": True},
    }


def put_absent_b2_object(
    journal: HoldingsOperationClient, binding: B2PutBinding, *, client_operation_id: str,
    locator: str, source: BinaryIO, max_upload_bytes: int,
    conditional_strength: str, spool: Callable[[int], ContextManager[BinaryIO]],
    evidence_store: B2PutEvidenceStore,
) -> CompletionReceipt | StoredB2PutOutcome:
    """Perform one claimed absent-key upload and confirm its persisted evidence.

    Trusted broker composition supplies the admitted binding and explicit
    checked_before_effect and max_upload_bytes policies. The caller owns the
    unread ingress stream. It signals EOF only for a complete body and must
    propagate framing and transport failures. The allocator reserves aggregate
    quota for max_upload_bytes before any ingress read, supplies one exclusive
    private unlinked file, and closes it and releases quota on exit. This file
    provides the computed digests and length for the intent and the upload body.
    The evidence store records the scoped grant before upload, the redacted
    candidate before validation and spool close, and the exact read separately.
    These records are discoverable by operation and attempt after restart.
    An exact applied replay returns a stored outcome after matching journal
    status and those records and closing its spool. A verified collision
    replay raises the original conflict with the stored operation identity.
    If cleanup fails after verification, B2PutReplayCleanupError carries the
    known terminal outcome.
    The absence checks observe current-visible keys. Retained B2 versions are
    preserved. B2 can accept a concurrent write after the final check.
    """
    if conditional_strength != _CONDITION:
        raise AccessError("unsupported_capability")
    if (
        type(max_upload_bytes) is not int or not 0 <= max_upload_bytes <= _SINGLE_UPLOAD_BYTES
        or not callable(spool)
        or not callable(getattr(evidence_store, "record", None))
        or not callable(getattr(evidence_store, "read", None))
        or not callable(getattr(evidence_store, "find", None))
    ):
        raise AccessError("invalid_request")
    _validate_binding(binding, locator)

    reference = None
    operation_id = None
    file_id = None
    stored_outcome = None
    stored_rejection = None
    attempted = False
    stage_done = False
    reason = "precondition_unavailable"
    try:
        with spool(max_upload_bytes) as prepared:
            _validate_spool(prepared)
            length, sha256, sha1 = _prepare(source, prepared, max_upload_bytes)
            intent = _put_intent(binding, client_operation_id, locator, length, sha256)
            reserved = journal.reserve(intent)
            operation_id = reserved["operation_id"]
            if reserved["effect_state"] == "provider_succeeded":
                stored_outcome = _stored_outcome(
                    journal, evidence_store, reserved, intent, binding, locator, length, sha256, sha1,
                )
            elif reserved["effect_state"] == "rejected":
                stored_rejection = _stored_collision(journal, evidence_store, reserved, intent, binding, locator)
            elif reserved["effect_state"] != "reserved":
                raise HoldingsB2PutUncertain(operation_id, "existing_operation", upload_attempted_here=False)
            else:
                api, download, token, grant_response = _authorize(binding)
                grant_observed_at = datetime.now(timezone.utc).isoformat()
                account_id = dict(grant_response)["accountId"]
                upload, upload_token = _upload_url(api, token, binding.bucket_id)
                target = upload.path + (f"?{upload.query}" if upload.query else "")
                claim = journal.claim(
                    operation_id, fingerprint=reserved["fingerprint"], expected_revision=reserved["revision"],
                    step_id=_STEP, expected_intent=intent,
                )
                if claim["dispatch_allowed"] is not True:
                    raise HoldingsB2PutUncertain(operation_id, "dispatch_not_granted", upload_attempted_here=False)
                op = claim["operation"]
                reference = {
                    "fingerprint": op["fingerprint"], "attempt_id": op["attempt_id"],
                    "expected_revision": op["revision"], "step_id": _STEP, "expected_intent": intent,
                }
                reason = "upload_grant_evidence_unavailable"
                grant_ref = _evidence_reference(evidence_store, B2PutEvidence(
                    operation_id, reference["attempt_id"], "upload_grant", binding.root, binding.bucket_id,
                    locator, "b2_authorize_account", 200, grant_observed_at, grant_response,
                ))
                reason = "precondition_unavailable"
                collision = _destination_collision(api, token, binding.bucket_id, locator)
                if collision is None:
                    reason = "upload_response_unconfirmed"
                    attempted = True
                    receipt = _request_json(
                        upload, target, upload_token, prepared=prepared, length=length, sha1=sha1, locator=locator,
                    )
                    returned = receipt.get("fileId")
                    file_id = returned if _matches(_NATIVE_ID, returned) else None
                    reason = "upload_candidate_evidence_unavailable"
                    candidate_reference = _evidence_reference(evidence_store, B2PutEvidence(
                        operation_id, reference["attempt_id"], "upload_candidate", binding.root, binding.bucket_id,
                        locator, "b2_upload_file", 200, datetime.now(timezone.utc).isoformat(), _upload_response(receipt),
                        request_size=length, request_sha1=sha1, prepared_sha256=sha256, grant_reference=grant_ref,
                    ))
                    reason = "upload_response_unconfirmed"
                    file_id = _uploaded_version(receipt, binding, account_id, locator, length, sha1)
                    reason = "upload_spool_close_unconfirmed"
            stage_done = True
    except Exception as error:
        if stored_outcome is not None:
            raise B2PutReplayCleanupError(stored_outcome) from None
        if stored_rejection is not None:
            raise B2PutReplayCleanupError(stored_rejection) from None
        if isinstance(error, HoldingsOperationUncertain):
            raise
        if reference is not None:
            _mark_uncertain(journal, operation_id, reference, reason, attempted=attempted, native_file_id=file_id)
        if isinstance(error, (AccessError, HoldingsOperationError)):
            raise
        raise AccessError("retryable_io") from None
    if not stage_done:
        if reference is not None:
            _mark_uncertain(journal, operation_id, reference, reason, attempted=attempted, native_file_id=file_id)
        raise AccessError("retryable_io")
    if stored_outcome is not None:
        return stored_outcome
    if stored_rejection is not None:
        raise stored_rejection

    if collision is not None:
        prefix, item = collision
        try:
            evidence_ref = _evidence_reference(evidence_store, B2PutEvidence(
                operation_id, reference["attempt_id"], "precondition_collision", binding.root, binding.bucket_id,
                prefix, "b2_list_file_names", 200, datetime.now(timezone.utc).isoformat(), _upload_response(item),
            ))
        except Exception:
            _mark_uncertain(journal, operation_id, reference, "collision_evidence_unavailable", attempted=False)
        try:
            journal.complete(
                operation_id, outcome="rejected", verified_no_effect=True, error_code="destination_exists",
                evidence_ref=evidence_ref, **reference,
            )
        except HoldingsOperationUncertain:
            raise
        except Exception:
            raise HoldingsB2PutUncertain(operation_id, "rejection_unconfirmed", upload_attempted_here=False) from None
        raise AccessError("conflict")

    try:
        read_response, actual_sha256, actual_size = _verify_upload(
            file_id, binding, locator, length, sha256, download, token,
        )
    except Exception:
        _mark_uncertain(
            journal, operation_id, reference, "upload_readback_unconfirmed", attempted=True, native_file_id=file_id,
        )
    try:
        observed_at = datetime.now(timezone.utc).isoformat()
        evidence_ref = _evidence_reference(evidence_store, B2PutEvidence(
            operation_id, reference["attempt_id"], "upload_exact_read", binding.root, binding.bucket_id,
            locator, "b2_download_file_by_id", 200, observed_at, read_response, candidate_reference=candidate_reference,
            requested_file_id=file_id, verified_size=actual_size, verified_sha256=actual_sha256,
        ))
    except Exception:
        _mark_uncertain(
            journal, operation_id, reference, "upload_evidence_unavailable", attempted=True,
            native_file_id=file_id, verified=True,
        )

    event = None
    pending = None
    try:
        event = _verified_event(binding, locator, file_id, actual_size, actual_sha256, observed_at, evidence_ref)
        coverage = {"scope": "single_object", "expected_members": 1, "verified_members": 1, "complete": True}
        pending = journal.checkpoint(operation_id, events=[event], coverage=coverage, **reference)
        confirmed = journal.confirm_checkpoint(pending)
        if (
            confirmed["revision"] != pending.operation["revision"] or confirmed["effect_state"] != "in_flight"
            or confirmed.get("active_step") != 0 or confirmed["last_event_sequence"] != 1
            or confirmed.get("attempt_id") != reference["attempt_id"]
        ):
            raise HoldingsB2PutUncertain(
                operation_id, "operation_advanced", upload_attempted_here=True, native_file_id=file_id,
                native_file_id_verified=True, event=event,
            )
        reference["expected_revision"] = confirmed["revision"]
        return journal.complete(operation_id, outcome="applied", **reference)
    except HoldingsOperationUncertain as error:
        if error.pending_checkpoint is None:
            error.pending_checkpoint = pending
        error.native_file_id = file_id
        error.native_file_id_verified = True
        raise
    except Exception:
        raise HoldingsB2PutUncertain(
            operation_id, "verified_effect_not_confirmed_by_journal", upload_attempted_here=True,
            native_file_id=file_id, native_file_id_verified=True, event=event,
        ) from None
