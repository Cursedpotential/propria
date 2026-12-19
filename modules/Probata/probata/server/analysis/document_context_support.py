"""Shared document-context source-read and bound helpers.

Restored from pre-18f167af ai_context.py without legacy conversation pipeline code.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit


class ContextInvalid(ValueError):
    """Signal a permanent context request or derived-bundle error.

    Inputs: safe reason. Outputs: exception. Effects: none. Choose when Temporal
    should reject malformed input without treating it as a transport failure.
    """


def _bound(params: dict[str, Any], name: str, ceiling: int) -> int:
    """Validate a positive operational bound.

    Inputs: request, field and ceiling. Outputs: integer. Effects: none. Choose
    before source reads or provider calls to constrain worker memory and work.
    """
    value = params.get(name, ceiling)
    if isinstance(value, bool) or not isinstance(value, int) or not 0 < value <= ceiling:
        raise ContextInvalid(f"{name} must be between 1 and {ceiling}")
    return value




def _object_schemes() -> set[str]:
    from propria_containerkit.locations import accepted_storage_schemes

    return {"r2", "gdrive", *accepted_storage_schemes()}


def _read_context_source(source: dict, maximum: int) -> bytes:
    """Both document and conversation contexts use the same pinned, bounded read."""
    import asyncio
    import httpx
    from casebible_index.gdrive_store import (
        GDriveCredentials, GoogleDriveStore, open_gdrive_pinned_file, parse_version_id,
    )
    from casebible_index.object_store import ObjectStoreError, configured_credentials

    uri = urlsplit(source["source_ref"])
    key = unquote(uri.path.lstrip("/"))
    version = source["provider_version_id"]
    if uri.scheme == "file":
        root = os.environ.get("AI_CONTEXT_SOURCE_ROOT", "").strip()
        path = Path(unquote(uri.path[1:] if os.name == "nt" and re.match(r"^/[A-Za-z]:/", uri.path) else uri.path))
        if not root or path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(Path(root).resolve()):
            raise ContextInvalid("source unavailable or outside configured source root")
        with path.open("rb") as stream:
            if os.fstat(stream.fileno()).st_size > maximum:
                raise ContextInvalid("source exceeds byte bound")
            return stream.read(maximum + 1)

    try:
        creds = configured_credentials(uri.scheme)
        if isinstance(creds, GDriveCredentials):
            async def head():
                async with httpx.AsyncClient(timeout=60, follow_redirects=False) as client:
                    return await GoogleDriveStore(creds, uri.netloc, client).head_object(key, version_id=version)

            info = asyncio.run(head())
            resolved, size = str(info["version_id"]), int(info["size"])
            if size > maximum:
                raise ContextInvalid("source exceeds byte bound")
            if version:
                fid, revision = parse_version_id(version)
                actual_id, actual_revision = parse_version_id(resolved)
                if fid != actual_id or (revision is not None and revision != actual_revision):
                    raise ContextInvalid("provider object version differs")
            with httpx.Client(timeout=60, follow_redirects=False) as client:
                with open_gdrive_pinned_file(creds, resolved, size, client) as stream:
                    return stream.read(maximum + 1)
    except ContextInvalid:
        raise
    except (ObjectStoreError, ValueError, FileNotFoundError, httpx.HTTPError) as exc:
        raise ContextInvalid("Configured source could not be read") from exc

    import boto3

    client = boto3.client("s3", endpoint_url=creds.endpoint_url, region_name=creds.region,
                          aws_access_key_id=creds.access_key_id, aws_secret_access_key=creds.secret_access_key)
    args = {"Bucket": uri.netloc, "Key": key}
    if version:
        args["VersionId"] = version
    response = client.get_object(**args)
    try:
        if response.get("ContentLength", 0) > maximum:
            raise ContextInvalid("source exceeds byte bound")
        if version and response.get("VersionId") != version:
            raise ContextInvalid("provider object version differs")
        return response["Body"].read(maximum + 1)
    finally:
        response["Body"].close()


