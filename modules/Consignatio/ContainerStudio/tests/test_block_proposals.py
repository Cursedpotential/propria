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
from propria_containerkit.membership import MembershipStore, container_path, fingerprint, package_folder, MembershipError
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


def test_a_narrowed_approval_adopts_only_the_ticked_files_and_packages(proposed):
    client, ws, pid, ids = proposed
    files = next(b for b in client.get(f"/api/proposals/{pid}").json()["blocks"] if b.get("proposal_id") == ids[0])["files"]
    assert len(files) >= 2
    unticked = files[0]["member_id"]
    approved = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"blocks": [
        {"block": "package", "proposal_id": ids[0], "exclude_member_ids": [unticked]},
        {"block": "package", "proposal_id": ids[1], "adopt": False},
    ]})
    assert approved.status_code == 200, approved.text
    header, entries, packages = committed(ws, approved.json()["container_id"])
    assert set(packages) == {ids[0]}
    excluded = [e for e in entries if e["decision"] == "exclude"]
    included = [e for e in entries if e["decision"] == "include"]
    assert len(excluded) == 1 and excluded[0]["container_relative_path"] == files[0]["container_relative_path"]
    assert {e["container_relative_path"] for e in included} == {f["container_relative_path"] for f in files[1:]}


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


def test_a_package_block_must_carry_its_name(tmp_path, phone_files, monkeypatch):
    app, ws, ids, blocks = build(tmp_path, phone_files, monkeypatch)
    unnamed = [blocks[0], {k: v for k, v in blocks[1].items() if k != "label"}]
    with TestClient(app) as client:
        refused = client.post("/api/proposals/blocks", headers=AGENT, json={"request_key": "no-name", "blocks": unnamed})
        assert refused.status_code == 422 and refused.json()["error"]["code"] == "invalid_package_name"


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
    cid = MembershipStore(ws).create({"request_key": "c1", "label": "Mine"}, actor="owner")["container_id"]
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
    assert container_path(paths[1], paths, "Jane") == "Jane/photos/x.jpg"
    assert container_path(paths[1], paths) == "jane_1/photos/x.jpg"  # unchanged without a name
    assert package_folder("  SMS-KK-8102689630-021825 ") == "SMS-KK-8102689630-021825"
    for bad in ("", "a/b", "..", "a:b", "x" * 201):
        with pytest.raises(MembershipError):
            package_folder(bad)
