"""Reassembly over catalog rows: own-index confirmation, bucket-wide lookup, honest not-found (plan C2 §2a)."""
from __future__ import annotations

import zipfile
from pathlib import Path

from propria_containerkit.inventory import inventory_from_records
from propria_containerkit.reassembly import CatalogStorage, reassemble

STEM = "+19062044529"


def split_phone_set(root: Path) -> Path:
    """A phone set whose attachments were split off: the TXT names three, the ZIP holds none."""
    d = root / "Phone Records"
    d.mkdir()
    with zipfile.ZipFile(d / (STEM + ".zip"), "w") as z:
        z.writestr("index.html", "<html></html>")
    names = ["IMG_7199.PNG", "IMG_7200.PNG", "IMG_7201.PNG"]
    (d / (STEM + ".txt")).write_text("Conversation\n[Attachment(s): " + ", ".join(names) + "]", encoding="utf8")
    (d / (STEM + ".pdf")).write_bytes(b"%PDF-1.4\n%%EOF\n")
    return root


def rows_for(root: Path) -> list:
    records = []
    for f in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = f.relative_to(root).as_posix()
        records.append({"uri": "b2://salem-data/v1/" + rel, "path": rel, "size": f.stat().st_size,
                        "version_id": "v-" + rel, "metadata": {"source": "mount_scan"}})
    return inventory_from_records(records)


def test_reassembly_no_longer_reads_the_transcript_for_names(tmp_path):
    """HARD RULE (Matt, 2026-11-16): the phone detector never reads the TXT body, so it names no expected attachments
    and reassembly looks nothing up for this set; only the ZIP's central directory is read. Rewritten from the
    2026-11-12 FOUND_ELSEWHERE test by Claude Code · Opus 5.5 · 2026-11-16 (task S5). Lookups by name now belong to
    processing, after Matt adopts the package."""
    root = split_phone_set(tmp_path)
    asked: list[str] = []

    def lookup(name):
        asked.append(name)
        return []

    report, stats = reassemble(rows_for(root), opener=lambda p: open(root / p, "rb"), lookup=lookup,
                               scope="vault-scan:v1/Phone Records/")
    assert asked == [] and not [r for r in report.relationships if r["type"] == "FOUND_ELSEWHERE_CANDIDATE"]
    assert len(report.packages) == 1 and len(report.packages[0].members) == 3
    assert stats["objects_read"] == 1 and stats["expected_not_found"] == 0


def test_catalog_storage_lists_from_rows_and_refuses_writes(tmp_path):
    root = split_phone_set(tmp_path)
    store = CatalogStorage(rows_for(root), lambda p: open(root / p, "rb"), identity="t")
    assert [o.key for o in store.list("Phone Records/")][0] == "Phone Records/" + STEM + ".pdf"
    assert store.stat("Phone Records/" + STEM + ".zip").version_id == "v-Phone Records/" + STEM + ".zip"
    assert store.opened == []
    try:
        store.write("x", None, 0)
    except PermissionError:
        pass
    else:
        raise AssertionError("write must be refused")
# Byline: Claude Code · Opus 5.5 · 2026-11-12 (fixtures follow the B2 prefix rename consignatio/ -> archive/)
