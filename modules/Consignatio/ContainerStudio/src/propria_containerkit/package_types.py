"""Package types Matt assigns to a package: the format IDs of the one format and schema registry (E1 §2g).

> _Byline: Claude Code · Opus 5.5 · 2026-11-21 (task searchpkg; owner 2026-11-21 01:19: "package format decides
> parser")_

The registry is ``modules/Probata/probata/registry/formats.yaml``. Container Studio is built from another module
folder, so the host names the file (``create_app(format_registry=...)``; the Platform API passes its own copy, or
``CS_FORMAT_REGISTRY_FILE``). The file is read each time the list is asked for, so a renamed or added format shows
without a restart, and no format ID is written into this module, the web or the tests.

One field: the type Matt chooses and the format a detector sniffed both land in a package's ``package_format``; his
choice wins. ``sniffed_format`` reads what a detector recorded so the selector can start on it.

Read-only. Nothing here reads a source file.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import yaml

ENV = "CS_FORMAT_REGISTRY_FILE"


class PackageTypes:
    """The format registry as the list of package types; every read opens the file again (it is small)."""

    def __init__(self, path: str | Path | None = None):
        """Input: the registry file, or None to use ``CS_FORMAT_REGISTRY_FILE`` (unset: no types configured)."""
        chosen = path if path is not None else os.environ.get(ENV) or None
        self.path = Path(chosen) if chosen else None

    def list(self) -> dict:
        """``{"configured", "version", "types": [{"id", "route", "source_type", "aliases"}], "error"?}``.

        ``version`` is the first 16 hex digits of the file's SHA-256 (a registry version, not a source hash). A missing or
        unreadable file answers ``configured`` False with the reason, never an invented list.
        """
        if self.path is None:
            return {"configured": False, "version": None, "types": [], "error": f"{ENV} is not set"}
        try:
            raw = self.path.read_bytes()
            data = yaml.safe_load(raw) or {}
        except (OSError, yaml.YAMLError) as exc:
            return {"configured": False, "version": None, "types": [], "error": f"{type(exc).__name__}: {exc}"}
        types = []
        for entry in data.get("formats") or []:
            if not isinstance(entry, dict) or not entry.get("id"):
                continue
            aliases = [a.get("alias") for a in entry.get("aliases") or [] if isinstance(a, dict) and a.get("alias")]
            types.append({"id": str(entry["id"]), "route": entry.get("route"), "source_type": entry.get("source_type"),
                          "aliases": aliases})
        return {"configured": True, "version": hashlib.sha256(raw).hexdigest()[:16], "types": types}

    def resolve(self, value) -> str | None:
        """The registry ID for an ID or one of its aliases; None for anything else (or no registry). Pure after read."""
        if not isinstance(value, str) or not value.strip():
            return None
        wanted = value.strip()
        for item in self.list()["types"]:
            if wanted == item["id"] or wanted in item["aliases"]:
                return item["id"]
        return None


def sniffed_format(definition: dict | None) -> str | None:
    """The format a detector recorded on a candidate package definition, as recorded (not checked here). Pure.

    Looks at ``package_format`` (already set), then ``identity.package_format``, ``identity.fingerprint.format`` and
    ``identity.format``, the places the detectors write it today.
    """
    definition = definition or {}
    identity = definition.get("identity") or {}
    fingerprint = identity.get("fingerprint") if isinstance(identity.get("fingerprint"), dict) else {}
    for value in (definition.get("package_format"), identity.get("package_format"), fingerprint.get("format"),
                  identity.get("format")):
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None
