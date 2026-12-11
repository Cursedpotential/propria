"""Read exact-version query artifacts through the existing B2 client.

Inputs: a workflow-returned artifact reference. Output: bounded verified JSON.
Effects: one object read; use for query findings, never arbitrary browser URLs.
Byline: Claude Code · Opus 5.5 · 2026-11-12 (B2 prefix consignatio/ -> archive/).
"""
import hashlib
import json
import os
from urllib.parse import urlsplit

import httpx

from app.repo.object_store_client import get_store_client, validate_source_key
from app.types.proffer_errors import ProfferError
from app.types.analysis import AnalysisArtifact

QUERY_PREFIX = "archive/casevault/DerivedKnowledge/analysis/queries/"
# Recorded refs keep their old consignatio/ key and version id (a server-side move gives the archive/ copy a new version id), so readers accept both prefixes; new writes use archive/ only.
LEGACY_QUERY_PREFIX = "consignatio/casevault/DerivedKnowledge/analysis/queries/"
QUERY_PREFIXES = (QUERY_PREFIX, LEGACY_QUERY_PREFIX)


def _artifact_storage_target() -> tuple[str, str]:
    scheme = (os.getenv("PROPRIA_PRIMARY_STORAGE_SCHEME") or "b2").strip().lower()
    bucket = (os.getenv("PROPRIA_PRIMARY_STORAGE_BUCKET") or "salem-data").strip()
    return scheme, bucket


def _read_gdrive_artifact(ref: AnalysisArtifact, scheme: str) -> bytes:
    from casebible_index.gdrive_store import GDriveCredentials, open_gdrive_pinned_file
    from casebible_index.object_store import configured_credentials

    creds = configured_credentials(scheme)
    if not isinstance(creds, GDriveCredentials):
        raise ProfferError("Google Drive credentials are not configured for analysis artifacts", 502)
    with httpx.Client(timeout=httpx.Timeout(60, connect=20), follow_redirects=False) as client:
        with open_gdrive_pinned_file(creds, ref.version_id, ref.bytes, client) as stream:
            return stream.read(ref.bytes + 1)


def read_query_artifact(ref: AnalysisArtifact) -> dict:
    """Fetch one bounded versioned artifact and verify its exact length and SHA-256.

    Input: trusted workflow reference. Output: JSON dict. Effects: read/close one
    stream; choose over a presigned/latest URL which would discard version pins.
    """
    return read_verified_artifact(ref, QUERY_PREFIXES)


def read_verified_artifact(ref: AnalysisArtifact, prefix: str | tuple[str, ...]) -> dict:
    """Read an exact derivative under a server-selected prefix using the configured client.

    Inputs: validated reference and fixed caller-owned prefix. Output: verified JSON.
    Effects: one bounded GET; never accept a browser-selected prefix or URL.
    """
    expected_scheme, expected_bucket = _artifact_storage_target()
    uri = urlsplit(ref.uri)
    key = uri.path.lstrip("/")
    if uri.scheme != expected_scheme or uri.netloc != expected_bucket or uri.query or uri.fragment or not key.startswith(prefix):
        raise ProfferError("Analysis returned a result outside its query-artifact location", 502)
    try:
        validate_source_key(key)
        if expected_scheme == "gdrive":
            raw = _read_gdrive_artifact(ref, expected_scheme)
        else:
            response = get_store_client(expected_scheme).get_object(Bucket=uri.netloc, Key=key, VersionId=ref.version_id)
            stream = response["Body"]
            try:
                if response.get("VersionId") != ref.version_id or response.get("ContentLength") != ref.bytes:
                    raise ProfferError("Analysis result version or length changed", 502)
                raw = stream.read(ref.bytes + 1)
            finally:
                stream.close()
    except ProfferError:
        raise
    except Exception:
        raise ProfferError("Analysis result could not be read from its exact object version", 502) from None
    if len(raw) != ref.bytes or hashlib.sha256(raw).hexdigest() != ref.sha256:
        raise ProfferError("Analysis result does not match its recorded hash", 502)
    try:
        body = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise ProfferError("Analysis result is not valid JSON", 502) from None
    if not isinstance(body, dict):
        raise ProfferError("Analysis result is not a findings document", 502)
    return body
