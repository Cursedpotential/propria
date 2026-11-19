"""Verify read-only rescan comparisons against actual persisted Studio revisions."""
from __future__ import annotations

import copy
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from test_membership_engine import accept, create, seed
from test_membership_engine import membership as membership  # noqa: PLC0414 -- pytest fixture re-export.

from propria_containerkit.api import create_app
from propria_containerkit.membership import MembershipError
from propria_containerkit.membership_proposals import MembershipProposals, definition_changes
from propria_containerkit.models import PackageMember


def test_rescan_http_diff_preserves_accepted_sources_and_exclusion(membership):
    """A changed detector definition remains reviewable without altering its accepted source pins."""
    report = seed(membership)
    target = accept(membership, create(membership), "p1")
    cid = target["container_id"]
    aid = membership.page(cid)["entries"][0]["association_id"]
    membership.edit(cid, {"request_key": "exclude", "expected_membership_revision": 2,
                         "member_decisions": [{"association_id": aid, "decision": "exclude"}]}, actor="owner", approved_by="matt")
    before = membership.snapshot(cid)
    report.packages[0].group_key = "New proposal"
    report.packages[0].members[0] = replace(report.packages[0].members[0], path="renamed.json")
    report.packages[0].members.append(PackageMember("b2://bucket/new/chat.json", "primary", "chat.json", "/2"))
    membership.ws.save_report(report)
    app = create_app(config=membership.ws.config, workspace=membership.ws, scan_roots={})
    with TestClient(app) as client:
        listing = client.get("/api/membership/proposals/p1/rescans")
        assert listing.status_code == 200, listing.text
        proposal = listing.json()["proposals"][0]
        path = f"/api/membership/proposals/p1/rescans/{proposal['rescan_proposal_id']}"
        response = client.get(path, params={"limit": 1})
        assert response.status_code == 200, response.text
        first = response.json()
        assert first["baseline"]["kind"] == "accepted_revision"
        assert first["baseline"]["membership_revision"] == 3
        assert first["counts"] == {"baseline_members": 1, "proposed_members": 2,
                                   "added": 1, "removed": 0, "changed": 1}
        second = client.get(path, params={"after": first["next_cursor"], "limit": 1}).json()
        changes = first["member_changes"] + second["member_changes"]
        assert {item["kind"] for item in changes} == {"added", "changed"}
        assert second["next_cursor"] is None
        assert first["proposal_revision"] == proposal["proposal_revision"]
        assert not first["membership_modified"] and not first["source_files_modified"]
        assert membership.snapshot(cid) == before


def test_rescan_paging_scopes_and_stale_comparison(membership):
    """Proposal cursors bind their package, and comparison pages refuse an advanced accepted revision."""
    report = seed(membership)
    target = accept(membership, create(membership), "p1")
    cid = target["container_id"]
    for label in ("one", "two", "three"):
        report.packages[0].group_key = label
        report.packages[0].members = [PackageMember("b2://bucket/new.json", "primary", "new.json", "/0")]
        membership.ws.save_report(report)
    store = MembershipProposals(membership.ws)
    first = store.list_rescans("p1", limit=2)
    second = store.list_rescans("p1", after=first["next_cursor"], limit=2)
    assert len(first["proposals"]) == 2 and len(second["proposals"]) == 1
    assert second["next_cursor"] is None
    with pytest.raises(MembershipError, match="another package"):
        store.list_rescans("p2", after=first["next_cursor"])
    proposal = first["proposals"][0]["rescan_proposal_id"]
    compared = store.compare("p1", proposal, limit=1)
    assert compared["counts"]["added"] == compared["counts"]["removed"] == 1
    aid = membership.page(cid)["entries"][0]["association_id"]
    membership.edit(cid, {"request_key": "exclude", "expected_membership_revision": 2,
                         "member_decisions": [{"association_id": aid, "decision": "exclude"}]}, actor="owner", approved_by="matt")
    with pytest.raises(MembershipError, match="Comparison changed"):
        store.compare("p1", proposal, after=compared["next_cursor"])
    with pytest.raises(MembershipError, match="Unknown rescan"):
        store.compare("p2", proposal)
    with pytest.raises(MembershipError, match="Unknown saved package"):
        store.list_rescans("missing")


def test_removed_package_keeps_exact_accepted_baseline(membership):
    """A removed package's last accepted definition stays the comparison baseline after rescan."""
    report = seed(membership)
    target = accept(membership, create(membership), "p1")
    cid = target["container_id"]
    old_revision = membership.page(cid)["membership_revision_id"]
    membership.edit(cid, {"request_key": "remove", "expected_membership_revision": 2,
                         "edits": [{"operation": "remove_package", "package_id": "p1"}]}, actor="owner", approved_by="matt")
    report.packages[0].members = []
    membership.ws.save_report(report)
    store = MembershipProposals(membership.ws)
    pid = store.list_rescans("p1")["proposals"][0]["rescan_proposal_id"]
    result = store.compare("p1", pid)
    assert result["baseline"]["membership_revision_id"] == old_revision
    assert result["baseline"]["owner_container_id"] is None
    assert result["counts"]["removed"] == 1
    assert membership.page(cid)["counts"]["packages"] == 0


def test_definition_diff_retains_duplicates_same_names_and_nullable_fields():
    """Exact locator groups preserve duplicate counts and never equate same filenames across URIs."""
    first = {"uri": "b2://bucket/a/chat.json", "role": "primary", "path": "chat.json"}
    second = first | {"uri": "b2://bucket/b/chat.json"}
    original = {"members": [first, first, second]}
    proposed = {"members": [first | {"sha256": None, "record_pointer": None, "metadata": {}},
                            second | {"path": "new/chat.json"}]}
    saved = copy.deepcopy((original, proposed))
    changes, fields = definition_changes(original, proposed)
    assert fields == []
    assert sorted(item["kind"] for item in changes) == ["changed", "removed"]
    assert len({item["change_id"] for item in changes}) == 2
    assert (original, proposed) == saved
    reverse, _ = definition_changes(proposed, original)
    assert sorted(item["kind"] for item in reverse) == ["added", "changed"]
