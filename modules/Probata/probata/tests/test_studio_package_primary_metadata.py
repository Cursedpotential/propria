"""Select only canonical Package sidecars independent of the original provider."""
import copy
import hashlib
import json
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import patch

import yaml

from server.tools.repair import studio_seafile as m


PREFIX = "vault/fixture-cell/fixture-package/"
META = PREFIX + ".PACK/"
ORIGINAL = PREFIX + "original.txt"
DOC = dict(schema="propria.container-home/v1", container_id="cell", package_id="package",
           membership_revision=139, membership_revision_id="rev139",
           membership_digest="digest139", file_count=1)


def encode(key, document):
    return yaml.safe_dump(document).encode() if key.endswith(".yaml") else json.dumps(document).encode()


EXPECTED = {META + "package.yaml": encode(META + "package.yaml", DOC),
            META + "manifest.json": encode(META + "manifest.json", DOC | {
                "files": [{"association_id": "fixture", "source_occurrence_id": "obs",
                           "uri": "linode://source/original", "version_id": "v1"}]})}


class Store:
    def __init__(self, objects):
        self.objects = dict(objects)
        self.heads = []
        self.list_calls = []
        self.stream_calls = []

    async def head_optional(self, key):
        self.heads.append(key)
        if key not in self.objects:
            return None
        raw = self.objects[key]
        return dict(version="pin-" + str(len(raw)), size=len(raw), sha256=hashlib.sha256(raw).hexdigest())

    async def stream(self, key, *, version_id):
        self.stream_calls.append(key)
        assert version_id == "pin-" + str(len(self.objects[key]))
        yield self.objects[key]

    async def list_versions(self, prefix, **kwargs):
        self.list_calls.append(prefix)
        return SimpleNamespace(versions=[SimpleNamespace(key=key, version_id="pin-" + str(len(raw)))
                              for key, raw in self.objects.items() if key.startswith(prefix)],
                               next_key_marker=None, next_version_marker=None)


class Service:
    env = {}
    workspace = object()
    home = {"prefix": "vault/fixture-cell/", "bucket": "primary", "folder": "fixture-cell"}

    def __init__(self, original_scheme="linode"):
        self.original_scheme = original_scheme
        self.stores = {
            ("gdrive", "primary"): Store(EXPECTED | {PREFIX + "unapproved-alternate.txt": b"do not select"}),
            ("linode", "upload"): Store({ORIGINAL: b"source", META + "package.yaml": b"stale",
                                         META + "manifest.json": b"stale"}),
        }
        if original_scheme == "gdrive":
            self.stores[("gdrive", "primary")] = Store(EXPECTED | {ORIGINAL: b"source"})

    @asynccontextmanager
    async def object_store(self, scheme, bucket):
        yield self.stores[(scheme, bucket)]

    async def placement_status(self, **kwargs):
        scheme, bucket = (("gdrive", "primary") if self.original_scheme == "gdrive" else ("linode", "upload"))
        return {"container_id": "cell", "membership_revision": 139, "home": self.home, "next_cursor": None,
                "files": [{"expected_destination": ORIGINAL, "placed": True, "verified": {"head": True},
                           "location": {"storage_scheme": scheme, "bucket": bucket,
                                        "key": ORIGINAL, "version": "pin-6", "size": 6,
                                        "sha256": hashlib.sha256(b"source").hexdigest()}}]}


class PackagePrimaryMetadata(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.service = Service()

    async def select(self, expected=EXPECTED):
        return await m.primary_package_sidecars(self.service, "gdrive", "primary", expected, PREFIX)

    async def inventory(self):
        with patch.object(m, "primary_storage_scheme", return_value="gdrive"), \
             patch.object(m, "expected_package_sidecars", return_value=EXPECTED), \
             patch("propria_containerkit.membership.MembershipStore") as membership:
            membership.return_value._revision.return_value = {"revision": 139}
            return await m.inventory(self.service, "cell", "package")

    async def test_mixed_provider_only_primary_generated_sidecars(self):
        _, rev, items = await self.inventory()
        self.assertEqual(rev, 139)
        self.assertEqual(set(items), {ORIGINAL, *EXPECTED})
        self.assertEqual(items[ORIGINAL]["storage_scheme"], "linode")
        self.assertEqual(items[ORIGINAL]["version"], "pin-6")
        self.assertEqual({items[key]["storage_scheme"] for key in EXPECTED}, {"gdrive"})
        primary = self.service.stores[("gdrive", "primary")]
        self.assertEqual(set(primary.heads), set(EXPECTED))
        self.assertEqual(set(primary.stream_calls), set(EXPECTED))
        self.assertEqual(primary.list_calls, [])

    async def test_same_provider_exact_sidecars(self):
        self.service = Service("gdrive")
        _, _, items = await self.inventory()
        self.assertEqual(set(items), {ORIGINAL, *EXPECTED})
        self.assertEqual({item["storage_scheme"] for item in items.values()}, {"gdrive"})

    async def test_missing_sidecar_does_not_fallback_to_original_store(self):
        primary = self.service.stores[("gdrive", "primary")]
        del primary.objects[META + "manifest.json"]
        with self.assertRaisesRegex(ValueError, "missing"):
            await self.inventory()

    async def test_stale_or_wrong_metadata_rejected(self):
        primary = self.service.stores[("gdrive", "primary")]
        key = META + "package.yaml"
        for changes in ({"membership_revision": 138}, {"membership_revision_id": "wrong"},
                        {"membership_digest": "wrong"}, {"package_id": "wrong"},
                        {"container_id": "wrong"}, {"detector": "unexpected"}):
            with self.subTest(changes=changes):
                primary.objects[key] = encode(key, DOC | changes)
                with self.assertRaisesRegex(ValueError, "differs"):
                    await self.select()

    async def test_wrong_member_lineage_rejected(self):
        primary = self.service.stores[("gdrive", "primary")]
        key = META + "manifest.json"
        changed = json.loads(EXPECTED[key])
        changed["files"][0]["source_occurrence_id"] = "unapproved"
        primary.objects[key] = encode(key, changed)
        with self.assertRaisesRegex(ValueError, "differs"):
            await self.select()

    async def test_optional_null_detector_equivalence(self):
        primary = self.service.stores[("gdrive", "primary")]
        key = META + "package.yaml"
        primary.objects[key] = encode(key, DOC | {"detector": None})
        result = await self.select()
        self.assertEqual(set(result), set(EXPECTED))

    async def test_arbitrary_alternate_member_not_selected(self):
        with self.assertRaisesRegex(ValueError, "approved destination"):
            await self.select(EXPECTED | {PREFIX + "unapproved-alternate.txt": b"do not select"})

    async def test_provider_pin_mutation_rejected(self):
        primary = self.service.stores[("gdrive", "primary")]
        original = primary.head_optional

        async def changed(key):
            pin = await original(key)
            if primary.heads.count(key) > 1:
                return pin | {"version": "different"}
            return pin

        primary.head_optional = changed
        with self.assertRaisesRegex(ValueError, "changed during selection"):
            await self.select()
