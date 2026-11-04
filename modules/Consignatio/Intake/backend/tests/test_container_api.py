"""Container routes: identity, tree with marks, creation, packages, guard, progress.

The catalog is real embedded SurrealDB and the bucket an S3-compatible fake. Only Temporal is stood
in
for, because no Temporal server runs in a test: the start call is recorded and the pollers lookup is
driven with a minimal service object.
"""

from __future__ import annotations

import duckdb
import httpx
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
from fastapi import FastAPI

from casebible_index.investigation import container_activities, container_api, container_tree
from casebible_index.investigation.container_api import queue_pollers

pytestmark = pytest.mark.asyncio
HEADERS = {
    "X-Propria-Subject": "owner",
    "X-Propria-Matter-Id": "matter-1",
}


@pytest_asyncio.fixture
async def api(monkeypatch, tmp_path):
    """The container router over a seeded bucket and catalog; yields (client, bucket, started)."""
    real_async = httpx.AsyncClient
    bucket = FakeBucket()
    entries = {"message_1.json": b"{}" * 10, "photos/a.jpg": b"x" * 50}
    bucket.put(PREFIX + "Exports/FB.zip", make_zip(entries))
    for name, data in entries.items():
        bucket.put(PREFIX + "Exports/FB/" + name, data)
    bucket.put(PREFIX + "Exports/Other/readme.txt", b"hi")
    monkeypatch.setenv("INTAKE_SPOOL_DIR", str(tmp_path))
    install_bucket(monkeypatch, tmp_path, bucket)
    started: list[dict] = []

    async def start(prefix, key, payload):
        started.append({"prefix": prefix, "payload": payload})
        return prefix + "workflow-1"

    monkeypatch.setattr(container_api, "start_workflow", start)
    app = FastAPI()
    app.include_router(container_api.router)
    async with embedded_store() as store:
        patch_sessions(monkeypatch, store)
        async with real_async(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            yield client, bucket, started


async def test_every_route_needs_the_subject_and_matter_headers(api):
    client, _, _ = api
    missing = await client.get("/context/containers/roots")
    assert missing.status_code == 403 and "X-Propria-Subject" in missing.json()["detail"]
    no_matter = await client.get(
        "/context/containers/roots", headers={"X-Propria-Subject": "owner"}
    )
    assert no_matter.status_code == 403 and "X-Propria-Matter-Id" in no_matter.json()["detail"]
    clash = await client.get(
        "/context/containers/roots", headers={**HEADERS, "X-authentik-uid": "someone-else"}
    )
    assert clash.status_code == 403


async def test_roots_lists_the_b2_root_and_the_catalog_only_when_configured(api, monkeypatch):
    client, _, _ = api
    monkeypatch.delenv("INTAKE_CATALOG_DSN", raising=False)
    assert (await client.get("/context/containers/roots", headers=HEADERS)).json() == [
        {"id": "b2-vault", "label": "B2 / Casevault", "kind": "b2"}
    ]
    monkeypatch.setenv("INTAKE_CATALOG_DSN", "postgres://configured")
    kinds = [
        r["kind"] for r in (await client.get("/context/containers/roots", headers=HEADERS)).json()
    ]
    assert kinds == ["b2", "catalog"]


async def test_tree_lists_live_b2_with_versions_and_joins_marks(api, monkeypatch):
    client, _, _ = api
    top = (
        await client.get(
            "/context/containers/tree",
            params={"root": "b2-vault", "prefix": "Exports"},
            headers=HEADERS,
        )
    ).json()
    assert [(e["name"], e["kind"]) for e in top["entries"]] == [
        ("FB", "folder"),
        ("Other", "folder"),
        ("FB.zip", "archive"),
    ]
    assert (
        top["entries"][2]["b2_version"]
        and top["entries"][2]["size"] > 0
        and top["next_cursor"] is None
    )
    await mark(command())
    inside = (
        await client.get(
            "/context/containers/tree",
            params={"root": "b2-vault", "prefix": "Exports/FB"},
            headers=HEADERS,
        )
    ).json()
    assert [e["name"] for e in inside["entries"]] == ["photos", "message_1.json"]
    assert all(
        e["marks"] == [{"kind": "container", "id": "c-fb", "name": "FB export"}]
        for e in inside["entries"]
    )
    assert inside["entries"][1]["b2_version"]
    beside = (
        await client.get(
            "/context/containers/tree",
            params={"root": "b2-vault", "prefix": "Exports"},
            headers=HEADERS,
        )
    ).json()
    marked = {e["name"]: e["marks"] for e in beside["entries"]}
    assert marked["FB"] and marked["FB.zip"] and marked["Other"] == []


async def test_tree_pages_with_a_cursor_and_rejects_escapes(api):
    client, bucket, _ = api
    for i in range(5):
        bucket.put(PREFIX + f"Paged/f{i}.txt", b"x")
    first = (
        await client.get(
            "/context/containers/tree",
            params={"root": "b2-vault", "prefix": "Paged"},
            headers=HEADERS,
        )
    ).json()
    assert len(first["entries"]) == 5
    for bad in ("../x", "/abs", "a//b"):
        r = await client.get(
            "/context/containers/tree", params={"root": "b2-vault", "prefix": bad}, headers=HEADERS
        )
        assert r.status_code == 422
    assert (
        await client.get("/context/containers/tree", params={"root": "nope"}, headers=HEADERS)
    ).status_code == 422
    assert (
        await client.get(
            "/context/containers/tree", params={"root": "b2-vault", "cursor": "!!"}, headers=HEADERS
        )
    ).status_code == 422


async def test_creating_a_container_starts_the_workflow_with_a_stable_id(api):
    client, _, started = api
    body = {"root": "b2-vault", "path": "Exports/FB.zip", "request_key": "rk-1"}
    first = await client.post(
        "/context/containers", json=body, headers={**HEADERS, "Idempotency-Key": "rk-1"}
    )
    assert first.status_code == 202
    again = await client.post("/context/containers", json=body, headers=HEADERS)
    assert first.json()["container_id"] == again.json()["container_id"]
    folder = await client.post(
        "/context/containers", json={**body, "path": "Exports/FB"}, headers=HEADERS
    )
    assert folder.json()["container_id"] == first.json()["container_id"], (
        "folder and archive are one container"
    )
    payload = started[0]["payload"]
    assert (
        payload["kind"] == "container"
        and payload["path_kind"] == "archive"
        and payload["base"] == "Exports/FB"
    )
    assert first.json()["workflow_id"] == "container-workflow-1"


async def test_creation_rejects_bad_requests_before_dispatch(api):
    client, _, started = api
    ok = {"root": "b2-vault", "path": "Exports/FB", "request_key": "k"}
    assert (
        await client.post("/context/containers", json={**ok, "path": "../x"}, headers=HEADERS)
    ).status_code == 422
    assert (
        await client.post("/context/containers", json={**ok, "root": "r2"}, headers=HEADERS)
    ).status_code == 422
    assert started == []


async def test_creation_leaves_existence_and_nesting_checks_to_the_activity(api):
    """The route does no bucket or catalog pre-flight: a missing or nested path still starts."""
    client, bucket, started = api
    await mark(command())
    before = len(bucket.requests)
    ok = {"root": "b2-vault", "request_key": "k"}
    for path in ("Exports/Missing", "Exports/FB/photos"):
        created = await client.post(
            "/context/containers", json={**ok, "path": path}, headers=HEADERS
        )
        assert created.status_code == 202
    assert len(started) == 2 and len(bucket.requests) == before


async def test_a_folder_whose_first_key_is_deleted_still_counts_as_existing(api, monkeypatch):
    """Delete markers are filtered, so the first page can be empty while a later one is not."""
    _, bucket, _ = api
    for name in ("a-gone.txt", "b-gone.txt"):
        bucket.put(PREFIX + "Exports/Mixed/" + name, b"old")
        bucket.remove(PREFIX + "Exports/Mixed/" + name)
    bucket.put(PREFIX + "Exports/Mixed/c-live.txt", b"live")
    # One key per page, so the first two pages hold nothing but delete markers.
    monkeypatch.setattr(container_activities, "EXISTENCE_PAGE", 1)
    cmd = command("Exports/Mixed", container_id="c-mixed")
    pinned = await container_activities.container_members_activity({"command": cmd})
    assert pinned["member_count"] == 1
    # A folder whose every key is deleted is refused by the Activity.
    bucket.remove(PREFIX + "Exports/Mixed/c-live.txt")
    other = command("Exports/Mixed", container_id="c-mixed-2")
    with pytest.raises(Exception, match="Nothing exists"):
        await container_activities.container_members_activity({"command": other})


async def test_any_under_follows_the_cursor_past_many_filtered_pages(api):
    _, bucket, _ = api
    for number in range(250):
        key = PREFIX + f"Exports/Wide/{number:04d}.txt"
        bucket.put(key, b"old")
        bucket.remove(key)
    bucket.put(PREFIX + "Exports/Wide/9999.txt", b"live")
    root = container_api.root_of("b2-vault")
    async with httpx.AsyncClient() as http:
        store = container_api.read_store(root, http)
        assert await container_activities.any_under(store, root, "Exports/Wide/") is True
        assert await container_activities.any_under(store, root, "Exports/Nothing/") is False


async def test_a_mode_parameter_from_an_older_client_is_ignored(api):
    client, _, started = api
    for mode in ("DEV", "TEST", "dev"):
        r = await client.post(
            "/context/containers",
            params={"mode": mode},
            json={"root": "b2-vault", "path": "Exports/FB", "request_key": "k"},
            headers=HEADERS,
        )
        assert r.status_code == 202
    assert len(started) == 3
    assert (
        await client.get("/context/containers", params={"mode": "DEV"}, headers=HEADERS)
    ).status_code == 200


async def test_list_and_read_page_members_and_report_the_manifest(api):
    client, _, _ = api
    await mark(command())
    listing = (await client.get("/context/containers", headers=HEADERS)).json()
    assert listing["items"] == [
        {
            "container_id": "c-fb",
            "label": "FB export",
            "root": "b2-vault",
            "path": "Exports/FB",
            "member_count": 2,
            "package_count": 0,
            "manifest_status": "credential_missing",
        }
    ]
    assert listing["next_cursor"] is None
    detail = (await client.get("/context/containers/c-fb", headers=HEADERS)).json()
    assert detail["container"]["archive_state"] == "extracted" and detail["packages"] == []
    assert detail["manifest"]["status"] == "credential_missing"
    assert (
        detail["manifest"]["path"] == "Exports/FB.propria.json"
        and detail["manifest"]["mismatches"] == []
    )
    assert [(m["path"], m["status"]) for m in detail["members"]] == [
        ("Exports/FB/message_1.json", "ok"),
        ("Exports/FB/photos/a.jpg", "ok"),
    ]
    assert (
        detail["members"][0]["archive_entry"] == "message_1.json"
        and detail["members"][0]["b2_version"]
    )
    assert detail["members_next_cursor"] is None
    assert (await client.get("/context/containers/nope", headers=HEADERS)).status_code == 404


async def test_package_creation_needs_a_marked_container_and_leaves_member_checks_to_the_activity(
    api,
):
    client, _, started = api
    await mark(command())
    body = {
        "name": "Chats",
        "request_key": "p1",
        "members": [{"path": "Exports/Other/readme.txt"}, {"path": "Exports/FB/nothing/"}],
    }
    assert (
        await client.post("/context/containers/missing/packages", json=body, headers=HEADERS)
    ).status_code == 404
    assert (
        await client.post("/context/containers/c-fb/packages", json=body, headers=HEADERS)
    ).status_code == 202
    started.clear()
    ok = {
        "name": "Chats",
        "request_key": "p1",
        "members": [{"path": "Exports/FB/"}, {"path": "Exports/FB/message_1.json"}],
    }
    good = await client.post("/context/containers/c-fb/packages", json=ok, headers=HEADERS)
    assert good.status_code == 202 and good.json()["workflow_id"] == "package-workflow-1"
    sent = started[0]["payload"]
    assert sent["package_id"] == good.json()["package_id"] and sent["kind"] == "package"
    assert sent["members"] == ok["members"]
    again = await client.post("/context/containers/c-fb/packages", json=ok, headers=HEADERS)
    assert again.json()["package_id"] == good.json()["package_id"]


async def test_oversized_package_bodies_are_refused_and_folders_keep_them_small(api):
    client, _, _ = api
    await mark(command())
    huge = {
        "name": "n",
        "request_key": "k",
        "members": [{"path": "Exports/FB/" + "x" * 900 + str(i)} for i in range(2000)],
    }
    assert (
        await client.post("/context/containers/c-fb/packages", json=huge, headers=HEADERS)
    ).status_code == 413


async def test_package_name_and_request_key_conflicts(api):
    client, _, _ = api
    from casebible_index.investigation import container_catalog as catalog

    await mark(command())
    store = await _store()
    await catalog.write_package_row(
        store,
        "matter-1",
        "pkg-existing",
        "c-fb",
        {
            "category": "unknown",
            "unit_slug": "Chats",
            "metadata": {"fingerprint": "fp"},
            "member_count": 1,
        },
        "Chats",
    )
    body = {"name": "Chats", "request_key": "new-key", "members": [{"path": "Exports/FB/"}]}
    taken = await client.post("/context/containers/c-fb/packages", json=body, headers=HEADERS)
    assert taken.status_code == 409 and "already exists" in taken.json()["detail"]
    # Same manifest key under a different spelling ("Chats" vs "Chats!") is refused too.
    body = {"name": "Chats!", "request_key": "other-key", "members": [{"path": "Exports/FB/"}]}
    same_slug = await client.post("/context/containers/c-fb/packages", json=body, headers=HEADERS)
    assert same_slug.status_code == 409 and "manifest name 'Chats'" in same_slug.json()["detail"]


async def _store():
    """The embedded store the patched sessions yield."""
    import casebible_index.investigation.container_api as module

    async with module.graph_session("owner") as (store, _, _):
        return store


async def test_guard_refuses_marked_members_manifests_and_archives(api):
    client, _, _ = api
    await mark(command())
    paths = [
        "Exports/FB/photos/a.jpg",
        "Exports/FB.zip",
        "Exports/FB.propria.json",
        "Exports/FB.packages/x.propria.json",
        "Exports/Other/readme.txt",
    ]
    r = (
        await client.post(
            "/context/containers/guard",
            json={"root": "b2-vault", "paths": paths, "operation": "delete"},
            headers=HEADERS,
        )
    ).json()
    assert r["blocked"] and [x["path"] for x in r["reasons"]] == paths[:4]
    assert r["reasons"][0]["rule"] == "inside a marked container"
    free = (
        await client.post(
            "/context/containers/guard",
            json={"root": "b2-vault", "paths": paths[4:], "operation": "move"},
            headers=HEADERS,
        )
    ).json()
    assert free["blocked"] is False


async def test_workflow_progress_rejects_foreign_ids(api):
    client, _, _ = api
    assert (
        await client.get("/context/containers/c-fb/workflow/process-unit-x", headers=HEADERS)
    ).status_code == 404


class _Service:
    """A minimal Temporal workflow service: it answers DescribeTaskQueue like the real one."""

    def __init__(self, pollers=None, fail=False):
        self.pollers, self.fail, self.asked = pollers, fail, []

    async def describe_task_queue(self, request):
        self.asked.append((request.task_queue.name, request.task_queue_type))
        if self.fail:
            raise RuntimeError("temporal unavailable")
        return type("Response", (), {"pollers": [object()] * self.pollers})()


class _Client:
    namespace = "default"

    def __init__(self, service):
        self.workflow_service = service


async def test_pollers_are_counted_and_a_failed_lookup_is_null_never_zero():
    assert await queue_pollers(_Client(_Service(3)), "proffer-desktop-v1") == 3
    assert await queue_pollers(_Client(_Service(0)), "proffer-desktop-v1") == 0
    assert await queue_pollers(_Client(_Service(fail=True)), "proffer-desktop-v1") is None
    assert await queue_pollers(_Client(_Service(1)), "") is None
    service = _Service(2)
    await queue_pollers(_Client(service), "superindex", activity=True)
    assert service.asked == [("superindex", 2)]  # TASK_QUEUE_TYPE_ACTIVITY


async def test_catalog_search_and_tree_use_literal_matching_over_the_catalog_view():
    con = duckdb.connect()
    con.execute("ATTACH ':memory:' AS catalog")
    con.execute("CREATE SCHEMA catalog.si")
    con.execute(
        "CREATE TABLE catalog.si.si_superindex_source_current (key VARCHAR, size BIGINT, bucket VARCHAR, modtime VARCHAR)"  # noqa: E501
    )
    rows = [
        ("consignatio/casevault/Exports/FB.zip", 9, "salem-data"),
        ("consignatio/casevault/Exports/FB/a_b.json", 3, "salem-data"),
        ("consignatio/casevault/Exports/FB/axb.json", 3, "salem-data"),
        ("elsewhere/x.txt", 1, "other"),
    ]
    con.executemany(
        "INSERT INTO catalog.si.si_superindex_source_current VALUES (?, ?, ?, '2026-01-01')",
        rows,
    )
    hits, nxt = container_tree.catalog_search(con, ["salem-data"], PREFIX, "A_B")
    assert nxt is None
    assert [h["path"] for h in hits] == ["consignatio/casevault/Exports/FB/a_b.json"], (
        "_ is not a wildcard"
    )
    assert (
        container_tree.catalog_search(con, ["salem-data"], PREFIX, "zip")[0][0]["kind"] == "archive"
    )
    first, cursor = container_tree.catalog_search(con, ["salem-data"], PREFIX, "FB", limit=1)
    second, last = container_tree.catalog_search(
        con, ["salem-data"], PREFIX, "FB", after=cursor, limit=5
    )
    assert len(first) == 1 and cursor and len(second) == 2 and last is None, (
        "search pages on, nothing is dropped"
    )
    entries, nxt = container_tree.catalog_tree(con, "salem-data", PREFIX + "Exports/")
    assert [(e["name"], e["kind"]) for e in entries] == [
        ("FB", "folder"),
        ("FB.zip", "archive"),
    ] and nxt is None


async def test_catalog_tree_accepts_its_own_name_cursor(api, monkeypatch):
    """The catalog root pages by entry name; that cursor must not go through the B2 decoder."""
    client, _, _ = api
    con = duckdb.connect()
    con.execute("ATTACH ':memory:' AS catalog")
    con.execute("CREATE SCHEMA catalog.si")
    con.execute(
        "CREATE TABLE catalog.si.si_superindex_source_current "
        "(key VARCHAR, size BIGINT, bucket VARCHAR, modtime VARCHAR)"
    )
    con.executemany(
        "INSERT INTO catalog.si.si_superindex_source_current VALUES (?, 1, 'salem-data', '2026-01-01')",  # noqa: E501
        [(PREFIX + "Exports/a.json",), (PREFIX + "Exports/b.json",)],
    )
    from casebible_index.investigation import container_api

    monkeypatch.setenv("INTAKE_CATALOG_DSN", "postgres://configured")
    monkeypatch.setattr(container_api, "connect_catalog", lambda dsn: con)
    response = await client.get(
        "/context/containers/tree",
        params={"root": "catalog", "prefix": "consignatio/casevault/Exports", "cursor": "a.json"},
        headers=HEADERS,
    )
    assert response.status_code == 200, response.text
    assert [e["name"] for e in response.json()["entries"]] == ["b.json"]


def _search_catalog(rows: list[tuple[str, str]]) -> duckdb.DuckDBPyConnection:
    """A catalog view holding (bucket, key) rows, each 1 byte."""
    con = duckdb.connect()
    con.execute("ATTACH ':memory:' AS catalog")
    con.execute("CREATE SCHEMA catalog.si")
    con.execute(
        "CREATE TABLE catalog.si.si_superindex_source_current "
        "(key VARCHAR, size BIGINT, bucket VARCHAR, modtime VARCHAR)"
    )
    con.executemany(
        "INSERT INTO catalog.si.si_superindex_source_current VALUES (?, 1, ?, '2026-01-01')",
        [(key, bucket) for bucket, key in rows],
    )
    return con


async def test_unscoped_search_maps_each_hit_to_its_root_and_a_selectable_path(api, monkeypatch):
    """Hits come back as full bucket keys; the UI must be able to mark them under a real root."""
    client, _, _ = api
    await mark(command())
    con = _search_catalog(
        [
            ("salem-data", PREFIX + "Exports/FB/message_1.json"),
            ("salem-data", PREFIX + "Exports/Other/message_1.txt"),
            ("salem-data", "elsewhere/message_1.json"),  # same bucket, outside every root
            ("other-bucket", PREFIX + "Exports/message_1.json"),  # no configured root: bucket
        ]
    )
    monkeypatch.setenv("INTAKE_CATALOG_DSN", "postgres://configured")
    monkeypatch.setattr(container_api, "connect_catalog", lambda dsn: con)
    page = (
        await client.get("/context/containers/search", params={"q": "message_1"}, headers=HEADERS)
    ).json()
    assert page["root"] == "catalog"
    by_key = {e["path"]: e for e in page["entries"]}
    inside = by_key[PREFIX + "Exports/FB/message_1.json"]
    assert (inside["root"], inside["root_path"]) == ("b2-vault", "Exports/FB/message_1.json")
    assert inside["marks"] == [{"kind": "container", "id": "c-fb", "name": "FB export"}]
    assert by_key[PREFIX + "Exports/Other/message_1.txt"]["marks"] == []
    outside = by_key["elsewhere/message_1.json"]
    assert (outside["root"], outside["root_path"]) == (None, None)
    assert PREFIX + "Exports/message_1.json" not in by_key, "buckets of no configured root"
    assert all("bucket" not in e for e in page["entries"]), "the bucket is not exposed"


async def test_unscoped_search_prefers_the_longest_matching_root_prefix(api, monkeypatch):
    client, _, _ = api
    monkeypatch.setenv(
        "SOURCE_ROOTS_JSON",
        '[{"id":"wide","label":"Wide","url":"b2://salem-data/consignatio/casevault/"},'
        '{"id":"narrow","label":"Narrow","url":"b2://salem-data/consignatio/casevault/Exports/"}]',
    )
    con = _search_catalog([("salem-data", PREFIX + "Exports/FB/a.json")])
    monkeypatch.setenv("INTAKE_CATALOG_DSN", "postgres://configured")
    monkeypatch.setattr(container_api, "connect_catalog", lambda dsn: con)
    page = (
        await client.get("/context/containers/search", params={"q": "a.json"}, headers=HEADERS)
    ).json()
    (hit,) = page["entries"]
    assert (hit["root"], hit["root_path"]) == ("narrow", "FB/a.json")


async def test_scoped_search_keeps_root_relative_paths_and_hides_the_bucket(api, monkeypatch):
    client, _, _ = api
    con = _search_catalog([("salem-data", PREFIX + "Exports/FB/a.json")])
    monkeypatch.setenv("INTAKE_CATALOG_DSN", "postgres://configured")
    monkeypatch.setattr(container_api, "connect_catalog", lambda dsn: con)
    page = (
        await client.get(
            "/context/containers/search",
            params={"q": "a.json", "root": "b2-vault"},
            headers=HEADERS,
        )
    ).json()
    assert page["root"] == "b2-vault"
    assert [e["path"] for e in page["entries"]] == ["Exports/FB/a.json"]
    assert all("bucket" not in e and "root_path" not in e for e in page["entries"])


def test_default_root_is_the_whole_bucket(monkeypatch):
    """Unset SOURCE_ROOTS_JSON browses salem-data from its root, not only the Casevault (owner, 2026-11-01)."""
    from casebible_index.investigation.container_models import configured_roots

    monkeypatch.delenv("SOURCE_ROOTS_JSON", raising=False)
    root = configured_roots()["b2-vault"]
    assert (root.bucket, root.prefix) == ("salem-data", "")
