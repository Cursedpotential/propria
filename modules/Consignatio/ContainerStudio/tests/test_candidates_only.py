"""Detectors suggest; Matt selects. Real-engine tests on a throwaway embedded store (the pinned engine).

> _Byline: Claude Code · Opus 5.5 · 2026-11-11_

Owner rulings, 2026-11-11: 22:52-22:55, detector output is candidates only, and the container/package tables hold only
what Matt created and adopted; 22:59, detection runs only when Matt starts it; 23:31, nothing takes effect until Matt
approves it, and agents only propose. The legacy Accept is retired. These run on SurrealKV through the SDK pin
(surrealdb 3.0.0b10, embedded engine 3.2.4), so the database's own refusals are what is tested.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from propria_containerkit import api as api_module
from propria_containerkit.api import create_app
from propria_containerkit.engine import discover
from propria_containerkit.membership import MembershipError, MembershipStore, fingerprint
from propria_containerkit.sessions import SessionManager
from propria_containerkit.storage import LocalStorage
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

pytest.importorskip("surrealdb")
pytest.importorskip("surrealdb_embedded")


@pytest.fixture(autouse=True)
def _reset_sessions():
    """Drop shared sessions between tests so each store stays isolated."""
    SessionManager.reset()
    yield
    SessionManager.reset()


def cfg(tmp_path: Path) -> WorkspaceConfig:
    data = tmp_path / "db"
    return WorkspaceConfig(
        url="surrealkv://" + (data / "surrealkv").as_posix(),
        data_dir=data,
        namespace="studio_test",
        database="workspace",
    )


def connected(tmp_path: Path) -> SurrealWorkspace:
    """A real embedded workspace with the document tables on (as on the hosted store)."""
    ws = SurrealWorkspace(cfg(tmp_path)).connect()
    ws.enable_documents()
    assert ws.documents_ready, ws.document_error
    return ws


def count(ws, table: str) -> int:
    return ws._query(f"RETURN count(SELECT VALUE id FROM {table});")


def scan(ws, phone_files):
    report = discover(LocalStorage(phone_files), provider="phone")
    ws.save_report(report)
    return report


def test_candidate_preview_exposes_stored_coverage_and_possible_copies(tmp_path, snapchat_files):
    ws = SurrealWorkspace(cfg(tmp_path))
    app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"snap": snapchat_files})
    report = discover(LocalStorage(snapchat_files), provider="snapchat")
    chat = next(p for p in report.packages if p.group_key == "chat_history.html")
    # Synthetic alternate-form link: confirm both directions through the actual SurrealDB query and HTTP schema.
    other = next(p for p in report.packages if p.container_id == chat.container_id and p.group_key == "memories")
    chat.relationships.append({"type": "SAME_EXPORT_FORM", "from": chat.id, "to": other.id,
                               "confidence": "candidate", "basis": "fixture link"})
    with TestClient(app) as client:
        ws.enable_documents()
        ws.save_report(report)
        path = f"/api/candidates/candidate_packages/{chat.id}?member_limit=0"
        response = client.get(path)
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["detector_provider"] == "snapchat"
        assert data["members"] == [] and data["members_truncated"]
        coverage = data["export_coverage"]
        assert coverage["state"] == "unresolved"
        assert any(row["section"] == "chat_history" and row["expected_count"] == 2 and row["unresolved_count"] == 1
                   for row in coverage["checks"])
        assert any(row["code"] == "memories_index_coverage" for row in coverage["findings"])
        assert "subpage_bob" not in str(coverage) and "account_one" not in str(coverage)
        assert data["related_export_forms"] == [{"candidate_package_id": other.id, "name": other.group_key, "form": "extracted"}]
        reverse = client.get(f"/api/candidates/candidate_packages/{other.id}?member_limit=0").json()
        assert reverse["related_export_forms"] == [{"candidate_package_id": chat.id, "name": chat.group_key, "form": "archive"}]

        chat.unresolved.append({"code": "package_content_unverified", "scope": "catalog_only"})
        ws.save_report(report)
        unverified = client.get(path).json()["export_coverage"]
        assert unverified == {"state": "not_verified", "basis": "catalog_only", "checks": [], "findings": [],
                              "findings_truncated": False}


def adopt(ws, target: str, package_id: str, key: str = "adopt"):
    package = ws.get_package(package_id)
    return MembershipStore(ws).edit(
        target,
        {
            "request_key": key,
            "expected_membership_revision": 1,
            "packages": [
                {"proposal_id": package_id, "proposal_revision": fingerprint(package["payload"])}
            ],
        },
        actor="owner",
        approved_by="matt",
        accept=True,
    )


def test_a_scan_writes_candidates_and_never_a_container_or_package(tmp_path, phone_files):
    ws = connected(tmp_path)
    try:
        report = scan(ws, phone_files)
        assert report.containers and report.packages
        assert count(ws, "container") == 0 and count(ws, "package") == 0
        assert count(ws, "cs_container") == len(report.containers)
        page = ws.candidate_container_summaries()
        assert [c["candidate_container_id"] for c in page["candidate_containers"]] == sorted(
            c.id for c in report.containers
        )
        assert page["candidate_containers"][0]["candidate_package_count"] >= 1
        packages = ws.candidate_package_summaries()["candidate_packages"]
        assert {p["candidate_package_id"] for p in packages} == {p.id for p in report.packages}
        assert ws.container_summaries()["containers"] == []
        assert ws.package_summaries()["packages"] == []
        # Connecting again copies nothing (the retired migrate_rows did, on every connect).
        ws.close()
        SessionManager.reset()
        ws = connected(tmp_path)
        assert count(ws, "container") == 0 and count(ws, "package") == 0
    finally:
        ws.close()


def test_create_writes_one_container_and_adopt_copies_the_package_with_its_owner(
    tmp_path, phone_files
):
    ws = connected(tmp_path)
    try:
        report = scan(ws, phone_files)
        created = MembershipStore(ws).create({"request_key": "c1", "label": "Mine"}, actor="owner",
                                             approved_by="matt")
        cid = created["container_id"]
        assert count(ws, "container") == 1 and count(ws, "package") == 0
        row = ws._query("SELECT * FROM ONLY $r;", {"r": ws._doc_rid("container", cid)})
        assert (
            row["record_kind"] == "working"
            and row["approved_by"] == "matt"
            and row["stage"] == "created"
        )
        assert [c["container_id"] for c in ws.container_summaries()["containers"]] == [cid]
        # The list and the detail route must agree about how much is in a container: before the
        # count was added to container_summaries, the list answered 0 while the detail answered 1.
        assert ws.container_summaries()["containers"][0]["package_count"] == 0
        candidate = report.packages[0]
        adopt(ws, cid, candidate.id)
        assert count(ws, "package") == 1
        doc = ws._query("SELECT * FROM ONLY $r;", {"r": ws._doc_rid("package", candidate.id)})
        assert str(doc["owner"]) == str(doc["container"]) == f"container:{cid}"
        assert doc["candidate_container_id"] == candidate.container_id
        assert doc["approved_by"] == "matt" and doc["accepted_revision_id"]
        summary = ws.package_summaries(container_id=cid)["packages"]
        assert [p["package_id"] for p in summary] == [candidate.id] and summary[0][
            "processable"
        ] is True
        assert ws.container_document(cid)["packages"][0]["package_id"] == candidate.id
        # One adopted package: both routes report 1, so the count cannot disagree between them.
        assert ws.container_summaries()["containers"][0]["package_count"] == 1
        # It is still a candidate in the candidate tables, now marked adopted into Matt's container.
        listed = {
            p["candidate_package_id"]: p
            for p in ws.candidate_package_summaries()["candidate_packages"]
        }
        assert listed[candidate.id]["adopted_into"] == cid
        assert cid not in {
            c["candidate_container_id"]
            for c in ws.candidate_container_summaries()["candidate_containers"]
        }
        # Releasing it deletes the adopted package (a package row without Matt's adoption is refused).
        MembershipStore(ws).edit(
            cid,
            {
                "request_key": "release",
                "expected_membership_revision": 2,
                "edits": [{"operation": "remove_package", "package_id": candidate.id}],
            },
            actor="owner",
            approved_by="matt",
        )
        assert count(ws, "package") == 0 and ws.package_summaries()["packages"] == []
    finally:
        ws.close()


def test_the_database_refuses_a_package_without_a_created_container_or_adoption(
    tmp_path, phone_files
):
    ws = connected(tmp_path)
    try:
        scan(ws, phone_files)
        cid = MembershipStore(ws).create({"request_key": "c1", "label": "Mine"}, actor="owner",
                                         approved_by="matt")["container_id"]
        other = MembershipStore(ws).create({"request_key": "c2", "label": "Other"}, actor="owner",
                                           approved_by="matt")["container_id"]
        candidate_cid = ws.candidate_container_summaries()["candidate_containers"][0][
            "candidate_container_id"
        ]
        good = {
            "kind": "k",
            "container": ws._doc_rid("container", cid),
            "owner": ws._doc_rid("container", cid),
            "accepted_revision_id": "rev",
            "approved_by": "matt",
        }
        refused = {
            "no owner": {k: v for k, v in good.items() if k != "owner"},
            "no adoption": {k: v for k, v in good.items() if k != "accepted_revision_id"},
            "not approved by Matt": good | {"approved_by": "agent"},
            "candidate as its container": good
            | {
                "container": ws._doc_rid("container", candidate_cid),
                "owner": ws._doc_rid("container", candidate_cid),
            },
            "owner is not its container": good | {"owner": ws._doc_rid("container", other)},
            "candidate stage": good | {"stage": "candidate"},
        }
        for name, doc in refused.items():
            with pytest.raises(Exception, match="field"):  # the engine refuses the field
                ws._query(
                    "CREATE $r CONTENT $d;",
                    {"r": ws._doc_rid("package", "p_" + name.replace(" ", "_")), "d": doc},
                )
            assert count(ws, "package") == 0, name
        with pytest.raises(Exception, match="field"):
            ws._query(
                "CREATE container:cand CONTENT {label: 'detector', approved_by: 'matt', where_it_is: {}};"
            )
        with pytest.raises(Exception, match="field"):
            ws._query(
                "CREATE container:agent CONTENT {label: 'x', record_kind: 'working', approved_by: 'agent', "
                "where_it_is: {}};"
            )
        assert count(ws, "container") == 2
        ws._query("CREATE $r CONTENT $d;", {"r": ws._doc_rid("package", "p_ok"), "d": good})
        assert count(ws, "package") == 1
        with pytest.raises(MembershipError) as refusal:
            MembershipStore(ws).create(
                {"request_key": "c3", "label": "x"}, actor="agent", approved_by="agent"
            )
        assert refusal.value.error["code"] == "approval_required"
    finally:
        ws.close()


def test_old_candidate_copies_stay_readable_and_are_never_answered(tmp_path):
    """The 58/1,312 copies an older build left: written under the old DDL, then the new DDL is applied over them."""
    ws = connected(tmp_path)
    try:
        for statement in (
            "DEFINE FIELD OVERWRITE record_kind ON container TYPE option<string>;",
            "DEFINE FIELD OVERWRITE stage ON container TYPE string DEFAULT 'candidate';",
            "DEFINE FIELD OVERWRITE approved_by ON container TYPE option<string>;",
            "DEFINE FIELD OVERWRITE container ON package TYPE record<container> REFERENCE "
            "ON DELETE REJECT;",
            "DEFINE FIELD OVERWRITE owner ON package TYPE option<record<container>>;",
            "DEFINE FIELD OVERWRITE accepted_revision_id ON package TYPE option<string>;",
            "DEFINE FIELD OVERWRITE approved_by ON package TYPE option<string>;",
            "DEFINE FIELD OVERWRITE stage ON package TYPE string DEFAULT 'candidate';",
        ):
            ws._query(statement)
        ws._query(
            "CREATE container:ctr_old CONTENT {label: 'old', provider: 'ai_chat', stage: 'candidate', "
            "where_it_is: {}};"
        )
        ws._query(
            "CREATE package:pkg_old CONTENT {kind: 'ai_conversation', container: container:ctr_old, "
            "stage: 'candidate'};"
        )
        ws.define_document_schema()  # the new rules, as every connect applies them
        assert count(ws, "container") == 1 and count(ws, "package") == 1
        assert ws.container_summaries()["containers"] == []
        assert ws.package_summaries()["packages"] == []
        assert ws.container_document("ctr_old") is None and ws.package_document("pkg_old") is None
    finally:
        ws.close()


def test_adopting_over_an_old_candidate_copy_with_the_same_id(tmp_path, phone_files):
    """Live holds old candidate copies at package:<id> pointing at container:<candidate id> (the retired
    migrate_rows). Adopting that candidate overwrites its copy into Matt's package; moving it to another of his
    containers repoints it; releasing it deletes the row (that copy is then gone from the old workspace)."""
    ws = connected(tmp_path)
    try:
        report = scan(ws, phone_files)
        candidate = report.packages[0]
        for statement in ("DEFINE FIELD OVERWRITE record_kind ON container TYPE option<string>;",
                          "DEFINE FIELD OVERWRITE stage ON container TYPE string DEFAULT 'candidate';",
                          "DEFINE FIELD OVERWRITE approved_by ON container TYPE option<string>;",
                          "DEFINE FIELD OVERWRITE container ON package TYPE record<container> REFERENCE ON DELETE REJECT;",
                          "DEFINE FIELD OVERWRITE owner ON package TYPE option<record<container>>;",
                          "DEFINE FIELD OVERWRITE accepted_revision_id ON package TYPE option<string>;",
                          "DEFINE FIELD OVERWRITE approved_by ON package TYPE option<string>;",
                          "DEFINE FIELD OVERWRITE stage ON package TYPE string DEFAULT 'candidate';"):
            ws._query(statement)
        ws._query("CREATE $c CONTENT {label: 'old', provider: 'phone', stage: 'candidate', where_it_is: {}};",
                  {"c": ws._doc_rid("container", candidate.container_id)})
        ws._query("CREATE $p CONTENT {kind: 'human_conversation', container: $c, stage: 'candidate'};",
                  {"p": ws._doc_rid("package", candidate.id), "c": ws._doc_rid("container", candidate.container_id)})
        ws.define_document_schema()
        store = MembershipStore(ws)
        first = store.create({"request_key": "a", "label": "A"}, actor="owner", approved_by="matt")["container_id"]
        second = store.create({"request_key": "b", "label": "B"}, actor="owner", approved_by="matt")["container_id"]
        adopt(ws, first, candidate.id)
        doc = ws._query("SELECT * FROM ONLY $r;", {"r": ws._doc_rid("package", candidate.id)})
        assert str(doc["container"]) == str(doc["owner"]) == f"container:{first}" and doc["stage"] == "created"
        assert doc["approved_by"] == "matt" and doc["candidate_container_id"] == candidate.container_id
        assert [p["package_id"] for p in ws.package_summaries()["packages"]] == [candidate.id]
        row = ws.get_package(candidate.id)
        store.reassign(candidate.id, {"request_key": "move", "source_container_id": first,
                                      "target_container_id": second, "expected_source_revision": 2,
                                      "expected_target_revision": 1,
                                      "expected_package_revision": row["package_revision"]}, actor="owner",
                       approved_by="matt")
        doc = ws._query("SELECT * FROM ONLY $r;", {"r": ws._doc_rid("package", candidate.id)})
        assert str(doc["container"]) == str(doc["owner"]) == f"container:{second}"
        assert ws.package_summaries(container_id=second)["packages"][0]["package_id"] == candidate.id
        store.edit(second, {"request_key": "release", "expected_membership_revision": 2,
                            "edits": [{"operation": "remove_package", "package_id": candidate.id}]}, actor="owner",
                   approved_by="matt")
        assert ws._query("SELECT * FROM ONLY $r;", {"r": ws._doc_rid("package", candidate.id)}) in (None, [])
        assert count(ws, "container") == 3  # the old candidate copy and Matt's two containers
    finally:
        ws.close()


DETECTORS = (
    "discover",
    "reassemble",
    "reassemble_selected_ai_chat",
    "propose_takeout_set",
    "propose_group",
    "census",
    "takeout_census",
    "save_report",
)


def _app(tmp_path, phone_files, monkeypatch):
    """The app on a real embedded store, with every detection entry point made to fail loudly if reached."""
    calls: list[str] = []

    def tripwire(name):
        def hit(*_a, **_k):
            calls.append(name)
            raise AssertionError(f"{name} ran without Matt starting it")

        return hit

    from propria_containerkit import engine, manual_ai, reassembly, sms_sets, takeout_sets

    for module, name in (
        (api_module, "discover"),
        (engine, "discover"),
        (reassembly, "reassemble"),
        (manual_ai, "reassemble_selected_ai_chat"),
        (takeout_sets, "propose_takeout_set"),
        (takeout_sets, "takeout_census"),
        (sms_sets, "propose_group"),
        (sms_sets, "census"),
    ):
        monkeypatch.setattr(module, name, tripwire(name))
    ws = SurrealWorkspace(cfg(tmp_path))
    monkeypatch.setattr(ws, "save_report", tripwire("save_report"))
    monkeypatch.setattr(ws, "migrate_rows", tripwire("migrate_rows"), raising=False)
    app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"phone": phone_files})

    @app.middleware("http")
    async def subject(request: Request, call_next):
        """Stand in for the host's sign-in: the test names the caller in a header."""
        if request.headers.get("X-Test-Subject"):
            request.state.subject_uid = request.headers["X-Test-Subject"]
        return await call_next(request)

    return app, ws, calls


def test_starting_the_app_and_reading_every_route_detects_nothing(
    tmp_path, phone_files, monkeypatch
):
    app, ws, calls = _app(tmp_path, phone_files, monkeypatch)
    with TestClient(app) as client:
        ws.enable_documents()  # as connect does on the hosted store
        before = {
            t: count(ws, t)
            for t in ("cs_container", "cs_package", "cs_occurrence", "container", "package")
        }
        for route in app.routes:
            methods = getattr(route, "methods", None) or set()
            if "GET" not in methods or "{path:path}" in getattr(route, "path", ""):
                continue
            path = route.path
            for name in getattr(route, "param_convertors", {}):
                path = path.replace("{" + name + "}", "x")
            client.get(
                path, params={"root": "phone", "root_id": "phone", "path": "x", "container_id": "x"}
            )
        after = {t: count(ws, t) for t in before}
    assert calls == [] and after == before


def test_removed_legacy_accept_routes_are_gone(tmp_path, phone_files, monkeypatch):
    app, _, _ = _app(tmp_path, phone_files, monkeypatch)
    with TestClient(app) as client:
        for method, path in (
            ("POST", "/api/platform/accept/ctr_x"),
            ("POST", "/api/platform/stage/ctr_x"),
            ("GET", "/api/platform/outbox"),
            ("GET", "/api/platform/outbox/o1"),
            ("GET", "/api/units/ctr_x/bundle"),
        ):
            assert client.request(method, path).status_code == 404, path
        assert "accept" not in inspect.signature(create_app).parameters


def test_an_agent_proposes_and_only_matt_approves(tmp_path, phone_files, monkeypatch):
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    app, ws, _ = _app(tmp_path, phone_files, monkeypatch)
    agent, matt = {"X-Test-Subject": "agent-1"}, {"X-Test-Subject": "matt-uid"}
    with TestClient(app) as client:
        body = {"request_key": "k1", "label": "Proposed"}
        assert client.post("/api/containers", json=body, headers=agent).status_code == 403
        proposal = client.post("/api/proposals/containers", json=body, headers=agent)
        assert proposal.status_code == 202 and proposal.json()["state"] == "pending"
        pid = proposal.json()["proposal_id"]
        assert (
            client.post("/api/proposals/containers", json=body, headers=agent).json()["proposal_id"]
            == pid
        )
        assert ws.list_created_containers() == []
        assert client.post(f"/api/proposals/{pid}/approve", headers=agent).status_code == 403
        assert (
            client.get("/api/proposals", params={"state": "pending"}).json()["proposals"][0][
                "proposal_id"
            ]
            == pid
        )
        approved = client.post(f"/api/proposals/{pid}/approve", headers=matt)
        assert approved.status_code == 200, approved.text
        assert approved.json()["proposal"]["state"] == "approved"
        assert approved.json()["proposal"]["approved_by"] == "matt"
        assert [c["unit_id"] for c in ws.list_created_containers()] == [
            approved.json()["container_id"]
        ]
        assert client.post(f"/api/proposals/{pid}/approve", headers=matt).status_code == 409
        second = client.post(
            "/api/proposals/containers", json={"request_key": "k2", "label": "No"}, headers=agent
        )
        rejected = client.post(
            f"/api/proposals/{second.json()['proposal_id']}/reject", headers=matt
        )
        assert rejected.json()["state"] == "rejected" and len(ws.list_created_containers()) == 1
        # Matt's own create is propose and approve in one step.
        direct = client.post(
            "/api/containers", json={"request_key": "k3", "label": "Mine"}, headers=matt
        )
        assert direct.status_code == 201 and len(ws.list_created_containers()) == 2


def test_a_service_account_is_never_matt_even_when_listed(tmp_path, phone_files, monkeypatch):
    monkeypatch.delenv("CS_OWNER_SUBJECTS", raising=False)
    app, ws, _ = _app(tmp_path, phone_files, monkeypatch)
    with TestClient(app) as client:
        body = {"request_key": "k1", "label": "x"}
        for subject in ("keycloak-sa:agent", "authentik-sa:agent", "tailscale:other"):
            assert client.post("/api/containers", json=body, headers={"X-Test-Subject": subject}).status_code == 403
        # An internal tailnet caller acts on Matt's explicit direction (Matt 2026-11-25 14:19).
        device = client.post("/api/containers", json={"request_key": "k-dev", "label": "dev"},
                             headers={"X-Test-Subject": "tailscale-device:tag-server"})
        assert device.status_code == 201, device.text
        made = client.post("/api/containers", json=body,
                           headers={"X-Test-Subject": "keycloak:b9da3042-31cb-4f82-84b9-5e3f29290620"})
        assert made.status_code == 201, made.text
        monkeypatch.setenv("CS_OWNER_SUBJECTS", "keycloak-sa:agent")
        assert client.post("/api/containers", json={"request_key": "k2", "label": "y"},
                           headers={"X-Test-Subject": "keycloak-sa:agent"}).status_code == 403


def test_candidate_routes_answer_candidates_and_document_routes_answer_none(
    tmp_path, phone_files, monkeypatch
):
    app, ws, _ = _app(tmp_path, phone_files, monkeypatch)
    with TestClient(app) as client:
        ws.enable_documents()
        monkeypatch.undo()  # let Matt's own scan run
        assert (
            client.post("/api/scans", json={"root_id": "phone", "provider": "phone"}).json()[
                "candidate_containers"
            ]
            >= 1
        )
        ws.enable_documents()
        candidates = client.get("/api/candidates/candidate_containers").json()[
            "candidate_containers"
        ]
        assert candidates and all("candidate_container_id" in c for c in candidates)
        one = client.get(
            f"/api/candidates/candidate_containers/{candidates[0]['candidate_container_id']}"
        ).json()
        assert one["candidate_packages"]
        pkg = one["candidate_packages"][0]["candidate_package_id"]
        assert (
            client.get(f"/api/candidates/candidate_packages/{pkg}").json()["candidate_package_id"]
            == pkg
        )
        assert client.get("/api/documents/containers").json() == {
            "containers": [],
            "next_cursor": None,
        }
        assert client.get("/api/documents/packages").json() == {"packages": [], "next_cursor": None}
        assert client.get(f"/api/documents/packages/{pkg}").status_code == 404
        assert (
            client.get(
                f"/api/documents/containers/{candidates[0]['candidate_container_id']}"
            ).status_code
            == 404
        )
