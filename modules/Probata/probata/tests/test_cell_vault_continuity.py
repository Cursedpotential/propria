import copy

import unittest

from propria_containerkit.preview import PinnedPreviewUnavailable
from server.studio.cell_vault import CellVault


def fixture():
    """One approved source remains byte-identical while another Package is removed."""
    vault = object.__new__(CellVault)
    vault.cell = "fixture"
    vault.home = {"folder": "fixture-cell"}
    vault.revision = 2
    vault.members = {"a": "keep"}
    kept = {"association_id": "a", "decision": "include", "package_id": "keep", "source": {"version": "v1"}}
    removed = {"association_id": "b", "decision": "include", "package_id": "remove"}
    package = {"package_revision": 1}
    vault._snapshots = {
        1: ({"revision": 1, "unit_id": "r1"}, [kept, removed], {"keep": package, "remove": package}),
        2: (
            {"revision": 2, "unit_id": "r2", "parent_revision_id": "r1"},
            [copy.deepcopy(kept)],
            {"keep": package.copy()},
        ),
    }
    vault._rollovers = {}
    root = "/fixture-cell/backup/"
    base = {"library": "private", "package": "keep", "sha256": "a" * 64, "commit": "v1", "size": 10}
    manifest = {
        **base,
        "operation": "manifest",
        "path": root + ".PACK/manifest.json",
        "inventory_operations": ["metadata", "original"],
    }
    metadata = {**base, "operation": "metadata", "path": root + ".PACK/package.yaml"}
    original = {**base, "operation": "original", "path": root + "backup.xml", "association_ids": ["a"]}
    vault.verified = {
        "manifest": {**manifest, "event": "verified copy"},
        "metadata": {**metadata, "event": "verified copy"},
        "original": {**original, "event": "verified copy", "source": {"version": "old"}},
    }
    vault.latest = dict(vault.verified)
    vault.latest["original"] = {
        **vault.verified["original"],
        "event": "source removal verified",
        "source_state": "absent",
        "actor": "fixture",
        "time": "t",
    }
    move = {
        "contract": "studio.vault-move/v1",
        "event": "completed move",
        "package": "keep",
        "membership_revision": 1,
        "library": "private",
        "operation": "move",
        "actor": "fixture",
        "time": "t",
        "commit": "v1",
        "manifest": manifest,
        "members": [metadata, original],
    }
    vault.moves = {"keep": move}
    return vault, move


def test_removal_only_snapshot_keeps_verified_package():
    vault, move = fixture()
    assert vault.require_completed("keep") is move


def test_changed_retained_source_still_rejected():
    vault, _ = fixture()
    vault._snapshots[2][1][0]["source"]["version"] = "different"
    with unittest.TestCase().assertRaisesRegex(PinnedPreviewUnavailable, "current vault inventory") as error:
        vault.require_completed("keep")
    assert str(error.exception.__cause__) == "Membership changed outside removal-only revisions"


def test_valid_rollover_still_rejects_unverified_member():
    vault, _ = fixture()
    vault.verified["original"]["sha256"] = "b" * 64
    with unittest.TestCase().assertRaisesRegex(PinnedPreviewUnavailable, "current vault inventory") as error:
        vault.require_completed("keep")
    assert str(error.exception.__cause__) == "Unverified Package member"
