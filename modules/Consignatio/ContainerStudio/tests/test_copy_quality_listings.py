"""Nothing Container Studio shows is a bad copy: folder tree, selection expansion and its saved listing, vault
preview, ``/vault/locate``, stored package trees and previews, and candidate package detail (Matt 2026-11-24 16:05:
"when in fucking Container Studio it should not fucking pull those up").

The excluded set is read from the one registry file (``copy_quality.yaml``); no test writes it down. Unity's quality
lookup is the only stand-in: these files were made here, so Unity holds none of them. The store is a real embedded
SurrealKV store under pytest's ``tmp_path`` (purged with it).
> _Byline: Claude Code · Opus 5.5 · 2026-11-24_
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.engine import discover
from propria_containerkit.quality import copy_quality_policy
from propria_containerkit.sessions import SessionManager
from propria_containerkit.storage import LocalStorage

PREFIX = "pre/"
EXCLUDED = sorted(copy_quality_policy().excluded)
GOOD = "verified_good"
assert GOOD not in EXCLUDED
MATT = {"X-Test-Subject": "matt-uid"}


def bad(i: int) -> str:
    return EXCLUDED[i % len(EXCLUDED)]


# Root-relative path -> Unity copy_quality. "plain.txt" is not in Unity at all (unchecked, kept).
QUALITIES = {"gemini/a.txt": bad(0), "gemini/b.txt": bad(1), "gemini/c.txt": bad(2),
             "mixed/good.txt": GOOD, "mixed/bad.txt": bad(0), "mixed/sub/deep.txt": bad(1),
             "phone/attachments/IMG_2.jpg": bad(0)}


def unity(rows: dict[str, str]):
    """Unity's quality answer for the keys it holds; records every call."""
    calls: list[list[str]] = []

    def lookup(keys):
        calls.append(list(keys))
        return {k: {"key": k, "copy_quality": rows[k[len(PREFIX):]], "quality_basis": "test",
                    "good_copy_sha1": None} for k in keys if k.startswith(PREFIX) and k[len(PREFIX):] in rows}
    lookup.calls = calls
    return lookup


def failing(_keys):
    raise ConnectionError("Workbench search unreachable")


@pytest.fixture
def source(tmp_path) -> Path:
    root = tmp_path / "src"
    for rel in [*QUALITIES, "mixed/plain.txt", "phone/sms-20250101120000.xml", "phone/attachments/IMG_1.jpg"]:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(b"<smses count='0'/>" if rel.endswith(".xml") else b"x")
    return root


def app_for(tmp_path, source, monkeypatch, lookup, prefixes='{"src": "pre/"}', workspace=None):
    monkeypatch.setenv("CS_SUPERINDEX_PREFIXES_JSON", prefixes)
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    from test_candidates_only import cfg
    app = create_app(config=cfg(tmp_path), workspace=workspace, scan_roots={"src": source}, quality_lookup=lookup)

    @app.middleware("http")
    async def subject(request: Request, call_next):
        if request.headers.get("X-Test-Subject"):
            request.state.subject_uid = request.headers["X-Test-Subject"]
        return await call_next(request)
    return app


def names(body) -> set[str]:
    return {e["name"] for e in body["entries"]}


def test_the_tree_hides_bad_copies_and_counts_them(tmp_path, source, monkeypatch):
    client = TestClient(app_for(tmp_path, source, monkeypatch, unity(QUALITIES)))
    all_bad = client.get("/api/tree", params={"root": "src", "path": "gemini"}).json()
    assert all_bad["entries"] == [] and all_bad["count"] == 0
    assert all_bad["excluded_bad_copies"]["excluded"] == 3 and all_bad["excluded_bad_copies"]["checked"] == 3
    mixed = client.get("/api/tree", params={"root": "src", "path": "mixed"}).json()
    assert names(mixed) == {"good.txt", "plain.txt", "sub"}  # a folder is listed; its bad file is hidden inside it
    assert mixed["excluded_bad_copies"]["excluded"] == 1 and mixed["count"] == 3
    inner = client.get("/api/tree", params={"root": "src", "path": "mixed/sub"}).json()
    assert inner["entries"] == [] and inner["excluded_bad_copies"]["excluded"] == 1


def test_a_failed_lookup_lists_nothing(tmp_path, source, monkeypatch):
    client = TestClient(app_for(tmp_path, source, monkeypatch, failing))
    answer = client.get("/api/tree", params={"root": "src", "path": "gemini"})
    assert answer.status_code == 502 and "unreachable" in answer.json()["detail"]
    # The unfiltered listing is cached; a later good lookup still filters it.
    client = TestClient(app_for(tmp_path, source, monkeypatch, unity(QUALITIES)))
    assert client.get("/api/tree", params={"root": "src", "path": "gemini"}).json()["entries"] == []


def test_a_root_without_a_key_prefix_says_quality_was_not_checked(tmp_path, source, monkeypatch):
    lookup = unity(QUALITIES)
    client = TestClient(app_for(tmp_path, source, monkeypatch, lookup, prefixes="{}"))
    body = client.get("/api/tree", params={"root": "src", "path": "gemini"}).json()
    assert len(body["entries"]) == 3 and "not checked" in body["excluded_bad_copies"]["error"]
    assert lookup.calls == []


def test_the_vault_preview_and_locate_refuse_a_bad_copy(tmp_path, source, monkeypatch):
    client = TestClient(app_for(tmp_path, source, monkeypatch, unity(QUALITIES)))
    for route in ("/api/vault/preview", "/api/vault/raw", "/api/vault/tree"):
        refused = client.get(route, params={"root": "src", "path": "mixed/bad.txt"})
        assert refused.status_code == 409 and bad(0) in refused.json()["detail"], route
        assert client.get(route, params={"root": "src", "path": "mixed/good.txt"}).status_code == 200, route
    located = client.get("/api/vault/locate", params={"key": PREFIX + "mixed/bad.txt"})
    assert located.status_code == 409
    assert client.get("/api/vault/locate", params={"key": PREFIX + "mixed/plain.txt"}).status_code == 200


def test_a_selection_never_offers_a_bad_copy(tmp_path, source, monkeypatch):
    client = TestClient(app_for(tmp_path, source, monkeypatch, unity(QUALITIES)))
    expanded = client.post("/api/selections/expand", json={"items": [{"root_id": "src", "path": "mixed"}]}).json()
    assert {Path(f["path"]).name for f in expanded["files"]} == {"good.txt", "plain.txt"}
    assert expanded["file_count"] == 2
    assert expanded["excluded_bad_copies"]["excluded"] == 2
    failed = TestClient(app_for(tmp_path, source, monkeypatch, failing)).post(
        "/api/selections/expand", json={"items": [{"root_id": "src", "path": "mixed"}]})
    assert failed.status_code == 502 and failed.json()["error"]["code"] == "copy_quality_unavailable"


@pytest.fixture
def store(tmp_path):
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    from test_candidates_only import connected
    SessionManager.reset()
    ws = connected(tmp_path)
    yield ws
    ws.close()
    SessionManager.reset()


def test_a_proposed_selection_saves_the_same_files_it_offered(tmp_path, source, monkeypatch, store):
    """The saved listing leaves out what the expansion left out, so the proposal is not refused as incomplete."""
    with TestClient(app_for(tmp_path, source, monkeypatch, unity(QUALITIES), workspace=store)) as client:
        made = client.post("/api/proposals/blocks", headers=MATT, json={"request_key": "copyq-1", "blocks": [
            {"block": "container", "mode": "create", "label": "COPYQ-TEST"},
            {"block": "selection", "items": [{"root_id": "src", "path": "mixed"}], "label": "MIXED"}]})
        assert made.status_code == 202, made.text
        block = client.get(f"/api/proposals/{made.json()['proposal_id']}").json()["blocks"][1]
        assert block["file_count"] == 2
        assert {Path(f["source_path"]).name for f in block["files"]} == {"good.txt", "plain.txt"}
        page = client.get(f"/api/membership/enumerations/{block['enumeration_id']}").json()
        assert page["excluded_bad_copies"]["excluded"] == 2
        assert not any(e["path"].endswith(("bad.txt", "deep.txt")) for e in page["entries"])


def test_stored_members_that_are_bad_copies_are_not_shown(tmp_path, source, monkeypatch, store):
    """A candidate saved before the filter (or by another path) still never shows its bad member."""
    report = discover(LocalStorage(source / "phone"), provider="auto", source_id="vault:src/phone")
    package = next(p for p in report.packages if any("IMG_2" in m.path for m in p.members))
    store.save_report(report, source_label="copyq-test")
    with TestClient(app_for(tmp_path, source, monkeypatch, unity({
            "phone/attachments/IMG_2.jpg": bad(0)}), workspace=store)) as client:
        detail = client.get(f"/api/candidates/candidate_packages/{package.id}").json()
        assert not any("IMG_2" in m["path"] for m in detail["members"])
        assert any("IMG_1" in m["path"] for m in detail["members"])
        assert detail["excluded_bad_copies"]["members_hidden"] == 1
        tree = client.get(f"/api/packages/{package.id}/tree").json()
        assert not any("IMG_2" in e["path"] for e in tree["entries"])
        assert tree["excluded_bad_copies"]["excluded"] == 1
        member = next(m.path for m in package.members if "IMG_2" in m.path)
        refused = client.get(f"/api/packages/{package.id}/raw", params={"path": member})
        assert refused.status_code == 409
        good = next(m.path for m in package.members if "IMG_1" in m.path)
        assert client.get(f"/api/packages/{package.id}/raw", params={"path": good}).status_code == 200


def test_one_page_asks_unity_once(tmp_path, source, monkeypatch):
    """The tree, then a preview and the raw bytes of a file it listed: one Unity lookup (QualityMemo)."""
    lookup = unity(QUALITIES)
    client = TestClient(app_for(tmp_path, source, monkeypatch, lookup))
    assert client.get("/api/tree", params={"root": "src", "path": "mixed"}).status_code == 200
    for route in ("/api/vault/preview", "/api/vault/raw"):
        assert client.get(route, params={"root": "src", "path": "mixed/good.txt"}).status_code == 200
    assert len(lookup.calls) == 1


def test_the_memo_remembers_answers_and_absences_never_failures():
    from propria_containerkit.quality import QualityMemo, copy_quality_policy
    policy = copy_quality_policy()
    now = [0.0]
    answers = {"a": {"copy_quality": bad(0)}}
    calls: list[list[str]] = []
    state = {"fail": True}

    def lookup(keys):
        calls.append(list(keys))
        if state["fail"]:
            raise ConnectionError("down")
        return {k: answers[k] for k in keys if k in answers}

    memo = QualityMemo(lookup, clock=lambda: now[0])
    with pytest.raises(ConnectionError):
        memo(["a", "b"])
    state["fail"] = False
    assert memo(["a", "b"]) == {"a": answers["a"]}  # the failure was not remembered
    assert memo(["b", "a"]) == {"a": answers["a"]} and len(calls) == 2  # "b" is remembered as absent
    now[0] += policy.memo_seconds + 1
    memo(["a"])
    assert len(calls) == 3  # expired after the registry's lookup_memo.seconds


def test_the_kit_reads_one_internal_address_and_never_a_default(monkeypatch):
    from propria_containerkit import catalog
    monkeypatch.delenv(catalog.PLATFORM_API_ENV, raising=False)
    with pytest.raises(RuntimeError, match=catalog.PLATFORM_API_ENV):
        catalog.WorkbenchSearchClient()
    monkeypatch.setenv(catalog.PLATFORM_API_ENV, "http://127.0.0.1:8000/")
    assert catalog.WorkbenchSearchClient().base_url == "http://127.0.0.1:8000"
    made = []
    monkeypatch.setattr(catalog, "_client_factory", None)
    catalog.use_search_client(lambda: made.append(1) or "in-process client")
    assert catalog.search_client() == "in-process client" and made == [1]
