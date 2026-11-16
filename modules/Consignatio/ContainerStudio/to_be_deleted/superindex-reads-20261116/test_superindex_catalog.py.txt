"""Superindex catalog reader: row mapping, prefix bounds and catalog-only proposals (plan C2).

The live read against casebible-pg is proven separately from a tailnet machine; these tests pin
the mapping from Superindex rows to inventory rows and what the catalog scan proposes from them.
"""
from __future__ import annotations

import pytest

from propria_containerkit.catalog import CatalogQuery, MemoryIndex, SuperindexCatalog
from propria_containerkit.engine import discover_from_catalog
from propria_containerkit.inventory import inventory_from_records

PREFIX = "archive/vault/v1/"


def si_row(rel: str, size: int = 10, version: str = "4_zabc") -> dict:
    return {"key": PREFIX + rel, "size": size, "modtime": "2026-01-01 00:00:00+00",
            "sha1": "a" * 40, "md5": "b" * 32, "object_version_id": version}


def test_rows_map_to_relative_paths_pinned_versions_and_catalog_hashes():
    cat = SuperindexCatalog(dsn="postgresql://unused", key_prefix=PREFIX)
    rec = cat.records([si_row("Phone Records/+19062044529.zip", 12952617, "4_zv1")])[0]
    assert rec["path"] == "Phone Records/+19062044529.zip"
    assert rec["uri"] == "b2://salem-data/" + PREFIX + "Phone Records/+19062044529.zip"
    assert rec["version_id"] == "4_zv1" and rec["size"] == 12952617 and rec["sha256"] is None
    assert rec["metadata"]["sha1"] == "a" * 40 and rec["metadata"]["source"] == "superindex"


def test_prefix_bound_is_exact_in_byte_order():
    assert SuperindexCatalog.upper_bound(PREFIX) == "archive/vault/v10"
    with pytest.raises(ValueError):
        SuperindexCatalog(dsn="x", key_prefix="archive/vault/v1")


def test_catalog_scan_proposes_the_phone_container_without_reading_bytes():
    cat = SuperindexCatalog(dsn="postgresql://unused", key_prefix=PREFIX)
    stem = "Phone Records/+19062044529"
    rows = [si_row(stem + ext) for ext in (".zip", ".txt", ".pdf")]
    rows += [si_row(f"{stem} - Jake/attachments/IMG_{n}.PNG") for n in range(3)]
    rows.append(si_row("Phone Records/unrelated-legal.pdf"))
    index = MemoryIndex(inventory_from_records(cat.records(rows)))
    report = discover_from_catalog(index, CatalogQuery(), provider="auto", source_id="superindex:" + PREFIX)
    phone = [c for c in report.containers if c.provider == "phone"]
    assert len(phone) == 1, [c.provider for c in report.containers]
    members = set(phone[0].members)
    assert {stem + ".zip", stem + ".txt", stem + ".pdf"} <= members
    assert "Phone Records/unrelated-legal.pdf" not in members
    assert report.status == "catalog_only_candidates"
# Byline: Claude Code · Opus 5.5 · 2026-11-12 (fixtures follow the B2 prefix rename consignatio/ -> archive/)
