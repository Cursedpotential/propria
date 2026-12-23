"""Persist explicit membership revisions in the existing Studio workspace.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (the only writer of the container and package tables); container paths
> without scan folders (``container_path``), 2026-11-13; package/folder names Matt types and unticked files at a block
> approval (``package_folder``, ``member_key``), 2026-11-16; dependency rules narrowed (an archive's extracted copy is
> not a dependency; only ``attachments/``, stem-named folders and a thread's media bind), S5b 2026-11-16; no
> ``.derived/`` folder (owner 2026-11-17), Claude Code · Opus · 2026-11-17_

HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``): 1) never split a file; 2) never rip apart a dependent
file structure. ``check_package_boundaries`` enforces both at approval.

Inputs are saved proposal/occurrence references, never client-authored source pins.
Outputs are immutable snapshots and command receipts. Only Studio metadata changes.
This module is the only writer of the ``container`` and ``package`` tables (owner, 2026-11-11 22:52-22:55):
``create`` writes the container Matt creates, and a committed membership action writes each package Matt adopts
(copied in from the candidate package, ``owner`` = his container) and deletes one he releases.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from functools import wraps
from urllib.parse import unquote

from . import documents as docs
from .metadata_paths import is_metadata_path
from .workspace import digest_id, utcnow

CONTRACT = "container-studio.membership/v1"
TABLES = ("cs_membership_revision", "cs_membership_entry")


class MembershipError(ValueError):
    """Carry a typed selection/conflict error across API and desktop callers."""

    def __init__(self, code: str, message: str, status: int = 409, **details):
        super().__init__(message)
        self.status = status
        self.error = {"code": code, "message": message, **details}


def fingerprint(value) -> str:
    """Hash canonical metadata for replay; does not read or hash source bytes."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode()).hexdigest()


def serialized(method):
    """Use the workspace writer lock for compound operations; SQL still guards other processes."""
    @wraps(method)
    def call(self, *args, **kwargs):
        with self.ws._session_lock().writing():
            return method(self, *args, **kwargs)
    return call


def relative_path(value: str | None) -> str | None:
    """Validate an optional proposed container-relative path without changing source identity."""
    if value is None:
        return None
    decoded = unquote(value)
    if (not decoded or "\\" in decoded or ":" in decoded or
            any(part in ("", ".", "..") for part in decoded.split("/")) or
            any(ord(char) < 32 for char in decoded) or is_metadata_path(decoded)):
        raise MembershipError("invalid_relative_path", "Use a safe container-relative path", 422)
    return value


def package_folder(value) -> str | None:
    """Check the package/folder name Matt typed (or kept) at approval; None when no name was given.

    Owner, 2026-11-16 00:22 (C1, C4): every block names its package, and the package and its folder carry the same name
    (``SMS-KK-8102689630-021825``). Input: the name. Output: the name, stripped of surrounding spaces. Raises
    MembershipError 422 ``invalid_package_name`` for anything the name guard refuses (``naming.name_problem``: only
    ``A-Z a-z 0-9 _ -``, at most ``naming.MAX_LENGTH`` characters; Matt 2026-11-16 10:29-10:30: '.' becomes '_', and
    names must never break a file system). Never rewrites the name: what Matt typed is used exactly (surrounding spaces
    stripped), or refused. Pure. Byline: Claude Code · Opus 5.5 · 2026-11-16 (strict guard: task studioproc).
    """
    from .naming import name_problem

    if value is None:
        return None
    name = value.strip() if isinstance(value, str) else ""
    problem = name_problem(name)
    if problem:
        raise MembershipError("invalid_package_name", f"The package and folder name {value!r} cannot be used: "
                              f"{problem}", 422, name=value, reason=problem)
    return name


# Folders that, by their name alone, hold what every file beside them depends on (owner 2026-11-16 02:02: an SMS XML
# with its ``attachments/`` folder; an HTML export with its attachments folder). There is no ``.derived/`` folder
# (owner rule, 2026-11-17). Generic content names
# (photos, media, files, audio ...) are NOT here: a Takeout product folder named ``Photos`` binds nothing beside it
# (S5b, at the main session's direction). A stem-named folder beside a file is covered by rule (a).
DEPENDENT_FOLDERS = frozenset({"attachments"})
# Media folders inside a message thread folder (Matt's example "message JSON with its media"): they bind only to the
# message files beside them, never to other files.
THREAD_MEDIA_FOLDERS = frozenset({"photos", "videos", "audio", "gifs", "files", "images", "stickers", "media",
                                  "voice_messages"})
MESSAGE_FILE = re.compile(r"^messages?[_-]?\d*\.(?:json|html?)$", re.I)
ARCHIVE_SUFFIXES = (".tar.gz", ".tgz", ".zip", ".tar", ".7z", ".rar")
_STEM_SEPARATORS = (".", "_", " ", "-")


def _archive_stem(name: str) -> str | None:
    """The name of an archive without its archive suffix (``mydata~1.zip`` -> ``mydata~1``), or None for a non-archive."""
    low = name.lower()
    suffix = next((s for s in ARCHIVE_SUFFIXES if low.endswith(s)), None)
    return name[: -len(suffix)] if suffix else None


def dependency_groups(paths: list[str]) -> list[set[str]]:
    """Group files that depend on each other, so a package never rips them apart.

    HARD RULES (owner 2026-11-16 02:02 and 02:05, ``docs/OWNER-RULES.md`` top): (1) a file is never split, it stays
    whole in one package; (2) a dependent file structure is never ripped apart: a file and the folders that depend on
    it stay in the same package ("It only becomes part of the package because it is dependent. That is the whole ...
    boundary.").

    Input: container- or scan-relative file paths. Output: groups of paths that must stay in one package (only groups
    of two or more). Three links make a group [Claude, from Matt's examples; narrowed in S5b at the main session's
    direction]:

    (a) a folder beside a file whose name is the file's stem, alone or followed by ``.``, ``_``, space or ``-``
        (``sms-2025.xml`` with ``sms-2025.attachments/``, ``page.html`` with ``page_files/``, ``+19062044529.txt`` with
        ``+19062044529 - Contact/``) binds every file under it to that file. **Not** when the file is an archive and
        the folder is named exactly as the archive without its suffix (``mydata~1.zip`` beside ``mydata~1/``): that
        folder is the archive's extracted copy, a second representation of the same export (ADR-0101 §1 as amended:
        "archives, extracted trees and sibling representations"), not a dependency. Both stay in one candidate
        container; detectors link them ``SAME_EXPORT_FORM``.
    (b) an ``attachments/`` folder binds every file under it to every file directly beside it.
    (c) a media folder (``photos/``, ``videos/``, ``audio/`` ...) binds every file under it only to the message files
        directly beside it (``message_1.json``, ``message_1.html``): a thread folder's messages and their media. A
        folder with a generic content name beside other files (a Takeout ``Photos`` product) binds nothing.

    No rule binds an export app's resource file (``resources.is_unbound``: ``sms.js``, ``*.css``, ``*.xsl`` beside an
    SMS backup; Matt 2026-11-16 11:20 "That's a resource file / It has a different home").

    Over-grouping only makes Matt keep more together; it never splits anything. Pure: names only. Byline: Claude
    Code · Opus 5.5 · 2026-11-16 (S4; rules (a) archive exception, (b) narrowed and (c) added in S5b; resources
    exempt: task studio); the invented own-candidate exemption removed: Claude Code · Fable 5.2 · 2026-11-19.
    """
    files = sorted({p.strip("/") for p in paths if p and p.strip("/")})
    parent = {p: p for p in files}

    def find(p):
        """Union-find root."""
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    def union(a, b):
        """Join two files' groups."""
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    by_dir: dict[str, list[str]] = {}
    under: dict[tuple[str, str], list[str]] = {}  # (dir, child folder) -> every file below that folder
    for path in files:
        parts = path.split("/")
        by_dir.setdefault("/".join(parts[:-1]), []).append(path)
        for depth in range(len(parts) - 1):
            under.setdefault(("/".join(parts[:depth]), parts[depth]), []).append(path)
    from .resources import is_unbound

    for (directory, folder), below in under.items():
        # An export app's resource files (sms.js, *.css, *.xsl) are never bound to a folder beside them: "That's a
        # resource file / It has a different home" (Matt 2026-11-16 11:20; ``resources.py``). They are not package
        # members of the backup they sit beside.
        beside = [p for p in by_dir.get(directory, []) if not is_unbound(p)]
        if folder.lower() in DEPENDENT_FOLDERS:
            for path in beside:
                for other in below:
                    union(path, other)
            continue
        if folder.lower() in THREAD_MEDIA_FOLDERS:
            for path in beside:
                if MESSAGE_FILE.match(path.rsplit("/", 1)[-1]):
                    for other in below:
                        union(path, other)
            continue
        for path in beside:
            name = path.rsplit("/", 1)[-1]
            if _archive_stem(name) == folder:
                continue  # the archive's extracted copy: another representation, not a dependency
            stem = name.split(".", 1)[0] if not name.startswith(".") else name
            if stem and (folder == stem or any(folder.startswith(stem + sep) for sep in _STEM_SEPARATORS)):
                for other in below:
                    union(path, other)
    groups: dict[str, set[str]] = {}
    for path in files:
        groups.setdefault(find(path), set()).add(path)
    return [group for group in groups.values() if len(group) > 1]


def check_package_boundaries(packages: dict[str, set[str]], files: dict[str, dict]) -> None:
    """Refuse an approved package layout that splits a file or rips a dependent file structure apart.

    HARD RULES (owner 2026-11-16, ``docs/OWNER-RULES.md`` top): (1) never split a file: one file stays whole in one
    package; (2) never rip apart a dependent file structure: a file and the folders that depend on it stay in the same
    package (``dependency_groups``). Inputs: ``packages`` (package name -> the member keys it will hold) and ``files``
    (member key -> ``{"path", "uri"}``, every file the proposal names). Raises MembershipError 422 ``file_split``
    when one file (same URI) would sit in two packages, ``dependent_files_split`` when a dependency group is spread
    over two packages or only part of it is adopted; the error names the files and packages. Pure. Byline: Claude
    Code · Opus 5.5 · 2026-11-16.
    """
    home: dict[str, str] = {}
    by_uri: dict[str, str] = {}
    for name, keys in packages.items():
        for key in keys:
            info = files.get(key) or {}
            uri = info.get("uri") or key
            if uri in by_uri and by_uri[uri] != name:
                raise MembershipError("file_split", f"One file would be in two packages ({by_uri[uri]} and {name}): "
                                      f"{info.get('path') or uri}. A file stays whole in one package.", 422,
                                      file=info.get("path") or uri, packages=sorted({by_uri[uri], name}))
            by_uri[uri] = name
            if info.get("path"):
                home[info["path"].strip("/")] = name
    for group in dependency_groups([info.get("path") or "" for info in files.values()]):
        placed = {path: home.get(path) for path in group}
        names = {name for name in placed.values() if name}
        if not names:
            continue
        if len(names) > 1 or None in placed.values():
            left_out = sorted(path for path, name in placed.items() if not name)
            raise MembershipError(
                "dependent_files_split",
                "These files depend on each other and must stay in one package: " + ", ".join(sorted(group)[:8])
                + (" ..." if len(group) > 8 else "")
                + (f" (spread over {', '.join(sorted(names))})" if len(names) > 1 else "")
                + (f" (left out: {', '.join(left_out[:5])})" if left_out else ""),
                422, files=sorted(group), packages=sorted(names), left_out=left_out)


def keep_relocated(members: list[dict], current: list[dict]) -> list[dict]:
    """``members`` (a revision's package definition) with every member a placement move relocated taken from ``current``.

    A move (``PlacementStore.relocate``) rewrites a package member's ``uri`` to its new home and keeps the location it
    had at adoption as ``moved_from.original_uri``. A membership commit rebuilds the package rows from the committed
    definition, which still names that original location; this keeps the relocated member instead, matched on
    (original uri, record pointer, role). Pure. Byline: Claude Code · Opus 5.5 · 2026-11-23.
    """
    def key(member: dict, uri: str | None) -> tuple:
        return uri, member.get("record_pointer") or "", member.get("role") or ""

    moved = {key(m, m["moved_from"]["original_uri"]): m for m in current
             if isinstance(m.get("moved_from"), dict) and m["moved_from"].get("original_uri")}
    if not moved:
        return members
    return [copy.deepcopy(moved.get(key(m, m.get("uri")), m)) for m in members]


def member_key(package_id: str, member: dict) -> str:
    """The server-issued key of one member file of a package definition, as adoption resolves it.

    Input: package ID and one ``members`` entry (``uri``, ``record_pointer``, ``role``). Output: the ``cs_occurrence``
    unit ID adoption reads for that member (the same ``digest_id`` ``MembershipStore.edit`` uses). A block approval
    names unticked files by this key (``exclude_member_ids``). Pure. Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    return digest_id(package_id, member.get("uri") or "", member.get("record_pointer") or "", member.get("role") or "")


def container_path(source_path: str | None, package_paths: list[str] | None = None,
                   folder: str | None = None) -> str | None:
    """Where one source file lands inside its container: the package's own name, never the scan folders above it.

    ``folder`` (2026-11-16): the package/folder name Matt approved (``package_folder``). With it, every file of the
    package lands under that folder, and the packaged file or directory keeps its exact original name inside it
    (Matt 2026-11-23 17:03-17:06, ``docs/OWNER-RULES.md``: ``<package name>/.propria/`` beside the original file or
    directory): a one-file package as ``<folder>/<basename>``, a package of several files as
    ``<folder>/<the package's own directory, original name>/<path below it>``. Until 2026-11-23 the folder replaced the
    package's own directory; it is now prepended to the path the rule below gives. Without a folder, that rule is
    unchanged.

    Owner, 2026-11-13 08:22: "You're supposed to just extract the package. No subfolders." Design record
    (MEMBERSHIP-API-CONTRACT-2026-11-05): source ancestors are not destination structure.

    Inputs: the file's path relative to the scan root, and the paths of every member of its package (None for a
    supporting file that belongs to no package). Output: the container-relative path, or None when the path is
    empty or unsafe. Rules: a package whose members all sit in one physical file (one file, or a ZIP plus record
    pointers into it), and a supporting file, land as that file's basename. A package of several files keeps its own
    folder, the members' common directory, and drops every ancestor above it (``fb/messages/inbox/jane_123/x.jpg``
    with ``fb/messages/inbox/jane_123/message_1.json`` becomes ``jane_123/x.jpg``). Pure; the same function feeds
    adoption (``MembershipStore._decision``) and the proposal's placement preview (``placement_preview``).

    Byline: Claude Code · Opus 5.5 · 2026-11-13
    """
    if not source_path:
        return None
    parts = [p for p in source_path.split("/") if p]
    files = sorted({p for p in (package_paths or []) if p})
    if len(files) <= 1 or source_path not in files:
        result = parts[-1] if parts else None
    else:
        split = [[p for p in f.split("/") if p][:-1] for f in files]
        common = []
        for level in zip(*split):
            if len(set(level)) != 1:
                break
            common.append(level[0])
        keep_from = max(len(common) - 1, 0)  # the package's own folder is the last common directory
        result = "/".join(parts[keep_from:]) if common else "/".join(parts)
    if folder and result:
        # The package's folder holds the original file or directory under its own name (Matt 2026-11-23).
        result = f"{folder}/{result}"
    try:
        return relative_path(result)
    except MembershipError:
        return None


def _placement_path(source_path: str | None, paths: list[str], folder: str | None,
                    destinations: dict[str, str] | None) -> str | None:
    if destinations and source_path in destinations and folder:
        return relative_path(f"{folder}/{destinations[source_path]}")
    return container_path(source_path, paths, folder)


def placement_preview(definition: dict, folder: str | None = None,
                      destinations: dict[str, str] | None = None) -> list[dict]:
    """Where each physical file of a saved package definition would land in the container (read-only).

    Input: a package definition (``cs_package.payload``) and the package/folder name Matt approved, if any. Output:
    one row per physical file, ``{package_id, member_id, container_relative_path, source_path, source_uri}``, in
    member order; record pointers into the same file collapse to that file. ``member_id`` is ``member_key`` (what a
    block approval unticks). Uses ``container_path``, the function adoption uses. Pure.
    Byline: Claude Code · Opus 5.5 · 2026-11-13; ``folder`` and ``member_id`` 2026-11-16
    """
    members = definition.get("members") or []
    paths = [m.get("path") for m in members]
    rows, seen = [], set()
    for member in members:
        key = (member.get("uri"), member.get("path"))
        if key in seen:
            continue
        seen.add(key)
        rows.append({"package_id": definition.get("id"), "member_id": member_key(definition.get("id") or "", member),
                     "source_path": member.get("path"), "source_uri": member.get("uri"),
                     "container_relative_path": _placement_path(member.get("path"), paths, folder, destinations)})
    return rows


def source_reference(row: dict) -> dict:
    """Resolve saved observation fields, preserving upstream IDs and labelling local identity.

Input: server-owned cs_occurrence. Output: exact available source reference. No I/O;
missing version remains unpinned and never acquires a fabricated provider version.
"""
    payload = row.get("payload") or {}
    meta = payload.get("metadata") or {}
    observation = row["unit_id"]
    upstream = meta.get("source_occurrence_id") or meta.get("occurrence_id")
    version = payload.get("version_id") or meta.get("version_id") or meta.get("provider_version_id")
    if version == "null":
        version = None
    pointer = row.get("record_pointer") or payload.get("record_pointer")
    internal = ({"kind": "json_pointer" if pointer.startswith("/") else "record_range", "value": pointer}
                if pointer else None)
    return {
        "source_occurrence_id": upstream or "studio-observation:" + observation,
        "identity_basis": "upstream" if upstream else "studio_observation",
        "source_version_id": meta.get("source_version_id") or version,
        "provider_version": version,
        "source_locator": row.get("uri") or payload.get("uri"),
        "observation_id": observation,
        "version_state": "pinned" if version else "observed_unpinned",
        "internal_locator": internal,
        "size": payload.get("size") if payload.get("size") is not None else meta.get("size"),
    }


def approval(approved_by: str, proposal_id: str | None) -> dict:
    """The approval every container/package write carries; refuses anything but Matt's (owner, 2026-11-11 23:31).

    Callers pass ``approved_by='matt'`` only after checking Matt's identity (membership_api, proposals.py); the
    database refuses any other value again.
    """
    if approved_by != docs.APPROVER:
        raise MembershipError("approval_required", "Only Matt approves creating a container or adopting a package; "
                              "propose it through /api/proposals", 403)
    return {"approved_by": approved_by, "proposal_id": proposal_id}


class MembershipStore:
    """Version membership through the existing workspace connection and record families.

    ``resolver`` (2026-11-16, task studioproc): the host's Unity file-index resolver (``pins`` module docstring has the
    contract). With it, adoption pins every new member to its real B2 key and version, and ``location_repair`` can
    re-resolve already adopted members; without it (the desktop's embedded store, most tests) adoption keeps the
    observed source and records why it is unpinned.
    """

    def __init__(self, workspace, resolver=None):
        self.ws = workspace
        self.resolver = resolver
        self._pins: dict[str, dict] = {}

    def _rows(self, table: str, predicate: str, variables: dict):
        """Page a fixed internal predicate to exhaustion, without presentation caps."""
        after = ""
        while True:
            rows = self.ws._query(
                f"SELECT * FROM {table} WHERE {predicate} AND unit_id > $after "
                "ORDER BY unit_id LIMIT 500;", variables | {"after": after})
            if not rows:
                break
            yield from (self.ws._strip(row) for row in rows)
            after = rows[-1]["unit_id"]

    def _head(self, container_id: str) -> dict:
        """Read an explicit working container, refusing discovery-only and unknown targets."""
        row = self.ws.get_container(container_id)
        if not row:
            raise MembershipError("container_not_found", "Unknown container", 404)
        if row.get("record_kind") != "working":
            raise MembershipError("proposal_only", "Create a container before adopting packages into it")
        return row

    def _receipt(self, kind: str, target: str, request: dict, actor: str):
        """Look up an exact retry before checking the now-current membership head."""
        key = request.get("request_key")
        if not isinstance(key, str) or not key.strip() or len(key) > 256 or not actor.strip():
            raise MembershipError("invalid_command", "Request key and trusted actor are required", 422)
        rid = digest_id("membership-command", kind, target, key)
        digest = fingerprint({"kind": kind, "target": target, "request": request, "actor": actor})
        old = self.ws._read("cs_audit", rid)
        if not old:
            return rid, digest, None
        # A retry names the same command by its key and input; who retries it may differ (Matt approving again, or an
        # agent on his explicit direction, Matt 2026-11-25 14:19). The receipt keeps the actor who first ran it.
        first = fingerprint({"kind": kind, "target": target, "request": request, "actor": old.get("actor") or actor})
        if old.get("fingerprint") != first:
            raise MembershipError("idempotency_key_reused", "Request key already names different input")
        return rid, digest, old["result"] | {"idempotent": True}

    @serialized
    def create(self, request: dict, *, actor: str, approved_by: str,
               proposal_id: str | None = None) -> dict:
        """Create an empty logical container and initial revision, with a replayable receipt.

Input: label/request key and optional saved enumeration basis; ``approved_by`` is required and comes from Matt's own
action (the caller that checked his identity passes it), never from a default. Output: committed head.
Effects: metadata only; the basis never automatically adopts its files.
Byline: ``approved_by`` required, no default: Claude Code · Fable 5.2 · 2026-11-19.
"""
        approved = approval(approved_by, proposal_id)
        rid, digest, replay = self._receipt("create", "", request, actor)
        if replay:
            return replay
        label = request.get("label")
        if not isinstance(label, str) or not label.strip() or len(label) > 512:
            raise MembershipError("invalid_label", "Container label is required (up to 512 characters)", 422)
        # Name guard (Matt 2026-11-16 10:29-10:30): A-Z a-z 0-9 _ - only, and no other container differing only by case.
        from .naming import check_name, check_unique
        check_name(label.strip(), "container")
        check_unique(self.ws, label.strip(), "container", kind="container")
        basis = request.get("basis_enumeration_id")
        if basis:
            enumeration = self.ws._read("cs_meta", basis)
            if not enumeration or enumeration.get("kind") != "membership_enumeration":
                raise MembershipError("enumeration_not_found", "Unknown enumeration basis", 404)
        cid, home_folder = self.new_cell_location(rid, label.strip())
        from .listing import stored_home_folder

        rows = self.ws._query("SELECT unit_id, payload FROM cs_container WHERE record_kind = 'working';") or []
        if any(stored_home_folder(row, row["unit_id"]).casefold() == home_folder.casefold() for row in rows):
            raise MembershipError("duplicate_home_folder", "A Cell already uses this home folder", 409,
                                  folder=home_folder)
        head = {"unit_id": cid, "container_id": cid, "record_kind": "working",
                "membership_revision": 0, "label": label.strip(), "basis_enumeration_id": basis,
                # The home folder is computed here, once, and stored (Matt 2026-11-23 08:36); readers never recompute it.
                "payload": {"id": cid, "export_key": label.strip(), "members": [],
                            "home_folder": home_folder}}
        if request.get("description") is not None:
            head["description"] = request["description"]
        return self._commit([(head, [], {})], [], rid, digest, actor, creating=True, approved=approved)

    @staticmethod
    def new_cell_location(receipt_id: str, label: str) -> tuple[str, str]:
        """Use the same deterministic Cell identity and folder for preview and creation."""
        from .naming import home_folder_name

        cell_id = "ctr_" + digest_id("working", receipt_id)
        return cell_id, home_folder_name(cell_id, label)

    @serialized
    def discard_new(self, created: dict) -> list[str]:
        """Remove the records a just-committed ``create`` wrote, when a later create step failed.

        Input: the ``create`` result (container ID, revision-0→1 header ID, receipt ID). Output: the record keys
        removed. Only the empty revision-1 container is removed: it refuses a container that has moved past
        revision 1, so real membership is never discarded. Effects: deletes the cs_container head, its
        revision header and staged candidate, the command receipt, the listing summary and the home-write record.
        """
        from .listing import SUMMARY_KIND
        cid = created["container_id"]
        head = self.ws.get_container(cid)
        if not head or head.get("membership_revision") != 1 or created.get("membership_revision") != 1:
            raise MembershipError("discard_refused", "Only a container still at its first revision can be discarded")
        rev_id = created["membership_revision_id"]
        header = self.ws._read("cs_membership_revision", rev_id) or {}
        targets = [("cs_container", cid), ("cs_membership_revision", rev_id),
                   ("cs_audit", created["receipt_id"]), ("cs_meta", digest_id("home-write", cid))]
        if header.get("entry_revision_id"):
            targets.append(("cs_membership_revision", header["entry_revision_id"]))
        if header.get("digest"):
            targets.append(("cs_meta", digest_id(SUMMARY_KIND, rev_id, header["digest"])))
        for table, key in targets:
            self.ws._query("DELETE $record;", {"record": self.ws._rid(table, key)})
        if self.ws.documents_ready:
            # Doc-5: the container document goes too (a first-revision container has no package documents).
            self.ws._query("DELETE $record;", {"record": self.ws._doc_rid("container", cid)})
            targets.append(("container", cid))
        return [f"{table}:{key}" for table, key in targets]

    def adoption_placement(self, container_id: str, request: dict) -> list[dict]:
        """Where each file of an adoption request would land, with the collisions it would cause (read-only).

        Inputs: the target container and the adopt request (``packages`` pins, ``edits``). Output: one row per
        physical file of each pinned package, from its saved definition through ``container_path`` (the function
        adoption uses): ``{package_id, container_id, container_relative_path, source_path, source_uri, collisions}``.
        ``collisions`` names every other source that would sit at the same container path: another proposed file,
        or an included file already in the container (packages the request removes are left out). Adoption keeps
        colliding files; placement refuses them (``placement.build_plan``, destination_collision), so the review
        page warns (owner choice B, 2026-11-13; design record MEMBERSHIP-API-CONTRACT line 275). Writes nothing.
        A pin's ``label`` (the package/folder name) and ``exclude_member_ids`` (unticked files) are applied as adoption
        applies them: each row also carries ``member_id``, ``label`` and ``excluded``; an excluded file neither collides
        nor is collided with.
        Byline: Claude Code · Opus 5.5 · 2026-11-13; names and unticked files 2026-11-16
        """
        rows = []
        for pin in request.get("packages") or []:
            package = self.ws.get_package(pin.get("proposal_id") or "")
            if not package:
                rows.append({"package_id": pin.get("proposal_id"), "container_id": container_id,
                             "container_relative_path": None, "source_path": None, "source_uri": None,
                             "collisions": [], "error": "package_not_found"})
                continue
            definition = dict(package.get("payload") or {})
            definition["id"] = definition.get("id") or pin.get("proposal_id")
            try:
                label = package_folder(pin.get("label")) or definition.get("group_key") or ""
                if pin.get("package_format"):
                    definition["package_format"] = pin["package_format"]
                folder, _, destinations = self._home_folder(label, definition["id"], {}, {}, {}, definition)
            except MembershipError:
                folder, destinations = None, None
            excluded = set(pin.get("exclude_member_ids") or [])
            rows += [row | {"container_id": container_id, "collisions": [], "label": folder,
                            "excluded": row["member_id"] in excluded}
                     for row in placement_preview(definition, folder, destinations)]
        removed = {e.get("package_id") for e in request.get("edits") or [] if e.get("operation") == "remove_package"}
        proposed = {r["package_id"] for r in rows}
        existing = []
        try:
            _, entries, _ = self.snapshot(container_id)
        except MembershipError:
            entries = []
        for entry in entries:
            if (entry.get("decision") == "include" and entry.get("package_id") not in removed
                    and entry.get("package_id") not in proposed and entry.get("container_relative_path")):
                existing.append({"package_id": entry.get("package_id"),
                                 "container_relative_path": entry["container_relative_path"],
                                 "source_uri": (entry.get("source") or {}).get("source_locator"),
                                 "source_path": None, "already_in_container": True})
        everyone = [r for r in rows if not r.get("excluded")] + existing
        for row in rows:
            if not row["container_relative_path"] or row.get("excluded"):
                continue
            row["collisions"] = [{k: other.get(k) for k in ("package_id", "source_path", "source_uri",
                                                              "already_in_container")}
                                 for other in everyone
                                 if other is not row and other["container_relative_path"] == row["container_relative_path"]
                                 and other.get("source_uri") != row.get("source_uri")]
        return rows

    def snapshot(self, container_id: str, revision: int | None = None) -> tuple[dict, list, dict]:
        """Read one complete immutable revision, retaining exclusions and exact package definitions."""
        header = self._revision(container_id, revision)
        entries = list(self._rows("cs_membership_entry", "revision_id = $revision",
                                  {"revision": header["entry_revision_id"]}))
        if len(entries) != header["entry_count"]:
            raise MembershipError("incomplete_revision", "Stored membership pages are incomplete", 503)
        decisions = [json.loads(entry["decision_json"]) for entry in entries]
        packages = json.loads(header["packages_json"])
        if fingerprint({"entries": decisions, "packages": packages}) != header["digest"]:
            raise MembershipError("revision_digest_mismatch", "Stored membership digest differs", 503)
        return header, decisions, copy.deepcopy(packages)

    def changed_packages(self, container_id: str, revision: int) -> list[str]:
        """The packages one committed revision adopted or changed: new in it, or with a new package revision.

        Input: a container and a committed revision. Output: sorted package IDs. A package's revision rises when it is
        adopted, renamed or its files change (``_edit``, ``rename``), so these are the packages whose move an approval
        starts (``membership_api.move_approved``). Reads the two revision headers only. Byline: Claude Code · Opus
        5.5 · 2026-11-23.
        """
        current = json.loads(self._revision(container_id, revision)["packages_json"])
        previous = json.loads(self._revision(container_id, revision - 1)["packages_json"]) if revision > 1 else {}
        return sorted(pid for pid, item in current.items()
                      if pid not in previous or previous[pid].get("package_revision") != item.get("package_revision"))

    def _revision(self, container_id: str, revision: int | None = None) -> dict:
        """Resolve a committed revision header without loading its membership pages."""
        head = self._head(container_id)
        revision = head["membership_revision"] if revision is None else revision
        header = self.ws._read("cs_membership_revision", digest_id(container_id, str(revision)))
        if not header or header.get("state") != "committed":
            raise MembershipError("revision_not_found", "Unknown committed membership revision", 404)
        return header

    def page(self, container_id: str, revision: int | None = None, after: str = "", limit: int = 250):
        """Return a revision-bound membership page, counts and terminal cursor; source bytes stay untouched."""
        if not 1 <= limit <= 1000:
            raise MembershipError("invalid_page_size", "Page size must be 1–1000", 422)
        header = self._revision(container_id, revision)
        prefix = header["unit_id"] + ":"
        if after and not after.startswith(prefix):
            raise MembershipError("cursor_revision_mismatch", "Cursor belongs to another membership revision")
        last = after[len(prefix):] if after else ""
        rows = self.ws._query("SELECT * FROM cs_membership_entry WHERE revision_id = $revision "
                              "AND unit_id > $after ORDER BY unit_id LIMIT $limit;",
                              {"revision": header["entry_revision_id"], "after": last, "limit": limit + 1})
        page = [json.loads(row["decision_json"]) for row in rows[:limit]]
        packages = json.loads(header["packages_json"])
        return {"container_id": container_id, "membership_revision": header["revision"],
                "membership_revision_id": header["unit_id"], "entries": page,
                "packages": [{"package_id": item["package_id"], "package_revision": item["package_revision"],
                              "label": item["definition"].get("group_key")} for item in packages.values()],
                "counts": header["counts"],
                "findings": header["findings"],
                "next_cursor": prefix + page[-1]["association_id"] if len(rows) > limit else None}

    def _check_expected(self, head: dict, expected):
        """Reject stale or non-integer revisions without rebasing the caller's intent."""
        if type(expected) is not int or expected != head["membership_revision"]:
            raise MembershipError("stale_membership_revision", "Reload and review membership changes",
                                  container_id=head["container_id"], expected_revision=expected,
                                  current_revision=head["membership_revision"])

    def _physical_pins(self, container_id: str) -> dict[str, list[dict]]:
        """The physical ``container_source`` observations of a scanned container, by exact URI (never by filename)."""
        by_uri: dict[str, list[dict]] = {}
        for physical_row in self._rows("cs_occurrence", "container_id = $container AND role = 'container_source'",
                                       {"container": container_id}):
            by_uri.setdefault(physical_row["uri"], []).append(physical_row)
        return by_uri

    @staticmethod
    def _pinned(member: dict, by_uri: dict[str, list[dict]]) -> dict:
        """A member observation joined to its one physical pin (version, size, metadata); unchanged without one.

        Extracted 2026-11-16 from the adoption loop so a package Matt composes at approval resolves its files the same
        way an adopted candidate does. Pure. Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        candidates = by_uri.get(member["uri"], [])
        if len(candidates) != 1:
            return member
        member = copy.deepcopy(member)
        pin = candidates[0].get("payload") or {}
        member["payload"] = {**pin, **member.get("payload", {})}
        member["payload"]["metadata"] = {**pin.get("metadata", {}), **member["payload"].get("metadata", {})}
        member["payload"]["version_id"] = pin.get("version_id")
        member["unit_id"] = candidates[0]["unit_id"]
        return member

    @staticmethod
    def _home_folder(name: str, package_id: str, decisions: dict, packages: dict, folders: dict,
                     definition: dict) -> tuple[str, dict | None, dict[str, str] | None]:
        """Choose the physical layout once, using the same naming rules in review and adoption."""
        from .naming import chat_service_path, dated_package_layout, package_folder_name

        taken = {item["container_relative_path"].split("/")[0] for item in decisions.values()
                 if not item.get("package_id") and item.get("decision") == "include"
                 and item.get("container_relative_path")}
        taken |= {(entry.get("definition") or {}).get("folder") or "" for pid, entry in packages.items()
                  if pid != package_id}
        taken |= {value for pid, value in folders.items() if pid != package_id}
        layout = dated_package_layout(definition, name)
        if layout:
            folder, destinations = layout
            return package_folder_name(folder, taken, dated=True), None, destinations
        chat = chat_service_path(definition)
        return package_folder_name(name, taken, chat["path"] if chat else None), chat, None

    def _decision(self, row: dict, package: str | None, decision: str = "include", *,
                  package_paths: list[str] | None = None, folder: str | None = None,
                  destinations: dict[str, str] | None = None) -> dict:
        """Construct an association from a server-owned observation, preserving identity beyond paths.

        ``package_paths`` are the paths of every member of the package (its saved definition); the container path is
        ``container_path(row path, package_paths, folder)``: the package's own name, never the scan folders above it
        (owner, 2026-11-13), under ``folder`` when Matt named the package (2026-11-16). A supporting file (no
        package) lands as its basename.
        """
        source = source_reference(row)
        if not source["source_locator"] or row.get("kind") in ("directory", "symlink"):
            raise MembershipError("not_selectable", "Select concrete file/member observations", 422)
        # Pin to the real B2 key and version resolved before the writer lock (``edit``); unpinned keeps its reason.
        if source["observation_id"] in self._pins:
            from .pins import apply_pin
            source = apply_pin(source, self._pins[source["observation_id"]])
        role = row.get("role") or "support"
        aid = digest_id(package or "support", fingerprint(source), role)
        path = _placement_path(row.get("path"), package_paths if package else None,
                               folder if package else None, destinations)
        return {"association_id": aid, "package_id": package, "source": source, "role": role,
                "required": bool(package), "decision": decision, "decision_origin": "owner",
                "container_relative_path": path}

    def edit(self, container_id: str, request: dict, *, actor: str, accept: bool = False,
             approved_by: str, proposal_id: str | None = None) -> dict:
        """Adopt saved package proposals or edit associations, pinning each new member to its real B2 version first.

        Same inputs, output and effects as ``_edit`` (below); ``approved_by`` is required (no default) and comes from
        Matt's own action (Claude Code · Fable 5.2 · 2026-11-19). Before the writer lock is taken, every observation the
        request would newly associate (package pins, ``create_package`` and ``member_decisions`` entries) is resolved
        once, in one batch, through the host resolver and this container's placement records (``pins.resolve_pins``);
        ``_decision`` then writes the real ``b2://`` key and version (``version_state`` ``pinned``) or keeps the source
        unpinned with ``unpinned_reason``. A host without a resolver adopts as before, with the reason recorded.
        Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studioproc: adoption never stores a mount path again).
        """
        self._pins = self._prepin(container_id, request)
        try:
            return self._edit(container_id, request, actor=actor, accept=accept, approved_by=approved_by,
                              proposal_id=proposal_id)
        finally:
            self._pins = {}

    def _prepin(self, container_id: str, request: dict) -> dict[str, dict]:
        """Resolve the B2 pins of every observation ``request`` would newly associate (read-only; no lock held).

        Output: ``pins.resolve_pins`` results by ``observation_id``. Reads the selected packages' member observations
        (joined to their physical pins, as adoption does), ``create_package`` and ``member_decisions`` observations,
        and the container's placement publications; calls the resolver once. Unknown IDs are skipped here: the locked
        step refuses them with its own error.
        """
        from .pins import placed_pins, resolve_pins

        sources: dict[str, dict] = {}

        def add(row: dict | None, physical: dict[str, list[dict]] | None = None) -> None:
            """Queue one observation's source (with its scan path) for resolution."""
            if not row:
                return
            if physical is not None:
                row = self._pinned(row, physical)
            source = source_reference(row)
            source["catalog_path"] = row.get("path") or (row.get("payload") or {}).get("path") or ""
            sources.setdefault(source["observation_id"], source)

        for selected in request.get("packages") or []:
            package = self.ws.get_package(selected.get("proposal_id") or "")
            if not package or package.get("accepted_revision_id"):
                continue
            pid = selected["proposal_id"]
            wanted = {digest_id(pid, m.get("uri") or "", m.get("record_pointer") or "", m.get("role") or "")
                      for m in (package.get("payload") or {}).get("members", [])}
            physical = self._physical_pins(package["container_id"]) if package.get("container_id") else {}
            for row in self._rows("cs_occurrence", "package_id = $package", {"package": pid}):
                if row["unit_id"] in wanted:
                    add(row, physical)
        for edit in request.get("edits") or []:
            if edit.get("operation") == "create_package":
                for oid in edit.get("member_entry_ids") or []:
                    row = self.ws._read("cs_occurrence", oid)
                    found_in = (row or {}).get("container_id")
                    physical = (self._physical_pins(found_in) if found_in and row.get("role") != "container_source"
                                else None)
                    add(row, physical)
        for decision in request.get("member_decisions") or []:
            if decision.get("entry_id"):
                add(self.ws._read("cs_occurrence", decision["entry_id"]))
        if not sources:
            return {}
        return resolve_pins(list(sources.values()), placed=placed_pins(*self.placement_records(container_id)),
                            resolver=self.resolver)

    def placement_records(self, container_id: str) -> tuple[list[dict], list[dict]]:
        """This container's ``cs_audit`` placement publications and source-removal rows (what ``placed_pins`` takes).

        Read-only. A removal row says the move hid that source key and version, so the file is pinned to its
        destination (Claude Code · Opus 5.5 · 2026-11-23).
        """
        publications = list(self._rows("cs_audit", "kind = 'placement_publication' AND container_id = $cid",
                                       {"cid": container_id}))
        removals = list(self._rows("cs_audit", "kind = 'placement_source_removal' AND container_id = $cid",
                                   {"cid": container_id}))
        return publications, removals

    @serialized
    def _edit(self, container_id: str, request: dict, *, actor: str, accept: bool = False,
              approved_by: str, proposal_id: str | None = None) -> dict:
        """Adopt saved package proposals or edit explicit associations in one membership revision.

Inputs: expected head, request key, package fingerprints and member edits. Each package pin may carry ``label`` (the
package/folder name Matt approved: it becomes the package's ``group_key`` and the folder its files land in; the
detector's key is kept as ``detected_group_key``) and ``exclude_member_ids`` (``member_key`` of files he unticked: they
are recorded as excluded associations and do not land). A package pin or a ``create_package`` edit may carry
``package_format`` (the package type Matt chose, a format registry ID; 2026-11-21): it is stored on the package
definition, and a pin without one keeps the format its detector sniffed. Output: committed receipt. No movement, processing, sealing or
evidence promotion occurs. ``approved_by`` is required (no default): it comes from Matt's own action. Names and
unticked files: Claude Code · Opus 5.5 · 2026-11-16; ``approved_by`` required: Claude Code · Fable 5.2 · 2026-11-19.
"""
        approved = approval(approved_by, proposal_id)
        rid, digest, replay = self._receipt("accept" if accept else "edit", container_id, request, actor)
        if replay:
            return replay
        head = self._head(container_id)
        self._check_expected(head, request.get("expected_membership_revision"))
        _, entries, packages = self.snapshot(container_id)
        original_entries = copy.deepcopy(entries)
        original_packages = copy.deepcopy(packages)
        decisions = {entry["association_id"]: entry for entry in entries}
        guards = []
        folders: dict[str, str] = {}
        for selected in request.get("packages", []):
            pid = selected["proposal_id"]
            row = self.ws.get_package(pid)
            if not row:
                raise MembershipError("package_not_found", "Unknown saved package proposal", 404)
            if any(m.get("record_pointer") for m in row["payload"].get("members", [])):
                raise MembershipError("whole_files_required", "Rescan this proposal: packages contain whole files, not internal records", 409)
            if selected.get("proposal_revision") != fingerprint(row["payload"]):
                raise MembershipError("stale_proposal", "Package proposal changed; review it again")
            owner = row.get("owner_container_id")
            if owner and owner != container_id:
                raise MembershipError("package_owned_elsewhere", "Use explicit package reassignment",
                                      package_id=pid, owner_container_id=owner)
            # Matt's package/folder name and unticked files (block approval, owner 2026-11-16 C1/C4).
            folder = package_folder(selected.get("label"))
            if folder and folder in folders.values():
                raise MembershipError("duplicate_package_name", f"Two packages cannot share the folder name {folder}",
                                      422, name=folder)
            excluded = set(selected.get("exclude_member_ids") or [])
            if (folder or excluded) and (pid in packages or row.get("accepted_revision_id")):
                raise MembershipError("package_already_adopted", "This package was adopted before; rename it with a "
                                      "rename proposal (POST /api/proposals/containers/{id}/rename); unticking its "
                                      "files is a membership edit", 409, package_id=pid)
            if folder:
                from .naming import check_unique
                check_unique(self.ws, folder, "package", kind="package", exclude={pid})
                folders[pid] = folder
            if pid in packages:
                continue
            if row.get("accepted_revision_id"):
                prior = self.ws._read("cs_membership_revision", row["accepted_revision_id"])
                if not prior or prior.get("state") != "committed":
                    raise MembershipError("incomplete_revision", "Adopted package revision is unavailable", 503)
                _, previous, _ = self.snapshot(prior["container_id"], prior["revision"])
                for item in previous:
                    if item["package_id"] == pid:
                        decisions.setdefault(item["association_id"], item)
                packages[pid] = {"package_id": pid, "package_revision": row["package_revision"] + 1,
                                 "definition": copy.deepcopy(row["payload"])}
                guards.append((row, container_id, packages[pid]["package_revision"]))
                continue
            # Retained rescan observations can outlive a detector proposal. Resolve
            # only the exact members named by the selected definition.
            member_ids = {digest_id(pid, item["uri"], item.get("record_pointer") or "", item["role"])
                          for item in row["payload"].get("members", [])}
            members = [item for item in self._rows("cs_occurrence", "package_id = $package", {"package": pid})
                       if item["unit_id"] in member_ids]
            if len(members) != len(member_ids):
                raise MembershipError("incomplete_proposal", "Saved proposal member observations are incomplete", 409)
            if not members:
                raise MembershipError("empty_package", "Package has no saved member observations", 422)
            unknown = sorted(excluded - member_ids)
            if unknown:
                raise MembershipError("not_in_package", "These files are not members of the package", 422,
                                      package_id=pid, member_ids=unknown)
            if excluded and excluded >= member_ids:
                raise MembershipError("nothing_to_adopt", "Every file of the package is unticked; leave the package "
                                      "out instead", 422, package_id=pid)
            by_uri = self._physical_pins(row["container_id"])
            # Every adopted package gets its own folder in the container home, named after the package: the name Matt
            # typed, else the package's label (Matt 2026-11-23 17:03-17:05: "Yes, package name"). A label the name
            # guard refuses is refused here (422), so Matt names the package before it moves.
            typed = folder
            chosen_format = {"package_format": selected["package_format"]} if selected.get("package_format") else {}
            folder, chat, destinations = self._home_folder(typed or row["payload"].get("group_key") or "", pid,
                                                            decisions, packages, folders,
                                                            row["payload"] | chosen_format)
            folders[pid] = folder
            # The package root comes from the saved definition, read here at approve time (owner, 2026-11-13).
            package_paths = [item.get("path") for item in row["payload"].get("members", [])]
            for member in members:
                unticked = member["unit_id"] in excluded
                member = self._pinned(member, by_uri)
                item = self._decision(member, pid, "exclude" if unticked else "include",
                                      package_paths=package_paths, folder=folder, destinations=destinations)
                # Existing explicit exclusion is not overwritten by adoption.
                decisions.setdefault(item["association_id"], item)
            definition = copy.deepcopy(row["payload"])
            if typed:
                # The typed name is the package's name (its label everywhere) and its folder; the detector's grouping
                # key is kept beside it. The candidate row's own payload is untouched (``_commit`` compares it).
                definition["detected_group_key"] = definition.get("group_key")
                definition["group_key"] = typed
            definition["folder"] = folder
            if destinations:
                definition["folder_basis"] = {"kind": "dated_backup", "destinations": destinations}
            if chat:
                definition["folder_basis"] = chat
            # One field for the package type (2026-11-21): Matt's choice, else what the detector sniffed.
            from .package_types import sniffed_format
            chosen = selected.get("package_format") or sniffed_format(definition)
            if chosen:
                definition["package_format"] = chosen
            packages[pid] = {"package_id": pid, "package_revision": row.get("package_revision", 0) + 1,
                             "definition": definition}
            guards.append((row, container_id, packages[pid]["package_revision"]))
        for edit in request.get("member_decisions", []):
            action = edit.get("decision")
            if action not in ("include", "exclude"):
                raise MembershipError("invalid_decision", "Decision must be include or exclude", 422)
            aid = edit.get("association_id")
            if bool(aid) == bool(edit.get("entry_id")):
                raise MembershipError("ambiguous_member", "Name exactly one association or observation", 422)
            if aid:
                if aid not in decisions:
                    raise MembershipError("member_not_found", "Unknown membership association", 404)
                decisions[aid] = decisions[aid] | {"decision": action, "decision_origin": "owner"}
            else:
                row = self.ws._read("cs_occurrence", edit.get("entry_id", ""))
                if not row:
                    raise MembershipError("observation_not_found", "Unknown saved source observation", 404)
                item = self._decision(row, None, action)
                decisions[item["association_id"]] = item
        for index, edit in enumerate(request.get("edits", [])):
            if edit.get("operation") == "whole_files":
                pid = edit.get("package_id")
                if pid not in packages:
                    raise MembershipError("package_not_found", "Unknown adopted package", 404)
                current = [i for i in decisions.values() if i["package_id"] == pid]
                whole = [i for i in current if not i["source"].get("internal_locator")]
                whole_ids = {i["source"]["observation_id"] for i in whole}
                if not whole or any(i["source"]["observation_id"] not in whole_ids for i in current):
                    raise MembershipError("whole_source_missing", "Every internal reference needs its saved whole-file source", 409)
                decisions = {key: item for key, item in decisions.items()
                             if item["package_id"] != pid or not item["source"].get("internal_locator")}
                definition = packages[pid]["definition"]
                definition["members"] = [m for m in definition["members"] if not m.get("record_pointer")]
                definition["representation"] = "file"
                definition["stats"] = {}
                definition["identity"] = {k: v for k, v in definition.get("identity", {}).items()
                                          if k not in ("conversation_count", "export_members")}
                definition["identity"]["packaging_scope"] = "whole_files"
            elif edit.get("operation") == "create_package":
                package_head = self._create_package(container_id, edit, rid, index, decisions, packages, folders)
                guards.append((package_head, container_id, 1))
            elif edit.get("operation") == "remove_package":
                pid = edit["package_id"]
                if pid not in packages:
                    raise MembershipError("package_not_found", "Package is not in this container", 404)
                row = self.ws.get_package(pid)
                guards.append((row, None, packages[pid]["package_revision"] + 1))
                packages.pop(pid)
                decisions = {key: item for key, item in decisions.items() if item["package_id"] != pid}
            elif edit.get("operation") == "set_relative_path":
                aid = edit["association_id"]
                if aid not in decisions:
                    raise MembershipError("member_not_found", "Unknown membership association", 404)
                new_path = relative_path(edit["path"])
                if new_path:
                    # Files are never renamed (Matt 2026-11-16 11:24: "You don't rename the files. You make the
                    # folder you are creating for the package."): only the folder part may change; the last segment
                    # must equal the source file's own name exactly. Task studio, Claude Code · Opus 5.5 · 2026-11-16.
                    original = self._source_name(decisions[aid]["source"])
                    if original is None or new_path.rsplit("/", 1)[-1] != original:
                        raise MembershipError(
                            "file_rename_refused", f"A file keeps its own name: {original!r}. Only the folder above "
                            f"it can change (asked for {new_path!r}).", 422, association_id=aid, file=original,
                            path=new_path)
                decisions[aid]["container_relative_path"] = new_path
            else:
                raise MembershipError("invalid_edit", "Unsupported membership edit", 422)
        self._check_reshaped(request, decisions)
        for pid in packages.keys() & original_packages.keys():
            before = [item for item in original_entries if item["package_id"] == pid]
            after = [item for item in decisions.values() if item["package_id"] == pid]
            if before != after or any(e.get("operation") == "whole_files" and e.get("package_id") == pid
                                      for e in request.get("edits", [])):
                packages[pid]["package_revision"] += 1
                guards.append((self.ws.get_package(pid), container_id, packages[pid]["package_revision"]))
        return self._commit([(head, list(decisions.values()), packages)], guards, rid, digest, actor,
                            approved=approved)

    def _create_package(self, container_id: str, edit: dict, rid: str, index: int,
                        decisions: dict, packages: dict, folders: dict) -> dict:
        """Resolve a whole-file Package against the supplied membership, without writing it."""
        observations = edit.get("member_entry_ids") or []
        label = (edit.get("label") or "").strip()
        if not observations or len(observations) != len(set(observations)) or not label:
            raise MembershipError("invalid_package", "Name a package and select unique saved members", 422)
        # ``folder`` (2026-11-16): a package Matt composed at approval lands under its own named folder.
        new_folder = package_folder(edit.get("folder"))
        if new_folder and (new_folder in folders.values()):
            raise MembershipError("duplicate_package_name", f"Two packages cannot share the folder name "
                                  f"{new_folder}", 422, name=new_folder)
        if new_folder:
            from .naming import check_unique
            check_unique(self.ws, new_folder, "package", kind="package")
        pid = "pkg_" + digest_id(rid, str(index))
        members, rows = [], []
        pins: dict[str, dict] = {}
        for oid in observations:
            observation = self.ws._read("cs_occurrence", oid)
            if not observation:
                raise MembershipError("observation_not_found", "Unknown saved source observation", 404)
            if observation.get("record_pointer"):
                raise MembershipError("whole_files_required", "Choose the whole source file, not an internal record", 409)
            rows.append(observation)
        new_folder, chat, destinations = self._home_folder(
            new_folder or label, pid, decisions, packages, folders,
            {"kind": "unresolved", "package_format": edit.get("package_format"), "members": rows})
        package_paths = [observation.get("path") for observation in rows]
        for observation in rows:
            # A detector's member observation takes its physical pin (exact B2 version), as adoption does.
            found_in = observation.get("container_id")
            if found_in and observation.get("role") != "container_source":
                if found_in not in pins:
                    pins[found_in] = self._physical_pins(found_in)
                pinned = self._pinned(observation, pins[found_in])
            else:
                pinned = observation
            item = self._decision(pinned, pid, package_paths=package_paths, folder=new_folder,
                                  destinations=destinations)
            decisions[item["association_id"]] = item
            members.append({"uri": observation["uri"], "path": observation["path"],
                            "role": item["role"], "record_pointer": observation.get("record_pointer")})
        definition = {"id": pid, "container_id": container_id, "kind": "unresolved",
                      "group_key": label, "confidence": "needs_review", "selection": "keep",
                      "members": members, "representation": "logical", "identity": {}, "stats": {}}
        definition["folder"] = new_folder
        if destinations:
            definition["folder_basis"] = {"kind": "dated_backup", "destinations": destinations}
        if chat:
            definition["folder_basis"] = chat
        folders[pid] = new_folder
        if edit.get("package_format"):
            # The package type Matt chose (format registry ID); it decides the parse plan (owner 01:19).
            definition["package_format"] = edit["package_format"]
        packages[pid] = {"package_id": pid, "package_revision": 1, "definition": definition}
        package_head = {"unit_id": pid, "container_id": container_id, "_new": True,
                        "payload": definition, "selection": "keep"}
        if edit.get("description") is not None:
            package_head["description"] = edit["description"]
        return package_head

    @staticmethod
    def _check_reshaped(request: dict, decisions: dict) -> None:
        """Refuse an edit of an adopted package's files that breaks the two HARD RULES (``check_package_boundaries``).

        Matt reshapes a package after its container exists: he leaves files out, takes them back, changes their folder
        (2026-11-21, task searchpkg). Every package an association decision or path edit in ``request`` touches is checked
        whole: a file and the files that depend on it (``dependency_groups``) are all included or all left out. Paths are
        where each file sits at its source (the path of its source locator), so a folder change inside the container never
        hides a dependency. Pure; raises MembershipError 422.
        """
        from urllib.parse import urlparse

        named = [e.get("association_id") for e in request.get("member_decisions") or []] + [
            e.get("association_id") for e in request.get("edits") or [] if e.get("operation") == "set_relative_path"]
        touched = {decisions[a]["package_id"] for a in named if a in decisions} - {None}
        for pid in sorted(touched):
            items = [i for i in decisions.values() if i["package_id"] == pid]
            files = {}
            for i in items:
                locator = (i.get("source") or {}).get("source_locator") or ""
                files[i["association_id"]] = {"path": unquote(urlparse(locator).path) or i.get("container_relative_path"),
                                              "uri": locator}
            check_package_boundaries({pid: {i["association_id"] for i in items if i["decision"] == "include"}}, files)

    @serialized
    def reassign(self, package_id: str, request: dict, *, actor: str, approved_by: str,
                 proposal_id: str | None = None) -> dict:
        """Atomically reassign one package between two revision-checked logical containers.

Inputs: both owners/heads and package revision; ``approved_by`` is required (no default) and comes from Matt's own
action. Output: one receipt with both new heads.
Effects: associations and ownership only; source bytes and old snapshots stay intact.
Byline: ``approved_by`` required: Claude Code · Fable 5.2 · 2026-11-19.
"""
        approved = approval(approved_by, proposal_id)
        rid, digest, replay = self._receipt("reassign", package_id, request, actor)
        if replay:
            return replay
        source_id, target_id = request["source_container_id"], request["target_container_id"]
        if source_id == target_id:
            raise MembershipError("same_container", "Choose a different destination container", 422)
        source, target = self._head(source_id), self._head(target_id)
        self._check_expected(source, request["expected_source_revision"])
        self._check_expected(target, request["expected_target_revision"])
        row = self.ws.get_package(package_id)
        if not row or row.get("owner_container_id") != source_id:
            raise MembershipError("package_owner_changed", "Package is not owned by the source container")
        if row.get("package_revision") != request["expected_package_revision"]:
            raise MembershipError("stale_package_revision", "Package revision changed")
        _, source_entries, source_packages = self.snapshot(source_id)
        _, target_entries, target_packages = self.snapshot(target_id)
        package = source_packages.pop(package_id)
        package["package_revision"] += 1
        target_packages[package_id] = package
        target_entries.extend(item for item in source_entries if item["package_id"] == package_id)
        source_entries = [item for item in source_entries if item["package_id"] != package_id]
        return self._commit([(source, source_entries, source_packages), (target, target_entries, target_packages)],
                            [(row, target_id, package["package_revision"])], rid, digest, actor,
                            approved=approved)

    def _source_name(self, source: dict) -> str | None:
        """The source file's own name (last path segment): its scan path, else its locator's path; None if unknown.

        Read-only (one ``cs_occurrence`` read). Used to refuse any container path that would rename a file (Matt
        2026-11-16 11:24). Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studio).
        """
        from urllib.parse import unquote, urlsplit

        occurrence = self.ws._read("cs_occurrence", source.get("observation_id") or "") or {}
        path = occurrence.get("path") or (occurrence.get("payload") or {}).get("path")
        if not path:
            path = unquote(urlsplit(source.get("observed_locator") or source.get("source_locator") or "").path)
        name = (path or "").replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
        return name or None

    # -- rename (task studioproc, Matt 2026-11-16 10:30: names are set by the process, never by hand) ---------------
    @serialized
    def rename(self, container_id: str, request: dict, *, actor: str, approved_by: str,
               proposal_id: str | None = None) -> dict:
        """Rename an adopted container and/or its packages in one new membership revision, after Matt approves it.

        Inputs: ``request`` ``{request_key, expected_membership_revision, container_label?, packages?: [{package_id,
        label}]}`` (``proposals.validate_rename`` shape) and Matt's approval (``approved_by``, required, no default:
        Claude Code · Fable 5.2 · 2026-11-19). Each name passes the guard
        (``naming.check_name``) and differs, ignoring case, from every other container's or package's name
        (``naming.check_unique``). A package's name is also its folder (OWNER-ANSWERS C4): its ``group_key`` and
        ``folder`` become the name, the previous key is kept once as ``detected_group_key``, and each of its
        associations' ``container_relative_path`` moves under the new folder (the old folder prefix replaced, or the
        layout rule ``container_path`` applied when the package had no folder yet). Output: the committed receipt.
        Effects: one revision (container head label, package rows and documents, membership pages, receipt). This
        method moves no bytes; since 2026-11-23 the approved rename's run moves the renamed package's placed files into
        the new folder (``membership_api.move_approved``; an AI chat keeps its ``<service>/<account>/`` parent).
        Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        from .naming import check_name, check_unique

        approved = approval(approved_by, proposal_id)
        rid, digest, replay = self._receipt("rename", container_id, request, actor)
        if replay:
            return replay
        head = self._head(container_id)
        self._check_expected(head, request.get("expected_membership_revision"))
        _, entries, packages = self.snapshot(container_id)
        renames = {item["package_id"]: item["label"] for item in request.get("packages") or []}
        unknown = sorted(set(renames) - set(packages))
        if unknown:
            raise MembershipError("package_not_found", "These packages are not in this container", 404,
                                  packages=unknown)
        changed = False
        updated_head = dict(head)
        label = request.get("container_label")
        if label is not None:
            check_name(label, "container")
            if label != head.get("label"):
                check_unique(self.ws, label, "container", kind="container", exclude={container_id})
                updated_head["label"] = label
                changed = True
        names = [n.casefold() for n in renames.values()]
        if len(names) != len(set(names)):
            raise MembershipError("duplicate_package_name", "Two packages cannot share a name, ignoring case", 422)
        guards = []
        for pid, name in sorted(renames.items()):
            check_name(name, "package")
            definition = packages[pid]["definition"]
            old_folder = definition.get("folder")
            # An AI-chat package keeps its <service>/<account>/ parent; only its own folder takes the new name.
            if (definition.get("folder_basis") or {}).get("kind") == "dated_backup":
                new_folder = old_folder
            else:
                new_folder = f"{old_folder.rsplit('/', 1)[0]}/{name}" if old_folder and "/" in old_folder else name
            if definition.get("group_key") == name and old_folder == new_folder:
                continue
            check_unique(self.ws, name, "package", kind="package", exclude=set(renames))
            definition.setdefault("detected_group_key", definition.get("group_key"))
            definition["group_key"] = name
            definition["folder"] = new_folder
            member_paths = [m.get("path") for m in definition.get("members") or []]
            for entry in entries:
                if entry.get("package_id") != pid:
                    continue
                current = entry.get("container_relative_path")
                if old_folder and current and current.startswith(old_folder + "/"):
                    entry["container_relative_path"] = new_folder + current[len(old_folder):]
                else:
                    occurrence = self.ws._read("cs_occurrence", entry["source"]["observation_id"]) or {}
                    path = occurrence.get("path") or (occurrence.get("payload") or {}).get("path")
                    moved = container_path(path, member_paths, new_folder) if path else None
                    entry["container_relative_path"] = moved or (f"{new_folder}/{current}" if current else None)
            packages[pid]["package_revision"] += 1
            guards.append((self.ws.get_package(pid), container_id, packages[pid]["package_revision"]))
            changed = True
        if not changed:
            raise MembershipError("nothing_to_rename", "Every name is already as requested", 422)
        return self._commit([(updated_head, entries, packages)], guards, rid, digest, actor, approved=approved)

    # -- location repair (task studioproc): re-resolve adopted members' real B2 locations and versions --------------
    def location_repair_plan(self, container_id: str, revision: int | None = None) -> dict:
        """The dry run of a location repair: what each association of a committed revision would be pinned to.

        Inputs: a working container and optionally a revision (default: the head). Output: ``{container_id,
        membership_revision, resolver, rows, counts}``: ``rows`` from ``pins.plan_repair`` (``already_pinned``,
        ``pin`` with the new source, or ``unresolved`` with the reason) and ``counts`` per action. Sources are resolved
        from this container's placement publications (``cs_audit``) confirmed through the host's Unity resolver
        (``resolver`` says whether one was available). Read-only: no lock, no write. There is deliberately no apply
        path (task studio, 2026-11-16: "No apply"; Matt 11:22: nothing moves, no repair writes): this only shows
        what a repair would correct. Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        from .pins import placed_pins, plan_repair, resolve_pins

        header, entries, _ = self.snapshot(container_id, revision)
        sources = []
        for entry in entries:
            source = dict(entry["source"])
            occurrence = self.ws._read("cs_occurrence", source["observation_id"]) or {}
            source["catalog_path"] = occurrence.get("path") or (occurrence.get("payload") or {}).get("path") or ""
            sources.append(source)
        unique = {s["observation_id"]: s for s in sources}
        pins = resolve_pins(list(unique.values()), placed=placed_pins(*self.placement_records(container_id)),
                            resolver=self.resolver)
        rows = plan_repair(entries, pins)
        counts: dict[str, int] = {}
        for row in rows:
            counts[row["action"]] = counts.get(row["action"], 0) + 1
        return {"container_id": container_id, "membership_revision": header["revision"],
                "membership_revision_id": header["unit_id"], "resolver": self.resolver is not None,
                "rows": rows, "counts": counts}

    def queue_for_processing(self, package_id: str, *, actor: str, approved_by: str, order: int | None = None) -> dict:
        """Put one package Matt adopted on the processing queue (his action only; processing_queue.py).

        Inputs: the package ID, Matt's signed-in subject (``actor``, checked by the route), ``approved_by`` ('matt',
        the same approval every package write carries) and an optional queue place ``order`` (1 or more; default:
        after the last queued package). Output: the queue entry (``processing_queue.queue_entry``) plus ``queued``
        (True) and ``already_queued`` (True when it was queued before: the mark, its time and place are kept, so the
        engine's run of it keeps its name). Effects: one ``UPDATE`` of the ``package`` document's three queue fields,
        only where it is adopted (``documents.ADOPTED``), and one ``cs_audit`` row. Never touches ``cs_package``, the
        membership or a source. Errors: 403 without Matt's approval, 404 ``not_adopted`` for a candidate or an
        unknown ID, 422 for a bad order, 503 when the queue fields are not defined yet (``QUEUE_DDL`` not applied).
        """
        from .processing_queue import QUEUE_ONE, queue_defined, queue_entry
        approval(approved_by, None)
        if order is not None and (not isinstance(order, int) or isinstance(order, bool) or not 1 <= order <= 10**9):
            raise MembershipError("invalid_queue_order", "The queue place must be a whole number of 1 or more", 422)
        self.ws._require_documents()
        if not queue_defined(self.ws):
            raise MembershipError("queue_not_defined", "The processing queue fields are not defined in this store yet "
                                  "(schema/2026-11-20-processing-queue.surql is waiting for review)", 503)
        rid = self.ws._doc_rid("package", package_id)
        adopted = self.ws._query(f"SELECT VALUE processing_queued_at != NONE FROM ONLY $r WHERE {docs.ADOPTED};",
                                 {"r": rid})
        if not isinstance(adopted, bool):
            raise MembershipError("not_adopted", "Only a package Matt adopted into a container he created can be "
                                  "queued for processing", 404, package_id=package_id)
        if not adopted:
            # The guard on processing_queued_at keeps a second call from moving a mark the first one set.
            self.ws._query(
                "UPDATE $r SET processing_queued_by = $by, "
                "processing_queue_order = $order ?? (((SELECT VALUE processing_queue_order FROM package "
                "WHERE processing_queue_order != NONE ORDER BY processing_queue_order DESC LIMIT 1)[0] ?? 0) + 1), "
                "processing_queued_at = time::now() "
                f"WHERE processing_queued_at = NONE AND {docs.ADOPTED} RETURN NONE;",
                {"r": rid, "by": actor, "order": order})
        current = self.ws._query(QUEUE_ONE, {"r": rid})
        entry = queue_entry(current if isinstance(current, dict) else {"id": rid})
        self._queue_audit("processing_queue", package_id, actor, entry | {"already_queued": adopted})
        return entry | {"queued": True, "already_queued": adopted}

    def unqueue_from_processing(self, package_id: str, *, actor: str, approved_by: str) -> dict:
        """Take one package off the processing queue (Matt's action only).

        Inputs: the package ID, Matt's subject and ``approved_by`` ('matt'). Output: ``{package_id, queued: False,
        was_queued}``. Effects: one ``UPDATE`` that sets the three queue fields to NONE on the adopted package
        document, and one ``cs_audit`` row. A run the queue already started is not stopped (ask for that with the
        run's cancel). Errors: 403 without Matt's approval, 404 ``not_adopted``, 503 before ``QUEUE_DDL`` is applied.
        """
        from .processing_queue import queue_defined
        approval(approved_by, None)
        self.ws._require_documents()
        if not queue_defined(self.ws):
            raise MembershipError("queue_not_defined", "The processing queue fields are not defined in this store yet",
                                  503)
        rid = self.ws._doc_rid("package", package_id)
        before = self.ws._query(f"SELECT VALUE processing_queued_at != NONE FROM ONLY $r WHERE {docs.ADOPTED};",
                                {"r": rid})
        if not isinstance(before, bool):
            raise MembershipError("not_adopted", "Only a package Matt adopted can be taken off the queue", 404,
                                  package_id=package_id)
        self.ws._query("UPDATE $r SET processing_queued_by = NONE, processing_queue_order = NONE, "
                       f"processing_queued_at = NONE WHERE {docs.ADOPTED} RETURN NONE;", {"r": rid})
        result = {"package_id": package_id, "queued": False, "was_queued": bool(before)}
        self._queue_audit("processing_unqueue", package_id, actor, result)
        return result

    def record_closed_run(self, package_id: str, *, workflow_id: str, queued_at: str, status: str,
                          reset_mark: bool = False) -> dict:
        """Record a queued package's closed run on its mark; a completed run also takes it off the queue.

        The system's only write to the mark, made by the engine's queue loop when it sees the run closed. Matt,
        2026-11-20 23:40 ("Yes, automatically"): a package leaves the queue when its run completes. A run that closed
        any other way (completed_with_issues, failed, cancelled...) keeps the mark so Matt sees it, unless
        ``reset_mark`` (the engine's PROPRIA_CLEAR_FAILED_RUNS is on; task runclear) takes it off the queue too, and the recorded
        outcome stops the loop starting that package again for the same queue time even after Temporal has forgotten
        the run (its history is kept 30 days).

        Inputs: the package ID, the closed run's workflow ID (``package-process-...``), the queue time it was started
        for (the ``processing_queued_at`` text the queue read gave) and its closed status (the run's own package state,
        or Temporal's status). Output: ``{package_id, workflow_id, status, recorded, cleared}`` and, when nothing was
        written, ``reason`` (``mark_changed_or_absent``: Matt unqueued or re-queued it since; ``already_recorded``).
        Effects: one guarded ``UPDATE`` of the adopted package document setting ``processing_last_run_id``,
        ``processing_last_status`` and ``processing_last_closed_at`` (and, for ``completed``, clearing the three mark
        fields and setting ``processing_cleared_by_run`` / ``processing_cleared_at``), then one ``cs_audit`` row with
        actor ``system:<workflow_id>``. Never touches membership, a candidate or a source. Errors: 422 for a bad run,
        queue time or status; 503 before ``QUEUE_DDL`` is applied.
        """
        from .processing_queue import queue_defined
        if not (isinstance(workflow_id, str) and re.fullmatch(r"package-process-[0-9a-f]{64}", workflow_id)):
            raise MembershipError("invalid_run", "A closed package run's workflow ID is required", 422)
        if not isinstance(queued_at, str) or not queued_at or len(queued_at) > 64:
            raise MembershipError("invalid_queue_time", "The queue time the run was started for is required", 422)
        if not (isinstance(status, str) and re.fullmatch(r"[a-z_]{1,40}", status)) or status in (
                "not_started", "running", "waiting_on_matt"):
            raise MembershipError("invalid_run_status", "A closed run's status is required", 422)
        self.ws._require_documents()
        if not queue_defined(self.ws):
            raise MembershipError("queue_not_defined", "The processing queue fields are not defined in this store yet",
                                  503)
        # reset_mark (task runclear, Matt 2026-11-21 01:21 "Clear failed runs on each fail"): with the engine's
        # PROPRIA_CLEAR_FAILED_RUNS flag on, a run that closed any other way is also taken off the queue, so Matt can
        # queue the package again (a new queue time names a new run); its outcome stays in processing_last_* and in
        # the cs_audit row (kind processing_queue_reset).
        reset = bool(reset_mark) and status != "completed"
        clear = status == "completed" or reset
        sets = ("processing_last_run_id = $run, processing_last_status = $status, "
                "processing_last_closed_at = time::now()")
        if clear:
            sets += (", processing_queued_by = NONE, processing_queue_order = NONE, processing_queued_at = NONE, "
                     "processing_cleared_by_run = $run, processing_cleared_at = time::now()")
        rid = self.ws._doc_rid("package", package_id)
        rows = self.ws._query(
            f"UPDATE $r SET {sets} WHERE processing_queued_at = <datetime> $at AND {docs.ADOPTED} "
            "AND (processing_last_run_id != $run OR processing_last_status != $status OR $clear) RETURN VALUE id;",
            {"r": rid, "run": workflow_id, "status": status, "at": queued_at, "clear": clear}) or []
        result = {"package_id": package_id, "workflow_id": workflow_id, "status": status, "recorded": bool(rows),
                  "cleared": bool(rows) and clear}
        if not rows:
            current = self.ws._query("SELECT VALUE processing_last_run_id FROM ONLY $r WHERE "
                                     f"processing_queued_at = <datetime> $at AND {docs.ADOPTED};",
                                     {"r": rid, "at": queued_at})
            return result | {"reason": "already_recorded" if current == workflow_id else "mark_changed_or_absent"}
        kind = "processing_queue_reset" if reset else "processing_queue_cleared" if clear else "processing_queue_run_closed"
        self._queue_audit(kind, package_id,
                          "system:" + workflow_id, result | {"processing_queued_at": queued_at})
        return result

    def record_run_cleared(self, package_id: str, *, workflow_id: str, actor: str, result: dict) -> dict:
        """Record that a package run's drafts were cleared: one ``cs_audit`` row (kind ``package_run_cleared``).

        Inputs: the package ID, the cleared run's workflow ID (``package-process-...``), who asked (``system:<clear
        workflow>`` for the automatic clear, the agent or Matt's subject otherwise) and the clear's answer (counts by
        table, kept generations, the run's closed state). Output: ``{package_id, workflow_id, recorded: True}``.
        Effects: one CREATE in ``cs_audit``; never touches the package document, its mark, membership or a source.
        Errors: 422 for a bad run ID or actor. Task runclear, Claude Code · Opus 5.5 · 2026-11-21.
        """
        if not (isinstance(workflow_id, str) and re.fullmatch(r"package-process-[0-9a-f]{64}", workflow_id)):
            raise MembershipError("invalid_run", "A package run's workflow ID is required", 422)
        if not isinstance(actor, str) or not 0 < len(actor) <= 512 or not isinstance(result, dict):
            raise MembershipError("invalid_clear_record", "An actor and the clear's result are required", 422)
        self._queue_audit("package_run_cleared", package_id, actor, {"workflow_id": workflow_id, **result})
        return {"package_id": package_id, "workflow_id": workflow_id, "recorded": True}

    def _queue_audit(self, kind: str, package_id: str, actor: str, result: dict) -> None:
        """Record one queue action in ``cs_audit`` (kind, target, actor, time, result). One CREATE."""
        at = utcnow()
        self.ws._query("CREATE $r CONTENT $doc RETURN NONE;",
                       {"r": self.ws._rid("cs_audit", digest_id(kind, package_id, actor, at)),
                        "doc": {"unit_id": digest_id(kind, package_id, actor, at), "kind": kind, "target": package_id,
                                "actor": actor, "at": at, "result": result}})

    def _commit(self, changes, owners, receipt_id, request_digest, actor, *, creating=False, approved=None):
        """Stage immutable pages, then CAS all heads/owners and the receipt in one transaction.

Inputs are fully resolved snapshots. Preparing rows are invisible; retries reconcile
their exact digest. Cross-process conflicts cannot expose a partial membership head.
When the workspace's documents are ready (hosted), the same transaction also writes the
container documents, the package documents (owner link, revision; processing fields
untouched) and ``package_refs`` record links on each committed revision header (Doc-5).
"""
        documents = bool(getattr(self.ws, "documents_ready", False))
        if approved is None:
            raise MembershipError("approval_required", "No container or package is written without Matt's approval",
                                  403)
        prepared, result_heads = [], []
        for head, entries, packages in changes:
            cid, previous = head["container_id"], head["membership_revision"]
            revision = previous + 1
            # Entry order is stable for both canonical hashing and keyset pagination.
            entries = sorted(entries, key=lambda item: item["association_id"])
            rev_id = digest_id(cid, str(revision))
            candidate_id = digest_id(rev_id, request_digest)
            digest = fingerprint({"entries": entries, "packages": packages})
            included = [item for item in entries if item["decision"] == "include"]
            objects = {(item["source"]["source_occurrence_id"], item["source"]["source_version_id"])
                       for item in included}
            findings = [{"code": "required_member_excluded", "package_id": item["package_id"],
                         "association_id": item["association_id"]}
                        for item in entries if item["required"] and item["decision"] == "exclude"]
            counts = {"packages": len(packages), "included_associations": len(included),
                      "included_objects": len(objects), "excluded": len(entries) - len(included)}
            staged = {"unit_id": candidate_id, "container_id": cid, "revision": revision,
                      "state": "preparing", "digest": digest, "entry_count": len(entries),
                      "packages_json": json.dumps(packages, sort_keys=True, ensure_ascii=False),
                      "counts": counts, "findings": findings}
            old = self.ws._read("cs_membership_revision", candidate_id)
            if old and old["digest"] != digest:
                raise MembershipError("stale_preparation", "Retry resolved different source observations")
            if not old:
                self.ws._query("CREATE $record CONTENT $doc;",
                               {"record": self.ws._rid("cs_membership_revision", candidate_id), "doc": staged})
            # Candidate-specific rows cannot overwrite another writer's preparation.
            for start in range(0, len(entries), 500):
                batch = [{"rid": self.ws._rid("cs_membership_entry", digest_id(candidate_id, item["association_id"])),
                          "doc": {"unit_id": item["association_id"], "revision_id": candidate_id,
                                  "decision_json": json.dumps(item, sort_keys=True, ensure_ascii=False)}}
                         for item in entries[start:start + 500]]
                self.ws._query("FOR $row IN $rows { UPSERT $row.rid CONTENT $row.doc; };", {"rows": batch})
            stored = list(self._rows("cs_membership_entry", "revision_id = $revision", {"revision": candidate_id}))
            if fingerprint({"entries": [json.loads(row["decision_json"]) for row in stored], "packages": packages}) != digest:
                raise MembershipError("incomplete_preparation", "Membership pages failed readback", 503)
            # Published header points to prepared rows, which remain immutable after commit.
            header = staged | {"unit_id": rev_id, "entry_revision_id": candidate_id, "state": "committed",
                               "parent_revision_id": head.get("membership_revision_id"), "committed_at": utcnow()}
            updated = head | {"membership_revision": revision, "membership_revision_id": rev_id}
            change = {"head_id": self.ws._rid("cs_container", cid), "expected": previous,
                      "header_id": self.ws._rid("cs_membership_revision", rev_id), "header": header,
                      "head": updated}
            if documents:
                # Doc-5: the committed revision links to the package documents it holds, and the container document
                # is written in the same transaction as its cs_container head.
                header["package_refs"] = [self.ws._doc_rid("package", pid) for pid in sorted(packages)]
                change.update(doc_id=self.ws._doc_rid("container", cid),
                              doc=docs.container_document(json.loads(json.dumps(updated, default=str))) | approved)
            prepared.append(change)
            result_heads.append({"container_id": cid, "membership_revision": revision,
                                 "membership_revision_id": rev_id,
                                 "parent_revision_id": head.get("membership_revision_id") or "",
                                 "package_revisions": [{"package_id": pid, "revision": package["package_revision"]}
                                                       for pid, package in sorted(packages.items())],
                                 "counts": counts, "findings": findings})
        result = result_heads[0] | {"heads": result_heads, "receipt_id": receipt_id, "idempotent": False,
                                   "source_files_modified": False, "projection": {"state": "not_requested"}}
        owner_rows = []
        for old, owner, revision in owners:
            document = {key: value for key, value in docs.cs_row(old).items() if key != "_new"}
            if owner:
                definition = next(packages[old["unit_id"]]["definition"] for head, _, packages in changes
                                  if head["container_id"] == owner and old["unit_id"] in packages)
                document["payload"] = copy.deepcopy(definition)
                # A completed move rewrote this package's members to their new home; the revision's definition keeps
                # the original locations (history), so the live rows keep the relocated members.
                document["payload"]["members"] = keep_relocated(
                    document["payload"].get("members") or [], (old.get("payload") or {}).get("members") or [])
                document["representation"] = definition.get("representation")
                document["member_count"] = len(definition.get("members", []))
                if definition.get("folder"):
                    # Matt's typed package name wins over the row's detector grouping key (2026-11-16).
                    document["group_key"] = definition["group_key"]
            if owner:
                document["accepted_revision_id"] = next(
                    item["header"]["unit_id"] for item in prepared if item["head"]["container_id"] == owner)
            owner_row = {"rid": self.ws._rid("cs_package", old["unit_id"]),
                         "new": old.get("_new", False),
                         "expected_owner": old.get("owner_container_id") or "",
                         "expected_revision": old.get("package_revision", 0),
                         "expected_payload": old["payload"],
                         "doc": document | {"owner_container_id": owner, "package_revision": revision}}
            if documents:
                # Adopted (owner set): the package document is copied in from the candidate row. Released (owner
                # None): it is deleted, because a package row without Matt's adoption is refused by the database.
                owner_row.update(doc_rid=self.ws._doc_rid("package", old["unit_id"]), adopted=bool(owner),
                                 pkg=(docs.package_document(json.loads(json.dumps(owner_row["doc"], default=str)),
                                                            self.ws._record_factory) | approved if owner else {}))
            owner_rows.append(owner_row)
        audit = {"unit_id": receipt_id, "kind": "membership_command", "fingerprint": request_digest,
                 "actor": actor, "at": utcnow(), "result": result}
        container_doc = package_doc = ""
        if documents:
            container_doc = (" UPSERT $change.doc_id SET "
                             + self.ws._set_clause(docs.CONTAINER_FIELDS, "$change.doc") + ";")
            package_doc = (" IF $owner.adopted { UPSERT $owner.doc_rid SET "
                           + self.ws._set_clause(docs.PACKAGE_FIELDS, "$owner.pkg")
                           + "; } ELSE { DELETE $owner.doc_rid; };")
        try:
            self.ws._query("""BEGIN TRANSACTION;
                IF (SELECT * FROM ONLY $receipt) != NONE { THROW 'membership_command_exists'; };
                FOR $change IN $changes {
                    LET $old = SELECT * FROM ONLY $change.head_id;
                    IF ($old.membership_revision ?? 0) != $change.expected { THROW 'stale_membership_revision'; };
                    CREATE $change.header_id CONTENT $change.header;
                    UPSERT $change.head_id CONTENT $change.head;""" + container_doc + """
                };
                FOR $owner IN $owners {
                    LET $old = SELECT * FROM ONLY $owner.rid;
                    IF $owner.new {
                        IF $old != NONE { THROW 'package_owner_changed'; };
                    } ELSE {
                        IF ($old.owner_container_id ?? '') != $owner.expected_owner OR
                           ($old.package_revision ?? 0) != $owner.expected_revision { THROW 'package_owner_changed'; };
                        IF $old.payload != $owner.expected_payload { THROW 'stale_membership_proposal'; };
                    };
                    UPSERT $owner.rid CONTENT $owner.doc;""" + package_doc + """
                };
                CREATE $receipt CONTENT $audit;
                COMMIT TRANSACTION;""", {"changes": prepared, "owners": owner_rows,
                                         "receipt": self.ws._rid("cs_audit", receipt_id), "audit": audit})
        except Exception as exc:
            saved = self.ws._read("cs_audit", receipt_id)
            if saved and saved.get("fingerprint") == request_digest:
                return saved["result"] | {"idempotent": True}
            # The SDK may surface "not executed" before the transaction's actual THROW.
            # Reconcile durable heads instead of depending only on that generic text.
            for change in prepared:
                current = self.ws.get_container(change["head"]["container_id"])
                if (current or {}).get("membership_revision", 0) != change["expected"]:
                    raise MembershipError("stale_membership_revision", "Membership changed; review the new head",
                                          current_revision=(current or {}).get("membership_revision", 0)) from exc
            for original, _, _ in owners:
                current = self.ws.get_package(original["unit_id"])
                if current and (current.get("package_revision", 0) != original.get("package_revision", 0)
                                or current.get("owner_container_id") != original.get("owner_container_id")
                                or current.get("payload") != original.get("payload")):
                    raise MembershipError("package_owner_changed", "Package changed during membership commit") from exc
            taken = self._name_taken(exc, prepared, owner_rows)
            if taken is not None:
                raise taken from exc
            if any(word in str(exc).lower() for word in ("stale_membership", "package_owner", "conflict", "already exists")):
                raise MembershipError("stale_membership_revision", "Membership changed; reload before retrying") from exc
            raise
        saved = self.ws._read("cs_audit", receipt_id)
        if not saved:
            raise MembershipError("commit_unconfirmed", "Membership commit has no readback receipt", 503)
        if documents:
            # Tags on each adopted package (tag graph nodes, source 'adoption'); a re-run keeps existing edges.
            self.ws._apply_tags([("package", row["doc"]["unit_id"], docs.package_tags(row["doc"]))
                                 for row in owner_rows if row.get("adopted")], "adoption")
        return saved["result"]

    def _name_taken(self, exc: Exception, prepared: list[dict], owner_rows: list[dict]) -> MembershipError | None:
        """Map a failed commit to 409 ``name_taken`` when a name it writes is already used, ignoring case.

        Inputs: the commit's error, its container changes and package rows. Output: the MembershipError to raise, or
        None when the failure is not about a name. The unique ``name_key`` indexes (workspace.NAME_KEY_DDL) are the
        authority: another process (a Go child step, the API) can take a name after ``naming.check_unique`` read it.
        The error names the index, unless the SDK reports only that the transaction failed; then the names this
        commit writes are read again (``naming.name_collisions``). Read-only. Byline: Claude Code · Opus 5.5 ·
        2026-11-16 (task surrealfix).
        """
        from .naming import name_collisions
        from .workspace import NAME_KEY_INDEXES

        text = str(exc)
        index_kind = next((kind for index, kind in NAME_KEY_INDEXES.items() if index in text), None)
        wanted = [("container", change["head"].get("label"), change["head"].get("container_id"))
                  for change in prepared if change["head"].get("record_kind") == "working"]
        wanted += [("package", row["doc"].get("group_key"), row["doc"].get("unit_id"))
                   for row in owner_rows if row["doc"].get("owner_container_id")]
        for kind, name, own_id in wanted:
            if index_kind not in (None, kind) or not isinstance(name, str):
                continue
            hits = name_collisions(self.ws, name, kind, {own_id} if own_id else set())
            if hits:
                return MembershipError("name_taken", f"The {kind} name {name!r} is already used by {hits[0]['kind']} "
                                       f"{hits[0]['id']} ({hits[0]['name']!r}); names must differ by more than "
                                       "letter case", 409, name=name, taken_by=hits)
        if index_kind:
            return MembershipError("name_taken", f"A {index_kind} name in this change is already used, ignoring case",
                                   409, index=next(i for i, k in NAME_KEY_INDEXES.items() if k == index_kind))
        return None

    def bundle(self, container_id: str, revision: int) -> dict:
        """Return accepted members of an exact revision, independently of Seal and Move."""
        header, entries, packages = self.snapshot(container_id, revision)
        included = [item for item in entries if item["decision"] == "include"]
        physical = {}
        for item in included:
            source = item["source"]
            identity = (source["source_occurrence_id"], source["source_version_id"])
            physical.setdefault(identity, source | {"internal_locator": None})
        result = {"contract": CONTRACT, "container_id": container_id, "membership_revision": revision,
                "membership_revision_id": header["unit_id"], "membership_digest": header["digest"],
                "packages": list(packages.values()),
                "included_associations": included, "physical_source_refs": list(physical.values()),
                "exclusions_ref": header["unit_id"], "counts": header["counts"],
                "findings": header["findings"], "source_files_modified": False}
        return result | {"manifest_digest": fingerprint(result)}
