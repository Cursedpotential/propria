"""The detectors' file list is a directory walk, never a catalog query (Matt 2026-11-16 ~13:09).

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-16 (task nosi)_

Real files in a temp folder stand in for the vault mount; the shared search is a small recording class (no network).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from propria_containerkit.mount_listing import (
    SEARCH_CAP, VaultListing, sms_backup_path, takeout_part_path,
)
from propria_containerkit.sms_sets import census

PREFIX = "archive/vault/v1/"
# These files were made here, so Unity's copy-quality index holds none of them (2026-11-25: no hidden live call).
NOT_IN_UNITY = lambda keys: {}  # noqa: E731
SMS = (b'<?xml version="1.0" encoding="UTF-8" standalone="yes" ?><smses count="3" backup_date="1708000000000" '
       b'backup_set="x"><sms address="+15555550101" body="hi" type="1"/><mms msg_box="2" date="1"><addrs>'
       b'<addr address="+19062044529" type="137"/></addrs></mms></smses>')


class FakeSearch:
    """Records names searches and answers with one canned page of the search module's row shape."""

    def __init__(self, items):
        self.items, self.calls = items, []

    def search(self, query, kind="both", limit=100, scope="file_system"):
        self.calls.append((query, kind, limit, scope))
        return self.items[:limit]


def build(vault: Path) -> None:
    (vault / "Phone Records").mkdir(parents=True)
    (vault / "Phone Records" / "sms-20250218101010.xml").write_bytes(SMS)
    (vault / "Phone Records" / "attachments").mkdir()
    (vault / "Phone Records" / "attachments" / "p.jpg").write_bytes(b"jpg")
    (vault / "Elsewhere" / "attachments").mkdir(parents=True)
    (vault / "Elsewhere" / "attachments" / "x.jpg").write_bytes(b"jpg")
    (vault / "Phone Records" / "attachments" / "a" / "attachments").mkdir(parents=True)
    (vault / "Phone Records" / "attachments" / "a" / "attachments" / "n.jpg").write_bytes(b"jpg")
    (vault / "Takeout" / "Drive").mkdir(parents=True)
    (vault / "Takeout" / "Drive" / "sms-20240101000000.xml").write_bytes(SMS)
    (vault / "Phone Records" / "sms-20250218101010.xml-drive-comments.html").write_text("<p>c</p>")
    (vault / "Phone Records" / "sms.js").write_text("x")
    (vault / "Phone Records" / "sms_bubble.css").write_text("x")
    (vault / "Phone Records" / "notes.txt").write_text("not an sms backup")
    (vault / "takeout-20250604T201016Z-1-001.zip").write_bytes(b"zip")


def test_name_patterns_cover_backups_and_resources():
    for path in ("a/sms-20250218101010.xml", "calls-20250218101010-01.xml",
                 "a/sms.js", "sms_themes.xsl", "a/sms_bc.css"):
        assert sms_backup_path(path), path
    # There is no .derived/ folder (Matt 2026-11-17 05:49); attachments/ is matched beside a backup by sms_backups().
    # A Drive comments export is not listed: those files are undecided (docs/OWNER-RULES.md:256; Claude
    # Code · Fable 5.2 · 2026-11-19).
    for path in ("a/notes.txt", "a/sms-1.xml", "a/smsx.js", "a/messages.xml", "a/sms-20250218101010.xml.derived/x.json",
                 "a/sms-20250218101010.xml-drive-comments.html"):
        assert not sms_backup_path(path), path
    assert takeout_part_path("x/Takeout-2025-001.zip") and not takeout_part_path("x/mytakeout-1.zip")


def test_rows_keep_b2_keys_and_carry_no_hashes_or_versions(tmp_path):
    build(tmp_path)
    listing = VaultListing(tmp_path, key_prefix=PREFIX, quality=NOT_IN_UNITY)
    rows = listing.sms_backups()
    keys = [r["key"] for r in rows]
    assert PREFIX + "Phone Records/sms-20250218101010.xml" in keys
    # The backup's one dependent folder comes with it; an attachments/ folder with no backup beside it does not.
    assert PREFIX + "Phone Records/attachments/p.jpg" in keys and PREFIX + "Elsewhere/attachments/x.jpg" not in keys
    # A nested folder inside attachments/ stays with it; nothing is pulled out of an extracted Takeout.
    assert PREFIX + "Phone Records/attachments/a/attachments/n.jpg" in keys
    assert not any("/Takeout/" in k for k in keys)
    assert PREFIX + "Phone Records/sms.js" in keys and PREFIX + "Phone Records/notes.txt" not in keys
    assert PREFIX + "Phone Records/sms-20250218101010.xml-drive-comments.html" not in keys
    assert all(r["sha1"] is None and r["md5"] is None and r["object_version_id"] is None for r in rows)
    assert [r["key"] for r in listing.takeout_parts()] == [PREFIX + "takeout-20250604T201016Z-1-001.zip"]
    record = listing.records(rows[:1])[0]
    assert record["uri"] == "b2://salem-data/" + rows[0]["key"] and record["metadata"]["source"] == "mount_scan"
    assert len(listing.scan()) == 10  # every file, for the reassembly routes


def test_listing_refuses_a_partial_answer(tmp_path):
    build(tmp_path)
    with pytest.raises(RuntimeError):
        VaultListing(tmp_path, key_prefix=PREFIX, quality=NOT_IN_UNITY).rows(limit=2)
    with pytest.raises(ValueError):
        VaultListing(tmp_path, key_prefix="archive/vault/v1")


def test_a_symlinked_file_is_not_listed(tmp_path):
    build(tmp_path)
    try:
        (tmp_path / "sms-20990101000000.xml").symlink_to(tmp_path / "Phone Records" / "sms-20250218101010.xml")
    except OSError:
        pytest.skip("symlinks not available")
    assert PREFIX + "sms-20990101000000.xml" not in [r["key"] for r in VaultListing(tmp_path, key_prefix=PREFIX, quality=NOT_IN_UNITY).rows()]


def test_census_reads_message_count_and_backup_date_from_the_root_element_only(tmp_path):
    build(tmp_path)
    listing = VaultListing(tmp_path, key_prefix=PREFIX, quality=NOT_IN_UNITY)
    rows = listing.sms_backups()
    reads: dict = {}
    result = census(rows, key_prefix=PREFIX, opener=lambda rel: open(tmp_path / rel, "rb"), reads=reads)
    (backup,) = result["files"]
    # No record is read, so the owner number stays unknown; the backup is grouped by its folder.
    assert backup["owner"] is None and backup["group"] == "Phone Records"
    assert backup["message_count"] == 3 and backup["backup_date"] == "1708000000000"
    assert result["groups"]["Phone Records"]["messages"] == 3
    # The read cache is keyed (key, size, modtime): a mount gives no hash or B2 version to key on.
    xml = next(r for r in rows if r["key"].endswith("sms-20250218101010.xml"))
    assert list(reads) == [(PREFIX + "Phone Records/sms-20250218101010.xml", backup["size"], xml["modtime"])]


def test_lookup_elsewhere_uses_the_shared_search_and_reports_the_cap(tmp_path):
    items = [{"path": f"b2:salem-data/archive/other/takeout-X-1-00{n}.zip", "size": n, "sha1": "a" * 40}
             for n in range(1, 4)]
    items.append({"path": "b2:salem-data/archive/other/readme.txt", "size": 1, "sha1": None})
    search = FakeSearch(items)
    listing = VaultListing(tmp_path, key_prefix=PREFIX, search=search)
    parts = listing.find_name_prefix("takeout-X-1-")
    assert [p["key"] for p in parts] == [f"archive/other/takeout-X-1-00{n}.zip" for n in (1, 2, 3)]
    assert search.calls == [("takeout-X-1-", "names", SEARCH_CAP, "file_system")]
    assert [h["key"] for h in listing.find_name("README.TXT")] == ["archive/other/readme.txt"]
    with pytest.raises(ValueError):
        listing.find_name("a/b")
