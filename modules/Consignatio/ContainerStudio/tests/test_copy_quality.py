"""Bad copies stay out of Container Studio; one good copy is used (Matt 2026-11-24 16:05, docs/OWNER-RULES.md).

The excluded set is read from the one registry file (``modules/Probata/probata/registry/copy_quality.yaml``); no
test writes it down. Scans hide excluded files before detection, the rescan re-find never picks one and resolves to
the intact twin when one sits under a root, reassembly ranks by quality instead of folder names, and the scan marks
what remains. Unchecked (None) and flagged (scrambled_suspect) copies are never excluded.
> _Byline: Claude Code · Opus 5.5 · 2026-11-24_
"""
from __future__ import annotations

from pathlib import Path

import pytest

from propria_containerkit.locations import SourceLocations, refind_in_unity, unity_copies_finder
from propria_containerkit.models import Container, DiscoveryReport, InventoryRow, Package, PackageMember
from propria_containerkit.quality import ENV, copy_quality_policy, filter_storage, mark_members
from propria_containerkit.reassembly import quality_rank
from propria_containerkit.storage import LocalStorage

SHA = "ab" * 20
TWIN = "cd" * 20
POLICY = copy_quality_policy()
EXCLUDED = sorted(POLICY.excluded)
SCRAMBLED = "scrambled" if "scrambled" in POLICY.excluded else EXCLUDED[0]


def vault(tmp_path: Path) -> SourceLocations:
    """A vault root with Elsewhere/a.jpg and its same-name twin Good/a.jpg (10 bytes each)."""
    root = tmp_path / "archive" / "vault" / "v1"
    for folder in ("Elsewhere", "Good"):
        (root / folder).mkdir(parents=True)
        (root / folder / "a.jpg").write_bytes(b"x" * 10)
    return SourceLocations(roots={"vault-v1": root.resolve()}, prefixes={"vault-v1": "archive/vault/v1/"})


def copy(key: str, quality: str | None, **extra) -> dict:
    return {"provider": "b2", "bucket": "salem-data", "key": key, "size": 10, "sha1": SHA, "copy_quality": quality,
            "quality_basis": "test basis" if quality else None, "good_copy_sha1": TWIN if quality == SCRAMBLED else None,
            **extra}


ROW = {"uri": "b2://salem-data/archive/vault/v1/Old/a.jpg", "payload": {"size": 10, "metadata": {"sha1": SHA}}}


def test_the_policy_comes_from_the_registry_and_fails_loudly_without_it(tmp_path):
    assert {"scrambled", "zero_filled", "empty"} <= POLICY.excluded  # Matt 2026-11-24 16:05
    assert "scrambled_suspect" in POLICY.flagged and not POLICY.is_excluded("scrambled_suspect")
    assert not POLICY.is_excluded(None)
    with pytest.raises(RuntimeError, match="cannot be read"):
        copy_quality_policy({ENV: str(tmp_path / "missing.yaml")})
    other = tmp_path / "copy_quality.yaml"
    other.write_text("copy_quality:\n  excluded: [empty]\n  flagged: []\n", encoding="utf8")
    with pytest.raises(RuntimeError, match="lookup_memo"):  # the memo's limits are read from the registry too
        copy_quality_policy({ENV: str(other)})
    other.write_text("copy_quality:\n  excluded: [empty]\n  flagged: []\n  lookup_memo: {seconds: 5, max_keys: 9}\n",
                     encoding="utf8")
    read = copy_quality_policy({ENV: str(other)})
    assert read.excluded == {"empty"} and (read.memo_seconds, read.memo_max_keys) == (5.0, 9)


def test_the_finder_reads_items_and_the_intact_twin():
    class Client:
        def copies_answer(self, sha1=None, md5=None, limit=200, include_bad=False):
            assert include_bad
            return {"items": [{"path": "b2:salem-data/x/a.jpg", "size": 10, "sha1": SHA, "copy_quality": SCRAMBLED}],
                    "intact_twin": {"sha1": TWIN, "items": [{"path": "b2:salem-data/y/a.jpg", "size": 10,
                                                              "sha1": TWIN, "twin_of": SHA}]}}

    rows = unity_copies_finder(Client())(sha1=SHA)
    assert [(r["key"], r["copy_quality"], r["twin_of"]) for r in rows] == [("x/a.jpg", SCRAMBLED, None),
                                                                           ("y/a.jpg", None, SHA)]


def test_rescan_never_picks_a_bad_copy_and_uses_the_intact_twin(tmp_path):
    loc = vault(tmp_path)

    def finder(sha1=None, md5=None):
        return [{**copy("archive/vault/v1/Good/a.jpg", None, sha1=TWIN), "twin_of": SHA},
                copy("archive/vault/v1/Elsewhere/a.jpg", SCRAMBLED)]

    hit = refind_in_unity(loc, finder, ROW, "Old/a.jpg")
    assert not isinstance(hit, str), hit
    assert hit.basis == "unity_intact_twin" and hit.uri == "b2://salem-data/archive/vault/v1/Good/a.jpg"


@pytest.mark.parametrize("quality", EXCLUDED)
def test_rescan_without_a_twin_refuses_every_excluded_quality(tmp_path, quality):
    loc = vault(tmp_path)
    reason = refind_in_unity(loc, lambda sha1=None, md5=None: [copy("archive/vault/v1/Elsewhere/a.jpg", quality)],
                             ROW, "Old/a.jpg")
    assert isinstance(reason, str) and quality.replace("_", "-") in reason


def test_rescan_keeps_unchecked_and_flagged_copies(tmp_path):
    loc = vault(tmp_path)
    for quality in (None, *sorted(POLICY.flagged), "verified_good"):
        hit = refind_in_unity(loc, lambda sha1=None, md5=None, q=quality: [copy("archive/vault/v1/Elsewhere/a.jpg", q)],
                              ROW, "Old/a.jpg")
        assert not isinstance(hit, str), (quality, hit)
        assert hit.uri == "b2://salem-data/archive/vault/v1/Elsewhere/a.jpg"


def test_rescan_without_quality_fields_behaves_as_before(tmp_path):
    """An API deployed before 2026-11-24 sends no quality fields: absent means unchecked."""
    loc = vault(tmp_path)
    old = {"provider": "b2", "bucket": "salem-data", "key": "archive/vault/v1/Elsewhere/a.jpg", "size": 10, "sha1": SHA}
    hit = refind_in_unity(loc, lambda sha1=None, md5=None: [old], ROW, "Old/a.jpg")
    assert hit.uri.endswith("Elsewhere/a.jpg")


def test_reassembly_ranks_by_quality_not_by_folder():
    hits = [{"key": "vault/a.jpg", "copy_quality": None},
            {"key": "archive/_quarantine/x/a.jpg", "copy_quality": "verified_good"},
            {"key": "to_be_deleted/a.jpg"}]
    assert [h["key"] for h in sorted(hits, key=quality_rank)] == [
        "archive/_quarantine/x/a.jpg", "vault/a.jpg", "to_be_deleted/a.jpg"]


def test_a_folder_scan_never_sees_an_excluded_file(tmp_path):
    folder = tmp_path / "chat"
    folder.mkdir()
    for name in ("good.json", "zero.bin", "empty.txt", "suspect.p7s"):
        (folder / name).write_bytes(b"x")
    marks = {"good.json": None, "zero.bin": EXCLUDED[0], "empty.txt": EXCLUDED[-1],
             "suspect.p7s": sorted(POLICY.flagged)[0]}

    def lookup(keys):
        return {k: {"copy_quality": marks[k.rsplit("/", 1)[1]], "quality_basis": "t", "good_copy_sha1": None}
                for k in keys}

    storage, summary = filter_storage(LocalStorage(folder), "archive/chat/", lookup)
    listed = sorted(info.key for info in storage.list(""))
    assert listed == ["good.json", "suspect.p7s"]
    assert storage.stat("zero.bin") is None
    with pytest.raises(FileNotFoundError):
        storage.open("empty.txt")
    assert summary["checked"] == 4 and summary["excluded"] == 2 and "paths" not in summary


def test_a_failed_lookup_stops_the_scan():
    with pytest.raises(RuntimeError, match="down"):
        filter_storage(LocalStorage(Path(__file__).parent), "", lambda keys: (_ for _ in ()).throw(RuntimeError("down")))


def test_the_mount_listing_leaves_excluded_files_out(tmp_path):
    from propria_containerkit.mount_listing import VaultListing

    (tmp_path / "a.json").write_text("{}", encoding="utf8")
    (tmp_path / "b.bin").write_bytes(b"\0")

    class Search:
        def quality(self, keys, bucket="salem-data"):
            return {k: {"copy_quality": EXCLUDED[0] if k.endswith("b.bin") else None, "quality_basis": None,
                        "good_copy_sha1": None} for k in keys}

        def search(self, words, kind, limit, scope):
            return [{"path": "b2:salem-data/x/a.json", "copy_quality": None},
                    {"path": "b2:salem-data/y/a.json", "copy_quality": EXCLUDED[0]}]

    listing = VaultListing(tmp_path, key_prefix="v/", search=Search())
    assert [r["key"] for r in listing.rows()] == ["v/a.json"]
    assert listing.excluded["excluded"] == 1
    assert [r["key"] for r in listing.find_name("a.json")] == ["x/a.json"]


def scanned() -> DiscoveryReport:
    package = Package(id="p1", container_id="c1", kind="ai_chat", group_key="g", confidence="candidate",
                      members=[PackageMember("b2://salem-data/archive/vault/v1/chat/a.json", "export", "a.json")])
    container = Container(id="c1", provider="ai_chat", account_id=None, export_key="e", confidence="candidate",
                          members=["a.json", "loose.p7s"])
    inventory = [InventoryRow(uri=f"b2://salem-data/archive/vault/v1/chat/{n}", path=n, size=1)
                 for n in ("a.json", "loose.p7s")]
    return DiscoveryReport(containers=[container], packages=[package], inventory=inventory)


def test_the_scan_marks_what_remains():
    report = scanned()
    stats = mark_members(report, "archive/vault/v1/chat/", lambda keys: {
        "archive/vault/v1/chat/a.json": {"copy_quality": "verified_good", "quality_basis": "t", "good_copy_sha1": None},
        "archive/vault/v1/chat/loose.p7s": {"copy_quality": "scrambled_suspect", "quality_basis": "t",
                                            "good_copy_sha1": None}})
    assert report.packages[0].members[0].metadata["copy_quality"] == "verified_good"
    assert {r.path: r.metadata["copy_quality"] for r in report.inventory} == {
        "a.json": "verified_good", "loose.p7s": "scrambled_suspect"}
    assert stats["in_index"] == 2 and not report.unresolved


def test_marks_survive_a_failed_lookup():
    report = scanned()
    stats = mark_members(report, "", lambda keys: (_ for _ in ()).throw(RuntimeError("search module down")))
    assert "search module down" in stats["error"]
    assert all(not r.metadata for r in report.inventory)


def test_rescan_drops_an_excluded_member_and_uses_its_twin(tmp_path):
    """Live-shaped: a phone folder saved as a candidate, then rescanned with one member zero-filled and one scrambled
    with its intact twin under the root. Real embedded SurrealKV store, as test_locations.py."""
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    import zipfile

    from propria_containerkit.api import location_identity
    from propria_containerkit.engine import discover
    from propria_containerkit.locations import rescan_candidates
    from propria_containerkit.sessions import SessionManager
    from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig

    root = tmp_path / "archive" / "vault" / "v1"
    folder = root / "Phone Records"
    folder.mkdir(parents=True)
    stem = "+19062044529"
    with zipfile.ZipFile(folder / f"{stem}.zip", "w") as z:
        z.writestr("index.html", "<html></html>")
    (folder / f"{stem}.txt").write_text("Conversation", encoding="utf8")
    (folder / f"{stem}.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    (root / "Good").mkdir()
    (root / "Good" / f"{stem}.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    report = discover(LocalStorage(folder), source_id=location_identity("vault-v1", "Phone Records"))
    SessionManager.reset()
    data = tmp_path / "db"
    ws = SurrealWorkspace(WorkspaceConfig(url="surrealkv://" + (data / "surrealkv").as_posix(), data_dir=data,
                                          namespace="studio_test", database="workspace")).connect()
    try:
        ws.save_report(report, source_label="vault-v1/Phone Records")
        loc = SourceLocations(roots={"vault-v1": root.resolve()}, prefixes={"vault-v1": "archive/vault/v1/"})
        prefix = "archive/vault/v1/Phone Records/"

        def quality(keys, bucket="salem-data"):
            out = {}
            for k in keys:
                if k == prefix + f"{stem}.txt":
                    out[k] = {"copy_quality": "zero_filled", "quality_basis": "t", "good_copy_sha1": None}
                elif k == prefix + f"{stem}.pdf":
                    out[k] = {"copy_quality": SCRAMBLED, "quality_basis": "t", "good_copy_sha1": TWIN}
            return out

        def finder(sha1=None, md5=None):
            assert sha1 == TWIN
            return [{"provider": "b2", "bucket": "salem-data", "key": f"archive/vault/v1/Good/{stem}.pdf",
                     "size": 15, "sha1": TWIN}]

        result = rescan_candidates(ws, loc, apply=True, finder=finder, quality=quality)
        row = next(r for r in result["containers"] if r.get("status") == "rescanned")
        assert row["excluded_bad_copies"] == 1 and row["replaced_by_intact_twin"] == 1
        uris = {o["path"]: o["uri"] for o in ws._query("SELECT path, uri FROM cs_occurrence;")}
        assert f"{stem}.txt" not in uris
        from urllib.parse import unquote

        assert unquote(uris[f"{stem}.pdf"]).endswith(f"archive/vault/v1/Good/{stem}.pdf")
    finally:
        ws.close()
        SessionManager.reset()
