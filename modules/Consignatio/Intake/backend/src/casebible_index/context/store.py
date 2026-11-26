"""Store fresh normalized context in SurrealDB, independent of legacy PG tables.

The caller owns a dedicated, already-connected client. Schema installation is
explicit and additive. Original source bytes stay where they were acquired;
PostgreSQL controls, accepted records, and evidence are not touched here.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from surrealdb import RecordID

from .models import ContextBatch, ContextRecord, Generation, SourceVersion

_SCHEMA = """
DEFINE TABLE IF NOT EXISTS context_source SCHEMALESS;
DEFINE TABLE IF NOT EXISTS context_generation SCHEMALESS;
DEFINE TABLE IF NOT EXISTS context_record SCHEMALESS;
DEFINE FIELD IF NOT EXISTS generation_key ON context_record TYPE string;
DEFINE FIELD IF NOT EXISTS ordinal ON context_record TYPE int;
DEFINE INDEX IF NOT EXISTS context_record_ordinal ON context_record
    FIELDS generation_key, ordinal UNIQUE;
"""

_INGEST = """
BEGIN TRANSACTION;
LET $old_source = (SELECT * FROM ONLY $source_id);
IF $old_source != NONE AND $old_source.digest != $source_document.digest {
    THROW 'context_source_conflict';
};
IF $old_source = NONE { CREATE $source_id CONTENT $source_document; };
IF $old_source != NONE AND $old_source.payload_json = NONE {
    UPDATE $source_id SET payload_json = $source_document.payload_json;
};
LET $old_generation = (SELECT * FROM ONLY $generation_id);
IF $old_generation != NONE AND $old_generation.digest != $generation_document.digest {
    THROW 'context_generation_conflict';
};
IF $old_generation = NONE { CREATE $generation_id CONTENT $generation_document; };
IF $old_generation != NONE AND $old_generation.payload_json = NONE {
    UPDATE $generation_id SET payload_json = $generation_document.payload_json;
};
FOR $entry IN $entries {
    -- Read by record ID, which is the generation and ordinal. A WHERE on generation_key and ordinal took
    -- 176 ms per record at ordinal 4,000 (17.6 s per 100) against 0.17 ms by ID, measured live 2026-11-24.
    LET $old = (SELECT * FROM ONLY $entry.rid);
    IF $old != NONE AND $old.digest != $entry.document.digest {
        THROW 'context_record_conflict';
    };
    IF $old = NONE { CREATE $entry.rid CONTENT $entry.document; };
    IF $old != NONE AND $old.payload_json = NONE {
        UPDATE $old.id SET payload_json = $entry.document.payload_json;
    };
};
COMMIT TRANSACTION;
"""


class ContextStoreError(RuntimeError):
    """An actual context database operation failed; never convert it to empty success."""


class ContextConflict(ContextStoreError):
    """Existing immutable source/generation/record identity has different content."""


def _digest(value: object) -> str:
    """Hash canonical JSON for internal identity/idempotency, not evidence custody."""
    body = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(body).hexdigest()


def record_id(generation: str, ordinal: int) -> RecordID:
    """Name one context record by where it sits: its fully scoped generation and ordinal.

    Inputs: the ``generation_key`` (matter, source occurrence, version and generation) and the
    ordinal. Output: a deterministic RecordID. Effects: none. A retry or a crash-restart rewrites
    the same ID, so it never duplicates; the same payload there is a no-op and a different payload
    raises ContextConflict. Two occurrences that share a version and generation ID have different
    generation keys, so each keeps its own records (Codex P1, PR 49). native_id is a field, not
    part of the key.
    """
    return RecordID("context_record", _digest(["record", generation, ordinal]))


def _payload_json(value: object) -> str:
    """Retain canonical JSON including explicit null object properties.

    Inputs: validated source/generation/record. Output: lossless JSON text. Effects:
    none; choose alongside queryable projections because SDK NONE omits object keys.
    """
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def _decode_payload(value: Any) -> Any:
    """Open lossless JSON text or a legacy projection without inferring missing fields.

    Inputs: stored canonical text or prior object. Outputs: decoded payload. Effects:
    none; choose at read boundaries while exact retries supplement old encodings.
    """
    return json.loads(value) if isinstance(value, str) else value


def source_key(matter_id: str, occurrence_id: str, version_id: str) -> str:
    """Derive a collision-resistant occurrence key without conflating equal source bytes."""
    return _digest([matter_id, occurrence_id, version_id])


def generation_key(matter_id: str, occurrence_id: str, version_id: str, generation_id: str) -> str:
    """Scope parser output to exact matter, source occurrence, version and generation."""
    return _digest([matter_id, occurrence_id, version_id, generation_id])


class ContextStore:
    """Use one dedicated Surreal connection for the new intake/context database.

    Inputs: an already-connected SDK client and optional database name. Outputs:
    source-located context and explicit batch acknowledgments. Effects: database
    reads/writes only; no source fetch, schema drop, model call or promotion.
    """

    def __init__(
        self, client: Any, *, database: str = "context", namespace: str = "intake"
    ) -> None:
        if not database.strip() or not namespace.strip():
            raise ValueError("Context namespace and database must be specified")
        self._db = client
        self.database = database
        self.namespace = namespace

    async def initialize_schema(self) -> None:
        """Select the supplied namespace/database and create only missing context schema objects."""
        await self._db.use(self.namespace, self.database)
        await self._query(_SCHEMA)

    async def _query(self, sql: str, variables: dict[str, Any] | None = None) -> list[Any]:
        """Execute parameterized SQL and check every raw statement, including rollback errors."""
        response = await self._db.query_raw(sql, variables or {})
        if not isinstance(response, dict):
            raise ContextStoreError("Invalid context database response")
        if response.get("error"):
            # Keep the database's own message: callers branch on it (for example the schema ledger's
            # "table 'schema_migrations' does not exist" on first setup). SurrealDB error text carries no
            # credentials. Claude Code · Opus 5.5 · 2026-11-16.
            error = response["error"]
            detail = error.get("message") if isinstance(error, dict) else error
            raise ContextStoreError(f"Invalid context database response: {detail}")
        statements = response.get("result")
        if not isinstance(statements, list):
            raise ContextStoreError("Missing context database statement results")
        errors = [str(s.get("result", "")) for s in statements if s.get("status") != "OK"]
        if errors:
            message = " | ".join(errors)
            if "context_" in message and ("conflict" in message or "already contains" in message):
                raise ContextConflict("Immutable context identity conflicts with stored content")
            raise ContextStoreError(message)
        return [s.get("result") for s in statements]

    async def register_source(self, source: SourceVersion) -> str:
        """Retain an original reference before parsing, without accepting facts or copying bytes.

        Inputs: existing occurrence/version metadata. Output: stable source key.
        Effects: one idempotent reference write; no generation, parser or approval gate.
        """
        payload = source.model_dump(mode="json")
        key = source_key(source.matter_id, source.occurrence_id, source.version_id)
        await self._query(
            """
            BEGIN TRANSACTION;
            LET $old = (SELECT * FROM ONLY $record);
            IF $old != NONE AND $old.digest != $document.digest {
                THROW 'context_source_conflict';
            };
            IF $old = NONE { CREATE $record CONTENT $document; };
            IF $old != NONE AND $old.payload_json = NONE {
                UPDATE $record SET payload_json = $document.payload_json;
            };
            COMMIT TRANSACTION;
            """,
            {
                "record": RecordID("context_source", key),
                "document": {
                    "digest": _digest(payload),
                    "payload": payload,
                    "payload_json": _payload_json(payload),
                },
            },
        )
        return key

    async def ingest_batch(self, batch: ContextBatch) -> dict[str, Any]:
        """Atomically retain a batch, allowing exact retries but never overwriting old content.

        The count is submitted records, not newly inserted records or proof a whole
        export was processed. New parser versions require a new generation ID.
        """
        source = batch.source
        skey = source_key(source.matter_id, source.occurrence_id, source.version_id)
        gkey = generation_key(
            source.matter_id,
            source.occurrence_id,
            source.version_id,
            batch.generation.generation_id,
        )
        generation_id = batch.generation.generation_id
        spayload = source.model_dump(mode="json")
        gpayload = batch.generation.model_dump(mode="json")
        entries = []
        for record in batch.records:
            payload = record.model_dump(mode="json")
            entries.append(
                {
                    "rid": record_id(gkey, record.ordinal),
                    "document": {
                        "unit_id": source.unit_id,
                        "version_id": source.version_id,
                        "generation_id": generation_id,
                        "generation_key": gkey,
                        "ordinal": record.ordinal,
                        "digest": _digest(payload),
                        "payload": payload,
                        "payload_json": _payload_json(payload),
                    },
                }
            )
        await self._query(
            _INGEST,
            {
                "source_id": RecordID("context_source", skey),
                "source_document": {
                    "digest": _digest(spayload),
                    "payload": spayload,
                    "payload_json": _payload_json(spayload),
                },
                "generation_id": RecordID("context_generation", gkey),
                "generation_document": {
                    "source_key": skey,
                    "digest": _digest(gpayload),
                    "payload": gpayload,
                    "payload_json": _payload_json(gpayload),
                },
                "entries": entries,
            },
        )
        return {"source_key": skey, "generation_key": gkey, "submitted_count": len(batch.records)}

    async def get_source(
        self, matter_id: str, occurrence_id: str, version_id: str
    ) -> SourceVersion | None:
        """Read one exact source occurrence/version; return None only when truly absent."""
        results = await self._query(
            "SELECT VALUE (payload_json ?? payload) FROM ONLY $record;",
            {
                "record": RecordID(
                    "context_source", source_key(matter_id, occurrence_id, version_id)
                ),
            },
        )
        return (
            SourceVersion.model_validate(_decode_payload(results[0]))
            if results[0] is not None
            else None
        )

    async def list_sources(
        self,
        matter_id: str,
        *,
        after_key: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """List retained source versions for a matter with deterministic bounded pagination.

        Inputs: exact matter scope, optional cursor key and page size. Outputs: source
        versions with their exact occurrence/version locators and next cursor or None.
        Effects: one database read scoped to matter_id; no cross-matter leakage.

        Cursor format: a JSON array of occurrence, version and source key for pagination
        aligned with ORDER BY payload.occurrence_id, payload.version_id, id.
        """
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ValueError("Page size must be an integer from 1 to 200")
        if after_key is not None and not isinstance(after_key, str):
            raise ValueError("Cursor must be a string key or None")

        after_occurrence = after_version = after_id = None
        if after_key is not None:
            try:
                parts = json.loads(after_key)
                if not isinstance(parts, list) or len(parts) != 3:
                    raise ValueError
                if not all(isinstance(value, str) and value for value in parts):
                    raise ValueError
                after_occurrence, after_version, after_id = parts
                if len(after_id) != 64 or any(c not in "0123456789abcdef" for c in after_id):
                    raise ValueError
            except (ValueError, TypeError) as exc:
                raise ValueError("Invalid source cursor") from exc

        # Build WHERE clause for cursor-based pagination aligned with ORDER BY
        where_clause = "payload.matter_id = $matter"
        params: dict[str, Any] = {"matter": matter_id, "limit": limit + 1}

        if after_occurrence is not None:
            # Compare the occurrence/version/key tuple in the same order as the page.
            where_clause += """ AND (
                payload.occurrence_id > $after_occ
                OR (payload.occurrence_id = $after_occ AND payload.version_id > $after_ver)
                OR (payload.occurrence_id = $after_occ
                    AND payload.version_id = $after_ver AND id > $after_id)
            )"""
            params["after_occ"] = after_occurrence
            params["after_ver"] = after_version
            params["after_id"] = RecordID("context_source", after_id)

        results = await self._query(
            f"""
            SELECT id, payload, payload_json, payload.occurrence_id, payload.version_id
            FROM context_source
            WHERE {where_clause}
            ORDER BY payload.occurrence_id, payload.version_id, id
            LIMIT $limit;
        """,
            params,
        )
        rows = results[0]
        items = []
        for row in rows[:limit]:
            source = SourceVersion.model_validate(
                _decode_payload(row.get("payload_json") or row["payload"])
            )
            items.append(
                {
                    "source_key": source_key(
                        source.matter_id, source.occurrence_id, source.version_id
                    ),
                    "source": source.model_dump(mode="json"),
                }
            )
        next_after_key = None
        if len(rows) > limit:
            # Resume after the last returned row, never after the extra lookahead row.
            last = items[-1]
            next_after_key = json.dumps(
                [last["source"]["occurrence_id"], last["source"]["version_id"], last["source_key"]],
                separators=(",", ":"),
            )
        return {"items": items, "next_after_key": next_after_key}

    async def get_generation(
        self, matter_id: str, occurrence_id: str, version_id: str, generation_id: str
    ) -> Generation | None:
        """Read the exact generation metadata without selecting a guessed latest version."""
        results = await self._query(
            "SELECT VALUE (payload_json ?? payload) FROM ONLY $record;",
            {
                "record": RecordID(
                    "context_generation",
                    generation_key(matter_id, occurrence_id, version_id, generation_id),
                ),
            },
        )
        return (
            Generation.model_validate(_decode_payload(results[0]))
            if results[0] is not None
            else None
        )

    async def list_records(
        self,
        matter_id: str,
        occurrence_id: str,
        version_id: str,
        generation_id: str,
        *,
        after_ordinal: int = -1,
        limit: int = 100,
        sbv_directory: bool = False,
        ordinals: tuple[int, ...] = (),
    ) -> dict[str, Any]:
        """Read a bounded page or exact record positions within one generation."""
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("Page size must be an integer from 1 to 500")
        if type(after_ordinal) is not int or after_ordinal < -1:
            raise ValueError("Cursor must be an ordinal or -1")
        generation = generation_key(matter_id, occurrence_id, version_id, generation_id)
        if ordinals:
            rows = (await self._query(
                "SELECT payload, ordinal OMIT payload.native.sbv_record.Raw FROM $ids ORDER BY ordinal;",
                {"ids": [record_id(generation, ordinal) for ordinal in ordinals]},
            ))[0]
            return {"items": self._record_payloads(rows), "next_after_ordinal": None}

        # The directory has no message content, raw XML or attachment bytes.
        fields = """
            ordinal, payload.native_id AS native_id, payload.kind AS kind,
            payload.native.sbv_record.SourcePos AS source_pos,
            payload.native.sbv_record.OccurredAt AS occurred_at,
            payload.native.sbv_record.Participants AS participants,
            payload.native.sbv_record.Metadata.Address AS address,
            payload.native.sbv_record.Metadata.Type AS box,
            payload.native.sbv_record.Metadata.Addrs AS addrs,
            payload.native.sbv_record.Metadata.ContactName AS contact_name,
            payload.native.sbv_record.Metadata.Subject AS subject,
            payload.native.sbv_record.Metadata.thread_title_display AS thread_title,
            payload.native.sbv_record.Metadata.MessengerSource.page_envelope.title_original AS original_title,
            payload.native.sbv_record.Metadata.Parts != NONE AS mms,
            payload.native.sbv_record.Attachments AS attachments
        """ if sbv_directory else "payload, payload_json, ordinal"
        rows = (await self._query(
            f"""
            SELECT {fields} FROM context_record
            WHERE generation_key = $generation AND ordinal > $after
            ORDER BY ordinal LIMIT $limit;
            """,
            {"generation": generation, "after": after_ordinal, "limit": limit + 1},
        ))[0]
        return {
            "items": rows[:limit] if sbv_directory else self._record_payloads(rows[:limit]),
            "next_after_ordinal": rows[limit - 1]["ordinal"] if len(rows) > limit else None,
        }

    @staticmethod
    def _record_payloads(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            ContextRecord.model_validate(
                _decode_payload(row.get("payload_json") or row["payload"])
            ).model_dump(mode="json")
            for row in rows
        ]
