"""Use the existing hosted SurrealDB transport for the platform's derived records."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class PlatformConfig:
    """An explicit existing server login; no namespace/database creation is permitted."""

    url: str
    username: str
    password: str = field(repr=False)
    namespace: str = "propria"
    database: str = "platform"
    auth_level: str = "database"


class PlatformWorkspace:
    """Borrow native sessions without invoking Container Studio's schema bootstrap.

    Membership remains in its owning Studio workspace. This adapter only admits
    the three intermediate tables in the existing propria.platform database.
    It shares Studio's hosted session pool and transport, not its table registry.
    """

    def __init__(self, config: PlatformConfig):
        from propria_containerkit.sessions import ReentrantReadWriteLock, SessionManager
        from surrealdb import RecordID

        if (config.namespace, config.database) != ("propria", "platform"):
            raise ValueError("Intermediate storage must target the existing propria.platform database")
        self.config = config
        self._lock = ReentrantReadWriteLock()
        self._manager = SessionManager.for_datastore(
            url=config.url,
            namespace=config.namespace,
            database=config.database,
            pooled=True,
            open_client=self._open_client,
            record_factory=RecordID,
        )

    @classmethod
    def from_environment(cls) -> PlatformWorkspace:
        """Resolve explicit platform credentials at point of use, without a legacy fallback.

        Inputs: PROPRIA_PLATFORM_SURREAL_URL/USER/PASSWORD_FILE. Output: lazy
        pooled binding. Effects: reads the existing server credential file only.
        Pick for platform records; Studio and Intake credentials keep their scopes.
        """
        from casebible_index.platform_connection import platform_connection

        connection = platform_connection()
        return cls(
            PlatformConfig(
                url=connection.endpoint,
                username=connection.username,
                password=connection.password,
                auth_level=connection.auth_level,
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

        if table not in {"intermediate_revision", "intermediate_publication", "intermediate_review"}:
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
