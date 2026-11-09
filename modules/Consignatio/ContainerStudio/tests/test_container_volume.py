"""Creating a container also registers its Unity volume and writes its ``.propria/`` (chunk B3).

Runs the real create route on the real embedded engine. The Unity client and B2 writer are in-memory objects with
the same interface as the live ones, because this suite cannot reach the tailnet; the live proof against Unity and
B2 is recorded in docs/receipts/2026-11-09-b3-container-create-volume.md.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.unity import UnityError, UnityVolumes
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig


class FakeUnity:
    """Same interface as UnityVolumes; keeps volumes in a dict. ``fail`` makes register raise."""

    def __init__(self, fail=False):
        self.volumes, self.fail = {}, fail
        self.real = UnityVolumes("http://unity.invalid")

    def register(self, cid):
        if self.fail:
            raise UnityError("Unity Catalog at http://unity.invalid is unreachable")
        self.volumes[cid] = {"full_name": self.real.full_name(cid), "volume_id": "vol-" + cid,
                             "volume_type": "EXTERNAL", "storage_location": self.real.location(cid)}
        return self.volumes[cid] | {"state": "created"}

    def get(self, cid):
        return self.volumes.get(cid)

    def remove(self, cid):
        return self.volumes.pop(cid, None) is not None


class FakeB2:
    """Same interface as the host's B2 writer. ``fail`` makes every put raise."""

    def __init__(self, fail=False):
        self.objects, self.fail = {}, fail

    def put(self, bucket, key, body, content_type):
        if self.fail:
            raise RuntimeError("B2 PUT returned HTTP 503")
        self.objects[key] = body
        return "v1"

    def delete(self, bucket, key):
        self.objects.pop(key, None)

    def list(self, bucket, prefix):
        return [{"key": k, "size": len(v)} for k, v in sorted(self.objects.items()) if k.startswith(prefix)]


@pytest.fixture
def workspace(tmp_path):
    """Real embedded workspace, skipped when the pinned native engine is not installed."""
    from test_native_surrealkv import require_native
    require_native()
    with SurrealWorkspace(WorkspaceConfig(data_dir=tmp_path / "state")) as ws:
        yield ws


def client(workspace, unity, b2):
    """Test client over the real app with the given volume registry and writer."""
    app = create_app(config=workspace.config, workspace=workspace, scan_roots={}, home_writer=b2, volumes=unity)
    return TestClient(app)


def test_create_registers_volume_and_writes_propria(workspace):
    unity, b2 = FakeUnity(), FakeB2()
    with client(workspace, unity, b2) as c:
        response = c.post("/api/containers", json={"request_key": "k1", "label": "B3 test"})
        assert response.status_code == 201, response.text
        body = response.json()
        cid = body["container_id"]
        assert unity.volumes[cid]["storage_location"].endswith(f"/containers/{cid}/")
        assert body["home"]["state"] == "written"
        prefix = f"consignatio/casevault/containers/{cid}/.propria/"
        assert {prefix + "container.yaml", prefix + "manifest.json"} <= set(b2.objects)
        assert b"registered" in b2.objects[prefix + "container.yaml"]
        shown = c.get(f"/api/containers/{cid}/volume").json()
        assert shown["container"]["unit_id"] == cid
        assert shown["unity"]["volume_id"] == "vol-" + cid
        assert shown["propria"]["state"] == "listed" and len(shown["propria"]["objects"]) >= 2


def test_unity_failure_names_step_and_leaves_nothing(workspace):
    b2 = FakeB2()
    with client(workspace, FakeUnity(fail=True), b2) as c:
        response = c.post("/api/containers", json={"request_key": "k2", "label": "Fails at Unity"})
        assert response.status_code == 502
        error = response.json()["error"]
        assert error["step"] == "unity" and "container_row" in error["rolled_back"]
        assert workspace.get_container(error["container_id"]) is None
        assert b2.objects == {}


def test_b2_failure_names_step_removes_volume_and_row(workspace):
    unity = FakeUnity()
    with client(workspace, unity, FakeB2(fail=True)) as c:
        response = c.post("/api/containers", json={"request_key": "k3", "label": "Fails at B2"})
        assert response.status_code == 502
        error = response.json()["error"]
        assert error["step"] == "b2_home"
        assert "unity_volume" in error["rolled_back"] and "container_row" in error["rolled_back"]
        assert unity.volumes == {} and workspace.get_container(error["container_id"]) is None


def test_unity_client_requires_url_and_builds_exact_location():
    with pytest.raises(UnityError, match="UNITY_CATALOG_URL"):
        UnityVolumes.from_environment({})
    unity = UnityVolumes.from_environment({"UNITY_CATALOG_URL": "http://x/api/2.1/unity-catalog/"})
    assert unity.full_name("ctr_a") == "casevault.containers.ctr_a"
    assert unity.location("ctr_a") == "s3://salem-data/consignatio/casevault/containers/ctr_a/"
