"""Retain new dataset originals in the existing canonical B2 root without replacing any object.

Inputs: bounded upload file/name/type. Outputs: exact provider-version source pin.
Effects: one additive original write and optional HEAD; no processing or catalog reset.
"""

import os
import re
from urllib.parse import quote
from uuid import uuid4

from app.repo.object_store_client import DEFAULT_SOURCE_ROOT_ID, get_source_root, get_store_client


def retain_original(file, name: str, media_type: str, size: int) -> dict:
    """Write one unique original object and return its actual immutable provider version.

    Inputs: seekable upload, validated filename and length. Output: versioned B2
    locator and metadata. Effects: additive write only; never removes an original.
    Choose before explicit dataset membership creation, independently of parsing.
    """
    if not re.fullmatch(r"[^/\\\x00-\x1f]{1,255}", name):
        raise ValueError("A plain original filename is required")
    root = get_source_root(os.environ.get("DATASETS_ORIGINAL_ROOT_ID") or DEFAULT_SOURCE_ROOT_ID)
    primary = (os.environ.get("PROPRIA_PRIMARY_STORAGE_SCHEME") or "b2").strip().lower()
    accepted_schemes = {"b2", "gdrive", "linode", "s3", primary}
    if root.scheme not in accepted_schemes:
        raise ValueError("Dataset originals require a configured canonical object-store root")
    occurrence = str(uuid4())
    key = f"{root.key_prefix}SourceCorpus/DatasetUploads/{occurrence}/{name}"
    client = get_store_client(root.scheme)
    file.seek(0)
    response = client.put_object(Bucket=root.bucket, Key=key, Body=file, ContentLength=size,
                                 ContentType=media_type or "application/octet-stream")
    version = response.get("VersionId")
    if not version:
        version = client.head_object(Bucket=root.bucket, Key=key).get("VersionId")
    if not isinstance(version, str) or not version or version == "null":
        raise RuntimeError("Original retained but provider returned no exact version; no dataset membership was created")
    return {"occurrence_id": f"dataset-upload:{occurrence}", "version_id": version,
            "provider_version_id": version,
            "source_ref": f"{root.scheme}://{root.bucket}/{quote(key, safe='/')}?versionId={quote(version, safe='')}",
            "metadata": {"filename": name, "media_type": media_type, "byte_length": size}}
