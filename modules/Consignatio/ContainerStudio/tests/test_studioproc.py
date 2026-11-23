"""The process that names and records adopted containers: template names, the name guard, B2 pins, the repair dry run, rename.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studioproc; Matt 10:30: "Fix the process that makes the listing")_

Matt's template (OWNER-ANSWERS C4; 10:27 "use the account and date"; 10:29 '.' -> '_'; 10:30 names never break a file
system): container ``CHATGPT-M_SALEM``, package ``CHATGPT-MS-matt_salemnet-122025`` for the ChatGPT export. The
end-to-end tests run the real app on a real embedded SurrealKV store (purged with ``tmp_path``). The placement
publication written into ``cs_audit`` has the exact shape of the live 2026-11-13 receipt; it stands for "a placement
already ran", which is what the repair resolves from when the host has no Unity resolver.
"""
from __future__ import annotations

import json

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.listing import ContainerListing
from propria_containerkit.membership import MembershipError, MembershipStore, fingerprint, package_folder
from propria_containerkit.naming import (
    check_name,
    date_mmddyy,
    name_inputs,
    name_problem,
    suggest_names,
)
from propria_containerkit.pins import placed_pins, plan_repair, resolve_pins

from test_candidates_only import cfg, connected, scan

AGENT, MATT = {"X-Test-Subject": "agent-1"}, {"X-Test-Subject": "matt-uid"}
VERSION = "4_z114e88e7f165bde198f00913_f113799d495ad64fd_d20261112_m184029_c004_v0402038_t0032_u01794508829344"


# -- names ---------------------------------------------------------------------------------------------------------
def test_chatgpt_export_gets_matts_names_from_account_and_date():
    package = {"kind": "ai_conversation", "payload": {"identity": {
        "platform": "chatgpt", "account": "matt.salemnet@gmail.com", "export_date": "2025-12-20"}}}
    names = suggest_names(name_inputs(package, {"provider": "generic"}))
    assert names["container"] == {"value": "CHATGPT-M_SALEM", "gaps": []}
    assert names["package"] == {"value": "CHATGPT-MS-matt_salemnet-122025", "gaps": []}
    assert names["inputs"]["holder_basis"] == "people.json"


def test_sms_backup_gets_the_c4_example_names():
    package = {"kind": "human_conversation", "payload": {"identity": {
        "fingerprint": {"format": "smsbackuprestore_sms_xml"}, "owner_numbers": ["+18102689630"],
        "header": {"backup_date": "2025-02-18"}}}}
    names = suggest_names(name_inputs(package, {"provider": "sms_backup", "payload": {"metadata": {
        "person": "Katrina Kinzel"}}}))
    assert names["container"]["value"] == "SMS-K_KINZEL"
    assert names["package"]["value"] == "SMS-KK-8102689630-021825"


def test_missing_inputs_are_gaps_never_guesses():
    package = {"kind": "ai_conversation", "payload": {"identity": {"platform": "chatgpt"}}}
    names = suggest_names(name_inputs(package, None))
    assert names["container"]["value"] is None and names["package"]["value"] is None
    assert any("holder" in g for g in names["container"]["gaps"])
    assert "account" in names["package"]["gaps"] and "date" in names["package"]["gaps"]
    unknown = suggest_names(name_inputs({"kind": "x", "payload": {}}, {"provider": "phone"}))
    assert unknown["container"]["gaps"][0].startswith("no naming template")


def test_backup_date_in_epoch_milliseconds_reads_in_detroit_time():
    # 2025-02-19 03:00 UTC is still 2025-02-18 in Michigan.
    assert date_mmddyy("1739934000000") == "021825"


def test_the_name_guard_allows_letters_digits_underscore_and_dash_only():
    assert name_problem("CHATGPT-MS-matt_salemnet-122025") is None
    assert "'.'" in name_problem("CHATGPT-MS-matt.salemnet-122025")
    assert "space" in name_problem("AI Chats")
    assert name_problem("x" * 101).startswith("Up to 100")
    with pytest.raises(MembershipError) as refused:
        check_name("a/b", "package")
    assert refused.value.error["code"] == "invalid_name"
    with pytest.raises(MembershipError) as folder:
        package_folder("matt.salemnet")
    assert folder.value.error["code"] == "invalid_package_name"


# -- pins (pure) ---------------------------------------------------------------------------------------------------
def _publication(observation_id: str, size: int, key: str, cid: str) -> dict:
    """A placement publication shaped like the live 2026-11-13 chatgpt receipt."""
    receipt = {"plan_id": "placement_test", "home": f"vault/propria-containers/{cid}/",
               "receipt_key": f"vault/propria-containers/{cid}/.propria/placements/placement_test/publication.json",
               "members": [{"bucket": "salem-data", "key": key, "b2_version": VERSION, "size": size,
                            "destination": f"vault/propria-containers/{cid}/x", "destination_version": "dest-v1",
                            "sha256": "ce76" * 16, "sha1": "e34d" * 10,
                            "indexed_source": {"bucket": "salem-data", "key": key, "object_version_id": VERSION,
                                               "size": size, "file_id": "f" * 64, "catalog": "casevault.index.files",
                                               "catalog_version": 5, "sha256": None, "sha1": "e34d" * 10},
                            "source_refs": [{"observation_id": observation_id, "size": size,
                                             "source_locator": "file:///mnt/b2-vault-v1/x.zip"}]}]}
    return {"unit_id": "pub-" + observation_id, "kind": "placement_publication", "container_id": cid,
            "published_at": "2026-11-13T21:12:51+00:00", "receipt_json": json.dumps(receipt)}


def test_repair_plan_pins_an_unpinned_member_from_its_placement_record():
    key = "archive/vault/v1/chats/chatgpt/_TO_SORT/export_2025-12-20_hash.zip"
    entry = {"association_id": "a1", "package_id": "pkg", "decision": "include",
             "source": {"observation_id": "o1", "source_locator": "file:///mnt/b2-vault-v1/chats/x.zip",
                        "provider_version": None, "source_version_id": None, "version_state": "observed_unpinned",
                        "size": 495086, "source_occurrence_id": "studio-observation:o1"}}
    pins = resolve_pins([entry["source"]], placed=placed_pins([_publication("o1", 495086, key, "ctr")]))
    [row] = plan_repair([entry], pins)
    assert row["action"] == "pin"
    assert row["after"]["source_locator"] == "b2://salem-data/" + key
    assert row["after"]["provider_version"] == VERSION and row["after"]["version_state"] == "pinned"
    assert row["source"]["observation_id"] == "o1" and row["source"]["source_occurrence_id"] == "studio-observation:o1"
    assert row["source"]["observed_locator"] == "file:///mnt/b2-vault-v1/chats/x.zip"
    assert row["source"]["catalog"]["sha256"] == "ce76" * 16
    assert row["source"]["catalog"]["resolution_basis"] == "placement_publication_unconfirmed"


def test_a_resolver_error_leaves_the_member_unpinned_with_its_reason():
    source = {"observation_id": "o1", "source_locator": "file:///mnt/x", "version_state": "observed_unpinned"}
    pins = resolve_pins([source], resolver=lambda sources: {"o1": {"error": "Source index returned 0 matches"}})
    [row] = plan_repair([{"association_id": "a", "source": source}], pins)
    assert row["action"] == "unresolved" and "0 matches" in row["reason"]


# -- the whole process on a real store -----------------------------------------------------------------------------
@pytest.fixture
def adopted(tmp_path, phone_files, monkeypatch):
    """Matt approves an agent's block proposal: one container, one package, adopted from a local scan (file://)."""
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    ws = connected(tmp_path)
    report = scan(ws, phone_files)
    package = max(report.packages, key=lambda p: len(ws.get_package(p.id)["payload"]["members"]))
    app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"phone": phone_files})

    @app.middleware("http")
    async def subject(request: Request, call_next):
        if request.headers.get("X-Test-Subject"):
            request.state.subject_uid = request.headers["X-Test-Subject"]
        return await call_next(request)

    with TestClient(app) as client:
        made = client.post("/api/proposals/blocks", headers=AGENT, json={"request_key": "b1", "blocks": [
            {"block": "container", "mode": "create", "label": "chatgpt"},
            {"block": "package", "proposal_id": package.id,
             "proposal_revision": fingerprint(ws.get_package(package.id)["payload"]), "label": "first-name"}]})
        assert made.status_code == 202, made.text
        approved = client.post(f"/api/proposals/{made.json()['proposal_id']}/approve", headers=MATT)
        assert approved.status_code == 200, approved.text
        yield client, ws, approved.json()["container_id"], package.id


def files(ws, cid):
    """Every listed file of the container's head."""
    return ContainerListing(ws).all_files(cid)[1]


def test_adoption_without_a_resolver_records_why_a_member_is_unpinned(adopted):
    client, ws, cid, pid = adopted
    listed = files(ws, cid)
    assert listed and all(f["version_state"] != "pinned" for f in listed)
    assert all("no Unity resolver" in (f["unpinned_reason"] or "") for f in listed)


def test_repair_dry_run_shows_the_pins_and_writes_nothing(adopted):
    """Task studio (2026-11-16): the location repair is a read-only dry run; there is no apply route."""
    client, ws, cid, pid = adopted
    _, entries, _ = MembershipStore(ws).snapshot(cid)
    for i, entry in enumerate(entries):
        row = _publication(entry["source"]["observation_id"], entry["source"]["size"], f"archive/vault/v1/f{i}", cid)
        ws._query("CREATE $r CONTENT $doc;", {"r": ws._rid("cs_audit", row["unit_id"]), "doc": row})
    before = MembershipStore(ws)._head(cid)
    dry = client.get(f"/api/containers/{cid}/location-repair").json()
    assert dry["counts"] == {"pin": len(entries)}, dry
    assert all(r["after"]["source_locator"].startswith("b2://salem-data/archive/vault/v1/") for r in dry["rows"])
    assert all(r["after"]["provider_version"] == VERSION and "source" not in r for r in dry["rows"])
    assert MembershipStore(ws)._head(cid) == before  # the dry run wrote nothing
    assert all(f["version_state"] != "pinned" for f in files(ws, cid))
    applied = client.post(f"/api/proposals/containers/{cid}/location-repair", headers=AGENT,
                          json={"request_key": "r1", "expected_membership_revision": before["membership_revision"]})
    assert applied.status_code in (404, 405)  # no apply exists ("No apply")


def test_rename_goes_through_matts_approval_and_moves_files_under_the_new_folder(adopted):
    client, ws, cid, pid = adopted
    head = MembershipStore(ws)._head(cid)["membership_revision"]
    bad = client.post(f"/api/proposals/containers/{cid}/rename", headers=AGENT, json={
        "request_key": "bad", "expected_membership_revision": head,
        "packages": [{"package_id": pid, "label": "CHATGPT-MS-matt.salemnet-122025"}]})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_package_name"
    made = client.post(f"/api/proposals/containers/{cid}/rename", headers=AGENT, json={
        "request_key": "n1", "expected_membership_revision": head, "container_label": "CHATGPT-M_SALEM",
        "packages": [{"package_id": pid, "label": "CHATGPT-MS-matt_salemnet-122025"}]})
    assert made.status_code == 202, made.text
    proposal = made.json()["proposal_id"]
    detail = client.get(f"/api/proposals/{proposal}").json()
    assert [b["block"] for b in detail["blocks"]] == ["rename", "rename"]
    assert ws.get_container(cid)["label"] == "chatgpt"  # nothing changes before Matt approves
    names_before = sorted(f["relative_path"].rsplit("/", 1)[-1] for f in ContainerListing(ws).container(cid)["files"]
                          if f["package_id"] == pid)
    assert names_before
    refused = client.post(f"/api/proposals/{proposal}/approve", headers=MATT, json={"blocks": [
        {"block": "container", "label": "CHATGPT M_SALEM"}]})
    assert refused.status_code == 422
    done = client.post(f"/api/proposals/{proposal}/approve", headers=MATT)
    assert done.status_code == 200, done.text
    listing = ContainerListing(ws).container(cid)
    assert listing["label"] == "CHATGPT-M_SALEM"
    assert {p["package_id"]: p["label"] for p in listing["packages"]}[pid] == "CHATGPT-MS-matt_salemnet-122025"
    assert all(f["relative_path"].startswith("CHATGPT-MS-matt_salemnet-122025/") for f in listing["files"]
               if f["package_id"] == pid)
    # Files are never renamed (Matt 11:24): only the package folder changes; every file keeps its exact name.
    assert sorted(f["relative_path"].rsplit("/", 1)[-1] for f in listing["files"] if f["package_id"] == pid) == names_before
    _, _, packages = MembershipStore(ws).snapshot(cid)
    assert packages[pid]["definition"]["detected_group_key"]  # the detector's key is kept
    other = MembershipStore(ws).create({"request_key": "c2", "label": "Other"}, actor="matt-uid", approved_by="matt")
    case_only = client.post(f"/api/proposals/containers/{other['container_id']}/rename", headers=AGENT, json={
        "request_key": "n2", "expected_membership_revision": 1, "container_label": "chatgpt-m_salem"})
    assert case_only.status_code == 202
    taken = client.post(f"/api/proposals/{case_only.json()['proposal_id']}/approve", headers=MATT)
    assert taken.status_code == 409 and taken.json()["error"]["code"] == "name_taken"


def test_a_block_proposal_without_template_inputs_lists_its_gaps_and_needs_names_at_approval(tmp_path, phone_files,
                                                                                            monkeypatch):
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    ws = connected(tmp_path)
    report = scan(ws, phone_files)
    package = report.packages[0]
    app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"phone": phone_files})

    @app.middleware("http")
    async def subject(request: Request, call_next):
        if request.headers.get("X-Test-Subject"):
            request.state.subject_uid = request.headers["X-Test-Subject"]
        return await call_next(request)

    with TestClient(app) as client:
        made = client.post("/api/proposals/blocks", headers=AGENT, json={"request_key": "b1", "blocks": [
            {"block": "container", "mode": "create"},
            {"block": "package", "proposal_id": package.id,
             "proposal_revision": fingerprint(ws.get_package(package.id)["payload"])}]})
        assert made.status_code == 202, made.text
        blocks = client.get(f"/api/proposals/{made.json()['proposal_id']}").json()["blocks"]
        assert blocks[0]["name_suggestion"]["gaps"] and blocks[1]["name_suggestion"]["gaps"]
        assert not blocks[1].get("label")
        unnamed = client.post(f"/api/proposals/{made.json()['proposal_id']}/approve", headers=MATT)
        assert unnamed.status_code == 422 and unnamed.json()["error"]["code"] == "name_required"
        named = client.post(f"/api/proposals/{made.json()['proposal_id']}/approve", headers=MATT, json={"blocks": [
            {"block": "container", "label": "PHONE-M_SALEM"},
            {"block": "package", "proposal_id": package.id, "label": "PHONE-MS-9062044529-111625"}]})
        assert named.status_code == 200, named.text


def test_adoption_with_the_hosts_resolver_records_the_real_b2_key_and_version(tmp_path, phone_files, monkeypatch):
    """Task studio (2026-11-16): adoption stores each member's B2 bucket/key and pinned version from the host's Unity
    resolver, never the scan's file:// mount path; a member the resolver cannot pin keeps its reason."""
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    ws = connected(tmp_path)
    report = scan(ws, phone_files)
    package = max(report.packages, key=lambda p: len(ws.get_package(p.id)["payload"]["members"]))
    asked = []

    def resolver(sources):
        """A stand-in for server.studio.source_index.unity_source_resolver: pins all but one member."""
        asked.extend(sources)
        out = {}
        for i, source in enumerate(sorted(sources, key=lambda s: s["observation_id"])):
            out[source["observation_id"]] = ({"error": "Source index returned 0 matches"} if i == 0 else
                                             {"bucket": "salem-data", "key": f"archive/vault/v1/Phone/{i}.bin",
                                              "object_version_id": VERSION, "size": source.get("size"),
                                              "sha256": "ab" * 32, "resolution_basis": "unique_indexed_path"})
        return out

    app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"phone": phone_files}, source_resolver=resolver)

    @app.middleware("http")
    async def subject(request: Request, call_next):
        if request.headers.get("X-Test-Subject"):
            request.state.subject_uid = request.headers["X-Test-Subject"]
        return await call_next(request)

    with TestClient(app) as client:
        made = client.post("/api/proposals/blocks", headers=AGENT, json={"request_key": "p1", "blocks": [
            {"block": "container", "mode": "create", "label": "PHONE-M_SALEM"},
            {"block": "package", "proposal_id": package.id,
             "proposal_revision": fingerprint(ws.get_package(package.id)["payload"]), "label": "PHONE-MS-x-111625"}]})
        assert made.status_code == 202, made.text
        done = client.post(f"/api/proposals/{made.json()['proposal_id']}/approve", headers=MATT)
        assert done.status_code == 200, done.text
        cid = done.json()["container_id"]
        assert asked and all(s.get("catalog_path") for s in asked)
        listed = files(ws, cid)
        pinned = [f for f in listed if f["version_state"] == "pinned"]
        unpinned = [f for f in listed if f["version_state"] != "pinned"]
        assert len(unpinned) == 1 and "0 matches" in unpinned[0]["unpinned_reason"]
        assert pinned and all(f["uri"].startswith("b2://salem-data/archive/vault/v1/Phone/") for f in pinned)
        assert all(f["b2"]["version_id"] == VERSION and f["b2"]["sha256"] == "ab" * 32 for f in pinned)
        assert not any(f["uri"].startswith("file://") for f in pinned)


def test_an_edit_that_would_rename_a_file_is_refused_and_a_folder_change_is_allowed(adopted):
    """Matt 2026-11-16 11:24: "You don't rename the files." ``set_relative_path`` may change only the folder part;
    the file's own name must stay exactly as it is (task studio, Claude Code · Opus 5.5 · 2026-11-16)."""
    client, ws, cid, pid = adopted
    store = MembershipStore(ws)
    _, entries, _ = store.snapshot(cid)
    entry = next(e for e in entries if e.get("package_id") == pid)
    name = entry["container_relative_path"].rsplit("/", 1)[-1]
    head = store._head(cid)["membership_revision"]
    with pytest.raises(MembershipError) as refused:
        store.edit(cid, {"request_key": "ren1", "expected_membership_revision": head, "edits": [
            {"operation": "set_relative_path", "association_id": entry["association_id"],
             "path": "CHATGPT-MS-matt_salemnet-122025/renamed-" + name}]}, actor="matt-uid", approved_by="matt")
    assert refused.value.error["code"] == "file_rename_refused"
    assert store._head(cid)["membership_revision"] == head  # nothing written
    store.edit(cid, {"request_key": "ren2", "expected_membership_revision": head, "edits": [
        {"operation": "set_relative_path", "association_id": entry["association_id"],
         "path": "CHATGPT-MS-matt_salemnet-122025/" + name}]}, actor="matt-uid", approved_by="matt")
    _, after, _ = store.snapshot(cid)
    moved = next(e for e in after if e["association_id"] == entry["association_id"])
    assert moved["container_relative_path"] == "CHATGPT-MS-matt_salemnet-122025/" + name
