"""Use the existing hosted SurrealDB transport for the platform's derived records."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class PlatformConfig:
    """An explicit existing server login; no namespace/database creation is permitted."""

    url: str
    username: str
    password: str = field(repr=False)
    namespace: str
    database: str
    auth_level: str = "database"


class PlatformWorkspace:
    """Borrow native sessions without invoking Container Studio's schema bootstrap.

    This adapter admits only the three intermediate tables in the configured
    Platform Store.
    It shares Studio's hosted session pool and transport, not its table registry.
    """

    def __init__(self, config: PlatformConfig):
        from propria_containerkit.sessions import ReentrantReadWriteLock, SessionManager
        from surrealdb import RecordID

        self.config = config
        self._lock = ReentrantReadWriteLock()
        self._manager = SessionManager.for_datastore(
            url=config.url,
            namespace=config.namespace,
            database=config.database,
            pooled=True,
            open_client=self._open_client,
            record_factory=RecordID,
            login_scope=(config.auth_level, config.username),
        )

    @classmethod
    def from_environment(cls) -> PlatformWorkspace:
        """Resolve the configured Platform Store and borrow its existing hosted transport."""
        from server.analysis.surreal_client import load_analysis_db_config

        cfg = load_analysis_db_config(convention="PLATFORM_STORE")
        return cls(
            PlatformConfig(
                url=cfg.rpc_url,
                username=cfg.username,
                password=cfg.password,
                namespace=cfg.namespace,
                database=cfg.database,
                auth_level=cfg.auth_level,
            )
        )

    def _open_client(self):
        """Open the existing transport and prove the database exists before any schema write."""
        from propria_containerkit.async_transport import AsyncSurrealBridge

        client = AsyncSurrealBridge(self.config.url)
        try:
            client.connect()
            credentials = {"username": self.config.username, "password": self.config.password}
            if self.config.auth_level in {"namespace", "database"}:
                credentials["namespace"] = self.config.namespace
            if self.config.auth_level == "database":
                credentials["database"] = self.config.database
            client.signin(credentials)
            client.use(self.config.namespace, self.config.database)
            client.query("INFO FOR DB;").first()
        except Exception:
            client.close()
            raise
        return client

    def _session_lock(self):
        """Return the local publication lock; unique database indexes fence other processes."""
        return self._lock

    def _rid(self, table: str, key: str):
        """Build a parameterized native record identity within this layer's finite table set."""
        from surrealdb import RecordID

        if table not in {
            "intermediate_revision",
            "intermediate_publication",
            "intermediate_review",
            "conversation_analysis_packet",
            "event_reconciliation",
            "evidence_assessment",
            "issue_analysis",
            "investigation_gap",
            "change_impact",
        }:
            raise ValueError("Table is outside intermediate record ownership")
        return RecordID(table, key)

    def _query(self, query: str, variables: dict | None = None):
        """Run one checked statement using a borrowed existing hosted connection."""
        from propria_containerkit.workspace import json_safe

        with self._manager.acquire() as lease:
            return json_safe(lease.client.query(query, variables or {}).first())

    def _read(self, table: str, key: str) -> dict | None:
        """Read one exact owned revision without selecting latest content or another store."""
        return self._query("SELECT * FROM ONLY $record;", {"record": self._rid(table, key)})
