"""Unified connection and typed query helper for SurrealDB ``analysis/main``.

Share connection resolution without substituting the API, Platform Store, or S5 writer
credentials for one another (Stele TASK-310 / T2, DOC-320).
"""

from __future__ import annotations

import asyncio
import os
import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, TypeVar
from urllib.parse import quote, urlsplit, urlunsplit

import httpx
from pydantic import BaseModel

DEFAULT_NAMESPACE = "analysis"
DEFAULT_DATABASE = "main"
VALID_AUTH_LEVELS = frozenset({"root", "namespace", "database"})
_STORE_RE = re.compile(r"^[A-Za-z0-9_]+/[A-Za-z0-9_]+$")

T = TypeVar("T", bound=BaseModel)
Convention = Literal[
    "SURREAL_ANALYSIS", "ANALYSIS_SURREAL", "PACKAGE_ANALYSIS_SURREAL", "PLATFORM_STORE", "SURREALDB"
]


class AnalysisDBConfigError(RuntimeError):
    """Raised when no valid analysis/main SurrealDB configuration is available."""


class AnalysisDBQueryError(RuntimeError):
    """Raised when a SurrealDB HTTP or SDK query fails."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class AnalysisDBConfig:
    """Resolved connection parameters for SurrealDB ``analysis/main``."""

    http_url: str
    rpc_url: str
    username: str
    password: str = field(repr=False)
    namespace: str = DEFAULT_NAMESPACE
    database: str = DEFAULT_DATABASE
    auth_level: str = "root"
    convention: str = "SURREAL_ANALYSIS"

    def signin_params(self) -> dict[str, str]:
        """Build SDK signin credentials scoped to ``auth_level``."""
        creds: dict[str, str] = {"username": self.username, "password": self.password}
        if self.auth_level in {"namespace", "database"}:
            creds["namespace"] = self.namespace
        if self.auth_level == "database":
            creds["database"] = self.database
        return creds

    @property
    def sql_url(self) -> str:
        return f"{self.http_url}/sql"

    @property
    def auth_headers(self) -> dict[str, str]:
        """Locate the Basic-auth account independently of the selected database."""
        if self.auth_level == "root":
            return {}
        headers = {"Surreal-Auth-NS": self.namespace}
        if self.auth_level == "database":
            headers["Surreal-Auth-DB"] = self.database
        return headers

    @property
    def sql_headers(self) -> dict[str, str]:
        return {
            "Accept": "application/json",
            "Surreal-NS": self.namespace,
            "Surreal-DB": self.database,
            **self.auth_headers,
        }

    @property
    def basic_auth(self) -> tuple[str, str]:
        return (self.username, self.password)

    def bucket_url(self, cell_id: str, key: str) -> str:
        """Build the native SurrealDB HTTP bucket URL for a Cell file."""
        ns = quote(self.namespace, safe="")
        db = quote(self.database, safe="")
        return f"{self.http_url}/ns/{ns}/db/{db}/bucket/{quote(cell_id, safe='')}/{quote(key, safe='/')}"


def _normalize_endpoints(raw_url: str, label: str) -> tuple[str, str]:
    parsed = urlsplit(raw_url.strip())
    if (
        parsed.scheme not in {"http", "https", "ws", "wss"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise AnalysisDBConfigError(f"Invalid SurrealDB endpoint in {label}")
    http_scheme = {"ws": "http", "wss": "https"}.get(parsed.scheme, parsed.scheme)
    ws_scheme = {"http": "ws", "https": "wss"}.get(parsed.scheme, parsed.scheme)
    http_url = urlunsplit((http_scheme, parsed.netloc, "", "", "")).rstrip("/")
    rpc_url = urlunsplit((ws_scheme, parsed.netloc, "/rpc", "", ""))
    return http_url, rpc_url


def _read_secret_file(path_str: str, env_name: str, *, max_bytes: int, require_absolute: bool = False) -> str:
    path = Path(path_str)
    if require_absolute and not path.is_absolute():
        raise AnalysisDBConfigError(f"{env_name} must be an absolute mounted credential path")
    try:
        with path.open("rb") as handle:
            data = handle.read(max_bytes + 1)
    except OSError as exc:
        raise AnalysisDBConfigError(f"Unable to read {env_name}: {exc}") from None
    if len(data) > max_bytes:
        raise AnalysisDBConfigError(f"{env_name} exceeds its credential budget ({max_bytes} bytes)")
    try:
        value = data.decode("utf-8").strip()
    except UnicodeError:
        raise AnalysisDBConfigError(f"{env_name} is not valid UTF-8") from None
    if not value:
        raise AnalysisDBConfigError(f"Credential file {env_name} is empty")
    return value


def _resolve_credential(
    env: Mapping[str, str],
    value_keys: tuple[str, ...],
    file_keys: tuple[str, ...],
    *,
    max_bytes: int,
    require_absolute: bool = False,
) -> str:
    for file_key in file_keys:
        if file_path := (env.get(file_key) or "").strip():
            return _read_secret_file(file_path, file_key, max_bytes=max_bytes, require_absolute=require_absolute)
    for value_key in value_keys:
        if val := (env.get(value_key) or "").strip():
            return val
    return ""


def _resolve_prefixed(
    env: Mapping[str, str],
    *,
    prefix: str,
    url_key: str,
    ns_keys: tuple[str, ...],
    db_keys: tuple[str, ...],
    user_keys: tuple[str, ...],
    pass_keys: tuple[str, ...],
    auth_key: str,
    default_auth: str,
    default_namespace: str,
    default_database: str,
    require_absolute_files: bool = False,
) -> AnalysisDBConfig:
    raw_url = (env.get(url_key) or "").strip()
    http_url, rpc_url = _normalize_endpoints(raw_url, url_key)
    namespace = next(((env.get(k) or "").strip() for k in ns_keys if (env.get(k) or "").strip()), default_namespace)
    database = next(((env.get(k) or "").strip() for k in db_keys if (env.get(k) or "").strip()), default_database)
    username = _resolve_credential(
        env,
        user_keys,
        tuple(f"{k}_FILE" for k in user_keys),
        max_bytes=512,
        require_absolute=require_absolute_files,
    )
    password = _resolve_credential(
        env,
        pass_keys,
        tuple(f"{k}_FILE" for k in pass_keys),
        max_bytes=4096,
        require_absolute=require_absolute_files,
    )
    auth_level = (env.get(auth_key) or default_auth).strip() or default_auth
    if not username or not password:
        raise AnalysisDBConfigError(f"Missing SurrealDB credentials for {prefix} ({user_keys[0]} / {pass_keys[0]})")
    if auth_level not in VALID_AUTH_LEVELS:
        raise AnalysisDBConfigError(f"Unsupported SurrealDB auth level in {auth_key}: {auth_level!r}")
    return AnalysisDBConfig(
        http_url=http_url,
        rpc_url=rpc_url,
        username=username,
        password=password,
        namespace=namespace,
        database=database,
        auth_level=auth_level,
        convention=prefix,
    )


def load_analysis_db_config(
    env: Mapping[str, str] | None = None,
    *,
    convention: Convention | None = None,
    default_namespace: str = DEFAULT_NAMESPACE,
    default_database: str = DEFAULT_DATABASE,
) -> AnalysisDBConfig:
    """Resolve one caller's connection. The default selects the API's legacy or current Analysis login."""
    source = os.environ if env is None else env

    if convention in (None, "SURREAL_ANALYSIS") and (source.get("SURREAL_ANALYSIS_URL") or "").strip():
        return _resolve_prefixed(
            source,
            prefix="SURREAL_ANALYSIS",
            url_key="SURREAL_ANALYSIS_URL",
            ns_keys=("SURREAL_ANALYSIS_NS", "SURREAL_ANALYSIS_NAMESPACE"),
            db_keys=("SURREAL_ANALYSIS_DB", "SURREAL_ANALYSIS_DATABASE"),
            user_keys=("SURREAL_ANALYSIS_USER",),
            pass_keys=("SURREAL_ANALYSIS_PASSWORD", "SURREAL_ANALYSIS_PASS"),
            auth_key="SURREAL_ANALYSIS_AUTH_LEVEL",
            default_auth="root",
            default_namespace=default_namespace,
            default_database=default_database,
        )

    if convention in (None, "ANALYSIS_SURREAL") and (source.get("ANALYSIS_SURREAL_URL") or "").strip():
        return _resolve_prefixed(
            source,
            prefix="ANALYSIS_SURREAL",
            url_key="ANALYSIS_SURREAL_URL",
            ns_keys=("ANALYSIS_SURREAL_NS", "ANALYSIS_SURREAL_NAMESPACE"),
            db_keys=("ANALYSIS_SURREAL_DB", "ANALYSIS_SURREAL_DATABASE"),
            user_keys=("ANALYSIS_SURREAL_USER",),
            pass_keys=("ANALYSIS_SURREAL_PASSWORD", "ANALYSIS_SURREAL_PASS"),
            auth_key="ANALYSIS_SURREAL_AUTH_LEVEL",
            default_auth="database",
            default_namespace=default_namespace,
            default_database=default_database,
        )

    if convention == "PACKAGE_ANALYSIS_SURREAL":
        if not all(source.get(name, "").strip() for name in (
            "PACKAGE_ANALYSIS_SURREAL_USER_FILE", "PACKAGE_ANALYSIS_SURREAL_PASSWORD_FILE",
        )):
            raise AnalysisDBConfigError("S5 requires its dedicated mounted Analysis writer credentials")
        return _resolve_prefixed(
            source,
            prefix="PACKAGE_ANALYSIS_SURREAL",
            url_key="PACKAGE_ANALYSIS_SURREAL_URL",
            ns_keys=(),
            db_keys=(),
            user_keys=("PACKAGE_ANALYSIS_SURREAL_USER",),
            pass_keys=("PACKAGE_ANALYSIS_SURREAL_PASSWORD", "PACKAGE_ANALYSIS_SURREAL_PASS"),
            auth_key="PACKAGE_ANALYSIS_SURREAL_AUTH_LEVEL",
            default_auth="database",
            default_namespace=default_namespace,
            default_database=default_database,
        )

    if convention == "PLATFORM_STORE":
        store = (source.get("PLATFORM_STORE") or "").strip()
        if not _STORE_RE.fullmatch(store):
            raise AnalysisDBConfigError("Set PLATFORM_STORE to <namespace>/<database>")
        ns, db = store.split("/", 1)
        if (source.get("PROPRIA_PLATFORM_SURREAL_URL") or "").strip():
            return _resolve_prefixed(
                source,
                prefix="PLATFORM_STORE",
                url_key="PROPRIA_PLATFORM_SURREAL_URL",
                ns_keys=(),
                db_keys=(),
                user_keys=("PROPRIA_PLATFORM_SURREAL_USER",),
                pass_keys=("PROPRIA_PLATFORM_SURREAL_PASSWORD",),
                auth_key="PROPRIA_PLATFORM_SURREAL_AUTH_LEVEL",
                default_auth="database",
                default_namespace=ns,
                default_database=db,
                require_absolute_files=True,
            )
        if (source.get("SEARCH_SURREAL_URL") or "").strip():
            return _resolve_prefixed(
                source,
                prefix="PLATFORM_STORE",
                url_key="SEARCH_SURREAL_URL",
                ns_keys=(),
                db_keys=(),
                user_keys=("SEARCH_SURREAL_USER",),
                pass_keys=("SEARCH_SURREAL_PASSWORD", "SEARCH_SURREAL_PASS"),
                auth_key="SEARCH_SURREAL_AUTH_LEVEL",
                default_auth="root",
                default_namespace=ns,
                default_database=db,
                require_absolute_files=True,
            )
        if (source.get("PROPRIA_WORKSPACE_ENDPOINT") or "").strip():
            return _resolve_prefixed(
                source,
                prefix="PLATFORM_STORE",
                url_key="PROPRIA_WORKSPACE_ENDPOINT",
                ns_keys=(),
                db_keys=(),
                user_keys=("PROPRIA_WORKSPACE_USERNAME",),
                pass_keys=("PROPRIA_WORKSPACE_PASSWORD",),
                auth_key="PROPRIA_WORKSPACE_AUTH_LEVEL",
                default_auth="database",
                default_namespace=ns,
                default_database=db,
                require_absolute_files=True,
            )
        raise AnalysisDBConfigError(
            "PLATFORM_STORE is set without a hosted SurrealDB endpoint "
            "(PROPRIA_PLATFORM_SURREAL_URL, SEARCH_SURREAL_URL, or PROPRIA_WORKSPACE_ENDPOINT)"
        )

    if convention == "SURREALDB":
        return _resolve_prefixed(
            source,
            prefix="SURREALDB",
            url_key="SURREALDB_HOST",
            ns_keys=("SURREALDB_NAMESPACE",),
            db_keys=("SURREALDB_NAME",),
            user_keys=("SURREALDB_USER",),
            pass_keys=("SURREALDB_PASSWORD", "SURREALDB_PASS"),
            auth_key="SURREALDB_AUTH_LEVEL",
            default_auth="root",
            default_namespace=default_namespace,
            default_database=default_database,
        )

    if convention:
        raise AnalysisDBConfigError(f"Missing {convention}_URL")
    raise AnalysisDBConfigError("Set SURREAL_ANALYSIS_URL or ANALYSIS_SURREAL_URL for the Analysis API")


@contextmanager
def open_analysis_sdk(
    config: AnalysisDBConfig | None = None,
    *,
    env: Mapping[str, str] | None = None,
) -> Iterator[Any]:
    """Open a signed-in official SurrealDB Python SDK session bound to ``analysis/main``."""
    from surrealdb import Surreal

    cfg = load_analysis_db_config(env) if config is None else config
    with Surreal(cfg.rpc_url) as db:
        db.signin(cfg.signin_params())
        db.use(cfg.namespace, cfg.database)
        yield db


def query_into(
    db: Any,
    query: str,
    model: type[T],
    variables: Mapping[str, Any] | None = None,
) -> list[T]:
    """Execute one SurrealQL statement via the official SDK and deserialize rows into Pydantic models."""
    return db.query(query, dict(variables or {})).into(model, rows=True)


async def query_sdk_async(query: str, *, config: AnalysisDBConfig, timeout: float = 60.0) -> list[Any]:
    """Execute SurrealQL over WebSocket RPC using the caller's Analysis account."""
    from surrealdb import AsyncSurreal, SurrealError

    try:
        async with asyncio.timeout(timeout), AsyncSurreal(config.rpc_url) as db:
            await db.signin(config.signin_params())
            await db.use(config.namespace, config.database)
            return await db.query(query).execute()
    except TimeoutError as exc:
        raise AnalysisDBQueryError("SurrealDB analysis query timed out") from exc
    except SurrealError as exc:
        raise AnalysisDBQueryError(f"SurrealDB: {str(exc)[:300]}") from exc


def _unwrap_sql_response(response: httpx.Response) -> list[Any]:
    if not response.is_success:
        raise AnalysisDBQueryError(f"SurrealDB returned HTTP {response.status_code}", status_code=response.status_code)
    try:
        statements = response.json()
    except ValueError:
        raise AnalysisDBQueryError(
            f"SurrealDB {response.status_code}: {response.text[:200]}",
            status_code=response.status_code,
        ) from None
    if not isinstance(statements, list):
        raise AnalysisDBQueryError(
            f"SurrealDB unexpected response shape ({response.status_code})",
            status_code=response.status_code,
        )
    out: list[Any] = []
    for statement in statements:
        if not isinstance(statement, dict) or statement.get("status") != "OK":
            detail = statement.get("result") if isinstance(statement, dict) else statement
            raise AnalysisDBQueryError(f"SurrealDB: {str(detail)[:300]}", status_code=response.status_code)
        out.append(statement.get("result"))
    return out


async def query_sql_async(
    query: str,
    *,
    config: AnalysisDBConfig | None = None,
    env: Mapping[str, str] | None = None,
    timeout: float = 60.0,
) -> list[Any]:
    """Run SurrealQL over HTTP ``/sql`` asynchronously using the unified ``analysis/main`` config."""
    cfg = load_analysis_db_config(env) if config is None else config
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                cfg.sql_url,
                content=query,
                auth=cfg.basic_auth,
                headers=cfg.sql_headers,
            )
    except httpx.HTTPError as exc:
        raise AnalysisDBQueryError(f"SurrealDB analysis database unreachable: {exc}") from None
    return _unwrap_sql_response(response)


def query_sql_sync(
    query: str,
    *,
    config: AnalysisDBConfig | None = None,
    env: Mapping[str, str] | None = None,
    timeout: float = 60.0,
) -> list[Any]:
    """Run SurrealQL over HTTP ``/sql`` synchronously using the unified ``analysis/main`` config."""
    cfg = load_analysis_db_config(env) if config is None else config
    try:
        response = httpx.post(
            cfg.sql_url,
            content=query,
            headers=cfg.sql_headers,
            auth=cfg.basic_auth,
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise AnalysisDBQueryError(f"SurrealDB analysis database request failed: {exc}") from exc
    return _unwrap_sql_response(response)
