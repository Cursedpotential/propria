"""STEP 1 to STEP 2 hand-off: a package marked in a container resolves and registers its members.

Real embedded SurrealDB for the catalog (STEP 1's own Activities mark the container and the
package); an S3-compatible fake stands in for B2 only. The resolver reads the package-member rows,
and the register Activity turns one member into a context source the reader can open.
"""

from __future__ import annotations

import json
from contextlib import asynccontextmanager

import pytest
import pytest_asyncio
from container_fixtures import (
    ACTOR,
    MATTER,
    PREFIX,
    FakeBucket,
    binding_for,
    command,
    embedded_store,
    install_bucket,
    mark,
)
from temporalio.exceptions import ApplicationError

from casebible_index.context.store import _SCHEMA as CONTEXT_SCHEMA
from casebible_index.investigation import container_activities as act
from casebible_index.investigation import package_process
from casebible_index.investigation.context_reader import Selection, _authorize
from casebible_index.investigation.unit_catalog import SCOPE, identity

pytestmark = pytest.mark.asyncio
SMS = b'<?xml version="1.0"?><smses count="1"></smses>'
SESSION_MODULES = (
    "container_activities",
    "container_api",
    "package_process",
    "unit_catalog",
)


@pytest_asyncio.fixture
async def world(monkeypatch, tmp_path):
    """A marked container with one marked package, and every session pointed at embedded Surreal."""
    bucket = FakeBucket()
    bucket.put(PREFIX + "Exports/FB/sms.xml", SMS)
    bucket.put(PREFIX + "Exports/FB/photos/a.jpg", b"\xff\xd8\xff" + b"x" * 40)
    bucket.put(PREFIX + "Exports/FB/other.txt", b"not selected")
    install_bucket(monkeypatch, tmp_path, bucket)
    async with embedded_store() as store:

        @asynccontextmanager
        async def session(subject: str):
            yield store, None, binding_for(ACTOR)

        for module in SESSION_MODULES:
            monkeypatch.setattr(f"casebible_index.investigation.{module}.graph_session", session)
        await store._query(CONTEXT_SCHEMA)
        await mark(command())
        cmd = {
            **command(),
            "kind": "package",
            "package_id": "pkg-1",
            "package_name": "Messenger chats",
            "fingerprint": "fp",
            "members": [{"path": "Exports/FB/sms.xml"}, {"path": "Exports/FB/photos/"}],
        }
        resolved = await act.package_members_activity({"command": cmd})
        manifest = await act.write_manifest_activity(
            {"command": cmd, "members": resolved, "marked_at": "2026-10-31T12:00:00Z"}
        )
        await act.mark_package_activity(
            {
                "command": cmd,
                "members": resolved,
                "manifest": manifest,
                "marked_at": "2026-10-31T12:00:00Z",
            }
        )
        yield bucket, store, cmd


REQUEST = {"subject": "owner", "matter_id": MATTER, "package_id": "pkg-1"}


async def test_a_marked_package_resolves_its_member_references(world):
    bucket, store, _ = world
    result = await package_process.resolve_members(REQUEST)
    assert result["package_id"] == "pkg-1"
    sms = bucket.latest(PREFIX + "Exports/FB/sms.xml")
    photo = bucket.latest(PREFIX + "Exports/FB/photos/a.jpg")
    assert result["members"] == [
        {
            "path": "Exports/FB/sms.xml",
            "member_id": "Exports/FB/sms.xml",
            "occurrence_id": "",
            "version_id": "",
            "b2_version": sms["version"],
            "source_ref": "b2://salem-data/" + PREFIX + "Exports/FB/sms.xml",
            "byte_length": len(SMS),
            "source_kind": "",
        },
        {
            "path": "Exports/FB/photos/a.jpg",
            "member_id": "Exports/FB/photos/a.jpg",
            "occurrence_id": "",
            "version_id": "",
            "b2_version": photo["version"],
            "source_ref": "b2://salem-data/" + PREFIX + "Exports/FB/photos/a.jpg",
            "byte_length": len(photo["data"]),
            "source_kind": "",
        },
    ]


async def test_resolve_pages_through_every_member_without_a_cap(world, monkeypatch):
    _, store, cmd = world
    monkeypatch.setattr(package_process, "MEMBER_PAGE", 1)
    result = await package_process.resolve_members(REQUEST)
    assert [m["path"] for m in result["members"]] == [
        "Exports/FB/sms.xml",
        "Exports/FB/photos/a.jpg",
    ]


async def test_a_direct_unit_still_resolves_its_inline_members(monkeypatch):
    unit = {
        "unit_id": "u",
        "declaration": {
            "members": [
                {
                    "member_id": "a.xml",
                    "native_path": "a.xml",
                    "source": {
                        "occurrence_id": "o",
                        "version_id": "v",
                        "provider_version_id": "b2",
                        "source_ref": "b2://bucket/a.xml",
                        "source_kind": "human_messaging",
                    },
                }
            ]
        },
    }

    async def read_unit_payload(subject, matter, unit_id):
        return unit

    monkeypatch.setattr(package_process, "read_unit_payload", read_unit_payload)
    result = await package_process.resolve_members({**REQUEST, "package_id": "u"})
    assert result["members"][0]["occurrence_id"] == "o"
    assert "byte_length" not in result["members"][0]


async def test_a_missing_package_is_refused_non_retryably(world):
    with pytest.raises(ApplicationError) as caught:
        await package_process.resolve_members({**REQUEST, "package_id": "nope"})
    assert caught.value.non_retryable


async def test_registering_a_member_makes_it_readable_and_is_idempotent(world):
    bucket, store, _ = world
    member = (await package_process.resolve_members(REQUEST))["members"][0]
    request = {
        **REQUEST,
        "path": member["path"],
        "b2_version": member["b2_version"],
        "source_ref": member["source_ref"],
        "byte_length": member["byte_length"],
        "source_kind": "human_messaging",
    }
    first = await package_process.register_member_source(request)
    again = await package_process.register_member_source(request)
    assert first == again
    assert first == {
        "occurrence_id": identity(["package-member", "pkg-1", member["path"]]),
        "version_id": member["b2_version"],
    }
    source = await store.get_source(MATTER, first["occurrence_id"], first["version_id"])
    assert source is not None
    assert (source.unit_id, source.source_kind, source.attribution) == (
        "pkg-1",
        "human_messaging",
        "unknown",
    )
    assert source.source_ref == member["source_ref"]
    assert source.provider_version_id == member["b2_version"]
    assert source.metadata == {
        "byte_length": len(SMS),
        "path": member["path"],
        "container_id": "c-fb",
    }
    # The reader selects by the unit catalog's version entries: the source must be visible there.
    selection = Selection("pkg-1", first["occurrence_id"], first["version_id"], None)
    projection, matches = await _authorize(store, MATTER, selection)
    assert matches and matches[0]["source"]["source_kind"] == "human_messaging"
    assert projection["projection"]["declaration"]["container_id"] == "c-fb"


async def test_registering_a_member_keeps_the_package_linked_to_its_container(world):
    """Registering a member re-projects the unit row; the container link must survive it."""
    from casebible_index.investigation import container_catalog as catalog

    _, store, _ = world
    before = await catalog.packages_of(store, MATTER, "c-fb")
    assert [p["package_id"] for p in before] == ["pkg-1"]
    for member in (await package_process.resolve_members(REQUEST))["members"]:
        await package_process.register_member_source(
            {
                **REQUEST,
                "path": member["path"],
                "b2_version": member["b2_version"],
                "source_ref": member["source_ref"],
                "byte_length": member["byte_length"],
                "source_kind": "human_messaging",
            }
        )
    # The unit row now carries registered versions, and still its top-level container_id.
    row = (await store._query("SELECT * FROM ONLY $id;", {"id": _unit_rid()}))[0]
    assert row["container_id"] == "c-fb" and len(json.loads(row["payload_json"])["versions"]) == 2
    after = await catalog.packages_of(store, MATTER, "c-fb")
    assert after == before, "the container still lists the package and its count is unchanged"
    # The route refuses a second package with the same name by reading exactly this list.
    assert any(p["name"] == "Messenger chats" and p["package_id"] != "pkg-2" for p in after)


async def test_the_reader_opens_a_verified_generation_only_after_catalog_enrichment(world):
    """Registration lists the member without a generation; enrichment publishes the verified one."""
    from fastapi import HTTPException

    from casebible_index.context.models import ContextBatch, ContextRecord, Generation
    from casebible_index.investigation import container_catalog as catalog
    from casebible_index.investigation import unit_catalog

    _, store, _ = world
    member = (await package_process.resolve_members(REQUEST))["members"][0]
    registered = await package_process.register_member_source(
        {
            **REQUEST,
            "path": member["path"],
            "b2_version": member["b2_version"],
            "source_ref": member["source_ref"],
            "byte_length": member["byte_length"],
            "source_kind": "human_messaging",
        }
    )
    # What the extractor retains for the member: the same source plus one verified generation.
    source = await store.get_source(MATTER, registered["occurrence_id"], registered["version_id"])
    await store.ingest_batch(
        ContextBatch(
            source=source,
            generation=Generation(generation_id="gen-1", parser_id="sbv", parser_version="1"),
            records=[
                ContextRecord(
                    native_id="m-0",
                    ordinal=0,
                    locator={"xpath": "/smses/sms[1]"},
                    kind="sms",
                    content="hello",
                    occurred_at="2026-01-02T03:04:05+00:00",
                )
            ],
        )
    )
    pinned = Selection("pkg-1", registered["occurrence_id"], registered["version_id"], "gen-1")
    with pytest.raises(HTTPException) as refused:
        await _authorize(store, MATTER, pinned)
    assert refused.value.status_code == 404, "registration alone does not list the generation"

    publish = {
        "mode": "LIVE",
        "subject": "owner",
        "matter_id": MATTER,
        "unit_id": "pkg-1",
        "occurrence_id": registered["occurrence_id"],
        "version_id": registered["version_id"],
        "generation_id": "gen-1",
    }
    # Task gates (2026-11-16): without Matt's commit the publish is refused; nothing is current.
    with pytest.raises(ApplicationError) as uncommitted:
        await unit_catalog.enrich_unit(publish)
    assert uncommitted.value.type == "PublishNotCommitted" and uncommitted.value.non_retryable
    with pytest.raises(HTTPException):
        await _authorize(store, MATTER, pinned)
    # Viewable as it processes (owner 11:15): the uncommitted draft rows read by exact pins, as the
    # tailnet-open /context/records route reads them, while the catalog still lists no generation.
    pins = (MATTER, registered["occurrence_id"], registered["version_id"], "gen-1")
    draft = await store.list_records(*pins, after_ordinal=-1, limit=10)
    assert [record["content"] for record in draft["items"]] == ["hello"]

    async def matts_commit(request):
        """Stand in for the review journal (Matt's stored commit); its checks run elsewhere."""
        return "dec_" + "0" * 32

    monkeypatch_commit = pytest.MonkeyPatch()
    monkeypatch_commit.setattr(unit_catalog, "require_owner_commit", matts_commit)
    try:
        receipt = await unit_catalog.enrich_unit(
            {**publish, "workflow_id": "package-process-x", "file_key": "fkey",
             "commit_decision_id": "dec_" + "0" * 32}
        )
    finally:
        monkeypatch_commit.undo()
    assert receipt["metadata_state"] == "enriched_from_retained_generation"
    projection, matches = await _authorize(store, MATTER, pinned)
    assert [m["selection"]["generation_id"] for m in matches] == ["gen-1"]
    assert matches[0]["committed_by_decision"] == "dec_" + "0" * 32
    assert matches[0]["temporal_bounds"]["start"] == "2026-01-02T03:04:05+00:00"
    # The unversioned selection still resolves, and enrichment kept the package under its container.
    await _authorize(
        store,
        MATTER,
        Selection("pkg-1", registered["occurrence_id"], registered["version_id"], None),
    )
    assert [p["package_id"] for p in await catalog.packages_of(store, MATTER, "c-fb")] == ["pkg-1"]


def _unit_rid():
    """Return the unit-catalog record ID of the fixture package."""
    from surrealdb import RecordID

    return RecordID("context_unit_catalog", identity([SCOPE, MATTER, "pkg-1"]))


async def test_a_different_kind_for_the_same_member_never_overwrites_the_source(world):
    from casebible_index.context.store import ContextConflict

    member = (await package_process.resolve_members(REQUEST))["members"][0]
    request = {
        **REQUEST,
        "path": member["path"],
        "b2_version": member["b2_version"],
        "source_ref": member["source_ref"],
        "byte_length": member["byte_length"],
        "source_kind": "human_messaging",
    }
    await package_process.register_member_source(request)
    with pytest.raises(ContextConflict):
        await package_process.register_member_source({**request, "source_kind": "document"})


async def test_registration_refuses_a_member_the_package_does_not_pin(world):
    member = (await package_process.resolve_members(REQUEST))["members"][0]
    good = {
        **REQUEST,
        "path": member["path"],
        "b2_version": member["b2_version"],
        "source_ref": member["source_ref"],
        "byte_length": member["byte_length"],
        "source_kind": "document",
    }
    for bad in (
        {"path": "Exports/FB/other.txt"},
        {"b2_version": "v-not-pinned"},
        {"source_kind": "evidence"},
        {"byte_length": -1},
        {"source_ref": " "},
    ):
        with pytest.raises(ApplicationError) as caught:
            await package_process.register_member_source({**good, **bad})
        assert caught.value.non_retryable, bad


async def test_marking_the_package_again_keeps_its_registered_sources(world):
    _, store, cmd = world
    member = (await package_process.resolve_members(REQUEST))["members"][0]
    registered = await package_process.register_member_source(
        {
            **REQUEST,
            "path": member["path"],
            "b2_version": member["b2_version"],
            "source_ref": member["source_ref"],
            "byte_length": member["byte_length"],
            "source_kind": "human_messaging",
        }
    )
    manifest = {"status": "credential_missing"}
    await act.mark_package_activity(
        {
            "command": cmd,
            "members": {"member_count": 2},
            "manifest": manifest,
            "marked_at": "2026-10-31T13:00:00Z",
        }
    )
    selection = Selection("pkg-1", registered["occurrence_id"], registered["version_id"], None)
    _, matches = await _authorize(store, MATTER, selection)
    assert matches


async def test_the_process_route_accepts_a_container_package_with_no_inline_members():
    unit = {"unit_id": "p", "declaration": {"container_id": "c", "member_count": 3}}
    assert package_process.container_of(unit) == "c"
    assert package_process.declared_member_count(unit) == 3
    assert package_process.members_of(unit) == []
    assert package_process.container_of({"unit_id": "x"}) == ""
