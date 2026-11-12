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
                        "version_id": "v-" + rel, "metadata": {"source": "superindex"}})
    return inventory_from_records(records)


def test_reassembly_links_what_the_index_expects_and_reports_the_rest(tmp_path):
    root = split_phone_set(tmp_path)
    elsewhere = {"img_7199.png": [{"key": "archive/casevault/SourceCorpus/_Incoming/+19062044529 - Jake/attachments/IMG_7199.PNG",
                                   "size": 870080, "object_version_id": "4_zv", "sha1": "c" * 40}]}
    asked: list[str] = []

    def lookup(name):
        asked.append(name)
        return elsewhere.get(name.lower(), [])

    report, stats = reassemble(rows_for(root), opener=lambda p: open(root / p, "rb"), lookup=lookup,
                               scope="superindex:v1/Phone Records/")
    found = [r for r in report.relationships if r["type"] == "FOUND_ELSEWHERE_CANDIDATE"]
    assert [r["name"] for r in found] == ["IMG_7199.PNG"]
    assert found[0]["candidates"][0]["key"].endswith("/attachments/IMG_7199.PNG")
    assert found[0]["confidence"] == "candidate"
    missing = sorted(u["name"] for u in report.unresolved if u.get("code") == "expected_not_found")
    assert missing == ["IMG_7200.PNG", "IMG_7201.PNG"]
    assert all(u["searched"] == "whole bucket, Superindex listing" for u in report.unresolved if u.get("code") == "expected_not_found")
    assert sorted(asked) == ["IMG_7199.PNG", "IMG_7200.PNG", "IMG_7201.PNG"]
    # Only the container's own index files were read, never the whole scope.
    assert stats["objects_read"] <= 3 and stats["expected_found_elsewhere"] == 1 and stats["expected_not_found"] == 2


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
