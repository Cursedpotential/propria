"""Upload batches: placed by Matt straight into a container as one package of the type he picks, pinned, no detector.

> _Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload)_

Matt, 2026-11-23 10:24: skip "the detection process and the candidate process and just allow me to place it in the in
the container and select what it is". Real embedded SurrealKV store and the real app (no case data); the package types
are the real format registry and no type ID is written here. B2 is not touched: the versions and hashes below stand in
for what the host's CompleteMultipartUpload and the workflow's hash Activity return. Purged with pytest's ``tmp_path``.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_candidates_only import cfg, connected, count

from propria_containerkit.api import create_app
from propria_containerkit.membership import MembershipError, MembershipStore
from propria_containerkit.package_types import PackageTypes
from propria_containerkit.uploads import UploadStore, check_relative_path, object_key

pytest.importorskip("surrealdb")
pytest.importorskip("surrealdb_embedded")

REGISTRY = Path(__file__).resolve().parents[3] / "Probata" / "probata" / "registry" / "formats.yaml"
MATT = "matt-uid"
FILES = {"Export/data.json": 11, "Export/media/photo.jpg": 7, "archive.zip": 5, "Export/empty.txt": 0}


@pytest.fixture
def studio(tmp_path, monkeypatch):
    """The real app on an embedded store; yields (workspace, runner, the first registry type)."""
    if not REGISTRY.is_file():
        pytest.skip("format registry not in this checkout")
    monkeypatch.setenv("CS_OWNER_SUBJECTS", MATT)
    ws = connected(tmp_path)
    (tmp_path / "src").mkdir()
    app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"src": tmp_path / "src"},
                     format_registry=REGISTRY)
    with TestClient(app):
        kind = PackageTypes(REGISTRY).list()["types"][0]["id"]
        yield ws, app.state.proposal_runner, kind


def uploaded(ws, kind: str, *, key: str = "k1", hashed: bool = True, **placement) -> str:
    """A sealed batch of FILES, completed with stand-in versions and (when ``hashed``) recorded hashes."""
    store = UploadStore(ws)
    request = {"request_key": key, "package_type": kind, "package_label": "UPLOAD-PKG-" + key,
               **(placement or {"container_label": "UPLOAD-CTR-" + key})}
    batch = store.create_batch(request, actor=MATT, package_types=PackageTypes(REGISTRY))
    bid = batch["batch_id"]
    for path, size in FILES.items():
        plan = store.plan_file(bid, relative_path=path, size=size, content_type="application/octet-stream")
        row = store.add_file(bid, relative_path=path, size=size, content_type=None, key=plan["key"],
                             upload_id="up-" + path, part_size=64 << 20, part_count=1)
        store.complete_file(bid, row["file_id"], version_id="v-" + path, etag='"e"', size=size)
    store.seal(bid, actor=MATT, workflow_id="wf-" + bid)
    if hashed:
        page = store.files_page(bid, limit=100)
        assert page["next"] is None and len(page["files"]) == len(FILES)
        store.record_hashes(bid, [{"file_id": f["file_id"], "sha256": "ab" * 32, "size": f["size"],
                                   "version_id": f["version_id"]} for f in page["files"]])
    return bid


def test_paths_are_checked_never_rewritten():
    assert check_relative_path("Export/a b/c.json") == "Export/a b/c.json"
    for bad in ("", "/abs", "a/../b", "a//b", "./a", "a\\b", "a\nb", "a\x00b", " a", "a/."):
        with pytest.raises(MembershipError):
            check_relative_path(bad)
    with pytest.raises(MembershipError):
        object_key("uploads/2026-11-23/upl_x/", "a" * 1024)


def test_a_batch_is_placed_as_one_pinned_package_of_the_chosen_type_in_a_new_container(studio):
    ws, runner, kind = studio
    bid = uploaded(ws, kind)
    status, body = runner.place_upload(bid)
    assert status == 200, body
    cid, pid = body["container_id"], body["package_id"]
    assert pid and body["batch_id"] == bid
    head = ws.get_created_container(cid)
    assert head["label"] == "UPLOAD-CTR-k1"
    assert head["payload"]["home_folder"].startswith("UPLOAD-CTR-k1__ctr_")
    entries = MembershipStore(ws).page(cid)["entries"]
    assert len(entries) == len(FILES)
    for entry in entries:
        source = entry["source"]
        assert entry["package_id"] == pid and entry["decision"] == "include"
        assert source["version_state"] == "pinned" and source["provider_version"].startswith("v-")
        assert source["source_locator"].startswith("b2://salem-data/uploads/")
    paths = sorted(e["container_relative_path"] for e in entries)
    # Folder paths are kept below the package's folder (no common folder here: archive.zip sits at the top).
    assert paths == sorted(["UPLOAD-PKG-k1/Export/data.json", "UPLOAD-PKG-k1/Export/media/photo.jpg",
                            "UPLOAD-PKG-k1/archive.zip", "UPLOAD-PKG-k1/Export/empty.txt"])
    package = ws.get_package(pid)
    assert package["payload"]["package_format"] == kind and package["payload"]["group_key"] == "UPLOAD-PKG-k1"
    # No detector ran and no candidate exists: the only package is the adopted one.
    assert count(ws, "cs_package") == 1
    batch = UploadStore(ws).batch(bid)
    assert batch["state"] == "placed" and batch["outcome"]["package_id"] == pid
    # The hash is on the saved observation, where the listing and .propria/ inventory read it.
    occurrence = ws._read("cs_occurrence", entries[0]["source"]["observation_id"])
    assert occurrence["payload"]["sha256"] == "ab" * 32
    again, replay = runner.place_upload(bid)
    assert again == 200 and replay["idempotent"] and replay["package_id"] == pid
    # A late failure report (a lost Activity answer) never turns a placed batch back into a failed one.
    with pytest.raises(MembershipError) as late:
        UploadStore(ws).mark(bid, "failed", error={"code": "x", "message": "late"})
    assert late.value.error["code"] == "batch_placed" and UploadStore(ws).batch(bid)["state"] == "placed"


def test_a_batch_goes_into_an_existing_container(studio):
    ws, runner, kind = studio
    first = uploaded(ws, kind, key="a")
    _, placed = runner.place_upload(first)
    second = uploaded(ws, kind, key="b", container_id=placed["container_id"])
    status, body = runner.place_upload(second)
    assert status == 200, body
    assert body["container_id"] == placed["container_id"] and body["membership_revision"] == 3
    assert count(ws, "cs_package") == 2


def test_nothing_is_adopted_without_every_hash(studio):
    ws, runner, kind = studio
    bid = uploaded(ws, kind, hashed=False)
    with pytest.raises(MembershipError) as refused:
        runner.place_upload(bid)
    assert refused.value.error["code"] == "not_hashed"
    assert count(ws, "cs_package") == 0 and not ws._query(
        "SELECT * FROM cs_container WHERE record_kind = 'working';")


def test_a_retry_hashes_only_the_files_without_a_recorded_hash(studio):
    ws, _, kind = studio
    bid = uploaded(ws, kind, hashed=False)
    store = UploadStore(ws)
    page = store.files_page(bid, limit=2)
    assert len(page["files"]) == 2 and page["next"]
    store.record_hashes(bid, [{"file_id": f["file_id"], "sha256": "cd" * 32, "size": f["size"],
                               "version_id": f["version_id"]} for f in page["files"]])
    again = store.files_page(bid, limit=100)
    done = {f["file_id"] for f in page["files"]}
    assert len(again["files"]) == len(FILES) - 2 and not done & {f["file_id"] for f in again["files"]}
    store.record_hashes(bid, [{"file_id": f["file_id"], "sha256": "cd" * 32, "size": f["size"],
                               "version_id": f["version_id"]} for f in again["files"]])
    assert store.files_page(bid)["files"] == []


def test_a_wrong_hash_record_is_refused(studio):
    ws, _, kind = studio
    bid = uploaded(ws, kind, hashed=False)
    store = UploadStore(ws)
    first = store.files_page(bid)["files"][0]
    with pytest.raises(MembershipError):
        store.record_hashes(bid, [{"file_id": first["file_id"], "sha256": "ab" * 32, "size": first["size"] + 1,
                                   "version_id": first["version_id"]}])
    with pytest.raises(MembershipError):
        store.record_hashes(bid, [{"file_id": first["file_id"], "sha256": "nothex", "size": first["size"],
                                   "version_id": first["version_id"]}])


def test_a_batch_is_checked_before_a_byte_moves(studio):
    ws, _, kind = studio
    store, types = UploadStore(ws), PackageTypes(REGISTRY)
    cases = [
        {"request_key": "x", "package_type": "no-such-type", "package_label": "P1", "container_label": "C1"},
        {"request_key": "x", "package_type": kind, "package_label": "P1", "container_label": "C1",
         "container_id": "ctr_x"},
        {"request_key": "x", "package_type": kind, "package_label": "P1"},
        {"request_key": "x", "package_type": kind, "package_label": "bad name", "container_label": "C1"},
        {"request_key": "x", "package_type": kind, "package_label": "P1", "container_label": "bad.name"},
        {"request_key": "x", "package_type": kind, "package_label": "P1", "container_id": "ctr_unknown"},
    ]
    for request in cases:
        with pytest.raises(MembershipError):
            store.create_batch(request, actor=MATT, package_types=types)
    assert not ws._query("SELECT * FROM cs_meta WHERE kind = 'upload_batch';")


def test_sealing_refuses_open_files_and_another_caller(studio):
    ws, _, kind = studio
    store = UploadStore(ws)
    batch = store.create_batch({"request_key": "s", "package_type": kind, "package_label": "P2",
                                "container_label": "C2"}, actor=MATT, package_types=PackageTypes(REGISTRY))
    bid = batch["batch_id"]
    assert batch["landing_prefix"].startswith("uploads/") and batch["landing_prefix"].endswith(f"/{bid}/")
    with pytest.raises(MembershipError) as empty:
        store.seal(bid, actor=MATT, workflow_id="w")
    assert empty.value.error["code"] == "empty_batch"
    plan = store.plan_file(bid, relative_path="big.bin", size=50 * 10**9, content_type=None)
    row = store.add_file(bid, relative_path="big.bin", size=50 * 10**9, content_type=None, key=plan["key"],
                         upload_id="u", part_size=64 << 20, part_count=746)
    with pytest.raises(MembershipError) as open_file:
        store.seal(bid, actor=MATT, workflow_id="w")
    assert open_file.value.error["code"] == "files_incomplete"
    with pytest.raises(MembershipError):
        store.seal(bid, actor="someone-else", workflow_id="w")
    with pytest.raises(MembershipError):
        store.complete_file(bid, row["file_id"], version_id="v", etag=None, size=1)
    assert store.abort_file(bid, row["file_id"])["state"] == "aborted"
    again = store.plan_file(bid, relative_path="big.bin", size=50 * 10**9, content_type=None)
    assert again["existing"]["state"] == "aborted"
