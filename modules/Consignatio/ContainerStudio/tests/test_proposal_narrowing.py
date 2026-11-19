"""Matt approves part of an adoption: he keeps a subset of the pinned packages; an approval never widens a proposal.

> _Byline: Claude Code · Opus 5.5 · 2026-11-13 (owner 02:17: "the point in the check boxes is to be able to modify and
> approve")_

Real embedded SurrealKV store and the real app; the test names the caller in a header, as the host's sign-in would.
"""
from __future__ import annotations

import zipfile

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.membership import MembershipError, MembershipStore, fingerprint
from propria_containerkit.proposals import narrow_request

from test_candidates_only import cfg, connected, count, scan

pytest.importorskip("surrealdb")
pytest.importorskip("surrealdb_embedded")

AGENT, MATT = {"X-Test-Subject": "agent-1"}, {"X-Test-Subject": "matt-uid"}


@pytest.fixture
def proposal(tmp_path, phone_files, monkeypatch):
    """A created container and an agent's proposal to adopt two candidate packages into it."""
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    second = "+15551234567"  # a second conversation beside the fixture's, so the proposal pins two packages
    with zipfile.ZipFile(phone_files / (second + ".zip"), "w") as z:
        z.writestr("index.html", "<html><h1>Conversation</h1></html>")
        z.writestr("attachments/IMG_1.PNG", b"IMG_1.PNG")
    (phone_files / (second + ".txt")).write_text(f"Conversation: {second}\n[Attachment(s): IMG_1.PNG]", encoding="utf8")
    ws = connected(tmp_path)
    report = scan(ws, phone_files)
    assert len(report.packages) >= 2
    cid = MembershipStore(ws).create({"request_key": "c1", "label": "Mine"}, actor="owner",
                                     approved_by="matt")["container_id"]
    app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"phone": phone_files})

    @app.middleware("http")
    async def subject(request: Request, call_next):
        if request.headers.get("X-Test-Subject"):
            request.state.subject_uid = request.headers["X-Test-Subject"]
        return await call_next(request)

    pins = [{"proposal_id": p.id, "proposal_revision": fingerprint(ws.get_package(p.id)["payload"])}
            for p in report.packages[:2]]
    with TestClient(app) as client:
        made = client.post(f"/api/proposals/containers/{cid}/accept-packages", headers=AGENT,
                           json={"request_key": "adopt-two", "expected_membership_revision": 1, "packages": pins})
        assert made.status_code == 202, made.text
        yield client, ws, made.json()["proposal_id"], [p["proposal_id"] for p in pins]


def test_approving_a_subset_adopts_only_what_matt_kept_and_records_both(proposal):
    client, ws, pid, ids = proposal
    approved = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"packages": [ids[1]]})
    assert approved.status_code == 200, approved.text
    row = approved.json()["proposal"]
    assert row["state"] == "approved" and row["approved_by"] == "matt"
    assert [p["proposal_id"] for p in row["request"]["packages"]] == ids
    assert [p["proposal_id"] for p in row["approved_request"]["packages"]] == [ids[1]]
    assert row["approved_request"]["request_key"] != row["request"]["request_key"]
    assert count(ws, "package") == 1
    stored = client.get(f"/api/proposals/{pid}").json()
    assert [p["proposal_id"] for p in stored["approved_request"]["packages"]] == [ids[1]]


def test_an_approval_never_widens_and_never_empties(proposal):
    client, ws, pid, ids = proposal
    widened = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"packages": [ids[0], "pkg_other"]})
    assert widened.status_code == 422 and widened.json()["error"]["code"] == "not_in_proposal"
    include = client.post(f"/api/proposals/{pid}/approve", headers=MATT,
                          json={"member_decisions": [{"entry_id": "e1", "decision": "include"}]})
    assert include.status_code == 422
    unknown = client.post(f"/api/proposals/{pid}/approve", headers=MATT,
                          json={"member_decisions": [{"entry_id": "e1", "decision": "exclude"}]})
    assert unknown.status_code == 422 and unknown.json()["error"]["code"] == "not_in_proposal"
    empty = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={"packages": []})
    assert empty.status_code == 422 and "reject" in empty.json()["error"]["message"]
    assert client.post(f"/api/proposals/{pid}/approve", headers=AGENT, json={"packages": [ids[0]]}).status_code == 403
    assert client.get(f"/api/proposals/{pid}").json()["state"] == "pending" and count(ws, "package") == 0


def test_no_body_or_an_empty_selection_approves_as_proposed(proposal):
    client, ws, pid, ids = proposal
    approved = client.post(f"/api/proposals/{pid}/approve", headers=MATT, json={})
    assert approved.status_code == 200, approved.text
    assert "approved_request" not in approved.json()["proposal"] and count(ws, "package") == 2


def test_keeping_every_package_is_no_narrowing():
    request = {"request_key": "k", "packages": [{"proposal_id": "a"}, {"proposal_id": "b"}], "member_decisions": []}
    assert narrow_request("adopt_packages", request, {"packages": ["b", "a"]}) is None
    assert narrow_request("adopt_packages", request, None) is None
    with pytest.raises(MembershipError):
        narrow_request("create_container", {"request_key": "k", "label": "x"}, {"packages": ["a"]})
    flipped = narrow_request("adopt_packages", request | {"member_decisions": [{"entry_id": "e", "decision": "include"}]},
                             {"member_decisions": [{"entry_id": "e", "decision": "exclude"}]})
    assert flipped["member_decisions"] == [{"entry_id": "e", "decision": "exclude"}]
