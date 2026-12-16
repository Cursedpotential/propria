"""Shared operator configuration for scripts that use dotenv credentials."""
import os
from pathlib import Path
import re


def load_dotenv(path: Path) -> dict[str, str]:
    """Tolerant KEY=VALUE parse — never `source`d (CLAUDE.md ~/.secrets rule)."""
    env: dict[str, str] = {}
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.+?)\s*$", line)
        if m:
            value = m.group(2)
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
                value = value[1:-1]
            env[m.group(1)] = value
    return env


def coolify_api(override, dotenv):
    if override:
        return override.rstrip("/")
    for source in (os.environ, dotenv):
        for name in ("COOLIFY_URL", "COOLIFY_API", "COOLIFY_API_URL", "COOLIFY_BASE_URL"):
            value = source.get(name)
            if value:
                return value.rstrip("/").removesuffix("/api/v1") + "/api/v1"
    raise SystemExit("Set COOLIFY_URL or pass --base-url")


def endpoint(name: str) -> str:
    return os.environ[name].rstrip("/")


def mask(secret: str | None) -> str:
    return f"<{len(secret)} chars, masked>" if secret else "<unset>"
