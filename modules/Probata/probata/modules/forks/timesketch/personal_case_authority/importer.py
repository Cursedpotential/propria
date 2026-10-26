"""TS-03/WP-E02: the Timesketch-side half of the PG->Timesketch projector.

Byline: Claude Code · Sonnet 5 · 2026-08-26

The original August implementation was static-only. The October 24 U15 correction
requires explicit flush and actual per-ID stored-payload verification before success.
Its synthetic boundary and pinned-donor tests are not live OpenSearch/PG proof; see
``docs/handoffs/HANDOFF-2026-10-24-U15-importer-readback.md`` for current limits.
The historical schema reference now lives under ``sql/_stale/migrations-retired-20260907/``;
production schema/authorization and workflow integration require independent verification.

Why this file queries PostgreSQL directly (a plain ``psycopg`` connection scoped to the
``timeline_projector`` role — see ``sql/0035_timeline_projection.sql``) instead of importing
``server.timeline``: this package lives inside a completely separate application (the pinned
Timesketch Flask app, its own Python 3 environment and dependency set) from ``server/`` (the
platform's FastAPI/Agno backend). The two are two different deployables; the contract between
them is the PostgreSQL schema + the field shapes in ``authority.py``, not a Python import (see
``server/timeline/models.py``'s docstring for the same boundary stated from the other side).

Writer-fence note (R09): this module is the ONE place, on the Timesketch side, authorized to
call ``OpenSearchDataStore.import_event``/``flush_queued_events`` for personal-case timeline
documents, and the ONE place authorized to INSERT into ``timeline.timeline_projection_receipt``
from outside ``server/timeline``. It must never be imported by an upstream analyzer, importer, or
route — those stay on the disable-not-delete seam WP-E01 already built
(``timesketch/lib/analyzers/__init__.py``'s ``TIMESKETCH_FORK_ENABLE_UPSTREAM_ANALYZERS`` gate),
not this one.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from .authority import (
    AuthorityState,
    SourceLineage,
    TemporalPrecision,
    TemporalValue,
    TimelineProjectionMember,
    VerificationState,
)

# Must match server/timeline/hashing.SERIALIZATION_VERSION's domain-tag discipline: any change to
# how a read-back hash is computed here needs a new, visibly different version string.
IMPORTER_VERSION = "personal-case-timesketch-importer-v2"
MAX_PAGE_PAYLOAD_BYTES = 4 * 1024 * 1024


def _validate_page_byte_ceiling(max_payload_bytes: int) -> None:
    """Validate a caller's page-delivery byte ceiling without I/O or coercion.

    Input is a strict positive integer no larger than 4 MiB; invalid values raise
    ValueError. Use before page reads so invalid budgets cannot reach delivery.
    """
    if type(max_payload_bytes) is not int or not 1 <= max_payload_bytes <= MAX_PAGE_PAYLOAD_BYTES:
        raise ValueError("max_payload_bytes must be an integer from 1 to 4194304")


def check_page_payload_budget(events: list[dict[str, Any]], *, max_payload_bytes: int) -> int:
    """Preflight a complete event array's compact JSON UTF-8 bytes without side effects.

    Inputs are all prepared stored-event dictionaries and a positive ceiling up to
    4 MiB. Returns the exact serialized byte count when within budget; raises
    ValueError on overflow or invalid JSON, without truncating or changing events.
    Includes array punctuation, escaped strings and multibyte Unicode. Choose this
    for bounded page delivery, not legacy full-generation delivery or context intake.
    This bounds projection payload bytes, not the donor's duplicated bulk envelope.
    """
    _validate_page_byte_ceiling(max_payload_bytes)
    encoder = json.JSONEncoder(ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    size = 0
    for chunk in encoder.iterencode(events):
        size += len(chunk.encode("utf-8"))
        if size > max_payload_bytes:
            raise ValueError(f"page payload exceeds max_payload_bytes={max_payload_bytes}")
    return size


def _member_from_pg_row(row: dict[str, Any]) -> TimelineProjectionMember:
    """Build the fixture-shaped ``TimelineProjectionMember`` from one
    ``timeline.timeline_projection_member`` row (as returned by a ``dict``-cursor query against
    the exact column list in ``server/timeline/projector.py``'s ``_MEMBER_COLUMNS``)."""
    return TimelineProjectionMember(
        stable_member_id=row["stable_member_id"],
        authority_state=AuthorityState(row["authority_state"]),
        temporal=TemporalValue(
            precision=TemporalPrecision(row["temporal_precision"]),
            display_at_utc=row["display_at_utc"].astimezone(timezone.utc).isoformat(),
            occurred_at=row["occurred_at"].isoformat() if row["occurred_at"] else None,
            valid_from=row["valid_from"].isoformat() if row["valid_from"] else None,
            valid_to=row["valid_to"].isoformat() if row["valid_to"] else None,
            confidence=row["temporal_confidence"],
        ),
        display_summary=row["display_summary"],
        event_type=row["event_type"],
        lineage=SourceLineage(
            source_system=row["source_system"],
            source_record_id=row["source_record_id"],
            source_version=row["source_record_version"],
        ),
        entity_refs=tuple(row["entity_refs"] or ()),
        verification_state=VerificationState(row["verification_state"]),
        privacy_level=row["privacy_level"],
        privileged=row["privileged"],
        amends_stable_member_id=row["amends_stable_member_id"],
    )


def member_to_opensearch_event(member: TimelineProjectionMember, *, opensearch_doc_id: str) -> dict[str, Any]:
    """The ADR-0060 canonical mapping, applied: ``display_at_utc`` -> ``datetime``,
    ``display_summary`` -> ``message``, ``event_type`` -> ``timestamp_desc``, everything else a
    bounded attribute (never overwriting the defended interval/confidence with a false-precision
    point)."""
    return {
        "datetime": member.temporal.display_at_utc,
        "message": member.display_summary,
        "timestamp_desc": member.event_type,
        "timesketch_label": [],
        # Bounded attributes (ADR-0060 mapping table).
        "pca_stable_member_id": member.stable_member_id,
        "pca_authority_state": member.authority_state.value,
        "pca_amends_stable_member_id": member.amends_stable_member_id,
        "pca_temporal_precision": member.temporal.precision.value,
        "pca_occurred_at": member.temporal.occurred_at,
        "pca_valid_from": member.temporal.valid_from,
        "pca_valid_to": member.temporal.valid_to,
        "pca_temporal_confidence": member.temporal.confidence,
        "pca_entity_refs": list(member.entity_refs),
        "pca_verification_state": member.verification_state.value,
        "pca_privacy_level": member.privacy_level,
        "pca_privileged": member.privileged,
        "pca_source_system": member.lineage.source_system,
        "pca_source_record_id": member.lineage.source_record_id,
        "pca_source_record_version": member.lineage.source_version,
        "pca_projection_generation": member.projection_generation,
        "pca_opensearch_doc_id": opensearch_doc_id,
        "pca_importer_version": IMPORTER_VERSION,
    }


def observed_content_hash(event: dict[str, Any]) -> str:
    """Fingerprint the actual stored source returned by the donor's get_event API.

    Input is the observed JSON payload, excluding the donor-filtered timesketch_label.
    Output is a versioned digest; no I/O occurs. This observation domain is NOT comparable
    to PG member_content_hash. Use payload equality to verify delivery, then retain both
    independent fingerprints in the receipt. Never call this on the outgoing event as proof.
    """
    canonical = json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(f"{IMPORTER_VERSION}:opensearch-observed-v1:{canonical}".encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ImportOutcome:
    stable_member_id: str
    opensearch_doc_id: str
    status: str  # 'succeeded' | 'failed_retryable' | 'failed_terminal'
    observed_hash: Optional[str] = None
    error: Optional[str] = None


@dataclass(frozen=True)
class GenerationPage:
    """One bounded page of an exact sealed generation; no source bodies in workflow history."""

    generation_id: str
    rows: tuple[dict[str, Any], ...]
    next_after: Optional[str]


@dataclass(frozen=True)
class ImportPageOutcome:
    """Reference-sized page progress; advance only when succeeded is true."""

    generation_id: str
    outcomes: tuple[ImportOutcome, ...]
    succeeded: bool
    next_after: Optional[str]
    retry_after: Optional[str]


class TimelineProjector:
    """The real TS-03/WP-E02 projector: PG sealed generation -> OpenSearch documents -> PG receipts.

    ``pg_conn`` is a plain DBAPI (``psycopg``) connection authenticated as the ``timeline_projector``
    role (``sql/0035_timeline_projection.sql``) — SELECT on candidate/membership tables,
    INSERT-only-and-append-only on every projection/receipt table. ``datastore`` is a constructed
    ``timesketch.lib.datastores.opensearch.OpenSearchDataStore`` (this module does not construct
    one itself — Timesketch's own Flask app context owns that lifecycle).
    """

    def __init__(self, pg_conn: Any, datastore: Any, *, index_name: str, timeline_id: Optional[int] = None) -> None:
        self._pg = pg_conn
        self._datastore = datastore
        self._index_name = index_name
        self._timeline_id = timeline_id

    def fetch_sealed_generation(
        self, *, collection_slug: str = "primary", generation_id: Optional[str] = None
    ) -> tuple[str, list[dict[str, Any]]]:
        """Read the latest sealed generation's members straight from PG. Returns
        ``(generation_id, raw_rows)`` — raw dict rows, not yet converted to
        ``TimelineProjectionMember`` (kept separate from ``_member_from_pg_row`` so a caller that
        only needs the generation id/doc ids for a receipt query doesn't pay the conversion cost).

        An explicit generation_id pins retries to that collection's original sealed snapshot;
        omission retains the legacy latest-generation selection. Reads PG only, never seals
        or promotes sources. Use this reader separately from delivery in bounded Activities.
        """
        with self._pg.cursor() as cur:
            pin_clause = " AND g.id = %s" if generation_id is not None else ""
            parameters = (collection_slug, generation_id) if generation_id is not None else (collection_slug,)
            cur.execute(
                "SELECT g.id FROM timeline.timeline_projection_generation g "
                "JOIN timeline.timeline_collection c ON c.id = g.collection_id "
                "WHERE c.slug = %s AND g.status = 'sealed'" + pin_clause + " ORDER BY g.sequence DESC LIMIT 1",
                parameters,
            )
            row = cur.fetchone()
            if row is None:
                raise ValueError(f"no sealed generation for collection={collection_slug!r}")
            generation_id = row[0]

            cur.execute(
                "SELECT stable_member_id, opensearch_doc_id, authority_state, amends_stable_member_id, "
                "display_at_utc, display_summary, event_type, temporal_precision, occurred_at, "
                "valid_from, valid_to, temporal_confidence, entity_refs, verification_state, "
                "privacy_level, privileged, source_system, source_record_id, source_record_version, "
                "member_content_hash "
                "FROM timeline.timeline_projection_member WHERE generation_id = %s",
                (str(generation_id),),
            )
            columns = [c.name for c in cur.description]
            rows = [dict(zip(columns, r)) for r in cur.fetchall()]
        return str(generation_id), rows

    def fetch_generation_page(
        self, *, generation_id: str, collection_slug: str = "primary",
        after: Optional[str] = None, limit: int = 100,
    ) -> GenerationPage:
        """Read at most 500 members from an exact sealed generation using a stable cursor.

        Inputs pin the existing timeline collection/generation, an optional last-seen member
        ID and a 1..500 row limit. Returns rows and the next cursor, or None at exhaustion.
        Reads PG only. Unknown/foreign cursors fail instead of silently skipping members.
        Pick this over the legacy full-generation reader for bounded server Activities; keep
        row payloads inside the Activity and persist only generation/cursor references.
        This schema reader does not establish logical collection or actor authorization.
        """
        if not isinstance(generation_id, str) or not generation_id.strip():
            raise ValueError("an exact generation_id is required")
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer from 1 to 500")
        if after is not None and (not isinstance(after, str) or not after.strip()):
            raise ValueError("after must be a nonempty stable member ID")
        with self._pg.cursor() as cur:
            cur.execute(
                "SELECT g.id FROM timeline.timeline_projection_generation g "
                "JOIN timeline.timeline_collection c ON c.id = g.collection_id "
                "WHERE c.slug = %s AND g.status = 'sealed' AND g.id = %s",
                (collection_slug, generation_id),
            )
            if cur.fetchone() is None:
                raise ValueError("unknown sealed generation for collection")
            if after is not None:
                cur.execute(
                    "SELECT 1 FROM timeline.timeline_projection_member "
                    "WHERE generation_id = %s AND stable_member_id = %s",
                    (generation_id, after),
                )
                if cur.fetchone() is None:
                    raise ValueError("cursor is not a member of the pinned generation")
            cursor_clause = " AND stable_member_id > %s" if after is not None else ""
            parameters = (generation_id, after, limit + 1) if after is not None else (generation_id, limit + 1)
            cur.execute(
                "SELECT stable_member_id, opensearch_doc_id, authority_state, amends_stable_member_id, "
                "display_at_utc, display_summary, event_type, temporal_precision, occurred_at, "
                "valid_from, valid_to, temporal_confidence, entity_refs, verification_state, "
                "privacy_level, privileged, source_system, source_record_id, source_record_version, "
                "member_content_hash FROM timeline.timeline_projection_member WHERE generation_id = %s"
                + cursor_clause + " ORDER BY stable_member_id LIMIT %s",
                parameters,
            )
            columns = [c.name for c in cur.description]
            rows = [dict(zip(columns, row)) for row in cur.fetchall()]
        page = rows[:limit]
        next_after = page[-1]["stable_member_id"] if len(rows) > limit else None
        return GenerationPage(generation_id, tuple(page), next_after)

    def project_and_import_page(
        self, *, generation_id: str, collection_slug: str = "primary",
        after: Optional[str] = None, limit: int = 100,
        max_payload_bytes: int = MAX_PAGE_PAYLOAD_BYTES,
    ) -> ImportPageOutcome:
        """Deliver and verify one pinned page, withholding its next cursor on any failure.

        Inputs match fetch_generation_page. Returns bounded per-member outcomes, a next cursor
        only after full page success, and the original retry cursor on failure. Writes through
        the donor and appends PG receipts. Receipt exceptions propagate, so callers retain the
        input cursor. Pick this for bounded legacy coordination; U01 owns separate Activity
        scheduling. This helper never loops across pages or switches to the latest generation.
        max_payload_bytes caps the complete prepared event array at 4 MiB or a smaller
        positive caller ceiling. Oversize/invalid JSON raises before any queue, flush or
        receipt side effect; no cursor advances. Pin this same explicit ceiling on retries.
        """
        _validate_page_byte_ceiling(max_payload_bytes)
        page = self.fetch_generation_page(
            generation_id=generation_id, collection_slug=collection_slug, after=after, limit=limit
        )
        outcomes = tuple(self._import_rows(generation_id, page.rows, max_payload_bytes=max_payload_bytes))
        succeeded = all(outcome.status == "succeeded" for outcome in outcomes)
        return ImportPageOutcome(
            generation_id, outcomes, succeeded,
            page.next_after if succeeded else None, after if not succeeded else None,
        )

    def verify_event(self, *, doc_id: str, intended: dict[str, Any]) -> tuple[str, Optional[str]]:
        """Read one persisted event and compare its exact projection payload.

        Inputs are a deterministic document ID and its immutable intended event. Returns the
        actual-source fingerprint and optional mismatch code; raises on unreadable envelopes.
        Reads OpenSearch only, without delivery or receipts. Pick this for independent readback
        after delivery, including reconciliation after a lost acknowledgement. Labels are the
        sole excluded field because the pinned donor excludes them from get_event.
        """
        envelope = self._datastore.get_event(self._index_name, doc_id)
        if not isinstance(envelope, dict) or envelope.get("found") is not True:
            raise ValueError("readback_missing")
        if envelope.get("_id") != doc_id or envelope.get("_index") != self._index_name:
            raise ValueError("readback_identity_mismatch")
        actual = envelope.get("_source")
        if not isinstance(actual, dict):
            raise ValueError("readback_invalid_source")
        expected = deepcopy(intended)
        expected.pop("timesketch_label", None)
        if self._timeline_id:
            expected["__ts_timeline_id"] = self._timeline_id
        actual = {key: value for key, value in actual.items() if key != "timesketch_label"}
        # JSON comparison distinguishes booleans from numbers and rejects NaN/Infinity.
        expected_json = json.dumps(expected, sort_keys=True, separators=(",", ":"), allow_nan=False)
        actual_json = json.dumps(actual, sort_keys=True, separators=(",", ":"), allow_nan=False)
        observed = observed_content_hash(actual)
        return observed, None if actual_json == expected_json else "readback_content_mismatch"

    def project_and_import(
        self, *, collection_slug: str = "primary", generation_id: Optional[str] = None
    ) -> list[ImportOutcome]:
        """Deliver a generation and append success only after flushed persisted readback.

        Inputs select a collection and optional exact sealed generation (required for pinned
        workflow retries). Returns per-member outcomes. Side effects enqueue/flush donor writes
        and append PG receipts; receipt failures propagate, never masquerade as delivery success.
        This legacy convenience coordinator does not register an Activity. Generation building,
        delivery and verify_event remain distinct concerns for the owning workflow integrator.
        Failed flushes fail all queued members conservatively, even if some writes landed.
        """
        generation_id, rows = self.fetch_sealed_generation(
            collection_slug=collection_slug, generation_id=generation_id
        )
        return self._import_rows(generation_id, rows)

    def _import_rows(
        self, generation_id: str, rows: list[dict[str, Any]] | tuple[dict[str, Any], ...],
        *, max_payload_bytes: Optional[int] = None,
    ) -> list[ImportOutcome]:
        """Deliver trusted generation rows and append verified observations.

        Inputs come from the generation readers, not caller-supplied API payloads. Returns
        member outcomes; queues/flushed writes and PG receipts are the only side effects.
        Shared implementation for full-generation compatibility and bounded page delivery.
        An explicit page byte ceiling preflights all prepared stored-event payloads before
        delivery. None preserves legacy full-generation behavior.
        """
        prepared: list[tuple[dict[str, Any], dict[str, Any]]] = []
        # Complete pure preparation before the first side effect.
        for row in rows:
            member = _member_from_pg_row(row)
            event = member_to_opensearch_event(member, opensearch_doc_id=row["opensearch_doc_id"])
            event["pca_projection_generation"] = generation_id
            prepared.append((row, event))

        if max_payload_bytes is not None:
            # Account for membership that the donor inserts into the stored payload.
            payloads = [
                {**event, "__ts_timeline_id": self._timeline_id} if self._timeline_id else event
                for _, event in prepared
            ]
            check_page_payload_budget(payloads, max_payload_bytes=max_payload_bytes)

        # The pinned donor can auto-flush inside import_event and discard that return value.
        # Its error container is the retained failure observation for those calls, including
        # when the final explicit flush returns {} because the auto-flush emptied the queue.
        # The caller must supply a dedicated datastore instance for this delivery batch.
        prior_errors = deepcopy(getattr(self._datastore, "_error_container", {}))
        failures: dict[str, str] = {}
        queued: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for row, event in prepared:
            doc_id = row["opensearch_doc_id"]
            try:
                self._datastore.import_event(
                    self._index_name, event=deepcopy(event), event_id=doc_id,
                    timeline_id=self._timeline_id, create_if_missing=True,
                )
            except Exception as exc:
                failures[doc_id] = f"enqueue_failed:{type(exc).__name__}"
            else:
                queued.append((row, event))

        if prepared:
            try:
                flush = self._datastore.flush_queued_events()
                if not isinstance(flush, dict) or flush.get("errors_in_upload") or flush.get("errors"):
                    raise RuntimeError("flush_reported_failure")
                if getattr(self._datastore, "_error_container", {}) != prior_errors:
                    raise RuntimeError("automatic_flush_reported_failure")
            except Exception as exc:
                for row, _ in queued:
                    failures[row["opensearch_doc_id"]] = f"flush_failed:{type(exc).__name__}"

        outcomes: list[ImportOutcome] = []
        for row, event in prepared:
            doc_id = row["opensearch_doc_id"]
            error = failures.get(doc_id)
            observed = None
            if error is None:
                try:
                    observed, error = self.verify_event(doc_id=doc_id, intended=event)
                except Exception as exc:
                    error = f"readback_failed:{type(exc).__name__}"
            status = "failed_retryable" if error else "succeeded"
            self._record_receipt(
                generation_id=generation_id,
                doc_id=doc_id,
                stable_member_id=row["stable_member_id"],
                status=status,
                observed_hash=observed,
                expected_hash=row["member_content_hash"],
                error=error,
            )
            outcomes.append(
                ImportOutcome(
                    stable_member_id=row["stable_member_id"], opensearch_doc_id=doc_id,
                    status=status, observed_hash=observed, error=error,
                )
            )
        return outcomes

    def _record_receipt(
        self,
        *,
        generation_id: str,
        doc_id: str,
        stable_member_id: str,
        status: str,
        observed_hash: Optional[str] = None,
        expected_hash: Optional[str] = None,
        error: Optional[str] = None,
    ) -> None:
        """Append and commit one PG observation receipt without changing source members.

        Inputs are generation/member identity, status and separate PG-intent/OS-observation
        hashes. No output. Database failures propagate to the caller for retry/reconciliation;
        this method does not attest OpenSearch content itself. Use verify_event first.
        """
        with self._pg.cursor() as cur:
            cur.execute(
                "SELECT id FROM timeline.timeline_projection_member WHERE generation_id = %s AND stable_member_id = %s",
                (generation_id, stable_member_id),
            )
            member_row = cur.fetchone()
            member_id = member_row[0] if member_row else None

            cur.execute(
                "INSERT INTO timeline.timeline_projection_receipt "
                "(generation_id, member_id, sink, idempotency_key, status, "
                " expected_content_hash, observed_content_hash, opensearch_doc_id, opensearch_index, "
                " error_digest, started_at, finished_at, observed_at) "
                "VALUES (%s, %s, 'timesketch_opensearch', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    generation_id,
                    member_id,
                    f"import:{generation_id}:{doc_id}:{IMPORTER_VERSION}",
                    status,
                    expected_hash,
                    observed_hash,
                    doc_id,
                    self._index_name,
                    (error[:2000] if error else None),
                    datetime.now(timezone.utc),
                    datetime.now(timezone.utc),
                    datetime.now(timezone.utc) if observed_hash else None,
                ),
            )
        self._pg.commit()
