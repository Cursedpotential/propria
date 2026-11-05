"""File-backed API checks for previews before a source has a discovered package."""
import zipfile
import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from propria_containerkit.vault_preview import vault_preview_router


@pytest.fixture
def vault(tmp_path):
    root = tmp_path / "vault"
    root.mkdir()
    (root / "notes.txt").write_text("Original vault text", encoding="utf-8")
    (root / "table.csv").write_text("name,value\nMatthew Salem,12\n", encoding="utf-8")
    with zipfile.ZipFile(root / "export.zip", "w") as archive:
        archive.writestr("nested/message.txt", "Archive message")
    app = FastAPI()
    app.include_router(vault_preview_router({"vault-v1": root}))
    with TestClient(app) as client:
        yield client, root


def test_plain_file_preview_without_catalog(vault):
    client, root = vault
    original = (root / "notes.txt").read_bytes()
    params = {"root": "vault-v1", "path": "notes.txt"}
    tree = client.get("/api/vault/tree", params=params)
    assert tree.status_code == 200
    assert tree.json()["entries"][0]["kind"] == "text"
    assert tree.json()["entries"][0]["member"] == "notes.txt"
    preview = client.get("/api/vault/preview", params=params)
    assert preview.status_code == 200
    assert preview.json()["text"] == "Original vault text"
    raw = client.get("/api/vault/raw", params=params, headers={"Range": "bytes=0-7"})
    assert raw.status_code == 206
    assert raw.content == original[:8]
    assert raw.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in raw.headers["content-security-policy"]
    assert (root / "notes.txt").read_bytes() == original


def test_structured_and_archive_handlers(vault):
    client, _root = vault
    table = client.get("/api/vault/preview", params={"root": "vault-v1", "path": "table.csv"})
    assert table.status_code == 200
    assert table.json()["kind"] == "table"
    assert table.json()["table"]["rows"] == [["Matthew Salem", "12"]]
    params = {"root": "vault-v1", "path": "export.zip"}
    tree = client.get("/api/vault/tree", params=params).json()
    assert any(row["entry"] == "nested/message.txt" for row in tree["entries"])
    params["entry"] = "nested/message.txt"
    assert client.get("/api/vault/preview", params=params).json()["text"] == "Archive message"
    assert client.get("/api/vault/raw", params=params).content == b"Archive message"


@pytest.mark.parametrize("route", ["tree", "preview", "raw"])
@pytest.mark.parametrize("root,path,status", [
    ("unknown", "notes.txt", 403),
    ("vault-v1", "../outside.txt", 403),
    ("vault-v1", "/notes.txt", 403),
    ("vault-v1", "missing.txt", 404),
    ("vault-v1", "", 404),
])
def test_rejects_unauthorized_missing_and_nonfile_paths(vault, route, root, path, status):
    client, _root = vault
    response = client.get(f"/api/vault/{route}", params={"root": root, "path": path})
    assert response.status_code == status


@pytest.mark.parametrize("route", ["preview", "raw"])
def test_rejects_archive_traversal(vault, route):
    client, _root = vault
    response = client.get(f"/api/vault/{route}", params={
        "root": "vault-v1", "path": "export.zip", "entry": "../outside.txt",
    })
    assert response.status_code == 403


def test_legacy_nested_root_resolves_same_authorized_file(vault):
    client, root = vault
    nested = root / "transcript"
    nested.mkdir()
    (nested / "notes.txt").write_text("Nested source", encoding="utf-8")
    response = client.get("/api/vault/preview", params={
        "root": "vault-v1/transcript", "path": "notes.txt",
    })
    assert response.status_code == 200
    assert response.json()["text"] == "Nested source"
    tree = client.get("/api/vault/tree", params={
        "root": "vault-v1/transcript", "path": "notes.txt",
    }).json()
    member = tree["entries"][0]["member"]
    assert client.get("/api/vault/preview", params={
        "root": "vault-v1/transcript", "path": member,
    }).json()["text"] == "Nested source"


@pytest.mark.parametrize("route", ["tree", "preview", "raw"])
def test_rejects_symlink_outside_selected_root(vault, route):
    client, root = vault
    outside = root.parent / "outside.txt"
    outside.write_text("Not authorized", encoding="utf-8")
    try:
        (root / "linked.txt").symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"Host cannot create test symlink: {exc}")
    response = client.get(f"/api/vault/{route}", params={
        "root": "vault-v1", "path": "linked.txt",
    })
    assert response.status_code == 403


def test_head_tail_large_sparse_xml(vault):
    """Read only the two 100 KB windows of a real 1.78 GB sparse source fixture."""
    client, root = vault
    source = root / "large.xml"
    size = 1_775_320_597
    header = b'<?xml version="1.0"?><smses>'
    head = header + b" " * (100_000 - len(header))
    tail = b" " * (100_000 - len(b"</smses>")) + b"</smses>"
    with source.open("wb") as stream:
        if os.name == "nt":
            import ctypes
            import msvcrt

            returned = ctypes.c_ulong()
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            ok = kernel.DeviceIoControl(ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno())),
                                        0x900C4, None, 0, None, 0, ctypes.byref(returned), None)
            if not ok:
                pytest.fail(f"Could not mark the large fixture sparse: {ctypes.get_last_error()}")
        stream.write(head)
        stream.seek(size - len(tail))
        stream.write(tail)
    assert source.stat().st_size == size
    before = source.stat().st_mtime_ns
    params = {"root": "vault-v1", "path": "large.xml", "page": 3}
    for view, expected, start in [("head", head, 0), ("tail", tail, size - 100_000)]:
        response = client.get("/api/vault/preview", params={**params, "view": view})
        assert response.status_code == 200
        doc = response.json()
        assert doc["text"].encode() == expected
        assert doc["size"] == size
        assert doc["byte_start"] == start
        assert doc["byte_end"] == start + 100_000
        assert doc["partial"] is True
        assert doc["view"] == view
        assert doc["decoding_errors"] is False
        assert doc["encoding"] == "utf-8"
    # The existing raw protection remains in effect; Head/Tail did not raise its cap.
    assert client.get("/api/vault/raw", params=params).status_code == 413
    assert source.stat().st_mtime_ns == before


@pytest.mark.parametrize("content", [b"", b"Short text"])
@pytest.mark.parametrize("view", ["head", "tail"])
def test_head_tail_small_and_empty_files(vault, content, view):
    client, root = vault
    (root / "small.txt").write_bytes(content)
    doc = client.get("/api/vault/preview", params={
        "root": "vault-v1", "path": "small.txt", "view": view,
    }).json()
    assert doc["text"] == content.decode()
    assert (doc["byte_start"], doc["byte_end"], doc["size"]) == (0, len(content), len(content))
    assert doc["partial"] is False


def test_byte_windows_report_split_utf8_and_preserve_pages(vault):
    client, root = vault
    # Head ends inside the euro sign; Tail begins inside the same character.
    data = b"x" * 99_999 + "€".encode() + b"y" * 99_999
    (root / "unicode.txt").write_bytes(data)
    params = {"root": "vault-v1", "path": "unicode.txt"}
    for view in ("head", "tail"):
        doc = client.get("/api/vault/preview", params={**params, "view": view}).json()
        assert doc["decoding_errors"] is True
        assert "\ufffd" in doc["text"]
        assert doc["byte_end"] - doc["byte_start"] == 100_000
        assert "split" in doc["boundary_note"]
    page = client.get("/api/vault/preview", params={**params, "page": 2}).json()
    assert page["view"] == "page"
    assert page["page"] == 2
    assert page["byte_start"] == 100_000
    assert page["byte_end"] == 200_000
    assert page["text"] == data[100_000:200_000].decode("utf-8", errors="replace")


def test_archive_head_and_paging_work_but_tail_is_explicitly_unavailable(vault):
    client, root = vault
    content = b"A" * 100_000 + b"B" * 30
    with zipfile.ZipFile(root / "paged.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("messages.txt", content)
    params = {"root": "vault-v1", "path": "paged.zip", "entry": "messages.txt"}
    assert client.get("/api/vault/preview", params={**params, "view": "head"}).json()["text"] == "A" * 100_000
    assert client.get("/api/vault/preview", params={**params, "page": 2}).json()["text"] == "B" * 30
    response = client.get("/api/vault/preview", params={**params, "view": "tail"})
    assert response.status_code == 422
    assert "sequential decompression" in response.json()["detail"]


def test_head_tail_does_not_replace_structured_handler(vault):
    client, _root = vault
    params = {"root": "vault-v1", "path": "table.csv", "view": "head"}
    response = client.get("/api/vault/preview", params=params)
    assert response.status_code == 422
    assert "existing preview" in response.json()["detail"]
    assert client.get("/api/vault/preview", params={**params, "view": "unknown"}).status_code == 422
