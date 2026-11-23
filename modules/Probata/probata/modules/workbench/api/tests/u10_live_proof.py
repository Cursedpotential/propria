"""Verify U10 against the actual retained Go writer and isolated VPS PostgreSQL.

Inputs: explicit private DSN file, pinned driver path and fixture schema files.
Output: synthetic receipt JSON. Effects: creates ONLY a new wb_u10_20261021_*
database and synthetic rows; preserves all resources. Never modifies Live schema.
Run with uv on the VPS. Transport/actor scope are test adapters, not deployed HTTP.
"""
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

from app.repo import imported_pg
from app.service import bulk_review as service
from app.service.proffer_errors import ProfferError
from app.types.bulk_review import ReviewCommand, SaveSelection
from app.types.proffer import ProfferDecisionActor


async def main():
    """Create isolated fixtures, exercise production functions, and write proof.

    Inputs via explicit CLI directory. Output: JSON receipt and retained DB name.
    Effects: additive synthetic writes only through the existing native writer.
    """
    proof = Path(sys.argv[1])
    admin = (proof / "private/admin.dsn").read_text().strip()
    database = "wb_u10_20261021_" + uuid4().hex[:10]
    with psycopg.connect(admin, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))
    config = conninfo_to_dict(admin)
    config["dbname"] = database
    dsn = make_conninfo(**config)
    print(json.dumps({"isolated_database_created": database}), flush=True)
    dsn_path = proof / "private" / (database + ".dsn")
    dsn_path.write_text(dsn)
    dsn_path.chmod(0o600)
    os.environ["U10_DSN_FILE"] = str(dsn_path)
    engine = proof / "native/modules/Probata/probata/modules/engine"
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute((engine / "postgres/source_package_review_test.sql").read_text())
        connection.execute((engine / "postgres/source_package_review.sql").read_text())
        connection.execute("ALTER TABLE context.source ADD COLUMN provenance_class text")
        connection.execute("ALTER TABLE context.source_version ADD COLUMN declared_format text, ADD COLUMN original_filename text")
        for i in range(1, 24):
            connection.execute("INSERT INTO context.source(id,source_key,provenance_class) VALUES(%s,%s,'first_party_authored')",
                               (UUID(int=i), f"fixture://u10/{i}"))
            connection.execute("INSERT INTO context.source_version(id,source_id,matter_id,court_case_id,declared_format,original_filename) VALUES(%s,%s,%s,%s,%s,%s)",
                               (UUID(int=i), UUID(int=i), "33333333-3333-4333-8333-333333333333", "44444444-4444-4444-8444-444444444444",
                                "chatgpt" if i == 1 else "smsbackuprestore_sms_xml", f"U10 fixture {i}"))

    def query(statement, params):
        with psycopg.connect(dsn, row_factory=dict_row) as connection:
            return connection.execute(statement, params).fetchall()

    imported_pg._query = query
    service._scope = lambda *_: ("33333333-3333-4333-8333-333333333333", "44444444-4444-4444-8444-444444444444")
    async def verified_test_scope(mode):
        return None
    service.verify_case_scope = verified_test_scope
    lose = False
    async def native_request(method, path, **kwargs):
        nonlocal lose
        headers = kwargs["headers"]
        spec = {**kwargs["json"], "source_version_ref": path.split("/")[-2]}
        command = {"spec": spec, "uid": headers["X-authentik-uid"], "user": headers["X-authentik-username"], "key": headers["Idempotency-Key"]}
        result = await asyncio.to_thread(subprocess.run, [str(proof / "u10-native-driver")], input=json.dumps(command), text=True, capture_output=True, check=True)
        result = json.loads(result.stdout)
        if result["status"] != 201:
            raise ProfferError(result["error"], result["status"])
        if lose:
            lose = False
            raise ProfferError("synthetic response loss AFTER real commit", 502)
        return httpx.Response(201, json=result["receipt"])
    service.proffer._request = native_request
    actor = ProfferDecisionActor(subject_uid="u10-fixture-owner", username="u10-fixture-owner")
    request = SaveSelection(selection_id=uuid4(), anchor_version=UUID(int=1), query={"name_contains": "U10 fixture"}, excluded_versions=[UUID(int=6)])
    saved = await service.save_selection(request, actor, mode="LIVE")
    assert saved.matched_count == 23 and len(saved.members) == 22
    reopened = await service.read_selection(request.anchor_version, request.selection_id, mode="LIVE")
    assert saved == reopened
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute("UPDATE context.source_version SET original_filename='no longer matches' WHERE id=%s", (UUID(int=23),))
    assert await service.save_selection(request, actor, mode="LIVE") == saved
    assert len(await asyncio.to_thread(service.repo.snapshot, *service._scope("LIVE"), request.query)) == 22
    def command(version, field="hindsight", **kwargs):
        return ReviewCommand(command_id=uuid4(), subject={"source_version_ref": UUID(int=version), "source_ref": f"fixture://u10/{version}"},
                             kind=kwargs.pop("kind", "mark"), field=field, change=kwargs.pop("change", {"action":"set", "value":True}), **kwargs)
    outcomes = []
    for mark in ("hindsight", "known_original", "evidence_candidate", "send_to_surreal"):
        outcomes.append(await service.apply_command(command(1, mark), actor, mode="LIVE"))
    assert [o.status for o in outcomes] == ["applied", "applied", "rejected", "applied"]
    assert (await service.apply_command(command(2,"evidence_candidate"), actor, mode="LIVE")).status == "applied"
    retry = command(2)
    lose = True
    assert (await service.apply_command(retry, actor, mode="LIVE")).status == "unknown"
    recovered = await service.apply_command(retry, actor, mode="LIVE")
    assert recovered.status == "applied"
    assert (await service.apply_command(command(2), actor, mode="LIVE")).status == "rejected"
    revision = ""
    for value in (0, False, None):
        result = await service.apply_command(command(2, "score", kind="metadata", expected_revision=revision, change={"action":"set", "value":value}), actor, mode="LIVE")
        assert result.status == "applied", result
        revision = result.revision
        state = await service.read_state(UUID(int=2), mode="LIVE")
        observed = state.fields["metadata:score"]
        assert observed["value"] == value and type(observed["value"]) is type(value) and observed["cleared"] is False
    result = await service.apply_command(command(2, "score", kind="metadata", expected_revision=revision, change={"action":"clear"}), actor, mode="LIVE")
    assert result.status == "applied"
    assert (await service.read_state(UUID(int=2), mode="LIVE")).fields["metadata:score"]["cleared"] is True
    filtered = await asyncio.to_thread(service.repo.snapshot, *service._scope("LIVE"), request.query.model_copy(update={"marked":"hindsight"}))
    assert len(filtered) == 2
    rows = query("SELECT field_key,revision,corrected_value FROM context.source_metadata_correction ORDER BY recorded_at", {})
    assert len(rows) == 10, len(rows)
    receipt = {"database": database, "writer_commit":"5ccd35c25f36565b9d4694fcc5a8a7054db8f9ad", "saved_members":22,
               "matched_before_exclusions":23, "catalog_matches_after_change":22, "immutable_selection_reopened":True,
               "mixed_mark_outcomes":[o.status for o in outcomes], "committed_response_loss_recovered":True,
               "replay_revision":recovered.revision, "stale_refused":True, "zero_false_null_clear_distinct":True,
               "marked_filter_count":len(filtered), "correction_rows":len(rows), "rows":rows,
               "transport":"BFF -> subprocess bridge -> actual retained Go SourceMetadataStore -> isolated PostgreSQL",
               "not_proven":["production HTTP authorization", "deployed integration", "passage/result locator resolution", "owner acceptance"]}
    (proof / "postgres-proof.json").write_text(json.dumps(receipt, indent=2, default=str))
    print(json.dumps({key:value for key,value in receipt.items() if key != "rows"}, default=str))


if __name__ == "__main__":
    asyncio.run(main())
