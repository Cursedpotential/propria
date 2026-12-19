"""Private Geo connections. Credentials stay in the service account's protected home."""
import uuid
from typing import Any
import httpx
from pydantic import Field
from registry import operation, Model, Text
from spatial import Empty
from runtime_config import deployment, endpoint, load_config, secret, surreal_connection

CONFIG = load_config()


class Profile(Model):
    name: str
    label: str
    engine: str
    operations: list[str]


class Profiles(Model):
    deployments: list[Profile]


class Selection(Model):
    name: Text


class Connected(Profile):
    status: str
    tables: list[str]
    version: str | None = None


class Target(Model):
    name: Text


class Statement(Target):
    query: Text
    parameters: dict[str, Any] = Field(default_factory=dict)


class Results(Target):
    statements: list[dict[str, Any]]


class Verification(Target):
    created: bool
    updated: bool
    deleted: bool
    rolled_back: bool


profiles = {
    name: Profile(
        name=name,
        label=binding["label"],
        engine="SurrealDB" if binding["engine"] == "surrealdb" else "PostgreSQL via Dawarich",
        operations=["connect", "query", "verify_writes"] if binding["engine"] == "surrealdb" else ["connect"],
    )
    for name, binding in CONFIG["deployments"].items()
}


@operation({})
def deployments(x: Empty) -> Profiles:
    """List private deployments and the operations each exposes. Use connect to check authentication."""
    return Profiles(deployments=list(profiles.values()))


def rpc(name, method, params):
    binding = deployment(CONFIG, name, engine="surrealdb")
    url, headers, auth = surreal_connection(binding)
    try:
        response = httpx.post(
            url, headers=headers, auth=auth,
            json={"method": method, "params": params, "id": 1},
            timeout=25, trust_env=False, follow_redirects=False,
        )
    except httpx.HTTPError:
        raise ValueError("Geo transport failed. Check the database before retrying a write.") from None
    if response.status_code != 200:
        raise ValueError(f"Geo deployment {name} HTTP {response.status_code}. Check the write outcome before retrying.")
    body = response.json()
    if "error" in body or "result" not in body:
        raise ValueError(f"Database RPC failed for Geo deployment {name}. Check permissions and statement status.")
    return body["result"]


def checked(rows):
    if not isinstance(rows, list):
        raise ValueError("Unexpected query response. Check write outcome before retrying.")
    for i, row in enumerate(rows):
        if row.get("status") != "OK":
            raise ValueError(f"Statement {i+1} failed. Other statements may have committed. {str(row.get('result'))[:300]}")
    return rows


def tables(name):
    rows = checked(rpc(name, "query", ["RETURN [session::ns(), session::db()]; INFO FOR DB;", {}]))
    binding = deployment(CONFIG, name, engine="surrealdb")
    if rows[0]["result"] != [binding["namespace"], binding["database"]]:
        raise ValueError("Database scope mismatch")
    return sorted(rows[1]["result"]["tables"])


@operation(dict(name="configured-profile"))
def connect(x: Selection) -> Connected:
    """Authenticate and return the selected database's tables. Run verify_writes to validate transactional writes."""
    binding = deployment(CONFIG, x.name)
    profile = profiles[x.name].model_dump()
    if binding["engine"] == "dawarich":
        r = httpx.get(endpoint(binding, "places_url"),
                      headers={"Authorization": "Bearer " + secret(binding, "token_file")},
                      timeout=12, trust_env=False, follow_redirects=False)
        if r.status_code != 200 or not isinstance(r.json(), list):
            raise ValueError(f"Dawarich places API did not authenticate or return a list (HTTP {r.status_code})")
        return Connected(**profile, tables=[], status="Places API authenticated")
    return Connected(**profile, status="Database authenticated", tables=tables(x.name),
                     version=rpc(x.name, "version", []))


@operation(dict(name="configured-profile", query="RETURN [session::ns(), session::db(), $value];", parameters={"value": 42}))
def query(x: Statement) -> Results:
    """Run parameterized SurrealQL on the selected configured database. SELECT, CREATE, INSERT, UPDATE, UPSERT, RELATE, DELETE and DDL use database permissions. Writes persist. Use explicit transactions for atomic changes. Check prior results before retrying."""
    return Results(name=x.name, statements=checked(rpc(x.name, "query", [x.query, x.parameters])))


@operation(dict(name="configured-profile"))
def verify_writes(x: Target) -> Verification:
    """Test create, readback, update, readback and delete in a transaction rolled back before checking cleanup."""
    table = "geo_validation_" + uuid.uuid4().hex
    proof = "verified_" + uuid.uuid4().hex
    sql = f"""BEGIN TRANSACTION;
    DEFINE TABLE {table} SCHEMALESS;
    CREATE {table}:check SET step=1;
    LET $before=(SELECT VALUE step FROM ONLY {table}:check);
    UPDATE {table}:check SET step=2;
    LET $after=(SELECT VALUE step FROM ONLY {table}:check);
    DELETE {table}:check;
    LET $gone=(SELECT * FROM {table}:check);
    IF $before = 1 AND $after = 2 AND array::len($gone) = 0 {{ THROW $proof; }};
    CANCEL TRANSACTION;"""
    rows = rpc(x.name, "query", [sql, {"proof": proof}])
    if table in tables(x.name):
        raise ValueError("Rollback verification failed for " + table)
    if not any(r.get("status") == "ERR" and str(r.get("result")).endswith(proof) for r in rows):
        raise ValueError("Write verification failed. Check database permissions and transaction support.")
    return Verification(name=x.name, created=True, updated=True, deleted=True, rolled_back=True)
