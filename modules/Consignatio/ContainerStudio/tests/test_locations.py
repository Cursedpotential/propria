"""Stale candidate paths (Matt C5, 2026-11-16): locations follow the root configuration, misses fail loudly.

Real-engine tests on a throwaway embedded SurrealKV store under pytest's tmp_path (the pinned SDK). A candidate is
scanned under an "old" vault folder, the folder is then moved, and only the root configuration is changed: the
check finds every saved URI stale but resolvable, the dry-run rescan writes nothing, the applied rescan rewrites
the URIs to the current location, and a file that is gone anywhere fails the check loudly (``ok`` False, CLI exit 3)
while the rescan keeps it as a flagged source of its candidate and never blocks (task studio, 2026-11-16).

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5)_
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from propria_containerkit.api import location_identity
from propria_containerkit.engine import discover
from propria_containerkit.locations import (SourceLocations, SourceUnresolved, check_candidate_sources,
                                            rescan_candidates)
from propria_containerkit.preview import locate
from propria_containerkit.sessions import SessionManager
from propria_containerkit.storage import LocalStorage
from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

pytest.importorskip("surrealdb")
pytest.importorskip("surrealdb_embedded")

STEM = "+19062044529"


@pytest.fixture(autouse=True)
def _reset_sessions():
    """Drop shared sessions between tests so each store stays isolated."""
    SessionManager.reset()
    yield
    SessionManager.reset()


def cfg(tmp_path: Path) -> WorkspaceConfig:
    data = tmp_path / "db"
    return WorkspaceConfig(url="surrealkv://" + (data / "surrealkv").as_posix(), data_dir=data,
                           namespace="studio_test", database="workspace")


def phone_folder(base: Path) -> Path:
    """A small phone export under <base>/Phone Records (ZIP, TXT, PDF)."""
    import zipfile
    folder = base / "Phone Records"
    folder.mkdir(parents=True)
    with zipfile.ZipFile(folder / (STEM + ".zip"), "w") as z:
        z.writestr("index.html", "<html></html>")
    (folder / (STEM + ".txt")).write_text("Conversation", encoding="utf8")
    (folder / (STEM + ".pdf")).write_bytes(b"%PDF-1.4\n%%EOF\n")
    return folder


def scanned_then_moved(tmp_path: Path):
    """Scan under old/…/vault/v1, save the candidates, then move the vault to new/…; return (ws, old, new)."""
    old = tmp_path / "old" / "consignatio" / "vault" / "v1"
    folder = phone_folder(old)
    report = discover(LocalStorage(folder), source_id=location_identity("vault-v1", "Phone Records"))
    ws = SurrealWorkspace(cfg(tmp_path)).connect()
    ws.save_report(report, source_label="vault-v1/Phone Records")
    new = tmp_path / "new" / "archive" / "vault" / "v1"
    new.parent.mkdir(parents=True)
    old.rename(new)
    return ws, old, new


def locations_for(new: Path, old: Path | None = None) -> SourceLocations:
    return SourceLocations(roots={"vault-v1": new.resolve()}, prefixes={"vault-v1": "archive/vault/v1/"},
                           mount_aliases={str(old): str(new)} if old else {},
                           retired_prefixes={"consignatio/vault/v1/": "archive/vault/v1/"})


def uris(ws) -> list[str]:
    return sorted(r["uri"] for r in ws._query("SELECT uri FROM cs_occurrence;"))


def test_moved_vault_resolves_from_root_and_path_and_rescan_rewrites(tmp_path):
    ws, old, new = scanned_then_moved(tmp_path)
    try:
        before = uris(ws)
        assert before and all(str(old.as_posix()) in u for u in before)
        loc = locations_for(new)  # no alias at all: the scan root + path alone finds the files
        check = check_candidate_sources(ws, loc)
        assert check["ok"] and check["unresolved"] == 0 and check["stale"] == check["sources"] > 0
        dry = rescan_candidates(ws, loc, apply=False)
        assert dry["applied"] is False and dry["totals"]["stale_sources"] == 3
        assert dry["containers"][0]["status"] == "would_rescan" and uris(ws) == before  # dry run wrote nothing
        done = rescan_candidates(ws, loc, apply=True)
        assert done["totals"]["rescanned"] == 1 and done["totals"]["packages_after"] == 1
        after = uris(ws)
        assert after and all(new.resolve().as_posix() in u for u in after)
        # The phone package keeps its ID across the rescan (same container, same number).
        assert done["containers"][0]["package_ids_changed"] == []
        again = check_candidate_sources(ws, loc)
        assert again["ok"] and again["stale"] == 0 and again["current"] == again["sources"]
    finally:
        ws.close()


def test_a_missing_source_is_flagged_on_its_candidate_and_never_blocks_the_rescan(tmp_path):
    """Matt 2026-11-16 11:18: "Blocked from what? They should just be candidates anyways, flags in a DB".

    The check still reports the miss (it is a check); the rescan re-detects over the files it found and keeps the
    missing one as a flagged source of the same candidate container (task studio, Claude Code · Opus 5.5 · 2026-11-16).
    """
    ws, old, new = scanned_then_moved(tmp_path)
    try:
        gone = tmp_path / "set-aside"
        gone.mkdir()
        (new / "Phone Records" / (STEM + ".pdf")).rename(gone / (STEM + ".pdf"))
        loc = locations_for(new, old)
        check = check_candidate_sources(ws, loc)
        assert check["ok"] is False and check["unresolved"] >= 1
        assert check["unresolved_examples"][0]["path"].endswith(".pdf")
        result = rescan_candidates(ws, loc, apply=True)
        row = result["containers"][0]
        assert row["status"] == "rescanned" and result["totals"]["with_unresolved_sources"] == 1
        assert row["unresolved_sources"] == 1 and row["unresolved_examples"][0]["path"].endswith(".pdf")
        assert "Unity lookup not run" in row["unresolved_examples"][0]["source_reason"]
        flagged = [r for r in ws._query("SELECT path, uri, payload FROM cs_occurrence;")
                   if ((r.get("payload") or {}).get("metadata") or {}).get("source_state") == "unresolved"]
        assert [r["path"] for r in flagged] == [STEM + ".pdf"]
        meta = flagged[0]["payload"]["metadata"]
        assert meta["last_known_path"] == STEM + ".pdf" and meta["last_known_uri"] and meta["source_reason"]
        findings = [f["payload"] for f in ws._query("SELECT payload FROM cs_finding;")
                    if (f.get("payload") or {}).get("code") == "source_unresolved"]
        assert findings and findings[0]["count"] == 1
        container = ws._query("SELECT payload FROM cs_container;")[0]["payload"]
        assert container["metadata"]["source_state"] == "partially_unresolved"
        assert STEM + ".pdf" in container["members"]  # still a source of its candidate, never dropped
    finally:
        ws.close()


def test_a_moved_source_is_refound_in_unity_by_hash_and_size(tmp_path):
    """A file no longer at its stored path is found where Unity says a copy with the same sha1 and size sits now."""
    from propria_containerkit.locations import refind_in_unity

    new = tmp_path / "archive" / "vault" / "v1"
    phone_folder(new)
    (new / "Elsewhere").mkdir()
    (new / "Phone Records" / (STEM + ".pdf")).rename(new / "Elsewhere" / (STEM + ".pdf"))
    size = (new / "Elsewhere" / (STEM + ".pdf")).stat().st_size
    loc = locations_for(new)
    asked = []

    def finder(sha1=None, md5=None):
        asked.append((sha1, md5))
        return [{"provider": "b2", "bucket": "salem-data", "key": f"archive/vault/v1/Elsewhere/{STEM}.pdf",
                 "size": size},
                {"provider": "b2", "bucket": "salem-data", "key": "archive/vault/v1/other-size.pdf", "size": 1}]

    row = {"uri": f"b2://salem-data/consignatio/vault/v1/Phone Records/{STEM}.pdf",
           "payload": {"size": size, "metadata": {"sha1": "ab" * 20}}}
    hit = refind_in_unity(loc, finder, row, f"Phone Records/{STEM}.pdf")
    assert asked == [("ab" * 20, None)]
    assert hit.basis == "unity_hash_and_size" and hit.stale
    assert hit.uri == f"b2://salem-data/archive/vault/v1/Elsewhere/{STEM}.pdf"
    assert hit.local == (new / "Elsewhere" / (STEM + ".pdf")).resolve()
    # No stored hash, or no copy at the stored size: a reason, never a guess.
    assert "no stored sha1" in refind_in_unity(loc, finder, {"payload": {"size": size}}, "x.pdf")
    assert "none under a configured root" in refind_in_unity(
        loc, finder, {"payload": {"size": 7, "metadata": {"sha1": "cd" * 20}}}, "x.pdf")

    def broken(sha1=None, md5=None):
        raise RuntimeError("search module down")

    assert "lookup failed: search module down" in refind_in_unity(loc, broken, row, "x.pdf")


def test_a_zip_member_row_resolves_through_its_archive_and_keeps_its_fragment(tmp_path):
    """``<zip uri>#member=<name>`` rows: the archive is looked up once and the member fragment stays on the URI."""
    old = tmp_path / "old" / "consignatio" / "vault" / "v1"
    phone_folder(old)
    new = tmp_path / "new" / "archive" / "vault" / "v1"
    new.parent.mkdir(parents=True)
    old.rename(new)
    loc = locations_for(new, old)
    zip_uri = (old / "Phone Records" / (STEM + ".zip")).as_uri()
    calls = []
    real = loc._locate
    loc._locate = lambda **kw: calls.append(kw) or real(**kw)
    for member in ("index.html", "a.html", "b.html"):
        hit = loc.resolve(path=member, uri=f"{zip_uri}#member={member}",
                          source_identity="vault:vault-v1/Phone Records")
        assert hit.stale and hit.uri == (new / "Phone Records" / (STEM + ".zip")).resolve().as_uri() + f"#member={member}"
        assert hit.local == (new / "Phone Records" / (STEM + ".zip")).resolve()
    assert len(calls) == 1  # one archive lookup for every member row


def test_cli_check_sources_exits_3_on_a_miss(tmp_path, monkeypatch, capsys):
    from propria_containerkit.cli import main
    ws, old, new = scanned_then_moved(tmp_path)
    ws.close()
    SessionManager.reset()
    (new / "Phone Records" / (STEM + ".txt")).rename(tmp_path / "moved-aside.txt")
    monkeypatch.setenv("CS_DB_MODE", "embedded")
    monkeypatch.setenv("CS_DB_URL", "surrealkv://" + (tmp_path / "db" / "surrealkv").as_posix())
    monkeypatch.setenv("CS_DB_NAMESPACE", "studio_test")
    monkeypatch.setenv("CS_DB_DATABASE", "workspace")
    monkeypatch.setenv("CS_DATA_DIR", str(tmp_path / "db"))
    monkeypatch.setenv("CS_SCAN_ROOTS_JSON", json.dumps({"vault-v1": str(new)}))
    monkeypatch.setenv("CS_SUPERINDEX_PREFIXES_JSON", json.dumps({"vault-v1": "archive/vault/v1/"}))
    assert main(["candidates", "check-sources"]) == 3
    out = json.loads(capsys.readouterr().out)
    # The TXT is saved twice (as a package member and as a container source); both rows are reported.
    assert out["unresolved"] == 2 and out["ok"] is False
    assert {e["path"] for e in out["unresolved_examples"]} == {STEM + ".txt"}
    SessionManager.reset()
    # The rescan is no longer a CLI command: it runs as a workflow on the Go engine (task smsflow, Claude Code ·
    # Opus 5.5 · 2026-11-20); its never-blocks rule is tested on the library below.
    with pytest.raises(SystemExit):
        main(["candidates", "rescan", "--no-unity"])


def test_retired_b2_prefix_resolves_only_through_the_configured_map(tmp_path, monkeypatch):
    new = tmp_path / "archive" / "vault" / "v1"
    phone_folder(new)
    stale = f"b2://salem-data/consignatio/vault/v1/Phone Records/{STEM}.pdf"
    hit = locations_for(new).resolve(path=f"Phone Records/{STEM}.pdf", uri=stale)
    assert hit.stale and hit.uri == f"b2://salem-data/archive/vault/v1/Phone Records/{STEM}.pdf"
    bare = SourceLocations(roots={"vault-v1": new.resolve()}, prefixes={"vault-v1": "archive/vault/v1/"})
    with pytest.raises(SourceUnresolved):
        bare.resolve(path=f"Phone Records/{STEM}.pdf", uri=stale)
    # Read time (preview.locate) follows the same map.
    roots = {"vault-v1": new.resolve()}
    monkeypatch.setenv("CS_RETIRED_KEY_PREFIXES_JSON", json.dumps({"consignatio/vault/v1/": "archive/vault/v1/"}))
    assert locate(stale, roots, {"vault-v1": "archive/vault/v1/"}) == (new / "Phone Records" / f"{STEM}.pdf").resolve()
    monkeypatch.delenv("CS_RETIRED_KEY_PREFIXES_JSON")
    with pytest.raises(PermissionError):
        locate(stale, roots, {"vault-v1": "archive/vault/v1/"})


def test_identity_cannot_escape_the_roots(tmp_path):
    new = tmp_path / "archive" / "vault" / "v1"
    phone_folder(new)
    (tmp_path / "outside.txt").write_text("x")
    loc = locations_for(new)
    with pytest.raises(SourceUnresolved):
        loc.resolve(path="../../../outside.txt", source_identity="vault:vault-v1/Phone Records")


def test_an_adopted_candidate_is_never_rescanned(tmp_path):
    """Committed membership keys on the candidate's member URIs, so an adopted candidate keeps its rows."""
    from propria_containerkit.membership import MembershipStore
    from test_candidates_only import adopt

    ws, old, new = scanned_then_moved(tmp_path)
    try:
        ws.enable_documents()
        assert ws.documents_ready, ws.document_error
        package_id = ws._query("SELECT VALUE unit_id FROM cs_package;")[0]
        cid = MembershipStore(ws).create({"request_key": "c1", "label": "Mine"}, actor="owner",
                                         approved_by="matt")["container_id"]
        adopt(ws, cid, package_id)
        before = uris(ws)
        result = rescan_candidates(ws, locations_for(new), apply=True)
        candidate = next(r for r in result["containers"] if r["container_id"] != cid)
        assert candidate["status"] == "skipped_adopted" and result["totals"]["rescanned"] == 0
        assert uris(ws) == before
    finally:
        ws.close()


def test_a_provisional_takeout_is_locked_from_every_other_detector(tmp_path):
    """No detector but the Takeout detector reads a file a stored Takeout candidate holds (Matt 2026-11-18 08:50-08:52).

    Two scans name the same file differently: the vault scan claims ``Takeout/`` as one Takeout candidate, and an
    older scan of the subfolder ``Takeout/Drive`` made an SMS Backup candidate of the backup inside it. The rescan
    re-detects the Takeout with its own detector only and leaves the SMS candidate as it is (no detector reads it,
    nothing is written); the SMS folder proposal's listing filter drops the locked file. Claude Code · Opus 5.5 ·
    2026-11-20 (task smsflow).
    """
    from propria_containerkit.locations import takeout_locked_files
    from propria_containerkit.sms_sets import outside_takeouts

    vault = tmp_path / "archive" / "vault" / "v1"
    drive = vault / "Takeout" / "Drive"
    drive.mkdir(parents=True)
    (vault / "Takeout" / "archive_browser.html").write_text("<html></html>", encoding="utf8")
    (drive / "sms-20240101000000.xml").write_text('<?xml version="1.0"?><smses count="0"></smses>', encoding="utf8")
    outside = vault / "Phones"
    outside.mkdir()
    (outside / "sms-20250101000000.xml").write_text('<?xml version="1.0"?><smses count="0"></smses>', encoding="utf8")
    takeout = discover(LocalStorage(vault / "Takeout"), source_id=location_identity("vault-v1", "Takeout"))
    sms = discover(LocalStorage(drive), source_id=location_identity("vault-v1", "Takeout/Drive"))
    assert {c.provider for c in takeout.containers} == {"google_takeout"}
    assert {c.provider for c in sms.containers} == {"sms_backup"}
    ws = SurrealWorkspace(cfg(tmp_path)).connect()
    try:
        ws.save_report(takeout, source_label="vault-v1/Takeout")
        ws.save_report(sms, source_label="vault-v1/Takeout/Drive")
        sms_id = sms.containers[0].id
        before = sorted(r["uri"] for r in ws._query("SELECT uri FROM cs_occurrence WHERE container_id = $c;",
                                                     {"c": sms_id}))
        loc = locations_for(vault)
        result = rescan_candidates(ws, loc, apply=True)
        by_id = {r["container_id"]: r for r in result["containers"]}
        assert by_id[sms_id]["status"] == "skipped_takeout_locked"
        assert by_id[sms_id]["takeout_locked_sources"] == 1
        assert by_id[takeout.containers[0].id]["status"] == "rescanned"
        assert result["totals"]["skipped_takeout_locked"] == 1 and result["totals"]["rescanned"] == 1
        after = sorted(r["uri"] for r in ws._query("SELECT uri FROM cs_occurrence WHERE container_id = $c;",
                                                    {"c": sms_id}))
        assert after == before  # nothing written for the locked candidate

        locked = takeout_locked_files(ws, loc)
        assert str((drive / "sms-20240101000000.xml").resolve()) in locked
        rows = [{"key": "archive/vault/v1/Takeout/Drive/sms-20240101000000.xml"},
                {"key": "archive/vault/v1/Phones/sms-20250101000000.xml"}]
        kept = outside_takeouts(rows, key_prefix="archive/vault/v1/", base=vault.resolve(), locked=locked)
        assert [r["key"] for r in kept] == ["archive/vault/v1/Phones/sms-20250101000000.xml"]
    finally:
        ws.close()


def _wait(client, url, done, seconds=20.0):
    """GET ``url`` until ``done(response)`` or the time is up; return the last response."""
    import time
    deadline = time.monotonic() + seconds
    while True:
        response = client.get(url)
        if done(response) or time.monotonic() > deadline:
            return response
        time.sleep(0.1)


def test_the_rescan_route_starts_the_engine_workflow_where_the_host_has_one(tmp_path):
    """POST /api/candidates/rescan goes to the host's service and does no work itself; the GET reads the run.

    The service stands in for the Platform API's (server/studio/detection.py). Claude Code · Opus 5.5 · 2026-11-20."""
    from fastapi.testclient import TestClient
    from propria_containerkit.api import create_app

    calls = []

    class Service:
        def start_rescan(self, apply, container_ids, unity):
            calls.append(("start", apply, container_ids, unity))
            return {"state": "started", "workflow_id": "container-studio-candidates-rescan-x", "apply": apply}

        def status(self, workflow_id):
            calls.append(("status", workflow_id))
            return {"workflow_id": workflow_id, "state": "running"}

    ws, old, new = scanned_then_moved(tmp_path)
    try:
        before = uris(ws)
        app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"vault-v1": new})
        app.state.detection_workflow = Service()
        with TestClient(app) as client:
            assert client.post("/api/candidates/rescan", json={}).status_code == 422  # apply has no default
            started = client.post("/api/candidates/rescan", json={"apply": True, "container_ids": ["ctr_a"]})
            assert started.status_code == 202 and started.json()["workflow_id"].startswith("container-studio-")
            assert client.get("/api/candidates/rescan/container-studio-candidates-rescan-x").json()["state"] == "running"
            assert uris(ws) == before  # the route itself wrote nothing
        assert calls == [("start", True, ["ctr_a"], True), ("status", "container-studio-candidates-rescan-x")]
    finally:
        ws.close()


def test_without_temporal_the_rescan_route_runs_the_library_in_the_request(tmp_path, monkeypatch):
    """A host with no detection service (desktop, tests): a dry run in the request writes nothing."""
    from fastapi.testclient import TestClient
    from propria_containerkit.api import create_app

    monkeypatch.setenv("CS_SUPERINDEX_PREFIXES_JSON", json.dumps({"vault-v1": "archive/vault/v1/"}))
    ws, old, new = scanned_then_moved(tmp_path)
    try:
        before = uris(ws)
        app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"vault-v1": new})
        with TestClient(app) as client:
            dry = client.post("/api/candidates/rescan", json={"apply": False, "unity": False})
            assert dry.status_code == 202, dry.text
            assert dry.json()["applied"] is False and dry.json()["containers"][0]["status"] == "would_rescan"
            assert uris(ws) == before
            assert client.get("/api/candidates/rescan/container-studio-candidates-rescan-x").status_code == 404
    finally:
        ws.close()


def test_the_census_and_the_in_process_proposal_never_read_a_provisional_takeout(tmp_path, monkeypatch):
    """An extracted Takeout under a folder not named Takeout… is locked once it is a stored Takeout candidate.

    The census lists only the backup outside it, and proposing the Takeout's folder finds no backup. Claude Code ·
    Opus 5.5 · 2026-11-20 (task smsflow)."""
    from fastapi.testclient import TestClient
    from propria_containerkit.api import create_app

    vault = tmp_path / "archive" / "vault" / "v1"
    inside = vault / "Google Export" / "Drive"
    inside.mkdir(parents=True)
    (vault / "Google Export" / "archive_browser.html").write_text("<html></html>", encoding="utf8")
    (inside / "sms-20240101000000.xml").write_text('<?xml version="1.0"?><smses count="0"></smses>', encoding="utf8")
    phones = vault / "Phones"
    phones.mkdir()
    (phones / "sms-20250101000000.xml").write_text('<?xml version="1.0"?><smses count="0"></smses>', encoding="utf8")
    takeout = discover(LocalStorage(vault / "Google Export"), source_id=location_identity("vault-v1", "Google Export"),
                       root_name="Takeout-2024")
    assert {c.provider for c in takeout.containers} == {"google_takeout"}
    monkeypatch.setenv("CS_SUPERINDEX_PREFIXES_JSON", json.dumps({"vault-v1": "archive/vault/v1/"}))
    ws = SurrealWorkspace(cfg(tmp_path)).connect()
    try:
        ws.save_report(takeout, source_label="vault-v1/Google Export")
        app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"vault-v1": vault},
                         quality_lookup=lambda keys: {})  # files made here: not in Unity
        with TestClient(app) as client:
            assert client.post("/api/sms/sets/census?root_id=vault-v1").status_code == 202
            listed = _wait(client, "/api/sms/sets?root_id=vault-v1", lambda r: r.status_code == 200)
            assert listed.status_code == 200, listed.text
            assert [b["path"] for b in listed.json()["backups"]] == ["Phones/sms-20250101000000.xml"]
            job = client.post("/api/sms/sets/propose", json={"root_id": "vault-v1", "folder": "Google Export/Drive"})
            final = _wait(client, "/api/sms/sets/jobs/" + job.json()["id"], lambda r: r.json()["state"] != "running")
            assert final.json()["state"] == "failed" and "No SMS Backup" in final.json()["error"]
    finally:
        ws.close()


def test_catalog_made_takeout_set_keeps_its_route_finding_and_loses_the_old_prefix(tmp_path):
    """A Takeout set proposed from catalog rows under consignatio/vault/v1/ is rescanned onto archive/vault/v1/."""
    from propria_containerkit.takeout_sets import propose_takeout_set
    from test_takeout_sets import STAMP, scattered_set

    old_prefix = "consignatio/vault/v1/"
    vault = tmp_path / "archive" / "vault" / "v1"
    rows = [{**r, "key": old_prefix + r["key"][len("archive/vault/v1/"):]} for r in scattered_set(vault)]
    report, _ = propose_takeout_set(rows, set_name=f"{STAMP}-1", key_prefix=old_prefix, bucket="salem-data",
                                    opener=lambda rel: open(vault / rel, "rb"), lookup=lambda name: [],
                                    identity="vault:vault-v1#takeout-sets")
    ws = SurrealWorkspace(cfg(tmp_path)).connect()
    try:
        ws.save_report(report, source_label="si:vault-v1 Takeout")
        assert all(u.startswith("b2://salem-data/consignatio/") for u in uris(ws))
        done = rescan_candidates(ws, locations_for(vault), apply=True)
        assert done["totals"]["rescanned"] == 1 and done["containers"][0]["route_findings_carried"] == 1
        assert all(u.startswith("b2://salem-data/archive/vault/v1/") for u in uris(ws))
        codes = [r["code"] for r in ws._query("SELECT code FROM cs_finding;")]
        assert "takeout_set" in codes
        dump = json.dumps(ws._query("SELECT payload FROM cs_occurrence;"))
        assert "consignatio/" not in dump
        assert check_candidate_sources(ws, locations_for(vault))["stale"] == 0
    finally:
        ws.close()


def test_a_large_thread_folder_saves_as_one_package(tmp_path):
    """One Facebook thread folder with 6,000 files is one package; save_report stores all of it (no silent cap).

    HARD RULES (Matt, 2026-11-16 02:05): a thread folder with its media is one package. S5b, Claude Code · Opus 5.5.
    """
    root = tmp_path / "fb"
    thread = root / "messages" / "inbox" / "person_0"
    (thread / "photos").mkdir(parents=True)
    (thread / "message_1.json").write_text("{}")
    for n in range(5999):
        (thread / "photos" / f"{n}.jpg").write_bytes(b"j")
    report = discover(LocalStorage(root), provider="facebook", source_id="vault:test/fb")
    (package,) = report.packages
    assert len(package.members) == 6000
    ws = SurrealWorkspace(cfg(tmp_path)).connect()
    try:
        saved = ws.save_report(report, source_label="test/fb")["saved"]
        assert saved["packages"] == 1
        rows = ws._query("SELECT VALUE count() FROM cs_occurrence WHERE package_id = $p GROUP ALL;", {"p": package.id})
        assert rows == [6000]
    finally:
        ws.close()
