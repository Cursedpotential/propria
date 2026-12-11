"""Unit tests for the direct Google Drive API v3 object store."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

from casebible_index import gdrive_store
from casebible_index.gdrive_store import GDriveCredentials, GoogleDriveStore, is_gdrive_document
from casebible_index.investigation.container_move import MoveFailed, move_file
from casebible_index.object_store import ObjectStoreError, ReadCounters

_FOLDER_MIME = "application/vnd.google-apps.folder"


def _unescape_q(value: str) -> str:
    return value.replace("\\'", "'").replace("\\\\", "\\")


@dataclass
class FakeDrive:
    """Minimal stateful Google Drive v3 + OAuth2 mock behind httpx.MockTransport."""

    root_id: str = "root-folder"
    token_responses: list[tuple[int, dict[str, object]]] = field(default_factory=list)
    injected_errors: dict[tuple[str, str], list[int]] = field(default_factory=dict)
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

    def add_folder(self, parent_id: str, name: str, *, folder_id: str | None = None) -> str:
        fid = folder_id or self._next_id("fld")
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
        file_id: str | None = None,
    ) -> tuple[str, str]:
        fid = file_id or self._next_id("file")
        rev_id = self._next_id("rev")
        self.revisions.setdefault(fid, {})[rev_id] = content
        self.revision_meta.setdefault(fid, {})[rev_id] = {
            "id": rev_id,
            "size": str(len(content)),
            "modifiedTime": "2026-12-01T00:00:00Z",
            "md5Checksum": f"md5-{rev_id}",
        }
        self.files[fid] = {
            "id": fid,
            "name": name,
            "mimeType": mime_type,
            "parents": [parent_id],
            "size": str(len(content)),
            "modifiedTime": "2026-12-01T00:00:00Z",
            "md5Checksum": f"md5-{rev_id}",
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
            "modifiedTime": "2026-12-02T00:00:00Z",
            "md5Checksum": f"md5-{rev_id}",
        }
        item = self.files[file_id]
        item["size"] = str(len(content))
        item["headRevisionId"] = rev_id
        item["modifiedTime"] = "2026-12-02T00:00:00Z"
        item["md5Checksum"] = f"md5-{rev_id}"
        return rev_id

    def _check_injected(self, method: str, path: str) -> httpx.Response | None:
        queue = self.injected_errors.get((method, path))
        if queue:
            code = queue.pop(0)
            headers = {"retry-after": "0"} if code in {429, 503} else {}
            return httpx.Response(code, headers=headers, json={"error": {"code": code}})
        return None

    def _file_payload(self, item: dict[str, object]) -> dict[str, object]:
        return {k: v for k, v in item.items() if k != "parents"}

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        query = parse_qs(request.url.query.decode("utf-8"))
        body = request.content
        self.requests.append((request.method, path, query, body))

        if request.url.host == "oauth2.googleapis.com" and path == "/token":
            injected = self._check_injected(request.method, path)
            if injected is not None:
                return injected
            if self.token_responses:
                status, payload = self.token_responses.pop(0)
                return httpx.Response(status, json=payload)
            return httpx.Response(
                200, json={"access_token": "tok-default", "expires_in": 3600}
            )

        auth = request.headers.get("authorization", "")
        if not auth.startswith("Bearer "):
            return httpx.Response(401, json={"error": "missing bearer"})

        injected = self._check_injected(request.method, path)
        if injected is not None:
            return injected

        # Resumable upload completion
        if request.method == "PUT" and path.startswith("/upload/session/"):
            session_id = path.rsplit("/", 1)[-1]
            session = self.uploads.pop(session_id, None)
            if session is None:
                return httpx.Response(404)
            target_id = session.get("file_id")
            if isinstance(target_id, str):
                rev_id = self.add_revision(target_id, body)
                meta = self.files[target_id]
                meta["mimeType"] = session["mime_type"]
                if session["app_properties"]:
                    meta["appProperties"] = dict(session["app_properties"])
                assert meta["headRevisionId"] == rev_id
                return httpx.Response(200, json=self._file_payload(meta))
            fid, _ = self.put_direct(
                str(session["parent_id"]),
                str(session["name"]),
                body,
                mime_type=str(session["mime_type"]),
                app_properties=session["app_properties"],  # type: ignore[arg-type]
            )
            return httpx.Response(201, json=self._file_payload(self.files[fid]))

        # Resumable upload initiation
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

        # List / folder create on /drive/v3/files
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

            matched.sort(
                key=lambda x: (0 if x["mimeType"] == _FOLDER_MIME else 1, str(x["name"]))
            )
            page_size = int(query.get("pageSize", ["200"])[0])
            offset = int(query.get("pageToken", ["0"])[0])
            slice_items = matched[offset : offset + page_size]
            next_token = (
                str(offset + page_size) if offset + page_size < len(matched) else None
            )
            payload: dict[str, object] = {
                "files": [self._file_payload(item) for item in slice_items]
            }
            if next_token:
                payload["nextPageToken"] = next_token
            return httpx.Response(200, json=payload)

        if path == "/drive/v3/files" and request.method == "POST":
            meta = json.loads(body.decode("utf-8"))
            parents = meta.get("parents") or [self.root_id]
            if parents[0] not in self.files:
                return httpx.Response(404)
            fid = self.add_folder(parents[0], meta["name"])
            return httpx.Response(200, json={"id": fid})

        # Revision endpoints: /drive/v3/files/{fid}/revisions/{revId}
        rev_match = re.fullmatch(r"/drive/v3/files/([^/]+)/revisions/([^/]+)", path)
        if rev_match and request.method == "GET":
            fid, rev_id = rev_match.group(1), rev_match.group(2)
            rev_bytes = self.revisions.get(fid, {}).get(rev_id)
            if rev_bytes is None:
                return httpx.Response(404)
            if query.get("alt") == ["media"]:
                return _media_response(rev_bytes, request.headers.get("range"))
            return httpx.Response(200, json=self.revision_meta[fid][rev_id])

        # Copy endpoint: /drive/v3/files/{fid}/copy
        copy_match = re.fullmatch(r"/drive/v3/files/([^/]+)/copy", path)
        if copy_match and request.method == "POST":
            src_id = copy_match.group(1)
            src = self.files.get(src_id)
            if src is None or src.get("trashed"):
                return httpx.Response(404)
            meta = json.loads(body.decode("utf-8"))
            parents = meta.get("parents") or src["parents"]
            if parents[0] not in self.files:
                return httpx.Response(404)
            src_bytes = self.revisions[src_id][str(src["headRevisionId"])]
            new_fid, _ = self.put_direct(
                parents[0],
                meta.get("name", src["name"]),
                src_bytes,
                mime_type=meta.get("mimeType", src["mimeType"]),
                app_properties=meta.get("appProperties", src.get("appProperties")),
            )
            return httpx.Response(200, json=self._file_payload(self.files[new_fid]))

        # Single file endpoints: /drive/v3/files/{fid}
        file_match = re.fullmatch(r"/drive/v3/files/([^/]+)", path)
        if file_match:
            fid = file_match.group(1)
            item = self.files.get(fid)
            if item is None:
                return httpx.Response(404)
            if request.method == "GET":
                if query.get("alt") == ["media"]:
                    content = self.revisions[fid][str(item["headRevisionId"])]
                    return _media_response(content, request.headers.get("range"))
                return httpx.Response(200, json=self._file_payload(item))
            if request.method == "PATCH":
                patch = json.loads(body.decode("utf-8"))
                if "trashed" in patch:
                    item["trashed"] = bool(patch["trashed"])
                return httpx.Response(200, json=self._file_payload(item))

        return httpx.Response(404)


def _media_response(content: bytes, range_header: str | None) -> httpx.Response:
    if range_header and range_header.startswith("bytes="):
        start_str, end_str = range_header[len("bytes=") :].split("-", 1)
        start = int(start_str)
        end = int(end_str)
        return httpx.Response(206, content=content[start : end + 1])
    return httpx.Response(200, content=content)


def _make_store(
    drive: FakeDrive, *, counters: ReadCounters | None = None
) -> tuple[GoogleDriveStore, httpx.AsyncClient]:
    creds = GDriveCredentials(
        client_id="cid-123",
        client_secret="csec-456",
        refresh_token="ref-789",
        root_folder_id=drive.root_id,
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(drive.handle))
    return GoogleDriveStore(creds, "gdrive", client, counters=counters), client


def test_credentials_parsing_and_validation(tmp_path: Path) -> None:
    flat = {
        "type": "gdrive_oauth",
        "client_id": "cid",
        "client_secret": "sec",
        "refresh_token": "tok",
        "root_folder_id": "fld-0",
    }
    assert is_gdrive_document(flat) is True
    assert is_gdrive_document({"refresh_token": "tok"}) is True
    assert is_gdrive_document({"access_key_id": "k"}) is False

    creds = GDriveCredentials.from_document(flat)
    assert creds.root_folder_id == "fld-0"
    assert creds.api_base == "https://www.googleapis.com"

    nested = {
        "installed": {
            "client_id": "nested-cid",
            "client_secret": "nested-sec",
            "token_uri": "https://oauth2.googleapis.com/token",
        },
        "refresh_token": "nested-tok",
    }
    nested_creds = GDriveCredentials.from_document(nested)
    assert nested_creds.client_id == "nested-cid"
    assert nested_creds.root_folder_id == "root"

    cred_path = tmp_path / "gdrive.json"
    cred_path.write_text(json.dumps(flat), encoding="utf-8")
    assert GDriveCredentials.from_path(str(cred_path)) == creds

    with pytest.raises(ObjectStoreError):
        GDriveCredentials.from_document({"client_id": "cid", "client_secret": "sec"})
    with pytest.raises(ObjectStoreError):
        GDriveCredentials.from_document(
            {**flat, "api_base": "https://www.googleapis.com/drive/v3"}
        )


@pytest.mark.asyncio
async def test_oauth_refresh_and_backoff_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gdrive_store, "_RETRY_BASE_SECONDS", 0.0)
    drive = FakeDrive(
        token_responses=[
            (503, {"error": "unavailable"}),
            (200, {"access_token": "tok-1", "expires_in": 3600}),
            (200, {"access_token": "tok-2", "expires_in": 3600}),
        ]
    )
    drive.put_direct(drive.root_id, "note.txt", b"hello")
    drive.injected_errors[("GET", "/drive/v3/files")] = [429, 401]

    store, client = _make_store(drive)
    async with client:
        info = await store.head_object("note.txt")
        # Second call reuses cached tok-2 without another token POST
        size, _ = await store.head("note.txt")

    assert info["size"] == 5
    assert size == 5
    token_calls = [r for r in drive.requests if r[1] == "/token"]
    assert len(token_calls) == 3  # 503 retry -> tok-1, then 401 -> tok-2


@pytest.mark.asyncio
async def test_folder_cache_and_clear_on_404() -> None:
    drive = FakeDrive()
    store, client = _make_store(drive)
    async with client:
        folder_id = await store.ensure_folder("case/inbox/2026")
        assert store._folder_cache["case/inbox/2026"] == folder_id
        # Second call hits cache with zero extra network calls
        before = len(drive.requests)
        assert await store.ensure_folder("case/inbox/2026") == folder_id
        assert len(drive.requests) == before

        # Simulate deleted folder causing 404 on child lookup; cache clears and recovers
        del drive.files[folder_id]
        recreated = await store.ensure_folder("case/inbox/2026/sub")
        assert recreated != folder_id
        assert "case/inbox/2026/sub" in store._folder_cache


@pytest.mark.asyncio
async def test_put_bytes_if_none_match_and_head_optional() -> None:
    drive = FakeDrive()
    store, client = _make_store(drive)
    async with client:
        assert await store.head_optional("vault/a.txt") is None
        v1 = await store.put_bytes(
            "vault/a.txt",
            b"first-payload",
            content_type="text/plain",
            if_none_match=True,
            metadata={"sha256": "abc"},
        )
        assert ":" in v1
        with pytest.raises(ObjectStoreError):
            await store.put_bytes("vault/a.txt", b"dup", if_none_match=True)

        v2 = await store.put_bytes("vault/a.txt", b"second-payload!", content_type="text/plain")
        assert v2.split(":")[0] == v1.split(":")[0]
        assert v2 != v1

        opt = await store.head_optional("vault/a.txt", v2)
        assert opt == {
            "version": v2,
            "size": len(b"second-payload!"),
            "copy_metadata": {"content-type": "text/plain", "sha256": "abc"},
        }
        with pytest.raises(ObjectStoreError):
            await store.head_optional("vault/a.txt", v1)


@pytest.mark.asyncio
async def test_read_range_non_head_revision_and_stream() -> None:
    drive = FakeDrive()
    fid, rev1 = drive.put_direct(drive.root_id, "evidence.bin", b"0123456789abcdef")
    rev2 = drive.add_revision(fid, b"NEW-HEAD-CONTENT")
    counters = ReadCounters()
    store, client = _make_store(drive, counters=counters)

    async with client:
        old_slice = await store.read_range(
            "evidence.bin", 4, 6, version_id=f"{fid}:{rev1}"
        )
        head_slice = await store.read_range(
            "evidence.bin", 0, 8, version_id=f"{fid}:{rev2}"
        )
        streamed = b"".join(
            [chunk async for chunk in store.stream("evidence.bin", window_bytes=5)]
        )

    assert old_slice == b"456789"
    assert head_slice == b"NEW-HEAD"
    assert streamed == b"NEW-HEAD-CONTENT"
    assert counters.bytes_read == 6 + 8 + len(b"NEW-HEAD-CONTENT")
    assert any(
        path == f"/drive/v3/files/{fid}/revisions/{rev1}" and q.get("alt") == ["media"]
        for _, path, q, _ in drive.requests
    )


@pytest.mark.asyncio
async def test_list_versions_delimiter_and_pagination() -> None:
    drive = FakeDrive()
    vault_id = drive.add_folder(drive.root_id, "vault")
    drive.add_folder(vault_id, "sub")
    drive.put_direct(vault_id, "a.txt", b"1")
    drive.put_direct(vault_id, "b.txt", b"22")
    store, client = _make_store(drive)

    async with client:
        p1 = await store.list_versions("vault/", delimiter="/", max_keys=2)
        assert p1.prefixes == ["vault/sub/"]
        assert [v.key for v in p1.versions] == ["vault/a.txt"]
        assert p1.next_key_marker is not None

        p2 = await store.list_versions(
            "vault/", delimiter="/", key_marker=p1.next_key_marker, max_keys=2
        )
        assert [v.key for v in p2.versions] == ["vault/b.txt"]
        assert p2.next_key_marker is None
        assert await store.object_lock_state() == {
            "enabled": "false",
            "default_mode": "",
            "detail": "Google Drive uses native revisions and Trash",
        }


@pytest.mark.asyncio
async def test_copy_hide_delete_and_move_file_compatibility() -> None:
    drive = FakeDrive()
    inbox_id = drive.add_folder(drive.root_id, "inbox")
    fid, rev1 = drive.put_direct(
        inbox_id,
        "photo.jpg",
        b"jpeg-bytes-1234",
        mime_type="image/jpeg",
        app_properties={"source": "phone"},
    )
    version = f"{fid}:{rev1}"
    store, client = _make_store(drive)

    async with client:
        result = await move_file(
            store,  # type: ignore[arg-type]
            {
                "path": "photo.jpg",
                "key": "inbox/photo.jpg",
                "b2_version": version,
                "size": len(b"jpeg-bytes-1234"),
                "destination": "vault/propria-containers/pkg-1/photo.jpg",
            },
        )
        assert result["hidden"] == {"state": "hidden", "delete_marker_version": f"trash:{fid}"}
        assert await store.head_optional("inbox/photo.jpg") is None
        moved = await store.head_optional("vault/propria-containers/pkg-1/photo.jpg")
        assert moved is not None
        assert moved["version"] == result["destination_version"]
        assert moved["size"] == len(b"jpeg-bytes-1234")
        assert moved["copy_metadata"] == {"content-type": "image/jpeg", "source": "phone"}

        # Re-running hide_version is idempotent when already trashed
        assert await store.hide_version("inbox/photo.jpg", version) == {
            "state": "already_hidden",
            "delete_marker_version": None,
        }

        # Version mismatch raises MoveFailed
        fid2, rev2_old = drive.put_direct(inbox_id, "changed.txt", b"v1")
        drive.add_revision(fid2, b"v2")
        with pytest.raises(MoveFailed):
            await store.hide_version("inbox/changed.txt", f"{fid2}:{rev2_old}")

        # delete_key trashes current file
        await store.delete_key("inbox/changed.txt")
        assert await store.head_optional("inbox/changed.txt") is None

    # Server-side copy never downloaded source media through host
    assert not any(
        method == "GET" and q.get("alt") == ["media"]
        for method, _, q, _ in drive.requests
    )
