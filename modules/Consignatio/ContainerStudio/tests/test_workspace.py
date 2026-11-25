# Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
"""Local integration contract tests. Fake client is *not* an engine test."""

from __future__ import annotations
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.engine import discover
from propria_containerkit.storage import LocalStorage
from propria_containerkit.workspace import WorkspaceConfig, SurrealWorkspace


class FakeQuery:
    def __init__(self, db, sql, params):
        self.db = db
        self.sql = sql
        self.params = params

    def first(self):
        if self.sql.startswith("INSERT RELATION INTO cs_edge "):
            batch = self.params.get("edges") or [self.params["edge"]]
            out = []
            for edge in batch:
                row = dict(edge)
                row["id"] = str(row["id"])
                self.db.items[row["id"]] = row
                out.append(row)
            return out
        if self.sql.startswith("FOR $r IN $rows"):
            for r in self.params["rows"]:
                self.db.upsert(r["rid"], r["doc"])
            return []
        if not self.sql.startswith("SELECT * FROM "):
            return []
        table = re.match(r"SELECT \* FROM ([a-z_]+)", self.sql).group(1)
        docs = [dict(v) for k, v in self.db.items.items() if k.startswith(table + ":")]
        docs.sort(key=lambda x: x["id"])
        if "container_id = $container_id" in self.sql:
            docs = [v for v in docs if v.get("container_id") == self.params["container_id"]]
        if "selection = $selection" in self.sql:
            docs = [v for v in docs if v.get("selection") == self.params["selection"]]
        if "record_kind = 'working'" in self.sql:
            docs = [v for v in docs if v.get("record_kind") == "working"]
        return docs[: self.params["limit"]]


class FakeSurreal:
    def __init__(self):
        self.items = {}
        self.used = None
        self.signins = 0
        self.connected = False

    def connect(self):
        self.connected = True

    def version(self):
        return "surrealdb-3.0.0"

    def close(self):
        self.connected = False

    def use(self, ns, db):
        self.used = (ns, db)

    def signin(self, auth):
        self.signins += 1

    def query(self, sql, params=None):
        return FakeQuery(self, sql, params or {})

    def upsert(self, rid, doc):
        self.items[str(rid)] = {"id": str(rid), **doc}

    def select(self, rid):
        return FakeSelect(self.items.get(str(rid)))


class FakeSelect:
    def __init__(self, doc):
        self.doc = doc

    def execute(self):
        return self.doc


def config(tmp_path, mode="embedded"):
    return WorkspaceConfig(
        mode=mode,
        url="surrealkv://" + str(tmp_path / "db")
        if mode == "embedded"
        else "wss://db.example.test/rpc",
        namespace="studio_test",
        database="workspace",
        data_dir=tmp_path,
    )


def store(tmp_path, mode="embedded"):
    fake = FakeSurreal()
    ws = SurrealWorkspace(
        config(tmp_path, mode), client=fake, record_factory=lambda t, k: t + ":" + k
    )
    return ws, fake


def test_database_selection_and_masking(tmp_path):
    c = WorkspaceConfig.load({"CS_DATA_DIR": str(tmp_path)})
    assert c.mode == "embedded"
    assert c.url.startswith("surrealkv://")
    assert str(tmp_path) not in json.dumps(c.public())
    hosted = WorkspaceConfig.load(
        {
            "CS_DB_MODE": "hosted",
            "CS_DB_URL": "wss://host.example.test/rpc",
            "CS_DB_USERNAME": "root",
            "CS_DB_PASSWORD": "topsecret",
        }
    )
    assert hosted.mode == "hosted" and "topsecret" not in repr(hosted)
    assert "topsecret" not in json.dumps(hosted.public())
    assert hosted.public()["endpoint"] == "host.example.test"
    with pytest.raises(ValueError, match="TLS"):
        WorkspaceConfig.load({"CS_DB_MODE": "hosted", "CS_DB_URL": "http://host.example.test"})
    with pytest.raises(ValueError, match="URL"):
        WorkspaceConfig.load({"CS_DB_MODE": "hosted"})
    with pytest.raises(ValueError, match="safe"):
        WorkspaceConfig(mode="hosted", url="wss://host.example.test", namespace="bad-name")
    with pytest.raises(ValueError, match="URL"):
        WorkspaceConfig(mode="hosted", url="wss://admin:secret@host.example.test")


def test_config_toml_and_explicit_env_override(tmp_path):
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        '[database]\nmode = "hosted"\nurl = "wss://server.test/rpc"\nnamespace="studio"\ndatabase="shared"\n'
    )
    cfg = WorkspaceConfig.load({"CS_DB_DATABASE": "overridden"}, config_file=config_file)
    assert (cfg.mode, cfg.namespace, cfg.database) == ("hosted", "studio", "overridden")


def test_same_unit_storage_for_embedded_and_hosted(phone_files, tmp_path):
    report = discover(LocalStorage(phone_files), provider="phone", keep=["+19062044529"])
    for mode in ("embedded", "hosted"):
        with store(tmp_path, mode)[0] as ws:
            outcome = ws.save_report(report)
            assert outcome["saved"]["containers"] == 1
            assert len(ws.list_containers()) == 1
            assert len(ws.list_packages()) == 1
            pkg = ws.list_packages()[0]
            assert pkg["selection"] == "keep"
            assert (
                len([x for x in ws._list("cs_edge") if x.get("relation") == "CONTAINS_PACKAGE"])
                == 1
            )
            members = ws.get_package(pkg["unit_id"])["payload"]["members"]
            roles = {x["role"] for x in members}
            # Whole files only (detectors only detect): the number's ZIP, TXT and PDF stay together with the
            # attachments and index of its folder; no per-ZIP-entry member such as archive_html.
            assert {"source_zip", "transcript_txt", "rendering_pdf", "attachment", "html_index"} <= roles
            assert not any(r.startswith("archive_") for r in roles)
            assert not hasattr(ws, "stage_for_platform") and not hasattr(
                ws, "unit_bundle"
            )  # legacy Accept retired


def test_keep_persists_on_rescan_and_export_is_scoped(phone_files, tmp_path):
    report = discover(LocalStorage(phone_files), provider="phone")
    with store(tmp_path)[0] as ws:
        ws.save_report(report)
        pkg = ws.list_packages()[0]
        assert pkg["selection"] == "pending"
        with pytest.raises(KeyError):
            ws.triage(["nonexistent"], "keep")
        assert ws.triage([pkg["unit_id"]], "keep")["changed_count"] == 1
        assert ws.triage([pkg["unit_id"]], "keep")["changed_count"] == 0
        ws.save_report(report)
        assert ws.list_packages()[0]["selection"] == "keep"
        snapshot = ws.snapshot()
        assert snapshot["format"] == "container-studio.workspace-snapshot/v1"
        assert len(snapshot["tables"]["cs_audit"]) == 1
        assert not ("password" in json.dumps(snapshot))
        assert any(x["in"].startswith("cs_container:") for x in snapshot["tables"]["cs_edge"])
        with pytest.raises(PermissionError):
            ws.import_snapshot(snapshot)


def test_snapshot_transfer_explicit_only(phone_files, tmp_path):
    src, _ = store(tmp_path)
    with src:
        src.save_report(
            discover(LocalStorage(phone_files), provider="phone", keep=["+19062044529"])
        )
        snap = src.snapshot()
    dst, _ = store(tmp_path, "hosted")
    with dst:
        output = dst.import_snapshot(snap, explicit=True)
        assert output["imported"] > 0
        assert dst.list_packages()[0]["group_key"] == "+19062044529"
        assert dst.list_containers()[0]["unit_id"] == src.list_containers()[0]["unit_id"]
        assert len(dst._list("cs_edge")) >= 2
        with pytest.raises(FileExistsError):
            dst.import_snapshot(snap, explicit=True)
    assert not (phone_files / ".propria").exists()


def test_api_contract_and_remote_never_written(phone_files, tmp_path):
    ws, _ = store(tmp_path)
    app = create_app(
        config=config(tmp_path), workspace=ws, scan_roots={"Phone fixtures": phone_files}
    )
    with TestClient(app) as client:
        cfg = client.get("/api/settings").json()
        assert cfg["database"]["mode"] == "embedded"
        assert cfg["security"]["direct_platform_writes"] is False
        assert client.post("/api/scans", json={"root_id": "unapproved"}).status_code == 403
        assert client.get("/api/scan-roots").json()[0]["id"] == "Phone fixtures"
        r = client.post(
            "/api/scans",
            json={"root_id": "Phone fixtures", "provider": "phone", "inspect_zip": True},
        )
        assert r.status_code == 200, r.text
        assert r.json()["candidate_containers"] == 1 and "containers" not in r.json()
        cid = r.json()["candidate_container_ids"][0]
        # A scan finds candidates. None of them is a container: the container routes know only what a person created.
        assert client.get("/api/containers").json() == []
        assert client.get(f"/api/containers/{cid}").status_code == 404
        assert client.get(f"/api/containers/{cid}/view").status_code == 404
        view = ws.container_view(cid)
        assert view["container"]["provider"] == "phone" and len(view["packages"]) >= 1
        assert all(f["container_id"] == view["container"]["unit_id"] for f in view["findings"])
        assert client.get("/api/containers/missing/view").status_code == 404
        pkg = client.get("/api/packages").json()[0]
        c = {"unit_id": cid}
        assert pkg["selection"] == "pending"
        assert (
            client.post(
                "/api/triage", json={"package_ids": [pkg["unit_id"]], "action": "keep"}
            ).json()["changed_count"]
            == 1
        )
        manifest = client.get(f"/api/containers/{c['unit_id']}/manifest").json()
        assert manifest["package_ids"] == [pkg["unit_id"]]
        assert (
            client.get(f"/api/packages/{pkg['unit_id']}/manifest").json()["manifest_type"]
            == "package_manifest"
        )
        # The legacy Accept routes are gone (2026-11-11).
        assert client.get(f"/api/units/{c['unit_id']}/bundle").status_code == 404
        assert client.post("/api/platform/stage/" + c["unit_id"]).status_code == 404
        assert (
            client.post(
                "/api/triage", json={"package_ids": [pkg["unit_id"]], "action": "garbage"}
            ).status_code
            == 422
        )
        assert client.get("/api/containers/missing").status_code == 404
    assert not (phone_files / ".propria").exists()


def test_hosted_signin_names_the_scope_of_a_database_login():
    """A database-scoped login must sign in with its namespace and database (live C1 found the gap)."""
    base = dict(
        mode="hosted",
        url="ws://100.91.190.107:8473/rpc",
        namespace="container_studio",
        database="workspace",
        username="container_studio",
        password="pw",
        insecure_remote_ok=True,
    )
    assert WorkspaceConfig(**base).signin_credentials() == {
        "username": "container_studio",
        "password": "pw",
        "namespace": "container_studio",
        "database": "workspace",
    }
    assert WorkspaceConfig(**base, auth_level="namespace").signin_credentials() == {
        "username": "container_studio",
        "password": "pw",
        "namespace": "container_studio",
    }
    assert WorkspaceConfig(**base, auth_level="root").signin_credentials() == {
        "username": "container_studio",
        "password": "pw",
    }
    with pytest.raises(ValueError):
        WorkspaceConfig(**base, auth_level="admin")
    env = {
        "CS_DB_MODE": "hosted",
        "CS_DB_URL": base["url"],
        "CS_DB_INSECURE_REMOTE_OK": "true",
        "CS_DB_AUTH_LEVEL": "ROOT",
    }
    assert WorkspaceConfig.load(env).auth_level == "root"


def test_tree_and_subpath_scan_stay_inside_the_root(phone_files, tmp_path):
    """The folder tree lists one level at a time and a scan takes root plus subpath, never escaping the root."""
    import os
    from propria_containerkit.api import resolve_scoped

    outside = tmp_path / "outside"
    outside.mkdir()
    (phone_files / "nested" / "deeper").mkdir(parents=True, exist_ok=True)
    os.symlink(outside, phone_files / "escape")
    roots = {"vault": phone_files.resolve()}
    assert resolve_scoped(roots, "vault", "nested/deeper")[1] == "nested/deeper"
    assert resolve_scoped(roots, "vault/nested", "")[:2] == ("vault", "nested")
    for bad in ("../x", "/etc", "nested/../../x", "escape", "C:/Windows"):
        try:
            resolve_scoped(roots, "vault", bad)
        except PermissionError:
            continue
        raise AssertionError("not refused: " + bad)
    ws, _ = store(tmp_path)
    app = create_app(config=config(tmp_path), workspace=ws, scan_roots=roots)
    with TestClient(app) as client:
        listing = client.get("/api/tree", params={"root": "vault"}).json()
        assert any(e["name"] == "nested" and e["kind"] == "dir" for e in listing["entries"])
        assert listing["entries"][0]["kind"] == "dir"
        assert client.get("/api/tree", params={"root": "vault", "path": "../"}).status_code == 403
        assert client.get("/api/tree", params={"root": "nope"}).status_code == 403
        r = client.post("/api/scans", json={"root_id": "vault", "subpath": "", "provider": "phone"})
        assert r.status_code == 200 and r.json()["source_label"] == "vault"
        assert (
            client.post(
                "/api/scans", json={"root_id": "vault", "subpath": "../outside"}
            ).status_code
            == 403
        )


def test_reassemble_route_scans_the_folder_and_needs_only_a_key_prefix(phone_files, tmp_path, monkeypatch):
    """Reassembly lists the folder from its mount (no catalog login) and refuses clearly when no B2 key prefix is set.

    The /api/superindex endpoint checks the platform's search module. /api/reassemble needs no database login: its file
    list is a directory walk and its elsewhere-lookups use the shared search (stubbed here: no network in a unit test).
    """
    from propria_containerkit.api import superindex_prefixes
    from propria_containerkit.mount_listing import VaultListing

    assert superindex_prefixes({"CS_SUPERINDEX_PREFIXES_JSON": '{"vault":"archive/vault/v1"}'}) == {
        "vault": "archive/vault/v1/"
    }
    monkeypatch.delenv("CS_SUPERINDEX_PREFIXES_JSON", raising=False)
    monkeypatch.setattr(VaultListing, "find_name", lambda self, name, limit=20: [])
    ws, _ = store(tmp_path)
    app = create_app(config=config(tmp_path), workspace=ws, scan_roots={"vault": phone_files},
                     quality_lookup=lambda keys: {})  # files made here: not in Unity
    with TestClient(app) as client:
        # /api/superindex now checks Workbench API (Find-5) instead of local Superindex DSN
        superindex_status = client.get("/api/superindex").json()
        # Should be True if Workbench API is reachable, False otherwise
        assert "configured" in superindex_status
        assert "backend" in superindex_status
        r = client.post("/api/reassemble", json={"root_id": "vault"})
        assert r.status_code == 409 and "key prefix" in r.json()["detail"]
        monkeypatch.setenv("CS_SUPERINDEX_PREFIXES_JSON", '{"vault": "archive/vault/v1"}')
        done = client.post("/api/reassemble", json={"root_id": "vault"})
        assert done.status_code == 200, done.text
        assert done.json()["source_files_modified"] is False
        assert done.json()["source_label"] == "scan:vault"
        assert done.json()["stats"]["rows"] > 0
        assert (
            client.post("/api/reassemble", json={"root_id": "vault", "subpath": "../x"}).status_code
            == 403
        )


def test_top_level_files_scan_does_not_recurse(phone_files, tmp_path):
    """recursive=False scans only the files directly in the folder (loose files at the vault/v1 root)."""
    from propria_containerkit.storage import LocalStorage

    (phone_files / "loose.pdf").write_bytes(b"%PDF-1.4")
    deep = {i.key for i in LocalStorage(phone_files).list()}
    top = {i.key for i in LocalStorage(phone_files, recursive=False).list()}
    assert "loose.pdf" in top and all("/" not in k for k in top)
    assert any("/" in k for k in deep) and top < deep
    ws, _ = store(tmp_path)
    app = create_app(config=config(tmp_path), workspace=ws, scan_roots={"vault": phone_files},
                     quality_lookup=lambda keys: {})  # files made here: not in Unity
    with TestClient(app) as client:
        r = client.post("/api/scans", json={"root_id": "vault", "recursive": False})
        assert r.status_code == 200 and r.json()["source_label"] == "vault (files directly here)"


def test_importing_the_api_builds_no_app(monkeypatch):
    """Importing the kit never reads CS_* settings; a bad value only fails when an app is built."""
    import importlib
    import propria_containerkit.api as api

    monkeypatch.setenv("CS_SCAN_ROOTS_JSON", "not json")
    importlib.reload(api)
    assert "app" not in vars(api)


def test_unreachable_hosted_database_names_the_endpoint():
    """A refused hosted connection says which SurrealDB endpoint could not be reached."""
    from propria_containerkit.workspace import (
        SurrealWorkspace,
        WorkspaceConfig,
        WorkspaceUnavailable,
    )

    cfg = WorkspaceConfig(
        mode="hosted",
        url="ws://127.0.0.1:9/rpc",
        namespace="n",
        database="d",
        username="u",
        password="p",
        insecure_remote_ok=True,
    )
    try:
        SurrealWorkspace(cfg).connect()
    except WorkspaceUnavailable as exc:
        assert "127.0.0.1:9" in str(exc), str(exc)
    else:
        raise AssertionError("connected to a closed port")


def test_catalog_scan_and_folder_scan_share_container_ids(phone_files):
    """A reassembly scan (rows from a directory listing) and a mount scan of one folder give the same container and package IDs."""
    from propria_containerkit.api import location_identity
    from propria_containerkit.inventory import scan_storage
    from propria_containerkit.reassembly import reassemble

    store_ = LocalStorage(phone_files)
    ident = location_identity("vault-v1", "Evidence/Phone Records")
    folder = discover(store_, source_id=ident, root_name="Phone Records")
    rows = [r for r in scan_storage(store_) if r.kind == "file"]
    catalog, _ = reassemble(
        rows,
        opener=lambda rel: open(phone_files / rel, "rb"),
        lookup=lambda name: [],
        scope="archive/vault/v1/Evidence/Phone Records/",
        identity=ident,
    )
    assert {c.id for c in folder.containers} == {
        c.id for c in catalog.containers
    } and folder.containers
    assert {p.id for p in folder.packages} == {p.id for p in catalog.packages}
    assert location_identity("vault-v1", "") == "vault:vault-v1"
    assert location_identity("vault-v1", "a", recursive=False).endswith("#top-level-files")


def test_package_tree_and_preview_stay_inside_the_package(phone_files, tmp_path):
    """The package view lists members (ZIP entries included) and previews only files of that package."""
    ws, _ = store(tmp_path)
    app = create_app(config=config(tmp_path), workspace=ws, scan_roots={"vault": phone_files},
                     quality_lookup=lambda keys: {})  # files made here: not in Unity
    with TestClient(app) as client:
        client.post("/api/scans", json={"root_id": "vault", "provider": "phone"}).raise_for_status()
        pkg = client.get("/api/packages").json()[0]
        tree = client.get(f"/api/packages/{pkg['unit_id']}/tree").json()
        assert tree["entries"] and all("kind" in e for e in tree["entries"])
        text = next(e for e in tree["entries"] if e["kind"] == "text" and not e["entry"])
        page = client.get(
            f"/api/packages/{pkg['unit_id']}/preview", params={"path": text["member"]}
        ).json()
        assert page["page"] == 1 and page["text"]
        zipped = [e for e in tree["entries"] if e["entry"]]
        if zipped:
            raw = client.get(
                f"/api/packages/{pkg['unit_id']}/raw",
                params={"path": zipped[0]["member"], "entry": zipped[0]["entry"]},
            )
            assert raw.status_code == 200
        assert (
            client.get(
                f"/api/packages/{pkg['unit_id']}/preview", params={"path": "../../etc/passwd"}
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/packages/{pkg['unit_id']}/raw",
                params={"path": text["member"], "entry": "../x"},
            ).status_code
            == 403
        )
        assert client.get("/api/packages/pkg_missing/tree").status_code == 404


def test_container_view_caps_inline_package_members(tmp_path):
    """A huge package keeps 500 members inline in the container view; the package itself keeps all (2026-11-05)."""
    from propria_containerkit.workspace import SurrealWorkspace

    ws, _ = store(tmp_path)
    ws.connect()
    ws._write(
        "cs_container",
        "ctr_big",
        {
            "unit_id": "ctr_big",
            "container_id": "ctr_big",
            "provider": "google_takeout",
            "export_key": "set",
            "member_count": 1,
            "payload": {"members": ["a.zip"]},
        },
    )
    members = [
        {"path": f"a.zip", "record_pointer": f"zip:/p/{i}.jpg", "role": "archive_member"}
        for i in range(SurrealWorkspace.VIEW_MEMBERS + 25)
    ]
    ws._write(
        "cs_package",
        "pkg_big",
        {
            "unit_id": "pkg_big",
            "container_id": "ctr_big",
            "group_key": "Google Photos",
            "selection": "pending",
            "payload": {"members": members},
        },
    )
    view = ws.container_view("ctr_big")
    payload = view["packages"][0]["payload"]
    assert len(payload["members"]) == SurrealWorkspace.VIEW_MEMBERS
    assert (
        payload["members_total"] == SurrealWorkspace.VIEW_MEMBERS + 25
        and payload["members_truncated"] is True
    )
    assert (
        len(ws.get_package("pkg_big")["payload"]["members"]) == SurrealWorkspace.VIEW_MEMBERS + 25
    )


def test_batched_delete_retries_a_retryable_conflict(tmp_path, monkeypatch):
    """A 'can be retried' transaction conflict on a delete batch is retried; other errors are raised (2026-11-05)."""
    import pytest
    from propria_containerkit import workspace as w

    ws, _ = store(tmp_path)
    ws.connect()
    calls = {"delete": 0}

    def fake_query(self, query, variables=None):
        if query.startswith("DELETE ("):
            calls["delete"] += 1
            if calls["delete"] == 1:
                raise RuntimeError(
                    "Transaction conflict: Resource busy. This transaction can be retried"
                )
            return []
        return []

    monkeypatch.setattr(w.SurrealWorkspace, "_query", fake_query)
    monkeypatch.setattr("time.sleep", lambda s: None)
    assert (
        ws._delete_batched("SELECT VALUE id FROM cs_finding WHERE container_id = $c", {"c": "x"})
        == 1
    )
    assert calls["delete"] == 2

    def broken(self, query, variables=None):
        raise RuntimeError("Parse error")

    monkeypatch.setattr(w.SurrealWorkspace, "_query", broken)
    with pytest.raises(RuntimeError, match="Parse error"):
        ws._delete_batched("SELECT VALUE id FROM cs_finding WHERE container_id = $c", {"c": "x"})


# Byline: Claude Code · Opus 5.5 · 2026-11-12 (fixtures follow the B2 prefix rename consignatio/ -> archive/)
