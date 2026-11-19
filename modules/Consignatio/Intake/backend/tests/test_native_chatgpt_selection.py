"""Exercise native selection, immutable receipts and original source authorization."""

import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, Request
from propria_containerkit.membership import CONTRACT, MembershipStore, fingerprint
from propria_containerkit.models import (
    Container,
    DiscoveryReport,
    InventoryRow,
    Package,
    PackageMember,
)
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig
from surrealdb import Surreal
from surrealdb.errors import UnsupportedEngineError

from casebible_index.context.store import ContextStore
from casebible_index.identity import Identity
from casebible_index.investigation.native_chatgpt_api import (
    _freeze_selection,
    _receipt_id,
    start_native_chatgpt,
)
from casebible_index.investigation.native_chatgpt_delta import _save_projection_receipt
from casebible_index.investigation.native_chatgpt_selection import (
    StudioNativeSelection,
    authorized_b2_source,
    reopen_selection,
    studio_selection,
)


def _bundle(revision=2, *, include=True, locator=None, provider_version="b2-version-1"):
    source = {
        "source_locator": "b2://case-vault/exports/chatgpt/conversations.json",
        "source_occurrence_id": "occurrence",
        "identity_basis": "inventory",
        "source_version_id": "studio-source-version",
        "provider_version": provider_version,
        "version_state": "pinned" if provider_version else "unresolved",
        "internal_locator": locator,
    }
    definition = {"kind": "ai_conversation", "identity": {"format": "chatgpt_native_json"}}
    bundle = {
        "contract": CONTRACT,
        "container_id": "container",
        "membership_revision": revision,
        "membership_revision_id": f"membership-{revision}",
        "membership_digest": f"digest-{revision}",
        "packages": [
            {"package_id": "package", "package_revision": 1, "definition": definition},
            {"package_id": "neighbor", "package_revision": 1, "definition": definition},
        ],
        "included_associations": [
            {
                "association_id": "neighbor-member",
                "package_id": "neighbor",
                "decision": "include",
                "source": source,
            },
        ],
        "physical_source_refs": [source | {"internal_locator": None}],
    }
    if include:
        bundle["included_associations"].append(
            {
                "association_id": "member",
                "package_id": "package",
                "decision": "include",
                "source": source,
            }
        )
    return bundle | {"manifest_digest": fingerprint(bundle)}


def _command(revision=2, package_revision=1):
    return StudioNativeSelection(
        container_id="container", membership_revision=revision, package_revision=package_revision
    )


def test_exact_selection_and_retry_after_later_draft_edit():
    """An excluded member in a newer draft cannot change the existing generation or its retry."""
    before = _bundle()
    pins, membership = studio_selection(before, _command(), "matter", "package", "member")
    after = _bundle(3, include=False)
    with pytest.raises(HTTPException, match="not included"):
        studio_selection(after, _command(3), "matter", "package", "member")
    assert studio_selection(before, _command(), "matter", "package", "member") == (pins, membership)
    assert pins["source_version_id"] == "b2-version-1"
    assert membership["upstream_source_version_id"] == "studio-source-version"
    assert membership["membership_revision_id"] == "membership-2"
    new_pins, _ = studio_selection(_bundle(3), _command(3), "matter", "package", "member")
    assert new_pins["processing_generation"] != pins["processing_generation"]


def test_selection_stays_inside_the_named_package_and_revision():
    """Reject adjacent package members, mismatched revisions and modified bundle content."""
    bundle = _bundle()
    with pytest.raises(HTTPException, match="not included"):
        studio_selection(bundle, _command(), "matter", "package", "neighbor-member")
    with pytest.raises(HTTPException, match="package revision"):
        studio_selection(bundle, _command(package_revision=2), "matter", "package", "member")
    with pytest.raises(HTTPException, match="digest verification"):
        studio_selection(bundle | {"counts": {}}, _command(), "matter", "package", "member")
    with pytest.raises(HTTPException, match="record range"):
        studio_selection(_bundle(locator="/0"), _command(), "matter", "package", "member")
    with pytest.raises(HTTPException, match="exact B2"):
        studio_selection(_bundle(provider_version=None), _command(), "matter", "package", "member")


def test_original_locator_requires_the_saved_selection_and_source_root():
    """An original is scoped to the saved matter, package, member, generation and B2 prefix."""
    pins, _ = studio_selection(_bundle(), _command(), "matter", "package", "member")
    generation = pins["processing_generation"]
    frozen = {"matter_id": "matter", "member_id": "member", "pins": pins}
    assert reopen_selection(frozen, "matter", "package", "member", generation) == pins
    for selection in (
        ("other", "package", "member", generation),
        ("matter", "neighbor", "member", generation),
        ("matter", "package", "neighbor-member", generation),
        ("matter", "package", "member", "0" * 64),
    ):
        with pytest.raises(HTTPException) as rejected:
            reopen_selection(frozen, *selection)
        assert rejected.value.status_code == 404
    roots = [SimpleNamespace(scheme="b2", bucket="case-vault", key_prefix="exports/chatgpt")]
    assert authorized_b2_source(pins["source_uri"], roots) == (
        "case-vault",
        "exports/chatgpt/conversations.json",
    )
    for uri in (
        "b2://case-vault/exports/chatgpt-neighbor/conversations.json",
        "b2://other/exports/chatgpt/conversations.json",
        "b2://case-vault/exports/chatgpt/../conversations.json",
        "b2://case-vault/exports/chatgpt/file%2Fname.json",
    ):
        with pytest.raises(HTTPException) as rejected:
            authorized_b2_source(uri, roots)
        assert rejected.value.status_code == 403


@pytest.mark.asyncio
async def test_studio_dispatch_waits_for_updated_worker(monkeypatch):
    """Block a signed-in Studio request before it reads membership or contacts Temporal."""
    monkeypatch.delenv("PROPRIA_NATIVE_CHATGPT_STUDIO_DISPATCH_ENABLED", raising=False)
    request = Request({"type": "http", "state": {"subject_uid": "owner"}})
    with pytest.raises(HTTPException, match="waiting for the updated worker") as disabled:
        await start_native_chatgpt(request, Identity("owner", "matter"), "unit", "member", _command())
    assert disabled.value.status_code == 503


@pytest.fixture
def embedded_db():
    """Run database checks on an isolated real SurrealDB engine."""
    try:
        db = Surreal("memory")
    except UnsupportedEngineError:
        pytest.skip("Install the repo's SurrealDB embedded test runtime for database verification")
    with db:
        yield db


def test_real_studio_revision_remains_selectable_after_exclusion(embedded_db):
    """Consume a Studio-authored bundle and retry it after the member is excluded."""
    config = WorkspaceConfig(mode="hosted", url="ws://localhost:1")
    uri = "b2://fixture-vault/exports/conversations.json"
    with SurrealWorkspace(config, client=embedded_db) as workspace:
        workspace.save_report(
            DiscoveryReport(
                containers=[
                    Container(
                        "detected",
                        "ai_chat",
                        None,
                        "Export",
                        "candidate",
                        members=["conversations.json"],
                    )
                ],
                packages=[
                    Package(
                        "proposal",
                        "detected",
                        "ai_conversation",
                        "Export",
                        "candidate",
                        identity={"format": "chatgpt_native_json"},
                        members=[PackageMember(uri, "primary", "conversations.json")],
                    )
                ],
                inventory=[InventoryRow(uri, "conversations.json", 123, version_id="fixture-v1")],
            )
        )
        studio = MembershipStore(workspace)
        created = studio.create(
            {"request_key": "create", "label": "Target"}, actor="owner", approved_by="matt"
        )
        container_id = created["container_id"]
        studio.edit(
            container_id,
            {
                "request_key": "adopt",
                "expected_membership_revision": 1,
                "packages": [
                    {
                        "proposal_id": "proposal",
                        "proposal_revision": fingerprint(
                            workspace.get_package("proposal")["payload"]
                        ),
                    }
                ],
            },
            actor="owner",
            approved_by="matt",
            accept=True,
        )
        bundle = studio.bundle(container_id, 2)
        package = bundle["packages"][0]
        association = bundle["included_associations"][0]["association_id"]
        command = StudioNativeSelection(
            container_id=container_id,
            membership_revision=2,
            package_revision=package["package_revision"],
        )
        selection = ("matter", package["package_id"], association)
        pins, frozen = studio_selection(bundle, command, *selection)
        studio.edit(
            container_id,
            {
                "request_key": "exclude",
                "expected_membership_revision": 2,
                "member_decisions": [{"association_id": association, "decision": "exclude"}],
            },
            actor="owner",
            approved_by="matt",
        )
        assert not studio.bundle(container_id, 3)["included_associations"]
        assert studio_selection(studio.bundle(container_id, 2), command, *selection) == (pins, frozen)
        assert pins["source_version_id"] == "fixture-v1"


@pytest.mark.asyncio
async def test_real_receipt_preserves_frozen_pins_on_completion(embedded_db):
    """Run the actual API and worker receipt writes on an isolated embedded Surreal engine."""
    db = embedded_db
    pins, membership = studio_selection(_bundle(), _command(), "matter", "package", "member")
    generation = pins["processing_generation"]
    record = _receipt_id(generation)

    class EmbeddedClient:
        async def query_raw(self, statement, variables):
            """Run production SQL on the sync embedded driver under the async store."""
            return db.query_raw(statement, variables)

    with db:
        db.use("intake", "native_chatgpt_test")
        store = ContextStore(EmbeddedClient(), database="native_chatgpt_test")
        await _freeze_selection(store, "matter", "member", pins, membership)
        await _freeze_selection(store, "matter", "member", pins, membership)
        with pytest.raises(HTTPException, match="different frozen source pins"):
            await _freeze_selection(
                store, "matter", "member", pins | {"source_version_id": "changed"}, membership
            )
        completion = {
            "generation_id": generation,
            "projection_receipt_id": "test-projection",
            "counts": {"conversations": 1, "mapping_nodes": 2, "message_parts": 1},
        }
        await _save_projection_receipt(store, record, completion)
        await _save_projection_receipt(store, record, completion)
        receipt = (await store._query("SELECT * FROM ONLY $record;", {"record": record}))[0]
        frozen = json.loads(receipt["frozen_selection_json"])
        assert receipt["counts"] == completion["counts"]
        assert frozen["membership"] == membership
        assert reopen_selection(frozen, "matter", "package", "member", generation) == pins

        legacy_id = "0" * 64
        legacy_record = _receipt_id(legacy_id)
        legacy_completion = completion | {"generation_id": legacy_id}
        await _save_projection_receipt(store, legacy_record, legacy_completion)
        legacy_receipt = (
            await store._query("SELECT * FROM ONLY $record;", {"record": legacy_record})
        )[0]
        assert legacy_receipt["projection_receipt_id"] == completion["projection_receipt_id"]
        assert "frozen_selection_json" not in legacy_receipt
