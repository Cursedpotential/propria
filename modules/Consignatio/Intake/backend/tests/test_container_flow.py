"""Container marking end to end: pin, inventory, manifest, mark, refresh and packages.

Real embedded SurrealDB for the catalog; an S3-compatible fake stands in for B2 only.
"""

from __future__ import annotations

import json
import zlib

import pytest
import pytest_asyncio
from container_fixtures import (
    PREFIX,
    FakeBucket,
    command,
    embedded_store,
    install_bucket,
    make_zip,
    mark,
    patch_sessions,
)
from temporalio.exceptions import ApplicationError

from casebible_index.investigation import container_activities as act
from casebible_index.investigation import container_catalog as catalog

pytestmark = pytest.mark.asyncio
from container_fixtures import ACTOR, MATTER  # noqa: E402


@pytest_asyncio.fixture
async def world(monkeypatch, tmp_path):
    """A bucket holding FB.zip beside its extracted folder, plus a catalog to mark into."""
    bucket = FakeBucket(lock_enabled=True)
    entries = {"message_1.json": b"{}" * 10, "photos/a.jpg": b"x" * 50, "only_in_zip.txt": b"zip"}
    bucket.put(PREFIX + "Exports/FB.zip", make_zip(entries))
    bucket.put(PREFIX + "Exports/FB/message_1.json", entries["message_1.json"])
    bucket.put(PREFIX + "Exports/FB/photos/a.jpg", b"y" * 51)  # size differs from the entry
    bucket.put(PREFIX + "Exports/FB/extra.txt", b"extra")  # no archive entry
    monkeypatch.setenv("INTAKE_SPOOL_DIR", str(tmp_path))
    install_bucket(monkeypatch, tmp_path, bucket)
    async with embedded_store() as store:
        patch_sessions(monkeypatch, store, ACTOR)
        yield bucket, store, tmp_path


async def test_marking_pins_versions_maps_the_archive_and_names_every_mismatch(world):
    bucket, store, _ = world
    result = await mark(command())
    assert result["pinned"]["member_count"] == 3 and result["pinned"]["target_revision"] == 1
    archive = result["pinned"]["archive"]
    assert archive["key"] == "Exports/FB.zip" and archive["b2_version"] == "v0001"
    inv = result["inventory"]
    assert (inv["entries"], inv["matched"]) == (3, 1)
    assert inv["mismatch_kinds"] == {
        "size_mismatch": 1,
        "entry_not_extracted": 1,
        "extracted_not_in_archive": 1,
    }
    assert inv["object_lock"]["bucket"]["enabled"] == "true"
    assert inv["object_lock"]["applied_by_propria"] == "none"
    rows, _ = await catalog.page_members(store, MATTER, "c-fb")
    by_path = {r["path"]: r for r in rows}
    assert by_path["Exports/FB/message_1.json"]["archive_entry"] == "message_1.json"
    assert by_path["Exports/FB/photos/a.jpg"]["mismatch"] == "size_mismatch"
    assert by_path["Exports/FB/extra.txt"]["mismatch"] == "extracted_not_in_archive"
    assert all(r["b2_version"] and r["status"] == "ok" for r in rows)
    assert not [p for p in bucket.puts], "no write credential: nothing may be written"


async def test_missing_write_credential_fails_loudly_and_still_records_the_mark(world):
    bucket, store, _ = world
    result = await mark(command())
    manifest = result["manifest"]
    assert manifest["status"] == "credential_missing"
    assert manifest["detail"].startswith("manifest write credential not configured")
    assert "writeFiles" in manifest["needed"] and "deleteFiles" in manifest["needed"]
    row = await catalog.get_container(store, MATTER, "c-fb")
    assert row["manifest_status"] == "credential_missing" and row["revision"] == 1
    assert (
        row["manifest"]["path"] == "Exports/FB.propria.json"
        and row["manifest"].get("revision") is None
    )
    assert bucket.puts == []


async def test_manifest_is_written_next_to_the_files_and_revisions_are_b2_versions(
    world, monkeypatch, tmp_path
):
    bucket, store, _ = world
    install_bucket(monkeypatch, tmp_path, bucket, write=True)
    first = await mark(command(), "2026-10-31T10:00:00Z")
    assert first["manifest"]["status"] == "written"
    second = await mark(command(), "2026-10-31T11:00:00Z")
    key = PREFIX + "Exports/FB.propria.json"
    versions = bucket.objects[key]
    assert [v["version"] for v in versions] == [
        first["manifest"]["b2_version"],
        second["manifest"]["b2_version"],
    ]
    assert all(v["meta"] == {"propria-manifest": "1"} for v in versions)
    old, new = (json.loads(v["data"]) for v in versions)
    assert (old["revision"], new["revision"]) == (1, 2)
    assert new["previous_manifest"] == {
        "revision": 1,
        "b2_version": first["manifest"]["b2_version"],
    }
    assert new["marked_by"] == "owner" and new["marked_at"] == "2026-10-31T11:00:00Z"
    assert new["archive"]["b2_version"] == "v0001" and new["archive"]["size"] > 0
    entries = {e["path"]: e for e in new["entries"]}
    assert entries["message_1.json"]["crc32"] == zlib.crc32(b"{}" * 10)
    assert entries["message_1.json"]["extracted_as"] == "message_1.json"
    assert {m["path"] for m in new["members"]} == {
        "Exports/FB/message_1.json",
        "Exports/FB/photos/a.jpg",
        "Exports/FB/extra.txt",
    }
    assert {m["kind"] for m in new["mismatches"]} == {
        "size_mismatch",
        "entry_not_extracted",
        "extracted_not_in_archive",
    }
    assert new["object_lock"]["bucket"]["enabled"] == "true"
    assert (
        set(bucket.objects[PREFIX + "Exports/FB.zip"][0])
        and len(bucket.objects[PREFIX + "Exports/FB.zip"]) == 1
    )
    assert [p["key"] for p in bucket.puts] == [key, key]


async def test_concurrent_publishes_of_one_manifest_path_never_share_a_spool(
    world, monkeypatch, tmp_path
):
    import asyncio
    import hashlib

    bucket, _, spool = world
    install_bucket(monkeypatch, tmp_path, bucket, write=True)
    root = act.configured_roots()["b2-vault"]
    started = asyncio.Event()

    async def pages(tag: str, first: bool):
        yield [{"path": f"{tag}-0"}]
        if first:
            started.set()
        else:
            await started.wait()
        await asyncio.sleep(0.01)  # the other publish writes while this one is mid-file
        yield [{"path": f"{tag}-1"}]

    results = await asyncio.gather(
        act.publish(
            root,
            "Exports/Same.propria.json",
            {"w": "a"},
            [("rows", pages("a", True))],
            {"kind": "t"},
        ),
        act.publish(
            root,
            "Exports/Same.propria.json",
            {"w": "b"},
            [("rows", pages("b", False))],
            {"kind": "t"},
        ),
    )
    assert [r["status"] for r in results] == ["written", "written"]
    stored = {v["version"]: v["data"] for v in bucket.objects[PREFIX + "Exports/Same.propria.json"]}
    for result in results:
        data = stored[result["b2_version"]]
        assert hashlib.sha256(data).hexdigest() == result["sha256"]
        body = json.loads(data)
        assert [r["path"] for r in body["rows"]] == [f"{body['w']}-0", f"{body['w']}-1"]
    assert not list(spool.glob("manifest-*")), "each publish removes only its own spool"


async def test_the_archive_is_found_past_a_first_page_of_sibling_keys(world):
    bucket, _, _ = world
    # 250 sibling keys sort before FB.zip ("Exports/FB.a..." < "Exports/FB.zip"): page one is full.
    for i in range(250):
        bucket.put(PREFIX + f"Exports/FB.a{i:03d}.txt", b"s")
    marked = await mark(command())
    assert marked["pinned"]["archive"]["key"] == "Exports/FB.zip"
    assert marked["inventory"]["entries"] == 3
    root = act.configured_roots()["b2-vault"]
    async with act.httpx.AsyncClient() as client:
        store = act.ObjectStore(act.configured_credentials(root.scheme), root.bucket, client)
        found = await act.find_archive(store, root, "Exports/FB.zip", "Exports/FB")
        assert found and found["path"] == "Exports/FB.zip"
        assert await act.find_archive(store, root, "Exports/FB.tar", "Exports/FB") is None


async def test_an_archive_that_repeats_a_name_keeps_every_entry(world, monkeypatch, tmp_path):
    import io
    import warnings
    import zipfile

    bucket, store, _ = world
    install_bucket(monkeypatch, tmp_path, bucket, write=True)
    out = io.BytesIO()
    with warnings.catch_warnings(), zipfile.ZipFile(out, "w") as archive:
        warnings.simplefilter("ignore")  # zipfile warns on the duplicate name we want
        archive.writestr("message_1.json", b"{}" * 10)
        archive.writestr("message_1.json", b"second copy")
        archive.writestr("photos/a.jpg", b"x" * 50)
    bucket.put(PREFIX + "Exports/FB.zip", out.getvalue())
    marked = await mark(command())
    assert marked["inventory"]["entries"] == 3
    rows = await catalog.page_entries(store, MATTER, "c-fb", limit=1)
    seen = []
    while rows:
        seen += rows
        last = rows[-1]
        rows = await catalog.page_entries(
            store, MATTER, "c-fb", after=last["path"], after_occurrence=last["occurrence"], limit=1
        )
    assert [(r["path"], r["occurrence"], r["size"]) for r in seen] == [
        ("message_1.json", 0, 20),
        ("message_1.json", 1, 11),
        ("photos/a.jpg", 0, 50),
    ]
    assert seen[1]["mismatch"] == "duplicate_entry"
    body = json.loads(bucket.latest(PREFIX + "Exports/FB.propria.json")["data"])
    assert [(e["path"], e.get("occurrence", 0)) for e in body["entries"]] == [
        ("message_1.json", 0),
        ("message_1.json", 1),
        ("photos/a.jpg", 0),
    ]
    assert ("duplicate_entry", "message_1.json") in {
        (m["kind"], m["path"]) for m in body["mismatches"]
    }
    again = await mark(command(), "2026-10-31T11:00:00Z")
    assert again["inventory"]["entries"] == 3, "a refresh rewrites the same three rows"
    assert len(await catalog.page_entries(store, MATTER, "c-fb")) == 3


async def test_a_foreign_object_at_the_manifest_name_is_never_overwritten(
    world, monkeypatch, tmp_path
):
    bucket, _, _ = world
    install_bucket(monkeypatch, tmp_path, bucket, write=True)
    bucket.put(PREFIX + "Exports/FB.propria.json", b"someone else's file")
    result = await mark(command())
    assert result["manifest"]["status"] == "failed"
    assert "not a Propria manifest" in result["manifest"]["detail"]
    assert bucket.puts == [] and len(bucket.objects[PREFIX + "Exports/FB.propria.json"]) == 1


async def test_archive_only_records_pending_extraction_and_does_not_fake_it(world):
    bucket, store, _ = world
    bucket.put(PREFIX + "Exports/Solo.zip", make_zip({"a.txt": b"aa", "b/c.txt": b"c"}))
    cmd = {**command("Exports/Solo.zip", "archive"), "container_id": "c-solo"}
    result = await mark(cmd)
    assert result["pinned"]["archive_state"] == "archive_only: extraction pending"
    assert result["pinned"]["member_count"] == 1
    assert result["inventory"]["entries"] == 2 and result["inventory"]["matched"] == 0
    assert result["inventory"]["mismatches"] == 0
    rows, _ = await catalog.page_members(store, MATTER, "c-solo")
    assert [(r["path"], r["role"]) for r in rows] == [("Exports/Solo.zip", "archive")]
    row = await catalog.get_container(store, MATTER, "c-solo")
    assert row["archive_state"] == "archive_only: extraction pending"


async def test_a_damaged_archive_is_a_recorded_mismatch_not_a_crash(world):
    bucket, store, _ = world
    bucket.put(PREFIX + "Exports/Bad.zip", b"this is not a zip file at all" * 10)
    result = await mark({**command("Exports/Bad.zip", "archive"), "container_id": "c-bad"})
    assert result["inventory"]["mismatch_kinds"] == {"archive_unreadable": 1}
    row = await catalog.get_container(store, MATTER, "c-bad")
    assert row["mismatches"][0]["kind"] == "archive_unreadable"


async def test_refresh_flags_changed_and_missing_members_and_never_drops_a_mark(world):
    bucket, store, _ = world
    await mark(command())
    bucket.put(PREFIX + "Exports/FB/extra.txt", b"edited after marking")  # new version
    del bucket.objects[PREFIX + "Exports/FB/message_1.json"]  # gone
    bucket.put(PREFIX + "Exports/FB/new.txt", b"late arrival")
    result = await mark(command())
    assert result["pinned"]["target_revision"] == 2
    rows, _ = await catalog.page_members(store, MATTER, "c-fb")
    by_path = {r["path"]: r for r in rows}
    assert len(rows) == 4, "no member row is dropped"
    assert by_path["Exports/FB/extra.txt"]["status"] == "changed"
    assert (
        by_path["Exports/FB/extra.txt"]["b2_version"]
        != by_path["Exports/FB/extra.txt"]["current_version"]
    )
    assert by_path["Exports/FB/message_1.json"]["status"] == "missing"
    assert by_path["Exports/FB/message_1.json"]["b2_version"], "the pin survives the loss"
    assert (
        by_path["Exports/FB/new.txt"]["status"] == "ok"
        and by_path["Exports/FB/new.txt"]["added_revision"] == 2
    )
    row = await catalog.get_container(store, MATTER, "c-fb")
    assert row["revision"] == 2 and row["flagged_member_count"] == 2


async def test_a_retried_container_commit_returns_the_stored_result_not_a_conflict(world):
    """Temporal retries an Activity whose completion was lost after the CAS write committed."""
    _, store, _ = world
    cmd = {**command(), "request_key": "retry-key"}
    first = await mark(cmd)
    request = {
        "command": cmd,
        "members": first["pinned"],
        "inventory": first["inventory"],
        "manifest": first["manifest"],
        "marked_at": "2026-10-31T10:00:00Z",
        "workflow_id": "wf",
    }
    before = await catalog.get_container(store, MATTER, "c-fb")
    again = await act.mark_container_activity(request)
    assert again == first["done"], "the retry reports exactly what the first commit reported"
    assert again["revision"] == 1
    assert await catalog.get_container(store, MATTER, "c-fb") == before, "nothing rewritten"
    # A different workflow ID is still recognised by the same request key (and the reverse).
    assert await act.mark_container_activity({**request, "workflow_id": "wf-other"}) == again
    other_key = {**cmd, "request_key": "other-key"}
    assert await act.mark_container_activity({**request, "command": other_key}) == again


async def test_a_competing_container_write_at_the_same_revision_still_conflicts(world):
    _, store, _ = world
    first = await mark(command())
    competing = {
        "command": {**command(), "request_key": "someone-else"},
        "members": first["pinned"],
        "inventory": first["inventory"],
        "manifest": first["manifest"],
        "marked_at": "2026-10-31T10:05:00Z",
        "workflow_id": "wf-competing",
    }
    with pytest.raises(ApplicationError) as caught:
        await act.mark_container_activity(competing)
    assert caught.value.type == "ContainerConflict" and not caught.value.non_retryable
    row = await catalog.get_container(store, MATTER, "c-fb")
    assert row["last_workflow_id"] == "wf" and row["revision"] == 1, "the competing write lost"
    # A genuine refresh (next revision) is not mistaken for a retry.
    refreshed = await mark(command())
    assert refreshed["done"]["revision"] == 2


async def test_a_selection_that_would_split_a_marked_container_is_refused(world):
    await mark(command())
    nested = {**command("Exports/FB/photos"), "container_id": "c-nested"}
    with pytest.raises(ApplicationError) as caught:
        await act.container_members_activity({"command": nested})
    assert caught.value.non_retryable and "split" in str(caught.value)
    with pytest.raises(ApplicationError):
        await act.container_members_activity(
            {"command": {**command("Exports/Nope"), "container_id": "c-x"}}
        )


async def test_packages_reference_container_members_and_are_marked_as_units(
    world, monkeypatch, tmp_path
):
    bucket, store, _ = world
    install_bucket(monkeypatch, tmp_path, bucket, write=True)
    await mark(command())
    cmd = {
        **command(),
        "kind": "package",
        "package_id": "pkg-1",
        "package_name": "Messenger chats",
        "fingerprint": "fp",
        "members": [{"path": "Exports/FB/photos/"}, {"path": "Exports/FB/message_1.json"}],
    }
    resolved = await act.package_members_activity({"command": cmd})
    assert resolved["member_count"] == 2
    manifest = await act.write_manifest_activity(
        {"command": cmd, "members": resolved, "marked_at": "2026-10-31T12:00:00Z"}
    )
    assert manifest["status"] == "written"
    assert manifest["path"] == "Exports/FB.packages/Messenger-chats.propria.json"
    body = json.loads(bucket.latest(PREFIX + manifest["path"])["data"])
    assert body["container_manifest"]["path"] == "Exports/FB.propria.json"
    assert [m["path"] for m in body["members"]] == [
        "Exports/FB/photos/a.jpg",
        "Exports/FB/message_1.json",
    ]
    done = await act.mark_package_activity(
        {
            "command": cmd,
            "members": resolved,
            "manifest": manifest,
            "marked_at": "2026-10-31T12:00:00Z",
        }
    )
    again = await act.mark_package_activity(
        {
            "command": cmd,
            "members": resolved,
            "manifest": manifest,
            "marked_at": "2026-10-31T12:00:00Z",
        }
    )
    assert done["revision"] == again["revision"] == 1, "a retried Activity is idempotent"
    packages = await catalog.packages_of(store, MATTER, "c-fb")
    assert packages == [
        {"package_id": "pkg-1", "name": "Messenger chats", "member_count": 2, "fingerprint": "fp"}
    ]
    marks = await catalog.marks_for(
        store,
        MATTER,
        "b2-vault",
        ["Exports/FB/message_1.json", "Exports/FB/extra.txt", "Exports/FB"],
        ["Exports", "Exports/FB"],
    )
    assert {m["kind"] for m in marks["Exports/FB/message_1.json"]} == {"container", "package"}
    assert [m["kind"] for m in marks["Exports/FB/extra.txt"]] == ["container"]
    assert [m["name"] for m in marks["Exports/FB"]] == ["FB export"]


async def test_a_package_member_outside_the_container_is_refused(world):
    await mark(command())
    cmd = {
        **command(),
        "kind": "package",
        "package_id": "p",
        "package_name": "n",
        "members": [{"path": "Exports/Other/file.txt"}],
    }
    with pytest.raises(ApplicationError) as caught:
        await act.package_members_activity({"command": cmd})
    assert caught.value.non_retryable
    cmd["members"] = [{"path": "Exports/FB/nothing/"}]
    with pytest.raises(ApplicationError):
        await act.package_members_activity({"command": cmd})


async def test_a_large_container_pages_through_the_catalog_without_a_cap(world):
    bucket, store, _ = world
    for i in range(1300):
        bucket.put(PREFIX + f"Big/export/f{i:05d}.txt", b"x")
    cmd = {**command("Big/export"), "container_id": "c-big"}
    pinned = await act.container_members_activity({"command": cmd})
    assert pinned["member_count"] == 1300
    seen, after, pages = [], "", 0
    while after is not None:
        rows, after = await catalog.page_members(store, MATTER, "c-big", after=after, limit=200)
        seen += [r["path"] for r in rows]
        pages += 1
    assert len(seen) == 1300 and len(set(seen)) == 1300 and pages == 7
