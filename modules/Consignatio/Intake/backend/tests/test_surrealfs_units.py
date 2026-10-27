"""Contract tests for SurrealFS logical unit references; no real services or case bytes."""

from __future__ import annotations

import asyncio
import copy
import json
from uuid import UUID

import pytest

from casebible_index.projections.surrealfs_units import (
    UnitProjectionConflict,
    UnitProjectionError,
    inspect_projected_unit,
    prepare_unit_projection,
    project_accepted_unit,
    read_projected_member,
)

UNIT_ID = "b06c64ae-a3f1-400c-aabe-94d3523b2001"
CHILD_ID = "b06c64ae-a3f1-400c-aabe-94d3523b2002"


class FakePG:
    """Act as an authorized accepted-unit PG read adapter in tests."""

    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.reads = []

    async def read_accepted_unit(self, unit_id, revision):
        self.reads.append((unit_id, revision))
        return copy.deepcopy(self.snapshot)


class FakeFS:
    """Keep SurrealFS files and directories in memory without real network operations."""

    def __init__(self, fail_after=None):
        self.nodes = {"/": None}
        self.writes = 0
        self.fail_after = fail_after

    async def exists(self, path):
        return path in self.nodes

    async def mkdir(self, path):
        assert (path.rsplit("/", 1)[0] or "/") in self.nodes
        assert path not in self.nodes
        self.nodes[path] = None

    async def write_text(self, path, content):
        if self.fail_after is not None and self.writes >= self.fail_after:
            raise ConnectionError("synthetic storage interruption")
        assert (path.rsplit("/", 1)[0] or "/") in self.nodes
        assert path not in self.nodes
        self.nodes[path] = content
        self.writes += 1

    async def read_text(self, path):
        return self.nodes[path]


def accepted():
    """Provide five type-diverse members with exact source occurrences and a missing part."""
    kinds = [
        "ai_conversation",
        "human_messaging",
        "document",
        "screenshot",
        "geodata",
    ]
    return {
        "unit_id": UNIT_ID,
        "revision": "7",
        "acceptance_state": "accepted",
        "pg_manifest_ref": "pg:catalog/unit/b06c64ae-a3f1-400c-aabe-94d3523b2001@7",
        "nested_unit_ids": [CHILD_ID],
        "missing_member_refs": ["b2:missing/associated-sidecar"],
        "members": [
            {
                "member_id": f"unit-member-{idx:02d}",
                "source_ref": f"source:{idx}",
                "source_version_ref": f"registered-source-version:{idx}",
                "source_kind": kind,
                "native_locator": f"fixture:archive/entry#{idx}",
                "originals": [
                    {
                        "provider": "b2",
                        "bucket": "synthetic-private-case-vault",
                        "key": f"source/{idx}/{kind}.bin",
                        "provider_version_id": f"4_fixture_version_{idx}",
                    }
                ],
            }
            for idx, kind in enumerate(kinds, start=1)
        ],
    }


def run(coro):
    """Execute async projection tests in a fresh private event loop."""
    return asyncio.run(coro)


def test_five_types_use_pointers_no_original_payload():
    snapshot = accepted()
    plan = prepare_unit_projection(
        snapshot, requested_unit_id=UNIT_ID, requested_revision="7", base_path="/home/test/units"
    )
    assert plan.member_count == 5
    assert plan.pinned_original_count == 5
    assert plan.unresolved_member_count == 0
    assert len(plan.files) == 6
    assert not any("bin" in path for path, _ in plan.files)
    assert all("source_return_via_authorized_resolver" in payload for _, payload in plan.files[:-1])
    manifest = json.loads(plan.files[-1][1])
    assert manifest["originals_are_copies"] is False
    assert manifest["missing_member_refs"] == ["b2:missing/associated-sidecar"]
    assert manifest["nested_unit_ids"] == [CHILD_ID]
    assert [json.loads(text)["source_kind"] for _, text in plan.files[:-1]] == [
        "ai_conversation", "human_messaging", "document", "screenshot", "geodata"
    ]


def test_project_and_retry_are_idempotent_and_preserve_older_revision():
    source = accepted()
    pg, fs = FakePG(source), FakeFS()
    first = run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    assert first.status == "projected"
    assert first.files_verified == 6
    assert first.member_count == 5
    assert first.workspace_path == "/home/test/units/" + UNIT_ID
    assert pg.reads == [(UNIT_ID, "7")]
    assert all(isinstance(value, str) for value in fs.nodes.values() if value is not None)
    before = dict(fs.nodes)
    again = run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    assert again == first
    assert fs.nodes == before
    assert fs.writes == 6

    newer = accepted()
    newer["revision"] = "8"
    newer["members"][0]["native_locator"] = "fixture:archive/new-component"
    pg.snapshot = newer
    second = run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="8", base_path="/home/test/units"
    ))
    assert second.files_verified == 6
    assert any("/revisions/7/manifest.json" in path for path in fs.nodes)
    assert any("/revisions/8/manifest.json" in path for path in fs.nodes)


def test_interrupted_projection_recovers_without_rewriting_completed_files():
    pg, fs = FakePG(accepted()), FakeFS(fail_after=2)
    with pytest.raises(ConnectionError):
        run(project_accepted_unit(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
        ))
    written = {k: v for k, v in fs.nodes.items() if v is not None}
    assert len(written) == 2
    fs.fail_after = None
    result = run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    assert result.files_verified == 6
    assert fs.writes == 6
    for key, value in written.items():
        assert fs.nodes[key] == value


def test_conflicting_same_revision_rejected_without_modifying_existing_projection():
    pg, fs = FakePG(accepted()), FakeFS()
    run(project_accepted_unit(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
        ))
    previous = dict(fs.nodes)
    pg.snapshot["members"][0]["native_locator"] = "changed:0"
    with pytest.raises(UnitProjectionConflict):
        run(project_accepted_unit(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
        ))
    assert fs.nodes == previous


@pytest.mark.parametrize("alter", [
    lambda x: x.update(acceptance_state="candidate"),
    lambda x: x.update(unit_id=CHILD_ID),
    lambda x: x.update(revision="8"),
    lambda x: x["members"][0].update(source_version_ref=""),
    lambda x: x["members"][0].update(member_id="unit-member-02"),
    lambda x: x["members"][0].update(originals=[{
        "provider": "b2", "bucket": "vault", "key": "file", "provider_version_id": "",
    }]),
    lambda x: x["members"][0].update(originals="not a list"),
    lambda x: x.update(nested_unit_ids=[UNIT_ID]),
])
def test_invalid_or_unaccepted_readbacks_do_not_write_anything(alter):
    pg, fs = FakePG(accepted()), FakeFS()
    alter(pg.snapshot)
    with pytest.raises(UnitProjectionError):
        run(project_accepted_unit(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
        ))
    assert fs.nodes == {"/": None}
    assert fs.writes == 0


def test_unresolved_source_still_visible_not_guessed_as_b2_version():
    snapshot = accepted()
    snapshot["members"][0]["originals"] = []
    pg, fs = FakePG(snapshot), FakeFS()
    receipt = run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    assert receipt.unresolved_member_count == 1
    unresolved_files = [
        json.loads(content) for path, content in fs.nodes.items()
        if path.endswith(".source.json") and content is not None
    ]
    assert any(
        p["source_availability"] == "requires_original_resolution" and p["originals"] == []
        for p in unresolved_files
    )


@pytest.mark.parametrize(
    "path", ["/", "/home/../units", "/home//units", "relative/units", "/bad\\units"]
)
def test_untrusted_workspace_roots_rejected(path):
    with pytest.raises(UnitProjectionError):
        prepare_unit_projection(
            accepted(), requested_unit_id=UNIT_ID, requested_revision="7", base_path=path
        )


def test_requested_identity_is_strictly_canonical():
    with pytest.raises(UnitProjectionError):
        prepare_unit_projection(
            accepted(), requested_unit_id=UNIT_ID.upper(), requested_revision="7",
            base_path="/home/test/units"
        )
    assert UUID(UNIT_ID).int != 0

def test_conflict_preflight_cannot_add_partial_new_member():
    """Reject a reordered same-revision manifest before adding a new pointer."""
    pg, fs = FakePG(accepted()), FakeFS()
    run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    saved = dict(fs.nodes)
    new = accepted()
    new["members"].insert(0, {
        "member_id": "a-before-existing",
        "source_ref": "source:new",
        "source_version_ref": "registered-source-version:new",
        "source_kind": "document",
        "native_locator": "fixture:new",
        "originals": [],
    })
    pg.snapshot = new
    with pytest.raises(UnitProjectionConflict):
        run(project_accepted_unit(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
        ))
    assert fs.nodes == saved


def test_cold_read_after_reopen_verifies_complete_unit_without_any_new_writes():
    """A newly opened reader can verify a persisted unit without re-running publication."""
    pg, fs = FakePG(accepted()), FakeFS()
    run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    reopened = FakeFS()
    reopened.nodes = copy.deepcopy(fs.nodes)
    first = run(inspect_projected_unit(
        reopened, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    assert first.status == "verified" and first.files_verified == 6
    assert first.member_count == 5
    assert reopened.writes == 0
    assert len(pg.reads) == 2


def test_selected_member_returns_exact_version_pinned_pointer_without_reading_b2():
    """Source return needs explicit native locators and B2 version, never a guessed path."""
    pg, fs = FakePG(accepted()), FakeFS()
    run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    pointer = run(read_projected_member(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units",
        member_id="unit-member-04",
    ))
    assert pointer["source_kind"] == "screenshot"
    assert pointer["native_locator"] == "fixture:archive/entry#4"
    assert pointer["originals"] == [{
        "provider": "b2", "bucket": "synthetic-private-case-vault",
        "key": "source/4/screenshot.bin", "provider_version_id": "4_fixture_version_4",
    }]
    assert pointer["read_mode"] == "source_return_via_authorized_resolver"
    assert fs.writes == 6


def test_cold_read_rejects_incomplete_or_modified_file_without_repairing_it():
    """Cold reads cannot conceal an absent original pointer by regenerating it."""
    pg, fs = FakePG(accepted()), FakeFS()
    run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    pointer_path = next(p for p in fs.nodes if p.endswith("/members/000000.source.json"))
    original = fs.nodes.pop(pointer_path)
    with pytest.raises(UnitProjectionError, match="incomplete"):
        run(inspect_projected_unit(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
        ))
    assert pointer_path not in fs.nodes
    fs.nodes[pointer_path] = original + " "
    with pytest.raises(UnitProjectionConflict):
        run(inspect_projected_unit(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
        ))
    assert fs.writes == 6


def test_source_open_rejects_incomplete_manifest_and_forged_member():
    """No selection by basename or stale B2 identity can bypass the accepted manifest."""
    pg, fs = FakePG(accepted()), FakeFS()
    run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    manifest_path = next(p for p in fs.nodes if p.endswith("/revisions/7/manifest.json"))
    manifest = fs.nodes.pop(manifest_path)
    with pytest.raises(UnitProjectionError, match="incomplete"):
        run(read_projected_member(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units",
            member_id="unit-member-01",
        ))
    fs.nodes[manifest_path] = manifest
    with pytest.raises(UnitProjectionError, match="not in"):
        run(read_projected_member(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units",
            member_id="image.jpg",
        ))
    fs.nodes[manifest_path] = manifest.replace("accepted", "unverified", 1)
    with pytest.raises(UnitProjectionConflict):
        run(read_projected_member(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units",
            member_id="unit-member-01",
        ))


def test_cold_read_fails_if_pg_acceptance_was_changed_or_is_no_longer_visible():
    """Accepted PG membership is rechecked on every independent SurrealFS read."""
    snapshot = accepted()
    pg, fs = FakePG(snapshot), FakeFS()
    run(project_accepted_unit(
        fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
    ))
    pg.snapshot = None
    with pytest.raises(UnitProjectionError):
        run(inspect_projected_unit(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
        ))
    pg.snapshot = accepted()
    pg.snapshot["members"][0]["originals"][0]["provider_version_id"] = "4_modified"
    with pytest.raises(UnitProjectionConflict):
        run(inspect_projected_unit(
            fs, pg, unit_id=UNIT_ID, revision="7", base_path="/home/test/units"
        ))
