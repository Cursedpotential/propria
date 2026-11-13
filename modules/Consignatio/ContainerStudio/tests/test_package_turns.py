# Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
"""Package-turns plumbing: record pointers, reading the conversation from a real export file, the 501 without a decoder.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11; shared-export record_pointer 2026-11-13_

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


def test_read_conversation_picks_one_conversation_of_a_shared_export(tmp_path):
    """A ChatGPT ZIP is one package with one member per conversation (owner, 2026-11-13); record_pointer picks one."""
    from propria_containerkit.package_turns import RecordPointerRequired
    export = [{"id": f"c{i}", "title": f"t{i}", "mapping": {}} for i in range(3)]
    with zipfile.ZipFile(tmp_path / "export.zip", "w") as archive:
        archive.writestr("conversations.json", json.dumps(export))
    uri = (tmp_path / "export.zip").as_uri()
    package = {"package_id": "pkg_zip", "container_id": "ctr_t", "title": "export.zip",
               "members": [{"uri": uri, "record_pointer": None, "path": "export.zip", "role": "ai_chat_export"}]
               + [{"uri": uri, "record_pointer": f"zip:/conversations.json#json:/[{i}]", "path": "export.zip",
                   "role": "ai_chat_transcript", "metadata": {"title": f"t{i}"}} for i in range(3)]}
    roots = {"vault": tmp_path.resolve()}
    with pytest.raises(RecordPointerRequired) as exc:
        read_conversation(package, roots, {})
    assert exc.value.pointers == [f"zip:/conversations.json#json:/[{i}]" for i in range(3)]
    got = read_conversation(package, roots, {}, record_pointer="zip:/conversations.json#json:/[2]")
    assert got["conversation"]["id"] == "c2" and got["export_json_pointer"] == "/2" and got["title"] == "t2"
    with pytest.raises(UnsupportedPackage):
        read_conversation(package, roots, {}, record_pointer="zip:/conversations.json#json:/[9]")


def test_turns_route_without_decoder_is_501():
    app = FastAPI()
    app.include_router(documents_router(lambda: None, operation_prefix="t"), prefix="/api")
    response = TestClient(app).get("/api/documents/packages/pkg_x/turns")
    assert response.status_code == 501 and response.json()["error"]["code"] == "no_decoder"


class _Recorder:
    """The smallest workspace the router needs: it records the read it was asked for and answers empty."""

    def __init__(self):
        self.calls = []

    def package_summaries(self, **kwargs):
        self.calls.append(kwargs)
        return {"packages": [], "next_cursor": None}


def test_package_listing_has_no_candidate_mode():
    """Adopted packages only (owner, 2026-11-11 22:52-22:55): no stage parameter; candidates have their own route."""
    recorder = _Recorder()
    app = FastAPI()
    app.include_router(documents_router(lambda: recorder, operation_prefix="t"), prefix="/api")
    client = TestClient(app)
    assert client.get("/api/documents/packages").status_code == 200
    assert "stage" not in recorder.calls[-1] and recorder.calls[-1]["processable"] is None
    client.get("/api/documents/packages?stage=candidate&processable=true&container_id=ctr_w")
    assert "stage" not in recorder.calls[-1] and recorder.calls[-1]["processable"] is True
    paths = app.openapi()["paths"]
    params = {p["name"]: p for p in paths["/api/documents/packages"]["get"]["parameters"]}
    assert "stage" not in params and "processable" in params
    assert "/api/candidates/candidate_packages" in paths and "/api/candidates/candidate_containers" in paths


def test_container_listing_answers_created_containers_only():
    class Containers:
        calls: list = []

        def container_summaries(self, **kwargs):
            self.calls.append(kwargs)
            return {"containers": [], "next_cursor": None}

    ws = Containers()
    app = FastAPI()
    app.include_router(documents_router(lambda: ws, operation_prefix="t"), prefix="/api")
    client = TestClient(app)
    assert client.get("/api/documents/containers").json() == {"containers": [], "next_cursor": None}
    assert "stage" not in ws.calls[-1] and "provider" not in ws.calls[-1]
    client.get("/api/documents/containers?stage=candidate&provider=ai_chat")
    assert "stage" not in ws.calls[-1] and "provider" not in ws.calls[-1]
