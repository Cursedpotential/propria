"""Only a container a person created is a container: detector output is a candidate and never listed (chunk C1).

_Byline: Claude Code · Sonnet · 2026-11-09_

Runs the real routes on the real embedded engine (skipped when the pinned native engine is not installed).
The live proof against the Platform API is recorded in docs/receipts/2026-11-09-c1-created-containers-only.md.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.membership import MembershipStore
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

from test_membership_engine import seed


@pytest.fixture
def workspace(tmp_path):
    """Real embedded workspace holding detector output (two candidate packages in one candidate container)."""
    from test_native_surrealkv import require_native
    require_native()
    with SurrealWorkspace(WorkspaceConfig(data_dir=tmp_path / "state")) as ws:
        seed(MembershipStore(ws))
        yield ws


def test_detector_rows_are_candidates_not_containers(workspace):
    """With only detector output saved, the container list is empty and each container route answers 404."""
    candidate = workspace.list_containers()[0]["unit_id"]
    assert candidate == "discovered" and "record_kind" not in workspace.get_container(candidate)
    with TestClient(create_app(config=workspace.config, workspace=workspace, scan_roots={})) as client:
        assert client.get("/api/containers").json() == []
        assert client.get(f"/api/containers/{candidate}").status_code == 404
        assert client.get(f"/api/containers/{candidate}/view").status_code == 404
        assert client.get(f"/api/containers/{candidate}/volume").status_code == 404
        assert client.get("/api/listing/containers").json()["containers"] == []
        # Candidates stay readable as packages; the container routes just do not call them containers.
        assert {p["unit_id"] for p in client.get("/api/packages").json()} == {"p1", "p2"}


def test_a_created_container_is_listed_alone_and_opens(workspace):
    """Creating one container lists exactly that one; its detail, view and volume answer; candidates stay out."""
    with TestClient(create_app(config=workspace.config, workspace=workspace, scan_roots={})) as client:
        created = client.post("/api/containers", json={"request_key": "c1", "label": "C1 test container"})
        assert created.status_code == 201, created.text
        cid = created.json()["container_id"]
        listed = client.get("/api/containers").json()
        assert [row["unit_id"] for row in listed] == [cid]
        assert listed[0]["record_kind"] == "working" and listed[0]["label"] == "C1 test container"
        assert client.get(f"/api/containers/{cid}").json()["unit_id"] == cid
        view = client.get(f"/api/containers/{cid}/view").json()
        assert view["container"]["unit_id"] == cid and view["packages"] == []
        assert client.get(f"/api/containers/{cid}/volume").json()["container"]["unit_id"] == cid
        # The engine-facing listing agrees: one container, empty at its first revision.
        engine = client.get("/api/listing/containers").json()["containers"]
        assert [row["container_id"] for row in engine] == [cid]
        assert engine[0]["label"] == "C1 test container" and engine[0]["counts"]["packages"] == 0
        # The detector's candidate is still not a container.
        assert client.get("/api/containers/discovered").status_code == 404
