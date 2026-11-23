"""The move's catalog side on the real embedded engine: relocate, keep relocated members, record hidden sources.

A placement is a move (Matt 2026-11-23: "ITS A MOVE"). After publication, ``PlacementStore.relocate`` points the
package members at their new home; a later membership commit must not put the old location back; a hidden source
is recorded and pins later adoptions and plans to the home. Fixture catalog metadata only; no B2 or live store.
Byline: Claude Code · Opus 5.5 · 2026-11-23.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from propria_containerkit.membership import MembershipError, keep_relocated
from propria_containerkit.pins import PLACEMENT_MOVE, placed_pins
from propria_containerkit.placement import PlacementStore
from propria_containerkit.sessions import SessionManager
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, digest_id
from test_placement_engine import plan, proposal, publication, reserve, target


@pytest.fixture
def placement(tmp_path: Path):
    """A real embedded workspace with the package documents on, as on the hosted store."""
    from test_native_surrealkv import require_native

    require_native()
    SessionManager.reset()
    data = tmp_path / "db"
    ws = SurrealWorkspace(WorkspaceConfig(url="surrealkv://" + (data / "surrealkv").as_posix(), data_dir=data,
                                          namespace="studio_test", database="workspace")).connect()
    ws.enable_documents()
    assert ws.documents_ready, ws.document_error
    yield PlacementStore(ws)
    ws.close()
    SessionManager.reset()


def published(store, name="one", paths=("kept.txt",)):
    """Adopt, plan, reserve and publish one synthetic container; return (head, plan, receipt)."""
    head = target(store, name, paths)
    saved = plan(store, head, directory=name + "/home")
    reserve(store, saved)
    proof = publication(saved)
    store.publish(saved["plan_id"], saved["plan_digest"], proof)
    return head, saved, proof


def package_members(store, package_id):
    """The package's members on the cs_package row and on the adopted package document."""
    row = store.ws.get_package(package_id)["payload"]["members"]
    doc = store.ws.package_document(package_id, member_limit=50)["members"]
    return row, doc


def test_relocate_points_members_home_and_is_idempotent(placement):
    """Relocate rewrites uri on the row and the document, keeps where it came from, and a second run changes nothing."""
    head, saved, proof = published(placement)
    pid = "package_one"
    before, _ = package_members(placement, pid)
    first = placement.relocate(saved["plan_id"], saved["plan_digest"])
    row, doc = package_members(placement, pid)
    destination = saved["members"][0]["destination"]
    assert row == doc and row[0]["uri"] == "b2://salem-data/" + destination
    assert row[0]["version_id"] == proof["members"][0]["destination_version"]
    assert row[0]["moved_from"] == {"key": saved["members"][0]["key"], "version": saved["members"][0]["b2_version"],
                                    "plan_id": saved["plan_id"], "uri": before[0]["uri"],
                                    "original_uri": before[0]["uri"]}
    assert first["members"][0]["member_index"] == 0 and first["package_ids"] == [pid]
    again = placement.relocate(saved["plan_id"], saved["plan_digest"])
    assert again["relocated_at"] == first["relocated_at"]
    assert package_members(placement, pid) == (row, doc)
    status = placement.get(saved["plan_id"])["status"]
    assert status["relocated"] is True and status["source_retained"] is True and status["sources_removed"] == 0


def test_a_later_membership_commit_keeps_the_relocated_members(placement):
    """The committed definition still names the old location; a later commit must not put it back."""
    head, saved, _ = published(placement)
    placement.relocate(saved["plan_id"], saved["plan_digest"])
    relocated, _ = package_members(placement, "package_one")
    added = proposal(placement, "added", ("a-new.txt",))
    from test_placement_engine import accept
    newer = accept(placement, head, "add-package", added)
    entry = next(e for e in placement.membership.page(head["container_id"])["entries"]
                 if e["package_id"] == "package_one")
    placement.membership.edit(head["container_id"], {"request_key": "touch", "expected_membership_revision":
                              newer["membership_revision"], "edits": [{"operation": "set_relative_path",
                              "association_id": entry["association_id"], "path": "moved/kept.txt"}]},
                              actor="owner", approved_by="matt")
    row, doc = package_members(placement, "package_one")
    assert row == doc == relocated
    # History keeps the original location.
    _, _, packages = placement.membership.snapshot(head["container_id"], head["membership_revision"])
    assert packages["package_one"]["definition"]["members"][0]["uri"].startswith("b2://salem-data/archive/")


def test_relocate_refuses_a_file_no_package_member_names(placement):
    """A packaged file that matches no member is refused with its path, so its source is never hidden."""
    head, saved, _ = published(placement)
    payload = placement.ws.get_package("package_one")["payload"]
    payload["members"][0]["uri"] = "b2://salem-data/elsewhere/kept.txt"
    placement.ws._query("UPDATE $r SET payload = $p;", {"r": placement.ws._rid("cs_package", "package_one"),
                                                         "p": payload})
    with pytest.raises(MembershipError, match="kept.txt"):
        placement.relocate(saved["plan_id"], saved["plan_digest"])
    assert placement.relocation(saved["plan_id"]) is None


def test_hidden_source_is_recorded_and_pins_point_home(placement):
    """A recorded removal flips source_retained and pins later adoptions to the verified destination."""
    head, saved, proof = published(placement)
    placement.relocate(saved["plan_id"], saved["plan_digest"])
    row = placement.record_source_removal(saved["plan_id"], saved["plan_digest"], 0,
                                          {"state": "hidden", "delete_marker_version": "marker-1"})
    member = saved["members"][0]
    assert (row["key"], row["source_version"], row["delete_marker_version"]) == (member["key"], member["b2_version"],
                                                                                  "marker-1")
    assert placement.record_source_removal(saved["plan_id"], saved["plan_digest"], 0,
                                           {"state": "already_hidden"})["removed_at"] == row["removed_at"]
    status = placement.get(saved["plan_id"])["status"]
    assert status["source_retained"] is False and status["sources_removed"] == 1
    assert placement.list_plans(head["container_id"])[0]["members"][0]["source_removed"] is True
    publications, removals = placement.membership.placement_records(head["container_id"])
    pins = placed_pins(publications, removals)
    oid = member["source_refs"][0]["observation_id"]
    assert pins[oid]["key"] == member["destination"] and pins[oid]["resolution_basis"] == PLACEMENT_MOVE
    assert pins[oid]["object_version_id"] == proof["members"][0]["destination_version"]
    assert placed_pins(publications)[oid]["key"] == member["key"]  # without the removal: the source


def test_replan_after_a_move_keeps_the_file_home_and_passes_its_reservation(placement):
    """Adding a package after a move: the moved file is planned at its home (key == destination) and reserved."""
    head, saved, proof = published(placement, paths=("z-existing.txt",))
    placement.relocate(saved["plan_id"], saved["plan_digest"])
    placement.record_source_removal(saved["plan_id"], saved["plan_digest"], 0, {"state": "hidden"})
    from test_placement_engine import accept, volume
    newer = accept(placement, head, "add-package", proposal(placement, "added", ("a-new.txt",)))
    publications, removals = placement.membership.placement_records(head["container_id"])
    moved = {oid: row for oid, row in placed_pins(publications, removals).items()
             if row["resolution_basis"] == PLACEMENT_MOVE}
    assert len(moved) == 1
    second = placement.plan(head["container_id"], {"request_key": "second", "membership_revision":
                            newer["membership_revision"], "container_directory": "one/home"}, volume(),
                            actor="owner", resolved_sources=moved)
    home = next(m for m in second["members"] if m["path"] == "one/z-existing.txt")
    assert home["key"] == home["destination"] == saved["members"][0]["destination"]
    assert home["b2_version"] == proof["members"][0]["destination_version"]
    assert home["prior_placement"]["moved_from"] == {"key": saved["members"][0]["key"],
                                                     "b2_version": saved["members"][0]["b2_version"]}
    assert reserve(placement, second)["status"]["state"] == "reserved"
    reservation = placement.ws._read("cs_meta", digest_id("placement-destination", home["destination"]))
    assert reservation["plan_id"] == second["plan_id"] and reservation["source_key"] == home["destination"]


def test_relocate_a_member_adopted_from_a_mount_path(placement):
    """The live shape: a member adopted as file:///mnt/... (unpinned), planned through its Unity pin, relocates home."""
    from propria_containerkit.models import Container, DiscoveryReport, InventoryRow, Package, PackageMember
    from test_placement_engine import accept, volume

    uri = "file:///mnt/b2-vault-v1/chats/chatgpt/_TO_SORT/export.zip"
    placement.ws.save_report(DiscoveryReport(
        containers=[Container("scan_mount", "generic", None, "mount", "candidate", members=["export.zip"])],
        packages=[Package("package_mount", "scan_mount", "files", "mount", "candidate",
                          members=[PackageMember(uri, "primary", "export.zip")])],
        inventory=[InventoryRow(uri, "export.zip", 495086)]))
    created = placement.membership.create({"request_key": "mount", "label": "mount"}, actor="owner",
                                          approved_by="matt")
    head = accept(placement, created, "adopt-mount", "package_mount")
    bundle = placement.membership.bundle(head["container_id"], head["membership_revision"])
    source = bundle["included_associations"][0]["source"]
    assert source["source_locator"] == uri and source["version_state"] != "pinned"
    indexed = {source["observation_id"]: {"bucket": "salem-data", "key": "archive/vault/v1/chats/export.zip",
                                          "object_version_id": "unity-v1", "size": 495086}}
    saved = placement.plan(head["container_id"], {"request_key": "mount-plan", "membership_revision":
                           head["membership_revision"], "container_directory": "mount/home"}, volume(),
                           actor="owner", resolved_sources=indexed)
    reserve(placement, saved)
    proof = publication(saved)
    placement.publish(saved["plan_id"], saved["plan_digest"], proof)
    placement.relocate(saved["plan_id"], saved["plan_digest"])
    row, doc = package_members(placement, "package_mount")
    assert row == doc and row[0]["uri"] == "b2://salem-data/" + saved["members"][0]["destination"]
    assert row[0]["moved_from"]["original_uri"] == uri
    assert row[0]["moved_from"]["key"] == "archive/vault/v1/chats/export.zip"


def test_a_file_moved_twice_pins_to_its_newest_home():
    """Moved, then moved again from its first home: the pin follows to the second home, not the hidden first one."""
    first = {"bucket": "salem-data", "key": "archive/a.txt", "b2_version": "s1", "size": 3,
             "destination": "vault/propria-containers/x/one/a.txt", "destination_version": "d1",
             "source_refs": [{"observation_id": "obs"}]}
    second = {"bucket": "salem-data", "key": first["destination"], "b2_version": "d1", "size": 3,
              "destination": "vault/propria-containers/x/two/a.txt", "destination_version": "d2",
              "indexed_source": {"bucket": "salem-data", "key": first["destination"], "object_version_id": "d1",
                                 "size": 3, "resolution_basis": PLACEMENT_MOVE},
              "source_refs": [{"observation_id": "obs"}]}
    import json as _json
    publications = [{"published_at": "1", "receipt_json": _json.dumps({"plan_id": "p1", "members": [first]})},
                    {"published_at": "2", "receipt_json": _json.dumps({"plan_id": "p2", "members": [second]})}]
    removals = [{"key": "archive/a.txt", "source_version": "s1"}, {"key": first["destination"], "source_version": "d1"}]
    pin = placed_pins(publications, removals)["obs"]
    assert (pin["key"], pin["object_version_id"], pin["resolution_basis"]) == (second["destination"], "d2",
                                                                               PLACEMENT_MOVE)
    # Re-planned at home without moving (key == destination, nothing hidden by the second plan): stays at home.
    stayed = second | {"destination": first["destination"], "destination_version": "d1"}
    publications[1]["receipt_json"] = _json.dumps({"plan_id": "p2", "members": [stayed]})
    pin = placed_pins(publications, removals[:1])["obs"]
    assert (pin["key"], pin["object_version_id"], pin["resolution_basis"]) == (first["destination"], "d1",
                                                                               PLACEMENT_MOVE)


def test_keep_relocated_matches_original_uri_pointer_and_role():
    """Only the member whose original location, record pointer and role match is replaced."""
    moved = {"uri": "b2://salem-data/home/a.txt", "role": "primary", "record_pointer": None,
             "moved_from": {"original_uri": "file:///mnt/a.txt"}}
    members = [{"uri": "file:///mnt/a.txt", "role": "primary", "record_pointer": None},
               {"uri": "file:///mnt/a.txt", "role": "support", "record_pointer": None},
               {"uri": "file:///mnt/b.txt", "role": "primary", "record_pointer": None}]
    assert keep_relocated(members, [moved]) == [moved, members[1], members[2]]
    assert keep_relocated(members, []) == members
