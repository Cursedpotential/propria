"""Authorized catalog prefixes follow the real wildcard-expanded vault mount."""
import json

import pytest
from fastapi.testclient import TestClient

from propria_containerkit.api import configured_roots, create_app, resolve_scoped, superindex_prefix, visible_scan_roots
from propria_containerkit.workspace import WorkspaceConfig


PREFIX = "archive/vault/v1/"


def test_expanded_vault_roots_inherit_exact_folder_prefix(tmp_path):
    """The deployed wildcard shape maps Evidence and transcript to their own catalog subtrees."""
    for folder in ("Evidence", "transcript", "Phone Records"):
        (tmp_path / folder).mkdir()
    roots = configured_roots({"CS_SCAN_ROOTS_JSON": json.dumps({"vault-v1": str(tmp_path) + "/*"})})
    for folder in ("Evidence", "transcript", "Phone Records"):
        assert superindex_prefix("vault-v1/" + folder, roots, {"vault-v1": PREFIX}) == PREFIX + folder + "/"
    root, sub, _ = resolve_scoped(roots, "vault-v1/transcript", "mattsalem85")
    assert superindex_prefix(root, roots, {"vault-v1": PREFIX}) + sub + "/" == PREFIX + "transcript/mattsalem85/"
    assert superindex_prefix("vault-v1", roots, {"vault-v1": PREFIX}) == PREFIX


def test_explicit_child_mapping_takes_priority(tmp_path):
    roots = {"vault-v1/Evidence": tmp_path.resolve()}
    prefixes = {"vault-v1": PREFIX, "vault-v1/Evidence": "explicit/authorized/"}
    assert superindex_prefix("vault-v1/Evidence", roots, prefixes) == "explicit/authorized/"


def test_nearest_matching_parent_prefix_wins(tmp_path):
    roots = {"vault": tmp_path.resolve(), "vault/export": (tmp_path / "export").resolve(),
             "vault/export/nested": (tmp_path / "export" / "nested").resolve()}
    prefixes = {"vault": "original/", "vault/export": "selected/export/"}
    assert superindex_prefix("vault/export/nested", roots, prefixes) == "selected/export/nested/"


def test_unknown_and_similarly_named_roots_do_not_inherit(tmp_path):
    roots = {"vault-v1/Evidence": (tmp_path / "Evidence").resolve()}
    prefixes = {"vault-v1": PREFIX}
    assert superindex_prefix("vault-v1/Unknown", roots, prefixes) is None
    assert superindex_prefix("vault-v10/Evidence", roots, prefixes) is None
    assert superindex_prefix("unmounted", roots, {"unmounted": PREFIX}) is None


def test_different_mount_path_cannot_inherit_by_name(tmp_path):
    roots = {"vault-v1": (tmp_path / "vault").resolve(),
             "vault-v1/Evidence": (tmp_path / "elsewhere").resolve()}
    assert superindex_prefix("vault-v1/Evidence", roots, {"vault-v1": PREFIX}) is None


def test_path_traversal_in_root_name_cannot_inherit(tmp_path):
    roots = {"vault-v1": (tmp_path / "vault").resolve(),
             "vault-v1/../outside": (tmp_path / "outside").resolve()}
    assert superindex_prefix("vault-v1/../outside", roots, {"vault-v1": PREFIX}) is None


def test_wildcard_root_lists_loose_files_and_preserves_child_routes(tmp_path):
    vault = tmp_path / "vault"
    child = vault / "Evidence"
    child.mkdir(parents=True)
    (vault / "loose.txt").write_text("original source", encoding="utf-8")
    (child / "nested.txt").write_text("nested source", encoding="utf-8")
    roots = configured_roots({"CS_SCAN_ROOTS_JSON": json.dumps({"vault-v1": str(vault) + "/*"})})
    assert roots == {"vault-v1": vault.resolve(), "vault-v1/Evidence": child.resolve()}
    app = create_app(config=WorkspaceConfig(data_dir=tmp_path / "workspace"), scan_roots=roots)
    # These routes use only the real filesystem; no database connection or substituted workspace.
    client = TestClient(app)
    assert client.get("/api/scan-roots").json() == [{"id": "vault-v1", "name": "vault-v1", "exists": True}]
    listing = client.get("/api/tree", params={"root": "vault-v1"})
    assert listing.status_code == 200
    assert [(row["name"], row["kind"]) for row in listing.json()["entries"]] == [
        ("Evidence", "dir"), ("loose.txt", "file")]
    alias = client.get("/api/tree", params={"root": "vault-v1/Evidence"})
    assert alias.status_code == 200 and alias.json()["entries"][0]["name"] == "nested.txt"
    assert client.get("/api/tree", params={"root": "vault-v1", "path": "../"}).status_code == 403
    assert (vault / "loose.txt").read_text(encoding="utf-8") == "original source"


def test_root_list_keeps_differently_mounted_aliases_and_missing_bases(tmp_path):
    roots = {"vault": (tmp_path / "vault").resolve(),
             "vault/Evidence": (tmp_path / "different").resolve()}
    assert visible_scan_roots(roots) == roots
    missing = tmp_path / "missing"
    assert configured_roots({"CS_SCAN_ROOTS_JSON": json.dumps({"vault": str(missing) + "/*"})}) == {
        "vault": missing.resolve()}


def test_wildcard_never_authorizes_a_child_link_outside_its_base(tmp_path):
    vault = tmp_path / "vault"
    outside = tmp_path / "outside"
    vault.mkdir()
    outside.mkdir()
    try:
        (vault / "escape").symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlinks unavailable: {exc}")
    roots = configured_roots({"CS_SCAN_ROOTS_JSON": json.dumps({"vault-v1": str(vault) + "/*"})})
    assert "vault-v1/escape" not in roots
    with pytest.raises(PermissionError):
        resolve_scoped(roots, "vault-v1", "escape")
    with pytest.raises(PermissionError):
        resolve_scoped(roots, "vault-v1/escape", "")


@pytest.mark.parametrize("legacy_first", [False, True])
def test_tree_cache_preserves_each_root_relative_path(tmp_path, legacy_first):
    """Both root spellings return usable paths, regardless of which fills the cache first."""
    vault = tmp_path / "vault"
    folder = vault / "Evidence" / "Call data" / "SMS Backup & Restore Data"
    (folder / "attachments").mkdir(parents=True)
    (folder / "source.txt").write_text("Original source bytes", encoding="utf-8")
    roots = configured_roots({"CS_SCAN_ROOTS_JSON": json.dumps({"vault-v1": str(vault) + "/*"})})
    app = create_app(config=WorkspaceConfig(data_dir=tmp_path / "workspace"), scan_roots=roots)
    client = TestClient(app)
    scopes = [
        ("vault-v1", "Evidence/Call data/SMS Backup & Restore Data"),
        ("vault-v1/Evidence", "Call data/SMS Backup & Restore Data"),
    ]
    if legacy_first:
        scopes.reverse()
    for root, subpath in scopes + scopes:
        response = client.get("/api/tree", params={"root": root, "path": subpath})
        assert response.status_code == 200
        body = response.json()
        assert (body["root"], body["path"]) == (root, subpath)
        assert {row["path"] for row in body["entries"]} == {
            subpath + "/attachments", subpath + "/source.txt"}
        for row in body["entries"]:
            _, _, resolved = resolve_scoped(roots, root, row["path"])
            assert resolved == folder / row["name"]
            assert resolved.exists()
    assert (folder / "source.txt").read_text(encoding="utf-8") == "Original source bytes"


def test_warmed_folder_cache_keeps_requested_relative_prefix(tmp_path):
    """Root warming with an empty subpath cannot strip the prefix from a later listing."""
    from propria_containerkit.api import list_folder

    folder = tmp_path / "Evidence"
    folder.mkdir()
    (folder / "source.txt").write_text("Source", encoding="utf-8")
    assert list_folder(folder, "")[0]["path"] == "source.txt"
    assert list_folder(folder, "Evidence")[0]["path"] == "Evidence/source.txt"
    assert list_folder(folder, "")[0]["path"] == "source.txt"
# Byline: Claude Code · Opus 5.5 · 2026-11-12 (fixtures follow the B2 prefix rename consignatio/ -> archive/)
