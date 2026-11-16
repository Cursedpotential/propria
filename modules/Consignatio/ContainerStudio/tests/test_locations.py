"""Stale candidate paths (Matt C5, 2026-11-16): locations follow the root configuration, misses fail loudly.

Real-engine tests on a throwaway embedded SurrealKV store under pytest's tmp_path (the pinned SDK). A candidate is
scanned under an "old" vault folder, the folder is then moved, and only the root configuration is changed: the
check finds every saved URI stale but resolvable, the dry-run rescan writes nothing, the applied rescan rewrites
the URIs to the current location, and a file that is gone anywhere fails loudly (check ``ok`` False, CLI exit 3,
rescan blocks that container and leaves its rows).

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
        dry = rescan_candidates(ws, loc)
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


def test_a_missing_source_fails_loudly_and_blocks_the_rescan(tmp_path):
    ws, old, new = scanned_then_moved(tmp_path)
    try:
        gone = tmp_path / "set-aside"
        gone.mkdir()
        (new / "Phone Records" / (STEM + ".pdf")).rename(gone / (STEM + ".pdf"))
        loc = locations_for(new, old)
        check = check_candidate_sources(ws, loc)
        assert check["ok"] is False and check["unresolved"] >= 1
        assert check["unresolved_examples"][0]["path"].endswith(".pdf")
        before = uris(ws)
        result = rescan_candidates(ws, loc, apply=True)
        assert result["totals"]["blocked_unresolved"] == 1 and result["containers"][0]["status"] == "blocked_unresolved"
        assert uris(ws) == before  # a blocked container keeps its rows
    finally:
        ws.close()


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
    assert main(["candidates", "rescan"]) == 3  # dry run, still loud about the blocked container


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
        cid = MembershipStore(ws).create({"request_key": "c1", "label": "Mine"}, actor="owner")["container_id"]
        adopt(ws, cid, package_id)
        before = uris(ws)
        result = rescan_candidates(ws, locations_for(new), apply=True)
        candidate = next(r for r in result["containers"] if r["container_id"] != cid)
        assert candidate["status"] == "skipped_adopted" and result["totals"]["rescanned"] == 0
        assert uris(ws) == before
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
