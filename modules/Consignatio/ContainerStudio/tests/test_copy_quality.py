"""Copy quality from Unity in Container Studio (proposal docs/planning/copy-quality-20261123/PROPOSAL.md §4, Matt
2026-11-23): the rescan drops known-bad copies and never picks an intact twin, reassembly ranks by quality instead of
folder names, and the mount scan marks members by key without leaving any out.

Known-bad is exactly scrambled, zero_filled and empty; NULL (unchecked) and scrambled_suspect are never dropped.
> _Byline: Claude Code · Opus 5.5 · 2026-11-24_
"""
from __future__ import annotations

from pathlib import Path

from propria_containerkit.locations import SourceLocations, refind_in_unity
from propria_containerkit.models import Container, DiscoveryReport, InventoryRow, Package, PackageMember
from propria_containerkit.quality import BAD_QUALITY, REFUSE_QUALITY, mark_members
from propria_containerkit.reassembly import quality_rank

SHA = "ab" * 20
TWIN = "cd" * 20


def vault(tmp_path: Path) -> tuple[SourceLocations, int]:
    """A vault root with one file at Elsewhere/a.jpg and its same-name twin at Good/a.jpg; returns (locations, size)."""
    root = tmp_path / "archive" / "vault" / "v1"
    for folder in ("Elsewhere", "Good"):
        (root / folder).mkdir(parents=True)
        (root / folder / "a.jpg").write_bytes(b"x" * 10)
    return SourceLocations(roots={"vault-v1": root.resolve()}, prefixes={"vault-v1": "archive/vault/v1/"}), 10


def copy(key: str, quality: str | None, **extra) -> dict:
    return {"provider": "b2", "bucket": "salem-data", "key": key, "size": 10, "sha1": SHA, "copy_quality": quality,
            "quality_basis": "test basis" if quality else None, "good_copy_sha1": TWIN if quality == "scrambled" else None,
            **extra}


ROW = {"uri": "b2://salem-data/archive/vault/v1/Old/a.jpg", "payload": {"size": 10, "metadata": {"sha1": SHA}}}


def test_the_bad_set_is_exactly_scrambled_zero_filled_and_empty():
    assert BAD_QUALITY == {"scrambled", "zero_filled", "empty"}
    assert REFUSE_QUALITY == {"scrambled", "zero_filled"}


def test_the_finder_reads_items_and_the_intact_twin():
    from propria_containerkit.locations import unity_copies_finder

    class Client:
        def copies_answer(self, sha1=None, md5=None, limit=200, include_bad=False):
            assert include_bad
            return {"items": [{"path": "b2:salem-data/x/a.jpg", "size": 10, "sha1": SHA, "copy_quality": "scrambled"}],
                    "intact_twin": {"sha1": TWIN, "items": [{"path": "b2:salem-data/y/a.jpg", "size": 10,
                                                              "sha1": TWIN, "twin_of": SHA}]}}

    rows = unity_copies_finder(Client())(sha1=SHA)
    assert [(r["key"], r["copy_quality"], r["twin_of"]) for r in rows] == [("x/a.jpg", "scrambled", None),
                                                                           ("y/a.jpg", None, SHA)]


def test_rescan_drops_a_scrambled_copy_names_the_twin_and_never_picks_it(tmp_path):
    loc, _ = vault(tmp_path)

    def finder(sha1=None, md5=None):
        return [{**copy("archive/vault/v1/Good/a.jpg", None, sha1=TWIN), "twin_of": SHA},
                copy("archive/vault/v1/Elsewhere/a.jpg", "scrambled")]

    reason = refind_in_unity(loc, finder, ROW, "Old/a.jpg")
    assert isinstance(reason, str)
    assert "all scrambled (test basis)" in reason and TWIN in reason and "b2:salem-data/archive/vault/v1/Good/a.jpg" in reason


def test_rescan_names_a_twin_the_index_lacks(tmp_path):
    loc, _ = vault(tmp_path)
    reason = refind_in_unity(loc, lambda sha1=None, md5=None: [copy("archive/vault/v1/Elsewhere/a.jpg", "scrambled")],
                             ROW, "Old/a.jpg")
    assert f"intact twin sha1 {TWIN} is not in the index" in reason


def test_rescan_keeps_unchecked_suspect_and_empty_copies(tmp_path):
    loc, _ = vault(tmp_path)
    for quality in (None, "scrambled_suspect", "verified_good", "empty"):
        hit = refind_in_unity(loc, lambda sha1=None, md5=None, q=quality: [copy("archive/vault/v1/Elsewhere/a.jpg", q)],
                              ROW, "Old/a.jpg")
        assert not isinstance(hit, str), (quality, hit)
        assert hit.uri == "b2://salem-data/archive/vault/v1/Elsewhere/a.jpg"


def test_rescan_without_quality_fields_behaves_as_before(tmp_path):
    """An API deployed before 2026-11-24 sends no quality fields: absent means unchecked."""
    loc, _ = vault(tmp_path)
    old = {"provider": "b2", "bucket": "salem-data", "key": "archive/vault/v1/Elsewhere/a.jpg", "size": 10, "sha1": SHA}
    hit = refind_in_unity(loc, lambda sha1=None, md5=None: [old], ROW, "Old/a.jpg")
    assert hit.uri.endswith("Elsewhere/a.jpg")


def test_reassembly_ranks_by_quality_not_by_folder():
    hits = [{"key": "vault/a.jpg", "copy_quality": "zero_filled"},
            {"key": "archive/_quarantine/x/a.jpg", "copy_quality": None},
            {"key": "to_be_deleted/a.jpg", "copy_quality": "verified_good"},
            {"key": "vault/b/a.jpg", "copy_quality": "scrambled_suspect"},
            {"key": "vault/c/a.jpg"}]
    ordered = [h["key"] for h in sorted(hits, key=quality_rank)]
    assert ordered == ["to_be_deleted/a.jpg", "archive/_quarantine/x/a.jpg", "vault/b/a.jpg", "vault/c/a.jpg",
                       "vault/a.jpg"]


def scanned() -> DiscoveryReport:
    """A report as a mount scan leaves it: one container, one package, two whole-file members (paths under the folder)."""
    package = Package(id="p1", container_id="c1", kind="ai_chat", group_key="g", confidence="candidate",
                      members=[PackageMember("b2://salem-data/archive/vault/v1/chat/a.json", "export", "a.json"),
                               PackageMember("b2://salem-data/archive/vault/v1/chat/b.txt", "sidecar", "b.txt")])
    container = Container(id="c1", provider="ai_chat", account_id=None, export_key="e", confidence="candidate",
                          members=["a.json", "b.txt", "loose.bin"])
    inventory = [InventoryRow(uri=f"b2://salem-data/archive/vault/v1/chat/{n}", path=n, size=1)
                 for n in ("a.json", "b.txt", "loose.bin")]
    return DiscoveryReport(containers=[container], packages=[package], inventory=inventory)


def test_mount_scan_marks_members_by_key_and_leaves_none_out():
    report = scanned()
    asked: list[list[str]] = []

    def lookup(keys):
        asked.append(keys)
        return {"archive/vault/v1/chat/b.txt": {"copy_quality": "empty", "quality_basis": "size 0",
                                                "good_copy_sha1": None},
                "archive/vault/v1/chat/loose.bin": {"copy_quality": "zero_filled", "quality_basis": "all-zero hash",
                                                    "good_copy_sha1": None},
                "archive/vault/v1/chat/a.json": {"copy_quality": None, "quality_basis": None, "good_copy_sha1": None}}

    stats = mark_members(report, "archive/vault/v1/chat/", lookup)
    members = report.packages[0].members
    assert asked == [["archive/vault/v1/chat/a.json", "archive/vault/v1/chat/b.txt", "archive/vault/v1/chat/loose.bin"]]
    assert len(members) == 2 and members[0].metadata["copy_quality"] is None
    assert members[1].metadata["copy_quality"] == "empty"
    assert {r.path: r.metadata["copy_quality"] for r in report.inventory} == {
        "a.json": None, "b.txt": "empty", "loose.bin": "zero_filled"}
    assert stats["in_index"] == 3 and stats["by_quality"] == {"unchecked": 1, "empty": 1, "zero_filled": 1}
    finding = [r for r in report.unresolved if r["code"] == "known_bad_copy"]
    assert len(finding) == 1 and finding[0]["container_id"] == "c1"
    assert [m["path"] for m in finding[0]["members"]] == ["b.txt", "loose.bin"]


def test_mount_scan_survives_a_failed_lookup():
    report = scanned()

    def down(keys):
        raise RuntimeError("search module down")

    stats = mark_members(report, "", down)
    assert "search module down" in stats["error"]
    assert not report.unresolved and all(not m.metadata for m in report.packages[0].members)
    assert all(not r.metadata for r in report.inventory)


def test_mount_scan_marks_persist_through_save_report(tmp_path):
    """The marks reach the candidate store: occurrence payloads carry copy_quality and the finding is saved."""
    import pytest

    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    import zipfile

    from propria_containerkit.engine import discover
    from propria_containerkit.sessions import SessionManager
    from propria_containerkit.storage import LocalStorage
    from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

    folder = tmp_path / "vault" / "Phone Records"
    folder.mkdir(parents=True)
    with zipfile.ZipFile(folder / "+19062044529.zip", "w") as z:
        z.writestr("index.html", "<html></html>")
    (folder / "+19062044529.txt").write_text("Conversation", encoding="utf8")
    (folder / "+19062044529.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    report = discover(LocalStorage(folder), source_id="vault:test/Phone Records")
    prefix = "archive/vault/v1/Phone Records/"
    stats = mark_members(report, prefix, lambda keys: {
        k: {"copy_quality": "scrambled" if k.endswith(".pdf") else None, "quality_basis": "test",
            "good_copy_sha1": TWIN if k.endswith(".pdf") else None} for k in keys})
    assert stats["by_quality"].get("scrambled") == 1
    SessionManager.reset()
    data = tmp_path / "db"
    ws = SurrealWorkspace(WorkspaceConfig(url="surrealkv://" + (data / "surrealkv").as_posix(), data_dir=data,
                                          namespace="studio_test", database="workspace")).connect()
    try:
        ws.save_report(report, source_label="vault/Phone Records")
        occurrences = ws._query("SELECT path, payload FROM cs_occurrence;")
        marked = {o["path"]: (o.get("payload") or {}).get("metadata", {}).get("copy_quality") for o in occurrences}
        assert marked.get("+19062044529.pdf") == "scrambled"
        findings = ws._query("SELECT code, payload FROM cs_finding;")
        bad = [f for f in findings if f["code"] == "known_bad_copy"]
        assert len(bad) == 1 and bad[0]["payload"]["members"][0]["good_copy_sha1"] == TWIN
    finally:
        ws.close()
        SessionManager.reset()
