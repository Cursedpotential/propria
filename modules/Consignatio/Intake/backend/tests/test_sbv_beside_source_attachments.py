"""Verify SBV attachment locators: beside-source B2 parts and the existing SurrealFS manifest path.

Byline: Claude Code · Sonnet 5.5 · 2026-11-16 (task I1; S1b: shared attachments/ layout, version-pinned reads).
Inputs: a fake object reader and a fake in-memory SurrealFS; no live B2 or store is touched.
Outputs: pass/fail on acceptance, archive-prefix refusal, SHA mismatch and the surrealfs path.
Effects: none outside the process.
"""

from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from casebible_index.investigation import sbv_context
from casebible_index.investigation.attachments import (
    CHUNK_BYTES,
    PinnedObject,
    root,
    verify_reference,
)
from casebible_index.investigation.sbv_context import Selection, _artifact

SMS_PARSER = "sbv_streaming:smsbackuprestore_sms_xml"

BODY = b"jpeg-bytes-of-one-mms-part"
SHA = hashlib.sha256(BODY).hexdigest()
KEY = "vault/propria-containers/ctr_1/Messages/attachments/photo.jpg"
URI = "b2://salem-data/" + KEY
REL = "attachments/photo.jpg"


def fake_reader(body: bytes = BODY, version: str = "v-1"):
    """Return a reader that serves ``body`` in 5-byte chunks and records what it was asked for."""
    asked: list[tuple[str, str, str | None]] = []

    def reader(bucket: str, key: str, version_id: str | None = None) -> PinnedObject:
        asked.append((bucket, key, version_id))
        return PinnedObject(version, len(body), (body[i:i + 5] for i in range(0, len(body), 5)))

    reader.asked = asked
    return reader


@pytest.mark.asyncio
async def test_beside_source_reference_is_accepted_and_read_version_pinned():
    reader = fake_reader()
    result = await verify_reference(None, None, URI, SHA, len(BODY), storage_class="b2_beside_source",
                                    relative_path=REL, reader=reader)
    assert result["status"] == "verified" and result["version_id"] == "v-1"
    assert result["relative_path"] == REL and result["sha256"] == SHA
    assert reader.asked == [("salem-data", KEY, None)]


@pytest.mark.asyncio
@pytest.mark.parametrize("key", [
    "archive/vault/v1/ctr_1/attachments/photo.jpg",
    "cleanup-archive/ovh-files-20261116/vault/propria-containers/ctr_1/attachments/photo.jpg",
    "vault/propria-containers/ctr_1/../archive/attachments/photo.jpg",
    "vault/propria-containers/ctr_1/photo.jpg",
])
async def test_archive_and_foreign_prefixes_are_refused_before_any_read(key):
    reader = fake_reader()
    with pytest.raises(HTTPException) as refused:
        await verify_reference(None, None, "b2://salem-data/" + key, SHA, len(BODY),
                               storage_class="b2_beside_source", reader=reader)
    assert refused.value.status_code == 409 and reader.asked == []


@pytest.mark.asyncio
async def test_other_bucket_and_mismatched_scheme_or_class_are_refused():
    for uri, cls in (("b2://other-bucket/" + KEY, "b2_beside_source"), (URI, "surrealfs_chunked"),
                     (URI, None), ("surrealfs+chunks:///x/manifest.json", "b2_beside_source")):
        with pytest.raises(HTTPException):
            await verify_reference(None, None, uri, SHA, len(BODY), storage_class=cls, reader=fake_reader())


@pytest.mark.asyncio
async def test_sha_mismatch_size_mismatch_and_wrong_relative_path_are_caught():
    kwargs = {"storage_class": "b2_beside_source"}
    tampered = BODY[:-1] + b"X"
    with pytest.raises(HTTPException, match="differ from the emitted digest"):
        await verify_reference(None, None, URI, SHA, len(BODY), reader=fake_reader(tampered), **kwargs)
    with pytest.raises(HTTPException, match="length differs"):
        await verify_reference(None, None, URI, SHA, len(BODY), reader=fake_reader(BODY + b"!"), **kwargs)
    with pytest.raises(HTTPException, match="relative_path differs"):
        await verify_reference(None, None, URI, SHA, len(BODY), relative_path="other/photo.jpg",
                               reader=fake_reader(), **kwargs)


def _selection() -> Selection:
    return Selection.model_validate({"matter_id": "m", "unit_id": "u", "occurrence_id": "o",
                                     "version_id": "ver", "generation_id": "g"})


@pytest.mark.asyncio
async def test_artifact_binds_through_the_entrys_relative_path_and_the_stored_version():
    """No record folder in the key: the record's own entry is the binding, and VersionID pins the read."""
    locator = {"StorageClass": "b2_beside_source", "URI": URI, "ContentHash": SHA, "VersionID": "v-1"}
    reader = fake_reader()
    await _artifact(None, None, _selection(), {"SourcePos": "element:12"}, locator, kind="attachment", ordinal=1,
                    byte_count=len(BODY), sha256=SHA, relative_path=REL, reader=reader)
    assert reader.asked == [("salem-data", KEY, "v-1")]  # pinned straight to the stored version, no HEAD
    # the same shared image is referenced by a second record of another XML: both verify, one file
    await _artifact(None, None, _selection(), {"SourcePos": "element:99"}, locator, kind="attachment", ordinal=0,
                    byte_count=len(BODY), sha256=SHA, relative_path=REL, reader=fake_reader())
    # relative_path may also ride on the locator
    await _artifact(None, None, _selection(), {"SourcePos": "element:12"}, {**locator, "RelativePath": REL}, kind="attachment",
                    ordinal=1, byte_count=len(BODY), sha256=SHA, reader=fake_reader())
    with pytest.raises(ValueError, match="no relative_path"):
        await _artifact(None, None, _selection(), {"SourcePos": "element:12"}, locator, kind="attachment", ordinal=1,
                        byte_count=len(BODY), sha256=SHA, reader=fake_reader())
    with pytest.raises(ValueError, match="relative_path differs"):
        await _artifact(None, None, _selection(), {"SourcePos": "element:12"}, locator, kind="attachment", ordinal=1,
                        byte_count=len(BODY), sha256=SHA, relative_path="attachments/other.jpg", reader=fake_reader())
    with pytest.raises(ValueError, match="version differs"):
        await _artifact(None, None, _selection(), {"SourcePos": "element:12"}, {**locator, "VersionID": "v-2"},
                        kind="attachment", ordinal=1, byte_count=len(BODY), sha256=SHA, relative_path=REL, reader=fake_reader())
    with pytest.raises(ValueError, match="never stored beside"):
        await _artifact(None, None, _selection(), {"SourcePos": "element:12"}, locator, kind="raw_record", ordinal=0,
                        byte_count=None, sha256=SHA, reader=fake_reader())
    with pytest.raises(ValueError, match="refused"):
        await _artifact(None, None, _selection(), {"SourcePos": "element:12"},
                        {**locator, "URI": "b2://salem-data/archive/x/attachments/photo.jpg"},
                        kind="attachment", ordinal=1, byte_count=len(BODY), sha256=SHA, relative_path=REL, reader=fake_reader())
    with pytest.raises(ValueError, match="refused"):  # the old per-XML layout is no longer accepted
        await _artifact(None, None, _selection(), {"SourcePos": "element:12"},
                        {**locator, "URI": "b2://salem-data/vault/propria-containers/ctr_1/Messages/sms-1.attachments/element-12/photo.jpg"},
                        kind="attachment", ordinal=1, byte_count=len(BODY), sha256=SHA, relative_path=REL, reader=fake_reader())


def test_context_record_carries_relative_path_only_when_the_entry_has_one():
    def wire(extra: dict) -> str:
        attachment = {"AttachmentOrdinal": 1, "ByteCount": len(BODY), "DigestSHA256": SHA, **extra}
        return json.dumps({"Status": "parsed", "StatusReason": "", "Kind": "sms", "SourcePos": "element:12", "Raw": "", "OccurredAt": None,
                           "Participants": None, "Sender": "s", "Recipients": None, "Content": "hi",
                           "Metadata": None, "RawLocator": None, "Attachments": [attachment],
                           "AttachmentReferences": None, "AttachmentFailures": None, "CapturedAttachments": 1})

    with_path = sbv_context.context_record(wire({"relative_path": REL}), SMS_PARSER)
    assert with_path.native["sbv_attachment_relative_paths"] == [{"attachment_ordinal": 1, "relative_path": REL}]
    assert "sbv_attachment_relative_paths" not in sbv_context.context_record(wire({}), SMS_PARSER).native


def test_relative_path_on_the_entrys_locator_is_read_too():
    """The Go sink writes RelativePath and VersionID on the attachment's Locator."""
    assert sbv_context.attachment_relative_path({"Locator": {"RelativePath": REL}}) == REL
    assert sbv_context.attachment_relative_path({"relative_path": REL, "Locator": {"RelativePath": "x/y"}}) == REL
    assert sbv_context.attachment_relative_path({"Locator": {}}) is None




class FakeFS:
    """In-memory stand-in for the SurrealFS handle's exists/read_text/read_bytes."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files

    async def exists(self, path: str) -> bool:
        return path in self.files

    async def read_text(self, path: str) -> str:
        return self.files[path].decode()

    async def read_bytes(self, path: str) -> bytes:
        return self.files[path]


@pytest.mark.asyncio
async def test_existing_surrealfs_chunk_path_still_verifies():
    binding = SimpleNamespace(actor="actor-1")
    attachment_id = "ab" * 32
    directory = root(binding, attachment_id)
    assert CHUNK_BYTES > len(BODY)
    chunks = [{"index": 0, "bytes": len(BODY), "sha256": SHA}]
    manifest = {"sha256": SHA, "byte_count": len(BODY), "chunk_count": 1, "chunks": chunks,
                "status": "ready", "descriptor": {"kind": "attachment"}}
    fs = FakeFS({directory + "/manifest.json": json.dumps(manifest).encode(),
                 directory + "/chunks/00000000.bin": BODY})
    result = await verify_reference(fs, binding, "surrealfs+chunks://" + directory + "/manifest.json",
                                    SHA, len(BODY))
    assert result["status"] == "verified" and result["attachment_id"] == attachment_id
