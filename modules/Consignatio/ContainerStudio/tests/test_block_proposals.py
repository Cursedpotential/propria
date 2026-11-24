"""One block-based approval creates the container and adopts its packages, with the names Matt types.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S4 of E1; owner 2026-11-16 00:22, C1 and C4; 2026-11-15 23:58)_

Matt, C1: "Just add more blocks to it. Do it block based. ... if you got two packages, we'll show both packages. Just add
another another block." C4: container ``SMS-K_KINZEL``; package and folder ``SMS-KK-8102689630-021825``. The names below
are the template's; what is asserted is that the name typed at approval (not the agent's suggestion) is the one
committed. Real embedded SurrealKV store and the real app; the caller is named in a header, as the host's sign-in would.
Purged with pytest's ``tmp_path``.
"""
from __future__ import annotations

import zipfile

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.listing import ContainerListing
from propria_containerkit.membership import (
    MembershipError,
    MembershipStore,
    check_package_boundaries,
    container_path,
    dependency_groups,
    fingerprint,
    package_folder,
)
from propria_containerkit.proposals import ProposalStore

from test_candidates_only import cfg, connected, count, scan

pytest.importorskip("surrealdb")
pytest.importorskip("surrealdb_embedded")

AGENT, MATT = {"X-Test-Subject": "agent-1"}, {"X-Test-Subject": "matt-uid"}
SUGGESTED_CONTAINER, TYPED_CONTAINER = "SMS-K_KINZEL-suggested", "SMS-K_KINZEL"
SUGGESTED_PACKAGE, TYPED_PACKAGE = "SMS-KK-0000000000-000000", "SMS-KK-8102689630-021825"


def build(tmp_path, phone_files, monkeypatch, service=None):
    """Two candidate packages and the app; ``service`` stands in for the host's Temporal approval service."""
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    second = "+15551234567"
    with zipfile.ZipFile(phone_files / (second + ".zip"), "w") as z:
        z.writestr("index.html", "<html><h1>Conversation</h1></html>")
        z.writestr("attachments/IMG_1.PNG", b"IMG_1.PNG")
    (phone_files / (second + ".txt")).write_text(f"Conversation: {second}\n[Attachment(s): IMG_1.PNG]", encoding="utf8")
    ws = connected(tmp_path)
    report = scan(ws, phone_files)
    packages = sorted(report.packages, key=lambda p: -len(ws.get_package(p.id)["payload"]["members"]))[:2]
    assert len(packages) == 2
    app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"phone": phone_files})
    if service is not None:
        app.state.proposal_workflow = service

    @app.middleware("http")
    async def subject(request: Request, call_next):
        if request.headers.get("X-Test-Subject"):
            request.state.subject_uid = request.headers["X-Test-Subject"]
        return await call_next(request)

    blocks = [{"block": "container", "mode": "create", "label": SUGGESTED_CONTAINER}] + [
        {"block": "package", "proposal_id": p.id, "proposal_revision": fingerprint(ws.get_package(p.id)["payload"]),
         "label": f"{SUGGESTED_PACKAGE}-{i}"} for i, p in enumerate(packages)]
    return app, ws, [p.id for p in packages], blocks


@pytest.fixture
def proposed(tmp_path, phone_files, monkeypatch):
    """An agent's two-package block proposal that creates its container."""
    app, ws, ids, blocks = build(tmp_path, phone_files, monkeypatch)
    with TestClient(app) as client:
        made = client.post("/api/proposals/blocks", headers=AGENT, json={"request_key": "blocks-1", "blocks": blocks})
        assert made.status_code == 202, made.text
        yield client, ws, made.json()["proposal_id"], ids


def committed(ws, cid):
    """The committed head of a container: packages by ID with their definitions, and every association."""
    header, entries, packages = MembershipStore(ws).snapshot(cid)
    return header, entries, packages


def test_two_packages_show_as_two_blocks_with_their_files(proposed):
    client, ws, pid, ids = proposed
    detail = client.get(f"/api/proposals/{pid}").json()
    assert detail["kind"] == "blocks" and detail["state"] == "pending"
    kinds = [b["block"] for b in detail["blocks"]]
    assert kinds == ["container", "package", "package"]
    assert [b["proposal_id"] for b in detail["blocks"][1:]] == ids
    for block in detail["blocks"][1:]:
        assert block["files"], "each package block lists its files"
        for f in block["files"]:
            assert f["member_id"] and f["container_relative_path"].startswith(block["label"] + "/")
    assert count(ws, "container") == 0 and count(ws, "package") == 0  # proposing writes nothing


def test_saved_selection_preview_uses_exact_members_and_pages_zip(tmp_path, monkeypatch):
    from propria_containerkit import preview

    monkeypatch.setattr(preview, "MAX_ZIP_LIST", 2)
    source = tmp_path / "source"
    folder = source / "export"
    folder.mkdir(parents=True)
    (folder / "index.html").write_text('<a href="chapter.html">Chapter</a>', encoding="utf8")
    (folder / "chapter.html").write_text("<h1>Chapter</h1>", encoding="utf8")
    (source / "outside.txt").write_text("outside proposal", encoding="utf8")
    with zipfile.ZipFile(folder / "alternate.zip", "w") as z:
        z.writestr("index.html", '<a href="pages/nested.html">Nested</a>')
        z.writestr("pages/", b"")
        z.writestr("pages/nested.html", "<h1>ZIP target</h1>")
    ws = connected(tmp_path)
    app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"vault": source})
    with TestClient(app) as client:
        made = client.post("/api/proposals/blocks", json={"request_key": "selection-preview", "blocks": [
            {"block": "container", "mode": "create", "label": "Synthetic-preview"},
            {"block": "selection", "label": "Example-export", "items": [{"root_id": "vault", "path": "export"}]},
        ]})
        assert made.status_code == 202, made.text
        pid = made.json()["proposal_id"]
        block = client.get(f"/api/proposals/{pid}").json()["blocks"][1]
        base = f"/api/proposals/{pid}/selections/{block['selection_id']}"
        (folder / "late.txt").write_text("not in the snapshot", encoding="utf8")
        tree = client.get(base + "/tree").json()
        assert {r["member"] for r in tree["entries"]} == {f["source_path"] for f in block["files"]}
        assert tree["truncated"] and tree["archive_pages"] == [{"member": "export/alternate.zip", "next_offset": 2}]
        page = client.get(base + "/tree/archive", params={"member": "export/alternate.zip", "offset": 2}).json()
        assert page["next_offset"] is None and [r["entry"] for r in page["entries"]] == ["pages/nested.html"]
        found = client.get(base + "/preview", params={"path": "export/alternate.zip", "entry": "pages/nested.html"})
        assert found.status_code == 200 and found.json()["text"] == "<h1>ZIP target</h1>"
        assert client.get(base + "/raw", params={"path": "export/index.html"}).content == (folder / "index.html").read_bytes()
        for path in ("outside.txt", "export/late.txt"):
            assert client.get(base + "/preview", params={"path": path}).status_code == 403
        assert client.get(base.replace(block["selection_id"], "sel_other") + "/tree").status_code == 404
        assert count(ws, "container") == 0 and count(ws, "package") == 0


def test_matts_typed_names_are_the_ones_committed(proposed):
    client, ws, pid, ids = proposed
    assert client.post(f"/api/proposals/{pid}/approve", headers=AGENT, json={}).status_code == 403
    approved = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"blocks": [
        {"block": "container", "label": TYPED_CONTAINER},
        {"block": "package", "proposal_id": ids[0], "label": TYPED_PACKAGE},
    ]})
    assert approved.status_code == 200, approved.text
    body = approved.json()
    cid = body["container_id"]
    assert body["proposal"]["state"] == "approved" and body["proposal"]["approved_by"] == "matt"
    # The container carries the typed name, not the agent's suggestion.
    assert ws.get_container(cid)["label"] == TYPED_CONTAINER
    header, entries, packages = committed(ws, cid)
    assert set(packages) == set(ids)
    named = packages[ids[0]]["definition"]
    assert named["group_key"] == TYPED_PACKAGE and named["folder"] == TYPED_PACKAGE
    assert named["detected_group_key"] != TYPED_PACKAGE
    mine = [e for e in entries if e["package_id"] == ids[0]]
    assert mine and all(e["container_relative_path"].startswith(TYPED_PACKAGE + "/") for e in mine)
    # The other package kept the agent's suggested name, also as its folder.
    other = [e for e in entries if e["package_id"] == ids[1]]
    assert other and all(e["container_relative_path"].startswith(f"{SUGGESTED_PACKAGE}-1/") for e in other)
    # Readers see the typed name: the membership page, the listing and the package document.
    page = MembershipStore(ws).page(cid)
    assert {p["package_id"]: p["label"] for p in page["packages"]}[ids[0]] == TYPED_PACKAGE
    listing = ContainerListing(ws).container(cid, None, "", 500)
    assert TYPED_PACKAGE in {p["label"] for p in listing["packages"]}
    doc = ws._query("SELECT group_key FROM ONLY $r;", {"r": ws._doc_rid("package", ids[0])})
    assert doc["group_key"] == TYPED_PACKAGE
    stored = client.get(f"/api/proposals/{pid}").json()
    assert stored["approved_request"]["blocks"][0]["label"] == TYPED_CONTAINER
    assert stored["request"]["blocks"][0]["label"] == SUGGESTED_CONTAINER  # the proposal itself is unchanged
    assert stored["decisions"][-1]["decided_by"] == "matt-uid"


def package_files(client, pid):
    """The proposal's package blocks as {package ID: files}, and the dependency groups over all its files."""
    blocks = [b for b in client.get(f"/api/proposals/{pid}").json()["blocks"] if b["block"] == "package"]
    files = {b["proposal_id"]: b["files"] for b in blocks}
    groups = dependency_groups([f["source_path"] for fs in files.values() for f in fs])
    return files, groups


def free_file(files, groups):
    """A package with two or more files and one of its files that nothing depends on (it may leave the package)."""
    grouped = {path for group in groups for path in group}
    for package_id, fs in files.items():
        free = [f for f in fs if f["source_path"] not in grouped]
        if len(fs) >= 2 and free:
            return package_id, free[0]
    pytest.fail("the fixture has no package with a file that nothing depends on")


def test_a_narrowed_approval_adopts_only_the_ticked_files_and_packages(proposed):
    client, ws, pid, ids = proposed
    files, groups = package_files(client, pid)
    keep, unticked = free_file(files, groups)
    other = next(i for i in ids if i != keep)
    approved = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"blocks": [
        {"block": "package", "proposal_id": keep, "exclude_member_ids": [unticked["member_id"]]},
        {"block": "package", "proposal_id": other, "adopt": False},
    ]})
    assert approved.status_code == 200, approved.text
    header, entries, packages = committed(ws, approved.json()["container_id"])
    assert set(packages) == {keep}
    excluded = [e for e in entries if e["decision"] == "exclude"]
    included = [e for e in entries if e["decision"] == "include"]
    assert len(excluded) == 1 and excluded[0]["container_relative_path"] == unticked["container_relative_path"]
    assert {e["container_relative_path"] for e in included} == {
        f["container_relative_path"] for f in files[keep] if f["member_id"] != unticked["member_id"]}


def test_merging_every_candidate_makes_one_named_package(proposed):
    """The whole export (or a higher folder holding every candidate) as one package Matt names (owner 02:05)."""
    client, ws, pid, ids = proposed
    files, _ = package_files(client, pid)
    every = [f["member_id"] for fs in files.values() for f in fs]
    approved = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"blocks": [
        {"block": "compose", "label": "WHOLE-EXPORT", "member_ids": every}]})
    assert approved.status_code == 200, approved.text
    header, entries, packages = committed(ws, approved.json()["container_id"])
    assert len(packages) == 1 and not set(packages) & set(ids)  # both candidates were dropped for the new one
    (definition,) = [p["definition"] for p in packages.values()]
    assert definition["group_key"] == "WHOLE-EXPORT" and definition["folder"] == "WHOLE-EXPORT"
    included = [e for e in entries if e["decision"] == "include"]
    assert len(included) == len(every) and all(e["container_relative_path"].startswith("WHOLE-EXPORT/") for e in included)
    assert all(e["source"]["version_state"] for e in included)


def test_splitting_a_candidate_moves_only_files_nothing_depends_on(proposed):
    client, ws, pid, ids = proposed
    files, groups = package_files(client, pid)
    source, moved = free_file(files, groups)
    approved = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"blocks": [
        {"block": "compose", "label": "SPLIT-OUT", "member_ids": [moved["member_id"]]}]})
    assert approved.status_code == 200, approved.text
    header, entries, packages = committed(ws, approved.json()["container_id"])
    new = [p for p in packages if p not in ids]
    assert len(new) == 1 and source in packages
    landed = {e["container_relative_path"] for e in entries if e["package_id"] == new[0] and e["decision"] == "include"}
    assert landed == {"SPLIT-OUT/" + moved["source_path"].rsplit("/", 1)[-1]}
    left = [e for e in entries if e["package_id"] == source and e["decision"] == "include"]
    assert len(left) == len(files[source]) - 1


def test_the_hard_rules_refuse_a_split_file_and_ripped_dependent_files(proposed):
    """Never split a file; never rip a file from the folders that depend on it (owner 2026-11-16 02:02-02:05)."""
    client, ws, pid, ids = proposed
    files, groups = package_files(client, pid)
    by_path = {f["source_path"]: (package_id, f) for package_id, fs in files.items() for f in fs}
    group = next(g for g in groups if len(g) >= 2)
    one = by_path[sorted(group)[0]][1]
    for body, code in [
        ({"blocks": [{"block": "compose", "label": "PART", "member_ids": [one["member_id"]]}]}, "dependent_files_split"),
        ({"blocks": [{"block": "package", "proposal_id": by_path[sorted(group)[0]][0],
                      "exclude_member_ids": [one["member_id"]]}]}, "dependent_files_split"),
        ({"blocks": [{"block": "compose", "label": "A", "member_ids": [one["member_id"]]},
                     {"block": "compose", "label": "B", "member_ids": [one["member_id"]]}]}, "file_split"),
    ]:
        refused = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json=body)
        assert refused.status_code == 422 and refused.json()["error"]["code"] == code, (body, refused.text)
    assert count(ws, "container") == 0 and client.get(f"/api/proposals/{pid}").json()["state"] == "pending"


def test_dependency_groups_follow_matts_examples():
    groups = dependency_groups([
        "sms/sms-20250218025955.xml", "sms/sms-20250218025955.attachments/1/IMG.jpg",
        "sms/attachments/1.jpg", "sms/.derived/threads.ndjson", "sms/other.xml",
        "fb/inbox/alice_123/message_1.json", "fb/inbox/alice_123/photos/a.jpg",
        "fb/inbox/bob_456/message_1.json",
        "web/page.html", "web/page_files/style.css", "web/notes.txt",
    ])
    as_sets = sorted(sorted(g) for g in groups)
    assert ["fb/inbox/alice_123/message_1.json", "fb/inbox/alice_123/photos/a.jpg"] in as_sets
    assert ["web/page.html", "web/page_files/style.css"] in as_sets
    sms = next(g for g in groups if "sms/sms-20250218025955.xml" in g)
    assert {"sms/sms-20250218025955.attachments/1/IMG.jpg", "sms/attachments/1.jpg"} <= sms
    # There is no .derived/ folder (Matt 2026-11-17 05:49): a folder of that name binds nothing beside it.
    assert "sms/.derived/threads.ndjson" not in sms
    assert not any("web/notes.txt" in g or "fb/inbox/bob_456/message_1.json" in g for g in groups)
    with pytest.raises(MembershipError) as split:
        check_package_boundaries({"A": {"k1"}, "B": {"k2"}},
                                 {"k1": {"path": "web/page.html", "uri": "u1"}, "k2": {"path": "web/page_files/style.css", "uri": "u2"}})
    assert split.value.error["code"] == "dependent_files_split"
    with pytest.raises(MembershipError) as twice:
        check_package_boundaries({"A": {"k1"}, "B": {"k2"}},
                                 {"k1": {"path": "x.xml", "uri": "same"}, "k2": {"path": "x.xml", "uri": "same"}})
    assert twice.value.error["code"] == "file_split"
    check_package_boundaries({"A": {"k1", "k2"}},
                             {"k1": {"path": "web/page.html", "uri": "u1"}, "k2": {"path": "web/page_files/style.css", "uri": "u2"}})


def test_an_approval_never_widens_and_refuses_bad_names(proposed):
    client, ws, pid, ids = proposed
    for body, code in [
        ({"blocks": [{"block": "package", "proposal_id": "pkg_other"}]}, "not_in_proposal"),
        ({"blocks": [{"block": "package", "proposal_id": ids[0], "label": "a/b"}]}, "invalid_package_name"),
        ({"blocks": [{"block": "package", "proposal_id": ids[0], "label": ".propria"}]}, "invalid_package_name"),
        ({"blocks": [{"block": "package", "proposal_id": ids[0], "label": "same"},
                     {"block": "package", "proposal_id": ids[1], "label": "same"}]}, "duplicate_package_name"),
        ({"blocks": [{"block": "container", "label": "  "}]}, "invalid_container_name"),
        ({"packages": [ids[0]]}, "invalid_approval"),
    ]:
        refused = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json=body)
        assert refused.status_code == 422 and refused.json()["error"]["code"] == code, (body, refused.text)
    bad_file = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"blocks": [
        {"block": "package", "proposal_id": ids[0], "exclude_member_ids": ["not-a-member"]}]})
    assert bad_file.status_code == 422 and bad_file.json()["error"]["code"] == "not_in_package"
    assert count(ws, "container") == 0 and count(ws, "package") == 0
    assert client.get(f"/api/proposals/{pid}").json()["state"] == "pending"


def test_a_failed_adoption_undoes_the_container_it_created_and_can_be_approved_again(proposed):
    client, ws, pid, ids = proposed
    # The second package changes after it was proposed, so its pinned fingerprint is stale.
    ws._query("UPDATE $r SET payload.stats.changed_after_proposal = true;", {"r": ws._rid("cs_package", ids[1])})
    failed = client.post(f"/api/proposals/{pid}/approve", headers=MATT,
                         json={"blocks": [{"block": "container", "label": TYPED_CONTAINER}]})
    assert failed.status_code == 409 and failed.json()["error"]["code"] == "stale_proposal", failed.text
    assert "container_row" in failed.json()["error"]["rolled_back"]
    assert failed.json()["proposal"]["state"] == "failed"
    assert count(ws, "container") == 0 and count(ws, "package") == 0  # nothing half-made remains
    again = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"blocks": [
        {"block": "container", "label": TYPED_CONTAINER + "-2"}, {"block": "package", "proposal_id": ids[1], "adopt": False}]})
    assert again.status_code == 200, again.text
    assert ws.get_container(again.json()["container_id"])["label"] == TYPED_CONTAINER + "-2"
    assert count(ws, "container") == 1 and count(ws, "package") == 1


def test_a_package_block_without_a_name_shows_the_templates_gaps(tmp_path, phone_files, monkeypatch):
    # Changed 2026-11-16 (task studioproc, Claude Code · Opus 5.5): an unnamed block is filled from Matt's template; a
    # template input the detector metadata lacks is listed as a gap, and Matt types the name at approval.
    app, ws, ids, blocks = build(tmp_path, phone_files, monkeypatch)
    unnamed = [blocks[0], {k: v for k, v in blocks[1].items() if k != "label"}]
    with TestClient(app) as client:
        made = client.post("/api/proposals/blocks", headers=AGENT, json={"request_key": "no-name", "blocks": unnamed})
        assert made.status_code == 202, made.text
        block = client.get(f"/api/proposals/{made.json()['proposal_id']}").json()["blocks"][1]
        assert not block.get("label") and block["name_suggestion"]["gaps"]


def test_a_rejection_is_final_and_writes_nothing(proposed):
    client, ws, pid, ids = proposed
    assert client.post(f"/api/proposals/{pid}/reject", headers=AGENT).status_code == 403
    rejected = client.post(f"/api/proposals/{pid}/reject", headers=MATT)
    assert rejected.status_code == 200 and rejected.json()["state"] == "rejected"
    assert client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={}).status_code == 409
    assert count(ws, "container") == 0


class RecordingWorkflow:
    """Stands in for the host's Temporal service: checks the decision was stored first, then carries it out the way
    the Activity does (through ``app.state.proposal_runner``) and returns the outcome as references."""

    def __init__(self):
        self.app, self.ws, self.started, self.sent = None, None, [], []

    def start(self, proposal_id):
        self.started.append(proposal_id)
        return {"state": "started", "workflow_id": "container-studio-proposal-" + proposal_id}

    def decide(self, proposal_id, decision_id, action):
        row, decision = ProposalStore(self.ws).decision(proposal_id, decision_id)  # stored before it was sent
        assert decision["action"] == action and (action != "approve" or row["state"] == "approving")
        self.sent.append((proposal_id, decision_id, action))
        if action == "reject":
            return {"status": 200, "body": {"state": "rejected"}}
        status, body = self.app.state.proposal_runner.execute(proposal_id, decision_id)
        return {"status": status, "body": {k: body.get(k) for k in ("container_id", "membership_revision", "error")}}


def test_with_a_workflow_the_decision_is_stored_then_sent_and_the_run_carries_it_out(tmp_path, phone_files, monkeypatch):
    service = RecordingWorkflow()
    app, ws, ids, blocks = build(tmp_path, phone_files, monkeypatch, service)
    service.app, service.ws = app, ws
    with TestClient(app) as client:
        made = client.post("/api/proposals/blocks", headers=AGENT, json={"request_key": "wf-1", "blocks": blocks})
        pid = made.json()["proposal_id"]
        assert service.started == [pid] and made.json()["workflow"]["state"] == "started"
        approved = client.post(f"/api/proposals/{pid}/approve", headers=MATT,
                               json={"blocks": [{"block": "container", "label": TYPED_CONTAINER}]})
        assert approved.status_code == 200, approved.text
        assert [s[2] for s in service.sent] == ["approve"]
        assert ws.get_container(approved.json()["container_id"])["label"] == TYPED_CONTAINER
        assert approved.json()["proposal"]["state"] == "approved"
        # A repeat of the same stored decision returns the recorded outcome instead of running again.
        status, again = app.state.proposal_runner.execute(pid, service.sent[0][1])
        assert status == 200 and again["idempotent"] is True and count(ws, "container") == 1


def test_only_a_decision_matt_stored_can_be_carried_out(proposed):
    client, ws, pid, ids = proposed
    store = ProposalStore(ws)
    store.record_decision(pid, {"decision_id": "dec_" + "1" * 32, "action": "approve", "decided_by": "agent-1",
                                "approved_request": None})
    runner = client.app.state.proposal_runner
    with pytest.raises(MembershipError) as refused:
        runner.execute(pid, "dec_" + "1" * 32)
    assert refused.value.status == 403 and count(ws, "container") == 0
    with pytest.raises(MembershipError) as unknown:
        runner.execute(pid, "dec_" + "2" * 32)
    assert unknown.value.status == 404


def test_reminders_count_while_waiting_and_stop_after_a_decision(proposed):
    client, ws, pid, ids = proposed
    runner = client.app.state.proposal_runner
    assert runner.remind(pid)["reminders"] == 1 and runner.remind(pid)["waiting"] is True
    client.post(f"/api/proposals/{pid}/reject", headers=MATT)
    assert runner.remind(pid)["waiting"] is False


def test_older_proposals_stay_readable_as_blocks(tmp_path, phone_files, monkeypatch):
    app, ws, ids, _ = build(tmp_path, phone_files, monkeypatch)
    cid = MembershipStore(ws).create({"request_key": "c1", "label": "Mine"}, actor="owner",
                                     approved_by="matt")["container_id"]
    pins = [{"proposal_id": i, "proposal_revision": fingerprint(ws.get_package(i)["payload"])} for i in ids]
    with TestClient(app) as client:
        made = client.post(f"/api/proposals/containers/{cid}/accept-packages", headers=AGENT,
                           json={"request_key": "old", "expected_membership_revision": 1, "packages": pins})
        detail = client.get(f"/api/proposals/{made.json()['proposal_id']}").json()
        assert detail["kind"] == "adopt_packages" and "label" not in detail["request"]["packages"][0]
        assert [b["block"] for b in detail["blocks"]] == ["container", "package", "package"]
        assert detail["blocks"][0] == {"block": "container", "mode": "existing", "container_id": cid,
                                       "expected_membership_revision": 1}
        listed = client.get("/api/proposals").json()["proposals"]
        assert all("blocks" in p for p in listed)


def test_container_path_puts_a_named_package_under_its_folder():
    assert container_path("a/b/sms.xml", ["a/b/sms.xml"], "SMS-KK-1") == "SMS-KK-1/sms.xml"
    paths = ["fb/inbox/jane_1/message_1.json", "fb/inbox/jane_1/photos/x.jpg"]
    # The package folder holds the original directory under its own name (Matt 2026-11-23); it no longer replaces it.
    assert container_path(paths[1], paths, "Jane") == "Jane/jane_1/photos/x.jpg"
    assert container_path(paths[1], paths) == "jane_1/photos/x.jpg"  # unchanged without a name
    assert package_folder("  SMS-KK-8102689630-021825 ") == "SMS-KK-8102689630-021825"
    for bad in ("", "a/b", "..", "a:b", "x" * 201):
        with pytest.raises(MembershipError):
            package_folder(bad)
