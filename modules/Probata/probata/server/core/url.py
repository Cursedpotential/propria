"""
Database URL
============

Credential resolution order:

1. ``PLATFORM_DB_URL`` — explicit connection string (tests / local only), else the file ``PLATFORM_DB_URL_FILE``
   names (the mounted platform secret the Go worker hands to its Python steps under this step-only name, so no other service changes its login; CR/LF stripped, scheme set for psycopg 3).
2. ``DB_USER`` / ``DB_PASS`` env.
"""

from __future__ import annotations

from functools import cache
from os import getenv
from urllib.parse import quote


def build_db_url() -> str:
    """Build the database URL from environment variables."""
    # Prefer explicit connection string if provided
    platform_url = getenv("PLATFORM_DB_URL")
    if platform_url:
        return platform_url
    secret_file = getenv("PLATFORM_DB_URL_FILE", "").strip()
    if secret_file:
        with open(secret_file, encoding="utf-8") as handle:
            url = handle.read().replace("\r", "").replace("\n", "").strip()
        for scheme in ("postgresql://", "postgres://"):
            if url.startswith(scheme):
                url = "postgresql+psycopg://" + url[len(scheme) :]
                break
        return url

    driver = getenv("DB_DRIVER", "postgresql+psycopg")
    host = getenv("DB_HOST", "localhost")
    port = getenv("DB_PORT", "5432")
    database = getenv("DB_DATABASE", "platform")

    user, password = getenv("DB_USER", "ai"), getenv("DB_PASS", "ai")
    return f"{driver}://{user}:{quote(password, safe='')}@{host}:{port}/{database}"


_DB_URL: str | None = None


def platform_db_url() -> str:
    global _DB_URL
    if _DB_URL is None:
        _DB_URL = build_db_url()
    return _DB_URL


def lazy_platform_engine():
    """Give the caller its own pool, initialized on the first database operation."""
    @cache
    def get_engine():
        from sqlalchemy import create_engine

        return create_engine(platform_db_url(), pool_pre_ping=True)

    return get_engine


def __getattr__(name: str) -> str:
    """Resolve ``db_url`` on first use so importing this module never fails.

    Inputs: attribute name (only ``db_url`` exists). Outputs: the cached URL. Effects: the first call reads the
    configured secret file and raises its error to the caller that needs the database.
    """
    if name == "db_url":
        return platform_db_url()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
