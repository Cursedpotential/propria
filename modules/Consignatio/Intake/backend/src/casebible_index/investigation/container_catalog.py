"""Persist the container catalog (ADR-0101) in SurrealDB ``intake`` beside ``context_unit_catalog``.

Inputs: a connected ContextStore plus the trusted matter. Outputs: paged container,
member, entry and package-member rows. Effects: SurrealDB reads and writes only; nothing here
touches a bucket. A refresh never drops a mark: rows are upserted or flagged, never deleted.
"""

from __future__ import annotations

import json
from typing import Any

from surrealdb import RecordID

from .container_models import manifest_keys
from .synapse import canonical
from .unit_catalog import SCOPE, identity

CONTAINERS = "context_container_catalog"
MEMBERS = "context_container_member"
ENTRIES = "context_container_entry"
PACKAGE_MEMBERS = "context_package_member"
BATCH = 250
MISMATCH_HEAD = 200


async def ensure_schema(store) -> None:
    """Create the container tables and their lookup indexes if they do not exist.

    Inputs: connected store. Output: none. Effects: additive DDL (IF NOT EXISTS), plus removal of
    the earlier indexes that carried the sign-in subject. It runs once per database per process
    from synapse_activity.graph_session, never per request. It also defines the unit catalog
    tables, because a package is a unit and reads must not fail before the first registration.
    Rows written before the subject was dropped from the keys keep their old record IDs and are
    not found by key; re-mark those containers and packages.
    """
    from .unit_catalog import schema as unit_schema

    await unit_schema(store)
    await store._query(
        "\n".join(
            f"REMOVE INDEX IF EXISTS {name} ON {table};"
            for table, names in (
                (CONTAINERS, ("scope", "root")),
                (MEMBERS, ("path", "root_path")),
                # by_path was UNIQUE on path, which refused an archive's repeated entry names.
                (ENTRIES, ("path", "by_path")),
                (PACKAGE_MEMBERS, ("path", "root_path", "container")),
            )
            for name in (f"{table}_{n}" for n in names)
        )
    )
    await store._query(f"""
        DEFINE TABLE IF NOT EXISTS {CONTAINERS} SCHEMALESS;
        DEFINE INDEX IF NOT EXISTS {CONTAINERS}_by_id ON {CONTAINERS}
            FIELDS scope, matter_id, container_id UNIQUE;
        DEFINE INDEX IF NOT EXISTS {CONTAINERS}_by_root ON {CONTAINERS}
            FIELDS scope, matter_id, root;
        DEFINE TABLE IF NOT EXISTS {MEMBERS} SCHEMALESS;
        DEFINE INDEX IF NOT EXISTS {MEMBERS}_by_path ON {MEMBERS}
            FIELDS scope, matter_id, container_id, path UNIQUE;
        DEFINE INDEX IF NOT EXISTS {MEMBERS}_by_root_path ON {MEMBERS}
            FIELDS scope, matter_id, root, path;
        DEFINE TABLE IF NOT EXISTS {ENTRIES} SCHEMALESS;
        DEFINE INDEX IF NOT EXISTS {ENTRIES}_by_entry ON {ENTRIES}
            FIELDS scope, matter_id, container_id, path, occurrence UNIQUE;
        DEFINE TABLE IF NOT EXISTS {PACKAGE_MEMBERS} SCHEMALESS;
        DEFINE INDEX IF NOT EXISTS {PACKAGE_MEMBERS}_by_path ON {PACKAGE_MEMBERS}
            FIELDS scope, matter_id, package_id, path UNIQUE;
        DEFINE INDEX IF NOT EXISTS {PACKAGE_MEMBERS}_by_root_path ON {PACKAGE_MEMBERS}
            FIELDS scope, matter_id, root, path;
        DEFINE INDEX IF NOT EXISTS {PACKAGE_MEMBERS}_by_container ON {PACKAGE_MEMBERS}
            FIELDS scope, matter_id, container_id, package_id;
        """)


def _scope(matter: str) -> dict[str, str]:
    """Return the two fields every row carries so no query crosses scope or matter."""
    return {"scope": SCOPE, "matter_id": matter}


def _where(matter: str, extra: str = "") -> str:
    """Return the shared WHERE prefix; the values are always bound variables."""
    return "scope = $scope AND matter_id = $matter" + (" AND " + extra if extra else "")


def _vars(matter: str, **more: Any) -> dict[str, Any]:
    """Bind the scope variables used by _where."""
    return {"scope": SCOPE, "matter": matter, **more}


def _clean(row: dict | None) -> dict | None:
    """Drop the record ID so a row is JSON-serialisable."""
    if row is None:
        return None
    return {k: v for k, v in row.items() if k != "id"}


def container_rid(matter: str, container_id: str) -> RecordID:
    """Return the record ID of one container row."""
    return RecordID(CONTAINERS, identity([SCOPE, "container", matter, container_id]))


def member_rid(matter: str, container_id: str, path: str) -> RecordID:
    """Return the record ID of one container member row."""
    return RecordID(MEMBERS, identity([SCOPE, "member", matter, container_id, path]))


def entry_rid(matter: str, container_id: str, path: str, occurrence: int = 0) -> RecordID:
    """Return the record ID of one archive entry row.

    ``occurrence`` counts earlier entries with the same path in the archive (0 for the first), so
    an archive that repeats a name keeps every entry. The first occurrence keeps the original key.
    """
    parts = [SCOPE, "entry", matter, container_id, path]
    return RecordID(ENTRIES, identity(parts + ([str(occurrence)] if occurrence else [])))


def package_member_rid(matter: str, package_id: str, path: str) -> RecordID:
    """Return the record ID of one package-to-member reference row."""
    return RecordID(PACKAGE_MEMBERS, identity([SCOPE, "package-member", matter, package_id, path]))


async def get_container(store, matter: str, container_id: str) -> dict | None:
    """Read one container row for the matter, or None.

    Inputs: store, trusted scope, container ID. Output: the stored fields. Effects: one keyed read.
    """
    row = (
        await store._query("SELECT * FROM ONLY $id;", {"id": container_rid(matter, container_id)})
    )[0]
    return _clean(row)


async def write_container(
    store, matter: str, container_id: str, document: dict, expected_revision: int
) -> None:
    """Replace a container row only if its stored revision is the one the caller read.

    Inputs: store, scope, container ID, complete document, expected previous revision (0 for a
    new container). Output: none. Effects: one transaction; raises ContextConflict when another
    run advanced the revision, so two refreshes never interleave silently.
    """
    body = {**_scope(matter), **document, "container_id": container_id}
    await store._query(
        """BEGIN TRANSACTION;
        LET $old = (SELECT * FROM ONLY $id);
        IF ($old.revision ?? 0) != $expected { THROW 'context_container_conflict'; };
        UPSERT $id CONTENT $document;
        COMMIT TRANSACTION;""",
        {
            "id": container_rid(matter, container_id),
            "expected": expected_revision,
            "document": body,
        },
    )


async def list_containers(
    store, matter: str, *, after: str = "", limit: int = 40
) -> tuple[list[dict], str | None]:
    """Page containers by ID with the keyset cursor ``after``.

    Inputs: store, scope, cursor, page size. Output: rows and the next cursor or None.
    Effects: one indexed read.
    """
    rows = (
        await store._query(
            f"SELECT * FROM {CONTAINERS} WHERE {_where(matter, 'container_id > $after')} "
            "ORDER BY container_id LIMIT $limit;",
            _vars(matter, after=after, limit=limit + 1),
        )
    )[0]
    page = [_clean(r) for r in rows[:limit]]
    return page, (page[-1]["container_id"] if len(rows) > limit and page else None)


async def containers_in_root(store, matter: str, root: str) -> list[dict]:
    """Return every container of one root (a short list: one row per marked export)."""
    rows = (
        await store._query(
            f"SELECT * FROM {CONTAINERS} WHERE {_where(matter, 'root = $root')};",
            _vars(matter, root=root),
        )
    )[0]
    return [_clean(r) for r in rows]


def overlapping(containers: list[dict], base: str, container_id: str) -> list[dict]:
    """Find marked containers that the new base would split or be split by.

    Inputs: containers of the root, the new base path, its ID. Output: the conflicting rows.
    Effects: none. The same base is a refresh, not an overlap; a base nested inside another
    container's folder, or containing one, would split an export and is refused (ADR-0101 section
    3).
    """
    clashes = []
    for row in containers:
        other = row["base"]
        if row["container_id"] == container_id or other == base:
            continue
        if base.startswith(other + "/") or other.startswith(base + "/"):
            clashes.append(row)
    return clashes


async def existing_members(
    store, matter: str, container_id: str, paths: list[str]
) -> dict[str, dict]:
    """Read the member rows that already exist for the given paths (a refresh merges onto them)."""
    found: dict[str, dict] = {}
    for start in range(0, len(paths), BATCH):
        rows = (
            await store._query(
                f"SELECT * FROM {MEMBERS} WHERE "
                f"{_where(matter, 'container_id = $cid AND path IN $paths')};",
                _vars(matter, cid=container_id, paths=paths[start : start + BATCH]),
            )
        )[0]
        found.update({r["path"]: _clean(r) for r in rows})
    return found


def merge_member(old: dict | None, listed: dict, revision: int, root: str, cid: str) -> dict:
    """Build the member row for one listed object, keeping what was pinned at marking time.

    Inputs: previous row (or None), the listed object, target revision, root and container IDs.
    Output: the row to store. Effects: none. A new member pins its listed version. An existing
    member keeps its pinned size/version and records what is there now; if they differ the status
    is ``changed`` (never silently re-pinned). Flags set by the archive step are carried over.
    """
    current_token = listed["version_id"] or listed["etag"]
    if old is None:
        pinned = {k: listed[k] for k in ("size", "version_id", "etag")}
        status = "ok"
        extra = {"added_revision": revision, "archive_entry": None, "mismatch": None}
    else:
        pinned = {"size": old["size"], "version_id": old["b2_version"], "etag": old.get("etag", "")}
        pinned_token = old["b2_version"] or old.get("etag", "")
        status = (
            "ok" if pinned_token == current_token and old["size"] == listed["size"] else "changed"
        )
        extra = {
            "added_revision": old.get("added_revision", revision),
            "archive_entry": old.get("archive_entry"),
            "mismatch": old.get("mismatch"),
            "mismatch_detail": old.get("mismatch_detail"),
        }
    return {
        "container_id": cid,
        "root": root,
        "path": listed["path"],
        "role": listed.get("role", "file"),
        "size": pinned["size"],
        "b2_version": pinned["version_id"],
        "etag": pinned["etag"],
        "current_size": listed["size"],
        "current_version": listed["version_id"],
        "current_etag": listed["etag"],
        "modified": listed["last_modified"],
        "status": status,
        "seen_revision": revision,
        **extra,
    }


async def _upsert_batch(store, rows: list[tuple[RecordID, dict]], matter: str) -> None:
    """Write up to BATCH rows in one transaction."""
    sql = ["BEGIN TRANSACTION;"]
    variables: dict[str, Any] = {}
    for index, (rid, document) in enumerate(rows):
        variables[f"id{index}"] = rid
        variables[f"d{index}"] = {**_scope(matter), **document}
        sql.append(f"UPSERT $id{index} CONTENT $d{index};")
    sql.append("COMMIT TRANSACTION;")
    await store._query("\n".join(sql), variables)


async def write_members(
    store, matter: str, container_id: str, root: str, revision: int, listed: list[dict]
) -> dict[str, int]:
    """Merge one page of listed objects into the member rows.

    Inputs: store, scope, container and root IDs, target revision, up to BATCH listed objects.
    Output: counts {new, ok, changed}. Effects: one read and one transaction; idempotent, so a
    retried Activity writes the same rows again.
    """
    paths = [item["path"] for item in listed]
    old = await existing_members(store, matter, container_id, paths)
    rows, counts = [], {"new": 0, "ok": 0, "changed": 0}
    for item in listed:
        document = merge_member(old.get(item["path"]), item, revision, root, container_id)
        counts["new" if item["path"] not in old else document["status"]] += 1
        rows.append((member_rid(matter, container_id, item["path"]), document))
    await _upsert_batch(store, rows, matter)
    return counts


async def flag_unseen_missing(store, matter: str, container_id: str, revision: int) -> int:
    """Flag every member this refresh did not see as ``missing`` (it is never deleted).

    Inputs: store, scope, container ID, target revision. Output: how many rows were flagged.
    Effects: one UPDATE; the pinned version and size stay on the row as evidence of the mark.
    """
    rows = (
        await store._query(
            f"UPDATE {MEMBERS} SET status = 'missing' WHERE "
            f"{_where(matter, 'container_id = $cid AND seen_revision < $rev AND status != $missing')} "  # noqa: E501
            "RETURN AFTER;",
            _vars(matter, cid=container_id, rev=revision, missing="missing"),
        )
    )[0]
    return len(rows)


async def page_members(
    store, matter: str, container_id: str, *, after: str = "", limit: int = 200
) -> tuple[list[dict], str | None]:
    """Page member rows ordered by path with the keyset cursor ``after``.

    Inputs: store, scope, container ID, cursor, page size. Output: rows and the next cursor.
    Effects: one indexed read.
    """
    rows = (
        await store._query(
            f"SELECT * FROM {MEMBERS} WHERE "
            f"{_where(matter, 'container_id = $cid AND path > $after')} "
            "ORDER BY path LIMIT $limit;",
            _vars(matter, cid=container_id, after=after, limit=limit + 1),
        )
    )[0]
    page = [_clean(r) for r in rows[:limit]]
    return page, (page[-1]["path"] if len(rows) > limit and page else None)


async def count_rows(store, table: str, matter: str, extra: str, **bind: Any) -> int:
    """Count rows of a table under the matter scope and an extra bound condition."""
    rows = (
        await store._query(
            f"SELECT count() AS n FROM {table} WHERE {_where(matter, extra)} GROUP ALL;",
            _vars(matter, **bind),
        )
    )[0]
    return int(rows[0]["n"]) if rows else 0


async def write_entries(
    store, matter: str, container_id: str, revision: int, entries: list[dict]
) -> None:
    """Store one page of archive entries (path, occurrence, size, CRC32, mapping result).

    An entry without ``occurrence`` is the first at its path (0).
    """
    rows = [
        (
            entry_rid(matter, container_id, e["path"], e.get("occurrence", 0)),
            {"container_id": container_id, "revision": revision, "occurrence": 0, **e},
        )
        for e in entries
    ]
    await _upsert_batch(store, rows, matter)


AFTER_ENTRY = "(path > $after OR (path = $after AND (occurrence ?? 0) > $occ))"


async def page_entries(
    store,
    matter: str,
    container_id: str,
    *,
    after: str = "",
    after_occurrence: int = -1,
    limit: int = 500,
) -> list[dict]:
    """Page archive entries ordered by path, then occurrence.

    The cursor is the last row's (path, occurrence): a path cursor alone would skip the repeats of
    a name the archive holds more than once.
    """
    rows = (
        await store._query(
            f"SELECT * FROM {ENTRIES} WHERE "
            f"{_where(matter, 'container_id = $cid AND ' + AFTER_ENTRY)} "
            "ORDER BY path, occurrence LIMIT $limit;",
            _vars(matter, cid=container_id, after=after, occ=after_occurrence, limit=limit),
        )
    )[0]
    return [_clean(r) for r in rows]


async def flag_members(store, matter: str, container_id: str, flags: list[dict]) -> None:
    """Record archive-entry mappings and mismatches on member rows.

    Inputs: store, scope, container ID, [{path, archive_entry, mismatch, mismatch_detail}].
    Output: none. Effects: MERGE updates in BATCH-sized transactions; nothing else on the row moves.
    """
    for start in range(0, len(flags), BATCH):
        sql, variables = ["BEGIN TRANSACTION;"], {}
        for index, flag in enumerate(flags[start : start + BATCH]):
            variables[f"id{index}"] = member_rid(matter, container_id, flag["path"])
            variables[f"f{index}"] = {k: v for k, v in flag.items() if k != "path"}
            sql.append(f"UPDATE $id{index} MERGE $f{index};")
        sql.append("COMMIT TRANSACTION;")
        await store._query("\n".join(sql), variables)


async def mismatch_rows(store, matter: str, container_id: str, *, limit: int) -> list[dict]:
    """Return up to ``limit`` mismatches: member rows and entry rows that carry a mismatch kind."""
    found: list[dict] = []
    for table in (MEMBERS, ENTRIES):
        rows = (
            await store._query(
                f"SELECT path, mismatch, mismatch_detail FROM {table} WHERE "
                f"{_where(matter, 'container_id = $cid AND mismatch != NONE')} "
                "ORDER BY path LIMIT $limit;",
                _vars(matter, cid=container_id, limit=limit),
            )
        )[0]
        found += [
            {"kind": r["mismatch"], "path": r["path"], "detail": r.get("mismatch_detail") or ""}
            for r in rows
        ]
    return found[:limit]


async def write_package_members(store, matter: str, package: dict, rows: list[dict]) -> None:
    """Store pinned package references, retaining physical URIs, native record pointers and roles.

    Inputs: store, matter, package identity and one reference page. Output: none. Effects: one
    catalog transaction; references point into complete originals without copying or splitting.
    """
    docs = [
        (
            package_member_rid(matter, package["package_id"], r["path"]),
            {
                "package_id": package["package_id"],
                "package_name": package["name"],
                "container_id": package["container_id"],
                "root": package["root"],
                "path": r["path"],
                "b2_version": r["b2_version"],
                "size": r["size"],
                "ordinal": r["ordinal"],
                **{
                    key: r[key]
                    for key in ("source_ref", "record_pointer", "role", "metadata")
                    if key in r
                },
            },
        )
        for r in rows
    ]
    await _upsert_batch(store, docs, matter)


async def page_package_members(
    store, matter: str, package_id: str, *, after_ordinal: int = -1, limit: int = 500
) -> list[dict]:
    """Page a package's member references in the order they were selected."""
    rows = (
        await store._query(
            f"SELECT * FROM {PACKAGE_MEMBERS} WHERE "
            f"{_where(matter, 'package_id = $pid AND ordinal > $after')} "
            "ORDER BY ordinal LIMIT $limit;",
            _vars(matter, pid=package_id, after=after_ordinal, limit=limit),
        )
    )[0]
    return [_clean(r) for r in rows]


async def members_under(
    store,
    matter: str,
    container_id: str,
    prefix: str,
    *,
    after: str = "",
    limit: int = 500,
) -> list[dict]:
    """Page container members whose path starts with ``prefix`` (a folder selector), ordered by
    path."""
    rows = (
        await store._query(
            f"SELECT * FROM {MEMBERS} WHERE "
            f"{_where(matter, 'container_id = $cid AND path > $after AND string::starts_with(path, $prefix)')} "  # noqa: E501
            "ORDER BY path LIMIT $limit;",
            _vars(matter, cid=container_id, after=after, prefix=prefix, limit=limit),
        )
    )[0]
    return [_clean(r) for r in rows]


async def packages_of(store, matter: str, container_id: str) -> list[dict]:
    """List the packages (unit rows) marked inside a container: ID, name and member count."""
    rows = (
        await store._query(
            "SELECT unit_id, payload_json FROM context_unit_catalog WHERE "
            f"{_where(matter, 'container_id = $cid')} ORDER BY unit_id;",
            _vars(matter, cid=container_id),
        )
    )[0]
    packages = []
    for row in rows:
        declaration = json.loads(row["payload_json"]).get("declaration") or {}
        packages.append(
            {
                "package_id": row["unit_id"],
                "name": declaration.get("unit_slug", ""),
                "member_count": declaration.get("member_count", 0),
                "fingerprint": (declaration.get("metadata") or {}).get("fingerprint", ""),
            }
        )
    return packages


async def get_package(store, matter: str, container_id: str, package_id: str) -> dict | None:
    """Read one package of a container, or None when it is absent or belongs to another container.

    Inputs: store, trusted scope, container ID, package (unit) ID. Output: {package_id, name,
    revision, member_count, request_key, fingerprint, manifest{status, path, b2_version,
    container_manifest_b2_version, ...}}. Effects: one keyed read. Choose it to act on one package
    (manifest republish); ``packages_of`` lists them.
    """
    record = RecordID("context_unit_catalog", identity([SCOPE, matter, package_id]))
    row = (await store._query("SELECT * FROM ONLY $id;", {"id": record}))[0]
    if not row or row.get("container_id") != container_id:
        return None
    declaration = json.loads(row["payload_json"]).get("declaration") or {}
    metadata = declaration.get("metadata") or {}
    return {
        "package_id": row["unit_id"],
        "name": declaration.get("unit_slug", ""),
        "revision": row["revision"],
        "member_count": declaration.get("member_count", 0),
        "request_key": metadata.get("request_key", ""),
        "fingerprint": metadata.get("fingerprint", ""),
        "manifest": metadata.get("package_manifest") or {},
    }


def blocked_paths(containers: list[dict], paths: list[str], operation: str) -> dict:
    """Refuse to split, move or delete marked members (ADR-0101 section 3).

    Inputs: the containers of one root, the root-relative paths asked about, the operation name.
    Output: {operation, blocked, reasons[{path, container_id, container, rule}]}. Effects: none.
    A path is protected when it is, or lies under, a marked container's folder, is the archive,
    or is the container's manifest or manifest folder. A folder that holds any of those (an
    ancestor, or ``""`` for the whole root) is protected too, because moving or deleting it
    recursively takes the marked files with it (Codex P1, PR 49). The operation does not change
    the answer: move, delete, overwrite and split are all refused.
    """

    def holds(folder: str, key: str) -> bool:
        return folder == "" or key.startswith(folder + "/")

    reasons = []
    for path in paths:
        for row in containers:
            base, keys = row["base"], manifest_keys(row["base"])
            protected = [base, *row.get("mark_paths", []), keys.container, keys.package_dir[:-1]]
            rule = None
            if path == base or path.startswith(base + "/"):
                rule = "inside a marked container"
            elif path in row.get("mark_paths", []):
                rule = "the marked container's archive"
            elif path in (keys.container, keys.package_dir[:-1]) or path.startswith(
                keys.package_dir
            ):
                rule = "a container or package manifest"
            elif any(holds(path, p) for p in protected):
                rule = "holds a marked container"
            if rule:
                reasons.append(
                    {
                        "path": path,
                        "container_id": row["container_id"],
                        "container": row["label"],
                        "rule": rule,
                    }
                )
    return {"operation": operation, "blocked": bool(reasons), "reasons": reasons}


async def marks_for(
    store, matter: str, root: str, paths: list[str], covering: list[str]
) -> dict[str, list[dict]]:
    """Join catalog marks onto a listing page.

    Inputs: store, scope, root ID, the page's entry paths, and the covering paths (the listed
    folder's ancestors plus the entry paths). Output: path -> marks [{kind, id, name}].
    Effects: two indexed reads. A container marks its folder or archive path and everything
    beneath it; a package marks each of its member paths.
    """
    marks: dict[str, list[dict]] = {}
    containers = (
        await store._query(
            f"SELECT container_id, label, base, mark_paths FROM {CONTAINERS} WHERE "
            f"{_where(matter, 'root = $root AND mark_paths CONTAINSANY $covering')};",
            _vars(matter, root=root, covering=covering),
        )
    )[0]
    for row in containers:
        entry = {"kind": "container", "id": row["container_id"], "name": row["label"]}
        covered = (*row["mark_paths"], row["base"])
        for path in paths:
            if any(path == m or path.startswith(m + "/") for m in covered):
                marks.setdefault(path, []).append(entry)
    for start in range(0, len(paths), BATCH):
        rows = (
            await store._query(
                f"SELECT path, package_id, package_name FROM {PACKAGE_MEMBERS} WHERE "
                f"{_where(matter, 'root = $root AND path IN $paths')};",
                _vars(matter, root=root, paths=paths[start : start + BATCH]),
            )
        )[0]
        for row in rows:
            marks.setdefault(row["path"], []).append(
                {"kind": "package", "id": row["package_id"], "name": row["package_name"]}
            )
    return marks


async def write_package_row(
    store, matter: str, package_id: str, container_id: str, declaration: dict, name: str
) -> int:
    """Write the package into ``context_unit_catalog`` as a unit that references its container.

    Inputs: store, scope, package (unit) ID, container ID, validated UnitDeclaration dict, name.
    Output: the new projection revision. Effects: one CAS upsert on the unit catalog row; the
    declaration lists no inline members, they are the package-member rows. A re-mark keeps the
    ``versions`` already registered for the package's member sources (STEP 2).
    """
    from .unit_catalog import FIELDS

    key = identity([SCOPE, matter, package_id])
    record = RecordID("context_unit_catalog", key)
    old = (await store._query("SELECT * FROM ONLY $id;", {"id": record}))[0]
    # A re-mark must keep the source versions STEP 2 registered; dropping them would hide those
    # sources from the reader until processing ran again.
    kept = json.loads(old["payload_json"]).get("versions", {}) if old else {}
    classification = {f: "unknown" for f in FIELDS} | {"category": declaration["category"]}
    metadata = declaration.get("metadata") or {}
    if metadata.get("source_kind") == "ai_conversation":
        classification.update(
            source_kind="ai_conversation",
            platform=metadata.get("platform") or "unknown",
        )
    row = {
        "unit_id": package_id,
        "declaration": declaration,
        "versions": kept,
        "missing_required_members": [],
        "classification": classification,
        "missing_metadata": ["source_dates", "package_registration"],
        "container_id": container_id,
        "name": name,
    }
    if old and old["payload_json"] == canonical(row):
        return old["revision"]
    revision = (old["revision"] if old else 0) + 1
    document = {
        "scope": SCOPE,
        "matter_id": matter,
        "unit_id": package_id,
        "container_id": container_id,
        "revision": revision,
        **row["classification"],
        "facets": {f: [row["classification"][f]] for f in FIELDS},
        "missing_metadata": row["missing_metadata"],
        "payload_json": canonical(row),
    }
    await store._query(
        """BEGIN TRANSACTION;
        LET $old = (SELECT * FROM ONLY $id);
        IF ($old.revision ?? 0) != $expected { THROW 'context_unit_catalog_conflict'; };
        UPSERT $id CONTENT $document;
        COMMIT TRANSACTION;""",
        {"id": record, "expected": revision - 1, "document": document},
    )
    return revision
