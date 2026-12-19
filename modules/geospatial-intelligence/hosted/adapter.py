"""Private deployment registry; all connection settings are operator configuration."""
import json
import os
import re
import uuid
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import Field, model_validator

from registry import operation, Model, Text
from spatial import Empty


class ConnectionConfig(Model):
    profile: Text
    engine: Literal["surrealdb", "dawarich"]
    endpoint: Text
    username: str | None = None
    credential_file: Text
    credential_prefix: str = ""
    auth_namespace: str | None = None
    auth_database: str | None = None

    @model_validator(mode="after")
    def validate_config(self):
        identifier(self.profile)
        if self.engine == "surrealdb":
            if not self.username:
                raise ValueError("SurrealDB username required")
            if self.auth_database and not self.auth_namespace:
                raise ValueError("Database auth requires a namespace")
            for value in (self.auth_namespace, self.auth_database):
                if value:
                    identifier(value)
        url = httpx.URL(self.endpoint)
        if url.scheme not in ("http", "https") or not url.host or url.userinfo:
            raise ValueError("Configure an HTTP(S) endpoint without embedded credentials")
        return self


class ConnectionRegistry(Model):
    connections: list[ConnectionConfig]
    gateway_key_file: str | None = None
    allowed_hosts: list[str] = Field(default_factory=list)
    allowed_origins: list[str] = Field(default_factory=list)


def identifier(value):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", value):
        raise ValueError("Invalid profile, namespace or database identifier")
    return value


def registry_config():
    # The service home is an operator-managed mount; callers may explicitly override the file.
    path = Path(os.environ.get("GEO_CONNECTIONS_FILE", str(Path.home() / "connections.json")))
    return ConnectionRegistry.model_validate_json(path.read_text())


def configured():
    entries = registry_config().connections
    result = {entry.profile: entry for entry in entries}
    if len(result) != len(entries):
        raise ValueError("Duplicate connection profile")
    return result


def credential(config):
    text = Path(config.credential_file).read_text().strip()
    if config.credential_prefix and not text.startswith(config.credential_prefix):
        raise ValueError("Configured credential prefix does not match")
    value = text.removeprefix(config.credential_prefix)
    if not value:
        raise ValueError("Configured credential is empty")
    return value


class Profile(Model):
    name: str
    label: str
    engine: str
    profile: str
    namespace: str | None = None
    database: str | None = None
    operations: list[str]


class Profiles(Model):
    deployments: list[Profile]


class Target(Model):
    name: Text


class Connected(Profile):
    status: str
    tables: list[str]
    version: str | None = None


class Statement(Target):
    query: Text
    parameters: dict[str, Any] = Field(default_factory=dict)


class Results(Target):
    namespace: str
    database: str
    statements: list[dict[str, Any]]


class Verification(Target):
    created: bool
    updated: bool
    deleted: bool
    rolled_back: bool


class DatabaseTarget(Model):
    profile: Text
    namespace: Text
    database: Text


class LifecycleResult(DatabaseTarget):
    name: str
    exists: bool


def surreal_profile(profile, namespace, database):
    return Profile(name="/".join((profile, namespace, database)),
                   label="/".join((namespace, database)), engine="SurrealDB",
                   profile=profile, namespace=namespace, database=database,
                   operations=["connect", "query", "verify_writes"])


def selection(name):
    parts = name.split("/")
    config = configured().get(parts[0])
    if config is None:
        raise ValueError("Unknown connection profile; load deployments")
    if config.engine == "dawarich" and len(parts) == 1:
        return config, Profile(name=config.profile, label=config.profile,
                               engine="PostgreSQL via Dawarich", profile=config.profile,
                               operations=["connect"])
    if config.engine != "surrealdb" or len(parts) != 3:
        raise ValueError("Select an explicit profile/namespace/database from deployments")
    namespace, database = map(identifier, parts[1:])
    check_scope(config, namespace, database)
    return config, surreal_profile(config.profile, namespace, database)


def check_scope(config, namespace, database=None):
    if config.auth_namespace and config.auth_namespace != namespace:
        raise ValueError("Namespace outside configured authentication scope")
    if config.auth_database and config.auth_database != database:
        raise ValueError("Database outside configured authentication scope")


def rpc(config, namespace, database, method, params):
    if namespace is not None:
        check_scope(config, namespace, database)
    headers = {"Accept": "application/json"}
    for key, value in (("Surreal-NS", namespace), ("Surreal-DB", database),
                       ("Surreal-Auth-NS", config.auth_namespace),
                       ("Surreal-Auth-DB", config.auth_database)):
        if value is not None:
            headers[key] = value
    try:
        response = httpx.post(config.endpoint, headers=headers,
                              auth=(config.username, credential(config)),
                              json={"method": method, "params": params, "id": 1},
                              timeout=25, trust_env=False, follow_redirects=False)
    except httpx.HTTPError:
        raise ValueError("Database transport failed; check the outcome before retrying writes") from None
    if response.status_code != 200:
        raise ValueError(f"Database HTTP {response.status_code}; check permissions and outcome")
    body = response.json()
    if "error" in body or "result" not in body:
        raise ValueError("Database RPC failed; check permissions and statement status")
    return body["result"]


def checked(rows):
    if not isinstance(rows, list):
        raise ValueError("Unexpected query response; check write outcome before retrying")
    for i, row in enumerate(rows):
        if row.get("status") != "OK":
            raise ValueError(f"Statement {i+1} failed. Other statements may have committed. {str(row.get('result'))[:300]}")
    return rows


def databases(config, namespace):
    identifier(namespace)
    if config.auth_database:
        check_scope(config, namespace, config.auth_database)
        return [config.auth_database]
    rows = checked(rpc(config, namespace, None, "query", ["INFO FOR NS;", {}]))
    return sorted(rows[0]["result"]["databases"])


def assert_scope(config, namespace, database):
    rows = checked(rpc(config, namespace, database, "query",
                       ["RETURN [session::ns(), session::db()];", {}]))
    if rows[0]["result"] != [namespace, database]:
        raise ValueError("Database scope mismatch")


def tables(config, namespace, database):
    assert_scope(config, namespace, database)
    rows = checked(rpc(config, namespace, database, "query", ["INFO FOR DB;", {}]))
    return sorted(rows[0]["result"]["tables"])


@operation({})
def deployments(x: Empty) -> Profiles:
    """Discover authorized database targets at request time; reload after namespace/database changes."""
    profiles = []
    for config in configured().values():
        if config.engine == "dawarich":
            profiles.append(selection(config.profile)[1])
            continue
        if config.auth_namespace:
            namespaces = [config.auth_namespace]
        else:
            rows = checked(rpc(config, None, None, "query", ["INFO FOR ROOT;", {}]))
            namespaces = sorted(rows[0]["result"]["namespaces"])
        for namespace in namespaces:
            for database in databases(config, namespace):
                profiles.append(surreal_profile(config.profile, namespace, database))
    return Profiles(deployments=profiles)


@operation(dict(name="profile/namespace/database"))
def connect(x: Target) -> Connected:
    """Authenticate the explicit selected target obtained from deployments."""
    config, profile = selection(x.name)
    if config.engine == "dawarich":
        response = httpx.get(config.endpoint, headers={"Authorization": "Bearer " + credential(config)},
                             timeout=12, trust_env=False, follow_redirects=False)
        if response.status_code != 200 or not isinstance(response.json(), list):
            raise ValueError(f"Dawarich API authentication or response failed (HTTP {response.status_code})")
        return Connected(**profile.model_dump(), tables=[], status="Places API authenticated")
    return Connected(**profile.model_dump(), status="Database authenticated",
                     tables=tables(config, profile.namespace, profile.database),
                     version=rpc(config, profile.namespace, profile.database, "version", []))


# Scope changes are explicit operations, never statements in a selected database query.
# Quoted strings/identifiers and comments are skipped before looking for statement tokens.
SQL_TOKEN = re.compile(r"""--[^\n]*|//[^\n]*|/\*[\s\S]*?\*/|'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|\x60(?:\\.|[^\x60\\])*\x60|[A-Za-z_][A-Za-z0-9_]*""")
def validate_query(sql):
    words = [token.group(0).upper() for token in SQL_TOKEN.finditer(sql)
             if token.group(0)[0].isalpha()]
    if "USE" in words or any(words[i:i+2] in (["DEFINE", "DATABASE"], ["REMOVE", "DATABASE"],
                                               ["DEFINE", "NAMESPACE"], ["REMOVE", "NAMESPACE"])
                             for i in range(len(words))):
        raise ValueError("Use the explicit target or database lifecycle operation")


@operation(dict(name="profile/namespace/database", query="RETURN [session::ns(), session::db(), $value];", parameters={"value": 42}))
def query(x: Statement) -> Results:
    """Run parameterized SurrealQL on the explicit selected target using its configured authentication. Writes persist; verify after errors."""
    config, profile = selection(x.name)
    if config.engine != "surrealdb":
        raise ValueError("Query requires a SurrealDB target")
    validate_query(x.query)
    assert_scope(config, profile.namespace, profile.database)
    rows = checked(rpc(config, profile.namespace, profile.database, "query", [x.query, x.parameters]))
    return Results(name=x.name, namespace=profile.namespace, database=profile.database, statements=rows)


def lifecycle(x, create):
    config = configured().get(x.profile)
    if not config or config.engine != "surrealdb" or config.auth_database:
        raise ValueError("Select a configured namespace or root-authenticated SurrealDB profile")
    namespace, database = identifier(x.namespace), identifier(x.database)
    check_scope(config, namespace)
    before = databases(config, namespace)
    if create and database in before:
        raise ValueError("Database already exists; select it through deployments")
    if not create and database not in before:
        raise ValueError("Database not found")
    verb = "DEFINE" if create else "REMOVE"
    checked(rpc(config, namespace, None, "query", [f"{verb} DATABASE \x60{database}\x60;", {}]))
    exists = database in databases(config, namespace)
    if exists != create:
        raise ValueError("Database lifecycle readback mismatch")
    return LifecycleResult(**x.model_dump(), name=surreal_profile(x.profile, namespace, database).name,
                           exists=exists)


@operation(dict(profile="profile", namespace="namespace", database="database"))
def database_create(x: DatabaseTarget) -> LifecycleResult:
    """Create an explicitly named database through an authorized operator profile; no plugin rebuild."""
    return lifecycle(x, True)


@operation(dict(profile="profile", namespace="namespace", database="database"))
def database_retire(x: DatabaseTarget) -> LifecycleResult:
    """Remove only the explicitly selected database through an authorized operator profile. This deletes its contents."""
    return lifecycle(x, False)


@operation(dict(name="profile/namespace/database"))
def verify_writes(x: Target) -> Verification:
    """Test transactional create/read/update/delete and verify rollback on the selected database."""
    config, profile = selection(x.name)
    if config.engine != "surrealdb":
        raise ValueError("Write verification requires SurrealDB")
    namespace, database = profile.namespace, profile.database
    tables(config, namespace, database)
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
    rows = rpc(config, namespace, database, "query", [sql, {"proof": proof}])
    if table in tables(config, namespace, database):
        raise ValueError("Rollback verification failed")
    if not any(r.get("status") == "ERR" and str(r.get("result")).endswith(proof) for r in rows):
        raise ValueError("Write verification failed; check permissions and transaction support")
    return Verification(name=x.name, created=True, updated=True, deleted=True, rolled_back=True)
