# Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired); container
# paths without scan folders, 2026-11-13
"""Exercise membership persistence, retries and ownership against the real pinned engine."""
from __future__ import annotations

import copy
from dataclasses import replace

import pytest

from propria_containerkit.listing import ContainerListing
from propria_containerkit.membership import MembershipError, MembershipStore, fingerprint
from propria_containerkit.models import Container, DiscoveryReport, InventoryRow, Package, PackageMember
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig


@pytest.fixture
def membership(tmp_path):
    """Use the repository's real embedded-engine test harness, retaining source fixtures."""
    from test_native_surrealkv import require_native
    require_native()
    with SurrealWorkspace(WorkspaceConfig(data_dir=tmp_path / "state")) as ws:
        yield MembershipStore(ws)


def seed(store):
    """Persist two same-name originals and one explicitly unrelated supporting observation."""
    first, second = "b2://bucket/first/chat.json", "b2://bucket/second/chat.json"
    report = DiscoveryReport(
        containers=[Container("discovered", "ai_chat", None, "Export", "candidate",
                              members=["chat.json", "note.txt"])],
        packages=[Package("p1", "discovered", "ai_conversation", "first", "candidate",
                          members=[PackageMember(first, "primary", "chat.json", "/0")]),
                  Package("p2", "discovered", "ai_conversation", "second", "candidate",
                          members=[PackageMember(second, "primary", "chat.json", "/1")])],
        inventory=[InventoryRow(first, "chat.json", 100, version_id="v1"),
                   InventoryRow(second, "chat.json", 200, version_id="v2"),
                   InventoryRow("b2://bucket/note.txt", "note.txt", 12, version_id="v3")])
    store.ws.save_report(report)
    return report


def create(store, key="one"):
    """Create one named working target through the public membership command."""
    return store.create({"request_key": key, "label": key}, actor="owner")


def accept(store, target, *packages):
    """Adopt exact saved proposal revisions without authoring any source pins in the request."""
    return store.edit(target["container_id"], {
        "request_key": "accept", "expected_membership_revision": target["membership_revision"],
        "packages": [{"proposal_id": pid, "proposal_revision": fingerprint(store.ws.get_package(pid)["payload"])}
                     for pid in packages]}, actor="owner", accept=True)


def test_saved_membership_same_names_exclusion_and_legacy_guard(membership):
    """Same basenames survive; loose files are not implied and exclusion freezes an older revision."""
    seed(membership)
    target = accept(membership, create(membership), "p1", "p2")
    cid = target["container_id"]
    page = membership.page(cid)
    assert len(page["entries"]) == 2
    assert {item["source"]["provider_version"] for item in page["entries"]} == {"v1", "v2"}
    original = copy.deepcopy(membership.bundle(cid, 2))
    entry = page["entries"][0]
    changed = membership.edit(cid, {"request_key": "exclude", "expected_membership_revision": 2,
        "member_decisions": [{"association_id": entry["association_id"], "decision": "exclude"}]}, actor="owner")
    assert changed["counts"]["excluded"] == 1
    assert changed["findings"][0]["code"] == "required_member_excluded"
    assert len(membership.bundle(cid, 3)["included_associations"]) == 1
    assert membership.bundle(cid, 2) == original
    assert not hasattr(membership.ws, "stage_for_platform")  # the legacy Accept is retired (2026-11-11)


def test_retry_conflict_and_restart_readback(membership):
    """An identical retry survives a later head, but stale writes and changed reuse fail."""
    command = {"request_key": "one", "label": "one"}
    target = membership.create(command, actor="owner")
    cid = target["container_id"]
    edit = {"request_key": "edit", "expected_membership_revision": 1, "member_decisions": []}
    first = membership.edit(cid, edit, actor="owner")
    assert membership.edit(cid, edit, actor="owner") == first | {"idempotent": True}
    assert membership.create(command, actor="owner")["membership_revision"] == 1
    with pytest.raises(MembershipError, match="different input"):
        membership.create(command | {"label": "changed"}, actor="owner")
    with pytest.raises(MembershipError, match="Reload"):
        membership.edit(cid, edit | {"request_key": "stale"}, actor="owner")
    cfg = membership.ws.config
    membership.ws.close()
    with SurrealWorkspace(cfg) as reopened:
        assert MembershipStore(reopened).page(cid)["membership_revision"] == 2


def test_reassignment_checks_both_heads_and_preserves_history(membership):
    """A failed reassign changes neither owner; successful reassign preserves the old snapshot."""
    seed(membership)
    source = accept(membership, create(membership), "p1")
    target = create(membership, "two")
    request = {"request_key": "move-owner", "source_container_id": source["container_id"],
               "target_container_id": target["container_id"], "expected_source_revision": 2,
               "expected_target_revision": 1, "expected_package_revision": 1}
    with pytest.raises(MembershipError):
        membership.reassign("p1", request | {"expected_target_revision": 0}, actor="owner")
    assert membership.ws.get_package("p1")["owner_container_id"] == source["container_id"]
    result = membership.reassign("p1", request, actor="owner")
    assert len(result["heads"]) == 2
    assert membership.ws.get_package("p1")["owner_container_id"] == target["container_id"]
    assert membership.page(source["container_id"])["counts"]["packages"] == 0
    assert membership.page(target["container_id"])["counts"]["packages"] == 1
    assert membership.bundle(source["container_id"], 2)["packages"][0]["package_id"] == "p1"


def test_rescan_preserves_owned_packages_and_explicit_exclusions(membership):
    """Detector changes cannot reset accepted ownership, package definition or excluded members."""
    report = seed(membership)
    target = accept(membership, create(membership), "p1")
    cid = target["container_id"]
    aid = membership.page(cid)["entries"][0]["association_id"]
    membership.edit(cid, {"request_key": "exclude", "expected_membership_revision": 2,
                          "member_decisions": [{"association_id": aid, "decision": "exclude"}]}, actor="owner")
    saved = membership.bundle(cid, 3)
    report.packages[0].group_key = "new detector proposal"
    membership.ws.save_report(report)
    assert membership.bundle(cid, 3) == saved
    assert membership.ws.get_package("p1")["owner_container_id"] == cid
    assert membership.ws.get_package("p1")["payload"]["group_key"] == "first"
    with pytest.raises(ValueError, match="membership commands"):
        membership.ws.triage(["p1"], "keep")


def test_http_enumeration_accept_exclude_and_stale_response(membership, tmp_path):
    """Exercise real HTTP routes and real persistence with a scoped complete file listing."""
    from fastapi.testclient import TestClient
    from propria_containerkit.api import create_app
    source = tmp_path / "sources"
    source.mkdir()
    (source / "keep.txt").write_text("keep", encoding="utf-8")
    (source / "leave.txt").write_text("leave", encoding="utf-8")
    (source / ".hidden").write_text("hidden", encoding="utf-8")
    app = create_app(config=membership.ws.config, workspace=membership.ws, scan_roots={"test": source})
    with TestClient(app) as client:
        listing = client.post("/api/membership/enumerations", json={"request_key": "list", "root_id": "test",
                             "scope": "direct", "include_hidden": True})
        assert listing.status_code == 200, listing.text
        listing = listing.json()
        assert listing["coverage"] == "complete" and listing["count"] == 3
        eid = listing["enumeration_id"]
        first = client.get(f"/api/membership/enumerations/{eid}?limit=1").json()
        second = client.get(f"/api/membership/enumerations/{eid}", params={"after": first["next_cursor"]}).json()
        assert len(first["entries"]) + len(second["entries"]) == 3
        entries = {item["path"]: item["unit_id"] for item in listing["entries"]}
        created = client.post("/api/containers", json={"request_key": "create", "label": "Target",
                                                      "basis_enumeration_id": eid})
        assert created.status_code == 201, created.text
        cid = created.json()["container_id"]
        body = {"request_key": "select", "expected_membership_revision": 1,
                "member_decisions": [{"entry_id": entries["keep.txt"], "decision": "include"},
                                     {"entry_id": entries["leave.txt"], "decision": "exclude"}]}
        selected = client.post(f"/api/containers/{cid}/accept-packages", json=body)
        assert selected.status_code == 200, selected.text
        assert selected.json()["counts"]["included_objects"] == 1
        assert client.post(f"/api/containers/{cid}/accept-packages", json=body).json()["idempotent"]
        stale = client.post(f"/api/containers/{cid}/accept-packages", json=body | {"request_key": "stale"})
        assert stale.status_code == 409 and stale.json()["error"]["code"] == "stale_membership_revision"
        assert (source / "leave.txt").read_text() == "leave"
        (source / "later.txt").write_text("later", encoding="utf-8")
        assert client.get(f"/api/membership/enumerations/{eid}").json()["count"] == 3
        manual = client.post(f"/api/containers/{cid}/membership", json={"request_key": "manual",
                             "expected_membership_revision": 2,
                             "edits": [{"operation": "create_package", "label": "Supporting document",
                                        "member_entry_ids": [entries["keep.txt"]]}]})
        assert manual.status_code == 200, manual.text
        assert manual.json()["counts"]["packages"] == 1
        pid = manual.json()["package_revisions"][0]["package_id"]
        removed = client.post(f"/api/containers/{cid}/membership", json={"request_key": "remove-manual",
                              "expected_membership_revision": 3,
                              "edits": [{"operation": "remove_package", "package_id": pid}]})
        assert removed.status_code == 200, removed.text
        proposal = client.get(f"/api/membership/proposals/{pid}").json()
        readopt = client.post(f"/api/containers/{cid}/accept-packages", json={"request_key": "readopt",
                             "expected_membership_revision": 4,
                             "packages": [{"proposal_id": pid, "proposal_revision": proposal["proposal_revision"]}]})
        assert readopt.status_code == 200, readopt.text
        for edit in [{"operation": "remove_package"}, {"operation": "set_relative_path"},
                     {"operation": "create_package", "label": "Incomplete"}]:
            invalid = client.post(f"/api/containers/{cid}/membership", json={"request_key": "invalid",
                                  "expected_membership_revision": 5, "edits": [edit]})
            assert invalid.status_code == 422, invalid.text
        assert client.get(f"/api/containers/{cid}/membership").json()["membership_revision"] == 5


def test_complete_membership_pages_and_revision_bound_cursor(membership):
    """A package beyond the UI's 500-row cap retains its entire manifest and stable pages."""
    report = seed(membership)
    uri = "b2://bucket/large.json"
    report.packages = [Package("large", "discovered", "ai_conversation", "large", "candidate",
                               members=[PackageMember(uri, "primary", "large.json", f"/{i}")
                                        for i in range(601)])]
    report.containers[0].members = ["large.json"]
    report.inventory = [InventoryRow(uri, "large.json", 10000, version_id="large-v1")]
    membership.ws.save_report(report)
    target = accept(membership, create(membership), "large")
    cid = target["container_id"]
    page = membership.page(cid, 2, limit=500)
    tail = membership.page(cid, 2, after=page["next_cursor"], limit=500)
    assert len(page["entries"]) == 500 and len(tail["entries"]) == 101
    assert tail["next_cursor"] is None
    assert len(membership.bundle(cid, 2)["included_associations"]) == 601
    membership.edit(cid, {"request_key": "next", "expected_membership_revision": 2}, actor="owner")
    with pytest.raises(MembershipError, match="another membership revision"):
        membership.page(cid, 3, after=page["next_cursor"])


def test_database_cas_rejects_a_prepared_stale_writer(membership):
    """Exercise the database CAS after two callers have read the same head, without a mock."""
    target = create(membership)
    cid = target["container_id"]
    stale_head = membership._head(cid)
    membership.edit(cid, {"request_key": "winner", "expected_membership_revision": 1}, actor="owner")
    with pytest.raises(MembershipError, match="new head"):
        membership._commit([(stale_head, [], {})], [], "loser-receipt", "loser-digest", "owner",
                           approved={"approved_by": "matt", "proposal_id": None})
    assert membership.page(cid)["membership_revision"] == 2
    assert membership.ws._read("cs_audit", "loser-receipt") is None


def test_retained_rescan_rows_do_not_expand_current_proposal(membership):
    """Accepting a changed unowned proposal uses only its latest explicit member definition."""
    report = seed(membership)
    target = accept(membership, create(membership), "p1")
    report.packages[1].members = [PackageMember("b2://bucket/second/chat.json", "primary", "chat.json", "/new")]
    membership.ws.save_report(report)
    target = accept(membership, create(membership, "rescan-target"), "p2")
    entries = membership.page(target["container_id"])["entries"]
    assert len(entries) == 1 and entries[0]["source"]["internal_locator"]["value"] == "/new"


def test_removed_package_readopts_frozen_sources_after_rescan(membership):
    """Removal and rescan preserve the accepted package's exact source pins and manual exclusion."""
    report = seed(membership)
    target = accept(membership, create(membership), "p1")
    cid = target["container_id"]
    aid = membership.page(cid)["entries"][0]["association_id"]
    membership.edit(cid, {"request_key": "exclude", "expected_membership_revision": 2,
                         "member_decisions": [{"association_id": aid, "decision": "exclude"}]}, actor="owner")
    prior = membership.page(cid)["entries"]
    membership.edit(cid, {"request_key": "remove", "expected_membership_revision": 3,
                         "edits": [{"operation": "remove_package", "package_id": "p1"}]}, actor="owner")
    report.inventory[0] = replace(report.inventory[0], version_id="changed-v1")
    report.packages[0].members[0] = replace(report.packages[0].members[0], record_pointer="/changed")
    membership.ws.save_report(report)
    target = create(membership, "readopt-target")
    accept(membership, target, "p1")
    assert membership.page(target["container_id"])["entries"] == prior


def test_one_request_adopts_a_whole_zip_package_and_removes_its_per_conversation_packages(membership, tmp_path):
    """Owner rule 2026-11-13: a ChatGPT ZIP is one package. One accept-packages request (the shape an agent proposes
    for Matt) adopts the new ZIP package and removes the four per-conversation packages an older detector gave.

    Byline: Claude Code · Opus 5.5 · 2026-11-13
    """
    import json
    import zipfile

    from propria_containerkit.detectors.ai_chat import AiChatDetector
    from propria_containerkit.reader import SourceReader
    from propria_containerkit.storage import LocalStorage

    root = tmp_path / "vault"
    root.mkdir()
    conversations = [{"title": f"C{i}", "create_time": 1.0, "mapping": {"n": {"id": "n"}}} for i in range(4)]
    with zipfile.ZipFile(root / "export.zip", "w") as z:
        z.writestr("conversations.json", json.dumps(conversations))
        z.writestr("user.json", "{}")
    reader = SourceReader(LocalStorage(root))
    container = Container("discovered", "ai_chat", None, "Export", "candidate", members=["export.zip"])
    detector = AiChatDetector()
    (whole,), issues = detector.detect(container, reader)
    assert not issues and len(whole.members) == 5
    source = whole.members[0].uri
    old = [detector._package(container, reader, "export.zip", fmt="chatgpt_native_zip", platform="chatgpt",
                             basis="content", why="x", title=f"C{i}",
                             pointer=f"zip:/conversations.json#json:/[{i}]", representation="json_record")
           for i in range(4)]
    membership.ws.save_report(DiscoveryReport(
        containers=[container], packages=old + [whole],
        inventory=[InventoryRow(source, "export.zip", (root / "export.zip").stat().st_size, version_id="v1")]))
    target = accept(membership, create(membership), *[p.id for p in old])
    cid = target["container_id"]
    assert len(membership.page(cid)["entries"]) == 4
    result = membership.edit(cid, {
        "request_key": "replace", "expected_membership_revision": 2,
        "packages": [{"proposal_id": whole.id,
                      "proposal_revision": fingerprint(membership.ws.get_package(whole.id)["payload"])}],
        "edits": [{"operation": "remove_package", "package_id": p.id} for p in old]}, actor="owner", accept=True)
    assert result["membership_revision"] == 3 and result["counts"]["packages"] == 1
    entries = membership.page(cid)["entries"]
    assert {e["package_id"] for e in entries} == {whole.id}
    assert len(entries) == 5 and all(e["decision"] == "include" for e in entries)
    pointers = sorted((e["source"].get("internal_locator") or {}).get("value") or "" for e in entries)
    assert pointers == [""] + [f"zip:/conversations.json#json:/[{i}]" for i in range(4)]
    assert all(not membership.ws.get_package(p.id).get("owner_container_id") for p in old)
    assert membership.ws.get_package(whole.id)["owner_container_id"] == cid


# Container paths without scan folders (owner, 2026-11-13 08:22: "You're supposed to just extract the package. No
# subfolders."; design record MEMBERSHIP-API-CONTRACT-2026-11-05 lines 90 and 275). Byline: Claude Code · Opus 5.5 ·
# 2026-11-13.

def _report(packages, files):
    """A one-container candidate report with a pinned inventory row per physical file."""
    return DiscoveryReport(
        containers=[Container("discovered", "generic", None, "Export", "candidate", members=sorted(files))],
        packages=packages,
        inventory=[InventoryRow(uri, path, 10, version_id="v-" + path) for path, uri in sorted(files.items())])


def test_zip_package_lands_at_its_basename_not_the_scan_folders(membership):
    """A ChatGPT ZIP found at chatgpt/_TO_SORT/ lands at the container root as the ZIP's own name."""
    path, uri = "chatgpt/_TO_SORT/export_2025-12-20_hash.zip", "b2://salem-data/archive/chats/export.zip"
    members = [PackageMember(uri, "ai_chat_export", path)] + [
        PackageMember(uri, "ai_chat_transcript", path, f"zip:/conversations.json#json:/[{i}]") for i in range(4)]
    membership.ws.save_report(_report([Package("zip", "discovered", "ai_conversation", path, "probable",
                                               members=members)], {path: uri}))
    cid = accept(membership, create(membership), "zip")["container_id"]
    entries = membership.page(cid)["entries"]
    assert len(entries) == 5
    assert {e["container_relative_path"] for e in entries} == {"export_2025-12-20_hash.zip"}
    files = ContainerListing(membership.ws).container(cid)["files"]
    assert {f["relative_path"] for f in files} == {"export_2025-12-20_hash.zip"}
    assert not any("_TO_SORT" in (f["relative_path"] or "") for f in files)  # the source key keeps it; layout never


def test_folder_package_keeps_its_own_folder_and_drops_the_ancestors(membership):
    """A thread folder stays whole under its own name; fb/messages/inbox/ above it is not reproduced."""
    files = {f"fb/messages/inbox/jane_123/{rel}": f"b2://salem-data/archive/fb/{rel}"
             for rel in ("message_1.json", "photos/x.jpg")}
    members = [PackageMember(uri, "member", path) for path, uri in sorted(files.items())]
    membership.ws.save_report(_report([Package("thread", "discovered", "human_conversation", "jane_123",
                                               "probable", members=members)], files))
    cid = accept(membership, create(membership), "thread")["container_id"]
    assert sorted(e["container_relative_path"] for e in membership.page(cid)["entries"]) == [
        "jane_123/message_1.json", "jane_123/photos/x.jpg"]


def test_placement_preview_flags_a_collision_and_adoption_keeps_both(membership):
    """Two sources with one name: the preview names both; adoption keeps both; placement refuses later."""
    seed(membership)  # p1 first/chat.json and p2 second/chat.json, both relative path chat.json
    target = create(membership)
    request = {"packages": [{"proposal_id": pid, "proposal_revision": "x"} for pid in ("p1", "p2")]}
    rows = membership.adoption_placement(target["container_id"], request)
    assert [r["container_relative_path"] for r in rows] == ["chat.json", "chat.json"]
    assert rows[0]["collisions"] == [{"package_id": "p2", "source_path": "chat.json",
                                      "source_uri": "b2://bucket/second/chat.json", "already_in_container": None}]
    assert rows[1]["collisions"][0]["package_id"] == "p1"
    adopted = accept(membership, target, "p1", "p2")
    assert len(membership.page(adopted["container_id"])["entries"]) == 2


def test_listing_shows_null_when_no_layout_is_set(membership):
    """Clearing an association's layout leaves relative_path null; the scan path is never filled back in."""
    seed(membership)
    target = accept(membership, create(membership), "p1")
    cid = target["container_id"]
    aid = membership.page(cid)["entries"][0]["association_id"]
    membership.edit(cid, {"request_key": "clear", "expected_membership_revision": 2,
                          "edits": [{"operation": "set_relative_path", "association_id": aid, "path": None}]},
                    actor="owner")
    files = ContainerListing(membership.ws).container(cid)["files"]
    assert [f["relative_path"] for f in files] == [None]


def test_adoption_proposal_detail_carries_the_placement(membership):
    """GET /api/proposals/{id} data: an adoption proposal names where each file lands, with the scan folders gone."""
    from propria_containerkit.proposals import ProposalStore
    path, uri = "chatgpt/_TO_SORT/export_2025-12-20_hash.zip", "b2://salem-data/archive/chats/export.zip"
    members = [PackageMember(uri, "ai_chat_export", path),
               PackageMember(uri, "ai_chat_transcript", path, "zip:/conversations.json#json:/[0]")]
    membership.ws.save_report(_report([Package("zip", "discovered", "ai_conversation", path, "probable",
                                               members=members)], {path: uri}))
    target = create(membership)
    store = ProposalStore(membership.ws)
    pin = {"proposal_id": "zip", "proposal_revision": fingerprint(membership.ws.get_package("zip")["payload"])}
    made = store.propose("adopt_packages", target["container_id"],
                         {"request_key": "k", "expected_membership_revision": 1, "packages": [pin]}, proposed_by="agent")
    found = store.get(made["proposal_id"])
    assert [(p["package_id"], p["container_relative_path"], p["source_path"]) for p in found["placement"]] == [
        ("zip", "export_2025-12-20_hash.zip", path)]
    assert found["placement"][0]["collisions"] == [] and "placement_error" not in found
