"""Native archive extraction, verification, repair and skip behavior."""
import asyncio
from pathlib import PurePosixPath
from unittest import TestCase

PATH = "/Cell/Package/date/native.zip"
COMMIT = "a" * 40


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
    async def failure(event, **row):
        journal.append((event, row))
    expected = asyncio.run(extract(Vault(), {"verified": {"original": original}, "latest": {}}, record, 2,
                                   record_failure=failure))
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



def test_archive_repairs_exact_cr_and_journals_other_mismatches_without_stopping():
    import hashlib
    import io
    import zipfile
    from contextlib import asynccontextmanager
    from server.studio.vault_archive import extract

    payload = io.BytesIO()
    files = {"repair.bin": b"repair", "skip.bin": b"wanted", "later/next.bin": b"next"}
    with zipfile.ZipFile(payload, "w") as archive:
        for name, value in files.items():
            archive.writestr(name, value)
    raw = payload.getvalue()
    original = {"path": PATH, "operation": "original", "source": {"storage_scheme": "seafile"},
                "commit": COMMIT, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    folder = "/Cell/Package/date/native/"
    staged = {folder + "repair.bin": b"repair\r", folder + "skip.bin": b"bad"}
    latest, verified = {}, {"original": original}
    replacements = []

    class Vault:
        _path = staticmethod(PurePosixPath)

        async def api(self):
            return {"head_commit_id": COMMIT}

        @asynccontextmanager
        async def read(self, path, commit):
            assert commit == COMMIT
            value = raw if path == PATH else staged[path]
            class Body:
                async def aiter_bytes(self):
                    yield value[:-1]
                    yield value[-1:]
            yield Body()

        async def directory_names(self, path):
            return {PurePosixPath(k).name for k in staged if PurePosixPath(k).parent == path.parent}

        async def upload_many(self, items):
            for path, stream, size in items:
                assert str(path) not in staged
                staged[str(path)] = b"".join([chunk async for chunk in stream])
                assert len(staged[str(path)]) == size

        async def upload(self, path, stream, size, *, replace):
            assert replace and str(path) == folder + "repair.bin"
            replacements.append(str(path))
            staged[str(path)] = b"".join([chunk async for chunk in stream])
            assert len(staged[str(path)]) == size

        async def checksum(self, path, head):
            return hashlib.sha256(staged[path]).hexdigest(), len(staged[path])

    async def record(event, rows):
        for row in rows:
            entry = dict(row, event=event)
            latest[row["operation"]] = entry
            if event == "verified copy":
                verified[row["operation"]] = entry

    async def failure(event, **row):
        await record(event, [row])

    data = {"verified": verified, "latest": latest}
    expected = asyncio.run(extract(Vault(), data, record, 2, record_failure=failure))
    assert len(expected) == 3
    assert len(verified) == 3  # original, repaired, later
    assert staged[folder + "repair.bin"] == b"repair"
    assert staged[folder + "skip.bin"] == b"bad"
    assert staged[folder + "later/next.bin"] == b"next"
    skipped, = [row for row in latest.values() if row["event"] == "failed"]
    assert skipped["archive_member"] == "skip.bin" and skipped["observed"]["size"] == 3
    assert skipped["operation"] not in verified
    repaired, = [row for row in verified.values() if row.get("repair_from")]
    assert repaired["repair_from"]["size"] == 7
    assert len(replacements) == 1
    assert asyncio.run(extract(Vault(), data, record, 2, record_failure=failure)) == expected
    assert len(replacements) == 1



def test_archive_manifest_distinguishes_partial_extraction_from_verified_members():
    import json
    from server.studio.vault_manifest import manifest_bytes

    class Vault:
        library = "library"

    original = dict(path=PATH, operation="original", commit=COMMIT, sha256="a" * 64, size=100,
                    association_ids=["assoc"], role="original")
    derived = dict(path="/Cell/Package/verified.bin", operation="good", commit=COMMIT,
                   sha256="b" * 64, size=10, association_ids=[], role="derivative",
                   archive_operation="original", archive_member="verified.bin")
    failed = dict(path="/Cell/Package/failed.bin", operation="bad", sha256="c" * 64, size=20,
                  archive_operation="original", archive_member="failed.bin", event="failed",
                  error="Extracted member readback differs",
                  observed={"commit": COMMIT, "sha256": "d" * 64, "size": 21})
    raw = json.dumps({"container_id": "cell", "package_id": "package",
                      "files": [{"association_id": "assoc", "package_id": "package", "uri": "original"}]})
    data = {"cell": "cell", "package": "package", "extract_archive": True,
            "package_metadata": {"manifest.json": raw}, "latest": {"bad": failed}}
    result = json.loads(asyncio.run(manifest_bytes(Vault(), data, None, [original, derived])))
    assert result["archive_extraction"]["status"] == "partial"
    assert result["archive_extraction"]["verified_count"] == 1
    assert result["archive_extraction"]["failed"][0]["operation"] == "bad"
    assert result["derivatives"] == [derived]
    data["latest"] = {}
    result = json.loads(asyncio.run(manifest_bytes(Vault(), data, None, [original, derived])))
    assert result["archive_extraction"] == {"status": "complete", "verified_count": 1, "failed": []}
