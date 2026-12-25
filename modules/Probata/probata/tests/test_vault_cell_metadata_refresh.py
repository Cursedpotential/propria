"""Cell metadata refresh is revision- and receipt-bound; originals are never overwritten."""
import hashlib
import unittest
from pathlib import PurePosixPath

from server.studio.vault_cell import publish_metadata, verify_metadata_receipt


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Source:
    def __init__(self, content):
        self.content = content

    async def stream(self, _key, *, version_id):
        assert version_id == "source-v139"
        yield self.content


class Vault:
    library = "fixture-library"

    def __init__(self, old):
        self.head = "library-head"
        self.history = {"library-head": old, "receipt68": old}
        self.publications = 0
        self.replacements = 0

    async def api(self):
        return {"head_commit_id": self.head}

    async def prepare(self, _path):
        return self.history[self.head] is not None

    async def checksum(self, _path, revision):
        raw = self.history[revision]
        return digest(raw), len(raw)

    async def upload(self, _path, chunks, size, *, replace=False):
        assert replace is False
        assert self.history[self.head] is None
        raw = b"".join([part async for part in chunks])
        assert len(raw) == size
        self.head = "first-copy"
        self.history[self.head] = raw
        self.publications += 1

    async def publish(self, path, chunks, size, *, expected_commit):
        assert expected_commit == self.head
        raw = b"".join([part async for part in chunks])
        assert len(raw) == size
        self.head = "publication"
        self.history[self.head] = raw
        self.publications += 1
        self.replacements += 1
        return dict(path=str(path), library=self.library, commit=self.head, sha256=digest(raw), size=size)


class CellMetadataRefresh(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.path = PurePosixPath("/fixture-cell/.CELL/manifest.json")
        self.old = b"old committed metadata"
        self.new = b"new committed metadata"
        self.source = {"key": "vault/fixture-cell/.CELL/manifest.json", "version": "source-v139",
                       "sha256": digest(self.new), "size": len(self.new)}
        self.receipt = dict(cell="fixture", package=None, path=str(self.path), library=Vault.library,
                            membership_revision=68, sha256=digest(self.old), size=len(self.old), commit="receipt68")
        self.data = dict(cell="fixture", membership_revision=139,
                         home={"folder": "fixture-cell", "prefix": "vault/fixture-cell/"},
                         verified={"prior": self.receipt})
        self.vault = Vault(self.old)

    async def revalidate(self):
        pass

    async def publish(self, revalidate=None):
        return await publish_metadata(self.vault, Source(self.new), self.source, self.path, self.data,
                                      revalidate or self.revalidate)

    async def test_older_exact_receipt_refreshes_and_preserves_previous_version(self):
        result = await self.publish()
        self.assertEqual(result, {"commit": "publication", "sha256": digest(self.new), "size": len(self.new)})
        self.assertEqual(self.vault.history["receipt68"], self.old)
        self.assertEqual(self.vault.history["library-head"], self.old)
        self.assertEqual(self.vault.replacements, 1)
        replay = await self.publish()
        self.assertEqual(replay, result)
        self.assertEqual(self.vault.publications, 1)

    async def test_missing_target_uses_original_no_overwrite_copy_path(self):
        self.vault = Vault(None)
        result = await self.publish()
        self.assertEqual(result["sha256"], digest(self.new))
        self.assertEqual(self.vault.publications, 1)
        self.assertEqual(self.vault.replacements, 0)

    async def test_unknown_existing_target_is_not_overwritten(self):
        self.vault.history[self.vault.head] = b"unexpected newer or altered target"
        with self.assertRaisesRegex(ValueError, "older verified receipt"):
            await self.publish()
        self.assertEqual(self.vault.publications, 0)

    async def test_equal_or_newer_receipt_is_not_overwritten(self):
        self.receipt["membership_revision"] = 139
        with self.assertRaisesRegex(ValueError, "older verified receipt"):
            await self.publish()
        self.assertEqual(self.vault.publications, 0)

    async def test_recorded_previous_commit_must_still_verify(self):
        self.vault.history["receipt68"] = b"damaged older revision"
        with self.assertRaisesRegex(ValueError, "receipt no longer verifies"):
            await self.publish()
        self.assertEqual(self.vault.publications, 0)

    async def test_authoritative_membership_change_refuses_publication(self):
        async def stale():
            raise ValueError("Cell membership or metadata source changed")
        with self.assertRaisesRegex(ValueError, "membership"):
            await self.publish(stale)
        self.assertEqual(self.vault.publications, 0)

    async def test_race_on_library_head_refuses_publication(self):
        async def race():
            self.vault.history["concurrent-head"] = self.old
            self.vault.head = "concurrent-head"
        with self.assertRaisesRegex(ValueError, "Vault changed"):
            await self.publish(race)
        self.assertEqual(self.vault.publications, 0)

    async def test_source_pin_mismatch_refuses_publication(self):
        self.source["sha256"] = digest(b"unexpected source")
        with self.assertRaisesRegex(ValueError, "metadata digest mismatch"):
            await self.publish()
        self.assertEqual(self.vault.publications, 0)

    async def test_package_original_is_never_replacement_target(self):
        self.path = PurePosixPath("/fixture-cell/package/file.txt")
        self.source["key"] = "vault/fixture-cell/package/file.txt"
        with self.assertRaisesRegex(ValueError, "Not a Cell metadata"):
            await self.publish()
        self.assertEqual(self.vault.publications, 0)


    async def test_original_copy_still_refuses_mismatching_existing_bytes(self):
        from server.studio.seafile_client import copy_verified

        with self.assertRaisesRegex(ValueError, "Source and destination verification failed"):
            await copy_verified(self.vault, Source(self.new), self.source, self.path)
        self.assertEqual(self.vault.publications, 0)


    async def test_partial_replay_current_receipt_readback_proves_published_bytes(self):
        result = await self.publish()
        row = dict(cell="fixture", package=None, path=str(self.path), library=Vault.library,
                   membership_revision=139, source=self.source, **result)
        await verify_metadata_receipt(self.vault, self.source, self.path, row, 139)
        self.vault.history["unexpected-head"] = b"changed after receipt"
        self.vault.head = "unexpected-head"
        with self.assertRaisesRegex(ValueError, "no longer verifies"):
            await verify_metadata_receipt(self.vault, self.source, self.path, row, 139)
        self.assertEqual(self.vault.publications, 1)

    async def test_current_receipt_with_old_revision_or_changed_pin_is_refused(self):
        result = await self.publish()
        row = dict(cell="fixture", package=None, path=str(self.path), library=Vault.library,
                   membership_revision=68, source=self.source, **result)
        with self.assertRaisesRegex(ValueError, "differs from the selected source"):
            await verify_metadata_receipt(self.vault, self.source, self.path, row, 139)
        row["membership_revision"] = 139
        changed = dict(self.source, version="different-pin")
        with self.assertRaisesRegex(ValueError, "differs from the selected source"):
            await verify_metadata_receipt(self.vault, changed, self.path, row, 139)
