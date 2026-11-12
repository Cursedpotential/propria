"""Read exact-version query artifacts through the existing B2 client.

Inputs: a workflow-returned artifact reference. Output: bounded verified JSON.
Effects: one object read; use for query findings, never arbitrary browser URLs.
Byline: Claude Code · Opus 5.5 · 2026-11-12 (B2 prefix consignatio/ -> archive/).
"""
import hashlib
import json
from urllib.parse import urlsplit

from app.repo.object_store_client import get_store_client, validate_source_key
from app.types.proffer_errors import ProfferError
from app.types.analysis import AnalysisArtifact

QUERY_PREFIX = "archive/casevault/DerivedKnowledge/analysis/queries/"
# Recorded refs keep their old consignatio/ key and version id (a server-side move gives the archive/ copy a new version id), so readers accept both prefixes; new writes use archive/ only.
LEGACY_QUERY_PREFIX = "consignatio/casevault/DerivedKnowledge/analysis/queries/"
QUERY_PREFIXES = (QUERY_PREFIX, LEGACY_QUERY_PREFIX)


def read_query_artifact(ref: AnalysisArtifact) -> dict:
    """Fetch one bounded B2 version and verify its exact length and SHA-256.

    Input: trusted workflow reference. Output: JSON dict. Effects: read/close one
    stream; choose over a presigned/latest URL which would discard version pins.
    """
    return read_verified_artifact(ref, QUERY_PREFIXES)


def read_verified_artifact(ref: AnalysisArtifact, prefix: str | tuple[str, ...]) -> dict:
    """Read an exact derivative under a server-selected prefix using the existing client.

    Inputs: validated reference and fixed caller-owned prefix. Output: verified JSON.
    Effects: one bounded B2 GET; never accept a browser-selected prefix or URL.
    """
    uri = urlsplit(ref.uri)
    key = uri.path.lstrip("/")
    if uri.scheme != "b2" or uri.netloc != "salem-data" or uri.query or uri.fragment or not key.startswith(prefix):
        raise ProfferError("Analysis returned a result outside its query-artifact location", 502)
    try:
        validate_source_key(key)
        response = get_store_client("b2").get_object(Bucket=uri.netloc, Key=key, VersionId=ref.version_id)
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
        raise ProfferError("Analysis result could not be read from its exact B2 version", 502) from None
    if len(raw) != ref.bytes or hashlib.sha256(raw).hexdigest() != ref.sha256:
        raise ProfferError("Analysis result does not match its recorded hash", 502)
    try:
        body = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise ProfferError("Analysis result is not valid JSON", 502) from None
    if not isinstance(body, dict):
        raise ProfferError("Analysis result is not a findings document", 502)
    return body
