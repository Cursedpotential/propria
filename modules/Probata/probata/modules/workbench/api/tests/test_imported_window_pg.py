"""Exercise retained anchor membership and dense paging with actual PostgreSQL queries.

Opt in only through an explicit parent-assigned U05 target and two empty, owned
schemas with preconfigured reader privileges. Tables are retained for readback.
No schema/role allocation, grants, cleanup or rerun fallback is performed.
SQL schema names are rebound explicitly;
production repository SELECTs, keysets and service projection run unchanged.
"""
import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from .u05_pg_assignment import bind_schemas, load_assignment
from app.repo import imported_pg as pg
from app.service import imported as service

MATTER = str(UUID(int=5001))
OTHER_MATTER = str(UUID(int=5002))
EXPORT = "b2://synthetic/u05/export.xml"
NOW = datetime(2026, 10, 26, tzinfo=UTC)

def row_id(n):
    """Return a deterministic synthetic message UUID, with no canonical identity."""
    return str(UUID(int=10000+n))

@pytest.fixture(scope="module")
def database():
    """Populate only a parent-assigned empty pair of U05 schemas and retain all rows.

    Inputs: WB_U05_PG_ASSIGNMENT_FILE; separate setup/read password file references.
    Outputs: validated target. Effects: eight tables and 304 synthetic rows on opt-in.
    Pick only after explicit target/capacity reservation; never allocate or clean up.
    """
    assignment_file = os.environ.get("WB_U05_PG_ASSIGNMENT_FILE")
    if not assignment_file:
        pytest.skip("requires explicit parent-owned U05 PostgreSQL assignment; no target defaults")
    target = load_assignment(assignment_file)
    import psycopg
    def connect(role):
        return psycopg.connect(host=target["host"], port=target["port"], dbname=target["database"],
                              user=target[role + "_role"],
                              password=Path(target[role + "_password_file"]).read_text().strip(),
                              connect_timeout=5)
    # Verify BOTH identities and privilege bounds before any DDL or data write.
    for role in ("setup", "read"):
        with connect(role) as conn:
            identity = conn.execute("SELECT current_database(), current_user, inet_server_addr()::text, inet_server_port()").fetchone()
            assert identity == (target["database"], target[role + "_role"], target["expected_server_address"], target["port"])
            privileges = conn.execute("SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls FROM pg_roles WHERE rolname=current_user").fetchone()
            assert privileges == (False, False, False, False), "administrative roles are forbidden"
    with connect("setup") as conn:
        for schema in (target["context_schema"], target["working_schema"]):
            owner = conn.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname=%s", (schema,)).fetchone()
            assert owner == (target["setup_role"],), "parent must assign existing U05-owned schemas"
            assert conn.execute("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=%s", (schema,)).fetchone()[0] == 0, "nonempty schema: refuse rerun"
            assert conn.execute("SELECT has_schema_privilege(%s,%s,'USAGE')", (target["read_role"], schema)).fetchone()[0], "parent must provision reader usage"
        def execute(sql, args=None):
            return conn.execute(bind_schemas(sql, target), args)
        execute("""
        CREATE TABLE wb_u05_context.source(id uuid PRIMARY KEY, source_key text);
        CREATE TABLE wb_u05_context.source_version(id uuid PRIMARY KEY, source_id uuid, matter_id uuid, acquired_at timestamptz, version_ordinal int);
        CREATE TABLE wb_u05_context.activity_execution(id uuid, source_version_id uuid, activity_name text);
        CREATE TABLE wb_u05_context.activity_receipt(activity_execution_id uuid,status text);
        CREATE TABLE wb_u05_context.normalized_record_identity(id uuid PRIMARY KEY, source_version_id uuid, normalized_generation_id uuid, record_ordinal int, occurred_at timestamptz, record_type text, normalized_payload jsonb);
        CREATE TABLE wb_u05_context.proffer_preview_snapshot(normalized_generation_id uuid, preview_handle text,snapshot_seq int);
        CREATE TABLE wb_u05_working.message_projection_route(normalized_record_id uuid, projection_kind text);
        CREATE TABLE wb_u05_working.message(id uuid, has_attachments boolean, attachment_count int);
        """)
        for n,(matter,key,conv) in enumerate([(MATTER,EXPORT,"thread"),(MATTER,EXPORT,"foreign"),(MATTER,"b2://synthetic/other.xml","thread"),(OTHER_MATTER,EXPORT,"thread")],1):
            sid=str(UUID(int=n))
            execute("INSERT INTO wb_u05_context.source VALUES (%s,%s)",(sid,f"{key}.derived/threads/{conv}.ndjson"))
            execute("INSERT INTO wb_u05_context.source_version VALUES (%s,%s,%s,%s,1)",(sid,sid,matter,NOW))
        for n in range(1,305):
            source = 1 if n<=301 else n-300
            # A dense window, timestamp ties and identical bodies remain distinct records.
            at=NOW+timedelta(seconds=n//3)
            participants=([{"role":"sender","identifier":"self"}] if n%3==0 else
                          [{"role":"sender","identifier":"+12025550100"},{"role":"recipient","identifier":"self"}] if n%3==1 else [])
            payload=json.dumps({"content":{"body":"Repeated synthetic text"},"participants":participants})
            execute("INSERT INTO wb_u05_context.normalized_record_identity VALUES (%s,%s,%s,%s,%s,'message',%s)",
                         (row_id(n),str(UUID(int=source)),str(UUID(int=9001)),None if n==150 else n,at,payload))
        for schema, tables in ((target["context_schema"], ("source", "source_version", "activity_execution", "activity_receipt", "normalized_record_identity", "proffer_preview_snapshot")),
                               (target["working_schema"], ("message_projection_route", "message"))):
            for table in tables:
                assert conn.execute("SELECT has_table_privilege(%s,%s,'SELECT')", (target["read_role"], f"{schema}.{table}")).fetchone()[0], "parent must provision reader default SELECT privileges"
    return target

@pytest.fixture
def real_reads(database,monkeypatch):
    """Bind only schema names and source/identity metadata; execute real repository SQL."""
    target=database
    for name,value in dict(imported_pg_host=target["host"],imported_pg_database=target["database"],imported_pg_user=target["read_role"],imported_pg_port=target["port"],imported_pg_password_file=target["read_password_file"]).items():
        monkeypatch.setattr(pg.settings,name,value)
    original=pg._query
    monkeypatch.setattr(pg,"_query",lambda sql,args: original(sql.replace("context.",target["context_schema"]+".").replace("working.",target["working_schema"]+"."),args))
    monkeypatch.setattr(service,"live_matter",lambda:MATTER)
    monkeypatch.setattr(service,"_people",lambda:service._People([]))
    async def exports():
        return [dict(export_key=EXPORT,id="synthetic-source",file_name="synthetic.xml",format="SMS",device=None,owner=None,owner_name=None)],True
    monkeypatch.setattr(service,"_exports",exports)


def window(**kwargs):
    """Read through the actual service with a synthetic thread and bounded defaults."""
    return asyncio.run(service.thread_messages(service.encode_id(EXPORT,"thread"),**(dict(cursor=None,direction="before",limit=40,around=None)|kwargs)))


def test_dense_anchor_and_bidirectional_roundtrip(real_reads):
    """The anchor survives >60 newer rows in 12h and both page directions round-trip."""
    center=window(around=row_id(150))
    ids=[x["id"] for x in center["items"]]
    assert len(ids)==40 and row_id(150) in ids
    assert center["items"][20]["attribution"]["record_ordinal"] is None
    assert center["older_cursor"] and center["newer_cursor"]
    earlier=window(cursor=center["older_cursor"])
    later=window(cursor=center["newer_cursor"],direction="after")
    assert len(earlier["items"])==40 and len(later["items"])==40
    assert not set(ids)&{x["id"] for x in earlier["items"]+later["items"]}
    assert [x["id"] for x in window(cursor=earlier["newer_cursor"],direction="after")["items"]]==ids
    assert [x["id"] for x in window(cursor=later["older_cursor"])["items"]]==ids
    assert len({x["body"] for x in center["items"]})==1
    assert len(set(ids))==40

@pytest.mark.parametrize("anchor",[row_id(302),row_id(303),row_id(304),row_id(999)])
def test_foreign_and_absent_anchor_fail(real_reads,anchor):
    """Other thread/export/matter and nonexistent IDs cannot supply an anchor."""
    with pytest.raises(service.ImportedError) as error:
        window(around=anchor)
    assert error.value.status==404

@pytest.mark.parametrize("n",[1,301])
def test_boundary_anchor_and_single_row_window(real_reads,n):
    """The exact row stays present at either end, including limit one."""
    result=window(around=row_id(n),limit=1)
    assert [x["id"] for x in result["items"]]==[row_id(n)]
    assert bool(result["older_cursor"])==(n!=1)
    assert bool(result["newer_cursor"])==(n!=301)


def test_full_paging_preserves_ties_ordinals_and_direction(real_reads):
    """Read all 301 records once via keysets without text/time deduplication."""
    result=window(); seen=[]
    while True:
        seen=result["items"]+seen
        if not result["older_cursor"]:break
        result=window(cursor=result["older_cursor"])
    assert [x["id"] for x in seen]==[row_id(n) for n in range(1,302)]
    assert {x["attribution"]["direction"] for x in seen}=={"sent","received","unknown"}
    assert seen[148]["attribution"]["record_ordinal"]==149


@pytest.fixture
def synthetic_repo(monkeypatch):
    """Exercise actual service window logic with explicit synthetic repository responses.

    This is distinct from real_reads above and proves no SQL or authentication.
    """
    from types import SimpleNamespace
    rows=[]
    for n in range(1,302):
        rows.append(dict(id=row_id(n),occurred_at=NOW+timedelta(seconds=n//3),body="Repeated synthetic text",
                         participants=[],projection_kind=None,attachment_count=0,has_attachments=False,
                         certainty="exact",record_ordinal=None if n==150 else n))
    def messages(matter,export,conv,*,ts,row_id,direction,limit,inclusive=False):
        assert (matter,export,conv)==(MATTER,EXPORT,"thread")
        found=rows
        if ts:
            boundary=(datetime.fromisoformat(ts),row_id)
            found=[r for r in rows if ((r["occurred_at"],r["id"])<=boundary if inclusive else (r["occurred_at"],r["id"])<boundary)] if direction=="before" else [r for r in rows if ((r["occurred_at"],r["id"])>=boundary if inclusive else (r["occurred_at"],r["id"])>boundary)]
        return (list(reversed(found)) if direction=="before" else found)[:limit+1]
    def anchor(matter,record,export,conv):
        assert (matter,export,conv)==(MATTER,EXPORT,"thread")
        return next((r for r in rows if r["id"]==record),None)
    monkeypatch.setattr(service,"pg",SimpleNamespace(messages=messages,message_time=anchor))
    monkeypatch.setattr(service,"live_matter",lambda:MATTER)
    monkeypatch.setattr(service,"_people",lambda:service._People([]))
    async def exports():
        return [dict(export_key=EXPORT,id="synthetic-source",file_name="synthetic.xml",format="SMS",device=None,owner=None,owner_name=None)],True
    monkeypatch.setattr(service,"_exports",exports)


def test_service_dense_anchor_and_reverse_boundaries(synthetic_repo):
    """The real service centers an exact row and issues inverse cursors after eviction."""
    test_dense_anchor_and_bidirectional_roundtrip(None)

@pytest.mark.parametrize("n",[1,301])
def test_service_edge_and_limit_one(synthetic_repo,n):
    """The service preserves exact endpoints with the smallest supported window."""
    test_boundary_anchor_and_single_row_window(None,n)

@pytest.mark.parametrize("anchor",[row_id(302),row_id(999)])
def test_service_missing_anchor_does_not_fallback(synthetic_repo,anchor):
    """The service fails before returning unrelated rows if membership lookup fails."""
    test_foreign_and_absent_anchor_fail(None,anchor)


def test_legacy_password_switch_cannot_enable_database(monkeypatch):
    """An old password-only environment setting cannot enable the real PG fixture."""
    monkeypatch.delenv("WB_U05_PG_ASSIGNMENT_FILE", raising=False)
    monkeypatch.setenv("WB_U05_PASSWORD_FILE", "must-not-be-read")
    with pytest.raises(pytest.skip.Exception, match="no target defaults"):
        database.__wrapped__()
