"""Verify placement transactions against the pinned real engine, without storage I/O.

Fixtures are synthetic catalog metadata, not evidence of provider byte verification.
Each case retains its isolated SurrealKV files for diagnosis; no live store is used.
"""
from __future__ import annotations

import copy
import os
import tempfile
from pathlib import Path

import pytest

from propria_containerkit.membership import MembershipError, MembershipStore, fingerprint
from propria_containerkit.models import (
    Container,
    DiscoveryReport,
    InventoryRow,
    Package,
    PackageMember,
)
from propria_containerkit.placement import VOLUME_NAME, VOLUME_ROOT, PlacementStore
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig, digest_id


@pytest.fixture
def placement():
    """Open the existing real-engine harness in a retained, unique test-only store."""
    from test_native_surrealkv import require_native

    require_native()
    root = Path(os.environ.get("PLACEMENT_TEST_DIR", tempfile.gettempdir())) / "placement-engine"
    root.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="case-", dir=root))
    with SurrealWorkspace(WorkspaceConfig(data_dir=directory)) as ws:
        yield PlacementStore(ws)


def volume():
    """Supply synthetic registration metadata; never register or access a provider volume."""
    return {"full_name": VOLUME_NAME, "volume_id": "placement-engine-fixture",
            "volume_type": "EXTERNAL", "storage_location": VOLUME_ROOT}


def proposal(store, name, paths):
    """Persist synthetic source observations through the real discovery repository."""
    cid, pid = "scan_" + name, "package_" + name
    sources = [(path, f"b2://salem-data/archive/placement-tests/{name}/{path}") for path in paths]
    store.ws.save_report(DiscoveryReport(
        containers=[Container(cid, "generic", None, name, "candidate", members=list(paths))],
        packages=[Package(pid, cid, "files", name, "candidate", members=[
            PackageMember(uri, "primary", path) for path, uri in sources])],
        inventory=[InventoryRow(uri, path, 100 + index, version_id=f"{name}-v{index}")
                   for index, (path, uri) in enumerate(sources)]))
    return pid


def accept(store, target, key, *packages):
    """Accept exact persisted proposals using the existing public membership command."""
    return store.membership.edit(target["container_id"], {
        "request_key": key, "expected_membership_revision": target["membership_revision"],
        "packages": [{"proposal_id": pid, "proposal_revision": fingerprint(store.ws.get_package(pid)["payload"])}
                     for pid in packages]}, actor="owner", approved_by="matt", accept=True)


def target(store, name="one", paths=("kept.txt",)):
    """Create a working container and accept one synthetic package without moving bytes."""
    pid = proposal(store, name, paths)
    created = store.membership.create({"request_key": name, "label": name}, actor="owner", approved_by="matt")
    return accept(store, created, "accept-" + name, pid)


def plan(store, head, *, directory="verification/home", key="plan"):
    """Persist one exact-revision plan using trusted fixture volume metadata."""
    return store.plan(head["container_id"], {"request_key": key,
        "membership_revision": head["membership_revision"], "container_directory": directory}, volume(), actor="owner")


def reserve(store, saved):
    """Execute the actual reservation transaction for a previously reviewed digest."""
    return store.reserve(saved["plan_id"], saved["plan_digest"], actor="owner")


def publication(saved):
    """Build a synthetic validated-receipt fixture to exercise database publication only."""
    prefix = saved["home"] + ".propria/placements/" + saved["plan_id"] + "/"
    receipt = {key: copy.deepcopy(saved[key]) for key in (
        "plan_id", "plan_digest", "container_id", "membership_revision_id", "membership_revision",
        "manifest_digest", "volume", "home", "exclusions", "exclusions_ref")}
    receipt.update(source_retained=True, receipt_key=prefix + "publication.json",
                   receipt_version="synthetic-publication-version", members=[])
    for index, member in enumerate(saved["members"]):
        receipt["members"].append(copy.deepcopy(member) | {
            "destination_version": f"synthetic-destination-{index}", "source_retained": True,
            "verification_receipt_key": prefix + f"verified-{index}.json",
            "verification_receipt_version": f"synthetic-proof-{index}", "sha256": "a" * 64, "sha1": "b" * 40})
    return receipt


def test_plan_retry_and_reopen_preserve_frozen_membership(placement):
    """Identical retries survive a later head; changed intent cannot reuse the same request key."""
    head = target(placement)
    saved = plan(placement, head)
    assert saved["status"]["state"] == "planned"
    assert placement.ws._read("cs_outbox", saved["plan_id"]) is None
    placement.membership.edit(head["container_id"], {"request_key": "later",
        "expected_membership_revision": head["membership_revision"], "member_decisions": []}, actor="owner",
        approved_by="matt")
    assert plan(placement, head) == saved
    with pytest.raises(MembershipError, match="another placement"):
        plan(placement, head, directory="different/home")
    config = placement.ws.config
    placement.ws.close()
    with SurrealWorkspace(config) as reopened:
        assert PlacementStore(reopened).get(saved["plan_id"], saved["plan_digest"]) == saved


def test_stale_start_leaves_no_reservation_or_outbox(placement):
    """A membership change after planning aborts the entire reservation transaction."""
    head = target(placement)
    saved = plan(placement, head)
    placement.membership.edit(head["container_id"], {"request_key": "later",
        "expected_membership_revision": head["membership_revision"], "member_decisions": []}, actor="owner",
        approved_by="matt")
    with pytest.raises(MembershipError, match="Reload"):
        reserve(placement, saved)
    assert placement.ws._read("cs_outbox", saved["plan_id"]) is None
    assert placement.ws._read("cs_meta", "placement_home_registry") is None
    for member in saved["members"]:
        assert placement.ws._read("cs_meta", digest_id("placement-destination", member["destination"])) is None


@pytest.mark.parametrize("other_home", ["verification/home", "verification", "verification/home/child"])
def test_another_container_cannot_reserve_same_or_overlapping_home(placement, other_home):
    """Home ownership covers the directory and its descendants, with failed writes rolled back."""
    one = plan(placement, target(placement, "one"))
    two = plan(placement, target(placement, "two"), directory=other_home)
    started = reserve(placement, one)
    assert started["status"]["state"] == "reserved"
    registry = placement.ws._read("cs_meta", "placement_home_registry")
    with pytest.raises(MembershipError, match="Another container"):
        reserve(placement, two)
    assert placement.ws._read("cs_outbox", two["plan_id"]) is None
    assert placement.ws._read("cs_meta", "placement_home_registry") == registry
    assert reserve(placement, one) == started


def test_sibling_homes_are_independent(placement):
    """A lexical prefix without a directory boundary does not reserve a sibling home."""
    one = plan(placement, target(placement, "one"))
    two = plan(placement, target(placement, "two"), directory="verification/home-other")
    assert reserve(placement, one)["status"]["state"] == "reserved"
    assert reserve(placement, two)["status"]["state"] == "reserved"


def test_destination_conflict_rolls_back_earlier_free_destination(placement):
    """A later collision must roll back all earlier inserts in the same reservation attempt."""
    head = target(placement, paths=("z-existing.txt",))
    first = plan(placement, head)
    reserve(placement, first)
    added = proposal(placement, "added", ("a-new.txt",))
    newer = accept(placement, head, "add-package", added)
    second = plan(placement, newer, key="second")
    assert second["members"][0]["path"] == "added/a-new.txt"  # its package folder (2026-11-23)
    registry = placement.ws._read("cs_meta", "placement_home_registry")
    with pytest.raises(MembershipError, match="Another placement") as conflict:
        reserve(placement, second)
    assert conflict.value.status == 409
    assert placement.ws._read("cs_outbox", second["plan_id"]) is None
    assert placement.ws._read("cs_meta", "placement_home_registry") == registry
    first_key = digest_id("placement-destination", second["members"][0]["destination"])
    assert placement.ws._read("cs_meta", first_key) is None


def test_publication_retry_preserves_exclusions_membership_and_terminal_state(placement):
    """Publication is idempotent and cannot edit accepted membership or regress terminal status."""
    head = target(placement, paths=("kept.txt", "excluded.txt"))
    cid = head["container_id"]
    excluded = next(row for row in placement.membership.page(cid)["entries"]
                    if row["source"]["source_locator"].endswith("excluded.txt"))
    head = placement.membership.edit(cid, {"request_key": "exclude",
        "expected_membership_revision": head["membership_revision"], "member_decisions": [
            {"association_id": excluded["association_id"], "decision": "exclude"}]}, actor="owner",
        approved_by="matt")
    before = placement.membership.bundle(cid, head["membership_revision"])
    saved = plan(placement, head)
    assert saved["counts"]["objects"] == 1 and saved["counts"]["excluded"] == 1
    reserve(placement, saved)
    proof = publication(saved)
    first = placement.publish(saved["plan_id"], saved["plan_digest"], proof)
    assert first["status"]["state"] == "published"
    assert placement.publish(saved["plan_id"], saved["plan_digest"], proof) == first
    assert placement.progress(saved["plan_id"], saved["plan_digest"], "copying") == first
    assert placement.membership.bundle(cid, head["membership_revision"]) == before
    assert first["publication"]["exclusions"] == saved["exclusions"]
    with pytest.raises(MembershipError, match="different placement receipt"):
        placement.publish(saved["plan_id"], saved["plan_digest"], proof | {"receipt_version": "changed"})
    config = placement.ws.config
    placement.ws.close()
    with SurrealWorkspace(config) as reopened:
        assert PlacementStore(reopened).get(saved["plan_id"]) == first
        assert MembershipStore(reopened).bundle(cid, head["membership_revision"]) == before


def test_incomplete_publication_does_not_commit_overlay(placement):
    """Missing member proof leaves the operation reserved and no publication row behind."""
    saved = plan(placement, target(placement))
    reserve(placement, saved)
    proof = publication(saved)
    proof["members"] = []
    with pytest.raises(MembershipError, match="Every planned member"):
        placement.publish(saved["plan_id"], saved["plan_digest"], proof)
    assert placement.get(saved["plan_id"])["status"]["state"] == "reserved"
    assert placement.ws._read("cs_audit", digest_id("placement-publication", saved["plan_id"])) is None


def test_published_members_can_be_reused_by_later_revision(placement):
    """A verified prior location may be reserved again while a new member is added."""
    head = target(placement, paths=("z-existing.txt",))
    first = plan(placement, head)
    reserve(placement, first)
    proof = publication(first)
    placement.publish(first["plan_id"], first["plan_digest"], proof)
    added = proposal(placement, "added", ("a-new.txt",))
    newer = accept(placement, head, "add-package", added)
    second = plan(placement, newer, key="second")
    old_member = next(member for member in second["members"] if member["path"] == "one/z-existing.txt")
    assert old_member["prior_placement"] == {"operation": first["plan_id"], "home": first["home"],
                                             "destination_version": proof["members"][0]["destination_version"]}
    assert reserve(placement, second)["status"]["state"] == "reserved"
    assert placement.get(first["plan_id"])["status"]["state"] == "published"
# Byline: Claude Code · Opus 5.5 · 2026-11-12 (fixtures follow the B2 prefix rename consignatio/ -> archive/)


def test_new_container_stores_name_plus_id_home_and_old_ones_keep_theirs(placement):
    """A new container's home is Name__ctr_<8 hex>, stored once; a head without it keeps <ctr_id> (Matt 2026-11-23)."""
    from propria_containerkit.listing import ContainerListing, home_for, home_of, stored_home_folder

    head = target(placement, "sms-m")
    cid = head["container_id"]
    row = placement.ws.get_container(cid)
    assert row["payload"]["home_folder"] == f"sms-m__{cid[:12]}" and len(cid[4:12]) == 8
    home = home_for(placement.ws, cid)
    assert home["prefix"] == f"vault/propria-containers/sms-m__{cid[:12]}/" and home["folder"] == f"sms-m__{cid[:12]}"
    assert ContainerListing(placement.ws).container(cid)["home"]["prefix"] == home["prefix"]
    # A container created before Name + ID folders has no stored folder: it keeps its <ctr_id> folder.
    legacy = {k: v for k, v in row.items() if k != "payload"} | {"payload": {"export_key": "x"}}
    assert stored_home_folder(legacy, cid) == cid
    assert home_of(cid)["prefix"] == f"vault/propria-containers/{cid}/"


def test_list_plans_newest_first_with_members_and_verified(placement):
    """The list reads the stored plans: newest first, every member with its source, destination and verified flag."""
    one = target(placement, "one")
    older = plan(placement, one, key="older")
    newer = plan(placement, one, key="newer", directory="one/other")
    listed = placement.list_plans(one["container_id"])
    assert [p["plan_id"] for p in listed] == [newer["plan_id"], older["plan_id"]]
    member = listed[0]["members"][0]
    assert listed[0]["status"]["state"] == "planned" and listed[0]["created_at"]
    assert member["destination"].startswith(listed[0]["home"]) and member["source_uri"].startswith("b2://salem-data/")
    assert member["verified"] is False
    reserve(placement, older)
    placement.publish(older["plan_id"], older["plan_digest"], publication(older))
    by_id = {p["plan_id"]: p for p in placement.list_plans(one["container_id"])}
    assert by_id[older["plan_id"]]["status"]["state"] == "published"
    assert all(m["verified"] for m in by_id[older["plan_id"]]["members"])
    assert not any(m["verified"] for m in by_id[newer["plan_id"]]["members"])
    assert placement.list_plans(target(placement, "two")["container_id"]) == []
