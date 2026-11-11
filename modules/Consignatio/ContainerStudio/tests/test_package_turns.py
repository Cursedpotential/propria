"""Package-turns plumbing: record pointers, reading the conversation from a real export file, the 501 without a decoder.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11_

The decoding itself is Probata's ``decode_native_conversations`` and is proven live through the Platform API route
(``/v1/studio/documents/packages/{id}/turns``); these tests cover what Container Studio owns.
"""
from __future__ import annotations

import hashlib
import json
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from propria_containerkit.documents_api import documents_router
from propria_containerkit.package_turns import UnsupportedPackage, parse_pointer, read_conversation


def test_parse_pointer_shapes():
    assert parse_pointer("json:/[3]") == (None, ["3"])
    assert parse_pointer("json:/conversations/[3]") == (None, ["conversations", "3"])
    assert parse_pointer("zip:/Takeout/x/conversations.json#json:/[0]") == ("Takeout/x/conversations.json", ["0"])
    for bad in (None, "", "lines:4-9", "json:/3", "zip:/a.zip"):
        with pytest.raises(UnsupportedPackage):
            parse_pointer(bad)


def _package(uri: str, pointer: str) -> dict:
    return {"package_id": "pkg_t", "container_id": "ctr_t",
            "members": [{"uri": uri, "record_pointer": pointer, "path": "conversations.json", "role": "x"}]}


def test_read_conversation_from_json_and_zip(tmp_path):
    export = [{"id": "c0", "title": "zero", "mapping": {}}, {"id": "c1", "title": "one", "mapping": {}}]
    raw = json.dumps(export).encode()
    (tmp_path / "conversations.json").write_bytes(raw)
    roots = {"vault": tmp_path.resolve()}
    got = read_conversation(_package((tmp_path / "conversations.json").as_uri(), "json:/[1]"), roots, {})
    assert got["conversation"]["id"] == "c1" and got["export_json_pointer"] == "/1"
    assert got["source"]["sha256"] == hashlib.sha256(raw).hexdigest() and got["source"]["bytes"] == len(raw)

    with zipfile.ZipFile(tmp_path / "export.zip", "w") as archive:
        archive.writestr("inner/conversations.json", raw)
    got = read_conversation(_package((tmp_path / "export.zip").as_uri(), "zip:/inner/conversations.json#json:/[0]"),
                            roots, {})
    assert got["conversation"]["title"] == "zero" and got["source"]["zip_member"] == "inner/conversations.json"

    with pytest.raises(ValueError):
        read_conversation(_package((tmp_path / "conversations.json").as_uri(), "json:/[9]"), roots, {})
    with pytest.raises(PermissionError):
        read_conversation(_package((tmp_path / "conversations.json").as_uri(), "json:/[0]"),
                          {"other": (tmp_path / "elsewhere").resolve()}, {})


def test_turns_route_without_decoder_is_501():
    app = FastAPI()
    app.include_router(documents_router(lambda: None, operation_prefix="t"), prefix="/api")
    response = TestClient(app).get("/api/documents/packages/pkg_x/turns")
    assert response.status_code == 501 and response.json()["error"]["code"] == "no_decoder"
