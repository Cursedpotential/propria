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


def proposal(ws, bucket: VersionedBucket, name: str, paths: tuple[str, ...], kind: str = "files",
             identity: dict | None = None) -> str:
    """A detector proposal of whole B2 files, seeded in the fake bucket at their pinned versions."""
    cid, pid = "scan_" + name, "package_" + name
    rows = []
    for index, path in enumerate(paths):
        body = (name + path).encode() * 7
        bucket.seed(source_key(name, path), body, f"{name}-v{index}")
        rows.append((path, f"b2://salem-data/{source_key(name, path)}", len(body), f"{name}-v{index}"))
    ws.save_report(DiscoveryReport(
        containers=[Container(cid, "generic", None, name, "candidate", members=list(paths))],
        packages=[Package(pid, cid, kind, name, "candidate", identity=identity or {},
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
    # Each package sits in its own folder, named after the package (Matt 2026-11-23): "one/" and "added/".
    moved = next(m for m in second["members"] if m["path"] == "one/a.txt")
    assert moved["key"] == moved["destination"] == first["members"][0]["destination"]
    store.reserve(second["plan_id"], second["plan_digest"], actor="owner")
    answers = move(service, second)
    by_index = {a["member_index"]: a["state"] for a in answers if a.get("member_index") is not None
                and a.get("state") in ("source_deleted", "already_home")}
    index = {m["path"]: i for i, m in enumerate(second["members"])}
    assert by_index == {index["one/a.txt"]: "already_home", index["added/n.txt"]: "source_deleted"}
    assert sorted(bucket.deletes) == sorted([first["members"][0]["key"], source_key("added", "n.txt")])
    assert bucket.current(moved["destination"])["version"] == moved["b2_version"]  # the home copy is untouched
    members = ws.package_document("package_one", member_limit=10)["members"]
    assert members[0]["uri"] == "b2://salem-data/" + moved["destination"]


# -- approval is the move (Matt 2026-11-23 17:03-17:06) ---------------------------------------------------------------
# Matt's direct "add to container" route runs through the kit's membership router on the same embedded workspace; the
# Platform hook plans the move and reserves it (start=False: in production the Go approval workflow, or the Platform's
# own Temporal start, starts ContainerPlacementWorkflow); the test then runs that workflow's stages in order.
# Byline: Claude Code · Opus 5.5 · 2026-11-23.


class BucketHomeWriter:
    """The ``.propria/`` writer over the fake bucket (``home.HomeWriter``)."""

    def __init__(self, bucket: VersionedBucket):
        self.bucket = bucket

    def put(self, bucket: str, key: str, body: bytes, content_type: str) -> str:
        assert bucket == BUCKET
        return self.bucket.put(key, body, {"content-type": content_type})

    def delete(self, bucket: str, key: str) -> None:
        self.bucket.objects.setdefault(key, []).append({"version": "gone", "body": b"", "meta": {}, "marker": True})


def studio_client(world, move=None):
    """Matt's desktop session on the kit's membership routes, with the Platform's move hook (reserve only)."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from propria_containerkit.membership_api import membership_router

    ws, bucket, service = world
    router = membership_router(lambda: ws, ws.config, {}, BucketHomeWriter(bucket))
    router.hooks["move"] = move or service.move_hook(start=False)
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def add_to_container(world, client, name: str, paths: tuple[str, ...], label: str | None = None) -> tuple:
    """Matt adds a candidate package to a new container (his direct route) and the approval reserves its move."""
    ws, bucket, service = world
    store = PlacementStore(ws)
    pid = proposal(ws, bucket, name, paths)
    head = store.membership.create({"request_key": "c-" + name, "label": "C" + name}, actor="owner",
                                   approved_by="matt")
    pin = {"proposal_id": pid, "proposal_revision": fingerprint(ws.get_package(pid)["payload"])}
    request = {"request_key": "add-" + name, "expected_membership_revision": head["membership_revision"],
               "packages": [pin | ({"label": label} if label else {})]}
    answer = client.post(f"/api/containers/{head['container_id']}/accept-packages", json=request)
    answer.request_body = request
    return store, pid, answer


def test_approving_a_package_moves_it_into_its_own_folder_with_propria_beside_it(world):
    ws, bucket, service = world
    from server.studio.processing_input import ProcessingInput
    from types import SimpleNamespace

    client = studio_client(world)
    paths = ("export/conversations.json", "export/media/p 1.jpg")
    store, pid, answer = add_to_container(world, client, "chat", paths, label="CHATGPT-MS-matt_salemnet-122025")
    assert answer.status_code == 200, answer.text
    body = answer.json()
    placement = body["placement"]
    assert body["membership_revision"] == 2
    assert placement["state"] == "reserved" and body["placements"] == {body["container_id"]: placement}
    saved = store.get(placement["plan_id"], placement["plan_digest"])
    assert saved["status"]["state"] == "reserved" and saved["package_ids"] == [pid]
    home = saved["home"]
    folder = home + "CHATGPT-MS-matt_salemnet-122025/"
    # The approval wrote the package's own .propria/ (metadata and manifest) in its folder before the files arrive.
    assert bucket.current(folder + ".propria/package.yaml") and bucket.current(folder + ".propria/manifest.json")
    assert not any(k.startswith(home + ".propria/packages/") for k in bucket.objects)
    # Processing refuses until the package is home.
    gate = ProcessingInput(SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(placement_service=service))))
    with pytest.raises(HTTPException) as refused:
        run(gate.require_home(pid))
    assert refused.value.status_code == 409
    assert refused.value.detail.startswith("This package has not been moved into its container yet")
    assert "not_placed" in refused.value.detail
    move(service, saved)
    # The directory keeps its original name and its whole inner tree beside .propria/; bytes and names are identical.
    assert sorted(m["destination"] for m in saved["members"]) == [
        folder + "export/conversations.json", folder + "export/media/p 1.jpg"]
    for member in saved["members"]:
        assert member["destination"].rsplit("/", 1)[-1] == member["key"].rsplit("/", 1)[-1]
        source = bucket.version(member["key"], member["b2_version"])["body"]
        assert bucket.current(member["destination"])["body"] == source
        assert bucket.current(member["key"]) is None  # the source is hidden (B2 keeps the version)
    members = ws.package_document(pid, member_limit=10)["members"]
    assert sorted(m["uri"] for m in members) == sorted(
        "b2://salem-data/" + member["destination"].replace(" ", "%20") for member in saved["members"])
    assert ws.get_package(pid)["payload"]["folder"] == "CHATGPT-MS-matt_salemnet-122025"
    status = run(gate.require_home(pid))
    assert status["package_status"] == "placed"
    # Approving again replays the same plan; nothing new is planned or moved.
    again = client.post(f"/api/containers/{body['container_id']}/accept-packages", json=answer.request_body)
    assert again.status_code == 200, again.text
    assert again.json()["placement"]["plan_id"] == placement["plan_id"]
    assert sum(1 for k in bucket.deletes if k == saved["members"][0]["key"]) == 1  # nothing hidden twice


def test_the_package_folder_is_its_label_and_a_clash_gets_the_id_suffix(world):
    ws, bucket, service = world
    client = studio_client(world)
    store, pid, answer = add_to_container(world, client, "notes", ("notes.txt",))
    assert answer.status_code == 200, answer.text
    saved = store.get(answer.json()["placement"]["plan_id"])
    # No name typed: the folder is the package's label ("notes"), never the file's name.
    assert [m["destination"] for m in saved["members"]] == [saved["home"] + "notes/notes.txt"]
    # A second package named like a loose file at the top of the home gets the package-ID suffix.
    cid = answer.json()["container_id"]
    loose = proposal(ws, bucket, "loose", ("report",))
    row = next(iter(store.membership._rows("cs_occurrence", "package_id = $p", {"p": loose})))
    edit = client.post(f"/api/containers/{cid}/membership", json={
        "request_key": "loose", "expected_membership_revision": 2,
        "member_decisions": [{"entry_id": row["unit_id"], "decision": "include"}]})
    assert edit.status_code == 200, edit.text
    assert edit.json()["placement"] == {"state": "nothing_to_move"}  # a loose file is not a package
    clash = proposal(ws, bucket, "report", ("r.txt",))
    pin = {"proposal_id": clash, "proposal_revision": fingerprint(ws.get_package(clash)["payload"])}
    added = client.post(f"/api/containers/{cid}/accept-packages", json={
        "request_key": "clash", "expected_membership_revision": 3, "packages": [pin]})
    assert added.status_code == 200, added.text
    assert ws.get_package(clash)["payload"]["folder"] == "report__" + clash[:12]
    plan = store.get(added.json()["placement"]["plan_id"])
    assert [m["destination"] for m in plan["members"]] == [plan["home"] + f"report__{clash[:12]}/r.txt"]


def test_ai_chat_packages_sit_under_service_then_account_folders(world):
    """One "AI Chats" container: ``<home>/<service>/<account>/<package name>/`` (the service folder alone when the
    account is unknown, said in ``folder_basis``); the original file keeps its name beside ``.propria/``."""
    ws, bucket, service = world
    client = studio_client(world)
    store = PlacementStore(ws)
    head = store.membership.create({"request_key": "ai", "label": "AI_Chats"}, actor="owner", approved_by="matt")
    known = proposal(ws, bucket, "gpt", ("export_2025-12-20.zip",), kind="ai_conversation",
                     identity={"platform": "chatgpt", "account": "mattsalem85@gmail.com"})
    unknown = proposal(ws, bucket, "cl", ("conversations.json",), kind="ai_conversation",
                       identity={"platform": "claude"})
    pins = [{"proposal_id": pid, "proposal_revision": fingerprint(ws.get_package(pid)["payload"]), "label": label}
            for pid, label in ((known, "CHATGPT-MS-mattsalem85-122025"), (unknown, "CLAUDE-MS-112025"))]
    answer = client.post(f"/api/containers/{head['container_id']}/accept-packages", json={
        "request_key": "ai-add", "expected_membership_revision": head["membership_revision"], "packages": pins})
    assert answer.status_code == 200, answer.text
    saved = store.get(answer.json()["placement"]["plan_id"])
    home = saved["home"]
    assert home.startswith("vault/propria-containers/AI_Chats__ctr_")
    assert sorted(m["destination"] for m in saved["members"]) == [
        home + "chatgpt/mattsalem85/CHATGPT-MS-mattsalem85-122025/export_2025-12-20.zip",
        home + "claude/CLAUDE-MS-112025/conversations.json"]
    assert ws.get_package(known)["payload"]["folder_basis"] == {
        "path": "chatgpt/mattsalem85", "service": "chatgpt", "account": "mattsalem85", "account_known": True}
    assert ws.get_package(unknown)["payload"]["folder_basis"]["account_known"] is False
    assert bucket.current(home + "chatgpt/mattsalem85/CHATGPT-MS-mattsalem85-122025/.propria/package.yaml")
    move(service, saved)
    for member in saved["members"]:
        source = bucket.version(member["key"], member["b2_version"])["body"]
        assert bucket.current(member["destination"])["body"] == source


def test_a_move_that_cannot_start_answers_with_the_committed_revision(world):
    from propria_containerkit.membership import MembershipError

    def refuse(*_args, **_kwargs):
        raise MembershipError("move_not_started", "Source index is stale for a selected object", 409)

    client = studio_client(world, move=refuse)
    ws = world[0]
    _, pid, answer = add_to_container(world, client, "stuck", ("s.txt",))
    assert answer.status_code == 409
    error = answer.json()["error"]
    assert error["step"] == "move" and error["membership_revision"] == 2 and error["packages"] == [pid]
    assert "were added" in error["message"] and "Approve again" in error["message"]
    assert ws.package_document(pid, member_limit=1)["adopted"]  # the adoption stays committed


def test_relayout_plan_lists_what_would_move_into_package_folders(world):
    ws, bucket, service = world
    client = studio_client(world)
    store, pid, answer = add_to_container(world, client, "old", ("o.txt",), label="OLD-NAME")
    body = answer.json()
    saved = store.get(body["placement"]["plan_id"])
    # Not moved yet: the adopted source is listed against its package-folder destination.
    plan = store.relayout_plan(body["container_id"])
    assert plan["count"] == 1 and plan["objects"][0] == {
        "package_id": pid, "package_folder": "OLD-NAME", "source": source_key("old", "o.txt"),
        "destination": saved["home"] + "OLD-NAME/o.txt", "size": len(b"oldo.txt" * 7), "placed": False}
    move(service, saved)
    assert store.relayout_plan(body["container_id"])["count"] == 0
    # A rename gives the package a new folder: the placed file is listed from where it is to where it would go.
    store.membership.rename(body["container_id"], {"request_key": "rn", "expected_membership_revision": 2,
                            "packages": [{"package_id": pid, "label": "NEW-NAME"}]}, actor="owner", approved_by="matt")
    plan = store.relayout_plan(body["container_id"])
    assert plan["count"] == 1 and plan["bytes"] == len(b"oldo.txt" * 7) and plan["refused"] == []
    assert plan["objects"][0]["source"] == saved["home"] + "OLD-NAME/o.txt"
    assert plan["objects"][0]["destination"] == saved["home"] + "NEW-NAME/o.txt" and plan["objects"][0]["placed"]


def test_an_approved_rename_moves_the_placed_package_into_its_new_folder(world):
    """Rename approval through the proposal route: the placed file moves from OLD-NAME/ to NEW-NAME/, its old home key
    is hidden, the package points at the new key and processing still finds it home."""
    from types import SimpleNamespace

    from server.studio.processing_input import ProcessingInput

    ws, bucket, service = world
    client = studio_client(world)
    store, pid, answer = add_to_container(world, client, "ren", ("r.txt",), label="OLD-NAME")
    body = answer.json()
    first = store.get(body["placement"]["plan_id"])
    move(service, first)
    old_key = first["members"][0]["destination"]
    cid = body["container_id"]
    made = client.post(f"/api/proposals/containers/{cid}/rename", json={
        "request_key": "rn", "expected_membership_revision": 2, "packages": [{"package_id": pid, "label": "NEW-NAME"}]})
    assert made.status_code == 202, made.text
    approved = client.post(f"/api/proposals/{made.json()['proposal_id']}/approve", json={})
    assert approved.status_code == 200, approved.text
    second = store.get(approved.json()["placement"]["plan_id"])
    assert [m["destination"] for m in second["members"]] == [first["home"] + "NEW-NAME/r.txt"]
    assert second["members"][0]["key"] == old_key  # moved from its placed home, not from the original source
    move(service, second)
    assert bucket.current(old_key) is None and bucket.version(old_key, second["members"][0]["b2_version"])
    assert bucket.current(first["home"] + "NEW-NAME/r.txt")["body"] == b"renr.txt" * 7
    assert ws.package_document(pid, member_limit=5)["members"][0]["uri"] == \
        "b2://salem-data/" + first["home"] + "NEW-NAME/r.txt"
    gate = ProcessingInput(SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(placement_service=service))))
    assert run(gate.require_home(pid))["package_status"] == "placed"


def test_a_failed_move_leaves_the_proposal_open_and_approving_again_moves_it(world):
    """The hook fails once: the proposal is ``failed`` with step ``move``; Matt approves again, the committed adoption
    replays and the move is planned and reserved."""
    from propria_containerkit.membership import MembershipError

    ws, bucket, service = world
    calls = []

    def flaky(*args):
        calls.append(args)
        if len(calls) == 1:
            raise MembershipError("move_not_started", "Unity is unreachable", 503)
        return service.move_hook(start=False)(*args)

    client = studio_client(world, move=flaky)
    store = PlacementStore(ws)
    head = store.membership.create({"request_key": "c-fl", "label": "Cfl"}, actor="owner", approved_by="matt")
    pid = proposal(ws, bucket, "fl", ("f.txt",))
    pin = {"proposal_id": pid, "proposal_revision": fingerprint(ws.get_package(pid)["payload"])}
    made = client.post(f"/api/proposals/containers/{head['container_id']}/accept-packages", json={
        "request_key": "fl", "expected_membership_revision": 1, "packages": [pin]})
    assert made.status_code == 202, made.text
    proposal_id = made.json()["proposal_id"]
    refused = client.post(f"/api/proposals/{proposal_id}/approve", json={})
    assert refused.status_code == 503
    assert refused.json()["error"]["step"] == "move" and refused.json()["proposal"]["state"] == "failed"
    approved = client.post(f"/api/proposals/{proposal_id}/approve", json={})
    assert approved.status_code == 200, approved.text
    placement = approved.json()["placement"]
    assert placement["state"] == "reserved" and calls[0][1] == calls[1][1] == 2  # the same committed revision
    assert calls[0][4] == calls[1][4] == f"{proposal_id}:move:{head['container_id']}"
    assert store.get(placement["plan_id"])["package_ids"] == [pid]


def test_a_package_matt_composes_from_a_directory_keeps_the_directory_name(world):
    """Manual add (a ``create_package`` edit of chosen files): ``<package name>/<original directory>/...``."""
    ws, bucket, service = world
    client = studio_client(world)
    store = PlacementStore(ws)
    head = store.membership.create({"request_key": "c-trip", "label": "Ctrip"}, actor="owner", approved_by="matt")
    found = proposal(ws, bucket, "trip", ("trip/a.jpg", "trip/sub/b.jpg"))
    ids = [row["unit_id"] for row in store.membership._rows("cs_occurrence", "package_id = $p", {"p": found})]
    answer = client.post(f"/api/containers/{head['container_id']}/membership", json={
        "request_key": "compose", "expected_membership_revision": 1,
        "edits": [{"operation": "create_package", "label": "TRIP-2025", "member_entry_ids": ids}]})
    assert answer.status_code == 200, answer.text
    saved = store.get(answer.json()["placement"]["plan_id"])
    assert sorted(m["destination"] for m in saved["members"]) == [
        saved["home"] + "TRIP-2025/trip/a.jpg", saved["home"] + "TRIP-2025/trip/sub/b.jpg"]
    move(service, saved)
    for member in saved["members"]:
        source = bucket.version(member["key"], member["b2_version"])["body"]
        assert bucket.current(member["destination"])["body"] == source
