"""A package from any file or folder Matt selects: the item, a folder's contents, and every file that depends on it.

> _Byline: Claude Code · Opus 5.5 · 2026-11-21 (task searchpkg). Matt, 2026-11-21 01:23: "I can select any file or
> any directory. Assign it a package type. And add it to a container. Through search. That's the whole fucking point
> of this fucking search."_

HARD RULES (``docs/OWNER-RULES.md`` top): a file is never split (a ZIP is one file: it is never opened here, so a
ZIP selection is the ZIP); a dependent file structure is never ripped apart. A selected file brings the files and
folders that depend on it, and a file inside a dependent folder brings the file that folder belongs to, by the same
three name rules as ``membership.dependency_groups`` (a stem-named folder beside a file; an ``attachments/`` folder
beside files; a media folder beside message files). A folder selection is its contents as listed.

Inputs are an authorized root and a path inside it (``api.resolve_scoped``; a search hit's B2 key is turned into one
by ``locations.SourceLocations.local_for_key``). ``expand`` reads directory names and sizes only, never file bytes,
and writes nothing. ``enumerate_expansion`` records the expanded files as one saved enumeration (``cs_occurrence``
rows, the same rows the folder enumeration writes), so a block approval adopts them with the ``create_package`` edit
compose blocks use. Nothing is moved, copied, hashed or extracted.
"""
from __future__ import annotations

import os
from pathlib import Path, PurePosixPath
from typing import Callable, Mapping

from .membership import (
    DEPENDENT_FOLDERS,
    MESSAGE_FILE,
    THREAD_MEDIA_FOLDERS,
    MembershipError,
    _STEM_SEPARATORS,
    _archive_stem,
)

# Folder-relative paths -> (those Unity marks excluded, counts): ``quality.CopyQualityGate.paths`` bound to one folder.
Hide = Callable[[list[str]], tuple[set[str], dict]]

MAX_ITEMS = 100          # items in one package block
LIST_LIMIT = 2000        # files returned for display by ``expand``; the count is always complete


def _children(folder: Path, include_hidden: bool) -> dict[str, bool]:
    """Direct entries of one folder: name -> is a folder (symlinks are neither followed nor listed). Names only."""
    out: dict[str, bool] = {}
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if not include_hidden and entry.name.startswith("."):
                    continue
                if entry.is_symlink():
                    continue
                out[entry.name] = entry.is_dir(follow_symlinks=False)
    except OSError as exc:
        raise MembershipError("listing_failed", f"Could not list {folder.name or folder}: {exc}", 502) from exc
    return out


def _bound(entries: Mapping[str, bool], seeds: set[str]) -> set[str]:
    """The names in one folder that ``seeds`` must stay with, by the three dependency rules (seeds included). Pure.

    Mirrors ``membership.dependency_groups`` at the level of one folder's direct entries: (b) ``attachments/`` binds
    every file beside it; (c) a media folder binds the message files beside it; (a) a folder whose name is a file's
    stem (alone or followed by ``.``, ``_``, space or ``-``) binds that file, except an archive's extracted copy. An
    export app's resource file (``resources.is_unbound``) is never bound.
    """
    from .resources import is_unbound

    files = [name for name, is_dir in entries.items() if not is_dir and not is_unbound(name)]
    edges: dict[str, set[str]] = {}

    def link(a: str, b: str) -> None:
        """Record one undirected binding."""
        edges.setdefault(a, set()).add(b)
        edges.setdefault(b, set()).add(a)

    for folder, is_dir in entries.items():
        if not is_dir:
            continue
        low = folder.lower()
        if low in DEPENDENT_FOLDERS:
            for name in files:
                link(folder, name)
            continue
        if low in THREAD_MEDIA_FOLDERS:
            for name in files:
                if MESSAGE_FILE.match(name):
                    link(folder, name)
            continue
        for name in files:
            if _archive_stem(name) == folder:
                continue
            stem = name.split(".", 1)[0] if not name.startswith(".") else name
            if stem and (folder == stem or any(folder.startswith(stem + sep) for sep in _STEM_SEPARATORS)):
                link(folder, name)
    seen, todo = set(), list(seeds)
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        todo.extend(edges.get(name, ()))
    return seen


def _parent(rel: str) -> tuple[str, str]:
    """(parent, name) of a root-relative POSIX path; the root's parent is ''. Pure."""
    path = PurePosixPath(rel)
    parent = path.parent.as_posix()
    return ("" if parent == "." else parent), path.name


def _closure(base: Path, rel: str, include_hidden: bool) -> list[str]:
    """Root-relative paths (files or folders) that one selected path must be packaged with, the path included.

    Starts in the selected path's folder; while that folder is itself bound to something beside it (a file inside
    ``attachments/`` belongs with the XML beside ``attachments/``), moves up one folder and takes that folder whole.
    Never leaves the root. Reads directory names only.
    """
    context, name = _parent(rel)
    seeds = {name}
    while True:
        names = _bound(_children(base / context if context else base, include_hidden), seeds)
        if not context:
            break
        up, me = _parent(context)
        above = _bound(_children(base / up if up else base, include_hidden), {me})
        if above == {me}:
            break
        context, seeds = up, above
    return sorted("/".join(p for p in (context, n) if p) for n in names)


def _common_folder(paths: list[str]) -> str:
    """The deepest folder that holds every path (root-relative; '' is the root). Pure."""
    parts = [PurePosixPath(p).parent.parts for p in paths]
    common: list[str] = []
    for level in zip(*parts):
        if len(set(level)) != 1 or level[0] == ".":
            break
        common.append(level[0])
    return "/".join(common)


def expand(roots: Mapping[str, Path], items: list[dict], *, include_hidden: bool = False,
           list_limit: int | None = LIST_LIMIT,
           hide: Callable[[str, list[str]], tuple[set[str], dict]] | None = None) -> dict:
    """What one package block made from ``items`` holds: the selected files and folders, and their dependents.

    Inputs: the authorized roots and ``items`` ``[{"root_id", "path"}]`` (a path inside a root, not the root itself).
    Items named under different roots (a search hit under the whole-bucket root, a Browse row under ``casevault``) are
    re-expressed under the deepest root that holds them all; items no one root holds are refused. A hidden item (a
    name starting with ``.``) turns on hidden files for its package. Output: ``{root_id, folder, include, items, files, file_count, bytes, truncated}``:
    ``folder`` is the deepest folder holding everything (root-relative), ``include`` the paths under it that the
    package takes whole, ``files`` the first ``list_limit`` files ``{path, size, dependent}`` (``path`` relative to
    ``folder``; ``dependent`` True for a file that came in because the selection depends on it), ``file_count`` and
    ``bytes`` over every file, and ``include_hidden``. With ``hide`` (``CopyQualityGate.paths``: root ID and
    root-relative paths in, excluded paths and counts out) files Unity marks excluded are left out and counted in
    ``excluded_bad_copies`` (Matt 2026-11-24 16:05: bad copies are never offered). Raises MembershipError 422 for an empty, mixed-root or out-of-root selection and 404 for
    a path that does not exist. Reads names and sizes only; writes nothing.
    """
    from .api import resolve_scoped

    if not isinstance(items, list) or not items:
        raise MembershipError("invalid_selection", "Select at least one file or folder", 422)
    if list_limit is not None and len(items) > MAX_ITEMS:
        raise MembershipError("invalid_selection", f"A package block takes at most {MAX_ITEMS} selected items", 422)
    located = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("root_id"), str) or \
                not isinstance(item.get("path"), str):
            raise MembershipError("invalid_selection", "Each selected item names root_id and path", 422)
        try:
            rid, sub, local = resolve_scoped(roots, item["root_id"], item["path"])
        except PermissionError as exc:
            raise MembershipError("invalid_selection", str(exc), 422) from exc
        if not sub:
            raise MembershipError("invalid_selection", "Select a file or folder inside the root, not the root itself",
                                  422)
        if not local.exists():
            raise MembershipError("not_found", f"Not found: {rid}/{sub}", 404)
        located.append(local)
    holders = [(rid, base) for rid, base in roots.items()
               if all(p != base and p.is_relative_to(base) for p in located)]
    if not holders:
        raise MembershipError("invalid_selection", "No one source root holds every selected item; make a second "
                              "package for the others", 422)
    root_id, base = max(holders, key=lambda kv: (len(kv[1].parts), -len(kv[0])))
    selected = [p.relative_to(base).as_posix() for p in located]
    if any(part.startswith(".") for s in selected for part in s.split("/")):
        include_hidden = True
    wanted = sorted({path for sub in selected for path in _closure(base, sub, include_hidden)})
    # A path inside another included folder adds nothing.
    wanted = [p for p in wanted if not any(p != q and p.startswith(q + "/") for q in wanted)]
    folder = _common_folder(wanted)
    files, count, total = [], 0, 0
    chosen = [s.strip("/") for s in selected]

    def note(rel: str, size: int) -> None:
        """Count one file and keep it for display while under the limit."""
        nonlocal count, total
        count += 1
        total += size
        if list_limit is None or len(files) < list_limit:
            inside = rel[len(folder) + 1:] if folder else rel
            own = any(rel == s or rel.startswith(s + "/") for s in chosen)
            files.append({"path": inside, "size": size, "dependent": not own})

    def listing_failed(exc: OSError) -> None:
        raise MembershipError("listing_failed", f"Could not read the complete selection: {exc}", 502) from exc

    listed: list[tuple[str, int]] = []
    for path in wanted:
        local = base.joinpath(*path.split("/"))
        try:
            if local.is_file():
                listed.append((path, local.stat().st_size))
                continue
            for directory, dirs, names in os.walk(local, followlinks=False, onerror=listing_failed):
                if not include_hidden:
                    dirs[:] = [d for d in dirs if not d.startswith(".")]
                dirs.sort()
                here = Path(directory).relative_to(base).as_posix()
                for name in sorted(names):
                    if not include_hidden and name.startswith("."):
                        continue
                    full = Path(directory) / name
                    if full.is_symlink():
                        continue
                    listed.append((f"{here}/{name}", full.stat().st_size))
        except OSError as exc:
            listing_failed(exc)
    gone, excluded = hide(root_id, [rel for rel, _ in listed]) if hide else (set(), None)
    for rel, size in listed:
        if rel not in gone:
            note(rel, size)
    return {"root_id": root_id, "folder": folder, "excluded_bad_copies": excluded,
            "include": [p[len(folder) + 1:] if folder else p for p in wanted],
            "items": [{"root_id": root_id, "path": s} for s in chosen],
            "files": files, "file_count": count, "bytes": total, "truncated": count > len(files),
            "include_hidden": include_hidden}


def enumerate_expansion(ws, roots: Mapping[str, Path], expanded: dict, *, actor: str, request_key: str,
                        hide: Hide | None = None) -> dict:
    """Record an expansion's files as one saved enumeration and return its page header (``enumeration_id``, ``count``).

    Uses ``MembershipEnumeration.enumerate`` on ``expanded["folder"]`` with ``include`` set, so only the package's
    paths are listed and every row's ``path`` is relative to that one folder. The same ``request_key`` gives the same
    enumeration back. ``hide`` (folder-relative paths) leaves out the same bad copies ``expand`` left out, so the
    saved listing matches the expansion's count. Effects: ``cs_meta`` and ``cs_occurrence`` rows only (listing
    metadata; no file is read).
    """
    from .membership_enumeration import MembershipEnumeration

    base = roots[expanded["root_id"]]
    folder = base.joinpath(*expanded["folder"].split("/")) if expanded["folder"] else base
    request = {"request_key": request_key, "root_id": expanded["root_id"], "subpath": expanded["folder"],
               "scope": "recursive", "include_hidden": bool(expanded.get("include_hidden")),
               "include": list(expanded["include"])}
    return MembershipEnumeration(ws).enumerate(request, folder, actor=actor, hide=hide)


def enumeration_files(ws, enumeration_id: str) -> list[dict]:
    """Every file row of a saved enumeration, ordered by path (``cs_occurrence``; read-only)."""
    rows = ws._query("SELECT unit_id, path, uri, kind, payload FROM cs_occurrence WHERE enumeration_id = $e "
                     "AND kind = 'file';", {"e": enumeration_id}) or []
    return sorted((ws._strip(r) for r in rows), key=lambda r: r.get("path") or "")
