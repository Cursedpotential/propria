"""Matt's upload routes on the mounted Container Studio app (server/studio/uploads.py) and the upload steps' inputs.

Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload). The kit is real (embedded SurrealKV store in ``tmp_path``,
the real format registry); B2 and Temporal are stand-ins at their seams (``objects`` = the B2 multipart helpers,
``workflows`` = the workflow service), so no request leaves the process. The B2 helpers themselves are tested in the
Workbench API suite (``tests/test_upload_store_client.py``), the workflow in ``modules/engine/studioproposal``, and the
placement in Container Studio's ``tests/test_uploads.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

pytest.importorskip("propria_containerkit")
pytest.importorskip("surrealdb_embedded")

REGISTRY = Path(__file__).resolve().parents[1] / "registry" / "formats.yaml"
MATT, AGENT = {"X-Test-Subject": "matt-uid"}, {"X-Test-Subject": "keycloak-sa:agent"}


class FakeObjects:
    """Records the B2 calls the routes make and answers like B2 would."""

    PRESIGN_SECONDS = 14400
    MAX_URLS_PER_PAGE = 100

    def __init__(self):
        self.calls: list[tuple] = []

    def part_plan(self, size):
        from math import ceil

        return 64 << 20, max(1, ceil(size / (64 << 20)))

    def create_upload(self, key, content_type):
        self.calls.append(("create", key))
        return "UP-" + key.rsplit("/", 1)[-1]

    def presign_parts(self, key, upload_id, *, first, count, part_count):
        last = min(first + min(count, 100) - 1, part_count)
        return [{"part_number": n, "url": f"https://b2.stub/{key}?partNumber={n}"} for n in range(first, last + 1)]

    def list_parts(self, key, upload_id):
        return [{"part_number": 1, "etag": '"a"', "size": 64 << 20}]

    def complete_upload(self, key, upload_id, parts):
        self.calls.append(("complete", key, len(parts)))
        return {"version_id": "v-" + key.rsplit("/", 1)[-1], "etag": '"m"', "size": self.sizes[key]}

    def abort_upload(self, key, upload_id):
        self.calls.append(("abort", key))

    def put_empty(self, key, content_type):
        self.calls.append(("empty", key))
        return "v-empty"


class FakeWorkflows:
    def __init__(self):
        self.started: list[str] = []

    def start(self, batch_id):
        self.started.append(batch_id)
        return {"workflow": "ContainerStudioUploadPlaceWorkflow", "workflow_id": "container-studio-upload-" + batch_id,
                "run_id": "r1"}

    def status(self, batch_id):
        return {"workflow_id": "container-studio-upload-" + batch_id, "state": "running",
                "progress": {"stage": "hashing", "files_hashed": 0}}


@pytest.fixture
def api(tmp_path, monkeypatch):
    if not REGISTRY.is_file():
        pytest.skip("format registry not in this checkout")
    from propria_containerkit.api import create_app
    from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

    from server.studio.uploads import register_uploads

    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    data = tmp_path / "db"
    config = WorkspaceConfig(url="surrealkv://" + (data / "surrealkv").as_posix(), data_dir=data,
                             namespace="studio_test", database="workspace")
    ws = SurrealWorkspace(config).connect()
    ws.enable_documents()
    (tmp_path / "src").mkdir()
    app = create_app(config=config, workspace=ws, scan_roots={"src": tmp_path / "src"}, format_registry=REGISTRY)
    objects, workflows = FakeObjects(), FakeWorkflows()
    register_uploads(app, ws, {}, format_registry=str(REGISTRY), objects=objects, workflows=workflows)

    @app.middleware("http")
    async def subject(request: Request, call_next):
        if request.headers.get("X-Test-Subject"):
            request.state.subject_uid = request.headers["X-Test-Subject"]
        return await call_next(request)

    with TestClient(app) as client:
        kind = client.get("/api/package-types").json()["types"][0]["id"]
        yield client, objects, workflows, kind


def new_batch(client, kind, key="b1"):
    response = client.post("/api/uploads/batches", headers=MATT, json={
        "request_key": key, "container_label": "UPLOAD-C-" + key, "package_type": kind,
        "package_label": "UPLOAD-P-" + key})
    assert response.status_code == 201, response.text
    return response.json()


def test_a_folder_is_uploaded_in_parts_and_the_complete_batch_starts_the_workflow(api):
    client, objects, workflows, kind = api
    batch = new_batch(client, kind)
    bid = batch["batch_id"]
    assert batch["state"] == "open" and batch["landing_prefix"].endswith(f"/{bid}/")
    big = client.post(f"/api/uploads/batches/{bid}/files", headers=MATT,
                      json={"relative_path": "Export/video.mp4", "size": 50 * 10**9, "content_type": "video/mp4"})
    assert big.status_code == 201, big.text
    file = big.json()
    assert file["key"] == batch["landing_prefix"] + "Export/video.mp4" and file["part_count"] == 746
    assert len(file["parts"]) == 100 and file["next_part"] == 101 and file["state"] == "uploading"
    page = client.get(f"/api/uploads/batches/{bid}/files/{file['file_id']}/part-urls",
                      params={"first": 701, "count": 100}, headers=MATT).json()
    assert [p["part_number"] for p in page["parts"]][-1] == 746 and page["next_part"] is None
    again = client.post(f"/api/uploads/batches/{bid}/files", headers=MATT,
                        json={"relative_path": "Export/video.mp4", "size": 50 * 10**9})
    assert again.json()["upload_id"] == file["upload_id"]  # a resume never starts a second upload
    assert [c for c in objects.calls if c[0] == "create"] == [("create", file["key"])]
    empty = client.post(f"/api/uploads/batches/{bid}/files", headers=MATT,
                        json={"relative_path": "Export/empty.txt", "size": 0}).json()
    assert empty["state"] == "complete" and empty["version_id"] == "v-empty"
    blocked = client.post(f"/api/uploads/batches/{bid}/complete", headers=MATT)
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "files_incomplete"
    objects.sizes = {file["key"]: 50 * 10**9}
    short = client.post(f"/api/uploads/batches/{bid}/files/{file['file_id']}/complete", headers=MATT,
                        json={"parts": [{"part_number": 1, "etag": '"a"'}]})
    assert short.status_code == 409 and short.json() == {
        "error": {"code": "parts_incomplete", "message": "1 of 746 parts were sent"}, "retryable": False}
    done = client.post(f"/api/uploads/batches/{bid}/files/{file['file_id']}/complete", headers=MATT,
                       json={"parts": [{"part_number": n, "etag": f'"{n}"'} for n in range(1, 747)]})
    assert done.status_code == 200 and done.json()["state"] == "complete" and done.json()["version_id"]
    started = client.post(f"/api/uploads/batches/{bid}/complete", headers=MATT)
    assert started.status_code == 202, started.text
    assert started.json()["state"] == "sealed" and workflows.started == [bid]
    assert started.json()["workflow"]["workflow_id"] == "container-studio-upload-" + bid
    read = client.get(f"/api/uploads/batches/{bid}", headers=AGENT).json()
    assert read["files"]["complete"]["files"] == 2 and read["workflow"]["state"] == "running"
    closed = client.post(f"/api/uploads/batches/{bid}/files", headers=MATT, json={"relative_path": "x", "size": 1})
    assert closed.status_code == 409 and closed.json()["error"]["code"] == "batch_closed"


def test_only_matt_writes_and_errors_have_one_shape(api):
    client, _, _, kind = api
    body = {"request_key": "k", "container_label": "C9", "package_type": kind, "package_label": "P9"}
    agent = client.post("/api/uploads/batches", headers=AGENT, json=body)
    assert agent.status_code == 403 and agent.json()["error"]["code"] == "owner_only"
    nobody = client.post("/api/uploads/batches", json=body)
    assert nobody.status_code == 401 and nobody.json()["retryable"] is False
    bid = new_batch(client, kind, "k2")["batch_id"]
    for path in ("../escape", "a\\b", "/abs", "a//b"):
        bad = client.post(f"/api/uploads/batches/{bid}/files", headers=MATT, json={"relative_path": path, "size": 1})
        assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_path", path
    unknown = client.post("/api/uploads/batches", headers=MATT, json=body | {"request_key": "k3",
                                                                            "package_type": "no-such-type"})
    assert unknown.status_code == 422 and unknown.json()["error"]["code"] == "unknown_package_type"


def test_a_malformed_body_answers_in_the_upload_error_shape_and_other_routes_keep_theirs(api):
    client, _, _, kind = api
    bid = new_batch(client, kind, "k5")["batch_id"]
    bad = client.post(f"/api/uploads/batches/{bid}/files", headers=MATT, json={"relative_path": "a", "size": -1})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_request" and bad.json()["retryable"] is False
    missing = client.post("/api/uploads/batches", headers=MATT, json={"request_key": "k6", "container_label": "C6"})
    assert missing.status_code == 422 and "package_type" in missing.json()["error"]["message"]
    other = client.post("/api/containers", headers=MATT, json={})
    assert other.status_code == 422 and "detail" in other.json()


def test_a_lost_complete_answer_is_recovered_from_the_object_b2_holds(api):
    client, objects, _, kind = api
    bid = new_batch(client, kind, "k7")["batch_id"]
    file = client.post(f"/api/uploads/batches/{bid}/files", headers=MATT, json={"relative_path": "b.zip", "size": 9}).json()

    class Gone(Exception):
        code = "b2_NoSuchUpload"

    def gone(*_args):
        raise Gone("B2 refused completing the upload: NoSuchUpload")

    objects.complete_upload = gone
    objects.head_upload = lambda key: {"version_id": "v-after", "size": 9}
    done = client.post(f"/api/uploads/batches/{bid}/files/{file['file_id']}/complete", headers=MATT,
                       json={"parts": [{"part_number": 1, "etag": '"a"'}]})
    assert done.status_code == 200 and done.json()["version_id"] == "v-after"


def test_an_aborted_file_can_be_uploaded_again(api):
    client, objects, _, kind = api
    bid = new_batch(client, kind, "k4")["batch_id"]
    file = client.post(f"/api/uploads/batches/{bid}/files", headers=MATT, json={"relative_path": "a.zip", "size": 9}).json()
    aborted = client.post(f"/api/uploads/batches/{bid}/files/{file['file_id']}/abort", headers=MATT)
    assert aborted.json()["state"] == "aborted" and ("abort", file["key"]) in objects.calls
    again = client.post(f"/api/uploads/batches/{bid}/files", headers=MATT, json={"relative_path": "a.zip", "size": 9})
    assert again.json()["state"] == "uploading" and len([c for c in objects.calls if c[0] == "create"]) == 2


def test_upload_steps_accept_only_their_own_references():
    pytest.importorskip("temporalio")
    from server.studio import upload_steps

    batch = "upl_" + "0" * 32
    for step, request in (
        (upload_steps.container_studio_upload_place_step, {"batch_id": batch, "extra": 1}),
        (upload_steps.container_studio_upload_place_step, {"batch_id": "upl_x"}),
        (upload_steps.container_studio_upload_files_step, {"batch_id": batch, "after": "../x", "limit": 10}),
        (upload_steps.container_studio_upload_hashes_step, {"batch_id": batch, "hashes": []}),
        (upload_steps.container_studio_upload_failed_step, {"batch_id": batch, "error": {"code": 1}}),
        (upload_steps.unity_files_refresh_upload_step, {"batch_id": batch, "prefix": "uploads/"}),
        (upload_steps.unity_files_refresh_upload_step, {"batch_id": "upl_x"}),
    ):
        with pytest.raises(Exception) as refused:
            step(request)
        assert getattr(refused.value, "type", None) == "ProposalInvalid"


def test_the_index_listing_yields_only_current_versions_under_the_prefix():
    from datetime import datetime

    from server.studio.upload_steps import s3_listing

    prefix = "uploads/2026-11-23/upl_" + "0" * 32 + "/"

    class Client:
        def __init__(self):
            self.requests = []

        def list_object_versions(self, **request):
            self.requests.append(request)
            if "KeyMarker" not in request:
                return {"IsTruncated": True, "NextKeyMarker": prefix + "b", "NextVersionIdMarker": "v0",
                        "Versions": [{"Key": prefix + "a", "VersionId": "v2", "IsLatest": True, "Size": 3,
                                      "LastModified": datetime(2026, 11, 23, 12)},
                                     {"Key": prefix + "a", "VersionId": "v1", "IsLatest": False, "Size": 2}]}
            return {"IsTruncated": False, "Versions": [{"Key": prefix + "b", "VersionId": "v9", "IsLatest": True,
                                                        "Size": 0, "LastModified": "2026-11-23"}]}

    client = Client()
    rows = list(s3_listing(client, "salem-data", prefix))
    assert [(r["key"], r["object_version_id"], r["size"]) for r in rows] == [
        (prefix + "a", "v2", 3), (prefix + "b", "v9", 0)]
    assert all(r["Prefix"] == prefix and r["Bucket"] == "salem-data" for r in client.requests)
    assert client.requests[1]["KeyMarker"] == prefix + "b" and client.requests[1]["VersionIdMarker"] == "v0"
