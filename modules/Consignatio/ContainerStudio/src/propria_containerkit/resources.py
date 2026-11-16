"""Export-app resource files and own-candidate companions: recognized by name, never package members.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studio; Matt 11:20-11:22)_

Matt, 2026-11-16 11:20-11:22: files such as an export app's viewer files (``sms.js``, ``*.css``, ``*.xsl`` beside an
SMS Backup & Restore XML) are **resources**: "the parse key and extract key for any other process that needs it".
They are never members of a package; where they live is not decided; detectors flag them and nothing moves.
A ``<file>-drive-comments.html`` beside a file is not a resource and not part of that file's package: it is its own
candidate (one package of one file).

The names and patterns are data (``resource_files.json``). ``classify`` says what one file name is; detectors record
resources in a ``resource_files`` finding (``resource_finding``) that a processing step looks up by container; the
dependency rules (``membership.dependency_groups`` and the page's ``dependencyGroups``) never bind a resource or an
own-candidate companion to a neighbouring folder, so adopting a backup never drags its viewer files or a comments
export into its package.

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
    """What a file name is: ``{"role": "resource", app, kind, keys}``, ``{"role": "own_candidate", type, about,
    kind, format}`` or None for an ordinary file. Input: a file name or path (the last segment is used). Pure."""
    base = PurePosixPath(name).name
    low = base.lower()
    for app, entry in (data().get("apps") or {}).items():
        if low in {n.lower() for n in entry.get("names") or []} or any(
                re.match(p, base, re.I) for p in entry.get("patterns") or []):
            suffix = low.rsplit(".", 1)[-1] if "." in low else ""
            return {"role": "resource", "app": app, "label": entry.get("label"),
                    "kind": (entry.get("kinds") or {}).get(suffix, "resource"), "keys": list(entry.get("keys") or [])}
    for kind_id, entry in (data().get("own_candidates") or {}).items():
        match = re.match(entry["pattern"], base, re.I)
        if match:
            return {"role": "own_candidate", "type": kind_id, "label": entry.get("label"),
                    "about": match.groupdict().get("about"), "kind": entry.get("kind") or "document",
                    "format": entry.get("format")}
    return None


def is_unbound(name: str) -> bool:
    """True for a resource or an own-candidate companion: no dependency rule binds it to a neighbouring folder. Pure."""
    return classify(name) is not None


def resource_finding(container_id: str, paths: list[str], beside: list[str]) -> dict | None:
    """The ``resource_files`` finding for a container's resource files, or None when there are none. Pure.

    Inputs: the container ID, the resource paths and the file names they sit beside (the backups they serve).
    Output: ``{code: 'resource_files', container_id, informational, resources: [{path, app, kind, keys}], beside,
    home: None, detail}``: the parse/extract key a process looks up by container (``cs_finding`` rows with this code).
    ``home`` stays None: where resources live is not decided (Matt 11:22). Nothing is moved.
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
                      "key for processes that need it. Not package members; where they live is not decided; "
                      "nothing was moved."}
