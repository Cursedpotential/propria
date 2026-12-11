"""Map Container Studio rows to the container/package documents and back, and name their tags.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (created and adopted only; candidate shapes 22:56); shared export
> summary, 2026-11-13_

Owner rulings (2026-11-11): containers are documents in one SurrealDB store, each container a top-level
document; packages are their own records linked to the container and read back nested through it (shape C,
13:11); tags are graph nodes reached by ``tagged`` edges (ruling B, 10:58). CONTAINER-MODEL.md section 1 holds the DDL.

Detectors suggest; Matt selects (22:52-22:55). The ``container`` and ``package`` documents hold only a container Matt
created (``record_kind`` 'working') and a package Matt adopted into it (a committed membership action). The builders
here refuse anything else, and the DDL refuses it again. Detector output stays in the candidate tables (``cs_*``) and
is shaped here as ``candidate_container`` / ``candidate_package``, always named candidates. Differences between a
``cs_package`` row and its adopted package document, on purpose:

- ``package.members`` sits at the top of the package document (the package's files, roles and record pointers live
  inside it); ``payload`` keeps every other detector field. The row a reader gets back has ``payload.members`` again.
- ``package.container`` and ``package.owner`` both link to Matt's created container (REFERENCE ON DELETE REJECT);
  ``candidate_container_id`` keeps the ID of the candidate container the package was found in.
- Processing fields (``extract_scope``, ``brain_processed_at``, ``brain_document_ids``) belong to processing, never to
  detection: no writer here sets them, and the row a reader gets back carries them under ``processing``.

Pure functions; no I/O. ``workspace.SurrealWorkspace`` does the writes and reads.
"""
from __future__ import annotations

import re
from typing import Any

from .locations import (
    DEFAULT_BUCKET as HOME_BUCKET,  # the one bucket declaration (TASK-263); HOME_ROOT as listing
    primary_storage_bucket,
    primary_storage_home_root,
    primary_storage_volume_name,
)
HOME_ROOT = primary_storage_home_root()
CONTAINERS_VOLUME = primary_storage_volume_name()

# The only stage these tables hold (owner, 2026-11-11 22:52-22:55): there is no candidate stage in them.
CREATED_STAGE = "created"
# Fields of the container document that Container Studio owns (written with SET, one by one, never CONTENT).
CONTAINER_FIELDS = ("label", "description", "where_it_is", "provider", "record_kind", "confidence", "export_key", "account_id",
                    "source_label", "indexed_at", "member_count", "membership_revision", "membership_revision_id",
                    "basis_enumeration_id", "payload", "stage", "approved_by", "proposal_id")
# Fields of the package document that detection and membership own. Processing fields are not in this list, so a
# rescan or a membership commit never clears a processing stamp.
PACKAGE_FIELDS = ("container", "members", "kind", "group_key", "description", "representation", "confidence", "selection",
                  "member_count", "message_count", "indexed_at", "payload", "manifest_json", "manifest_yaml", "owner",
                  "package_revision", "accepted_revision_id", "candidate_container_id", "stage", "approved_by",
                  "proposal_id")
# The one approver (owner, 2026-11-11 23:31): nothing is written to these tables until Matt approves it.
APPROVER = "matt"
PROCESSING_FIELDS = ("extract_scope", "brain_processed_at", "brain_document_ids")
# Matt's processing queue mark (processing_queue.py): on the package document only, never copied into a cs_* row.
QUEUE_FIELDS = ("processing_queued_by", "processing_queue_order", "processing_queued_at")
# Who took the mark off when the package's run completed (the system, naming the run), and when.
QUEUE_CLEAR_FIELDS = ("processing_cleared_by_run", "processing_cleared_at", "processing_last_run_id",
                      "processing_last_status", "processing_last_closed_at")
# Package row keys mapped onto document fields under another name, or derived from the record ID.
_ROW_ONLY = {"unit_id", "container_id", "owner_container_id", "id", "processing", "_new"}


class NotCreated(ValueError):
    """A candidate (detector output) was about to be written as a container or a package; it never is."""


def where_it_is(container_id: str, payload: dict | None) -> dict:
    """Where a container lives: its home folder in the one external containers volume, and where it was found.

    Input: container ID and its detector payload. Output: ``{volume, bucket, prefix, found_at}``; ``found_at`` is the
    detector's ``source_identity`` (the scanned folder) when it has one, else None. The home folder is
    ``vault/propria-containers/<Name>__<ctr_id first 12 chars>/`` for a container created with a stored home folder
    (Matt 2026-11-23 08:36), else the legacy ``<ctr_id>/`` (owner, 2026-11-09 18:06); member files stay where they are
    until consolidation. The folder is read from ``payload.home_folder``, never recomputed.
    """
    meta = (payload or {}).get("metadata") or {}
    folder = (payload or {}).get("home_folder") or container_id
    return {"volume": primary_storage_volume_name(), "bucket": primary_storage_bucket(),
            "prefix": f"{primary_storage_home_root()}/{folder}/",
            "found_at": meta.get("source_identity")}


def _present(doc: dict) -> dict:
    """Drop keys whose value is None: an ``option<...>`` field takes NONE (absent), not NULL."""
    return {key: value for key, value in doc.items() if value is not None}


def container_document(row: dict) -> dict:
    """Build the container document fields from the membership head of a container Matt created.

    Input: the ``cs_container`` head (``unit_id`` names the container; ``record_kind`` must be 'working'). Output:
    ``{field: value}`` for CONTAINER_FIELDS, None values dropped. ``label`` is the working label, else the export key,
    else the ID. Raises NotCreated for a candidate container: a detector's row is never written as a container.
    """
    if row.get("record_kind") != "working":
        raise NotCreated(f"{row.get('unit_id')} is a candidate container; only a container Matt created is written")
    cid = row["unit_id"]
    payload = row.get("payload") or {}
    doc = {field: row.get(field) for field in CONTAINER_FIELDS if field not in ("label", "where_it_is")}
    doc["label"] = row.get("label") or row.get("export_key") or payload.get("export_key") or cid
    doc["where_it_is"] = where_it_is(cid, payload)
    doc["stage"] = CREATED_STAGE
    return _present(doc)


def package_document(row: dict, record_factory) -> dict:
    """Build the adopted package's document fields from its ``cs_package`` row as a membership commit leaves it.

    Inputs: the row (``owner_container_id`` and ``accepted_revision_id`` set by the commit) and the SDK RecordID
    factory. Output: ``{field: value}`` for PACKAGE_FIELDS: ``container`` and ``owner`` both link to Matt's created
    container, ``candidate_container_id`` names where it was found (when that differs), ``members`` are lifted out of
    the payload, None values dropped. A package Matt made in his own container has no top-level kind or group key, so
    they are read from its payload. Raises NotCreated for a package Matt has not adopted (a candidate).
    """
    owner = row.get("owner_container_id")
    if not owner or not row.get("accepted_revision_id"):
        raise NotCreated(f"{row.get('unit_id')} is a candidate package; only a package Matt adopted is written")
    payload = dict(row.get("payload") or {})
    members = payload.pop("members", None) or []
    doc = {field: row.get(field) for field in PACKAGE_FIELDS if field not in _ROW_ONLY}
    found_in = row.get("container_id")
    doc.update(container=record_factory("container", owner), members=members, payload=payload,
               candidate_container_id=found_in if found_in and found_in != owner else None,
               kind=row.get("kind") or payload.get("kind") or "unresolved",
               group_key=row.get("group_key") or payload.get("group_key"),
               representation=row.get("representation") or payload.get("representation"),
               confidence=row.get("confidence") or payload.get("confidence"),
               selection=row.get("selection") or payload.get("selection"),
               owner=record_factory("container", owner), stage=CREATED_STAGE)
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
    row = {"unit_id": pid, "container_id": doc.get("candidate_container_id") or record_key(doc.get("container"))}
    for key, value in doc.items():
        if (key in ("id", "container", "members", "payload", "owner", "candidate_container_id", "stage")
                or key in PROCESSING_FIELDS or key in QUEUE_FIELDS
                or key in QUEUE_CLEAR_FIELDS):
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
                  "indexed_at, payload.identity AS identity, payload.stats AS stats, payload.package_format AS package_format, "
                  "array::slice(members, 0, 1) AS first_members, array::len(members) AS members_total, "
                  "extract_scope, brain_processed_at, brain_document_ids, ->tagged->tag.label AS tags, "
                  "candidate_container_id, owner.record_kind AS owner_kind, accepted_revision_id")
# A container Matt created. Reads filter on it so the candidate copies an older build left in ``container`` are never
# answered as containers (owner, 2026-11-11 22:52-22:55).
CREATED = "(record_kind = 'working')"
# A package Matt adopted into a container he created, by a committed membership action. Every read of ``package``
# filters on it, so the old candidate copies there are never answered. Processable (owner, 16:36: "The container has
# to be created. Package has to be adopted.") is the same test: every adopted package may be processed.
ADOPTED = ("(owner != NONE AND owner = container AND owner.record_kind = 'working' "
           "AND accepted_revision_id != NONE)")
PROCESSABLE = ADOPTED


def package_summary(item: dict) -> dict:
    """Shape one ``SUMMARY_SELECT`` result as the package summary the routes return.

    Output: ``{package_id, container_id, owner_container_id, candidate_container_id, kind, group_key,
    representation, confidence, selection, title, platform, format, context_only, record_pointer, source_uri,
    members_total, tags, adopted, processable, processing}``; ``container_id`` is Matt's created container. The record
    pointer and URI are the first member's: for a shared AI-chat export (one package, owner 2026-11-13) the pointer is
    null and the URI is the export; for an older one-conversation package, its record range (``json:/[i]``,
    ``zip:/<member>#json:/[i]``, ``lines:a-b``) and the export it points into.
    """
    identity = item.get("identity") or {}
    first = (item.get("first_members") or [{}])[0] or {}
    adopted = bool(item.get("owner") and item.get("owner_kind") == "working" and item.get("accepted_revision_id")
                   and record_key(item.get("owner")) == record_key(item.get("container")))
    return {"package_id": record_key(item.get("id")), "container_id": record_key(item.get("container")),
            "owner_container_id": record_key(item["owner"]) if item.get("owner") else None,
            "candidate_container_id": item.get("candidate_container_id"),
            "kind": item.get("kind"), "group_key": item.get("group_key"),
            "representation": item.get("representation"), "confidence": item.get("confidence"),
            "selection": item.get("selection"), "title": identity.get("title"), "platform": identity.get("platform"),
            "format": identity.get("format"), "context_only": bool(identity.get("context_only")),
            # The package type: Matt's choice, else the detector's format (one field; 2026-11-21, task searchpkg).
            "package_format": item.get("package_format"),
            "record_pointer": first.get("record_pointer"), "source_uri": first.get("uri"),
            "members_total": item.get("members_total") or 0, "tags": sorted(item.get("tags") or []),
            "adopted": adopted, "processable": adopted,
            "processing": {"extract_scope": item.get("extract_scope"),
                           "brain_processed_at": item.get("brain_processed_at"),
                           "brain_document_ids": item.get("brain_document_ids") or []}}


# Candidates (owner, 2026-11-11 22:52-22:55): read from the candidate tables only and always named candidates.
# A candidate container is a cs_container row a detector wrote (no record_kind; 'working' rows are Matt's heads).
CANDIDATE_CONTAINER = "((record_kind ?? '') != 'working')"
CANDIDATE_CONTAINER_SELECT = ("unit_id, provider, export_key, account_id, confidence, member_count, source_label, "
                              "indexed_at, payload.metadata AS metadata, "
                              "count((SELECT VALUE id FROM cs_package WHERE container_id = $parent.unit_id)) "
                              "AS candidate_package_count")
CANDIDATE_PACKAGE_SELECT = ("unit_id, container_id, kind, group_key, representation, confidence, selection, "
                            "owner_container_id, payload.kind AS payload_kind, payload.identity AS identity, "
                            "payload.stats AS stats, array::slice(payload.members ?? [], 0, 1) AS first_members, "
                            "array::len(payload.members ?? []) AS members_total")


def candidate_container_summary(row: dict) -> dict:
    """Shape one ``CANDIDATE_CONTAINER_SELECT`` row as a candidate container summary.

    Output: ``{candidate_container_id, provider, export_key, account_id, confidence, member_count, source_label,
    indexed_at, found_at, candidate_package_count, tags}``. ``found_at`` is the scanned folder; ``tags`` are what
    the detector's output suggests (not tag nodes: candidates carry no graph tags).
    """
    metadata = row.get("metadata") or {}
    return {"candidate_container_id": row.get("unit_id"), "provider": row.get("provider"),
            "export_key": row.get("export_key"), "account_id": row.get("account_id"),
            "confidence": row.get("confidence"), "member_count": row.get("member_count") or 0,
            "source_label": row.get("source_label"), "indexed_at": row.get("indexed_at"),
            "found_at": metadata.get("source_identity"),
            "candidate_package_count": row.get("candidate_package_count") or 0,
            "tags": container_tags({"provider": row.get("provider"), "payload": {"metadata": metadata}})}


def candidate_package_summary(item: dict) -> dict:
    """Shape one ``CANDIDATE_PACKAGE_SELECT`` row as a candidate package summary.

    Output: ``{candidate_package_id, candidate_container_id, kind, group_key, representation, confidence, selection,
    title, platform, format, context_only, record_pointer, source_uri, members_total, tags, adopted_into}``;
    ``adopted_into`` names Matt's container when he has adopted it, else null.
    """
    identity = item.get("identity") or {}
    first = (item.get("first_members") or [{}])[0] or {}
    kind = item.get("kind") or item.get("payload_kind")
    return {"candidate_package_id": item.get("unit_id"), "candidate_container_id": item.get("container_id"),
            "kind": kind, "group_key": item.get("group_key"), "representation": item.get("representation"),
            "confidence": item.get("confidence"), "selection": item.get("selection"),
            "title": identity.get("title"), "platform": identity.get("platform"), "format": identity.get("format"),
            "context_only": bool(identity.get("context_only")), "record_pointer": first.get("record_pointer"),
            "source_uri": first.get("uri"), "members_total": item.get("members_total") or 0,
            "tags": package_tags({"kind": kind, "payload": {"identity": identity}}),
            "adopted_into": item.get("owner_container_id")}


# Reference coverage is not the same as listing a folder or proving parser completeness.
COVERAGE_FINDING_CODES = (
    "root_index_references_unresolved", "root_index_unreadable", "subpages_unresolved_in_scope",
    "subpage_index_unreadable", "memories_index_coverage", "memories_index_unreadable",
    "takeout_export_index_unresolved", "takeout_index_unreadable", "takeout_zip_uninspected",
)


def candidate_export_coverage(metadata: dict, findings: list[dict], *, catalog_only: bool = False) -> dict:
    """Project stored export-scope detector facts; absence of findings never proves coverage.

    Inputs are from the same scan. Counts only: no account data, paths, or arbitrary detector payloads.
    """
    if catalog_only:
        return {"state": "not_verified", "basis": "catalog_only", "checks": [], "findings": []}

    def count(row, key):
        value = row.get(key)
        return value if type(value) is int and value >= 0 else None

    def counts(row):
        return {key: count(row, key) for key in ("expected_count", "present_count", "unresolved_count",
                                                  "relocated_candidates") if count(row, key) is not None}

    sections = {"root_sections", "chat_history", "snap_history", "memories"}
    checks = [{"section": row["kind"], **counts(row)} for row in (metadata.get("index_summary") or [])
              if isinstance(row, dict) and row.get("kind") in sections][:32]
    takeout_expected = count(metadata, "expected_indexed_entries")
    if takeout_expected and metadata.get("export_index_locations"):
        checks.append({"section": "takeout_index", "expected_count": takeout_expected})
    details = [{"code": row["code"], **counts(row)} for row in findings if row.get("code") in COVERAGE_FINDING_CODES]
    if any(row.get("unresolved_count", 0) > 0 for row in checks + details):
        state = "unresolved"
    elif any(row.get("relocated_candidates", 0) > 0 or row.get("code", "").endswith(("_unreadable", "_uninspected"))
             for row in checks + details):
        state = "limited"
    elif any(row.get("expected_count", 0) > 0 for row in checks):
        state = "checked"
    else:
        state = "not_verified"
    return {"state": state, "basis": "stored_detector_scan", "checks": checks, "findings": details}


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
