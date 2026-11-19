"""Export-app resource files: recognized by name, never package members.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studio); the invented "drive-comments is its own candidate" rule
> removed and Matt's words on the resource home restored: Claude Code · Fable 5.2 · 2026-11-19._

Matt, 2026-11-16, on ``sms.js`` / ``*.css`` / ``*.xsl`` beside an SMS Backup & Restore XML: "That's a resource file /
It has a different home" (11:20) and "That's also the parse key and extract key for any other process that needs it"
(11:22). So these are **resources**: never members of a package; they have their own home, which is not yet named;
detectors flag them and nothing moves.

A ``<file>-drive-comments.html`` file is not classified here at all: Matt has not decided what those files are
(``docs/OWNER-RULES.md``, 2026-11-17 04:07 entry), so this module says nothing about them.

The names and patterns are data (``resource_files.json``). ``classify`` says whether one file name is a resource;
detectors record resources in a ``resource_files`` finding (``resource_finding``) that a processing step looks up by
container; the dependency rules (``membership.dependency_groups`` and the page's ``dependencyGroups``) never bind a
resource to a neighbouring folder, so adopting a backup never drags its viewer files into its package.

HARD RULES (``docs/OWNER-RULES.md`` top): detectors only detect; nothing here reads file content, splits a file or
moves one.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib import resources as _pkg
from pathlib import PurePosixPath


@lru_cache(maxsize=1)
def data() -> dict:
    """The resource-file table (``resource_files.json``), read once. Pure after load."""
    return json.loads(_pkg.files("propria_containerkit").joinpath("resource_files.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=4096)
def classify(name: str) -> dict | None:
    """What a file name is: ``{"role": "resource", app, label, kind, keys}`` for an export app's resource file, or
    None for every other file. Input: a file name or path (the last segment is used). Pure. Byline: own-candidate
    role removed, Claude Code · Fable 5.2 · 2026-11-19."""
    base = PurePosixPath(name).name
    low = base.lower()
    for app, entry in (data().get("apps") or {}).items():
        if low in {n.lower() for n in entry.get("names") or []} or any(
                re.match(p, base, re.I) for p in entry.get("patterns") or []):
            suffix = low.rsplit(".", 1)[-1] if "." in low else ""
            return {"role": "resource", "app": app, "label": entry.get("label"),
                    "kind": (entry.get("kinds") or {}).get(suffix, "resource"), "keys": list(entry.get("keys") or [])}
    return None


def is_unbound(name: str) -> bool:
    """True for an export app's resource file: no dependency rule binds it to a neighbouring folder. Pure.

    Byline: own-candidate companions removed, Claude Code · Fable 5.2 · 2026-11-19."""
    return classify(name) is not None


def resource_finding(container_id: str, paths: list[str], beside: list[str]) -> dict | None:
    """The ``resource_files`` finding for a container's resource files, or None when there are none. Pure.

    Inputs: the container ID, the resource paths and the file names they sit beside (the backups they serve).
    Output: ``{code: 'resource_files', container_id, informational, resources: [{path, app, kind, keys}], beside,
    home: None, detail}``: the parse/extract key a process looks up by container (``cs_finding`` rows with this code).
    ``home`` stays None: Matt said resources have "a different home" (2026-11-16 11:20) but the location is not yet
    named. Nothing is moved. Byline: home wording, Claude Code · Fable 5.2 · 2026-11-19.
    """
    rows = []
    for path in sorted(paths):
        hit = classify(path)
        if hit and hit["role"] == "resource":
            rows.append({"path": path, "app": hit["app"], "kind": hit["kind"], "keys": hit["keys"]})
    if not rows:
        return None
    return {"code": "resource_files", "container_id": container_id, "informational": True, "resources": rows,
            "beside": sorted(beside), "home": None,
            "detail": "Export-app resource files (viewer script, stylesheets, XSL transform): the parse and extract "
                      "key for processes that need it. Not package members; they have their own home, not yet "
                      "named; nothing was moved."}
