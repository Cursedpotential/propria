"""Native attachment scope retains exact placement and original ZIP checks."""
import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from server.api import sms_native_attachments as native
from server.studio import placement_locations


def test_exact_attachment_candidates_use_current_membership_and_recovery(monkeypatch):
    def member(package, association, version):
        return {"package_id": package, "association_ids": [association], "storage_scheme": "linode",
                "bucket": "fixture", "destination": "zip", "destination_version": version, "size": 42}
    publication = {"receipt_json": json.dumps({"members": [
        member("target", "keep", "old"), member("removed", "removed", "new"),
        member("different", "different", "wrong"),
    ]})}
    membership = SimpleNamespace(
        placement_records=lambda _: ([publication], []),
        snapshot=lambda _: ({}, [{"association_id": "keep", "package_id": "target", "decision": "include"},
                                  {"association_id": "different", "package_id": "different", "decision": "include"}], {}),
    )
    monkeypatch.setattr(placement_locations, "active_stores", lambda env: {("linode", "fixture")})
    monkeypatch.setattr(placement_locations, "recovered_locations", lambda *_: {
        ("keep", "zip", "old"): {"storage_scheme": "linode", "bucket": "fixture", "key": "zip",
                                "version": "new", "size": 42}})
    placement = SimpleNamespace(env={}, store=lambda: SimpleNamespace(membership=membership))
    row = {"cell_id": "fixture", "source_location": "linode:fixture/zip", "source_version": "new"}
    assert native._native_zip_packages(placement, row) == {"target"}
    assert native._native_zip_packages(placement, row | {"source_version": "absent"}) == set()


def test_attachment_checks_only_exact_candidate_package(monkeypatch):
    row = {"cell_id": "fixture", "source_location": "linode:fixture/zip", "source_version": "version"}
    attempts = []
    entry = {"package_id": "target", "placed": True,
             "location": {"storage_scheme": "linode", "bucket": "fixture", "key": "zip", "version": "version"}}
    async def status(**kwargs):
        attempts.append(kwargs)
        return {"files": [entry, entry | {"location": entry["location"] | {"version": "other"}}],
                "next_cursor": None}
    workspace = object()
    placement = SimpleNamespace(workspace=workspace, placement_status=status)
    monkeypatch.setattr(native, "_native_zip_packages", lambda *_: {"target"})
    monkeypatch.setattr(native, "_open_companion", lambda *args: args)
    assert asyncio.run(native.native_zip_attachment(placement, row, "folder/image.png", "bytes=0-0")) == (
        workspace, entry, "folder/image.png", "bytes=0-0")
    assert attempts == [{"container_id": "fixture", "package_id": "target", "after": ""}]
    monkeypatch.setattr(native, "_native_zip_packages", lambda *_: set())
    with pytest.raises(HTTPException) as error:
        asyncio.run(native.native_zip_attachment(placement, row, "folder/image.png", None))
    assert error.value.status_code == 404
