import asyncio
import hashlib
import json
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import patch

from server.studio import vault_revalidation as revalidation


class SnapshotVault:
    cell = "fixture"
    revision = 3

    def __init__(self):
        package = {"keep": {"definition": {"folder": "backup"}}}
        entry = {"association_id": "a", "package_id": "keep", "decision": "include", "source": {"version": "original"}}
        self.snapshots = {
            i: (
                {"revision": i, "unit_id": f"r{i}", "parent_revision_id": f"r{i - 1}", "digest": f"d{i}"},
                [dict(entry), {"association_id": f"x{i}", "package_id": "other", "decision": "include"}],
                {**package, "other": {"change": i}},
            )
            for i in range(1, 4)
        }
        self.head = {"membership_revision_id": "r3", "membership_digest": "d3"}
        self.moves = {}

    def _snapshot(self, revision):
        return self.snapshots[revision]

    def require_completed(self, package):
        return self.moves[package]


def test_unchanged_target_allows_unrelated_changes_but_rejects_source_change():
    vault = SnapshotVault()
    assert revalidation.unchanged_target(vault, "keep", 1)[0]["revision"] == 3
    vault.snapshots[2][1][0]["source"] = {"version": "different"}
    with unittest.TestCase().assertRaisesRegex(ValueError, "membership or source changed"):
        revalidation.unchanged_target(vault, "keep", 1)


def test_unchanged_target_rejects_remove_then_readd_and_broken_history():
    vault = SnapshotVault()
    del vault.snapshots[2][2]["keep"]
    with unittest.TestCase().assertRaisesRegex(ValueError, "removed"):
        revalidation.unchanged_target(vault, "keep", 1)
    vault = SnapshotVault()
    vault.snapshots[2][0]["parent_revision_id"] = "wrong"
    with unittest.TestCase().assertRaisesRegex(ValueError, "not contiguous"):
        revalidation.unchanged_target(vault, "keep", 1)


def plan_fixture():
    pin = {
        "path": "/cell/backup/source.xml",
        "operation": "raw",
        "commit": "a" * 40,
        "sha256": "c" * 64,
        "size": 10,
        "association_ids": ["a"],
    }
    media = {
        "path": "/cell/backup/media.jpg",
        "operation": "media",
        "commit": "a" * 40,
        "sha256": "d" * 64,
        "size": 20,
        "association_ids": [],
    }
    doc = {
        "container_id": "fixture",
        "package_id": "keep",
        "membership_revision": 1,
        "membership_revision_id": "r1",
        "membership_digest": "d1",
        "files": [dict(pin, association_id="a")],
        "derivatives": [media],
    }
    raw = json.dumps(doc).encode()
    manifest = {
        "path": "/cell/backup/manifest.json",
        "operation": "manifest",
        "commit": "a" * 40,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "size": len(raw),
    }
    inventory = [manifest, pin, media]
    plan = {
        "cell": "fixture",
        "package": "keep",
        "library": "1e4e95e2-9a67-492e-a35a-9f5f5263fae8",
        "previous_operation": "old",
        "previous_revision": 1,
        "manifest_revision": 1,
        "manifest_revision_id": "r1",
        "manifest_membership_digest": "d1",
        "membership_revision": 3,
        "membership_revision_id": "r3",
        "membership_digest": "d3",
        "manifest": manifest,
        "members": [pin, media],
        "inventory_digest": revalidation.digest(inventory),
        "operation": "new",
        "object_count": 3,
    }
    return plan, doc, raw


def store_tree(root, plan, *, missing=False):
    """Actual native check_tree reads the pinned/current Seafile object identities."""
    repo = plan["library"]

    def write(kind, oid, data):
        path = root / "storage" / kind / repo / oid[:2] / oid[2:]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))

    for commit in ("a" * 40, "b" * 40):
        write("commits", commit, {"commit_id": commit, "repo_id": repo, "root_id": "1" * 40})
    write("fs", "1" * 40, {"dirents": [{"name": "cell", "id": "2" * 40, "size": 0}]})
    write("fs", "2" * 40, {"dirents": [{"name": "backup", "id": "3" * 40, "size": 0}]})
    rows = [plan["manifest"], *plan["members"]]
    if missing:
        rows.pop()
    write(
        "fs",
        "3" * 40,
        {
            "dirents": [
                {"name": r["path"].rsplit("/", 1)[1], "id": str(i + 4) * 40, "size": r["size"]}
                for i, r in enumerate(rows)
            ]
        },
    )


def test_worker_checks_actual_tree_and_manifest_and_rejects_missing_member():
    plan, _, raw = plan_fixture()

    class Vault:
        library = plan["library"]

        async def api(self):
            return {"head_commit_id": "b" * 40}

        @asynccontextmanager
        async def read(self, path, commit):
            class Response:
                async def aread(self):
                    return raw

            yield Response()

    with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ", {"SEAFILE_METADATA_ROOT": temp}):
        root = Path(temp)
        store_tree(root, plan)
        proof = asyncio.run(revalidation.verify_on_file_host(Vault(), plan))
        assert proof["object_count"] == 3
        assert proof["manifest_revision"] == 1 and proof["manifest_revision_id"] == "r1"
        original_raw = raw
        raw = raw + b" "
        with unittest.TestCase().assertRaisesRegex(ValueError, "Current manifest hash or size differs"):
            asyncio.run(revalidation.verify_on_file_host(Vault(), plan))
        raw = original_raw
        store_tree(root, plan, missing=True)
        with unittest.TestCase().assertRaises(ValueError):
            asyncio.run(revalidation.verify_on_file_host(Vault(), plan))


def test_manifest_mismatch_and_missing_derivative_rejected():
    plan, doc, _ = plan_fixture()
    doc["derivatives"] = []
    with unittest.TestCase().assertRaisesRegex(ValueError, "derivative inventory differs"):
        revalidation.validate_manifest(plan, doc)
    _, doc, _ = plan_fixture()
    doc["files"][0]["sha256"] = "wrong"
    with unittest.TestCase().assertRaisesRegex(ValueError, "Original manifest pins differ"):
        revalidation.validate_manifest(plan, doc)


def test_formal_append_guard_idempotence_and_stale_digest_rejection():
    plan, _, _ = plan_fixture()
    proof = {
        "operation": plan["operation"],
        "object_count": plan["object_count"],
        "inventory_digest": plan["inventory_digest"],
        "manifest_sha256": plan["manifest"]["sha256"],
        "manifest_revision": plan["manifest_revision"],
        "manifest_revision_id": plan["manifest_revision_id"],
        "manifest_membership_digest": plan["manifest_membership_digest"],
        "head": "b" * 40,
    }
    event = revalidation.event_for(plan, proof, "owner-approved-worker")
    vault = SnapshotVault()
    vault.moves["keep"] = {"operation": "old", "manifest": plan["manifest"], "members": plan["members"]}
    assert revalidation.guard_append(vault, event, plan) is False
    vault.moves["keep"] = event
    assert revalidation.guard_append(vault, event, plan) is True
    vault.snapshots[3][0]["digest"] = "changed"
    with unittest.TestCase().assertRaisesRegex(ValueError, "membership changed"):
        revalidation.guard_append(vault, event, plan)
    with unittest.TestCase().assertRaisesRegex(ValueError, "tree proof differs"):
        revalidation.event_for(plan, dict(proof, object_count=2), "owner-approved-worker")


def test_original_recovery_requires_exact_version_and_hash():
    plan, _, _ = plan_fixture()
    item = plan["members"][0]
    source = {"storage_scheme": "gdrive", "bucket": "drive", "key": "source", "version": "v2", "size": item["size"]}
    member = {
        "package_id": "keep",
        "association_ids": ["a"],
        "storage_scheme": "b2",
        "bucket": "old",
        "destination": "old-source",
        "destination_version": "v1",
        "size": item["size"],
    }

    class Store:
        def placement_records(self, cell):
            return [{"receipt_json": json.dumps({"members": [member]})}], []

    vault = SnapshotVault()
    vault.store = Store()
    vault.verified = {item["operation"]: {"source": source}}
    move = {"package": "keep", "members": [dict(item, role="original")]}
    recovery_key = ("a", "old-source", "v1")
    with patch.object(
        revalidation, "recovered_locations", return_value={recovery_key: {**source, "sha256": item["sha256"]}}
    ):
        revalidation.verify_original_placements(vault, move)
    with (
        patch.object(revalidation, "recovered_locations", return_value={recovery_key: {**source, "sha256": "wrong"}}),
        patch.object(revalidation, "pending_original_placements", return_value={}),
        unittest.TestCase().assertRaisesRegex(ValueError, "no exact approved placement or recovery"),
    ):
        revalidation.verify_original_placements(vault, move)
    with (
        patch.object(revalidation, "recovered_locations", return_value={}),
        patch.object(revalidation, "pending_original_placements", return_value={}),
        unittest.TestCase().assertRaisesRegex(ValueError, "no exact approved placement or recovery"),
    ):
        revalidation.verify_original_placements(vault, move)


def test_formal_journal_append_preserves_history_and_retries_once():
    from server.studio import move_journal
    from server.studio.cell_vault import CellVault

    plan, _, _ = plan_fixture()
    plan["operation"], plan["previous_operation"] = "1" * 32, "2" * 32
    plan["manifest"]["path"] = "/cell/backup/.PACK/manifest.json"
    metadata = {
        "path": "/cell/backup/.PACK/package.yaml",
        "operation": "metadata",
        "commit": "a" * 40,
        "sha256": "e" * 64,
        "size": 30,
        "association_ids": [],
    }
    plan["members"].append(metadata)
    plan["manifest"]["inventory_operations"] = [item["operation"] for item in plan["members"]]
    inventory = [plan["manifest"], *plan["members"]]
    plan["inventory_digest"], plan["object_count"] = revalidation.digest(inventory), len(inventory)
    proof = {
        "operation": plan["operation"],
        "object_count": plan["object_count"],
        "inventory_digest": plan["inventory_digest"],
        "manifest_sha256": plan["manifest"]["sha256"],
        "manifest_revision": plan["manifest_revision"],
        "manifest_revision_id": plan["manifest_revision_id"],
        "manifest_membership_digest": plan["manifest_membership_digest"],
        "head": "b" * 40,
    }
    event = revalidation.event_for(plan, proof, "approved-worker")
    vault = object.__new__(CellVault)
    vault.cell, vault.revision, vault.home = "fixture", 3, {"folder": "cell"}
    vault.members = {"a": "keep"}
    vault._snapshots = {1: ({"unit_id": "r1", "digest": "d1"}, [], {}), 3: ({"unit_id": "r3", "digest": "d3"}, [], {})}
    vault.verified = {
        item["operation"]: {**item, "library": plan["library"], "package": "keep", "event": "verified copy"}
        for item in inventory
    }
    raw = vault.verified["raw"]
    raw["source"] = {"version": "original"}
    vault.latest = dict(vault.verified)
    vault.latest["raw"] = {
        **raw,
        "event": "source removal verified",
        "source_state": "absent",
        "actor": "fixture",
        "time": "t",
    }
    previous = dict(event, operation=plan["previous_operation"], membership_revision=1)
    previous.pop("revalidation")
    vault.moves = {"keep": previous}
    arguments = (None, "fixture", "keep", event, 3, "backup", {"a": "backup/source.xml"})
    with (
        tempfile.TemporaryDirectory() as temp,
        patch.dict("os.environ", {"PROPRIA_CELL_RECEIPTS": temp}),
        patch.object(move_journal, "state", return_value=vault),
    ):
        journal = Path(temp) / ("move-" + hashlib.sha256(b"fixture/keep").hexdigest() + ".jsonl")
        journal.write_text(json.dumps(previous) + chr(10))
        result = move_journal.append(*arguments, revalidation_plan=plan)
        assert result["recorded"] and not result["replayed"]
        rows = [json.loads(line) for line in journal.read_text().splitlines()]
        assert rows == [previous, event]
        vault.moves["keep"] = rows[-1]
        repeat = move_journal.append(*arguments, revalidation_plan=plan)
        assert repeat["replayed"] and len(journal.read_text().splitlines()) == 2


def test_older_manifest_own_snapshot_continuity_accepted_and_pins_enforced():
    vault = SnapshotVault()
    plan, doc, _ = plan_fixture()
    move = {"package": "keep", "membership_revision": 2}
    header, _, pins = revalidation.manifest_snapshot(vault, move, doc)
    assert header["revision"] == 3 and pins == {
        "manifest_revision": 1,
        "manifest_revision_id": "r1",
        "manifest_membership_digest": "d1",
    }
    plan["previous_revision"] = 2
    revalidation.validate_manifest(plan, doc)
    for field in ("membership_revision_id", "membership_digest"):
        bad = dict(doc, **{field: "wrong"})
        with unittest.TestCase().assertRaisesRegex(ValueError, "Manifest historical membership pins differ"):
            revalidation.manifest_snapshot(vault, move, bad)
        with unittest.TestCase().assertRaisesRegex(ValueError, "historical membership pins changed"):
            revalidation.validate_manifest(plan, bad)
    with unittest.TestCase().assertRaisesRegex(ValueError, "Manifest identity or historical revision differs"):
        revalidation.manifest_snapshot(vault, move, dict(doc, membership_revision=3))


def test_older_manifest_continuity_checks_before_historical_move():
    vault = SnapshotVault()
    _, doc, _ = plan_fixture()
    move = {"package": "keep", "membership_revision": 2}
    # The package changes at the move revision then remains stable; old move-to-now alone passes.
    vault.snapshots[2][1][0]["source"] = {"version": "changed"}
    vault.snapshots[3][1][0]["source"] = {"version": "changed"}
    assert revalidation.unchanged_target(vault, "keep", 2)[0]["revision"] == 3
    with unittest.TestCase().assertRaisesRegex(ValueError, "Package membership or source changed"):
        revalidation.manifest_snapshot(vault, move, doc)


def test_two_successive_receipt_advances_preserve_original_document_snapshot():
    vault = SnapshotVault()
    plan, doc, raw = plan_fixture()
    move = {"package": "keep", "membership_revision": 1}
    vault.revision = 2
    _, _, pins = revalidation.manifest_snapshot(vault, move, doc)
    first = dict(
        plan, **pins, membership_revision=2, membership_revision_id="r2", membership_digest="d2", operation="advance-2"
    )

    def worker_proof(current):
        return {
            "operation": current["operation"],
            "inventory_digest": current["inventory_digest"],
            "object_count": current["object_count"],
            "manifest_sha256": current["manifest"]["sha256"],
            "manifest_revision": current["manifest_revision"],
            "manifest_revision_id": current["manifest_revision_id"],
            "manifest_membership_digest": current["manifest_membership_digest"],
            "head": "b" * 40,
        }

    revalidation.validate_manifest(first, doc)
    event2 = revalidation.event_for(first, worker_proof(first), "sms-vault-worker")
    vault.moves["keep"] = {"operation": "old", "manifest": first["manifest"], "members": first["members"]}
    assert not revalidation.guard_append(vault, event2, first)
    vault.moves["keep"] = event2
    assert revalidation.guard_append(vault, event2, first)

    vault.revision = 3
    _, _, next_pins = revalidation.manifest_snapshot(vault, event2, doc)
    second = dict(
        first,
        **next_pins,
        previous_operation=event2["operation"],
        previous_revision=2,
        membership_revision=3,
        membership_revision_id="r3",
        membership_digest="d3",
        operation="advance-3",
    )
    revalidation.validate_manifest(second, doc)
    event3 = revalidation.event_for(second, worker_proof(second), "sms-vault-worker")
    assert not revalidation.guard_append(vault, event3, second)
    assert event3["membership_revision"] == 3 and event3["revalidation"]["previous_revision"] == 2
    assert event2["revalidation"]["manifest_revision"] == event3["revalidation"]["manifest_revision"] == 1
    assert event2["manifest"] == event3["manifest"] and event2["members"] == event3["members"]
    assert hashlib.sha256(raw).hexdigest() == event3["manifest"]["sha256"]
    vault.moves["keep"] = event3
    assert revalidation.guard_append(vault, event3, second)


def test_pending_apply_revalidation_requires_activated_member_and_exact_source():
    from server.api import cell_apply

    vault = SnapshotVault()
    vault.home = {"folder": "cell", "prefix": "vault/cell/"}
    pin = {"storage_scheme": "gdrive", "bucket": "drive", "key": "source", "version": "v1", "size": 10, "sha256": None}
    entry = vault.snapshots[1][1][0]
    definition = vault.snapshots[1][2]["keep"]["definition"]
    plan = {
        "cell": "fixture",
        "package": "keep",
        "home": "vault/cell/",
        "cell_folder": "cell",
        "membership_revision": 1,
        "membership_digest": "d1",
        "base_revision_id": "r0",
        "definition": definition,
        "associations": [entry],
        "source_storage": {"storage_scheme": "gdrive"},
        "files": [
            {
                "destination": "vault/cell/backup/source.xml",
                "package_id": "keep",
                "association_ids": ["a"],
                "bucket": "drive",
                "key": "source",
                "b2_version": "v1",
                "size": 10,
                "indexed_source": {},
            }
        ],
    }

    class Workspace:
        def _query(self, query, variables):
            assert variables == {"cell": "fixture", "package": "keep"}
            return ["apply"]

    class Store:
        ws = Workspace()

        def placement_records(self, cell):
            return [], []

    vault.store = Store()
    vault.verified = {"raw": {"source": pin}}
    item = {
        "path": "/cell/backup/source.xml",
        "operation": "raw",
        "role": "original",
        "association_ids": ["a"],
        "size": 10,
        "sha256": "c" * 64,
    }
    move = {"package": "keep", "membership_revision": 1, "members": [item]}
    with (
        patch.object(cell_apply, "read_pending_vault_apply", return_value=plan),
        patch.object(revalidation, "recovered_locations", return_value={}),
    ):
        revalidation.verify_original_placements(vault, move)
        vault.verified["raw"]["source"] = {**pin, "version": "different"}
        with unittest.TestCase().assertRaisesRegex(ValueError, "no exact approved placement or recovery"):
            revalidation.verify_original_placements(vault, move)
        vault.verified["raw"]["source"] = pin
        plan["membership_digest"] = "different"
        with unittest.TestCase().assertRaisesRegex(ValueError, "not activated as recorded"):
            revalidation.verify_original_placements(vault, move)
