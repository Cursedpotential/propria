"""File-backed API checks for previews before a source has a discovered package."""
import zipfile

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
