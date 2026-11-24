"""Copy quality from Unity in Container Studio (proposal docs/planning/copy-quality-20261123/PROPOSAL.md §4, Matt
2026-11-23): the rescan drops known-bad copies and never picks an intact twin, reassembly ranks by quality instead of
folder names, and the mount scan marks members by key without leaving any out.

Known-bad is exactly scrambled, zero_filled and empty; NULL (unchecked) and scrambled_suspect are never dropped.
> _Byline: Claude Code · Opus 5.5 · 2026-11-24_
"""
from __future__ import annotations

from pathlib import Path

from propria_containerkit.engine import discover
from propria_containerkit.locations import SourceLocations, refind_in_unity
from propria_containerkit.quality import BAD_QUALITY, mark_members
from propria_containerkit.reassembly import quality_rank
from propria_containerkit.storage import LocalStorage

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


def test_rescan_keeps_unchecked_and_suspect_copies(tmp_path):
    loc, _ = vault(tmp_path)
    for quality in (None, "scrambled_suspect", "verified_good"):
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


def test_mount_scan_marks_members_by_key_and_leaves_none_out(tmp_path):
    folder = tmp_path / "chat"
    folder.mkdir()
    (folder / "conversations.json").write_text('[{"title": "t", "mapping": {}}]', encoding="utf8")
    (folder / "notes.txt").write_text("", encoding="utf8")
    report = discover(LocalStorage(folder), source_id="vault:test/chat")
    members = [m for p in report.packages for m in p.members]
    assert members, "the detector proposes at least one package"
    before = len(members)
    asked: list[list[str]] = []

    def lookup(keys):
        asked.append(keys)
        return {k: {"copy_quality": "empty", "quality_basis": "size 0", "good_copy_sha1": None}
                for k in keys if k.endswith(members[0].path)}

    stats = mark_members(report, "archive/vault/v1/chat/", lookup)
    assert asked and all(k.startswith("archive/vault/v1/chat/") for k in asked[0])
    assert members[0].metadata["copy_quality"] == "empty"
    assert len([m for p in report.packages for m in p.members]) == before
    assert stats["in_index"] == 1 and stats["by_quality"] == {"empty": 1} and stats["error"] is None
    finding = [r for r in report.unresolved if r["code"] == "known_bad_copy"]
    assert len(finding) == 1 and finding[0]["members"][0]["path"] == members[0].path


def test_mount_scan_survives_a_failed_lookup(tmp_path):
    folder = tmp_path / "chat"
    folder.mkdir()
    (folder / "conversations.json").write_text('[{"title": "t", "mapping": {}}]', encoding="utf8")
    report = discover(LocalStorage(folder), source_id="vault:test/chat2")

    def down(keys):
        raise RuntimeError("search module down")

    stats = mark_members(report, "", down)
    assert "search module down" in stats["error"]
    assert not [r for r in report.unresolved if r["code"] == "known_bad_copy"]
