"""The placement move end to end through the Platform's Activity stages: copy, verify, publish, relocate, delete.

Runs every stage the Go ContainerPlacementWorkflow calls, in its order, through ``PlacementService.activity`` on a
real embedded Container Studio workspace (documents on). B2 is faked at the object-store seam: the real
``CaseVaultStore`` talks to an in-memory versioned bucket over ``httpx.MockTransport``, so a keyed DELETE leaves a
hide marker and the version stays retained, as B2 does. The PostgreSQL plan lock and the Unity volume read are
replaced by their trivial answers. Byline: Claude Code · Opus 5.5 · 2026-11-23 (Matt: "ITS A MOVE").
"""

from __future__ import annotations

import asyncio
import itertools
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.sax.saxutils import escape

import httpx
import pytest
from fastapi import HTTPException

pytest.importorskip("propria_containerkit", reason="Container Studio kit is not installed in this environment")
pytest.importorskip("casebible_index", reason="Intake backend (casebible_index) is not on the path")

from casebible_index.investigation.container_move import BUCKET, CaseVaultStore  # noqa: E402
from casebible_index.object_store import StoreCredentials  # noqa: E402
from propria_containerkit.membership import fingerprint  # noqa: E402
from propria_containerkit.models import Container, DiscoveryReport, InventoryRow, Package, PackageMember  # noqa: E402
from propria_containerkit.placement import VOLUME_NAME, VOLUME_ROOT, PlacementStore  # noqa: E402
from propria_containerkit.sessions import SessionManager  # noqa: E402
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig  # noqa: E402

from server.studio.placement import PlacementActivityRequest, PlacementService  # noqa: E402

VOLUME = {"full_name": VOLUME_NAME, "volume_id": "move-test-fixture", "volume_type": "EXTERNAL",
          "storage_location": VOLUME_ROOT}
CREDENTIALS = StoreCredentials("fixture-key", "fixture-secret", "https://b2.fixture.invalid", "us-west-004")


class VersionedBucket:
    """An in-memory S3 bucket with versioning: HEAD/GET by version, copy, put, keyed DELETE as a hide marker."""

    def __init__(self):
        self.objects: dict[str, list[dict]] = {}
        self.counter = itertools.count(1)
        self.deletes: list[str] = []  # keyed deletes (hide markers)
        self.version_deletes: list[tuple[str, str]] = []  # deletes that name a version: must never happen

    def seed(self, key: str, body: bytes, version: str) -> None:
        self.objects.setdefault(key, []).append({"version": version, "body": body, "meta": {}, "marker": False})

    def put(self, key: str, body: bytes, meta: dict) -> str:
        version = f"v{next(self.counter)}"
        self.objects.setdefault(key, []).append({"version": version, "body": body, "meta": meta, "marker": False})
        return version

    def current(self, key: str) -> dict | None:
        entries = self.objects.get(key) or []
        return entries[-1] if entries and not entries[-1]["marker"] else None

    def version(self, key: str, version: str) -> dict | None:
        return next((e for e in self.objects.get(key) or [] if e["version"] == version and not e["marker"]), None)

    def handle(self, request: httpx.Request) -> httpx.Response:
        bucket, _, key = unquote(request.url.path).lstrip("/").partition("/")
        assert bucket == BUCKET
        params = request.url.params
        if request.method == "GET" and not key:
            return self.list_versions(params.get("prefix", ""))
        if request.method in ("HEAD", "GET"):
            entry = self.version(key, params["versionId"]) if "versionId" in params else self.current(key)
            if entry is None:
                return httpx.Response(404)
            headers = {"x-amz-version-id": entry["version"], "content-length": str(len(entry["body"])), **entry["meta"]}
            # A byte stream, not ``content``: the store's digest streams the body (``aiter_raw``).
            return httpx.Response(200, headers=headers,
                                  stream=httpx.ByteStream(b"" if request.method == "HEAD" else entry["body"]))
        if request.method == "PUT":
            meta = {k: v for k, v in request.headers.items() if k.startswith("x-amz-meta-") or k == "content-type"}
            source = request.headers.get("x-amz-copy-source")
            if source:
                parts = urlsplit(source)
                source_key = unquote(parts.path).lstrip("/").partition("/")[2]
                original = self.version(source_key, dict(p.split("=", 1) for p in parts.query.split("&"))["versionId"])
                assert original is not None
                version = self.put(key, original["body"], meta)
                return httpx.Response(200, headers={"x-amz-version-id": version},
                                      content=b"<CopyObjectResult><ETag>\"e\"</ETag></CopyObjectResult>")
            return httpx.Response(200, headers={"x-amz-version-id": self.put(key, request.content, meta)})
        if request.method == "DELETE":
            if "versionId" in params:
                self.version_deletes.append((key, params["versionId"]))
                return httpx.Response(204)
            self.deletes.append(key)
            marker = f"m{next(self.counter)}"
            self.objects.setdefault(key, []).append({"version": marker, "body": b"", "meta": {}, "marker": True})
            return httpx.Response(204, headers={"x-amz-version-id": marker, "x-amz-delete-marker": "true"})
        return httpx.Response(405)

    def list_versions(self, prefix: str) -> httpx.Response:
        rows = []
        for key in sorted(k for k in self.objects if k.startswith(prefix)):
            entries = self.objects[key]
            for index, entry in enumerate(entries):
                tag = "DeleteMarker" if entry["marker"] else "Version"
                latest = "true" if index == len(entries) - 1 else "false"
                rows.append(f"<{tag}><Key>{escape(key)}</Key><VersionId>{entry['version']}</VersionId>"
                            f"<IsLatest>{latest}</IsLatest><Size>{len(entry['body'])}</Size></{tag}>")
        body = "<ListVersionsResult><IsTruncated>false</IsTruncated>" + "".join(rows) + "</ListVersionsResult>"
        return httpx.Response(200, content=body.encode())


class Service(PlacementService):
    """The Platform placement service with the fake bucket, the fixture volume and no cross-process lock."""

    def __init__(self, workspace, bucket: VersionedBucket):
        super().__init__(workspace, {})
        self.bucket = bucket

    async def _locked(self, plan_id, operation):
        return await operation()

    async def volume(self):
        return dict(VOLUME)

    @asynccontextmanager
    async def object_store(self):
        async with httpx.AsyncClient(transport=httpx.MockTransport(self.bucket.handle)) as client:
            yield CaseVaultStore(CREDENTIALS, BUCKET, client)

    async def resolve_sources(self, bundle, *, each=False):
        """Unity stand-in: each source is indexed where its pinned locator says."""
        out = {}
        for item in bundle["included_associations"]:
            source = item["source"]
            key = unquote(urlsplit(source["source_locator"]).path).lstrip("/")
            out[source["observation_id"]] = {"bucket": BUCKET, "key": key,
                                             "object_version_id": source["provider_version"], "size": source["size"]}
        return out


@pytest.fixture
def world(tmp_path: Path):
    """A real embedded workspace (documents on), the fake bucket and the service over both."""
    try:
        from importlib import metadata

        metadata.version("surrealdb-embedded")
    except Exception:
        pytest.skip("Native embedded SurrealDB is not installed")
    SessionManager.reset()
    data = tmp_path / "db"
    ws = SurrealWorkspace(WorkspaceConfig(url="surrealkv://" + (data / "surrealkv").as_posix(), data_dir=data,
                                          namespace="studio_test", database="workspace")).connect()
    ws.enable_documents()
    assert ws.documents_ready, ws.document_error
    bucket = VersionedBucket()
    yield ws, bucket, Service(ws, bucket)
    ws.close()
    SessionManager.reset()


def source_key(name: str, path: str) -> str:
    return f"archive/move-tests/{name}/{path}"


def proposal(ws, bucket: VersionedBucket, name: str, paths: tuple[str, ...]) -> str:
    """A detector proposal of whole B2 files, seeded in the fake bucket at their pinned versions."""
    cid, pid = "scan_" + name, "package_" + name
    rows = []
    for index, path in enumerate(paths):
        body = (name + path).encode() * 7
        bucket.seed(source_key(name, path), body, f"{name}-v{index}")
        rows.append((path, f"b2://salem-data/{source_key(name, path)}", len(body), f"{name}-v{index}"))
    ws.save_report(DiscoveryReport(
        containers=[Container(cid, "generic", None, name, "candidate", members=list(paths))],
        packages=[Package(pid, cid, "files", name, "candidate",
                          members=[PackageMember(uri, "primary", path) for path, uri, _, _ in rows])],
        inventory=[InventoryRow(uri, path, size, version_id=version) for path, uri, size, version in rows]))
    return pid


def adopt(store: PlacementStore, head: dict, key: str, pid: str) -> dict:
    return store.membership.edit(head["container_id"], {
        "request_key": key, "expected_membership_revision": head["membership_revision"],
        "packages": [{"proposal_id": pid, "proposal_revision": fingerprint(store.ws.get_package(pid)["payload"])}]},
        actor="owner", approved_by="matt", accept=True)


def run(coro):
    return asyncio.run(coro)


def stage(service: Service, saved: dict, name: str, index: int | None = None) -> dict:
    body = PlacementActivityRequest(plan_digest=saved["plan_digest"], member_index=index)
    return run(service.activity(saved["plan_id"], name, body))


def move(service: Service, saved: dict, *, through: str = "delete_source") -> list[dict]:
    """Run the workflow's stages in its order and return every answer."""
    answers = [stage(service, saved, "prepare")]
    count = len(saved["members"])
    for index in range(count):
        answers += [stage(service, saved, "copy", index), stage(service, saved, "verify", index)]
    answers.append(stage(service, saved, "publish"))
    if through == "publish":
        return answers
    answers.append(stage(service, saved, "relocate"))
    if through == "relocate":
        return answers
    return answers + [stage(service, saved, "delete_source", index) for index in range(count)]


def started(world, name="one", paths=("a.txt", "b.txt")) -> tuple[PlacementStore, dict, dict]:
    """A created container that adopted one package, with a saved and started plan."""
    ws, bucket, service = world
    store = PlacementStore(ws)
    pid = proposal(ws, bucket, name, paths)
    head = adopt(store, store.membership.create({"request_key": name, "label": name}, actor="owner",
                                                approved_by="matt"), "adopt-" + name, pid)
    # The container's stored home folder (Name__ctr_xxxxxxxx), as the Platform's plan route forces.
    folder = run(service.home_folder(head["container_id"]))
    saved = store.plan(head["container_id"], {"request_key": "plan", "membership_revision": head["membership_revision"],
                       "container_directory": folder}, dict(VOLUME), actor="owner")
    store.reserve(saved["plan_id"], saved["plan_digest"], actor="owner")
    return store, head, saved


def test_move_copies_verifies_publishes_relocates_and_hides_only_the_plan_keys(world):
    ws, bucket, service = world
    # Neighbours that share a prefix with the sources must survive: nothing is deleted by prefix.
    bucket.seed("archive/move-tests/one/a.txt.bak", b"neighbour", "keep-1")
    bucket.seed("archive/move-tests/one-other/a.txt", b"neighbour", "keep-2")
    store, head, saved = started(world)
    answers = move(service, saved)
    assert [a.get("state") for a in answers[-3:]] == ["relocated", "source_deleted", "source_deleted"]
    # Only the two planned source keys were hidden, by key; no version was ever deleted.
    assert sorted(bucket.deletes) == sorted(m["key"] for m in saved["members"])
    assert bucket.version_deletes == []
    for member in saved["members"]:
        assert bucket.current(member["key"]) is None  # hidden
        assert bucket.version(member["key"], member["b2_version"]) is not None  # still retained by B2
        assert bucket.current(member["destination"])["body"] == bucket.version(member["key"], member["b2_version"])["body"]
    assert bucket.current("archive/move-tests/one/a.txt.bak") and bucket.current("archive/move-tests/one-other/a.txt")
    # The package record points home, on the row and the document.
    members = ws.package_document("package_one", member_limit=10)["members"]
    assert sorted(m["uri"] for m in members) == sorted("b2://salem-data/" + m["destination"] for m in saved["members"])
    # Status: the plan and every file say the source is gone; the audit rows name key and source version.
    status = store.get(saved["plan_id"])["status"]
    assert status["relocated"] and status["sources_removed"] == 2 and status["source_retained"] is False
    removals = store.source_removals(saved["plan_id"])
    assert [(r["key"], r["source_version"]) for r in removals] == [(m["key"], m["b2_version"]) for m in saved["members"]]
    assert all(r["delete_marker_version"] for r in removals)
    placed = run(service.placement_status(container_id=head["container_id"]))
    assert placed["package_status"] is None and placed["packages"][0]["status"] == "placed"
    assert all(f["placed"] and f["source_retained"] is False for f in placed["files"])
    # Every stage is idempotent: a retry changes nothing and hides nothing more.
    assert stage(service, saved, "relocate")["relocation_receipt_id"] == answers[-3]["relocation_receipt_id"]
    assert stage(service, saved, "delete_source", 0)["removal_receipt_id"] == removals[0]["unit_id"]
    assert sorted(bucket.deletes) == sorted(m["key"] for m in saved["members"])


def test_a_destination_that_changed_before_delete_keeps_the_source_and_fails_naming_the_file(world):
    ws, bucket, service = world
    store, _, saved = started(world)
    move(service, saved, through="relocate")
    member = saved["members"][0]
    bucket.put(member["destination"], b"someone else wrote here", {})  # a newer destination version
    with pytest.raises(HTTPException) as refused:
        stage(service, saved, "delete_source", 0)
    assert refused.value.status_code == 409 and member["path"] in refused.value.detail
    assert "source kept" in refused.value.detail
    assert bucket.deletes == [] and bucket.current(member["key"])["version"] == member["b2_version"]
    assert store.source_removal(saved["plan_id"], 0) is None
    assert store.get(saved["plan_id"])["status"]["source_retained"] is True


def test_delete_refuses_before_relocate_and_a_newer_source_version(world):
    ws, bucket, service = world
    store, _, saved = started(world)
    move(service, saved, through="publish")
    with pytest.raises(HTTPException, match="not relocated"):
        stage(service, saved, "delete_source", 0)
    stage(service, saved, "relocate")
    member = saved["members"][1]
    bucket.put(member["key"], b"edited after the copy", {})
    with pytest.raises(HTTPException, match="newer version"):
        stage(service, saved, "delete_source", 1)
    assert bucket.deletes == []


def test_relocate_refusal_names_the_file_as_a_409_and_nothing_is_deleted(world):
    """A packaged file no member names: relocate answers 409 with the file (the workflow fails, no retry loop)."""
    ws, bucket, service = world
    store, _, saved = started(world)
    move(service, saved, through="publish")
    payload = ws.get_package("package_one")["payload"]
    payload["members"][0]["uri"] = "b2://salem-data/elsewhere/a.txt"
    ws._query("UPDATE $r SET payload = $p;", {"r": ws._rid("cs_package", "package_one"), "p": payload})
    with pytest.raises(HTTPException) as refused:
        stage(service, saved, "relocate")
    assert refused.value.status_code == 409 and "a.txt" in refused.value.detail
    with pytest.raises(HTTPException, match="not relocated"):
        stage(service, saved, "delete_source", 0)
    assert bucket.deletes == [] and store.relocation(saved["plan_id"]) is None


def test_relocate_and_delete_wait_for_publication(world):
    ws, bucket, service = world
    _, _, saved = started(world)
    stage(service, saved, "prepare")
    for name, index in (("relocate", None), ("delete_source", 0)):
        with pytest.raises(HTTPException, match="after the verified publication"):
            stage(service, saved, name, index)


def test_replan_after_a_completed_move_keeps_moved_files_home_and_moves_the_new_one(world):
    """Adding a package to a moved container: no 'Source index is stale'; the moved file stays, the new one moves."""
    ws, bucket, service = world
    store, head, first = started(world, paths=("a.txt",))
    move(service, first)
    head = adopt(store, head, "add", proposal(ws, bucket, "added", ("n.txt",)))
    second = run(service.plan(head["container_id"], {"request_key": "second", "membership_revision":
                              head["membership_revision"], "container_directory": first["container_directory"]},
                              "owner"))
    moved = next(m for m in second["members"] if m["path"] == "a.txt")
    assert moved["key"] == moved["destination"] == first["members"][0]["destination"]
    store.reserve(second["plan_id"], second["plan_digest"], actor="owner")
    answers = move(service, second)
    by_index = {a["member_index"]: a["state"] for a in answers if a.get("member_index") is not None
                and a.get("state") in ("source_deleted", "already_home")}
    index = {m["path"]: i for i, m in enumerate(second["members"])}
    assert by_index == {index["a.txt"]: "already_home", index["n.txt"]: "source_deleted"}
    assert sorted(bucket.deletes) == sorted([first["members"][0]["key"], source_key("added", "n.txt")])
    assert bucket.current(moved["destination"])["version"] == moved["b2_version"]  # the home copy is untouched
    members = ws.package_document("package_one", member_limit=10)["members"]
    assert members[0]["uri"] == "b2://salem-data/" + moved["destination"]
