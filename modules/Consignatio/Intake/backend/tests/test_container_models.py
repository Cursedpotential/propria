"""Container naming, roots, declarations, the tar reader and the entry-to-file mapping."""

from __future__ import annotations

import gzip
import io
import os
import tarfile
import zlib

import pytest
from pydantic import ValidationError

from casebible_index.investigation import container_catalog as catalog
from casebible_index.investigation.container_inventory import (
    TarFormatError,
    TarStreamReader,
    map_entries,
)
from casebible_index.investigation.container_models import (
    CreatePackageBody,
    clean_path,
    configured_roots,
    container_base,
    container_uuid,
    is_manifest_key,
    manifest_keys,
    package_uuid,
)
from casebible_index.investigation.unit_models import UnitDeclaration


def test_manifest_names_follow_adr_0101_section_4():
    keys = manifest_keys(container_base("a/Export.zip"))
    assert keys.container == "a/Export.propria.json"
    assert keys.package("Chats: 2020/21") == "a/Export.packages/Chats-2020-21.propria.json"
    assert container_base("a/Export.tar.gz") == container_base("a/Export") == "a/Export"
    assert container_base("a/Export.tgz") == "a/Export"


def test_only_propria_manifest_names_are_writable():
    assert is_manifest_key("a/Export.propria.json") and is_manifest_key(
        "a/Export.packages/x.propria.json"
    )
    for bad in ("a/Export.zip", "a/.propria.json", "a/x.json", "a/../x.propria.json"):
        assert not is_manifest_key(bad)


def test_paths_cannot_leave_the_root():
    assert clean_path("a/b/") == "a/b"
    for bad in ("", "/a", "a/../b", "a//b", "a\\b", "a/./b", "a\x00b"):
        with pytest.raises(ValueError):
            clean_path(bad)


def test_container_ids_are_stable_per_matter_root_and_base_whoever_marks():
    one = container_uuid("m", "b2-vault", "a/Export")
    assert one == container_uuid("m", "b2-vault", "a/Export")
    assert (
        len(
            {
                one,
                container_uuid("m2", "b2-vault", "a/Export"),
                container_uuid("m", "b2-other", "a/Export"),
                container_uuid("m", "b2-vault", "a/Other"),
            }
        )
        == 4
    )
    assert package_uuid("o", "m", one, "k1") != package_uuid("o", "m", one, "k2")


def test_roots_default_to_the_owner_b2_root_and_drop_retired_r2():
    assert list(configured_roots("")) == ["b2-vault"]
    roots = configured_roots(
        '[{"id":"v","label":"V","url":"b2://bk/pre/"},{"id":"old","label":"R2","url":"r2://x/"}]'
    )
    assert (
        list(roots) == ["v"]
        and roots["v"].key("a") == "pre/a"
        and roots["v"].uri("a") == "b2://bk/pre/a"
    )
    with pytest.raises(ValueError):
        configured_roots('[{"id":"v","label":"V","url":"b2://bk/pre"}]')


def test_package_body_has_no_member_count_cap_only_a_byte_bound():
    body = CreatePackageBody(
        name="n", request_key="k", members=[{"path": f"a/{i}"} for i in range(5000)]
    )
    assert len(body.members) == 5000
    with pytest.raises(ValidationError):
        CreatePackageBody(name="n", request_key="k", members=[])


def base_declaration(**more):
    return {
        "unit_slug": "s",
        "boundary": "atomic-package",
        "category": "unknown",
        "content_version": "v",
        "member_revision": 1,
        "source_root": "b2://bk/pre/a/",
        **more,
    }


def test_a_container_package_references_members_and_is_not_capped_at_2000():
    package = UnitDeclaration.model_validate(
        base_declaration(container_id="c", member_count=250_000)
    )
    assert package.members == [] and package.member_count == 250_000
    for bad in (
        {"container_id": "c"},
        {
            "container_id": "c",
            "member_count": 1,
            "members": [{"member_id": "m", "native_path": "x"}],
        },
        {"member_count": 3},
        {},
    ):
        with pytest.raises(ValidationError):
            UnitDeclaration.model_validate(base_declaration(**bad))


def test_a_direct_declaration_has_no_member_count_cap_but_needs_one_member():
    members = [{"member_id": str(i), "native_path": f"f{i}", "source": None} for i in range(2001)]
    root = {"source_root": "b2://bk/pre/a/"}
    assert UnitDeclaration.model_validate(base_declaration(**root, members=members))
    with pytest.raises(ValidationError):
        UnitDeclaration.model_validate(base_declaration(**root, members=[]))


def tar_bytes(files: dict[str, bytes], fmt=tarfile.PAX_FORMAT) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=fmt) as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
        folder = tarfile.TarInfo("folder")
        folder.type = tarfile.DIRTYPE
        archive.addfile(folder)
    return out.getvalue()


@pytest.mark.parametrize("compressed", [False, True])
@pytest.mark.parametrize("fmt", [tarfile.PAX_FORMAT, tarfile.GNU_FORMAT, tarfile.USTAR_FORMAT])
def test_tar_reader_streams_entries_with_crc_in_odd_sized_windows(compressed, fmt):
    files = {"a/b.txt": b"hello", "é/ü.txt": b"", "big.bin": os.urandom(70_000)}
    if fmt != tarfile.USTAR_FORMAT:
        files["d/" + "n" * 140 + "/long-name.bin"] = os.urandom(900)
    blob = tar_bytes(files, fmt)
    blob = gzip.compress(blob) if compressed else blob
    reader, found = TarStreamReader(compressed), []
    for start in range(0, len(blob), 997):
        found += reader.feed(blob[start : start + 997])
    reader.finish()
    assert {e["path"]: (e["size"], e["crc32"]) for e in found} == {
        name: (len(data), zlib.crc32(data)) for name, data in files.items()
    }
    assert reader.skipped == 1


def test_tar_reader_rejects_corruption_and_truncation():
    blob = tar_bytes({"a": b"x" * 2000})
    damaged = bytearray(blob)
    damaged[10] ^= 0xFF
    with pytest.raises(TarFormatError):
        TarStreamReader(False).feed(bytes(damaged))
    reader = TarStreamReader(False)
    reader.feed(blob[:1200])
    with pytest.raises(TarFormatError):
        reader.finish()
    reader = TarStreamReader(True)
    reader.feed(gzip.compress(blob)[:-20])
    with pytest.raises(TarFormatError):
        reader.finish()


def entry(path, size):
    return {"path": path, "size": size, "crc32": 1}


def test_mapping_names_size_mismatches_missing_files_and_extra_files():
    results, flags = map_entries(
        [entry("a.txt", 1), entry("d/b.txt", 2), entry("gone.txt", 3), entry("a.txt", 1)],
        {"a.txt": 1, "d/b.txt": 9, "extra.txt": 4},
    )
    assert [r["mismatch"] for r in results] == [
        None,
        "size_mismatch",
        "entry_not_extracted",
        "duplicate_entry",
    ]
    assert flags["a.txt"]["archive_entry"] == "a.txt" and flags["a.txt"]["mismatch"] is None
    assert (
        flags["d/b.txt"]["mismatch"] == "size_mismatch"
        and "9 bytes" in flags["d/b.txt"]["mismatch_detail"]
    )
    assert flags["extra.txt"] == {
        "archive_entry": None,
        "mismatch": "extracted_not_in_archive",
        "mismatch_detail": "no archive entry maps to this file",
    }


def test_mapping_tolerates_one_wrapping_top_folder():
    results, flags = map_entries(
        [entry("Export/a.txt", 1), entry("Export/b/c.txt", 2)], {"a.txt": 1, "b/c.txt": 2}
    )
    assert all(r["mismatch"] is None and r["extracted_as"] for r in results)
    assert flags["b/c.txt"]["archive_entry"] == "Export/b/c.txt"


def test_overlap_rule_refuses_nesting_both_ways_but_allows_a_refresh_and_siblings():
    rows = [{"container_id": "c1", "base": "a/Export", "label": "Export"}]
    assert catalog.overlapping(rows, "a/Export", "c1") == []
    assert catalog.overlapping(rows, "a/Export2", "c2") == []
    assert catalog.overlapping(rows, "a/Export/sub", "c2")
    assert catalog.overlapping(rows, "a", "c2")


def test_member_merge_pins_at_marking_and_flags_later_change():
    listed = {"path": "p", "size": 5, "version_id": "v2", "etag": "e2", "last_modified": "t"}
    fresh = catalog.merge_member(None, listed, 1, "r", "c")
    assert (fresh["b2_version"], fresh["status"]) == ("v2", "ok")
    edited = catalog.merge_member(fresh, {**listed, "version_id": "v3", "size": 6}, 2, "r", "c")
    assert (edited["b2_version"], edited["size"], edited["current_version"], edited["status"]) == (
        "v2",
        5,
        "v3",
        "changed",
    )
    same = catalog.merge_member(fresh, listed, 2, "r", "c")
    assert same["status"] == "ok" and same["seen_revision"] == 2
