"""Container Studio Accept (plan C4): catalog rows and the si mark, against real embedded SurrealDB.

The bundle mirrors what Container Studio's ``unit_bundle`` stages for a phone set. Accepting it
twice must leave one
container row at revision 1; a changed bundle advances the revision and keeps the container key.
The si mark SQL is
checked as text; the live proof against casebible runs on the server (plan C4 §5).
"""

from __future__ import annotations

import json

import pytest
from container_fixtures import embedded_store, patch_sessions
from surrealdb import RecordID
from temporalio.exceptions import ApplicationError

from casebible_index.investigation import container_accept as accept
from casebible_index.investigation import container_catalog as catalog
from casebible_index.investigation import container_move

MATTER = "8c1d3c55-0000-4000-8000-000000000001"
V1 = "archive/vault/v1/Evidence/Phone Records/+19062044529 - Jake/"


def bundle(extra_member: bool = False, unpinned: bool = False) -> dict:
    """A kept phone package with three pinned files (one archive); ``unpinned`` adds a local file with no B2 version."""
    files = [
        ("+19062044529.zip", "4_zA"),
        ("+19062044529.txt", "4_zB"),
        ("attachments/IMG_7196.PNG", "4_zC"),
    ]
    if extra_member:
        files.append(("attachments/IMG_9999.PNG", "4_zD"))
    occurrences = [
        {
            "unit_id": f"o{i}",
            "container_id": "ctr_564ca30cba9308c00f2b9bc6",
            "package_id": None,
            "uri": f"b2://salem-data/{V1}{path}",
            "path": path,
            "role": "container_source",
            "payload": {"size": 10 + i, "version_id": version, "metadata": {"sha1": f"s{i}"}},
        }
        for i, (path, version) in enumerate(files)
    ]
    if unpinned:
        occurrences.append(
        {
            "unit_id": "local",
            "container_id": "ctr_564ca30cba9308c00f2b9bc6",
            "package_id": None,
            "uri": "/mnt/b2-vault-v1/x/notes.txt",
            "path": "notes.txt",
            "role": "container_source",
            "payload": {"size": 3, "version_id": None, "metadata": {}},
        }
    )
    occurrences += [
        {
            "unit_id": f"m{i}",
            "container_id": "ctr_564ca30cba9308c00f2b9bc6",
            "package_id": "pkg_jake",
            "uri": f"b2://salem-data/{V1}{path}",
            "path": path,
            "role": "transcript",
        }
        for i, (path, _) in enumerate(files[1:])
    ]
    return {
        "contract": accept.UNIT_CONTRACT,
        "schema_version": "1.0.0",
        "container": {
            "id": "ctr_564ca30cba9308c00f2b9bc6",
            "provider": "phone",
            "export_key": "+19062044529",
            "account_id": None,
            "confidence": "high",
            "identity_basis": "phone_number",
            "extracted_roots": [V1],
            "archives": [],
            "classification": "export_collection",
        },
        "packages": [
            {
                "id": "pkg_jake",
                "container_id": "ctr_564ca30cba9308c00f2b9bc6",
                "kind": "conversation",
                "group_key": "+19062044529",
                "confidence": "high",
                "selection": "keep",
                "unresolved": [],
            }
        ],
        "occurrences": occurrences,
        "findings": [
            {"code": "expected_not_found", "container_id": "ctr_564ca30cba9308c00f2b9bc6"}
        ],
        "relationships": [],
        "publication_policy": "selected_packages_only",
        "source_files_modified": False,
    }


def command(b: dict) -> dict:
    """An Accept command for bundle ``b``, after its whole-container move was verified (9ed1456f)."""
    digest = accept.bundle_hash(b)
    return {
        "subject": "subject_test",
        "matter_id": MATTER,
        "outbox_id": digest[:32],
        "bundle_hash": digest,
        "container_id": b["container"]["id"],
        "bundle_version": "v-" + digest[:12],
        "transfer_version": "moved-" + digest[:12],
        "activity_task_queue": "superindex",
    }


class FakeVault:
    """The staged-bundle reads accept.read_import makes, served from memory: {(key, version): document}."""

    documents: dict[tuple[str, str], dict] = {}
    current: dict[str, str] = {}

    def __init__(self, credentials, bucket, client):
        self.bucket = bucket

    async def head_optional(self, key: str, version: str = ""):
        doc = self.documents.get((key, version))
        if doc is not None:
            return {"size": len(json.dumps(doc)), "version": version}
        if not version and key in self.current:
            return {"version": self.current[key]}
        return None  # a moved source version is gone

    async def read_document(self, key: str, version: str):
        return self.documents[(key, version)]


def patch_vault(monkeypatch) -> None:
    """Serve staged bundles from FakeVault instead of B2 (byline: Claude Code · Opus 5.5 · 2026-11-04)."""
    monkeypatch.setattr(FakeVault, "documents", {})
    monkeypatch.setattr(FakeVault, "current", {})
    monkeypatch.setattr(accept.container_move, "CaseVaultStore", FakeVault)
    monkeypatch.setattr(accept, "write_credentials", lambda *args, **kwargs: {})


async def store_import(store, cmd: dict, b: dict) -> None:
    """Stage bundle ``b`` where the kit puts it (the outbox key in B2, at the command's exact version) and,
    when the bundle can be moved, the verified move: the transfer receipt and each member's Case Vault copy."""
    key = f"archive/.propria/runtime/container-studio/outbox/{cmd['outbox_id']}/{cmd['bundle_hash']}.json"
    FakeVault.documents[(key, cmd["bundle_version"])] = json.loads(json.dumps(b, ensure_ascii=False))
    try:
        identity, members = accept.move_plan(b, cmd["matter_id"], cmd["outbox_id"], cmd["bundle_hash"])
    except ApplicationError:
        return  # accept must refuse this bundle; there is no move to fake
    rows = [{**m, "destination_version": "dv-" + m["b2_version"], "sha256": "0" * 64} for m in members]
    receipt = {**identity, "members": rows}
    FakeVault.documents[(container_move.receipt_key(identity["home"]), cmd["transfer_version"])] = receipt
    for row in rows:
        FakeVault.current[row["destination"]] = row["destination_version"]


def test_hash_matches_the_kit_format():
    b = {"b": [1, "é"], "a": {"z": None}}
    assert (
        accept.bundle_hash(b)
        == __import__("hashlib").sha256('{"a":{"z":null},"b":[1,"é"]}'.encode()).hexdigest()
    )


def test_destination_follows_the_case_vault_layout():
    dest = accept.destination(bundle()["container"])
    assert dest == (
        "vault/propria-containers/messaging/phone-transcripts/+19062044529__564ca3/"
    )
    assert accept.type_folder("facebook_meta") == "exports/facebook"
    assert accept.type_folder("SNAPCHAT") == "exports/snapchat"
    assert accept.type_folder("google_takeout") == "exports/google-takeout"
    with pytest.raises(ApplicationError, match="classify it"):
        accept.destination({"id": "ctr_x", "provider": "generic"})


def test_members_plan_archives_under_compressed_and_keep_unpinned_files():
    rows = {r["path"]: r for r in accept.member_rows(bundle(unpinned=True), "D/")}
    assert rows["+19062044529.zip"]["destination"] == "D/compressed/+19062044529.zip"
    assert (
        rows["attachments/IMG_7196.PNG"]["destination"] == "D/uncompressed/attachments/IMG_7196.PNG"
    )
    assert rows["notes.txt"]["status"] == "unpinned" and rows["notes.txt"]["key"] == ""
    assert rows["+19062044529.txt"]["key"] == V1 + "+19062044529.txt"


def test_si_mark_skips_unpinned_copies_and_quotes_every_value():
    b = bundle()
    members = accept.member_rows(b, accept.destination(b["container"]))
    rows = accept.mark_rows(b, MATTER, "ob1", members)
    assert len(rows) == 3 and all(r[2] for r in rows)
    owners = {r[1].rsplit("/", 1)[-1]: json.loads(r[4]) for r in rows}
    assert owners["+19062044529.zip"] == []  # a container file outside the kept package
    assert owners["IMG_7196.PNG"] == [accept.package_unit_id(MATTER, "pkg_jake")]
    sql = accept.upsert_sql([("salem-data", "a'b", "v", "c", "[]", "d", "o", "m")])
    assert (
        "'a''b'" in sql and "'[]'::jsonb" in sql and "ON CONFLICT (bucket, key, version_id)" in sql
    )


def test_package_unit_id_is_independent_of_the_subject():
    assert accept.package_unit_id(MATTER, "pkg") == accept.package_unit_id(MATTER, "pkg")
    assert accept.package_unit_id(MATTER, "pkg") != accept.package_unit_id("other", "pkg")


@pytest.mark.asyncio
async def test_accept_twice_writes_one_container_and_a_change_advances_it(monkeypatch):
    async with embedded_store() as store:
        monkeypatch.setattr(accept, "graph_session", _session(store))
        patch_sessions(monkeypatch, store)
        patch_vault(monkeypatch)
        first = bundle()
        cmd = command(first)
        await store_import(store, cmd, first)

        one = await accept.accept_container_rows(cmd)
        two = await accept.accept_container_rows(cmd)
        assert one == two and one["catalog_revision"] == 1 and one["member_count"] == 3
        row = await catalog.get_container(store, MATTER, first["container"]["id"])
        assert row["revision"] == 1 and row["planned_home"] == one["destination"]
        assert (
            row["unpinned_count"] == 0 and row["missing_count"] == 1 and row["package_count"] == 1
        )
        units = (
            await store._query(
                "SELECT * FROM context_unit_catalog WHERE container_id = $c;",
                {"c": first["container"]["id"]},
            )
        )[0]
        assert len(units) == 1 and units[0]["unit_id"] == one["unit_ids"]["pkg_jake"]
        declaration = json.loads(units[0]["payload_json"])["declaration"]
        assert declaration["boundary"] == "atomic-package" and declaration["member_count"] == 2
        assert declaration["home"]["key"] == one["destination"]

        changed = bundle(extra_member=True)
        cmd2 = command(changed)
        await store_import(store, cmd2, changed)
        three = await accept.accept_container_rows(cmd2)
        assert three["catalog_revision"] == 2 and three["unit_ids"] == one["unit_ids"]
        row = await catalog.get_container(store, MATTER, first["container"]["id"])
        assert row["revision"] == 2 and row["member_count"] == 4


@pytest.mark.asyncio
async def test_a_tampered_import_is_refused(monkeypatch):
    async with embedded_store() as store:
        monkeypatch.setattr(accept, "graph_session", _session(store))
        patch_vault(monkeypatch)
        b = bundle()
        cmd = command(b)
        b["container"]["export_key"] = "edited"
        await store_import(store, cmd, b)
        with pytest.raises(ApplicationError, match="SHA-256"):
            await accept.accept_container_rows(cmd)
        with pytest.raises(ApplicationError, match="missing"):
            await accept.accept_container_rows({**cmd, "outbox_id": "0" * 32})


def _session(store):
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def session(subject: str):
        yield store, None, None

    return session
# Byline: Claude Code · Opus 5.5 · 2026-11-12 (fixtures follow the B2 prefix rename consignatio/ -> archive/)
