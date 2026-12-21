"""Reopen an authorized, pinned Holdings source through the existing Filestash vault worker."""

from dataclasses import dataclass
import os
import re
import secrets

from app.service.holdings_search import HoldingsSearchError, request_operation
from server import temporal_bridge

MAX_RANGE = 65536


@dataclass
class Pending:
    pin: dict
    offset: int
    length: int
    data: bytes | None = None
    error: str | None = None

    @property
    def content_range(self):
        return f"bytes {self.offset}-{self.offset + self.length - 1}/{self.pin['size']}"


_pending: dict[str, Pending] = {}


async def pinned_source(subject, occurrence_id, observation_id):
    row = await request_operation("metadata", subject=subject, payload={
        "occurrence_id": occurrence_id, "observation_id": observation_id,
    })
    if (not isinstance(row, dict) or row.get("occurrence_id") != occurrence_id
            or row.get("observation_id") != observation_id):
        raise HoldingsSearchError(502, "holdings_upstream_error")
    binding = row.get("read_binding")
    if not isinstance(binding, dict):
        raise HoldingsSearchError(503, "unavailable")
    if binding.get("reason") in ("missing_root_binding", "missing_filestash_mount", "missing_filestash_read_profile"):
        raise HoldingsSearchError(501, "unsupported_capability")
    if binding.get("reason") in ("missing_locator", "locator_outside_root", "invalid_locator"):
        raise HoldingsSearchError(503, "incomplete_index")
    profile = binding.get("profile")
    if not isinstance(profile, str) or not profile:
        raise HoldingsSearchError(503, "unavailable")
    key = binding.get("key")
    file_id, revision, size = row.get("native_id"), row.get("native_version"), row.get("size")
    digests = {
        d["value"].lower() for d in (row.get("digests") or ())
        if isinstance(d, dict) and d.get("algorithm") == "sha256" and d.get("scope") == "full"
        and isinstance(d.get("value"), str) and re.fullmatch("[a-fA-F0-9]{64}", d["value"])
    }
    if (not isinstance(key, str) or not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_-]+", v)
                                             for v in (file_id, revision))
            or type(size) is not int or size <= 0 or len(digests) != 1):
        raise HoldingsSearchError(503, "incomplete_index")
    key = key.lstrip("/")
    if (any(part in ("", ".", "..") for part in key.split("/"))
            or any(char in key for char in ("\x00", "\r", "\n", "\\"))):
        raise HoldingsSearchError(503, "incomplete_index")
    return {"profile": profile, "key": key, "version": f"{file_id}:{revision}",
            "sha256": digests.pop(), "size": size}


async def read_range(pin, offset, length):
    if not 0 <= offset < pin["size"] or not 0 < length <= MAX_RANGE or offset + length > pin["size"]:
        raise HoldingsSearchError(416, "invalid_range")
    queue = os.environ.get("PROPRIA_VAULT_WORKER_QUEUE", "").strip()
    if not queue or len(_pending) >= 16:
        raise HoldingsSearchError(503, "unavailable")
    job = Pending(pin, offset, length)
    key = secrets.token_urlsafe(32)
    _pending[key] = job
    try:
        actual = await temporal_bridge.execute(
            "HoldingsSourceRangeWorkflow", key, f"holdings-range-{key}", timeout=18,
            env={**os.environ, "PROPRIA_WORKSPACE_WORKFLOW_QUEUE": queue},
        )
    except temporal_bridge.BridgeError:
        raise HoldingsSearchError(503, "unavailable") from None
    finally:
        _pending.pop(key, None)
    if job.error == "stale_version":
        raise HoldingsSearchError(409, "stale_version")
    if job.error or job.data is None or type(actual) is not int or actual != length:
        raise HoldingsSearchError(503, "unavailable")
    return job.data


def _active(job_id):
    job = _pending.get(job_id)
    if job is None:
        raise HoldingsSearchError(404, "not_found")
    if job.data is not None or job.error is not None:
        raise HoldingsSearchError(409, "stale_version")
    return job


def worker_task(job_id):
    job = _active(job_id)
    return {**job.pin, "offset": job.offset, "length": job.length}


def worker_result(job_id, headers, data):
    job = _active(job_id)
    error = headers.get("x-propria-source-error")
    if error in ("stale_version", "unavailable") and not data:
        job.error = error
        return
    if (error or len(data) != job.length or headers.get("content-range") != job.content_range
            or headers.get("x-propria-source-version") != job.pin["version"]
            or headers.get("x-propria-sha256") != job.pin["sha256"]):
        raise HoldingsSearchError(409, "stale_version")
    job.data = data
