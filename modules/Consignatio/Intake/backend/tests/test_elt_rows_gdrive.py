"""End-to-end unit tests for B2ContainerArtifact over Google Drive v3 (_GDriveArtifactClient)."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

from casebible_index.gdrive_store import GDriveCredentials
from casebible_index.investigation import elt_rows_artifact
from casebible_index.investigation.elt_rows_artifact import (
    B2ContainerArtifact,
    _GDriveArtifactClient,
    existing_b2_client,
)

_FOLDER_MIME = "application/vnd.google-apps.folder"


def _unescape_q(value: str) -> str:
    return value.replace("\\'", "'").replace("\\\\", "\\")


def _media_response(content: bytes, range_header: str | None) -> httpx.Response:
    if range_header and range_header.startswith("bytes="):
        start_str, end_str = range_header[len("bytes=") :].split("-", 1)
        start = int(start_str)
        end = int(end_str)
        return httpx.Response(206, content=content[start : end + 1])
    return httpx.Response(200, content=content)


@dataclass
class FakeDrive:
    """Minimal stateful Google Drive v3 + OAuth2 mock behind httpx.MockTransport."""

    root_id: str = "root-folder"
    files: dict[str, dict[str, object]] = field(default_factory=dict)
    revisions: dict[str, dict[str, bytes]] = field(default_factory=dict)
    revision_meta: dict[str, dict[str, dict[str, object]]] = field(default_factory=dict)
    uploads: dict[str, dict[str, object]] = field(default_factory=dict)
    requests: list[tuple[str, str, dict[str, list[str]], bytes]] = field(default_factory=list)
    _seq: int = 0

    def __post_init__(self) -> None:
        self.files.setdefault(
            self.root_id,
            {
                "id": self.root_id,
                "name": "root",
                "mimeType": _FOLDER_MIME,
                "parents": [],
                "trashed": False,
            },
        )

    def _next_id(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}-{self._seq}"

    def add_folder(self, parent_id: str, name: str) -> str:
        fid = self._next_id("fld")
        self.files[fid] = {
            "id": fid,
            "name": name,
            "mimeType": _FOLDER_MIME,
            "parents": [parent_id],
            "trashed": False,
        }
        return fid

    def put_direct(
        self,
        parent_id: str,
        name: str,
        content: bytes,
        *,
        mime_type: str = "application/octet-stream",
        app_properties: dict[str, str] | None = None,
    ) -> tuple[str, str]:
        fid = self._next_id("file")
        rev_id = self._next_id("rev")
        self.revisions.setdefault(fid, {})[rev_id] = content
        self.revision_meta.setdefault(fid, {})[rev_id] = {
            "id": rev_id,
            "size": str(len(content)),
            "modifiedTime": "2026-12-11T00:00:00Z",
            "md5Checksum": hashlib.md5(content).hexdigest(),
        }
        self.files[fid] = {
            "id": fid,
            "name": name,
            "mimeType": mime_type,
            "parents": [parent_id],
            "size": str(len(content)),
            "modifiedTime": "2026-12-11T00:00:00Z",
            "md5Checksum": hashlib.md5(content).hexdigest(),
            "headRevisionId": rev_id,
            "appProperties": dict(app_properties or {}),
            "trashed": False,
        }
        return fid, rev_id

    def add_revision(self, file_id: str, content: bytes) -> str:
        rev_id = self._next_id("rev")
        self.revisions.setdefault(file_id, {})[rev_id] = content
        self.revision_meta.setdefault(file_id, {})[rev_id] = {
            "id": rev_id,
            "size": str(len(content)),
            "modifiedTime": "2026-12-11T01:00:00Z",
            "md5Checksum": hashlib.md5(content).hexdigest(),
        }
        item = self.files[file_id]
        item["size"] = str(len(content))
        item["headRevisionId"] = rev_id
        item["modifiedTime"] = "2026-12-11T01:00:00Z"
        item["md5Checksum"] = hashlib.md5(content).hexdigest()
        return rev_id

    def _file_payload(self, item: dict[str, object]) -> dict[str, object]:
        return {k: v for k, v in item.items() if k != "parents"}

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        query = parse_qs(request.url.query.decode("utf-8"))
        body = request.content
        self.requests.append((request.method, path, query, body))

        if request.url.host == "oauth2.googleapis.com" and path == "/token":
            return httpx.Response(200, json={"access_token": "tok-default", "expires_in": 3600})

        auth = request.headers.get("authorization", "")
        if not auth.startswith("Bearer "):
            return httpx.Response(401, json={"error": "missing bearer"})

        if request.method == "PUT" and path.startswith("/upload/session/"):
            session_id = path.rsplit("/", 1)[-1]
            session = self.uploads.pop(session_id, None)
            if session is None:
                return httpx.Response(404)
            target_id = session.get("file_id")
            if isinstance(target_id, str):
                self.add_revision(target_id, body)
                meta = self.files[target_id]
                meta["mimeType"] = session["mime_type"]
                if session["app_properties"]:
                    meta["appProperties"] = dict(session["app_properties"])
                return httpx.Response(200, json=self._file_payload(meta))
            fid, _ = self.put_direct(
                str(session["parent_id"]),
                str(session["name"]),
                body,
                mime_type=str(session["mime_type"]),
                app_properties=session["app_properties"],  # type: ignore[arg-type]
            )
            return httpx.Response(201, json=self._file_payload(self.files[fid]))

        if path.startswith("/upload/drive/v3/files") and query.get("uploadType") == ["resumable"]:
            meta = json.loads(body.decode("utf-8"))
            session_id = self._next_id("up")
            if request.method == "PATCH":
                fid = path.rsplit("/", 1)[-1]
                if fid not in self.files:
                    return httpx.Response(404)
                self.uploads[session_id] = {
                    "file_id": fid,
                    "mime_type": meta.get("mimeType", "application/octet-stream"),
                    "app_properties": meta.get("appProperties") or {},
                }
            else:
                parents = meta.get("parents") or [self.root_id]
                if parents[0] not in self.files:
                    return httpx.Response(404)
                self.uploads[session_id] = {
                    "parent_id": parents[0],
                    "name": meta["name"],
                    "mime_type": meta.get("mimeType", "application/octet-stream"),
                    "app_properties": meta.get("appProperties") or {},
                }
            return httpx.Response(
                200,
                headers={"Location": f"https://www.googleapis.com/upload/session/{session_id}"},
            )

        if path == "/drive/v3/files" and request.method == "GET":
            q = query.get("q", [""])[0]
            parent_match = re.search(r"'((?:\\.|[^'])*)' in parents", q)
            parent_id = _unescape_q(parent_match.group(1)) if parent_match else self.root_id
            if parent_id not in self.files or self.files[parent_id].get("trashed"):
                return httpx.Response(404)
            name_match = re.search(r"name = '((?:\\.|[^'])*)'", q)
            name_eq = _unescape_q(name_match.group(1)) if name_match else None
            folder_only = f"mimeType = '{_FOLDER_MIME}'" in q
            non_folder_only = f"mimeType != '{_FOLDER_MIME}'" in q

            matched = []
            for item in self.files.values():
                if item["id"] == self.root_id:
                    continue
                if "trashed = false" in q and item.get("trashed"):
                    continue
                if parent_id not in item.get("parents", []):  # type: ignore[operator]
                    continue
                if name_eq is not None and item["name"] != name_eq:
                    continue
                if folder_only and item["mimeType"] != _FOLDER_MIME:
                    continue
                if non_folder_only and item["mimeType"] == _FOLDER_MIME:
                    continue
                matched.append(item)

            return httpx.Response(200, json={"files": [self._file_payload(item) for item in matched]})

        if path == "/drive/v3/files" and request.method == "POST":
            meta = json.loads(body.decode("utf-8"))
            parents = meta.get("parents") or [self.root_id]
            if parents[0] not in self.files:
                return httpx.Response(404)
            fid = self.add_folder(parents[0], meta["name"])
            return httpx.Response(200, json={"id": fid})

        rev_match = re.fullmatch(r"/drive/v3/files/([^/]+)/revisions/([^/]+)", path)
        if rev_match and request.method == "GET":
            fid, rev_id = rev_match.group(1), rev_match.group(2)
            rev_bytes = self.revisions.get(fid, {}).get(rev_id)
            if rev_bytes is None:
                return httpx.Response(404)
            if query.get("alt") == ["media"]:
                return _media_response(rev_bytes, request.headers.get("range"))
            return httpx.Response(200, json=self.revision_meta[fid][rev_id])

        file_match = re.fullmatch(r"/drive/v3/files/([^/]+)", path)
        if file_match and request.method == "GET":
            fid = file_match.group(1)
            item = self.files.get(fid)
            if item is None:
                return httpx.Response(404)
            if query.get("alt") == ["media"]:
                content = self.revisions[fid][str(item["headRevisionId"])]
                return _media_response(content, request.headers.get("range"))
            return httpx.Response(200, json=self._file_payload(item))

        return httpx.Response(404)


def _make_client(drive: FakeDrive) -> _GDriveArtifactClient:
    creds = GDriveCredentials(
        client_id="cid-123",
        client_secret="csec-456",
        refresh_token="ref-789",
        root_folder_id=drive.root_id,
    )
    return _GDriveArtifactClient(creds, transport=httpx.MockTransport(drive.handle))


def test_existing_b2_client_returns_gdrive_adapter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cred_path = tmp_path / "gdrive.json"
    cred_path.write_text(
        json.dumps(
            {
                "type": "gdrive_oauth",
                "client_id": "cid-1",
                "client_secret": "sec-1",
                "refresh_token": "ref-1",
                "root_folder_id": "root-fld",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", "gdrive")
    monkeypatch.setenv("INTAKE_OBJECT_STORE_CREDENTIALS", str(cred_path))
    monkeypatch.delenv("OBJECT_STORES_JSON", raising=False)

    client = existing_b2_client()
    assert isinstance(client, _GDriveArtifactClient)


@pytest.mark.asyncio
async def test_elt_artifact_single_part_roundtrip_on_gdrive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", "gdrive")
    monkeypatch.setenv("PROPRIA_PRIMARY_STORAGE_BUCKET", "salem85-drive")
    monkeypatch.setitem(elt_rows_artifact.HOME_FOLDERS, "ctr_1", "Case__ctr_1")

    drive = FakeDrive()
    client = _make_client(drive)
    artifact = B2ContainerArtifact(client, "ctr_1", "pkg_1", "gen_1", operation_ref="op-single")

    rows = [{"seq": 1, "text": "hello"}, {"seq": 2, "text": "world"}]
    expected_lines = [json.dumps({"record": row}).encode("utf-8") + b"\n" for row in rows]
    for line in expected_lines:
        await artifact.write(line)

    ref = await artifact.finish()
    payload = b"".join(expected_lines)
    assert ref["source_ref"] == f"gdrive://salem85-drive/{ref['key']}"
    assert ref["bucket"] == "salem85-drive"
    assert ":" in ref["provider_version_id"]
    assert ref["byte_length"] == len(payload)
    assert ref["sha256"] == hashlib.sha256(payload).hexdigest()

    reopened = B2ContainerArtifact.reopen(client, "ctr_1", "pkg_1", "gen_1", ref)
    read_back = [(record, size) async for record, size in reopened.records()]
    assert read_back == list(zip(rows, [len(line) for line in expected_lines], strict=True))


@pytest.mark.asyncio
async def test_elt_artifact_multipart_and_pinned_revision_on_gdrive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", "gdrive")
    monkeypatch.setenv("PROPRIA_PRIMARY_STORAGE_BUCKET", "salem85-drive")
    monkeypatch.setitem(elt_rows_artifact.HOME_FOLDERS, "ctr_2", "Case__ctr_2")
    monkeypatch.setattr(elt_rows_artifact, "PART_BYTES", 64)
    monkeypatch.setattr(elt_rows_artifact, "READ_BYTES", 32)

    drive = FakeDrive()
    client = _make_client(drive)
    artifact = B2ContainerArtifact(client, "ctr_2", "pkg_2", "gen_2", operation_ref="op-multi")

    rows = [{"seq": idx, "body": f"row-payload-{idx}-padding"} for idx in range(5)]
    expected_lines = [json.dumps({"record": row}).encode("utf-8") + b"\n" for row in rows]
    for line in expected_lines:
        await artifact.write(line)

    assert artifact.upload_id is not None
    assert len(artifact.parts) >= 2

    ref = await artifact.finish()
    payload = b"".join(expected_lines)
    assert ref["byte_length"] == len(payload)
    assert ref["sha256"] == hashlib.sha256(payload).hexdigest()

    # Adding a newer revision on Drive must not affect reads pinned to the finished version.
    file_id = ref["provider_version_id"].split(":", 1)[0]
    drive.add_revision(file_id, b'{"record":{"seq":999}}\n')

    reopened = B2ContainerArtifact.reopen(client, "ctr_2", "pkg_2", "gen_2", ref)
    read_back = [(record, size) async for record, size in reopened.records()]
    assert read_back == list(zip(rows, [len(line) for line in expected_lines], strict=True))


@pytest.mark.asyncio
async def test_elt_artifact_empty_roundtrip_on_gdrive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", "gdrive")
    monkeypatch.setenv("PROPRIA_PRIMARY_STORAGE_BUCKET", "salem85-drive")
    monkeypatch.setitem(elt_rows_artifact.HOME_FOLDERS, "ctr_3", "Case__ctr_3")

    drive = FakeDrive()
    client = _make_client(drive)
    artifact = B2ContainerArtifact(client, "ctr_3", "pkg_3", "gen_3", operation_ref="op-empty")
    ref = await artifact.finish()
    assert ref["byte_length"] == 0

    reopened = B2ContainerArtifact.reopen(client, "ctr_3", "pkg_3", "gen_3", ref)
    assert [row async for row in reopened.records()] == []
