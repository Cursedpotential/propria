"""Mark and move a Container Studio bundle before publishing its Intake catalog rows.

Commands use the Studio outbox's versioned B2 handoff. Only the final Activity opens Intake.
Byline: Claude Code · Opus 5.5 · 2026-11-12 (B2 prefix consignatio/ -> archive/).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from contextlib import suppress
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit

from temporalio import activity
from temporalio.exceptions import ApplicationError

from . import container_catalog as catalog
from . import container_move
from .container_manifest import write_credentials
from .synapse_activity import graph_session
from .unit_catalog import SCOPE

UNIT_CONTRACT = "container-studio.unit/v1"
REFUSED = "ContainerAcceptRefused"
BATCH = catalog.BATCH
VAULT_PREFIX = "vault/propria-containers"
ARCHIVE = re.compile(r"\.(zip|7z|tar|tgz|gz|bz2|xz|rar)$", re.I)

# Provider name fragments → Case Vault type folder (plan §4). First match wins; order matters
# ("facebook" before the generic messaging match). An unclassified container has no home yet.
TYPE_FOLDERS: tuple[tuple[str, str], ...] = (
    ("ai_chat", "ai-chats/unknown"),
    ("ai-chats", "ai-chats/unknown"),
    ("phone", "messaging/phone-transcripts"),
    ("sms", "messaging/phone-transcripts"),
    ("messenger", "messaging/facebook-messenger"),
    ("facebook", "exports/facebook"),
    ("meta", "exports/facebook"),
    ("takeout", "exports/google-takeout"),
    ("google", "exports/google-takeout"),
    ("snapchat", "exports/snapchat"),
    ("imessage", "exports/imessage"),
)


def refuse(message: str) -> ApplicationError:
    """Build a non-retryable error for an Accept no retry can fix (the workflow lists this type)."""
    return ApplicationError(message, type=REFUSED, non_retryable=True)


def beat(*details: Any) -> None:
    """Heartbeat the running Activity; a call outside an Activity (unit tests) is ignored."""
    with suppress(RuntimeError):
        activity.heartbeat(*details)


def bundle_hash(bundle: dict) -> str:
    """Return the SHA-256 Container Studio computes for a bundle (sorted keys, compact, UTF-8).

    Inputs: the UnitBundle dict. Output: hex digest. Effects: none. Must match the kit's
    ``stage_for_platform`` byte for byte, or every Accept is refused as tampered.
    """
    text = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def package_unit_id(matter: str, package_id: str) -> str:
    """Return the platform unit ID of a Container Studio package: UUIDv5, independent of who
    accepts.

    Inputs: matter and kit package ID. Output: UUID string. Effects: none. The same package accepted
    twice, or by another subject, keeps one unit row (the PR 49 lesson: identity never follows the
    actor).
    """
    seed = json.dumps(
        [SCOPE, "container-studio-package", matter, package_id], separators=(",", ":")
    )
    return str(uuid.uuid5(uuid.NAMESPACE_OID, seed))


def type_folder(provider: str) -> str:
    """Map a kit provider name to its Case Vault type folder, or "" when it has none (plan §4).

    Inputs: provider (any case). Output: e.g. ``messaging/phone-transcripts``. Effects: none.
    """
    name = (provider or "").lower()
    return next((folder for fragment, folder in TYPE_FOLDERS if fragment in name), "")


def ai_chat_platform(container: dict, packages: list[dict] | None = None) -> str:
    """Resolve an AI platform from content-confirmed container and package metadata.

    Inputs: container and its kept packages. Output: the platform or "unknown". Effects: none.
    File names and the detector's unqualified home hint are not proof; absent, conflicting or
    unconfirmed metadata stays unknown, independently of the container's type folder.
    """
    identities = [package.get("identity") or {} for package in (packages or [])]
    metadata = container.get("metadata") or {}
    if metadata.get("platform_basis") == "content":
        identities.append(metadata)
    platforms = {
        str(identity.get("platform") or "unknown").lower()
        for identity in identities
        if identity.get("platform_basis") == "content"
    }
    platform = next(iter(platforms)) if len(platforms) == 1 else "unknown"
    known = {"chatgpt", "claude", "gemini", "perplexity", "qwen", "venice"}
    return platform if platform in known else "unknown"


def container_type_folder(container: dict, packages: list[dict] | None = None) -> str:
    """Return the type folder, with a content-confirmed AI platform or explicit unknown."""
    folder = type_folder(container.get("provider", ""))
    all_ai = bool(packages) and all(
        package.get("kind") == "ai_conversation" for package in packages
    )
    if folder == "ai-chats/unknown" or (not folder and all_ai):
        return "ai-chats/" + ai_chat_platform(container, packages)
    return folder


def folder_name(container: dict) -> str:
    """Return the container folder name: readable label plus six characters of the pinned ID (plan
    §4).

    Inputs: the bundle's container payload. Output: e.g. ``+19062044529__6be7dc``. Effects: none.
    Unsafe characters become ``_``; renaming the display label later never moves bytes.
    """
    label = str(
        container.get("export_key")
        or container.get("account_id")
        or container.get("provider")
        or "container"
    )
    label = re.sub(r"[^A-Za-z0-9+._ -]", "_", label).strip(" .") or "container"
    short = re.sub(r"^ctr_", "", str(container["id"]))[:6]
    return f"{label[:80]}__{short}"


def destination(container: dict, packages: list[dict] | None = None) -> str:
    """Return the planned Case Vault folder of a container, or refuse when it has no type yet.

    Inputs: bundle container payload and kept packages for content-confirmed AI platform metadata.
    Output: ``vault/propria-containers/<type>/<name>/``.
    Effects: none. Raises the non-retryable refusal naming what to fix for an unclassified
    container.
    """
    folder = container_type_folder(container, packages)
    if not folder:
        raise refuse(
            f"Container {container.get('id')} has provider '{container.get('provider')}', "
            "which has no "
            "Case Vault type folder; classify it in Container Studio before accepting"
        )
    return f"{VAULT_PREFIX}/{folder}/{folder_name(container)}/"


def split_uri(uri: str) -> tuple[str, str]:
    """Split ``b2://bucket/key`` into (bucket, key); anything else gives ("", "")."""
    if not uri.startswith("b2://"):
        return "", ""
    bucket, _, key = uri[5:].partition("/")
    return bucket, key


def member_rows(bundle: dict, dest: str) -> list[dict]:
    """Build one member row per physical source occurrence, with its pin and planned home.

    Inputs: bundle, destination folder. Output: rows {path, uri, bucket, key, b2_version, size,
    sha1,
    role, destination}. Effects: none. Archives plan under ``compressed/``, everything else under
    ``uncompressed/`` with its path inside the container kept. A member with no B2 version is kept
    with ``b2_version`` "" and status ``unpinned``, never dropped.
    """
    rows: dict[str, dict] = {}
    for occ in bundle.get("occurrences", []):
        if occ.get("role") != "container_source":
            continue
        payload = occ.get("payload") or {}
        meta = payload.get("metadata") or {}
        bucket, key = split_uri(occ.get("uri") or "")
        path = str(occ.get("path") or "")
        name = path.rsplit("/", 1)[-1]
        place = ("compressed/" if ARCHIVE.search(name) else "uncompressed/") + path
        version = payload.get("version_id") or ""
        rows[path] = {
            "path": path,
            "uri": occ.get("uri") or "",
            "bucket": bucket,
            "key": key,
            "b2_version": version,
            "size": payload.get("size"),
            "sha1": meta.get("sha1") or meta.get("content_sha1"),
            "role": "file",
            "destination": dest + place,
            "status": "ok" if version else "unpinned",
        }
    return sorted(rows.values(), key=lambda r: r["path"])


def package_declaration(
    package: dict, container: dict, dest: str, members: int, digest: str
) -> dict:
    """Build the UnitDeclaration of one kept package (boundary atomic-package, members referenced).

    Inputs: bundle package and container payloads, destination, member count, bundle hash.
    Output: declaration dict as context_unit_catalog stores it. Effects: none.
    """
    folder = container_type_folder(container, [package])
    identity = dict(package.get("identity") or {})
    metadata = {
        "container_studio_package_id": package["id"],
        "kind": package.get("kind"),
        "confidence": package.get("confidence"),
        "selection": package.get("selection"),
        "unresolved": len(package.get("unresolved") or []),
        "identity": identity,
        "representation": package.get("representation"),
        "stats": package.get("stats") or {},
    }
    if package.get("kind") == "ai_conversation":
        platform = ai_chat_platform(container, [package])
        metadata.update(
            source_kind="ai_conversation",
            platform=platform,
            platform_basis=(
                "content" if platform != "unknown" else identity.get("platform_basis", "none")
            ),
            context_only=True,
            evidence_eligible=False,
        )
    return {
        "unit_id": None,
        "unit_slug": str(package.get("group_key") or package["id"])[:512],
        "boundary": "atomic-package",
        "category": folder,
        "content_version": digest,
        "member_revision": 1,
        "revision": 1,
        "members": [],
        "container_id": container["id"],
        "member_count": max(members, 1),
        "source_root": str(
            (container.get("extracted_roots") or container.get("archives") or [""])[0]
            or container["id"]
        ),
        "home": {"provider": "b2", "bucket": "salem-data", "key": dest, "version_id": ""},
        "metadata": metadata,
    }


def package_members(bundle: dict, package_id: str, pinned: dict[str, dict]) -> list[dict]:
    """Return package references with physical source pins, roles and exact record pointers.

    Inputs: bundle, package ID and pinned physical container members. Output: references retaining
    the original URI/version, never a URI synthesized from a record pointer. Effects: none.
    """
    out, seen = [], set()
    for occ in bundle.get("occurrences", []):
        if occ.get("package_id") != package_id or occ.get("path") in seen:
            continue
        seen.add(occ.get("path"))
        pin = pinned.get(occ.get("path") or "", {})
        out.append(
            {
                "path": occ.get("path") or "",
                "b2_version": pin.get("b2_version", ""),
                "size": pin.get("size"),
                "ordinal": len(out),
                "source_ref": pin.get("uri", ""),
                "record_pointer": occ.get("record_pointer"),
                "role": occ.get("role") or "",
                "metadata": (occ.get("payload") or {}).get("metadata") or {},
            }
        )
    return out


def check_command(command: dict) -> tuple[str, str, str, str, str]:
    """Validate the workflow command. Output: (subject, matter, outbox_id, hash, container_id)."""
    values = tuple(
        str(command.get(k) or "").strip()
        for k in ("subject", "matter_id", "outbox_id", "bundle_hash", "container_id")
    )
    if not all(values):
        raise refuse("Accept needs subject, matter_id, outbox_id, bundle_hash and container_id")
    return values  # type: ignore[return-value]


async def read_import(outbox_id: str, digest: str, container_id: str, version: str) -> dict:
    """Read the exact staged bundle from existing B2 without opening either Surreal database."""
    import httpx

    if (
        not re.fullmatch(r"[0-9a-f]{32}", outbox_id)
        or not re.fullmatch(r"[0-9a-f]{64}", digest)
        or not version
    ):
        raise refuse("Accept requires a valid outbox ID, bundle SHA-256 and exact B2 version")
    key = f"archive/.propria/runtime/container-studio/outbox/{outbox_id}/{digest}.json"
    async with httpx.AsyncClient(timeout=90) as client:
        vault = container_move.CaseVaultStore(write_credentials(), container_move.BUCKET, client)
        head = await vault.head_optional(key, version)
        # Recorded refs keep their old consignatio/ key and version id (a server-side move gives the archive/ copy a new version id), so readers accept both prefixes; new writes use archive/ only.
        if not head:
            key = "consignatio/" + key.removeprefix("archive/")
            head = await vault.head_optional(key, version)
        if not head or not 0 < head["size"] <= 256 * 1024 * 1024:
            raise refuse("Staged B2 bundle is missing or exceeds the metadata limit")
        bundle = await vault.read_document(key, version)
    if not isinstance(bundle, dict) or bundle_hash(bundle) != digest:
        raise refuse("Stored bundle does not match the accepted SHA-256")
    if (bundle.get("container") or {}).get("id") != container_id:
        raise refuse("Stored bundle names a different container")
    if bundle.get("contract") != UNIT_CONTRACT:
        raise refuse(f"Unsupported unit contract {bundle.get('contract')!r}")
    return bundle


def move_plan(bundle: dict, matter: str, outbox_id: str, digest: str) -> tuple[dict, list[dict]]:
    """Bind the full marked inventory and canonical destination to one immutable bundle."""
    container = bundle["container"]
    home = destination(container, bundle.get("packages") or [])
    members = member_rows(bundle, home)
    if len(members) != sum(occ.get("role") == "container_source" for occ in bundle["occurrences"]):
        raise refuse("Duplicate source paths must be resolved before moving the container")
    try:
        container_move.validate_plan(home, members)
    except ValueError as exc:
        raise refuse(str(exc)) from exc
    pins = {member["path"]: member for member in members}
    for package in bundle["packages"]:
        refs = package_members(bundle, package["id"], pins)
        if not refs or any(ref["path"] not in pins for ref in refs):
            raise refuse(
                "Every kept package must reference a pinned member of the marked container"
            )
    if container.get("members") and set(container["members"]) != {
        member["path"] for member in members
    }:
        raise refuse("Container inventory does not match the complete marked member set")
    return {
        "contract": "propria.container-transfer/v1",
        "container_id": container["id"],
        "matter_id": matter,
        "outbox_id": outbox_id,
        "bundle_hash": digest,
        "home": home,
    }, members


@activity.defn(name="intake_accept_container_move_activity")
async def accept_container_move(command: dict) -> str:
    """Move the marked whole container and return the exact B2 receipt version.

    Input: the same Accept command as the preceding Superindex mark. Output: the receipt version.
    Effects: server-side B2 copy, readback, sidecars and removal of the exact copied old versions.
    Choose after the mark and before catalog publication. A retry reuses recorded copies.
    """
    import httpx

    _, matter, outbox_id, digest, container_id = check_command(command)
    bundle = await read_import(outbox_id, digest, container_id, command.get("bundle_version", ""))
    identity, members = move_plan(bundle, matter, outbox_id, digest)
    try:
        async with httpx.AsyncClient(timeout=90) as client:
            vault = container_move.CaseVaultStore(
                write_credentials(), container_move.BUCKET, client
            )
            return await container_move.move(vault, identity, members, bundle, beat)
    except ValueError as exc:
        raise refuse(str(exc)) from exc


@activity.defn(name="intake_accept_container_rows_activity")
async def accept_container_rows(command: dict) -> dict:
    """Write an accepted container to the platform catalog: container, members, package members,
    unit rows.

    Inputs: ContainerAcceptCommand (subject, matter_id, outbox_id, bundle_hash, container_id).
    Output:
    {catalog_revision, unit_ids, member_count, destination}. Effects: SurrealDB intake/context
    upserts in
    pages of 250; idempotent (same bundle → same rows, unchanged revision). The container row is
    keyed by the
    kit's ctr_ ID (fixed at acceptance, v1 hazard H3). A re-accept of a changed bundle advances the
    container
    revision. Pick it only after the whole-container Case Vault move has been verified.
    """
    import httpx

    subject, matter, outbox_id, digest, container_id = check_command(command)
    transfer_version = str(command.get("transfer_version") or "")
    if not transfer_version:
        raise refuse(
            "Move and verify the whole container before publishing its Intake catalog entry"
        )
    async with graph_session(subject) as (store, _, _):
        bundle = await read_import(
            outbox_id, digest, container_id, command.get("bundle_version", "")
        )
        container = bundle["container"]
        identity, original_members = move_plan(bundle, matter, outbox_id, digest)
        dest = identity["home"]
        async with httpx.AsyncClient(timeout=90) as client:
            vault = container_move.CaseVaultStore(
                write_credentials(), container_move.BUCKET, client
            )
            receipt = await vault.read_document(container_move.receipt_key(dest), transfer_version)
            moved = container_move.receipt_members(receipt, identity, original_members)
            for row in moved:
                current = await vault.head_optional(row["destination"])
                if not current or current["version"] != row["destination_version"]:
                    raise refuse("The Case Vault key changed after move verification")
                if row["key"] != row["destination"] and await vault.head_optional(
                    row["key"], row["b2_version"]
                ):
                    raise refuse(
                        "The marked source version has not been moved to its canonical home"
                    )
                beat()
        members = [
            {
                **row,
                "original_uri": row["uri"],
                "original_b2_version": row["b2_version"],
                "uri": f"b2://{container_move.BUCKET}/{quote(row['destination'], safe='/')}",
                "key": row["destination"],
                "b2_version": row["destination_version"],
            }
            for row in moved
        ]
        old = await catalog.get_container(store, matter, container_id)
        same = (
            bool(old)
            and old.get("bundle_hash") == digest
            and old.get("transfer_version") == transfer_version
        )
        revision = int(old["revision"]) if same else int(old["revision"]) + 1 if old else 1
        for start in range(0, len(members), BATCH):
            page = members[start : start + BATCH]
            rows = [
                (
                    catalog.member_rid(matter, container_id, m["path"]),
                    {
                        **m,
                        "container_id": container_id,
                        "root": "container-studio",
                        "seen_revision": revision,
                        "added_revision": revision,
                        "outbox_id": outbox_id,
                    },
                )
                for m in page
            ]
            await catalog._upsert_batch(store, rows, matter)
            beat(start + len(page))
        pinned = {m["path"]: m for m in members}
        unit_ids: dict[str, str] = {}
        for package in bundle.get("packages", []):
            refs = package_members(bundle, package["id"], pinned)
            unit_id = package_unit_id(matter, package["id"])
            unit_ids[package["id"]] = unit_id
            meta = {
                "package_id": unit_id,
                "name": str(package.get("group_key") or package["id"]),
                "container_id": container_id,
                "root": "container-studio",
            }
            for start in range(0, len(refs), BATCH):
                await catalog.write_package_members(
                    store, matter, meta, refs[start : start + BATCH]
                )
            declaration = package_declaration(package, container, dest, len(refs), digest)
            declaration["unit_id"] = unit_id
            await catalog.write_package_row(
                store, matter, unit_id, container_id, declaration, meta["name"]
            )
            beat(package["id"])
        if not same:
            document = {
                "revision": revision,
                "source": "container-studio",
                "outbox_id": outbox_id,
                "bundle_hash": digest,
                "provider": container.get("provider"),
                "export_key": container.get("export_key"),
                "account_id": container.get("account_id"),
                "identity_basis": container.get("identity_basis"),
                "metadata": container.get("metadata") or {},
                "confidence": container.get("confidence"),
                "classification": container.get("classification"),
                "completeness": container.get("completeness"),
                "planned_home": dest,
                "home_state": "verified",
                "transfer_version": transfer_version,
                "transfer_receipt": f"b2://{container_move.BUCKET}/{container_move.receipt_key(dest)}",
                "member_count": len(members),
                "unpinned_count": sum(1 for m in members if not m["b2_version"]),
                "missing_count": len(
                    [f for f in bundle.get("findings", []) if "not_found" in str(f.get("code", ""))]
                ),
                "package_count": len(unit_ids),
                "unit_ids": unit_ids,
                "accepted_by": subject,
                "name": folder_name(container),
                "root": "container-studio",
            }
            await catalog.write_container(
                store, matter, container_id, document, int(old["revision"]) if old else 0
            )
        return {
            "catalog_revision": revision,
            "unit_ids": unit_ids,
            "member_count": len(members),
            "destination": dest,
        }


def mark_dsn() -> str:
    """Return the Superindex write DSN for intake marks (INTAKE_SI_MARK_DSN + optional password
    file).

    Inputs: INTAKE_SI_MARK_DSN (postgres URL for the si_intake_writer role) and optional
    INTAKE_SI_MARK_PASSWORD_FILE. Output: DSN. Effects: reads the password file. Refuses when unset,
    naming the setting, so a missing credential is a clear error and never a silent skip.
    """
    dsn = (os.environ.get("INTAKE_SI_MARK_DSN") or "").strip()
    if not dsn:
        raise refuse(
            "Set INTAKE_SI_MARK_DSN (role si_intake_writer on casebible) "
            "so Accept can mark the Superindex"
        )
    password_file = (os.environ.get("INTAKE_SI_MARK_PASSWORD_FILE") or "").strip()
    if not password_file:
        return dsn
    password = Path(password_file).read_text(encoding="utf-8").strip()
    parts = urlsplit(dsn)
    host = (parts.hostname or "") + (f":{parts.port}" if parts.port else "")
    netloc = f"{quote(parts.username or '', safe='')}:{quote(password, safe='')}@{host}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def mark_rows(bundle: dict, matter: str, outbox_id: str, members: list[dict]) -> list[tuple]:
    """Build si_intake_mark rows: one per pinned B2 copy that became a member, with package unit
    IDs.

    Inputs: bundle, matter, outbox ID, member rows. Output: tuples in si_intake_mark column order.
    Effects:
    none. Members without a b2:// key or version are left out (counted by the caller as unmarked).
    """
    container_id = bundle["container"]["id"]
    owners: dict[str, list[str]] = {}
    for occ in bundle.get("occurrences", []):
        if occ.get("package_id"):
            owners.setdefault(occ.get("path") or "", []).append(
                package_unit_id(matter, occ["package_id"])
            )
    out = []
    for m in members:
        if not (m["bucket"] and m["key"] and m["b2_version"]):
            continue
        out.append(
            (
                m["bucket"],
                m["key"],
                m["b2_version"],
                container_id,
                json.dumps(sorted(set(owners.get(m["path"], [])))),
                m["destination"],
                outbox_id,
                matter,
            )
        )
    return out


def sql_text(value: str) -> str:
    """Quote a value as a PostgreSQL string literal (standard_conforming_strings): double every
    quote."""
    if "\x00" in value:
        raise refuse("A key or ID contains a NUL character")
    return "'" + value.replace("'", "''") + "'"


def attach_mark_database(con) -> None:
    """Connect the existing DuckDB PostgreSQL extension to the Superindex mark."""
    import duckdb

    con.execute("INSTALL postgres")
    con.execute("LOAD postgres")
    try:
        con.execute("ATTACH " + sql_text(mark_dsn()) + " AS si_pg (TYPE postgres)")
    except duckdb.Error:
        raise ApplicationError(
            "Could not attach casebible for the Intake mark; check INTAKE_SI_MARK_DSN and role"
        ) from None


def upsert_sql(rows: list[tuple]) -> str:
    """Build one INSERT … ON CONFLICT statement for si.si_intake_mark from mark_rows tuples.

    Inputs: up to BATCH tuples. Output: SQL text with every value quoted by sql_text. Effects: none.
    """
    values = ",\n".join(
        "("
        + ",".join(
            [
                *(sql_text(str(v)) for v in row[:4]),
                sql_text(row[4]) + "::jsonb",
                *(sql_text(str(v)) for v in row[5:]),
            ]
        )
        + ")"
        for row in rows
    )
    return (
        "INSERT INTO si.si_intake_mark (bucket, key, version_id, container_id, unit_ids, "
        "destination, "
        "outbox_id, matter_id) VALUES\n"
        + values
        + "\nON CONFLICT (bucket, key, version_id) DO UPDATE SET "
        "unit_ids = EXCLUDED.unit_ids "
        "WHERE si_intake_mark.container_id = EXCLUDED.container_id "
        "AND si_intake_mark.matter_id = EXCLUDED.matter_id "
        "AND si_intake_mark.outbox_id = EXCLUDED.outbox_id "
        "AND si_intake_mark.destination = EXCLUDED.destination"
    )


@activity.defn(name="intake_accept_superindex_mark_activity")
async def accept_superindex_mark(command: dict) -> dict:
    """Mark in the Superindex which B2 copies became which container and package, with their
    destination.

    Inputs: ContainerAcceptCommand. Output: {marked, unmarked, detail}. Effects: upserts into
    si.si_intake_mark on casebible through DuckDB's postgres extension (the same path the
    Superindex reads
    with), keyed (bucket, key, version_id); idempotent. Leftover duplicate copies get no mark. Pick
    it as
    Accept's first step, before the Case Vault move; it is si's one intake job (plan D1).
    """
    import duckdb

    _, matter, outbox_id, digest, container_id = check_command(command)
    bundle = await read_import(outbox_id, digest, container_id, command.get("bundle_version", ""))
    _, members = move_plan(bundle, matter, outbox_id, digest)
    rows = mark_rows(bundle, matter, outbox_id, members)
    if len(rows) != len(members):
        raise refuse("The mark must cover every member of the container")
    statements = ["DECLARE marked bigint; BEGIN"]
    for start in range(0, len(rows), BATCH):
        page = rows[start : start + BATCH]
        statements.extend(
            (
                upsert_sql(page) + ";",
                "GET DIAGNOSTICS marked = ROW_COUNT;",
                f"IF marked <> {len(page)} THEN",
                "RAISE EXCEPTION 'member already marked by another operation'; END IF;",
            )
        )
    statements.append("END;")
    con = duckdb.connect()
    try:
        attach_mark_database(con)
        # A single PostgreSQL statement rolls back all marks if any member conflicts.
        con.execute("CALL postgres_execute('si_pg', ?)", ["DO " + sql_text(" ".join(statements))])
        beat(len(rows))
    finally:
        con.close()
    return {"marked": len(rows), "unmarked": 0, "detail": f"{len(rows)} copies marked"}


ACTIVITIES = [accept_container_rows, accept_superindex_mark, accept_container_move]
