"""Switchable embedded/hosted SurrealDB workspace for Container Studio.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (detectors write candidates only; legacy Accept and its outbox retired);
> engine series 3 or 4 (SurrealDB 4 cutover), 2026-11-13_

Both connection modes use precisely the same schema, record IDs and API.
No SQLite fallback. No surprise changes to an existing platform catalog. The
SurrealDB Python SDK 3.x is an OPTIONAL installation; missing support fails closed.

Detectors suggest; Matt selects (owner, 2026-11-11 22:52-22:55). What a scan, a reassembly, a set proposal, triage
or a snapshot import writes is a candidate and lives only in the candidate tables: a candidate container is a
``cs_container`` row without ``record_kind``, a candidate package is a ``cs_package`` row in one. They are read as
``candidate_container`` / ``candidate_package``. The ``container`` and ``package`` document tables hold only the
containers Matt created (``MembershipStore.create``) and the packages Matt adopted into them (a committed membership
action); the DDL below refuses anything else. Detection runs only when Matt starts it (owner, 22:59): connecting
detects, copies and proposes nothing.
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
from .locations import accepted_storage_schemes
from .models import DiscoveryReport
from .manifest import validate_report
from .sessions import DatastoreBusy, ReentrantReadWriteLock, SessionLease, SessionManager, SessionUnavailable
from .workspace_lock import EmbeddedWorkspaceLock, WorkspaceLocked

SCHEMA_VERSION = "1.0.0"
# The workspace store's own schema version, recorded in cs_meta:schema as ``store_schema_version``. Kept apart from
# SCHEMA_VERSION, which is the manifest and snapshot contract (schemas/*.schema.json pin it as a const and
# import_snapshot refuses any other), so a store change does not break existing manifests and snapshots.
# 1.1.0: the name_key fields and their unique indexes (NAME_KEY_DDL). Byline: Claude Code · Opus 5.5 · 2026-11-16
# (task surrealfix).
STORE_SCHEMA_VERSION = "1.1.0"
UNIT_CONTRACT = "container-studio.unit/v1"
# Names are unique ignoring case (Matt 2026-11-16 10:30: names must never break a file system; two names differing only
# by case collide on a case-insensitive one). naming.check_unique reads every name first and gives the helpful
# message; these unique indexes are the authority across processes (the per-process writer lock does not cover the Go
# worker's child steps). name_key is NONE for candidates (a candidate container has no record_kind 'working', a
# candidate package no owner_container_id), and a UNIQUE index skips NONE, so only created containers and adopted
# packages take part. lowercase() equals casefold for the ASCII names the guard allows. Surreal advisor review,
# 2026-11-16. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix).
NAME_KEY_DDL = (
    "DEFINE FIELD OVERWRITE name_key ON cs_container "
    "VALUE IF record_kind = 'working' AND label { label.lowercase() } ELSE { NONE };",
    "DEFINE INDEX IF NOT EXISTS cs_container_name_key ON cs_container FIELDS name_key UNIQUE;",
    "DEFINE FIELD OVERWRITE name_key ON cs_package "
    "VALUE IF (owner_container_id ?? '') != '' AND group_key { group_key.lowercase() } ELSE { NONE };",
    "DEFINE INDEX IF NOT EXISTS cs_package_name_key ON cs_package FIELDS name_key UNIQUE;",
)
# The name_key indexes, by the kind of record they name (the message names the index that refused a write).
NAME_KEY_INDEXES = {"cs_container_name_key": "container", "cs_package_name_key": "package"}
# cs_outbox belonged to the retired legacy Accept; it stays in the snapshot contract so the existing table and old
# snapshots stay readable, and nothing writes it any more (owner approved retiring Accept, 2026-11-11).
# cs_proposal holds what an agent proposes (create a container, adopt packages) until Matt approves or rejects it
# (owner, 2026-11-11 23:31; proposals.py).
TABLES = ("cs_container", "cs_package", "cs_occurrence", "cs_edge", "cs_finding", "cs_audit", "cs_outbox", "cs_meta",
          "cs_alias", "cs_membership_revision", "cs_membership_entry", "cs_proposal")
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
    "DEFINE FIELD OVERWRITE description ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE where_it_is ON container TYPE object FLEXIBLE;",
    "DEFINE FIELD OVERWRITE packages ON container COMPUTED <~package;",
    "DEFINE TABLE IF NOT EXISTS package SCHEMAFULL;",
    # A package belongs to a container Matt created (owner, 2026-11-11 22:52-22:55): the database refuses a package
    # whose container is missing or is not a created ('working') one. Adoption sets container = owner (below).
    "DEFINE FIELD OVERWRITE container ON package TYPE record<container> "
    "REFERENCE ON DELETE REJECT ASSERT $value.exists() AND $value.record_kind = 'working';",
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
    # Only a container Matt created ('working', MembershipStore.create) is written here; a detector's row is a
    # candidate and stays in cs_container. Byline: Claude Code · Opus 5.5 · 2026-11-11.
    "DEFINE FIELD OVERWRITE record_kind ON container TYPE string ASSERT $value = 'working';",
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
    "DEFINE FIELD OVERWRITE description ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE representation ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE confidence ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE selection ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE member_count ON package TYPE option<int>;",
    "DEFINE FIELD OVERWRITE message_count ON package TYPE option<number>;",
    "DEFINE FIELD OVERWRITE indexed_at ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE payload ON package TYPE object FLEXIBLE DEFAULT {};",
    "DEFINE FIELD OVERWRITE manifest_json ON package TYPE option<object> FLEXIBLE;",
    "DEFINE FIELD OVERWRITE manifest_yaml ON package TYPE option<string>;",
    # Matt's adoption: the created container that adopted the package (always the same as ``container``) and the
    # committed membership revision that did it. Both are required, so a package row without them is refused.
    "DEFINE FIELD OVERWRITE owner ON package TYPE record<container> "
    "ASSERT $value.exists() AND $value.record_kind = 'working' AND $value = $this.container;",
    "DEFINE FIELD OVERWRITE package_revision ON package TYPE option<int>;",
    "DEFINE FIELD OVERWRITE accepted_revision_id ON package TYPE string ASSERT string::len($value) > 0;",
    # Where the adopted package was found: the candidate container's ID (a cs_container key, not a record link).
    "DEFINE FIELD OVERWRITE candidate_container_id ON package TYPE option<string>;",
    # Processing state on the package itself (owner 2026-11-11 10:17: the stamp is a field on the row, no cursor).
    # Container Studio never writes these three; processing does.
    "DEFINE FIELD OVERWRITE extract_scope ON package TYPE option<object> FLEXIBLE;",
    "DEFINE FIELD OVERWRITE brain_processed_at ON package TYPE option<datetime>;",
    "DEFINE FIELD OVERWRITE brain_document_ids ON package TYPE array<string> DEFAULT [];",
    "DEFINE INDEX IF NOT EXISTS package_container ON package FIELDS container;",
    "DEFINE INDEX IF NOT EXISTS package_kind ON package FIELDS kind;",
    "DEFINE INDEX IF NOT EXISTS container_record_kind ON container FIELDS record_kind;",
    # These tables have no candidate stage (owner, 2026-11-11 22:52-22:55): every row written is created or adopted,
    # so stage can only be 'created'. The 58 container and 1,312 package candidate copies the retired migrate_rows left
    # here keep their stored 'candidate' value (a field definition does not rewrite stored rows); no read answers them,
    # and they go with the old workspace after a verified backup. Tags and tag edges derive stage from these.
    # Byline: Claude Code · Opus 5.5 · 2026-11-11.
    "DEFINE FIELD OVERWRITE stage ON container TYPE string DEFAULT 'created' ASSERT $value = 'created';",
    "DEFINE FIELD OVERWRITE stage ON package TYPE string DEFAULT 'created' ASSERT $value = 'created';",
    # Nothing takes effect until Matt approves it (owner, 2026-11-11 23:31): his own create or adopt is a proposal
    # and its approval in one step; an agent's is a cs_proposal row until he approves it. Every row here carries
    # approved_by = 'matt' (the platform store's rule, kept the same here) and the proposal it came from, if any.
    "DEFINE FIELD OVERWRITE approved_by ON container TYPE string ASSERT $value = 'matt';",
    "DEFINE FIELD OVERWRITE approved_by ON package TYPE string ASSERT $value = 'matt';",
    "DEFINE FIELD OVERWRITE proposal_id ON container TYPE option<string>;",
    "DEFINE FIELD OVERWRITE proposal_id ON package TYPE option<string>;",
    "DEFINE FIELD OVERWRITE stage ON tagged COMPUTED in.stage ?? 'candidate';",
    "DEFINE FIELD OVERWRITE stage ON tag COMPUTED "
    "IF 'created' IN (<-tagged.stage ?? []) THEN 'created' ELSE 'candidate' END;",
    "DEFINE INDEX IF NOT EXISTS container_stage ON container FIELDS stage;",
    "DEFINE INDEX IF NOT EXISTS package_stage ON package FIELDS stage;",
)
DOC_TABLES = ("container", "package", "tag", "tagged")
_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest_id(*parts: str) -> str:
    raw = "\x1f".join(str(v) for v in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def summaries_message_count(summaries: list) -> int:
    """SMS plus MMS records across stored SBV summaries (``summary.kinds``); call-log records are not messages."""
    total = 0
    for entry in summaries:
        kinds = ((entry or {}).get("summary") or {}).get("kinds") or {}
        total += int(kinds.get("sms") or 0) + int(kinds.get("mms") or 0)
    return total


def summary_matches_size(entry: Mapping[str, Any], size: Any) -> bool:
    """Whether a stored summary still describes a file of this size (unknown sizes are kept)."""
    read = ((entry or {}).get("source") or {}).get("byte_length")
    return size in (None, 0) or read in (None, 0) or int(read) == int(size)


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
    namespace: str = "analysis"
    database: str = "main"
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
        # SurrealDB 4 cutover (owner-approved, 2026-11-13): the hosted server is 4.0.1; 3 stays allowed for the
        # embedded desktop engine and for rollback.
        if not re.fullmatch(r"[34](?:\.\d+)?", self.engine_series):
            raise ValueError("CS_DB_ENGINE_SERIES must be 3 or 4, or a minor series such as 3.0 or 4.0")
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
            namespace=env.get("CS_DB_NAMESPACE") or values.get("namespace", "analysis"),
            database=env.get("CS_DB_DATABASE") or values.get("database", "main"),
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
        # Document model. ``documents``: the container/package tables are defined here, so creating a container and
        # adopting a package also write them. ``documents_ready``: their reads are on. Nothing is copied into them.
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
            self._schema_batch([
                f"DEFINE TABLE IF NOT EXISTS {name}" + (" TYPE RELATION" if name == "cs_edge" else "") + ";"
                for name in TABLES
            ])
            self._ensure_relation_table()
            indexes = [
                f"DEFINE INDEX IF NOT EXISTS {name}_container ON {name} FIELDS container_id CONCURRENTLY;"
                for name in ("cs_occurrence", "cs_package", "cs_finding")
            ]
            self._schema_batch([
                *indexes,
                "DEFINE INDEX IF NOT EXISTS cs_membership_entry_page ON cs_membership_entry FIELDS revision_id, unit_id;",
                "DEFINE INDEX IF NOT EXISTS cs_occurrence_enumeration ON cs_occurrence FIELDS enumeration_id, unit_id;",
                *NAME_KEY_DDL,
            ])
            self._write("cs_meta", "schema", {"schema_version": SCHEMA_VERSION, "unit_contract": UNIT_CONTRACT,
                                              "store_schema_version": STORE_SCHEMA_VERSION})
            self._connected = True
            self._lifecycle = "ready"
            if self.config.mode == "hosted":
                # Hosted workspaces define the document tables on every connect. The embedded engine the SDK pin ships
                # (surrealdb-embedded, engine 3.2.4) accepts the same DDL and the real-engine tests call
                # enable_documents on it, but the desktop's embedded store is not switched to documents.
                self.enable_documents()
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

    def _schema_batch(self, statements) -> None:
        """Send each ordered group once. The SDK raises on any failed statement."""
        if self.config.mode != "hosted":
            for statement in statements:
                self._query(statement)
            return
        batch = self._client.query("\n".join(statements), {})
        results = batch.results if hasattr(batch, "results") else batch.execute()
        if len(results) != len(statements):
            raise WorkspaceUnavailable("Incomplete workspace schema response")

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
        self._schema_batch(DOCUMENT_DDL)

    def _doc_rid(self, table: str, key: str) -> Any:
        """A typed record ID in one of the document tables (DOC_TABLES); any other table is refused."""
        if table not in DOC_TABLES:
            raise ValueError("Invalid document table")
        return self._record_factory(table, key)

    def enable_documents(self) -> None:
        """Define the container/package document tables and turn their reads and writes on; copy nothing into them.

        Inputs: none (connected workspace). Output: none. Effects: ``define_document_schema`` (idempotent DDL), then
        ``documents`` and ``documents_ready`` are set. No row is read from or copied out of the candidate tables
        (owner, 2026-11-11 22:52-22:59: candidates stay candidates; detection runs only when Matt starts it). Never
        raises: a failure is kept in ``document_error`` (shown by ``runtime_status``) and the document routes answer
        503 naming it, while the candidate tables keep working. ``connect`` calls it on hosted workspaces.
        """
        try:
            self.define_document_schema()
            self.documents = self.documents_ready = True
            self.document_error = None
        except Exception as exc:  # reported, never hidden: runtime_status()["documents"]["error"]
            self.documents = self.documents_ready = False
            self.document_error = f"{type(exc).__name__}: {exc}"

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
    def _apply_tags(self, items: list[tuple[str, str, list[str]]], source: str) -> int:
        """Create ``tag:<slug>`` nodes and one ``tagged`` edge per (document, tag), keeping existing ones.

        Inputs: ``(table, key, slugs)`` per document and the edge's ``source`` (``adoption``; older edges say
        ``creation`` or ``migration``).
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

    def _require_documents(self) -> None:
        """Raise WorkspaceUnavailable naming why the document reads are off (embedded store, or counts differ)."""
        if not self.documents_ready:
            raise WorkspaceUnavailable("Container and package documents are not readable here: "
                                       + (self.document_error or "this is not a hosted workspace"))

    @reads
    def package_summaries(self, *, container_id: str | None = None, kind: str | None = None,
                          tag: str | None = None, processed: bool | None = None, after: str = "",
                          limit: int = 100, processable: bool | None = None) -> dict:
        """Select adopted packages from the documents, one page at a time: how processing finds the packages to work.

        Every package here was adopted by Matt into a container he created (owner, 2026-11-11 22:52-22:55), so every
        one is processable (owner, 16:36); detector candidates are read with ``candidate_package_summaries``.
        Inputs: ``processable`` (True or None: every adopted package; False: none, since no package here is
        unprocessable), optional ``container_id`` (Matt's created container), ``kind`` (``ai_conversation``),
        ``tag`` slug (``ai-chat``), ``processed`` (False: ``brain_processed_at`` is NONE; True: it is set),
        ``after`` (the previous page's ``next_cursor``) and ``limit`` 1-1000. Output: ``{packages:
        [package_summary], next_cursor}`` ordered by package ID; no member lists. Read-only. Raises
        WorkspaceUnavailable when documents are not ready.
        """
        self._require_documents()
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be 1-1000")
        if processable is False:
            return {"packages": [], "next_cursor": None}
        tests, variables = [docs.ADOPTED], {"limit": limit + 1}
        if container_id:
            tests.append("owner = $container")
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
    def container_summaries(self, *, after: str = "", limit: int = 100) -> dict:
        """List the containers Matt created, a page at a time (none until he creates one).

        Only ``record_kind = 'working'`` rows are read, so the candidate copies an older build left in this table are
        never answered as containers; candidates are read with ``candidate_container_summaries``. Inputs: ``after``
        (previous ``next_cursor``) and ``limit`` 1-1000. Output: ``{containers: [{container_id, label, record_kind,
        export_key, where_it_is, membership_revision, package_count, tags}], next_cursor}`` ordered by ID. Read-only.
        Raises WorkspaceUnavailable when documents are not ready.

        ``package_count`` uses the same ``ADOPTED`` test and subquery as ``container_document`` so the list and the
        detail route cannot disagree about how much is in a container.
        """
        self._require_documents()
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be 1-1000")
        tests, variables = [docs.CREATED], {"limit": limit + 1}
        if after:
            tests.append("id > $after")
            variables["after"] = self._doc_rid("container", after)
        rows = self._query(
            "SELECT id, label, provider, record_kind, confidence, export_key, where_it_is, membership_revision, "
            "->tagged->tag.label AS tags, "
            f"count((SELECT VALUE id FROM package WHERE owner = $parent.id AND {docs.ADOPTED})) AS package_count "
            "FROM container WHERE " + " AND ".join(tests) + " ORDER BY id LIMIT $limit;", variables) or []
        items = [{**{k: v for k, v in r.items() if k != "id"}, "container_id": docs.record_key(r.get("id")),
                  "tags": sorted(r.get("tags") or [])} for r in rows[:limit]]
        return {"containers": items, "next_cursor": items[-1]["container_id"] if len(rows) > limit else None}

    @reads
    def container_document(self, container_id: str, *, package_limit: int = 5000) -> dict | None:
        """Read one container Matt created with the packages he adopted nested inside it (shape C), in one query.

        Inputs: container ID and ``package_limit``. Output: ``{container: {container_id, label, record_kind,
        export_key, where_it_is, membership_revision, tags, package_count}, packages: [package_summary],
        packages_truncated}``, or None when there is no created container of that ID (a candidate answers None; read it
        with ``candidate_container_document``). Read-only. Raises WorkspaceUnavailable when documents are not ready.
        """
        self._require_documents()
        doc = self._query(
            "SELECT id, label, provider, record_kind, confidence, export_key, where_it_is, membership_revision, "
            "->tagged->tag.label AS tags, "
            f"count((SELECT VALUE id FROM package WHERE owner = $parent.id AND {docs.ADOPTED})) AS package_count, "
            f"(SELECT {docs.SUMMARY_SELECT} FROM package WHERE owner = $parent.id AND {docs.ADOPTED} "
            "ORDER BY id LIMIT $n) AS nested "
            f"FROM ONLY $r WHERE {docs.CREATED};",
            {"r": self._doc_rid("container", container_id), "n": package_limit})
        if not isinstance(doc, dict) or not doc.get("id"):
            return None
        nested = [docs.package_summary(p) for p in doc.pop("nested", None) or []]
        container = {"container_id": docs.record_key(doc.pop("id")), **doc, "tags": sorted(doc.get("tags") or [])}
        return {"container": container, "packages": nested,
                "packages_truncated": (container.get("package_count") or 0) > len(nested)}

    @reads
    def package_document(self, package_id: str, *, member_limit: int = 500) -> dict | None:
        """One package Matt adopted: summary, identity, stats and at most ``member_limit`` members.

        Output: the summary fields plus ``identity``, ``stats``, ``members`` (record pointers and URIs) and
        ``members_truncated``; None when no adopted package has that ID (read a candidate with
        ``candidate_package_document``). The cap is applied in the database. Read-only; needs documents.
        """
        self._require_documents()
        row = self._query(f"SELECT {docs.SUMMARY_SELECT}, array::slice(members, 0, $n) AS member_head "
                          f"FROM ONLY $r WHERE {docs.ADOPTED};",
                          {"r": self._doc_rid("package", package_id), "n": member_limit})
        if not isinstance(row, dict) or not row.get("id"):
            return None
        members = row.get("member_head") or []
        return {**docs.package_summary(row), "identity": row.get("identity") or {}, "stats": row.get("stats") or {},
                "members": members, "members_truncated": (row.get("members_total") or 0) > len(members)}

    @reads
    def package_summary(self, package_id: str) -> dict | None:
        """One adopted package's summary (no member list), or None. Read-only; needs documents ready."""
        self._require_documents()
        row = self._query(f"SELECT {docs.SUMMARY_SELECT} FROM ONLY $r WHERE {docs.ADOPTED};",
                          {"r": self._doc_rid("package", package_id)})
        return docs.package_summary(row) if isinstance(row, dict) and row.get("id") else None

    # Candidate reads (owner, 2026-11-11 22:52-22:55): what detectors suggest, from the candidate tables only, always
    # named candidates. Matt selects from these; adopting one copies it into ``package`` (membership.py).
    @reads
    def _working_container_ids(self) -> list[str]:
        """IDs of the containers Matt created (``cs_container`` heads with ``record_kind = 'working'``)."""
        return [str(x) for x in self._query(
            "SELECT VALUE unit_id FROM cs_container WHERE record_kind = 'working';") or []]

    @reads
    def candidate_container_summaries(self, *, provider: str | None = None, after: str = "",
                                      limit: int = 100) -> dict:
        """List candidate containers (what detectors suggested), a page at a time, from ``cs_container``.

        Inputs: optional ``provider`` (detector, e.g. ``ai_chat``), ``after`` (previous ``next_cursor``), ``limit``
        1-1000. Output: ``{candidate_containers: [candidate_container_summary], next_cursor}`` ordered by ID; each
        carries its candidate package count and tags derived from the detector's output. A created container is never
        listed. Read-only; works on embedded and hosted workspaces alike.
        """
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be 1-1000")
        tests, variables = [docs.CANDIDATE_CONTAINER, "unit_id > $after"], {"after": after, "limit": limit + 1}
        if provider:
            tests.append("provider = $provider")
            variables["provider"] = provider
        rows = self._query(f"SELECT {docs.CANDIDATE_CONTAINER_SELECT} FROM cs_container WHERE "
                           + " AND ".join(tests) + " ORDER BY unit_id LIMIT $limit;", variables) or []
        items = [docs.candidate_container_summary(r) for r in rows[:limit]]
        return {"candidate_containers": items,
                "next_cursor": items[-1]["candidate_container_id"] if len(rows) > limit else None}

    @reads
    def candidate_container_document(self, candidate_container_id: str, *, package_limit: int = 5000) -> dict | None:
        """One candidate container with its candidate packages, from the candidate tables.

        Inputs: candidate container ID and ``package_limit``. Output: ``{candidate_container: summary,
        candidate_packages: [candidate_package_summary], candidate_packages_truncated}``, or None when there is no
        candidate of that ID (a created container answers None). Read-only.
        """
        row = self._query(f"SELECT {docs.CANDIDATE_CONTAINER_SELECT} FROM cs_container WHERE unit_id = $c "
                          f"AND {docs.CANDIDATE_CONTAINER} LIMIT 1;", {"c": candidate_container_id}) or []
        if not row:
            return None
        nested = self._query(f"SELECT {docs.CANDIDATE_PACKAGE_SELECT} FROM cs_package WHERE container_id = $c "
                             "ORDER BY unit_id LIMIT $n;", {"c": candidate_container_id, "n": package_limit}) or []
        summary = docs.candidate_container_summary(row[0])
        return {"candidate_container": summary,
                "candidate_packages": [docs.candidate_package_summary(p) for p in nested],
                "candidate_packages_truncated": summary["candidate_package_count"] > len(nested)}

    @reads
    def candidate_package_summaries(self, *, candidate_container_id: str | None = None, kind: str | None = None,
                                    provider: str | None = None, name: str = "", adoption: str = "all",
                                    sort: str = "id", group: str = "none", after: str = "", limit: int = 100) -> dict:
        """List candidate packages (what detectors suggested), a page at a time, from ``cs_package``.

        Filter by candidate container, detector, type, displayed name and adoption. Optional type groups and name
        or file count ordering use ID as the final tie-breaker. A package
        Matt made inside his own container is not a candidate and is not listed; one he adopted stays a candidate
        here, with ``adopted_into`` naming his container. Read-only.
        """
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be 1-1000")
        tests, variables = ["unit_id != NONE"], {"after": after, "limit": limit + 1}
        display_name = ("string::lowercase(IF string::trim(payload.identity.title ?? '') != '' "
                        "THEN string::trim(payload.identity.title ?? '') "
                        "ELSE IF string::trim(group_key ?? '') != '' THEN string::trim(group_key ?? '') "
                        "ELSE unit_id END)")
        if name.strip():
            tests.append(f"string::contains({display_name}, $name)")
            variables["name"] = name.strip().lower()
        if adoption == "available":
            tests.append("(owner_container_id ?? '') = ''")
        elif adoption == "adopted":
            tests.append("(owner_container_id ?? '') != ''")
        if candidate_container_id:
            tests.append("container_id = $c")
            variables["c"] = candidate_container_id
        working = self._working_container_ids()
        if working:
            tests.append("container_id NOT IN $working")
            variables["working"] = working
        if provider:
            candidates = self._query(
                "SELECT VALUE unit_id FROM cs_container WHERE provider = $provider AND " + docs.CANDIDATE_CONTAINER + ";",
                {"provider": provider},
            ) or []
            if not candidates:
                return {"candidate_packages": [], "next_cursor": None}
            tests.append("container_id IN $detected")
            variables["detected"] = candidates
        if kind:
            tests.append("(kind ?? payload.kind) = $kind")
            variables["kind"] = kind
        order = []
        if group == "type":
            order.append(("sort_group", "kind ?? payload.kind ?? ''", "ASC"))
        if sort.startswith("name_"):
            order.append(("sort_value", display_name, "DESC" if sort == "name_desc" else "ASC"))
        elif sort.startswith("files_"):
            order.append(("sort_value", "array::len(payload.members ?? [])", "DESC" if sort == "files_desc" else "ASC"))
        extra_fields = "".join(f", ({expression}) AS {alias}" for alias, expression, _ in order)
        order_by = "".join(f"{alias} {direction}, " for alias, _, direction in order) + "unit_id ASC"
        cursor_test = "unit_id > $after"
        if after and order:
            anchors = self._query(f"SELECT unit_id{extra_fields} FROM cs_package WHERE unit_id = $after LIMIT 1;",
                                  {"after": after}) or []
            if not anchors:
                return {"candidate_packages": [], "next_cursor": None}
            for alias, expression, direction in reversed(order):
                variables[alias] = anchors[0][alias]
                comparison = "<" if direction == "DESC" else ">"
                cursor_test = (f"(({expression}) {comparison} ${alias} OR "
                               f"(({expression}) = ${alias} AND {cursor_test}))")
        if after or not order:
            tests.append(cursor_test)
        rows = self._query(f"SELECT {docs.CANDIDATE_PACKAGE_SELECT}{extra_fields} FROM cs_package WHERE "
                           + " AND ".join(tests) + f" ORDER BY {order_by} LIMIT $limit;", variables) or []
        items = [docs.candidate_package_summary(r) for r in rows[:limit]]
        return {"candidate_packages": items,
                "next_cursor": items[-1]["candidate_package_id"] if len(rows) > limit else None}

    @reads
    def candidate_package_document(self, candidate_package_id: str, *, member_limit: int = 500) -> dict | None:
        """One candidate package: summary, detector identity and stats, bounded members, and stored export coverage.

        Output: the candidate summary, capped members, detector coverage and alternate-form suggestions from the
        same stored scan; None when no candidate has that ID. The caps are applied in the database. Read-only.
        """
        rows = self._query(f"SELECT {docs.CANDIDATE_PACKAGE_SELECT}, indexed_at, "
                           "array::len((payload.unresolved ?? [])[WHERE code = 'package_content_unverified']) > 0 AS catalog_only, "
                           "array::slice(((payload.relationships ?? [])[WHERE type = 'SAME_EXPORT_FORM']).to, 0, 33) AS extracted_ids, "
                           "array::slice(payload.members ?? [], 0, $n) "
                           "AS member_head FROM cs_package WHERE unit_id = $p LIMIT 1;",
                           {"p": candidate_package_id, "n": member_limit}) or []
        if not rows or rows[0].get("container_id") in self._working_container_ids():
            return None
        row = rows[0]
        members = row.get("member_head") or []
        scan = {"container": row.get("container_id"), "stamp": row.get("indexed_at")}
        container = self._query("SELECT provider, payload.metadata.index_summary AS index_summary, "
                                "payload.metadata.expected_indexed_entries AS expected_indexed_entries, "
                                "payload.metadata.export_index_locations AS export_index_locations "
                                "FROM cs_container WHERE unit_id = $container AND indexed_at = $stamp LIMIT 1;", scan) or []
        metadata = container[0] if container else {}
        findings = self._query("SELECT code, payload.expected_count AS expected_count, payload.present_count AS present_count, "
                               "payload.unresolved_count AS unresolved_count, payload.relocated_candidates AS relocated_candidates "
                               "FROM cs_finding WHERE container_id = $container AND indexed_at = $stamp AND code INSIDE $codes "
                               "ORDER BY code LIMIT 65;", {**scan, "codes": list(docs.COVERAGE_FINDING_CODES)}) or []
        coverage = docs.candidate_export_coverage(metadata, findings[:64], catalog_only=bool(row.get("catalog_only")))
        coverage["findings_truncated"] = len(findings) > 64
        if coverage["findings_truncated"] and coverage["state"] == "checked":
            coverage["state"] = "limited"
        # These links use matching names, not byte equivalence. Never use them to drop or suppress a source.
        form = {**scan, "p": candidate_package_id}
        outgoing = row.get("extracted_ids") or []
        related = self._query("SELECT unit_id, group_key, unit_id INSIDE $out AS is_extracted FROM cs_package "
                              "WHERE container_id = $container AND indexed_at = $stamp AND unit_id != $p AND "
                              "(unit_id INSIDE $out OR $p INSIDE ((payload.relationships ?? [])"
                              "[WHERE type = 'SAME_EXPORT_FORM']).to) ORDER BY unit_id LIMIT 33;",
                              {**form, "out": outgoing}) or []
        return {**docs.candidate_package_summary(row), "identity": row.get("identity") or {},
                "stats": row.get("stats") or {}, "members": members,
                "detector_provider": metadata.get("provider"), "export_coverage": coverage,
                "related_export_forms": [{"candidate_package_id": r["unit_id"], "name": r.get("group_key") or r["unit_id"],
                                          "form": "extracted" if r["is_extracted"] else "archive"} for r in related[:32]],
                "related_export_forms_truncated": len(outgoing) > 32 or len(related) > 32,
                "members_truncated": (row.get("members_total") or 0) > len(members)}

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
            if self.candidate_container_document(container_id, package_limit=1) is not None:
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

    def _sms_summaries_of(self, container_id: str) -> dict[str, dict]:
        """The SBV summaries stored on one candidate container's packages, by member path. Read-only."""
        rows = self._query("SELECT unit_id, sms_summaries FROM cs_package WHERE container_id = $container "
                           "AND sms_summaries != NONE;", {"container": container_id})
        out: dict[str, dict] = {}
        for row in rows or []:
            for entry in (row or {}).get("sms_summaries") or []:
                if isinstance(entry, dict) and isinstance(entry.get("path"), str):
                    out[entry["path"]] = json_safe(entry)
        return out

    @writes
    def save_sms_summary(self, package_id: str, path: str, entry: Mapping[str, Any]) -> dict:
        """Store one SMS backup's SBV summary on its candidate package.

        Inputs: the candidate package ID, the backup's member path and ``{"source": {...}, "summary": {...}}`` as the
        Go Activity ``summarize_sms_backup_activity`` returned it. Effects: the package row's ``sms_summaries`` (one
        ``{path, source, summary}`` per backup, replaced for the same path) and ``message_count`` (SMS plus MMS of
        every summary) are updated; nothing else. A rescan keeps the summaries (``save_report``). Errors: KeyError
        when the package does not exist; ValueError when Matt adopted it (a detection summary belongs on a candidate)
        or the path is not one of its members. Reads no source file. Claude Code · Opus 5.5 · 2026-11-23 (task
        sbvsummary).
        """
        row = self._read("cs_package", package_id)
        if not row:
            raise KeyError(f"candidate package {package_id} does not exist")
        if (row.get("package_revision") or 0) > 0 or row.get("owner_container_id"):
            raise ValueError(f"package {package_id} is adopted; detection summaries are stored on candidates only")
        members = {m.get("path") for m in ((row.get("payload") or {}).get("members") or []) if isinstance(m, dict)}
        if path not in members:
            raise ValueError(f"{path} is not a member of package {package_id}")
        record = {"path": path, "source": dict(entry.get("source") or {}), "summary": dict(entry.get("summary") or {})}
        summaries = [s for s in (row.get("sms_summaries") or []) if isinstance(s, dict) and s.get("path") != path]
        summaries.append(json_safe(record))
        summaries.sort(key=lambda s: s["path"])
        row["sms_summaries"] = summaries
        row["message_count"] = summaries_message_count(summaries)
        self._write("cs_package", package_id, row)
        return {"package_id": package_id, "path": path, "summaries": len(summaries)}

    @writes
    def save_report(self, report: DiscoveryReport, *, source_label: str = "manual_scan") -> dict:
        """Persist a scan Matt started as candidates: each candidate container's rows are replaced, selections kept.

        Input: a validated DiscoveryReport and the source label. Effects: per candidate container, the candidate
        packages, occurrences, findings and edges of an earlier scan are removed and rewritten in the candidate
        tables (``cs_*``); a candidate package proposed again keeps its triage selection. Writes nothing to the
        ``container`` or ``package`` tables (owner, 2026-11-11 22:52-22:55: detectors suggest, Matt selects). Never
        touches source files.
        """
        validate_report(report)
        # Preserve reviewed selections across repeated read-only scans.
        stamp = utcnow()
        saved = {"containers": 0, "packages": 0, "occurrences": 0, "findings": 0, "edges": 0}
        previous_selection: dict[str, str] = {}
        # The SBV summaries of SMS backups survive a rescan the way selections do (task sbvsummary, 2026-11-23).
        previous_summaries: dict[str, dict] = {}
        for c in report.containers:
            previous_summaries.update(self._sms_summaries_of(c.id))
            previous_selection.update(self._clear_container_rows(c.id))
        sizes = {row.path: row.size for row in report.inventory if row.kind == "file"}
        occurrences: list[tuple[str, dict]] = []
        edges: list[tuple[str, str, str, str, str, dict]] = []
        for c in report.containers:
            current = self.get_container(c.id)
            if current and current.get("record_kind") == "working":
                continue
            row = {"unit_id": c.id, "container_id": c.id, "provider": c.provider,
                "export_key": c.export_key, "account_id": c.account_id, "confidence": c.confidence,
                "member_count": len(c.members), "source_label": source_label, "indexed_at": stamp,
                "payload": c.as_dict()}
            self._write("cs_container", c.id, row)
            saved["containers"] += 1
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
            kept = [previous_summaries[m.path] for m in p.members if m.path in previous_summaries
                    and summary_matches_size(previous_summaries[m.path], sizes.get(m.path))]
            if kept:
                package_doc["sms_summaries"] = kept
                package_doc["message_count"] = summaries_message_count(kept)
            if selection == "keep":
                manifest = {"schema_version": SCHEMA_VERSION, "manifest_type": "package_manifest", **pdata}
                package_doc["manifest_json"] = manifest
                package_doc["manifest_yaml"] = yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False)
            self._write("cs_package", p.id, package_doc)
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
        """Every ``cs_container`` row: candidate containers and the membership heads of created ones (scans,
        tests). Read-only. Pick ``list_created_containers`` or ``candidate_container_summaries`` for a screen."""
        return [self._strip(r) for r in self._list("cs_container", limit=limit)]

    @reads
    def get_container(self, container_id: str) -> dict | None:
        """One ``cs_container`` row by ID (a candidate container or a created container's membership head), or None.

        Read-only. Pick ``get_created_container`` for routes that name a container to a person.
        """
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
        """``cs_package`` rows (candidate packages, and packages Matt made inside his own container), optionally of
        one container and/or one triage selection, at most ``limit``; ``payload.members`` included. Read-only.
        """
        if selection is not None and selection not in SELECTIONS:
            raise ValueError("Unsupported selection")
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
        """One ``cs_package`` row by ID, or None. When Matt adopted it and documents are on, the row also carries
        ``processing`` (extract_scope, brain_processed_at, brain_document_ids) from its adopted package. Read-only."""
        r = self._read("cs_package", package_id)
        if not r:
            return None
        row = self._strip(r)
        if self.documents_ready and row.get("owner_container_id"):
            doc = self._query(f"SELECT extract_scope, brain_processed_at, brain_document_ids FROM ONLY $r "
                              f"WHERE {docs.ADOPTED};", {"r": self._doc_rid("package", package_id)})
            if isinstance(doc, dict) and doc:
                row["processing"] = {"extract_scope": doc.get("extract_scope"),
                                     "brain_processed_at": doc.get("brain_processed_at"),
                                     "brain_document_ids": doc.get("brain_document_ids") or []}
        return row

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
        """The sidecar manifest of one candidate container: its detector payload, physical sources and kept packages.

        Input: a candidate container ID (a merged ID follows its alias). Output: ``{schema_version, manifest_type,
        container, source_occurrences, package_ids, unassigned_in_packages, verification}``. Raises KeyError when
        unknown, ValueError for a created container (its membership revision is its manifest). Read-only.
        """
        container_id = self.resolve_container(container_id) or container_id
        container = self.get_container(container_id)
        if container is None:
            raise KeyError("Unknown container")
        if container.get("record_kind") == "working":
            raise ValueError("A created container's manifest is its committed membership revision")
        packages = [p for p in self.list_packages(container_id=container_id, limit=10000) if p["selection"] == "keep"]
        selected = {p["payload"]["id"]: p["payload"] for p in packages}
        occurrences = self._list("cs_occurrence", where="container_id = $container_id AND role = $role",
                                 variables={"container_id": container_id, "role": "container_source"}, limit=30000)
        findings = self._list("cs_finding", where="container_id = $container_id",
                              variables={"container_id": container_id}, limit=20000)
        full = set(container["payload"].get("members", []))
        covered = {m["path"] for p in selected.values() for m in p.get("members", []) if "path" in m}
        sources = [r["payload"] for r in occurrences]
        return {"schema_version": SCHEMA_VERSION, "manifest_type": "container_manifest",
            "container": container["payload"], "source_occurrences": sources,
            "package_ids": sorted(selected), "unassigned_in_packages": sorted(full - covered),
            "verification": {"source_files_untouched": True,
                "byte_hash_check": "not_automatically_performed",
                "scoped_unresolved": len(findings)}}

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
            raise ValueError("Matt adopted packages from this candidate; its source observations are kept")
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
        # Candidate tables only: the container/package tables are Matt's and are never touched by a merge.
        if merged_into:
            self._write("cs_alias", container_id, {"unit_id": container_id, "to": merged_into,
                                                   "reason": reason, "at": utcnow()})
        return {"packages": len(packages), "occurrences": occurrences}

    @writes
    def remove_cell(self, container_id: str) -> dict:
        """Remove one created cell and every record of it (Matt 2026-12-02: "Add a route to remove a cell" — "YES").

        Removes the cell head (``cs_container``) and document (``container``), the packages it owns (``cs_package``
        rows owned by it or filed under it, their ``package`` documents, occurrences, edges and tags), its membership
        revisions with their entries and summaries, and its audit, outbox and proposal rows. Output: the files its
        packages point at now (``kept_files``: B2 keys the caller must not hide) and counts. Never touches B2; the
        route hides the cell's leftover files. Raises KeyError when the ID is not a created cell.
        """
        head = self.get_container(container_id)
        if not head or head.get("record_kind") != "working":
            raise KeyError(f"{container_id} is not a created cell")
        packages = self._query("SELECT unit_id, payload FROM cs_package WHERE owner_container_id = $c "
                               "OR container_id = $c;", {"c": container_id}) or []
        package_ids = [row["unit_id"] for row in packages]
        prefixes = tuple(f"{s}://" for s in accepted_storage_schemes())
        kept = sorted({member["uri"] for row in packages for member in ((row.get("payload") or {}).get("members") or [])
                       if str(member.get("uri") or "").startswith(prefixes)})
        revisions = self._query("SELECT VALUE unit_id FROM cs_membership_revision WHERE container_id = $c;",
                                {"c": container_id}) or []
        for package_id in package_ids:
            self._delete_batched("SELECT VALUE id FROM $r->cs_edge", {"r": self._rid("cs_package", package_id)})
            self._query("DELETE $r->tagged; DELETE $r;", {"r": self._doc_rid("package", package_id)})
        self._delete_batched("SELECT VALUE id FROM $r->cs_edge", {"r": self._rid("cs_container", container_id)})
        self._delete_batched("SELECT VALUE id FROM cs_occurrence WHERE container_id = $c OR package_id INSIDE $p",
                             {"c": container_id, "p": package_ids})
        for table in ("cs_membership_entry", "cs_meta"):
            self._delete_batched(f"SELECT VALUE id FROM {table} WHERE revision_id INSIDE $r", {"r": revisions})
        for table in ("cs_membership_revision", "cs_audit", "cs_outbox", "cs_finding"):
            self._delete_batched(f"SELECT VALUE id FROM {table} WHERE container_id = $c", {"c": container_id})
        self._delete_batched("SELECT VALUE id FROM cs_proposal WHERE target = $c", {"c": container_id})
        self._delete_batched("SELECT VALUE id FROM cs_package WHERE unit_id INSIDE $p", {"p": package_ids})
        self._query("DELETE $r;", {"r": self._doc_rid("container", container_id)})
        self._query("DELETE $r;", {"r": self._rid("cs_container", container_id)})
        return {"container_id": container_id, "packages": len(package_ids), "revisions": len(revisions),
                "kept_files": kept}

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

        Since the HARD RULE (Matt, 2026-11-16) detectors store no counterpart rows, so a package counts under its
        group key; rows an older detector saved in ``payload.stats.counterparts`` still count until rescanned.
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
        """Set Matt's triage choice on candidate packages, in the candidate table only; audited, reversible.

        Inputs: 1-500 unique candidate package IDs, the selection, actor and reason. Output: the changes made.
        Refuses a package that has been adopted (its membership is revisioned). Never writes ``package``.
        """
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
            raise ValueError("Adopted packages change only through membership commands")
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
            event = {"package_id": id_, "container_id": pkg["container_id"], "old": old,
                "new": action, "actor": actor, "reason": reason, "at": utcnow()}
            audit_id = digest_id(id_, event["at"], old, action)
            self._write("cs_audit", audit_id, {"unit_id": audit_id, **event})
            changed.append(event)
        return {"changed": changed, "changed_count": len(changed), "source_files_modified": False}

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
                    raise ValueError("Snapshot record is missing its stable record ID")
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
        # The snapshot restores the cs_* tables only: nothing imported becomes a container or a package.
        return {"imported": len(records), "target": self.config.public(), "source_files_modified": False}
