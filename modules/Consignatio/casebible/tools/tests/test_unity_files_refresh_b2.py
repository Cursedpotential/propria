"""The prefix scope of unity_files_refresh_b2.py: only the B2 rows under the prefix are replaced; every other row stays.

Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload). A local Delta table in pytest's ``tmp_path`` stands in for
``s3://salem-data/propria/unity/files`` (same schema, same writer: ``delta_stream_write.overwrite``), and the listing is
given directly, as the upload step gives its S3 listing. No bucket is touched. Run with the script's pins:
  uvx --with deltalake==0.22.3 --with pyarrow==18.1.0 --with duckdb==1.1.3 --with pytest \
      python -m pytest -q modules/Consignatio/casebible/tools/tests
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

pa = pytest.importorskip("pyarrow")
pytest.importorskip("duckdb")
deltalake = pytest.importorskip("deltalake")

import unity_files_refresh_b2 as refresher  # noqa: E402

PREFIX = "uploads/2026-11-23/upl_0123456789abcdef0123456789abcdef/"


def row(provider, key, version="v0", size=1):
    """One table row of the refresh's schema (B2 rows as the 2026-11-10 load wrote them)."""
    location = f"{provider}:salem-data/{key}"
    return {"file_id": "id-" + key, "provider": provider, "bucket": "salem-data", "key": key,
            "object_version_id": version, "size": size, "sha1": None, "md5": None, "media_type": None,
            "current_location": location, "original_location": location, "read_only": False, "modtime": None,
            "last_seen": "2026-11-22", "sha256": "keep-" + key if provider != "b2" else None, "quickxor": None}


@pytest.fixture
def table(tmp_path):
    uri = str(tmp_path / "files")
    rows = [row("b2", "vault/a.txt"), row("b2", "archive/b.txt"), row("b2", PREFIX + "stale.bin"),
            row("r2", "r2-only.txt"), row("local", "C:/x.txt")]
    deltalake.write_deltalake(uri, pa.Table.from_pylist(rows, schema=refresher.SCHEMA))
    return uri


def listed(key, version, size):
    return {"key": key, "object_version_id": version, "size": size, "sha1": None, "media_type": None, "modtime": None}


def read(uri):
    return {r["key"]: r for r in deltalake.DeltaTable(uri).to_pyarrow_table().to_pylist()}


def test_a_prefix_refresh_replaces_only_its_own_rows(table, tmp_path):
    objects = [listed(PREFIX + "Export/a.json", "4_z_v1", 10), listed(PREFIX + "archive.zip", "4_z_v2", 0)]
    summary = refresher.refresh(objects, {}, prefix=PREFIX, table=table, work_db=str(tmp_path / "w" / "r.duckdb"),
                                log=lambda *a, **k: None)
    assert summary == {"prefix": PREFIX, "version_read": 0, "version_written": 1, "listed": 2, "replaced": 1,
                       "kept": 4, "written": True}
    after = read(table)
    assert set(after) == {"vault/a.txt", "archive/b.txt", "r2-only.txt", "C:/x.txt", PREFIX + "Export/a.json",
                          PREFIX + "archive.zip"}
    assert after[PREFIX + "Export/a.json"]["object_version_id"] == "4_z_v1"
    assert after[PREFIX + "Export/a.json"]["current_location"] == "b2:salem-data/" + PREFIX + "Export/a.json"
    assert after["vault/a.txt"]["last_seen"] == "2026-11-22"  # outside the prefix: untouched
    assert after["r2-only.txt"]["sha256"] == "keep-r2-only.txt"
    assert not (tmp_path / "w" / "r.duckdb").exists()


def test_a_dry_run_writes_nothing_and_a_key_outside_the_prefix_is_refused(table, tmp_path):
    work = str(tmp_path / "w" / "r.duckdb")
    summary = refresher.refresh([listed(PREFIX + "a", "v", 1)], {}, prefix=PREFIX, dry=True, table=table,
                                work_db=work, log=lambda *a, **k: None)
    assert summary["written"] is False and deltalake.DeltaTable(table).version() == 0
    with pytest.raises(ValueError):
        refresher.refresh([listed("vault/elsewhere", "v", 1)], {}, prefix=PREFIX, table=table, work_db=work,
                          log=lambda *a, **k: None)
    assert deltalake.DeltaTable(table).version() == 0


def test_prefixes_are_checked():
    assert refresher.check_prefix("") == "" and refresher.check_prefix(PREFIX) == PREFIX
    for bad in ("uploads", "/uploads/", "uploads//x/", "uploads/../vault/", "uploads/a'b/", "uploads/a\\b/"):
        with pytest.raises(ValueError):
            refresher.check_prefix(bad)
