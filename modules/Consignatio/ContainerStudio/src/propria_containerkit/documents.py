"""Map Container Studio rows to the container/package documents and back, and name their tags.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11_

Owner rulings (2026-11-11): containers are documents in one SurrealDB store, each container a top-level
document; packages are their own records linked to the container and read back nested through it (shape C,
13:11); tags are graph nodes reached by ``tagged`` edges (ruling B, 10:58), created at container creation.
CONTAINER-MODEL.md section 1 holds the DDL; section 6 Doc-2..Doc-5 the order.

A document holds the same fields the ``cs_container`` / ``cs_package`` row holds today, so the reads that switch to
documents (Doc-4) return what the UI and the membership engine already use. Differences, on purpose:

- ``package.members`` sits at the top of the package document (the package's files, roles and record pointers live
  inside it); ``payload`` keeps every other detector field. The row a reader gets back has ``payload.members`` again.
- ``package.container`` is a record link to the container document (REFERENCE ON DELETE REJECT); ``owner`` links to
  the working container that accepted it, when one has.
- Processing fields (``extract_scope``, ``brain_processed_at``, ``brain_document_ids``) belong to processing, never to
  detection: no writer here sets them, and the row a reader gets back carries them under ``processing``.

Pure functions; no I/O. ``workspace.SurrealWorkspace`` does the writes and reads.
"""
from __future__ import annotations

import re
from typing import Any

HOME_BUCKET = "salem-data"          # same values as listing.HOME_BUCKET / HOME_ROOT (owner, 2026-11-09 18:06-18:12)
HOME_ROOT = "vault/propria-containers"
CONTAINERS_VOLUME = "casevault.placement.vault"

# Stage (owner, 2026-11-11 16:29-16:36): everything a detector or the Doc-2 copy made is a CANDIDATE. A container
# is 'created' only when Matt creates it (record_kind 'working'); a package is 'created' only when Matt has adopted it
# into a created container by a committed membership action (``owner`` set). Candidates stay connected and readable
# on request; every route answers created ones by default. Tags and tag edges derive their stage (DDL, COMPUTED).
STAGES = ("candidate", "created")
# Fields of the container document that Container Studio owns (written with SET, one by one, never CONTENT).
CONTAINER_FIELDS = ("label", "where_it_is", "provider", "record_kind", "confidence", "export_key", "account_id",
                    "source_label", "indexed_at", "member_count", "membership_revision", "membership_revision_id",
                    "basis_enumeration_id", "payload", "stage")
# Fields of the package document that detection and membership own. Processing fields are not in this list, so a
# rescan or a membership commit never clears a processing stamp.
PACKAGE_FIELDS = ("container", "members", "kind", "group_key", "representation", "confidence", "selection",
                  "member_count", "message_count", "indexed_at", "payload", "manifest_json", "manifest_yaml", "owner",
                  "package_revision", "accepted_revision_id", "stage")
PROCESSING_FIELDS = ("extract_scope", "brain_processed_at", "brain_document_ids")
# Package row keys mapped onto document fields under another name, or derived from the record ID.
_ROW_ONLY = {"unit_id", "container_id", "owner_container_id", "id", "processing", "_new"}


def container_stage(row: dict) -> str:
    """'created' for a container Matt created (``record_kind`` 'working'); 'candidate' for anything a detector made."""
    return "created" if row.get("record_kind") == "working" else "candidate"


def package_stage(row: dict) -> str:
    """'created' for a package Matt adopted into a created container (a committed membership action set its owner);
    'candidate' for every detector proposal, including one that was later released from a container."""
    return "created" if row.get("owner_container_id") else "candidate"


def where_it_is(container_id: str, payload: dict | None) -> dict:
    """Where a container lives: its home folder in the one external containers volume, and where it was found.

    Input: container ID and its detector payload. Output: ``{volume, bucket, prefix, found_at}``; ``found_at`` is the
    detector's ``source_identity`` (the scanned folder) when it has one, else None. The home folder is
    ``vault/propria-containers/<ctr_id>/`` (owner, 2026-11-09 18:06); member files stay where they are until consolidation.
    """
    meta = (payload or {}).get("metadata") or {}
    return {"volume": CONTAINERS_VOLUME, "bucket": HOME_BUCKET, "prefix": f"{HOME_ROOT}/{container_id}/",
            "found_at": meta.get("source_identity")}


def _present(doc: dict) -> dict:
    """Drop keys whose value is None: an ``option<...>`` field takes NONE (absent), not NULL."""
    return {key: value for key, value in doc.items() if value is not None}


def container_document(row: dict) -> dict:
    """Build the container document fields from one ``cs_container`` row (detector or working).

    Input: the row (``unit_id`` names the container). Output: ``{field: value}`` for CONTAINER_FIELDS, None values
    dropped. ``label`` is the working label, else the export key, else the ID (the document requires one).
    """
    cid = row["unit_id"]
    payload = row.get("payload") or {}
    doc = {field: row.get(field) for field in CONTAINER_FIELDS if field not in ("label", "where_it_is")}
    doc["label"] = row.get("label") or row.get("export_key") or payload.get("export_key") or cid
    doc["where_it_is"] = where_it_is(cid, payload)
    doc["stage"] = container_stage(row)
    return _present(doc)


def package_document(row: dict, record_factory) -> dict:
    """Build the package document fields from one ``cs_package`` row.

    Inputs: the row and the SDK RecordID factory. Output: ``{field: value}`` for PACKAGE_FIELDS: ``container`` and
    ``owner`` as record links, ``members`` lifted out of the payload, None values dropped. A membership-created
    package row has no top-level kind or group key, so they are read from its payload.
    """
    payload = dict(row.get("payload") or {})
    members = payload.pop("members", None) or []
    doc = {field: row.get(field) for field in PACKAGE_FIELDS if field not in _ROW_ONLY}
    doc.update(container=record_factory("container", row["container_id"]), members=members, payload=payload,
               kind=row.get("kind") or payload.get("kind") or "unresolved",
               group_key=row.get("group_key") or payload.get("group_key"),
               representation=row.get("representation") or payload.get("representation"),
               confidence=row.get("confidence") or payload.get("confidence"),
               selection=row.get("selection") or payload.get("selection"),
               owner=(record_factory("container", row["owner_container_id"])
                      if row.get("owner_container_id") else None),
               stage=package_stage(row))
    return _present(doc)


def record_key(value: Any) -> str:
    """The key of a record ID as a string (``container:ctr_x`` -> ``ctr_x``); a plain string passes through."""
    text = str(value) if value is not None else ""
    key = text.split(":", 1)[1] if ":" in text else text
    return key[1:-1] if len(key) > 1 and key[0] in "`⟨" and key[-1] in "`⟩" else key


def row_from_container(doc: dict) -> dict:
    """Shape a container document as the ``cs_container`` row the readers use (adds ``label``, drops ``packages``)."""
    cid = record_key(doc.get("id"))
    row = {"unit_id": cid, "container_id": cid}
    row.update({key: value for key, value in doc.items() if key not in ("id", "packages", "where_it_is")})
    return row


def row_from_package(doc: dict, *, members: list | None = None) -> dict:
    """Shape a package document as the ``cs_package`` row the readers use.

    Inputs: the document and, for a capped read, the members to put back (default: the document's own). Output: the
    row with ``payload.members`` restored, ``container_id`` / ``owner_container_id`` as plain IDs and the processing
    fields under ``processing``.
    """
    pid = record_key(doc.get("id"))
    payload = dict(doc.get("payload") or {})
    payload["members"] = list(doc.get("members") or []) if members is None else members
    row = {"unit_id": pid, "container_id": record_key(doc.get("container"))}
    for key, value in doc.items():
        if key in ("id", "container", "members", "payload", "owner") or key in PROCESSING_FIELDS:
            continue
        row[key] = value
    if doc.get("owner"):
        row["owner_container_id"] = record_key(doc["owner"])
    row["payload"] = payload
    row["processing"] = {"extract_scope": doc.get("extract_scope"),
                         "brain_processed_at": doc.get("brain_processed_at"),
                         "brain_document_ids": doc.get("brain_document_ids") or []}
    return row


# Package fields a summary read selects: everything but the full member list (the first member is the locator).
SUMMARY_SELECT = ("id, container, owner, kind, group_key, representation, confidence, selection, member_count, "
                  "indexed_at, payload.identity AS identity, payload.stats AS stats, "
                  "array::slice(members, 0, 1) AS first_members, array::len(members) AS members_total, "
                  "extract_scope, brain_processed_at, brain_document_ids, ->tagged->tag.label AS tags, "
                  "stage, owner.stage AS owner_stage, accepted_revision_id")
# Processable (owner, 2026-11-11 16:36): the package's container is created AND Matt adopted the package into it by a
# committed membership action. Candidates never are, nor are packages sitting in a created container un-adopted.
PROCESSABLE = ("(stage = 'created' AND owner != NONE AND owner.stage = 'created' "
               "AND accepted_revision_id != NONE)")


def package_summary(item: dict) -> dict:
    """Shape one ``SUMMARY_SELECT`` result as the package summary the routes return.

    Output: ``{package_id, container_id, owner_container_id, kind, group_key, representation, confidence, selection,
    title, platform, format, context_only, record_pointer, source_uri, members_total, tags, stage, adopted,
    processable, processing}``. The record pointer and URI are the first member's: for an AI conversation, the
    conversation's record range inside its export (``json:/[i]``, ``zip:/<member>#json:/[i]``, ``lines:a-b``) and the export it points into.
    """
    identity = item.get("identity") or {}
    first = (item.get("first_members") or [{}])[0] or {}
    return {"package_id": record_key(item.get("id")), "container_id": record_key(item.get("container")),
            "owner_container_id": record_key(item["owner"]) if item.get("owner") else None,
            "kind": item.get("kind"), "group_key": item.get("group_key"),
            "representation": item.get("representation"), "confidence": item.get("confidence"),
            "selection": item.get("selection"), "title": identity.get("title"), "platform": identity.get("platform"),
            "format": identity.get("format"), "context_only": bool(identity.get("context_only")),
            "record_pointer": first.get("record_pointer"), "source_uri": first.get("uri"),
            "members_total": item.get("members_total") or 0, "tags": sorted(item.get("tags") or []),
            "stage": item.get("stage") or "candidate",
            "adopted": bool(item.get("owner") and item.get("accepted_revision_id")),
            "processable": bool(item.get("stage") == "created" and item.get("owner")
                                and item.get("owner_stage") == "created" and item.get("accepted_revision_id")),
            "processing": {"extract_scope": item.get("extract_scope"),
                           "brain_processed_at": item.get("brain_processed_at"),
                           "brain_document_ids": item.get("brain_document_ids") or []}}


def cs_row(row: dict) -> dict:
    """Return a row fit to write back to a ``cs_*`` table: drops the document-only ``processing`` and ``stage``."""
    return {key: value for key, value in row.items() if key not in ("processing", "stage")}


def slug(text: str) -> str:
    """A tag slug: lower case, runs of anything but letters and digits become one hyphen (``ai_chat`` -> ``ai-chat``)."""
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-") or "unknown"


def container_tags(row: dict) -> list[str]:
    """Tags a container gets at creation: its provider, and for an AI-chat container ``context`` and its platforms.

    Input: a ``cs_container`` row. Output: tag slugs, no duplicates, in a stable order. A working container a person
    created has no provider yet and gets none here (its packages carry their own tags).
    """
    payload = row.get("payload") or {}
    provider = row.get("provider") or payload.get("provider")
    tags = [slug(provider)] if provider else []
    if provider == "ai_chat":
        tags += ["context", *[slug(p) for p in (payload.get("metadata") or {}).get("ai_chat_platforms") or []]]
    return list(dict.fromkeys(tags))


def package_tags(row: dict) -> list[str]:
    """Tags a package gets: an AI conversation is ``ai-chat``, its platform and ``context`` (owner, 2026-11-11).

    Input: a ``cs_package`` row. Output: tag slugs; other package kinds get none yet.
    """
    payload = row.get("payload") or {}
    if (row.get("kind") or payload.get("kind")) != "ai_conversation":
        return []
    platform = (payload.get("identity") or {}).get("platform") or "unknown"
    return list(dict.fromkeys(["ai-chat", slug(platform), "context"]))
