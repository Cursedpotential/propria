"""A package from any file or folder Matt selects, with its dependent files, the type he assigns, in one approval.

> _Byline: Claude Code · Opus 5.5 · 2026-11-21 (task searchpkg)_

Matt, 2026-11-21 01:23: "I can select any file or any directory. Assign it a package type. And add it to a container.
Through search." Real embedded SurrealKV store and the real app over a folder of files made here (no case data); the
package types are the real format registry (``modules/Probata/probata/registry/formats.yaml``), and no type ID is
written in this file. Purged with pytest's ``tmp_path``.
"""
from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.membership import MembershipStore
from propria_containerkit.package_types import PackageTypes, sniffed_format
from propria_containerkit.selection import expand

from test_candidates_only import cfg, connected, count

pytest.importorskip("surrealdb")
pytest.importorskip("surrealdb_embedded")

REGISTRY = Path(__file__).resolve().parents[3] / "Probata" / "probata" / "registry" / "formats.yaml"
AGENT, MATT = {"X-Test-Subject": "agent-1"}, {"X-Test-Subject": "matt-uid"}


@pytest.fixture
def source(tmp_path) -> Path:
    """A small source folder: an SMS backup with attachments/, a lone document, an HTML page with its _files folder,
    a ZIP, and a folder of loose files."""
    root = tmp_path / "src"
    (root / "phone" / "attachments").mkdir(parents=True)
    (root / "phone" / "sms-20250101120000.xml").write_text("<smses count='0'/>", encoding="utf8")
    (root / "phone" / "attachments" / "IMG_1.jpg").write_bytes(b"jpg")
    (root / "docs" / "page_files").mkdir(parents=True)
    (root / "docs" / "report.txt").write_text("report", encoding="utf8")
    (root / "docs" / "page.html").write_text("<html/>", encoding="utf8")
    (root / "docs" / "page_files" / "style.css").write_text("x", encoding="utf8")
    (root / "zips").mkdir()
    with zipfile.ZipFile(root / "zips" / "export.zip", "w") as z:
        z.writestr("inner/a.txt", "a")
    (root / "loose" / "sub").mkdir(parents=True)
    (root / "loose" / "one.txt").write_text("1", encoding="utf8")
    (root / "loose" / "sub" / "two.txt").write_text("2", encoding="utf8")
    return root


@pytest.fixture
def client(tmp_path, source, monkeypatch):
    """The app with the source folder as root ``src`` (key prefix '' = the whole bucket) and the real registry."""
    if not REGISTRY.is_file():
        pytest.skip("format registry not in this checkout")
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    monkeypatch.setenv("CS_SUPERINDEX_PREFIXES_JSON", '{"src": ""}')
    ws = connected(tmp_path)
    # These files were made here, so Unity's copy-quality index holds none of them (2026-11-24: every listing asks).
    app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"src": source}, format_registry=REGISTRY,
                     quality_lookup=lambda keys: {})

    @app.middleware("http")
    async def subject(request: Request, call_next):
        if request.headers.get("X-Test-Subject"):
            request.state.subject_uid = request.headers["X-Test-Subject"]
        return await call_next(request)

    with TestClient(app) as c:
        yield c, ws


def a_type(c) -> str:
    """The first package type the registry lists (read from the route, never written here)."""
    listed = c.get("/api/package-types").json()
    assert listed["configured"] and listed["types"]
    return listed["types"][0]["id"]


def test_a_file_brings_its_dependent_folder_and_a_dependent_brings_its_file(source):
    roots = {"src": source}
    xml = expand(roots, [{"root_id": "src", "path": "phone/sms-20250101120000.xml"}])
    assert {f["path"]: f["dependent"] for f in xml["files"]} == {
        "sms-20250101120000.xml": False, "attachments/IMG_1.jpg": True}
    assert xml["folder"] == "phone"
    inner = expand(roots, [{"root_id": "src", "path": "phone/attachments/IMG_1.jpg"}])
    assert {f["path"]: f["dependent"] for f in inner["files"]} == {
        "sms-20250101120000.xml": True, "attachments/IMG_1.jpg": False}
    page = expand(roots, [{"root_id": "src", "path": "docs/page.html"}])
    assert {f["path"] for f in page["files"]} == {"page.html", "page_files/style.css"}
    lone = expand(roots, [{"root_id": "src", "path": "docs/report.txt"}])
    assert [f["path"] for f in lone["files"]] == ["report.txt"]


def test_a_zip_is_one_file_and_a_folder_is_its_contents(source):
    roots = {"src": source}
    zipped = expand(roots, [{"root_id": "src", "path": "zips/export.zip"}])
    assert [f["path"] for f in zipped["files"]] == ["export.zip"] and zipped["file_count"] == 1
    folder = expand(roots, [{"root_id": "src", "path": "loose"}])
    assert sorted(f["path"] for f in folder["files"]) == ["loose/one.txt", "loose/sub/two.txt"]
    assert not any(f["dependent"] for f in folder["files"])


def test_a_selection_outside_the_root_or_of_the_root_itself_is_refused(source):
    from propria_containerkit.membership import MembershipError
    with pytest.raises(MembershipError):
        expand({"src": source}, [{"root_id": "src", "path": "../escape"}])
    with pytest.raises(MembershipError):
        expand({"src": source}, [{"root_id": "src", "path": ""}])


def test_a_search_key_is_located_under_the_whole_bucket_root(client):
    c, _ = client
    hit = c.get("/api/vault/locate", params={"key": "b2:salem-data/phone/sms-20250101120000.xml"}).json()
    assert hit == {"root_id": "src", "path": "phone/sms-20250101120000.xml", "kind": "file"}
    assert c.get("/api/vault/locate", params={"key": "loose"}).json()["kind"] == "directory"
    assert c.get("/api/vault/locate", params={"key": "not/here.txt"}).status_code == 404


def test_one_approval_makes_a_typed_package_from_a_selection(client):
    c, ws = client
    kind = a_type(c)
    made = c.post("/api/proposals/blocks", headers=MATT, json={"request_key": "sel-1", "blocks": [
        {"block": "container", "mode": "create", "label": "SEL-TEST"},
        {"block": "selection", "items": [{"root_id": "src", "path": "phone/sms-20250101120000.xml"}],
         "label": "SMS-TEST"}]})
    assert made.status_code == 202, made.text
    pid = made.json()["proposal_id"]
    assert count(ws, "container") == 0 and count(ws, "package") == 0  # proposing writes no container or package
    detail = c.get(f"/api/proposals/{pid}").json()
    block = detail["blocks"][1]
    assert block["block"] == "selection" and block["file_count"] == 2
    assert {f["source_path"]: f["dependent"] for f in block["files"]} == {
        "phone/sms-20250101120000.xml": False, "phone/attachments/IMG_1.jpg": True}
    # No type yet: the approval asks for one; an unknown type is refused; the hard rule refuses leaving a dependent.
    no_type = c.post(f"/api/proposals/{pid}/approve", headers=MATT, json={})
    assert no_type.status_code == 422 and no_type.json()["error"]["code"] == "package_format_required"
    bad = c.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"blocks": [
        {"block": "selection", "selection_id": block["selection_id"], "package_format": "no-such-type"}]})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_package_format"
    dependent = next(f["member_id"] for f in block["files"] if f["dependent"])
    ripped = c.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"blocks": [
        {"block": "selection", "selection_id": block["selection_id"], "package_format": kind,
         "exclude_member_ids": [dependent]}]})
    assert ripped.status_code == 422 and ripped.json()["error"]["code"] == "dependent_files_split"
    assert c.post(f"/api/proposals/{pid}/approve", headers=AGENT, json={}).status_code == 403
    ok = c.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"blocks": [
        {"block": "selection", "selection_id": block["selection_id"], "package_format": kind}]})
    assert ok.status_code == 200, ok.text
    cid = ok.json()["container_id"]
    _, entries, packages = MembershipStore(ws).snapshot(cid)
    (definition,) = [p["definition"] for p in packages.values()]
    assert definition["package_format"] == kind and definition["folder"] == "SMS-TEST"
    assert sorted(e["container_relative_path"] for e in entries) == [
        "SMS-TEST/attachments/IMG_1.jpg", "SMS-TEST/sms-20250101120000.xml"]
    # The one field reaches the adopted package's document, where processing reads it.
    (package_id,) = list(packages)
    assert ws.package_document(package_id)["package_format"] == kind
    # Reshaping after the container exists keeps the hard rules: the attachment alone cannot be left out ...
    head = MembershipStore(ws).page(cid)["membership_revision"]
    attachment = next(e for e in entries if e["container_relative_path"].endswith("IMG_1.jpg"))
    alone = c.post(f"/api/containers/{cid}/membership", headers=MATT, json={
        "request_key": "out-1", "expected_membership_revision": head,
        "member_decisions": [{"association_id": attachment["association_id"], "decision": "exclude"}]})
    assert alone.status_code == 422 and alone.json()["error"]["code"] == "dependent_files_split"
    # ... the XML and its attachment leave together, and come back together; a folder change keeps the file's name.
    both = [{"association_id": e["association_id"], "decision": "exclude"} for e in entries]
    out = c.post(f"/api/containers/{cid}/membership", headers=MATT, json={
        "request_key": "out-2", "expected_membership_revision": head, "member_decisions": both})
    assert out.status_code == 200, out.text
    back = c.post(f"/api/containers/{cid}/membership", headers=MATT, json={
        "request_key": "in-1", "expected_membership_revision": out.json()["membership_revision"],
        "member_decisions": [dict(d, decision="include") for d in both],
        "edits": [{"operation": "set_relative_path", "association_id": attachment["association_id"],
                   "path": "SMS-TEST/media/IMG_1.jpg"}]})
    assert back.status_code == 200, back.text
    assert c.post(f"/api/containers/{cid}/membership", headers=AGENT, json={
        "request_key": "agent", "expected_membership_revision": back.json()["membership_revision"],
        "member_decisions": [{"association_id": attachment["association_id"], "decision": "exclude"}]}).status_code == 403


def test_one_file_in_two_selection_blocks_is_refused(client):
    c, _ = client
    kind = a_type(c)
    made = c.post("/api/proposals/blocks", headers=MATT, json={"request_key": "sel-2", "blocks": [
        {"block": "container", "mode": "create", "label": "SEL-TWO"},
        {"block": "selection", "items": [{"root_id": "src", "path": "loose"}], "label": "A", "package_format": kind},
        {"block": "selection", "items": [{"root_id": "src", "path": "loose/one.txt"}], "label": "B",
         "package_format": kind}]})
    assert made.status_code == 202, made.text
    refused = c.post(f"/api/proposals/{made.json()['proposal_id']}/approve", headers=MATT, json={})
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "file_split"


def test_the_type_list_is_the_registry_and_aliases_resolve():
    if not REGISTRY.is_file():
        pytest.skip("format registry not in this checkout")
    types = PackageTypes(REGISTRY)
    listed = types.list()
    assert listed["configured"] and listed["version"]
    for item in listed["types"]:
        assert types.resolve(item["id"]) == item["id"]
        for alias in item["aliases"]:
            assert types.resolve(alias) == item["id"]
    assert PackageTypes(None).list()["configured"] is False or PackageTypes(None).path is not None
    assert sniffed_format({"identity": {"fingerprint": {"format": "x"}}}) == "x"
    assert sniffed_format({"package_format": "y", "identity": {"format": "x"}}) == "y"


def test_items_named_under_two_roots_become_one_package_under_the_root_holding_both(source):
    """A search hit under the whole-bucket root and a Browse row under a narrower root share one block."""
    roots = {"src": source, "phone": source / "phone"}
    both = expand(roots, [{"root_id": "src", "path": "phone/sms-20250101120000.xml"},
                          {"root_id": "phone", "path": "attachments/IMG_1.jpg"}])
    assert both["root_id"] == "phone" and both["folder"] == ""
    assert sorted(f["path"] for f in both["files"]) == ["attachments/IMG_1.jpg", "sms-20250101120000.xml"]
    wide = expand(roots, [{"root_id": "phone", "path": "attachments/IMG_1.jpg"}, {"root_id": "src", "path": "docs/report.txt"}])
    assert wide["root_id"] == "src"


def test_a_hidden_item_brings_its_hidden_files(source):
    (source / ".hidden").mkdir()
    (source / ".hidden" / "a.txt").write_text("a", encoding="utf8")
    hidden = expand({"src": source}, [{"root_id": "src", "path": ".hidden"}])
    assert [f["path"] for f in hidden["files"]] == [".hidden/a.txt"] and hidden["include_hidden"] is True
