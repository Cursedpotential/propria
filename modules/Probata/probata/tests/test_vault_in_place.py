"""Native source package adoption reuses the exact Studio receipt boundary."""
import asyncio
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from propria_containerkit.selection_apply import _native
from propria_containerkit.membership import MembershipError
from propria_containerkit.placement import placement_members
from server.api.cell_apply import _apply_storage
from server.studio.cell_vault import CellVault
from server.studio.vault_rpc import selection
from pathlib import PurePosixPath

LIB = "00e9884e-5e0f-4280-ba4d-872e9e986d89"
COMMIT = "a" * 40
FILE_ID = "b" * 40
SHA = "c" * 64
PATH = "/Cell/Package/date/native.zip"
SHOWN = "Library" + PATH


def test_prepare_retains_native_pin_and_relative_path():
    prepared, entries = _native("enum", {SHOWN: 10},
                               {PATH: {"library": LIB, "commit": COMMIT, "size": 10, "file_id": FILE_ID}})
    assert prepared["name"] == "Package"
    assert prepared["members"][0]["path"] == "date/native.zip"
    assert prepared["members"][0]["shown_version_id"] == COMMIT
    _, row = entries[0]
    assert row["uri"] == f"seafile://{LIB}{PATH}"
    assert row["payload"]["metadata"]["native_file_id"] == FILE_ID
    with TestCase().assertRaises(MembershipError):
        _native("enum", {SHOWN: 11}, {PATH: {"library": LIB, "commit": COMMIT,
                                              "size": 10, "file_id": FILE_ID}})


def test_native_planner_preserves_files_and_rejects_mixed_provider():
    native = {"storage_scheme": "seafile", "bucket": LIB}
    assert _apply_storage([native]) == native
    with TestCase().assertRaises(MembershipError):
        _apply_storage([native, {"storage_scheme": "gdrive", "bucket": "other"}])
    sources = {"o": native | {"key": PATH.lstrip("/"), "object_version_id": COMMIT, "size": 10}}
    associations = [{"decision": "include", "association_id": "a", "package_id": "p",
                     "container_relative_path": "Package/date/native.zip",
                     "source": {"observation_id": "o", "source_locator": f"seafile://{LIB}{PATH}"}}]
    with patch("propria_containerkit.placement.primary_storage_source_prefixes", return_value=("home/",)):
        files = placement_members("home/Cell/", associations, {"p": {"folder": "Package"}},
                                  sources, storage=native)
    assert files[0]["destination"] == "home/Cell/Package/date/native.zip"
    assert files[0]["key"] == PATH.lstrip("/")


def test_native_selection_worker_proves_current_library_path():
    class Vault:
        library = LIB
        _path = staticmethod(PurePosixPath)
        changed = False

        async def api(self, endpoint="", **kw):
            if endpoint == "dir/":
                assert kw["p"] == "/Cell/Package/date"
                return [{"name": "native.zip", "type": "file", "size": 10, "id": FILE_ID}]
            return {"name": "Library", "head_commit_id": COMMIT}

    req = {"library_name": "Library", "files": [{"path": PATH, "size": 10}]}
    res = asyncio.run(selection(Vault(), req))
    assert res == {"library": LIB, "commit": COMMIT,
                   "files": [{"path": PATH, "size": 10, "file_id": FILE_ID}]}
    with TestCase().assertRaises(ValueError):
        asyncio.run(selection(Vault(), dict(req, library_name="Other")))
    with TestCase().assertRaises(ValueError):
        asyncio.run(selection(Vault(), dict(req, files=[{"path": PATH, "size": 11}])))


def fixture():
    vault = CellVault.__new__(CellVault)
    vault.revision = 1
    vault.home = {"folder": "Cell"}
    original = {"path": PATH, "operation": "o", "commit": COMMIT, "sha256": SHA, "size": 10,
                "association_ids": ["a"], "role": "original"}
    definition = {"path": "/Cell/Package/.PACK/package.yaml", "operation": "d",
                  "commit": COMMIT, "sha256": SHA, "size": 1, "association_ids": [], "role": "metadata"}
    manifest = {"path": "/Cell/Package/.PACK/manifest.json", "operation": "m",
                "commit": COMMIT, "sha256": SHA, "size": 1, "inventory_operations": ["o","d"]}
    src = {"storage_scheme": "seafile", "bucket": LIB, "key": PATH.lstrip("/"), "version": COMMIT,
           "size": 10, "native_file_id": FILE_ID}
    vault.verified = {row["operation"]: dict(row, library=LIB, package="p", source=None) for row in
                      (original, definition, manifest)}
    vault.verified["o"].update(source=src, event="verified copy", source_state="present")
    vault.latest = deepcopy(vault.verified)
    receipt = {"contract": "studio.vault-move/v1", "membership_revision": 1, "library": LIB,
               "operation": "r", "actor": "owner", "time": "now", "commit": COMMIT,
               "package": "p", "manifest": manifest, "members": [original, definition],
               "placement_mode": "in_place"}
    return vault, receipt


def test_in_place_receipt_accepts_present_native_source_only():
    vault, receipt = fixture()
    vault._check_move(receipt, {"a"})
    with TestCase().assertRaises(ValueError):
        vault._check_move(dict(receipt, placement_mode=None), {"a"})
    vault.verified["o"]["source"]["key"] = "Different/Package/native.zip"
    with TestCase().assertRaises(ValueError):
        vault._check_move(receipt, {"a"})


def test_archive_extraction_has_explicit_sibling_lineage_and_no_overwrite():
    import hashlib
    import io
    import zipfile
    from contextlib import asynccontextmanager
    from server.studio.vault_archive import extract, archive_files

    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as archive:
        archive.writestr("thread/message_1.json", b"synthetic")
        archive.writestr("thread/photos/example.bin", b"fictional")
    raw = payload.getvalue()
    original = {"path": PATH, "operation": "original", "source": {"storage_scheme": "seafile"},
                "commit": COMMIT, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    writes, journal = {}, []
    existing = "/Cell/Package/date/native/thread/message_1.json"
    writes[existing] = b"synthetic"

    class Vault:
        _path = staticmethod(PurePosixPath)

        async def api(self):
            return {"head_commit_id": COMMIT}

        @asynccontextmanager
        async def read(self, path, commit):
            assert (path, commit) == (PATH, COMMIT)
            class Body:
                async def aiter_bytes(self):
                    yield raw
            yield Body()

        async def directory_names(self, path):
            return {PurePosixPath(k).name for k in writes if PurePosixPath(k).parent == path.parent}

        async def upload_many(self, items):
            for path, stream, size in items:
                assert str(path) not in writes
                writes[str(path)] = b"".join([chunk async for chunk in stream])
                assert len(writes[str(path)]) == size

        async def checksum(self, path, head):
            return hashlib.sha256(writes[path]).hexdigest(), len(writes[path])

    async def record(event, rows):
        for row in rows:
            journal.append((event, row))
    expected = asyncio.run(extract(Vault(), {"verified": {"original": original}, "latest": {}}, record, 2))
    assert len(expected) == 2
    assert writes[existing] == b"synthetic"
    assert writes["/Cell/Package/date/native/thread/photos/example.bin"] == b"fictional"
    assert [event for event, _ in journal].count("verified copy") == 2
    assert all(row["archive_operation"] == "original" for _, row in journal)
    unsafe = io.BytesIO()
    with zipfile.ZipFile(unsafe, "w") as archive:
        archive.writestr("../escape", b"bad")
    with zipfile.ZipFile(unsafe) as archive, TestCase().assertRaises(ValueError):
        archive_files(archive, original)
