"""Switchable embedded/hosted SurrealDB workspace for Container Studio.

Both connection modes use precisely the same schema, record IDs and Unit API.
No SQLite fallback. No surprise changes to an existing platform catalog. The
SurrealDB Python SDK 3.x is an OPTIONAL installation; missing support fails closed.
"""
from __future__ import annotations

import hashlib
import json
import os
import yaml
import re
import tomllib
from dataclasses import dataclass, field
from functools import wraps
from importlib import metadata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit

from . import documents as docs
from .models import DiscoveryReport
from .manifest import validate_report
from .sessions import DatastoreBusy, ReentrantReadWriteLock, SessionLease, SessionManager, SessionUnavailable
from .workspace_lock import EmbeddedWorkspaceLock, WorkspaceLocked

SCHEMA_VERSION = "1.0.0"
UNIT_CONTRACT = "container-studio.unit/v1"
TABLES = ("cs_container", "cs_package", "cs_occurrence", "cs_edge", "cs_finding", "cs_audit", "cs_outbox", "cs_meta",
          "cs_alias", "cs_membership_revision", "cs_membership_entry")
SELECTIONS = ("keep", "exclude", "review", "priority", "pending")
# Container/package document DDL (docs/planning/unity-conversion-20261109/CONTAINER-MODEL.md section 1).
# Byline: Claude Code · Sonnet 5.5 · 2026-11-10; document reads (package_summaries, container_document, package_document) Claude Code · Opus 5.5 · 2026-11-11.
# Kept out of TABLES on purpose: TABLES drives snapshot export/import and the _rid guard for the cs_* tables,
# and these two document tables are not part of that contract until Doc-2..Doc-6 move data onto them.
# Tables use IF NOT EXISTS (as the cs_* DEFINEs in connect() do); fields use OVERWRITE so a corrected field
# definition reaches databases that already hold the older one (IF NOT EXISTS would skip it forever). Both are
# safe to re-run. where_it_is is FLEXIBLE: on a SCHEMAFULL table a plain `object` refuses every nested key
# (live 2026-11-10: "Found field 'where_it_is.path', but no such field exists for table 'container'").
# One statement per call because _query returns only the first statement's result.
DOCUMENT_DDL = (
    "DEFINE TABLE IF NOT EXISTS container SCHEMAFULL;",
    "DEFINE FIELD OVERWRITE label ON container TYPE string;",
    "DEFINE FIELD OVERWRITE where_it_is ON container TYPE object FLEXIBLE;",
    "DEFINE FIELD OVERWRITE packages ON container COMPUTED <~package;",
    "DEFINE TABLE IF NOT EXISTS package SCHEMAFULL;",
    "DEFINE FIELD OVERWRITE container ON package TYPE record<container> "
    "REFERENCE ON DELETE REJECT ASSERT $value.exists();",
    "DEFINE FIELD OVERWRITE members ON package TYPE array<object> FLEXIBLE DEFAULT [];",
    # Tags are graph nodes, not string arrays (owner option B, 2026-11-11 10:58): stable tag:<slug> identities,
    # applied through first-class `tagged` edges that carry provenance (who applied it, when). Created at container
    # creation so the Brain and the graph receive the same record IDs, never bare strings.
    "DEFINE TABLE IF NOT EXISTS tag SCHEMAFULL;",
    "DEFINE FIELD OVERWRITE label ON tag TYPE string;",
    "DEFINE TABLE IF NOT EXISTS tagged SCHEMAFULL TYPE RELATION FROM container | package TO tag;",
    "DEFINE FIELD OVERWRITE source ON tagged TYPE string;",
    "DEFINE FIELD OVERWRITE at ON tagged TYPE datetime DEFAULT time::now();",
    # Doc-2 (Claude Code · Opus 5.5 · 2026-11-11): the fields today's cs_container / cs_package rows carry, so the
    # documents hold everything the readers use (documents.py maps rows both ways). option<...> takes NONE, never
    # NULL, so the writers drop None values. payload/identity-like objects are FLEXIBLE: their keys vary by detector.
    "DEFINE FIELD OVERWRITE provider ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE record_kind ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE confidence ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE export_key ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE account_id ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE source_label ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE indexed_at ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE member_count ON container TYPE option<int>;",
    "DEFINE FIELD OVERWRITE membership_revision ON container TYPE option<int>;",
    "DEFINE FIELD OVERWRITE membership_revision_id ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE basis_enumeration_id ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE payload ON container TYPE option<object> FLEXIBLE;",
    "DEFINE FIELD OVERWRITE kind ON package TYPE string;",
    "DEFINE FIELD OVERWRITE group_key ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE representation ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE confidence ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE selection ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE member_count ON package TYPE option<int>;",
    "DEFINE FIELD OVERWRITE message_count ON package TYPE option<number>;",
    "DEFINE FIELD OVERWRITE indexed_at ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE payload ON package TYPE object FLEXIBLE DEFAULT {};",
    "DEFINE FIELD OVERWRITE manifest_json ON package TYPE option<object> FLEXIBLE;",
    "DEFINE FIELD OVERWRITE manifest_yaml ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE owner ON package TYPE option<record<container>>;",
    "DEFINE FIELD OVERWRITE package_revision ON package TYPE option<int>;",
    "DEFINE FIELD OVERWRITE accepted_revision_id ON package TYPE option<string>;",
    # Processing state on the package itself (owner 2026-11-11 10:17: the stamp is a field on the row, no cursor).
    # Container Studio never writes these three; processing does.
    "DEFINE FIELD OVERWRITE extract_scope ON package TYPE option<object> FLEXIBLE;",
    "DEFINE FIELD OVERWRITE brain_processed_at ON package TYPE option<datetime>;",
    "DEFINE FIELD OVERWRITE brain_document_ids ON package TYPE array<string> DEFAULT [];",
    "DEFINE INDEX IF NOT EXISTS package_container ON package FIELDS container;",
    "DEFINE INDEX IF NOT EXISTS package_kind ON package FIELDS kind;",
    "DEFINE INDEX IF NOT EXISTS container_record_kind ON container FIELDS record_kind;",
    # Stage (owner, 2026-11-11 16:29-16:36): a detector's output and the Doc-2 copy are candidates; only a container
    # Matt created and the packages he adopted into it are 'created'. Stored on the documents (set by the builders in
    # documents.py on every write; DEFAULT keeps a forgotten write a candidate). Tags and tag edges derive it, so they
    # can never disagree with the document they hang on: an edge has its document's stage, a tag is 'created' only
    # while some created document carries it. Byline: Claude Code · Opus 5.5 · 2026-11-11.
    "DEFINE FIELD OVERWRITE stage ON container TYPE string DEFAULT 'candidate' "
    "ASSERT $value IN ['candidate', 'created'];",
    "DEFINE FIELD OVERWRITE stage ON package TYPE string DEFAULT 'candidate' "
    "ASSERT $value IN ['candidate', 'created'];",
    "DEFINE FIELD OVERWRITE stage ON tagged COMPUTED in.stage ?? 'candidate';",
    "DEFINE FIELD OVERWRITE stage ON tag COMPUTED "
    "IF 'created' IN (<-tagged.stage ?? []) THEN 'created' ELSE 'candidate' END;",
    "DEFINE INDEX IF NOT EXISTS container_stage ON container FIELDS stage;",
    "DEFINE INDEX IF NOT EXISTS package_stage ON package FIELDS stage;",
)
DOC_TABLES = ("container", "package", "tag", "tagged")
DOCUMENT_MIGRATION_KEY = "document_migration"
_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest_id(*parts: str) -> str:
    raw = "\x1f".join(str(v) for v in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def json_safe(value: Any) -> Any:
    """Round-trip through JSON to normalize SDK RecordID and datetime values."""
    return json.loads(json.dumps(value, default=str, ensure_ascii=False))


def _default_data_dir(env: Mapping[str, str]) -> Path:
    default = (Path(env["LOCALAPPDATA"]) / "Container Studio") if env.get("LOCALAPPDATA") else (Path.home() / ".local" / "share" / "container-studio")
    return Path(env.get("CS_DATA_DIR") or env.get("CONTAINER_STUDIO_DATA_DIR") or default).expanduser().resolve()


@dataclass(frozen=True)
class WorkspaceConfig:
    """Runtime database selection. Never serialize credentials into client responses."""

    mode: str = "embedded"
    url: str = ""
    namespace: str = "container_studio"
    database: str = "workspace"
    username: str | None = None
    password: str | None = field(default=None, repr=False)
    insecure_remote_ok: bool = False
    # Where the hosted login is defined: "database" (a login scoped to this namespace/database,
    # the recommended dedicated identity), "namespace" or "root".
    auth_level: str = "database"
    engine_series: str = "3"
    data_dir: Path = field(default_factory=lambda: _default_data_dir(os.environ))

    def __post_init__(self) -> None:
        if self.mode not in ("embedded", "hosted"):
            raise ValueError("CS_DB_MODE must be embedded or hosted")
        if self.auth_level not in ("database", "namespace", "root"):
            raise ValueError("CS_DB_AUTH_LEVEL must be database, namespace or root")
        if not _ID.fullmatch(self.namespace) or not _ID.fullmatch(self.database):
            raise ValueError("SurrealDB namespace and database must use safe identifiers")
        if not re.fullmatch(r"3(?:\.\d+)?", self.engine_series):
            raise ValueError("CS_DB_ENGINE_SERIES must be 3 or a minor series such as 3.0")
        if not self.url and self.mode == "embedded":
            object.__setattr__(self, "url", "surrealkv://" + (self.data_dir / "surrealkv").resolve().as_posix())
        scheme = urlsplit(self.url).scheme.lower()
        if self.mode == "embedded":
            if scheme not in ("surrealkv", "file"):
                raise ValueError("Embedded mode requires a persistent surrealkv:// or file:// URL")
            _, separator, location = self.url.partition("://")
            if not separator or not location.strip("/") or "?" in location or "#" in location:
                raise ValueError("Embedded storage requires file://path or surrealkv://path without query/fragment")
            resolved = Path(location).expanduser().resolve()
            if resolved == Path(resolved.anchor):
                raise ValueError("Embedded storage cannot use a filesystem root")
            # Normalize relative locations once; CWD changes cannot select a new DB.
            object.__setattr__(self, "url", scheme + "://" + resolved.as_posix())
            if self.username or self.password:
                raise ValueError("Embedded mode does not accept hosted credentials")
        else:
            if scheme not in ("wss", "https", "ws", "http"):
                raise ValueError("Hosted mode requires a SurrealDB WebSocket or HTTP URL")
            parts = urlsplit(self.url)
            if not parts.hostname or parts.fragment:
                raise ValueError("Hosted DB URL must include a hostname and no fragment")
            if parts.username or parts.password or parts.query:
                raise ValueError("Credentials or tokens must not be embedded in the DB URL")
            local_hosts = ("127.0.0.1", "localhost", "::1")
            if scheme in ("ws", "http") and parts.hostname not in local_hosts and not self.insecure_remote_ok:
                raise ValueError("Remote hosted SurrealDB requires TLS; explicitly opt in for trusted HTTP")
            if bool(self.username) != bool(self.password):
                raise ValueError("Hosted username and password must be supplied together")

    @classmethod
    def load(cls, environ: Mapping[str, str] | None = None, config_file: str | Path | None = None) -> "WorkspaceConfig":
        env = environ if environ is not None else os.environ
        directory = _default_data_dir(env)
        cfg = config_file or env.get("CS_CONFIG") or env.get("CONTAINER_STUDIO_CONFIG")
        values: dict[str, Any] = {}
        if cfg:
            p = Path(cfg).expanduser().resolve()
            values = tomllib.loads(p.read_text(encoding="utf-8")).get("database", {})
            if not isinstance(values, dict):
                raise ValueError("[database] must be a TOML section")
        mode = env.get("CS_DB_MODE") or env.get("CONTAINER_STUDIO_DB_MODE") or values.get("mode", "embedded")
        url = env.get("CS_DB_URL") or env.get("CONTAINER_STUDIO_DB_URL") or values.get("url")
        if not url and mode == "embedded":
            url = "surrealkv://" + str(directory / "surrealkv").replace("\\", "/")
        if not url:
            raise ValueError("Hosted mode requires CS_DB_URL. No implicit server fallback")
        return cls(
            mode=mode, url=url,
            namespace=env.get("CS_DB_NAMESPACE") or values.get("namespace", "container_studio"),
            database=env.get("CS_DB_DATABASE") or values.get("database", "workspace"),
            username=env.get("CS_DB_USERNAME") or None,
            password=env.get("CS_DB_PASSWORD") or None,
            insecure_remote_ok=(env.get("CS_DB_INSECURE_REMOTE_OK", "").lower() == "true"),
            auth_level=(env.get("CS_DB_AUTH_LEVEL") or values.get("auth_level", "database")).lower(),
            engine_series=str(env.get("CS_DB_ENGINE_SERIES") or values.get("engine_series", "3")),
            data_dir=directory,
        )

    def signin_credentials(self) -> dict[str, str]:
        """Build the hosted sign-in for the configured auth level.

        Inputs: none (this config). Output: the SDK signin dict. Effects: none. A database-level
        login must name its namespace and database, and a namespace-level login its namespace;
        without them SurrealDB treats the sign-in as root-level and rejects it.
        """
        creds = {"username": self.username or "", "password": self.password or ""}
        if self.auth_level in ("namespace", "database"):
            creds["namespace"] = self.namespace
        if self.auth_level == "database":
            creds["database"] = self.database
        return creds

    @property
    def embedded_path(self) -> Path | None:
        return Path(self.url.split("://", 1)[1]) if self.mode == "embedded" else None

    def public(self) -> dict[str, Any]:
        parts = urlsplit(self.url)
        # Do not expose filesystem paths, tokens, or host credentials to the browser.
        return {
            "mode": self.mode,
            "engine": "SurrealDB",
            "persistence": "SurrealKV" if self.mode == "embedded" else "hosted",
            "storage_engine": "SURREALKV" if self.mode == "embedded" else "server_managed",
            "required_engine_series": self.engine_series,
            "namespace": self.namespace,
            "database": self.database,
            "endpoint": (parts.hostname if self.mode == "hosted" else "local in-process database"),
            "tls": parts.scheme in ("https", "wss"),
            "switching": "explicit_export_import_only",
            "source_files_writable": False,
            "unit_contract": UNIT_CONTRACT,
        }


def writes(method):
    """Serialise a mutation against the whole datastore (ported with sessions.py from the desktop app).

    Compound writes (a scan persist, a triage pass) read and write several records in
    sequence, so they must not interleave with another writer. Re-entrant: the primitive
    helpers are called from inside these methods.
    """
    @wraps(method)
    def bound(self, *args, **kwargs):
        with self._session_lock().writing():
            return method(self, *args, **kwargs)
    return bound


def reads(method):
    """Allow concurrent reads, but never across an in-flight write."""
    @wraps(method)
    def bound(self, *args, **kwargs):
        with self._session_lock().reading():
            return method(self, *args, **kwargs)
    return bound


class WorkspaceUnavailable(RuntimeError):
    pass


class _OwnedClient:
    """A connection that holds the embedded store's cross-process lock and frees it on a clean close.

    A failed native close keeps the lock: a process restart is safer than letting a second
    native engine open uncertain state (0.3.2a1 rule, kept).
    """

    def __init__(self, client: Any, owner: EmbeddedWorkspaceLock | None):
        self._client, self._owner = client, owner

    def close(self) -> None:
        self._client.close()
        if self._owner is not None:
            self._owner.release()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)


class SurrealWorkspace:
    """The SAME persisted unit/graph implementation in embedded or hosted mode.

    Connections come from the process-wide SessionManager (sessions.py, desktop app): every
    workspace on one embedded store shares one session and one reader/writer lock; hosted mode
    leases from a bounded pool. Reads run together, a write runs alone. Each connection is an
    AsyncSurrealBridge. Every lazy SDK write is awaited or explicitly executed before
    acknowledgement. Table names are constants; dynamic values are bound or typed RecordIDs.
    """

    def __init__(self, config: WorkspaceConfig, *, client: Any = None, record_factory: Any = None):
        self.config = config
        self._client = client
        self._owned = client is None
        self._record_factory = record_factory
        self._connected = False
        self._engine_version: str | None = None
        self._lifecycle = "closed"
        # Document model (Doc-2..Doc-5). ``documents``: the container/package tables are defined here, so every write
        # also writes the documents. ``documents_ready``: the one-time copy (migrate_rows) has run, so reads use them.
        self.documents = False
        self.documents_ready = False
        self.document_error: str | None = None
        self._manager: SessionManager | None = None
        self._lease: SessionLease | None = None
        # Only used when a client is injected without a managed session (tests,
        # embedding). Managed sessions supply the datastore-wide lock.
        self._fallback_lock = ReentrantReadWriteLock()
        # An injected client keeps the 0.3.2a1 per-workspace owner lock; managed sessions hold it per store.
        self._owner_lock = (EmbeddedWorkspaceLock(config.embedded_path)
                            if client is not None and config.embedded_path is not None else None)

    def _session_lock(self) -> ReentrantReadWriteLock:
        if self._lease is not None:
            return self._lease.lock
        return self._fallback_lock

    def _open_client(self) -> Any:
        """Open one connected, signed-in connection scoped to the namespace and database.

        Called by the SessionManager, once per embedded store or once per pool slot. Never
        retried silently; failures stay explicit.
        """
        try:
            from . import async_transport
        except ImportError as exc:
            raise WorkspaceUnavailable("Install container-studio-buildkit[embedded] for local SurrealKV, "
                                       "or [surreal] for hosted mode") from exc
        owner = EmbeddedWorkspaceLock(self.config.embedded_path) if self.config.embedded_path is not None else None
        if owner is not None:
            try:
                owner.acquire()
            except WorkspaceLocked as exc:
                raise DatastoreBusy(str(exc)) from exc
            self.config.embedded_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        client = async_transport.AsyncSurrealBridge(self.config.url)
        try:
            client.connect()
            if self.config.mode == "hosted" and self.config.username:
                client.signin(self.config.signin_credentials())
            client.use(self.config.namespace, self.config.database)
        except Exception as exc:
            closed = True
            try:
                client.close()
            except Exception:
                closed = False
            if closed and owner is not None:
                owner.release()
            text = str(exc)
            # Embedded SurrealKV holds an exclusive file lock: a second process (or a stale
            # server) makes every open fail with this IO error.
            if "locked a portion of the file" in text or "Failed to create datastore" in text:
                raise DatastoreBusy(
                    "The embedded SurrealKV datastore is locked by another process. Stop the other "
                    "Container Studio server, or set CS_DATA_DIR to a different directory.") from exc
            raise
        return _OwnedClient(client, owner)

    def _acquire_lease(self) -> SessionLease:
        try:
            from surrealdb import RecordID
        except ImportError as exc:
            raise WorkspaceUnavailable("Install surrealdb==3.0.0b10; embedded mode also requires its "
                                       "[embedded] extra") from exc
        manager = SessionManager.for_datastore(
            url=self.config.url, namespace=self.config.namespace, database=self.config.database,
            pooled=self.config.mode == "hosted", open_client=self._open_client, record_factory=RecordID)
        self._manager = manager
        return manager.acquire()

    def _release_lease(self) -> None:
        lease, self._lease = self._lease, None
        if lease is not None:
            self._client = None
            lease.release()

    @writes
    def connect(self) -> "SurrealWorkspace":
        if self._connected:
            return self
        self._lifecycle = "opening"
        try:
            if self._client is None:
                self._lease = self._acquire_lease()
                self._client = self._lease.client
                self._record_factory = self._lease.record_factory
            else:
                # An injected client (tests, embedding) is opened here, as before.
                if self._owner_lock is not None:
                    self._owner_lock.acquire()
                self._client.connect()
                if self.config.mode == "hosted" and self.config.username:
                    self._client.signin(self.config.signin_credentials())
            if self._record_factory is None:
                try:
                    from surrealdb import RecordID
                except ImportError as exc:
                    raise WorkspaceUnavailable("Install surrealdb==3.0.0b10; embedded mode also requires its "
                                               "[embedded] extra") from exc
                self._record_factory = RecordID
            self._engine_version = str(self._client.version())
            match = re.search(r"(?<!\d)(\d+)\.(\d+)\.(\d+)", self._engine_version)
            required = tuple(int(x) for x in self.config.engine_series.split("."))
            actual = tuple(int(x) for x in match.groups()) if match else ()
            if actual[:len(required)] != required:
                raise WorkspaceUnavailable(
                    "Connected engine is outside the configured SurrealDB "
                    + self.config.engine_series + ".x series; no schema/data writes were attempted")
            self._client.use(self.config.namespace, self.config.database)
            # The dedicated namespace/db must be writable. Never create anything in
            # the existing platform's intake/analysis schemas by default.
            # SurrealDB 3 raises NotFoundError on SELECT of a never-defined table, so every
            # internal table is declared before first use (ported from the desktop 0.3.0 fix).
            for name in TABLES:
                kind = " TYPE RELATION" if name == "cs_edge" else ""
                self._query(f"DEFINE TABLE IF NOT EXISTS {name}{kind};")
            self._ensure_relation_table()
            # Hosted only: the embedded engine pin (surrealdb==3.0.0b10) is unprobed for REFERENCE and
            # COMPUTED fields, so the document tables are defined on the hosted engine (3.3.4 proven live) only.
            if self.config.mode == "hosted":
                self.define_document_schema()
            for name in ("cs_occurrence", "cs_package", "cs_finding"):
                self._query(f"DEFINE INDEX IF NOT EXISTS {name}_container ON {name} FIELDS container_id CONCURRENTLY;")
            self._query("DEFINE INDEX IF NOT EXISTS cs_membership_entry_page ON cs_membership_entry "
                        "FIELDS revision_id, unit_id;")
            self._query("DEFINE INDEX IF NOT EXISTS cs_occurrence_enumeration ON cs_occurrence "
                        "FIELDS enumeration_id, unit_id;")
            self._write("cs_meta", "schema", {"schema_version": SCHEMA_VERSION, "unit_contract": UNIT_CONTRACT})
            self._connected = True
            self._lifecycle = "ready"
            if self.config.mode == "hosted":
                self.documents = True
                self._ensure_documents()
        except Exception as exc:
            self._lifecycle = "failed"
            if self._lease is not None:
                self._release_lease()
            elif self._client is not None:
                closed = True
                try:
                    self._client.close()
                except Exception:
                    closed = False
                # Retain ownership after a failed native close (0.3.2a1 rule).
                if closed and self._owner_lock is not None:
                    self._owner_lock.release()
            if isinstance(exc, WorkspaceUnavailable):
                raise
            if isinstance(exc, (SessionUnavailable, WorkspaceLocked)):
                raise WorkspaceUnavailable(str(exc)) from exc
            where = self.config.public().get("endpoint") or str(self.config.embedded_path or "")
            if isinstance(exc, (ConnectionError, OSError, TimeoutError)):
                raise WorkspaceUnavailable(
                    f"SurrealDB at {where} could not be reached ({type(exc).__name__}: {exc}); "
                    f"check that it is running and that this host can reach it. No fallback was used") from exc
            raise WorkspaceUnavailable(
                f"SurrealDB connection to {where} failed ({type(exc).__name__}: {exc}). "
                "Check the login, namespace and database, or for embedded mode the storage permissions; "
                "no fallback was used") from exc
        return self

    @writes
    def close(self) -> None:
        previous_state = self._lifecycle
        self._lifecycle = "closing"
        try:
            if self._lease is not None:
                self._release_lease()
            elif self._client is not None and (self._connected or previous_state == "failed"):
                self._client.close()
        except Exception:
            self._lifecycle = "failed"
            raise
        else:
            self._connected = False
            if self._owner_lock is not None:
                self._owner_lock.release()
            self._lifecycle = "closed"

    def runtime_status(self) -> dict[str, Any]:
        versions = {}
        for name in ("surrealdb", "surrealdb-embedded"):
            try:
                versions[name] = metadata.version(name)
            except metadata.PackageNotFoundError:
                versions[name] = None
        websocket = self.config.mode == "hosted" and urlsplit(self.config.url).scheme in ("ws", "wss")
        owner = (getattr(self._client, "_owner", None) if isinstance(self._client, _OwnedClient)
                 else self._owner_lock)
        return {"connected": self._connected, "engine_version": self._engine_version,
                "installed_packages": versions,
                "transport": "AsyncSurreal" if self._owned else "injected_test_client",
                "lifecycle": self._lifecycle,
                "connection_owner": "session_manager" if self._lease is not None else "workspace",
                "connection_count_per_workspace": 1,
                "session_sharing": ("hosted_pool" if self.config.mode == "hosted" else "one_session_per_embedded_store")
                                   if self._owned else "injected",
                "repository_operations": "concurrent_reads_exclusive_writes",
                "embedded_process_lock": bool(owner is not None and owner.held),
                "sdk_isolated_sessions_available": websocket,
                "application_uses_isolated_sessions": bool(websocket and self._lease is not None),
                "automatic_write_replay": False,
                "documents": {"written": self.documents, "read": self.documents_ready, "error": self.document_error}}

    @staticmethod
    def _execute_write(result: Any) -> Any:
        # Also support injected synchronous SDK-style lazy builders.
        return result.execute() if hasattr(result, "execute") else result

    def __enter__(self) -> "SurrealWorkspace":
        return self.connect()

    def __exit__(self, *_args) -> None:
        self.close()

    def _rid(self, table: str, key: str) -> Any:
        if table not in TABLES:
            raise ValueError("Invalid internal table")
        return self._record_factory(table, key)

    @writes
    def _write(self, table: str, key: str, payload: dict) -> None:
        doc = dict(json_safe(payload))
        doc.pop("id", None)
        self._execute_write(self._client.upsert(self._rid(table, key), doc))

    @writes
    def _write_many(self, table: str, items: list[tuple[str, dict]], *, chunk: int = 500) -> None:
        """Upsert many records of one table in chunks, one round trip per chunk instead of per record.

        A scan of the vault/v1 root wrote about 28,000 occurrences one call at a time (live, 2026-11-04).
        """
        for start in range(0, len(items), chunk):
            rows = []
            for key, payload in items[start:start + chunk]:
                doc = dict(json_safe(payload))
                doc.pop("id", None)
                rows.append({"rid": self._rid(table, key), "doc": doc})
            self._query("FOR $r IN $rows { UPSERT $r.rid CONTENT $r.doc; };", {"rows": rows})

    @writes
    def _write_edges(self, edges: list[tuple[str, str, str, str, str, dict]], *, chunk: int = 500) -> None:
        """Insert many cs_edge relations in chunks; edge IDs derive from both endpoints, so they never move."""
        for start in range(0, len(edges), chunk):
            records = []
            for from_table, from_id, to_table, to_id, relation, props in edges[start:start + chunk]:
                edge_id = digest_id("edge", from_table, from_id, to_table, to_id, relation)
                records.append({"id": self._rid("cs_edge", edge_id), "unit_id": edge_id,
                                "in": self._rid(from_table, from_id), "out": self._rid(to_table, to_id),
                                "relation": relation, "evidence": json_safe(props)})
            self._query(
                "INSERT RELATION INTO cs_edge $edges "
                "ON DUPLICATE KEY UPDATE unit_id = $input.unit_id, "
                "relation = $input.relation, evidence = $input.evidence RETURN NONE;",
                {"edges": records})

    @reads
    def _read(self, table: str, key: str) -> dict | None:
        obj = self._client.select(self._rid(table, key))
        if hasattr(obj, "execute"):
            obj = obj.execute()
        if isinstance(obj, list):
            obj = obj[0] if obj else None
        return json_safe(obj) if obj is not None else None

    def _ensure_relation_table(self) -> None:
        """Guarantee cs_edge is a genuine relation table, repairing it only while empty.

        Inputs: none (connected workspace). Output: none. Effects: when cs_edge exists with the
        wrong type and holds no rows, it is removed and redefined as TYPE RELATION; when it holds
        rows, connection fails with WorkspaceUnavailable instead of dropping graph data.
        ``DEFINE TABLE IF NOT EXISTS`` cannot fix an existing table of the wrong type, and a
        TYPE ANY cs_edge silently accepts edges that are not graph relations. Ported from the
        desktop 0.3.0 fix (LOCAL-RUN.md, 2026-11-01).
        """
        info = self._query("INFO FOR DB;")
        tables = (info or {}).get("tables", {}) if isinstance(info, dict) else {}
        if "TYPE RELATION" in tables.get("cs_edge", ""):
            return
        rows = self._query("SELECT count() AS n FROM cs_edge GROUP ALL;")
        edges = rows[0].get("n", 0) if isinstance(rows, list) and rows else 0
        if edges:
            raise WorkspaceUnavailable(
                f"cs_edge is not a relation table but holds {edges} edge row(s). "
                "Refusing to drop graph data; rebuild it explicitly with "
                "'REMOVE TABLE cs_edge;' and restart Container Studio.")
        self._query("REMOVE TABLE cs_edge;")
        self._query("DEFINE TABLE cs_edge TYPE RELATION SCHEMALESS;")

    def define_document_schema(self) -> None:
        """Define the ``container`` and ``package`` document tables beside the existing cs_* tables.

        Inputs: none (connected workspace). Output: none. Effects: runs ``DOCUMENT_DDL`` once per call in
        the workspace namespace and database; tables are IF NOT EXISTS and fields OVERWRITE, so re-running on
        every boot changes no data and a corrected field definition reaches an existing database. The cs_*
        tables are not touched.
        A ``package`` must point at an existing ``container`` (ASSERT), a container that still has packages
        cannot be deleted (ON DELETE REJECT), ``container.packages`` is computed from the back-reference,
        and both tables refuse undeclared fields (SCHEMAFULL). Needs an engine that supports REFERENCE and
        COMPUTED fields (SurrealDB 3.3.4 proven), so ``connect`` calls it on hosted workspaces only; call it
        directly to define the tables on an embedded store you know supports them. Prefer it over editing
        DOCUMENT_DDL statements one by one.
        """
        for statement in DOCUMENT_DDL:
            self._query(statement)

    def _doc_rid(self, table: str, key: str) -> Any:
        """A typed record ID in one of the document tables (DOC_TABLES); any other table is refused."""
        if table not in DOC_TABLES:
            raise ValueError("Invalid document table")
        return self._record_factory(table, key)

    def _ensure_documents(self) -> None:
        """Switch reads to the documents once they hold every row; copy the rows the first time.

        Inputs: none (connected hosted workspace). Output: none. Effects: when ``cs_meta:document_migration`` is
        absent, runs ``migrate_rows`` (which writes it). Sets ``documents_ready``. Never raises: a failure is kept in
        ``document_error`` (shown by ``runtime_status``) and the reads stay on the ``cs_*`` tables, so Container
        Studio keeps working while the cause is fixed.
        """
        try:
            counts = self.document_counts()
            if self._read("cs_meta", DOCUMENT_MIGRATION_KEY) is None or not counts.get("equal"):
                self.migrate_rows()
                counts = self.document_counts()
            if not counts.get("equal"):
                raise WorkspaceUnavailable(f"Document counts differ from the cs_* tables after migrate_rows: {counts}")
            self.documents_ready, self.document_error = True, None
        except Exception as exc:  # reported, never hidden: runtime_status()["documents"]["error"]
            self.documents_ready, self.document_error = False, f"{type(exc).__name__}: {exc}"

    @reads
    def document_counts(self) -> dict:
        """Count containers and packages in the old tables and in the documents; ``equal`` when both pairs match.

        Output: ``{cs_container, container, cs_package, package, equal}``; ``equal`` is False when the engine's
        answer is not a count (never assumed). Read-only. Reads switch to the documents only while ``equal``.
        """
        result = self._query("RETURN {cs_container: count(SELECT VALUE id FROM cs_container), "
                             "container: count(SELECT VALUE id FROM container), "
                             "cs_package: count(SELECT VALUE id FROM cs_package), "
                             "package: count(SELECT VALUE id FROM package)};")
        if not isinstance(result, dict) or not all(isinstance(result.get(k), int) for k in
                                                   ("cs_container", "container", "cs_package", "package")):
            return {"equal": False, "answer": result}
        return {**result, "equal": result["cs_container"] == result["container"]
                and result["cs_package"] == result["package"]}

    @staticmethod
    def _set_clause(fields: tuple[str, ...], var: str) -> str:
        """``f = <var>.f, ...`` for constant field names; a field the value lacks is set to NONE (absent)."""
        return ", ".join(f"{name} = {var}.{name}" for name in fields)

    @staticmethod
    def _chunks(items: list, *, count: int, size: int = 4_000_000) -> list[list]:
        """Split items into chunks of at most ``count`` items and about ``size`` bytes of JSON each."""
        out, chunk, used = [], [], 0
        for item in items:
            weight = len(json.dumps(item, default=str))
            if chunk and (len(chunk) >= count or used + weight > size):
                out.append(chunk)
                chunk, used = [], 0
            chunk.append(item)
            used += weight
        if chunk:
            out.append(chunk)
        return out

    @writes
    def migrate_rows(self, *, page: int = 200) -> dict:
        """Doc-2: copy every ``cs_container`` row into ``container`` and every ``cs_package`` row into ``package``.

        Inputs: page size for reading the old tables. Output: ``{containers: {rows, inserted}, packages: {rows,
        inserted}, tagged, at}``. Effects: ``INSERT IGNORE`` of one document per row, keyed by the row's own ID
        (``container:<ctr_id>``, ``package:<pkg_id>``), so a re-run inserts nothing and never overwrites a document
        (or a processing stamp on it); tags and ``tagged`` edges (source ``migration``) for each document; records
        the result in ``cs_meta:document_migration``. The ``cs_*`` tables are only read. Containers go first, because
        a package must point at an existing container. Hosted workspaces only (the document tables need REFERENCE
        and COMPUTED fields). Pick it once per database; ``connect`` runs it when the record is absent.
        """
        if not self.documents:
            raise WorkspaceUnavailable("The document tables are defined on hosted workspaces only")
        result = {"containers": {"rows": 0, "inserted": 0}, "packages": {"rows": 0, "inserted": 0}, "tagged": 0}
        for table, target, size in (("cs_container", "container", page), ("cs_package", "package", max(1, page // 4))):
            after = ""
            counts = result["containers" if target == "container" else "packages"]
            while True:
                rows = [self._strip(r) for r in self._query(
                    f"SELECT * FROM {table} WHERE unit_id > $after ORDER BY unit_id LIMIT $limit;",
                    {"after": after, "limit": size})]
                if not rows:
                    break
                after = rows[-1]["unit_id"]
                counts["rows"] += len(rows)
                build = (docs.container_document if target == "container"
                         else lambda r: docs.package_document(r, self._record_factory))
                items = [{"id": self._doc_rid(target, r["unit_id"]), **build(r)} for r in rows]
                for chunk in self._chunks(items, count=size):
                    inserted = self._query(f"INSERT IGNORE INTO {target} $rows RETURN id;", {"rows": chunk})
                    counts["inserted"] += len(inserted or [])
                tag = docs.container_tags if target == "container" else docs.package_tags
                result["tagged"] += self._apply_tags([(target, r["unit_id"], tag(r)) for r in rows], "migration")
        result["at"] = utcnow()
        self._write("cs_meta", DOCUMENT_MIGRATION_KEY, {"unit_id": DOCUMENT_MIGRATION_KEY,
                                                        "kind": "document_migration", "result": result})
        return result

    @writes
    def _apply_tags(self, items: list[tuple[str, str, list[str]]], source: str) -> int:
        """Create ``tag:<slug>`` nodes and one ``tagged`` edge per (document, tag), keeping existing ones.

        Inputs: ``(table, key, slugs)`` per document and the edge's ``source`` (``creation``, ``migration``).
        Output: the number of edges asked for. Effects: ``INSERT IGNORE`` of tags and of edges whose IDs derive from
        both ends, so a rescan or re-run neither duplicates an edge nor rewrites its first source and time.
        """
        if not self.documents:
            return 0
        slugs = sorted({s for _, _, tags in items for s in tags})
        if not slugs:
            return 0
        self._query("INSERT IGNORE INTO tag $rows RETURN NONE;",
                    {"rows": [{"id": self._doc_rid("tag", s), "label": s} for s in slugs]})
        edges = [{"id": self._doc_rid("tagged", digest_id("tagged", table, key, s)), "in": self._doc_rid(table, key),
                  "out": self._doc_rid("tag", s), "source": source}
                 for table, key, tags in items for s in tags]
        for start in range(0, len(edges), 500):
            self._query("INSERT RELATION IGNORE INTO tagged $edges RETURN NONE;", {"edges": edges[start:start + 500]})
        return len(edges)

    @writes
    def _mirror_containers(self, rows: list[dict], *, tag_source: str | None = None) -> None:
        """Write each ``cs_container`` row's container document (Doc-3), field by field; tag new ones.

        Inputs: rows as written to ``cs_container``; ``tag_source`` (``creation``) to tag them. Effects: UPSERT
        ``container:<id>`` setting CONTAINER_FIELDS only. No-op on an embedded workspace (no document tables).
        """
        if not self.documents_ready or not rows:
            return
        items = [{"rid": self._doc_rid("container", r["unit_id"]), "d": docs.container_document(r)} for r in rows]
        self._query("FOR $r IN $rows { UPSERT $r.rid SET " + self._set_clause(docs.CONTAINER_FIELDS, "$r.d")
                    + " RETURN NONE; };", {"rows": items})
        if tag_source:
            self._apply_tags([("container", r["unit_id"], docs.container_tags(r)) for r in rows], tag_source)

    @writes
    def _mirror_packages(self, rows: list[dict], *, tag_source: str | None = None) -> None:
        """Write each ``cs_package`` row's package document (Doc-3), detector and membership fields only.

        Inputs: rows as written to ``cs_package`` (their container documents must exist); ``tag_source`` to tag
        them. Effects: UPSERT ``package:<id>`` setting PACKAGE_FIELDS; ``extract_scope``, ``brain_processed_at`` and
        ``brain_document_ids`` are never touched, so a rescan keeps processing state. No-op when embedded.
        """
        if not self.documents_ready or not rows:
            return
        items = [{"rid": self._doc_rid("package", r["unit_id"]),
                  "d": docs.package_document(r, self._record_factory)} for r in rows]
        statement = ("FOR $r IN $rows { UPSERT $r.rid SET " + self._set_clause(docs.PACKAGE_FIELDS, "$r.d")
                     + " RETURN NONE; };")
        for chunk in self._chunks(items, count=200):
            self._query(statement, {"rows": chunk})
        if tag_source:
            self._apply_tags([("package", r["unit_id"], docs.package_tags(r)) for r in rows], tag_source)

    def _package_doc_ids(self, container_id: str) -> list[str]:
        """IDs of the package documents linked to one container (empty when documents are off)."""
        if not self.documents:
            return []
        return [docs.record_key(x) for x in self._query("SELECT VALUE id FROM package WHERE container = $c;",
                                                        {"c": self._doc_rid("container", container_id)}) or []]

    def _delete_documents(self, container_id: str, *, keep: set[str] | None = None, container: bool = False) -> None:
        """Delete package documents of one container (all, or those not in ``keep`` and not accepted), then
        optionally the container document. Packages go first: the container refuses deletion while one points at it.
        A deleted record's ``tagged`` edges go with it (verified live, SurrealDB 3.3.4, 2026-11-11)."""
        if not self.documents_ready:
            return
        rid = self._doc_rid("container", container_id)
        if keep is None:
            self._delete_batched("SELECT VALUE id FROM package WHERE container = $c", {"c": rid})
        else:
            stale = [self._doc_rid("package", key) for key in self._package_doc_ids(container_id) if key not in keep]
            for start in range(0, len(stale), self.DELETE_BATCH):
                self._query("DELETE package WHERE id IN $ids AND (package_revision ?? 0) = 0 RETURN NONE;",
                            {"ids": stale[start:start + self.DELETE_BATCH]})
        if container:
            self._query("DELETE $r RETURN NONE;", {"r": rid})

    def _require_documents(self) -> None:
        """Raise WorkspaceUnavailable naming why the document reads are off (embedded store, or counts differ)."""
        if not self.documents_ready:
            raise WorkspaceUnavailable("Container and package documents are not readable here: "
                                       + (self.document_error or "this is not a hosted workspace"))

    @staticmethod
    def _stage(stage: str) -> str:
        """Validate a stage request: 'created' (the default everywhere) or 'candidate' (asked for explicitly)."""
        if stage not in docs.STAGES:
            raise ValueError("stage must be 'created' or 'candidate'")
        return stage

    @reads
    def package_summaries(self, *, container_id: str | None = None, kind: str | None = None,
                          tag: str | None = None, processed: bool | None = None, after: str = "",
                          limit: int = 100, stage: str = "created", processable: bool | None = None) -> dict:
        """Select packages from the documents, one page at a time: how processing finds the packages to work.

        Inputs: ``stage`` ('created', the default: packages Matt adopted into a container he created; 'candidate':
        detector proposals, only when asked for), ``processable`` (True: the container is created AND Matt adopted the
        package into it by a committed membership action, owner 2026-11-11 16:36; False: everything else of the
        stage), optional ``container_id``, ``kind`` (``ai_conversation``), ``tag`` slug (``ai-chat``),
        ``processed`` (False: ``brain_processed_at`` is NONE; True: it is set), ``after`` (the previous page's
        ``next_cursor``) and ``limit`` 1-1000. Output: ``{packages: [package_summary], next_cursor}`` ordered by
        package ID; no member lists. Read-only. Raises WorkspaceUnavailable when documents are not ready.
        """
        self._require_documents()
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be 1-1000")
        tests, variables = ["stage = $stage"], {"limit": limit + 1, "stage": self._stage(stage)}
        if processable is not None:
            tests.append(docs.PROCESSABLE if processable else "!" + docs.PROCESSABLE)
        if container_id:
            # A detector container holds what it found (``container``); a created container holds what Matt adopted
            # into it (``owner``, Doc-5). With ``processable=true`` only Matt's created container counts: the package
            # must be adopted into that container (``owner``), never matched by the detector container it was found in.
            tests.append("owner = $container" if processable else "(container = $container OR owner = $container)")
            variables["container"] = self._doc_rid("container", container_id)
        if kind:
            tests.append("kind = $kind")
            variables["kind"] = kind
        if tag:
            tests.append("$tag IN ->tagged->tag.label")
            variables["tag"] = tag
        if processed is not None:
            tests.append("brain_processed_at != NONE" if processed else "brain_processed_at = NONE")
        if after:
            tests.append("id > $after")
            variables["after"] = self._doc_rid("package", after)
        rows = self._query(f"SELECT {docs.SUMMARY_SELECT} FROM package WHERE " + " AND ".join(tests)
                           + " ORDER BY id LIMIT $limit;", variables) or []
        items = [docs.package_summary(r) for r in rows[:limit]]
        return {"packages": items, "next_cursor": items[-1]["package_id"] if len(rows) > limit else None}

    @reads
    def container_summaries(self, *, stage: str = "created", provider: str | None = None, after: str = "",
                            limit: int = 100) -> dict:
        """List container documents of one stage, a page at a time.

        Inputs: ``stage`` ('created', the default: containers Matt created; 'candidate': what detectors found, only
        when asked for), optional ``provider`` (detector name, e.g. ``ai_chat``), ``after`` (previous
        ``next_cursor``) and ``limit`` 1-1000. Output: ``{containers: [{container_id, label, provider, record_kind,
        confidence, export_key, where_it_is, membership_revision, stage, tags}], next_cursor}`` ordered by ID; tags of
        the same stage. Read-only. Raises WorkspaceUnavailable when documents are not ready.
        """
        self._require_documents()
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be 1-1000")
        tests, variables = ["stage = $stage"], {"stage": self._stage(stage), "limit": limit + 1}
        if provider:
            tests.append("provider = $provider")
            variables["provider"] = provider
        if after:
            tests.append("id > $after")
            variables["after"] = self._doc_rid("container", after)
        rows = self._query(
            "SELECT id, label, provider, record_kind, confidence, export_key, where_it_is, membership_revision, stage, "
            "->tagged[WHERE stage = $stage]->tag.label AS tags FROM container WHERE " + " AND ".join(tests)
            + " ORDER BY id LIMIT $limit;", variables) or []
        items = [{**{k: v for k, v in r.items() if k != "id"}, "container_id": docs.record_key(r.get("id")),
                  "tags": sorted(r.get("tags") or [])} for r in rows[:limit]]
        return {"containers": items, "next_cursor": items[-1]["container_id"] if len(rows) > limit else None}

    @reads
    def container_document(self, container_id: str, *, package_limit: int = 5000,
                           stage: str = "created") -> dict | None:
        """Read one container document with its packages nested inside it (shape C), in one query.

        Inputs: container ID; ``stage`` ('created' by default: only a container Matt created is answered; 'candidate':
        a detector's candidate, only when asked for); ``package_limit``. Output: ``{container: {container_id, label,
        provider, record_kind, confidence, export_key, where_it_is, membership_revision, stage, tags, package_count},
        packages: [package_summary], packages_truncated}``, or None when there is no such container of that stage.
        The nested packages and tags are those of the same stage: for a created container, the packages Matt adopted
        into it (``package.owner``); for a candidate, the candidate packages a detector found in it. Read-only.
        Raises WorkspaceUnavailable when documents are not ready.
        """
        self._require_documents()
        doc = self._query(
            "SELECT id, label, provider, record_kind, confidence, export_key, where_it_is, membership_revision, stage, "
            "->tagged[WHERE stage = $stage]->tag.label AS tags, "
            "count((SELECT VALUE id FROM package WHERE (container = $parent.id OR owner = $parent.id) "
            "AND stage = $stage)) AS package_count, "
            f"(SELECT {docs.SUMMARY_SELECT} FROM package WHERE (container = $parent.id OR owner = $parent.id) "
            "AND stage = $stage ORDER BY id LIMIT $n) AS nested "
            "FROM ONLY $r WHERE stage = $stage;",
            {"r": self._doc_rid("container", container_id), "n": package_limit, "stage": self._stage(stage)})
        if not isinstance(doc, dict) or not doc.get("id"):
            return None
        nested = [docs.package_summary(p) for p in doc.pop("nested", None) or []]
        container = {"container_id": docs.record_key(doc.pop("id")), **doc, "tags": sorted(doc.get("tags") or [])}
        return {"container": container, "packages": nested,
                "packages_truncated": (container.get("package_count") or 0) > len(nested)}

    @reads
    def package_document(self, package_id: str, *, member_limit: int = 500, stage: str = "created") -> dict | None:
        """One package document of the given stage: summary, identity, stats and at most ``member_limit`` members.

        ``stage`` is 'created' by default (adopted by Matt); 'candidate' answers a detector proposal. Output: the
        summary fields plus ``identity``, ``stats``, ``members`` (record pointers and URIs) and ``members_truncated``;
        None when there is no package of that stage. The cap is applied in the database. Read-only; needs documents.
        """
        self._require_documents()
        row = self._query(f"SELECT {docs.SUMMARY_SELECT}, array::slice(members, 0, $n) AS member_head "
                          "FROM ONLY $r WHERE stage = $stage;",
                          {"r": self._doc_rid("package", package_id), "n": member_limit, "stage": self._stage(stage)})
        if not isinstance(row, dict) or not row.get("id"):
            return None
        members = row.get("member_head") or []
        return {**docs.package_summary(row), "identity": row.get("identity") or {}, "stats": row.get("stats") or {},
                "members": members, "members_truncated": (row.get("members_total") or 0) > len(members)}

    @reads
    def package_summary(self, package_id: str, *, stage: str = "created") -> dict | None:
        """One package's summary of the given stage (no member list), or None. Read-only; needs documents ready."""
        self._require_documents()
        row = self._query(f"SELECT {docs.SUMMARY_SELECT} FROM ONLY $r WHERE stage = $stage;",
                          {"r": self._doc_rid("package", package_id), "stage": self._stage(stage)})
        return docs.package_summary(row) if isinstance(row, dict) and row.get("id") else None

    @writes
    def project_surrealfs(self, container_id: str) -> dict:
        """Write ``/containers/<ctr_id>/`` in SurrealFS from a created container and its adopted packages (Step 6b).

        Inputs: container ID. Output: ``{state: 'written', path, written, removed, packages}``; ``{state:
        'not_projected', reason: 'candidate', rows}`` for a detector candidate (candidates are never projected; any
        old view of it is removed); ``{state: 'removed', rows}`` when the container no longer exists. Effects: applies
        the SurrealFS schema in this database (idempotent) and writes ``container.json`` plus one
        ``<package_id>/package.json`` per adopted package through the ``surrealfs`` library; removes folders of
        packages no longer adopted. Needs the hosted store with documents ready; raises WorkspaceUnavailable otherwise.
        """
        from . import surrealfs_projection as sfs
        self._require_documents()
        run = getattr(self._client, "run", None)
        if run is None:
            raise WorkspaceUnavailable("This connection cannot run SurrealFS (no async bridge)")
        doc = self.container_document(container_id)
        if doc is None:
            rows = run(lambda db: sfs.remove_projection(db, container_id))
            if self.container_document(container_id, package_limit=1, stage="candidate") is not None:
                return {"state": "not_projected", "reason": "candidate", "rows": rows}
            return {"state": "removed", "rows": rows}
        packages = [self.package_document(p["package_id"], member_limit=5000) for p in doc["packages"]]
        files = sfs.projection_files(doc["container"], [p for p in packages if p])

        async def work(db):
            await sfs.ensure_schema(db)
            return await sfs.write_projection(db, container_id, files)

        return {"state": "written", "packages": len(files) - 1, **run(work)}

    def tags_of(self, table: str, key: str) -> list[str]:
        """The tag slugs on one container or package document, sorted; empty when documents are off. Read-only."""
        if not self.documents:
            return []
        rows = self._query("SELECT VALUE ->tagged->tag.label FROM ONLY $r;", {"r": self._doc_rid(table, key)})
        return sorted(rows or []) if isinstance(rows, list) else []

    @reads
    def _query(self, query: str, variables: dict | None = None) -> list:
        builder = self._client.query(query, variables or {})
        if hasattr(builder, "first"):
            result = builder.first()
        elif hasattr(builder, "execute"):
            result = builder.execute()
            if isinstance(result, list) and result:
                result = result[0]
        else:
            result = builder
        return json_safe(result) if result is not None else []

    @reads
    def _list(self, table: str, *, limit: int = 2000, where: str | None = None, variables: dict | None = None) -> list[dict]:
        if table not in TABLES:
            raise ValueError("Invalid internal table")
        if not 1 <= limit <= 50000:
            raise ValueError("Limit outside bounds")
        # where only from local, literal allowlist; no raw UI-supplied clauses.
        allowed = {None, "container_id = $container_id", "selection = $selection", "container_id = $container_id AND selection = $selection",
                   "container_id = $container_id AND role = $role"}
        if where not in allowed:
            raise ValueError("Query predicate not allowed")
        q = f"SELECT * FROM {table}" + (f" WHERE {where}" if where else "") + " LIMIT $limit;"
        return self._query(q, {**(variables or {}), "limit": limit})

    @staticmethod
    def _strip(doc: dict) -> dict:
        copy = dict(doc)
        copy.pop("id", None)
        return copy

    DELETE_BATCH = 1000

    def _delete_batched(self, select_ids: str, variables: dict) -> int:
        """Delete the records ``select_ids`` (a ``SELECT VALUE id ...`` query) names, at most DELETE_BATCH per statement.

        One DELETE of a whole large container outlived the 30 s query timeout live (2026-11-05: a 53,547-file
        Google Photos package). Output: the number of batches run. Stops when the query names nothing more.
        A batch the engine reports as a retryable transaction conflict is retried up to five times with backoff.
        """
        import time
        batches = 0
        while batches < 1_000_000:
            for attempt in range(6):
                try:
                    self._query(f"DELETE ({select_ids} LIMIT {self.DELETE_BATCH}) RETURN NONE;", variables)
                    break
                except Exception as exc:
                    # Deleting the same IDs again is a no-op, so a conflict the engine says can be retried is retried
                    # (live 2026-11-05: 'Transaction conflict: Resource busy' beside a concurrent index build).
                    if "can be retried" not in str(exc) or attempt == 5:
                        raise
                    time.sleep(0.5 * 2 ** attempt)
            batches += 1
            if not self._query(f"{select_ids} LIMIT 1;", variables):
                break
        return batches

    def _delete_container_rows(self, container_id: str, package_ids: list[str]) -> None:
        """Remove a container's edges, occurrences, packages and findings in bounded batches (not the container row)."""
        self._delete_batched("SELECT VALUE id FROM $r->cs_edge", {"r": self._rid("cs_container", container_id)})
        for package_id in package_ids:
            self._delete_batched("SELECT VALUE id FROM $r->cs_edge", {"r": self._rid("cs_package", package_id)})
        for table in ("cs_occurrence", "cs_package", "cs_finding"):
            self._delete_batched(f"SELECT VALUE id FROM {table} WHERE container_id = $c", {"c": container_id})

    def _clear_container_rows(self, container_id: str) -> dict[str, str]:
        """Remove one container's packages, occurrences, findings and their edges before a rescan rewrites them.

        Output: the triage selection of each package that existed, so the rescan keeps the owner's choices.
        A rescan replaces what an earlier scan proposed; otherwise rows the detectors no longer produce (a
        stale finding, the 4,257 files a fixed grouping no longer gives a container) would stay (fix 2026-11-05).
        """
        container = self.get_container(container_id)
        owned = self._query("SELECT VALUE unit_id FROM cs_package WHERE "
                            "container_id = $container AND (package_revision ?? 0) > 0 LIMIT 1;",
                            {"container": container_id})
        if (container and container.get("record_kind") == "working") or owned:
            # Accepted snapshots and their observations survive discovery replacement.
            return {}
        packages = self._list("cs_package", where="container_id = $container_id",
                              variables={"container_id": container_id}, limit=50000)
        selections = {r["unit_id"]: r.get("selection") or "pending" for r in packages}
        self._delete_container_rows(container_id, list(selections))
        return selections

    @writes
    def save_report(self, report: DiscoveryReport, *, source_label: str = "manual_scan") -> dict:
        """Persist a scan: each container's rows are replaced, reviewed package selections are kept.

        Input: a validated DiscoveryReport and the source label. Effects: per container, the packages,
        occurrences, findings and edges of an earlier scan are removed and rewritten; a package that is
        proposed again keeps its triage selection. Never touches source files.
        """
        validate_report(report)
        # Preserve reviewed selections across repeated read-only scans.
        stamp = utcnow()
        saved = {"containers": 0, "packages": 0, "occurrences": 0, "findings": 0, "edges": 0}
        previous_selection: dict[str, str] = {}
        for c in report.containers:
            previous_selection.update(self._clear_container_rows(c.id))
        occurrences: list[tuple[str, dict]] = []
        edges: list[tuple[str, str, str, str, str, dict]] = []
        container_rows: list[dict] = []
        package_rows: list[dict] = []
        for c in report.containers:
            current = self.get_container(c.id)
            if current and current.get("record_kind") == "working":
                continue
            row = {"unit_id": c.id, "container_id": c.id, "provider": c.provider,
                "export_key": c.export_key, "account_id": c.account_id, "confidence": c.confidence,
                "member_count": len(c.members), "source_label": source_label, "indexed_at": stamp,
                "payload": c.as_dict()}
            self._write("cs_container", c.id, row)
            container_rows.append(json_safe(row))
            saved["containers"] += 1
        # Doc-3: the container documents first (a package must point at an existing container), tagged at creation.
        self._mirror_containers(container_rows, tag_source="creation")
        for p in report.packages:
            current = self.get_package(p.id)
            if current and current.get("package_revision", 0) > 0:
                proposal_id = digest_id("rescan-proposal", p.id, json.dumps(p.as_dict(), sort_keys=True))
                self._write("cs_meta", proposal_id, {"unit_id": proposal_id, "kind": "package_proposal",
                            "package_id": p.id, "indexed_at": stamp, "payload": p.as_dict()})
                # Discovery is a proposal; it cannot overwrite accepted identity or decisions.
                continue
            selection = previous_selection.get(p.id, p.selection)
            pdata = p.as_dict()
            pdata["selection"] = selection
            package_doc = {"unit_id": p.id, "container_id": p.container_id,
                "group_key": p.group_key, "kind": p.kind, "representation": p.representation,
                "confidence": p.confidence, "selection": selection, "member_count": len(p.members),
                "message_count": p.stats.get("record_count", p.stats.get("message_count", 0)) or 0,
                "indexed_at": stamp, "payload": pdata}
            if selection == "keep":
                manifest = {"schema_version": SCHEMA_VERSION, "manifest_type": "package_manifest", **pdata}
                package_doc["manifest_json"] = manifest
                package_doc["manifest_yaml"] = yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False)
            self._write("cs_package", p.id, package_doc)
            package_rows.append(json_safe(package_doc))
            saved["packages"] += 1
            edges.append(("cs_container", p.container_id, "cs_package", p.id, "CONTAINS_PACKAGE", {}))
            for m in p.members:
                # Source locators are preserved as strings; no filesystem writes.
                eid = digest_id(p.id, m.uri, m.record_pointer or "", m.role)
                occurrences.append((eid, {"unit_id": eid, "container_id": p.container_id,
                    "package_id": p.id, "uri": m.uri, "path": m.path, "role": m.role,
                    "record_pointer": m.record_pointer, "payload": json_safe(m.__dict__)}))
                edges.append(("cs_package", p.id, "cs_occurrence", eid, "HAS_MEMBER", {"role": m.role}))
        for i, row in enumerate(report.unresolved):
            fid = digest_id("issue", row.get("container_id", "global"), json.dumps(json_safe(row), sort_keys=True))
            self._write("cs_finding", fid, {"unit_id": fid, "container_id": row.get("container_id"),
                 "code": row.get("code", "unresolved"), "indexed_at": stamp, "payload": row})
            saved["findings"] += 1
        files = {}
        for row in report.inventory:
            if row.kind == "file":
                files.setdefault(row.path, []).append(row)
        for c in report.containers:
            # Some indexed physical files are not selected package members.
            for path in c.members:
                for row in files.get(path, []):
                    eid = digest_id("physical", c.id, row.uri, row.path, row.version_id or "")
                    occurrences.append((eid, {"unit_id": eid, "container_id": c.id,
                        "package_id": None, "uri": row.uri, "path": row.path,
                        "role": "container_source", "record_pointer": row.record_pointer,
                        "payload": row.as_dict()}))
                    edges.append(("cs_container", c.id, "cs_occurrence", eid, "HAS_SOURCE", {}))
        self._write_many("cs_occurrence", occurrences)
        saved["occurrences"] = len(occurrences)
        self._write_edges(edges)
        saved["edges"] = len(edges)
        # Doc-3: package documents (processing stamps kept), tagged; a package this scan no longer proposes loses its
        # document, as its cs_package row was cleared above (accepted packages are kept by both).
        written = {c["unit_id"] for c in container_rows}
        self._mirror_packages(package_rows, tag_source="creation")
        for cid in written:
            self._delete_documents(cid, keep={r["unit_id"] for r in package_rows if r["container_id"] == cid})
        return {"saved": saved, "source_files_modified": False, "namespace": self.config.namespace, "database": self.config.database}

    @writes
    def _edge(self, from_table: str, from_id: str, to_table: str, to_id: str, relation: str, props: dict) -> None:
        edge_id = digest_id("edge", from_table, from_id, to_table, to_id, relation)
        # cs_edge TYPE RELATION is a native Surreal graph edge table; stable IDs
        # keep reruns idempotent. Never store pseudo edges only in JSON.
        self._write_edge(edge_id, {
            "unit_id": edge_id, "in": self._rid(from_table, from_id), "out": self._rid(to_table, to_id),
            "relation": relation, "evidence": json_safe(props)})

    @writes
    def _write_edge(self, edge_id: str, payload: dict) -> None:
        # Normal UPSERT is not a substitute for relation creation/graph adjacency.
        old = self._read("cs_edge", edge_id)
        if old and any(str(old.get(key)) != str(payload.get(key)) for key in ("in", "out")):
            raise ValueError("Existing graph edge endpoints cannot be reassigned")
        record = {**payload, "id": self._rid("cs_edge", edge_id)}
        self._query(
            "INSERT RELATION INTO cs_edge $edge "
            "ON DUPLICATE KEY UPDATE unit_id = $input.unit_id, "
            "relation = $input.relation, evidence = $input.evidence RETURN AFTER;",
            {"edge": record})

    @reads
    def list_containers(self, *, limit: int = 1000) -> list[dict]:
        """Every container row, detector candidates included (scans, tests). Doc-4: read from the container
        documents once they are ready, else from ``cs_container``. Read-only."""
        if self.documents_ready:
            return [docs.row_from_container(d) for d in
                    self._query("SELECT * FROM container LIMIT $limit;", {"limit": limit}) or []]
        return [self._strip(r) for r in self._list("cs_container", limit=limit)]

    @reads
    def get_container(self, container_id: str) -> dict | None:
        """One container row by ID, or None. Doc-4: from ``container:<id>`` once documents are ready. Read-only."""
        if self.documents_ready:
            doc = self._query("SELECT * FROM ONLY $r;", {"r": self._doc_rid("container", container_id)})
            return docs.row_from_container(doc) if doc else None
        r = self._read("cs_container", container_id)
        return self._strip(r) if r else None

    @reads
    def list_created_containers(self, *, limit: int = 1000) -> list[dict]:
        """List the containers a person created, never what a detector found.

        Input: a row limit. Output: the ``cs_container`` rows whose ``record_kind`` is ``working`` (the kind
        ``MembershipStore.create`` writes), ordered by container ID. Detector rows (``save_report``) carry no
        ``record_kind``, so they are candidates and never appear here. Read-only. Pick it for any screen or
        route that lists containers; ``list_containers`` still returns every row, for scans and tests.
        """
        if self.documents_ready:
            rows = self._query("SELECT * FROM container WHERE record_kind = 'working' ORDER BY id LIMIT $limit;",
                               {"limit": limit})
            return [docs.row_from_container(d) for d in rows or []]
        rows = self._query("SELECT * FROM cs_container WHERE record_kind = 'working' ORDER BY unit_id LIMIT $limit;",
                           {"limit": limit})
        return [self._strip(r) for r in rows]

    @reads
    def get_created_container(self, container_id: str) -> dict | None:
        """Return one container only if a person created it; a detector row (a candidate) returns None.

        Input: container ID. Output: the ``cs_container`` row with ``record_kind == "working"``, else None.
        Read-only. Pick it over ``get_container`` for routes that name a container to a person.
        """
        row = self.get_container(container_id)
        return row if row and row.get("record_kind") == "working" else None

    @reads
    def list_packages(self, *, container_id: str | None = None, selection: str | None = None, limit: int = 3000) -> list[dict]:
        """Package rows, optionally of one container and/or one triage selection, at most ``limit``.

        Doc-4: read from the package documents (``WHERE container = container:<id>``) once they are ready, else from
        ``cs_package``; either way each row has the ``cs_package`` shape (``payload.members`` included). Read-only.
        """
        if selection is not None and selection not in SELECTIONS:
            raise ValueError("Unsupported selection")
        if self.documents_ready:
            tests, variables = [], {"limit": limit}
            if container_id:
                tests.append("container = $container")
                variables["container"] = self._doc_rid("container", container_id)
            if selection:
                tests.append("selection = $selection")
                variables["selection"] = selection
            rows = self._query("SELECT * FROM package" + (" WHERE " + " AND ".join(tests) if tests else "")
                               + " LIMIT $limit;", variables)
            return [docs.row_from_package(d) for d in rows or []]
        tests, variables = [], {}
        if container_id:
            tests.append("container_id = $container_id")
            variables["container_id"] = container_id
        if selection:
            tests.append("selection = $selection")
            variables["selection"] = selection
        rows = self._list("cs_package", where=" AND ".join(tests) or None, variables=variables, limit=limit)
        return [self._strip(r) for r in rows]

    @reads
    def get_package(self, package_id: str) -> dict | None:
        """One package row by ID, or None. Doc-4: from ``package:<id>`` once documents are ready (the row then also
        carries ``processing``: extract_scope, brain_processed_at, brain_document_ids). Read-only."""
        if self.documents_ready:
            doc = self._query("SELECT * FROM ONLY $r;", {"r": self._doc_rid("package", package_id)})
            return docs.row_from_package(doc) if doc else None
        r = self._read("cs_package", package_id)
        return self._strip(r) if r else None

    @reads
    def package_manifest(self, package_id: str, *, as_yaml: bool = False):
        pkg = self.get_package(package_id)
        if pkg is None:
            raise KeyError("Unknown package")
        if pkg["selection"] != "keep":
            raise ValueError("Only explicitly kept packages have issued manifests")
        key = "manifest_yaml" if as_yaml else "manifest_json"
        manifest = pkg.get(key)
        if manifest is None:
            raise RuntimeError("Kept package missing its persisted manifest")
        return manifest

    @reads
    def container_manifest(self, container_id: str) -> dict:
        container = self.get_container(container_id)
        if container is None:
            raise KeyError("Unknown container")
        bundle = self.unit_bundle(container_id)
        selected = {p["id"]: p for p in bundle["packages"]}
        full = set(container["payload"].get("members", []))
        covered = {m["path"] for p in selected.values() for m in p.get("members", []) if "path" in m}
        sources = [r["payload"] for r in bundle["occurrences"] if r.get("role") == "container_source"]
        return {"schema_version": SCHEMA_VERSION, "manifest_type": "container_manifest",
            "container": container["payload"], "source_occurrences": sources,
            "package_ids": sorted(selected), "unassigned_in_packages": sorted(full - covered),
            "verification": {"source_files_untouched": True,
                "byte_hash_check": "not_automatically_performed",
                "scoped_unresolved": len(bundle["findings"])}}

    @reads
    def resolve_container(self, container_id: str) -> str | None:
        """Follow merge aliases from an old container ID to the one that holds it now, or None if it is gone."""
        seen = set()
        current = container_id
        while current and current not in seen and len(seen) < 10:
            seen.add(current)
            if self._read("cs_container", current):
                return current
            alias = self._read("cs_alias", current)
            current = alias.get("to") if alias else None
        return None

    @writes
    def delete_container(self, container_id: str, *, merged_into: str | None = None, reason: str = "") -> dict:
        """Remove one container with its packages, occurrences, findings and edges; optionally leave a merge alias.

        Inputs: the container ID; ``merged_into`` names the surviving container, so old links keep
        opening it. Output: counts removed. Never touches source files. Package triage choices are
        not carried over; callers merge only containers whose packages are all pending.
        """
        current = self.get_container(container_id)
        if current and current.get("record_kind") == "working":
            raise ValueError("Working membership must be edited through revisioned commands")
        if self._query("SELECT VALUE unit_id FROM cs_package WHERE container_id = $container "
                       "AND (package_revision ?? 0) > 0 LIMIT 1;",
                       {"container": container_id}):
            raise ValueError("Discovery has accepted packages; preserve its original source observations")
        packages = [r["unit_id"] for r in self._query(
            "SELECT unit_id FROM cs_package WHERE container_id = $c;", {"c": container_id}) or []]
        counted = self._query("SELECT count() AS n FROM cs_occurrence WHERE container_id = $c GROUP ALL;",
                              {"c": container_id})
        occurrences = counted[0]["n"] if counted else 0
        # Every edge starts at the container or one of its packages (CONTAINS_PACKAGE, HAS_SOURCE,
        # HAS_MEMBER), so edges are found by graph adjacency; rows go in bounded batches because a single
        # DELETE of a large container outlived the 30 s query timeout (live, 2026-11-04 and 2026-11-05).
        self._delete_container_rows(container_id, packages)
        self._query("DELETE $r;", {"r": self._rid("cs_container", container_id)})
        self._delete_documents(container_id, container=True)  # Doc-3: packages first, then the container
        if merged_into:
            self._write("cs_alias", container_id, {"unit_id": container_id, "to": merged_into,
                                                   "reason": reason, "at": utcnow()})
        return {"packages": len(packages), "occurrences": occurrences}

    @reads
    def container_files(self, container_id: str, *, limit: int = 50_000) -> dict:
        """A container's physical files, shaped like a package (``payload.members``), for the file viewer.

        Input: container ID (a merged ID follows its alias). Output: ``{"unit_id", "payload": {"members": [...]}}``
        with each file's path, URI, record pointer, size and B2 version, including files no package claims;
        ``truncated`` when the container has more files than ``limit`` (the workspace reads at most 50,000 rows).
        Raises KeyError when the container is unknown. Read-only.
        """
        container_id = self.resolve_container(container_id) or container_id
        if self.get_container(container_id) is None:
            raise KeyError("This container no longer exists (merged or removed)")
        rows = self._list("cs_occurrence", where="container_id = $container_id AND role = $role",
                          variables={"container_id": container_id, "role": "container_source"}, limit=limit)
        members = []
        for row in rows:
            payload = row.get("payload") or {}
            members.append({"path": row.get("path") or payload.get("path"), "uri": row.get("uri") or payload.get("uri"),
                            "record_pointer": row.get("record_pointer"),
                            "metadata": {"size": payload.get("size"), "version_id": payload.get("version_id")}})
        return {"unit_id": container_id, "payload": {"members": members}, "truncated": len(rows) >= limit}

    VIEW_MEMBERS = 500

    @classmethod
    def _cap_members(cls, package: dict) -> dict:
        """Keep at most VIEW_MEMBERS inline members of a package in the container view.

        A Takeout Google Photos package carried 53,547 members, so its container view weighed 15.5 MB (live
        2026-11-05). The full list stays on the package (GET /packages/{id}, /tree); the view says how many there
        are (``members_total``) and that it was cut (``members_truncated``).
        """
        payload = package.get("payload") or {}
        members = payload.get("members") or []
        if len(members) <= cls.VIEW_MEMBERS:
            return package
        return {**package, "payload": {**payload, "members": members[:cls.VIEW_MEMBERS],
                                       "members_total": len(members), "members_truncated": True}}

    @reads
    def container_view(self, container_id: str) -> dict:
        """Return one container with its packages and its findings, the record the Discovery and detail screens show.

        Input: container ID. Output: ``{"container", "packages", "findings"}``; raises KeyError when unknown.
        Read-only. Pick it over get_container when the screen needs the packages and findings too.
        """
        requested = container_id
        container_id = self.resolve_container(container_id) or container_id
        container = self.get_container(container_id)
        if container is None:
            raise KeyError("This container no longer exists (merged or removed)")
        if self.documents_ready:
            packages = self.nested_packages(container_id)
        else:
            packages = [self._cap_members(p) for p in self.list_packages(container_id=container_id, limit=10000)]
        findings = [self._strip(r) for r in self._list("cs_finding", where="container_id = $container_id",
                                                       variables={"container_id": container_id}, limit=5000)]
        return {"container": container, "packages": packages, "findings": findings,
                "merged_from": requested if requested != container_id else None,
                "tags": self.tags_of("container", container_id) if self.documents_ready else []}

    @reads
    def nested_packages(self, container_id: str, *, member_cap: int | None = None) -> list[dict]:
        """Read one container document with its packages nested inside it, in one query (shape C, owner 11-11 13:11).

        Inputs: container ID; ``member_cap`` (default VIEW_MEMBERS) caps the members returned per package.
        Output: ``cs_package``-shaped rows ordered by package ID, each with ``tags`` and, when cut,
        ``payload.members_total`` and ``payload.members_truncated`` (as ``_cap_members`` does). The cap is applied in
        the database, so a 53,547-member package never travels whole. Empty list when documents are not ready or the
        container is unknown. Read-only.
        """
        if not self.documents_ready:
            return []
        cap = self.VIEW_MEMBERS if member_cap is None else member_cap
        doc = self._query(
            "SELECT id, (SELECT *, array::slice(members, 0, $cap) AS member_head, array::len(members) AS members_total, "
            "->tagged->tag.label AS tag_labels OMIT members FROM package WHERE container = $parent.id ORDER BY id) "
            "AS nested FROM ONLY $r;", {"r": self._doc_rid("container", container_id), "cap": cap})
        out = []
        nested = (doc.get("nested") or []) if isinstance(doc, dict) else []
        for item in nested:
            head, total = item.pop("member_head", []) or [], item.pop("members_total", 0) or 0
            labels = sorted(item.pop("tag_labels", []) or [])
            row = docs.row_from_package(item, members=head)
            if total > len(head):
                row["payload"].update(members_total=total, members_truncated=True)
            row["tags"] = labels
            out.append(row)
        return out

    @reads
    def list_findings(self, *, limit: int = 2000) -> list[dict]:
        return [self._strip(r) for r in self._list("cs_finding", limit=limit)]

    @reads
    def roster(self) -> list[dict]:
        """People in conversation packages: one row per counterpart, across packages and containers.

        A package that holds many counterparts in one file (SMS backup, Snapchat JSON/HTML; 2026-11-09) lists them
        in ``payload.stats.counterparts``; each row counts there. Other packages count under their group key.
        """
        rows: dict[str, dict] = {}
        for p in self.list_packages(limit=10000):
            if p["kind"] != "human_conversation":
                continue
            listed = ((p.get("payload") or {}).get("stats") or {}).get("counterparts")
            people = ([(c.get("label") or c.get("username") or c.get("conversation_key"),
                        c.get("record_count") or (c.get("sms", 0) + c.get("mms", 0))) for c in listed]
                      if listed else [(p["group_key"], p.get("message_count", 0))])
            for key, count in people:
                item = rows.setdefault(key, {"group_key": key, "packages": 0,
                    "containers": set(), "representations": set(), "message_records_observed": 0,
                    "selection": set()})
                item["packages"] += 1
                item["containers"].add(p["container_id"])
                item["representations"].add(p["representation"])
                item["selection"].add(p["selection"])
                item["message_records_observed"] += count or 0
        return [{**v, "containers": len(v["containers"]), "representations": sorted(v["representations"]),
             "selection": sorted(v["selection"])} for k, v in sorted(rows.items())]

    @writes
    def triage(self, ids: list[str], action: str, *, actor: str = "operator", reason: str = "") -> dict:
        if action not in SELECTIONS:
            raise ValueError("Invalid triage action")
        if len(ids) > 500 or len(ids) != len(set(ids)):
            raise ValueError("Selection requires 1–500 unique package IDs")
        if not ids or not actor.strip():
            raise ValueError("Package IDs and actor required")
        # Validate all IDs first; never silently apply to only the valid subset.
        current = [self._read("cs_package", k) for k in ids]
        if any(x is None for x in current):
            raise KeyError("Package selection contains unknown ID")
        if any(x.get("package_revision", 0) > 0 for x in current):
            raise ValueError("Accepted packages require revisioned membership commands")
        changed = []
        for id_, pkg in zip(ids, current):
            if pkg["selection"] == action:
                continue
            old = pkg["selection"]
            raw = pkg["payload"]
            raw["selection"] = action
            doc = self._strip(pkg)
            doc.update(selection=action, payload=raw)
            if action == "keep":
                manifest = {"schema_version": SCHEMA_VERSION, "manifest_type": "package_manifest", **raw}
                doc["manifest_json"] = manifest
                doc["manifest_yaml"] = yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False)
            else:
                doc.pop("manifest_json", None)
                doc.pop("manifest_yaml", None)
            doc = docs.cs_row(doc)
            self._write("cs_package", id_, doc)
            self._mirror_packages([json_safe({**doc, "unit_id": id_})])
            event = {"package_id": id_, "container_id": pkg["container_id"], "old": old,
                "new": action, "actor": actor, "reason": reason, "at": utcnow()}
            audit_id = digest_id(id_, event["at"], old, action)
            self._write("cs_audit", audit_id, {"unit_id": audit_id, **event})
            changed.append(event)
        return {"changed": changed, "changed_count": len(changed), "source_files_modified": False}

    @reads
    def unit_bundle(self, container_id: str, *, kept_only: bool = True) -> dict:
        requested = container_id
        container_id = self.resolve_container(container_id) or container_id
        container = self.get_container(container_id)
        if container is None:
            raise KeyError("This container no longer exists (merged or removed)")
        if container.get("record_kind") == "working":
            raise ValueError("Revisioned membership requires its exact membership bundle; legacy Accept moves files")
        packages = self.list_packages(container_id=container_id, limit=10000)
        if kept_only:
            packages = [p for p in packages if p["selection"] == "keep"]
        allowed_ids = {p["unit_id"] for p in packages}
        occurrences = self._list("cs_occurrence", where="container_id = $container_id",
            variables={"container_id": container_id}, limit=30000)
        # Includes ALL physical source occurrences, plus record/package members
        # of kept packages. This keeps source-return navigable and originals whole.
        occurrences = [self._strip(x) for x in occurrences if x.get("package_id") in (None, *allowed_ids)]
        findings = [x for x in self.list_findings(limit=20000) if x.get("container_id") == container_id]
        return {"contract": UNIT_CONTRACT, "schema_version": SCHEMA_VERSION,
            "namespace": self.config.namespace, "database": self.config.database,
            "container": container["payload"],
            "packages": [p["payload"] for p in packages],
            "occurrences": occurrences,
            "findings": findings, "relationships": [relation for p in packages for relation in p["payload"].get("relationships", [])],
            "publication_policy": "selected_packages_only" if kept_only else "all_candidates",
            "source_files_modified": False}

    @writes
    def stage_for_platform(self, container_id: str) -> dict:
        bundle = self.unit_bundle(container_id, kept_only=True)
        return self.stage_platform_bundle(bundle)

    @writes
    def stage_platform_bundle(self, bundle: dict) -> dict:
        """Save one validated UnitBundle in the Studio outbox and return its immutable reference."""
        container_id = bundle["container"]["id"]
        serialized = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        fingerprint = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        key = digest_id("outbox", container_id, fingerprint)
        old = self._read("cs_outbox", key)
        if old:
            return {"outbox_id": key, "state": old.get("state"), "idempotent": True}
        self._write("cs_outbox", key, {"outbox_id": key, "container_id": container_id,
            "bundle_hash": fingerprint, "contract": UNIT_CONTRACT, "state": "pending",
            "created_at": utcnow(), "payload": bundle})
        return {"outbox_id": key, "state": "pending", "idempotent": False}

    @reads
    def get_outbox(self, outbox_id: str) -> dict | None:
        doc = self._read("cs_outbox", outbox_id)
        return self._strip(doc) if doc else None

    @writes
    def acknowledge_outbox(self, outbox_id: str, receipt: dict) -> dict:
        """Accept a verified remote acknowledgement, never a speculative success."""
        row = self.get_outbox(outbox_id)
        if row is None:
            raise KeyError("Unknown outbox ID")
        if receipt.get("bundle_hash") != row["bundle_hash"] or not receipt.get("platform_record_id"):
            raise ValueError("Platform receipt must confirm exact bundle hash and platform record ID")
        if row["state"] == "acknowledged":
            if row.get("receipt") != receipt:
                raise ValueError("Conflicting acknowledgement for an already completed publication")
            return {"outbox_id": outbox_id, "state": "acknowledged", "idempotent": True}
        row.update(state="acknowledged", acknowledged_at=utcnow(), receipt=receipt)
        self._write("cs_outbox", outbox_id, row)
        return {"outbox_id": outbox_id, "state": "acknowledged", "idempotent": False}

    @reads
    def list_outbox(self, *, limit: int = 100) -> list[dict]:
        return [{k: v for k, v in self._strip(r).items() if k != "payload"} for r in self._list("cs_outbox", limit=limit)]

    @reads
    def snapshot(self, *, limit_per_table: int = 50000) -> dict:
        # Exported snapshots are sensitive; only write to explicitly selected
        # local paths. No credentials included. No silent migration.
        return {"format": "container-studio.workspace-snapshot/v1", "schema_version": SCHEMA_VERSION,
            "source_backend": self.config.public(), "tables": {
                table: [self._strip(x) for x in self._list(table, limit=limit_per_table)]
                for table in TABLES if table != "cs_meta"}}

    @writes
    def import_snapshot(self, snapshot: dict, *, explicit: bool = False, allow_replace: bool = False) -> dict:
        if not explicit:
            raise PermissionError("Snapshot import requires explicit operator approval")
        if snapshot.get("format") != "container-studio.workspace-snapshot/v1":
            raise ValueError("Unsupported snapshot contract")
        if snapshot.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Snapshot schema mismatch; migration required")
        tables = snapshot.get("tables")
        if not isinstance(tables, dict) or any(t not in TABLES for t in tables):
            raise ValueError("Invalid snapshot table")
        records = []
        for table, rows in tables.items():
            if not isinstance(rows, list) or len(rows) > 100000:
                raise ValueError("Snapshot table exceeds safety bound")
            for row in rows:
                if not isinstance(row, dict) or not isinstance(row.get("unit_id") or row.get("outbox_id"), str):
                    raise ValueError("Snapshot record missing stable unit/outbox ID")
                key = row.get("unit_id") or row.get("outbox_id")
                if not allow_replace and self._read(table, key) is not None:
                    raise FileExistsError("Existing record requires explicit --allow-replace: " + table)
                records.append((table, key, row))
        for table, key, row in records:
            if table == "cs_edge":
                row = dict(row)
                for field_name in ("in", "out"):
                    value = row.get(field_name)
                    if not isinstance(value, str) or ":" not in value:
                        raise ValueError("Snapshot graph edge is missing a record pointer")
                    table_name, pointer = value.split(":", 1)
                    if table_name not in TABLES:
                        raise ValueError("Graph edge references an unknown table")
                    row[field_name] = self._rid(table_name, pointer)
                # Relations must retain typed in/out record pointers.
                self._write_edge(key, row)
            else:
                self._write(table, key, row)
        # Doc-3: imported containers and packages get their documents (containers first).
        self._mirror_containers([json_safe({**r, "unit_id": k}) for t, k, r in records if t == "cs_container"])
        self._mirror_packages([json_safe({**r, "unit_id": k}) for t, k, r in records if t == "cs_package"])
        return {"imported": len(records), "target": self.config.public(), "source_files_modified": False}
