"""Immutable intermediate revisions using the existing hosted platform database.

Native records live in the configured Platform Store. A captured input is a versioned replay
snapshot, not a replacement source/person/task registry. The source adapter must
resolve originals before calling publish; browser bodies cannot register them.
"""

from __future__ import annotations

from contextlib import contextmanager
import json
from typing import Any, Iterator

from server.analysis.intermediate.extraction import fingerprint
from server.analysis.intermediate.validation import validate_bundle
from server.contracts.intermediate import CapturedInputSnapshot, ExternalObject, IntermediateBundle
from server.contracts.intermediate_graph import RevisionRef

# The six intermediate artifact types route to their existing SCHEMAFULL tables
# in analysis/main instead of the legacy SCHEMALESS intermediate tables.
ARTIFACT_TABLES = {
    "conversation_analysis_packet": "conversation_analysis_packet",
    "event_reconciliation": "event_reconciliation",
    "evidence_assessment": "evidence_assessment",
    "issue_analysis": "issue_analysis",
    "investigation_gap": "investigation_gap",
    "change_impact": "change_impact",
}


class IntermediateStore:
    """Bounded atomic writes/readback through an existing platform session."""

    def __init__(self, workspace: Any):
        self.ws = workspace

    def list_publications(self, *, matter_ref: str, container_ref: str, package_ids: set[str]) -> dict[str, Any]:
        """List bounded saved context publications whose packages are still adopted.

        Inputs: server-authorized current container/case and package membership.
        Output: independently verified publications plus an explicit truncation
        flag. Effects: reads only, without schema preparation or latest-version
        substitution. Historical revisions remain separately identifiable.
        """
        schema = self.ws._query("INFO FOR DB;")
        if "intermediate_publication" not in schema.get("tables", {}):
            return {"items": [], "truncated": False, "state": "not_initialized"}
        rows = self.ws._query(
            "SELECT publication_id FROM intermediate_publication "
            "WHERE matter_ref = $matter AND container_ref = $container ORDER BY publication_id LIMIT 101;",
            {"matter": matter_ref, "container": container_ref},
        )
        publications = []
        for row in rows[:100]:
            saved = self.read(row["publication_id"], matter_ref=matter_ref, container_ref=container_ref)
            if set(saved["snapshot"]["package_refs"]) <= package_ids:
                publications.append(saved)
        return {"items": publications, "truncated": len(rows) > 100}

    @contextmanager
    def _write_lock(self) -> Iterator[None]:
        with self.ws._session_lock().writing():
            yield

    def prepare_schema(self) -> None:
        """Define only this additive schema on explicit use; never create a database.

        Inputs: the existing hosted workspace. Output: none. Effects: idempotent
        table/index definitions. No source reads, content writes or startup hook.
        """
        with self._write_lock():
            for table in ARTIFACT_TABLES.values():
                self.ws._query(f"DEFINE TABLE IF NOT EXISTS {table} SCHEMAFULL;")
            for table in ("intermediate_publication", "intermediate_review"):
                self.ws._query(f"DEFINE TABLE IF NOT EXISTS {table} SCHEMALESS;")
                self.ws._query(f"DEFINE INDEX IF NOT EXISTS by_container ON {table} FIELDS container_ref;")
            self.ws._query(
                "DEFINE INDEX IF NOT EXISTS review_sequence ON intermediate_review FIELDS target_key, sequence UNIQUE;"
            )

    def publish(
        self,
        bundle: IntermediateBundle,
        external: list[ExternalObject],
        snapshot: CapturedInputSnapshot,
        *,
        actor: str,
    ) -> dict[str, Any]:
        """Publish independent immutable records and their exact input manifest atomically.

        Inputs must already be resolved from authorized source readers; actor is
        derived by the host. Output is an independently read-back publication.
        Effects: additive native records only. Exact retries return their saved
        result; an identity/content conflict aborts the complete transaction.
        """
        if not actor.strip():
            raise ValueError("A server-resolved actor is required")
        report = validate_bundle(bundle, external, snapshot)
        if not report.valid:
            raise ValueError(
                "Intermediate reference/source validation failed: "
                + "; ".join(f"{x.code}: {x.message}" for x in report.findings[:20])
            )
        for record in bundle.records:
            if record.review_state != "candidate":
                raise ValueError("Extraction publication cannot mint a human review disposition")
        scope = {"matter_ref": snapshot.matter_ref, "container_ref": snapshot.container_ref}
        documents = []
        record_keys: list[str] = []
        input_keys: list[str] = []
        for value, role in [(r, "record") for r in bundle.records] + [(x, "captured_input") for x in external]:
            data = value.model_dump(mode="json")
            ref = (
                data["ref"]
                if role == "captured_input"
                else {"item_id": data["item_id"], "revision_id": data["revision_id"]}
            )
            key = fingerprint({**scope, "ref": ref, "role": role})
            digest = fingerprint(data)
            table = ARTIFACT_TABLES.get(data.get("type"), "intermediate_revision") if role == "record" else "intermediate_revision"
            documents.append(
                {
                    **scope,
                    "storage_key": key,
                    "table": table,
                    "ref": ref,
                    "role": role,
                    "digest": digest,
                    "body": data,
                    "body_json": json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
                }
            )
            (record_keys if role == "record" else input_keys).append(key)
        body = {
            "contract": bundle.contract_version,
            **scope,
            "snapshot": snapshot.model_dump(mode="json"),
            "record_keys": record_keys,
            "input_keys": input_keys,
            "revision_digests": {document["storage_key"]: document["digest"] for document in documents},
            "tables": {document["storage_key"]: document["table"] for document in documents},
            "phase": bundle.phase,
            "intent": bundle.intent,
            "validation": report.model_dump(mode="json"),
        }
        digest = fingerprint(body)
        publication_id = "intermediate_" + digest
        publication = {
            **scope,
            "publication_id": publication_id,
            "digest": digest,
            "body": body,
            "body_json": json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
            "actor": actor,
        }
        self.prepare_schema()
        query = """RETURN {
            LET $prior = SELECT * FROM ONLY $publication_id;
            IF $prior != NONE {
                IF $prior.digest != $publication.digest { THROW 'Intermediate publication conflict'; };
                RETURN $prior;
            };
            FOR $document IN $documents {
                LET $rid = type::record($document.table, $document.storage_key);
                LET $old = SELECT * FROM ONLY $rid;
                IF $old != NONE AND $old.digest != $document.digest {
                    THROW 'Immutable intermediate revision content conflict';
                };
                IF $old = NONE { CREATE $rid CONTENT $document; };
            };
            CREATE $publication_id CONTENT $publication;
            RETURN $publication;
        };"""
        with self._write_lock():
            try:
                self.ws._query(
                    query,
                    {
                        "publication_id": self.ws._rid("intermediate_publication", publication_id),
                        "publication": publication,
                        "documents": documents,
                    },
                )
            except Exception:
                # A lost acknowledgement is resolved only by complete matching readback.
                found = self.ws._read("intermediate_publication", publication_id)
                if not found or found.get("digest") != digest:
                    raise
        return self.read(publication_id, matter_ref=snapshot.matter_ref, container_ref=snapshot.container_ref)

    def read(self, publication_id: str, *, matter_ref: str, container_ref: str) -> dict[str, Any]:
        """Read and verify the full immutable selected revision set after caller authorization.

        Inputs: exact publication ID and server-resolved scope. Output: records,
        captured inputs and snapshot with verified digests. Effects: read only;
        missing, cross-scope or changed data raises rather than falling back.
        """
        if "intermediate_publication" not in self.ws._query("INFO FOR DB;").get("tables", {}):
            raise LookupError("No intermediate publication has been saved in this workspace")
        row = self.ws._read("intermediate_publication", publication_id)
        if not row or (row.get("matter_ref"), row.get("container_ref")) != (matter_ref, container_ref):
            raise LookupError("Intermediate publication not found in the authorized container")
        body = json.loads(row["body_json"]) if isinstance(row.get("body_json"), str) else row["body"]
        if fingerprint(body) != row["digest"]:
            raise ValueError("Intermediate publication manifest changed")
        records: list[dict[str, Any]] = []
        inputs: list[dict[str, Any]] = []
        expected = [(k, "record") for k in body["record_keys"]] + [(k, "captured_input") for k in body["input_keys"]]
        tables = body.get("tables", {})
        by_table: dict[str, list[str]] = {}
        for key, _ in expected:
            by_table.setdefault(tables.get(key, "intermediate_revision"), []).append(key)
        resolved: dict[str, dict[str, Any]] = {}
        for table, keys in by_table.items():
            rows = self.ws._query(
                "SELECT * FROM $revisions;",
                {"revisions": [self.ws._rid(table, key) for key in keys]},
            )
            for value in rows:
                resolved[value["storage_key"]] = value
        for key, expected_role in expected:
            value = resolved.get(key)
            if not value or (value.get("matter_ref"), value.get("container_ref")) != (matter_ref, container_ref):
                raise ValueError("Intermediate publication has a missing or cross-scope revision")
            document = json.loads(value["body_json"]) if isinstance(value.get("body_json"), str) else value["body"]
            if (
                value.get("role") != expected_role
                or fingerprint(document) != value["digest"]
                or value["digest"] != body["revision_digests"].get(key)
            ):
                raise ValueError("Intermediate revision content changed")
            (records if expected_role == "record" else inputs).append(document)
        bundle = IntermediateBundle.model_validate(
            {
                "contract_version": body["contract"],
                "records": records,
                "external_refs": [x["ref"] for x in inputs],
                "phase": body["phase"],
                "intent": body["intent"],
            }
        )
        external = [ExternalObject.model_validate(x) for x in inputs]
        snapshot = CapturedInputSnapshot.model_validate(body["snapshot"])
        report = validate_bundle(bundle, external, snapshot)
        if not report.valid:
            raise ValueError("Intermediate publication no longer validates against its captured inputs")
        return {
            "publication_id": publication_id,
            "digest": row["digest"],
            "bundle": bundle.model_dump(mode="json"),
            "external": inputs,
            "snapshot": snapshot.model_dump(mode="json"),
            "validation": report.model_dump(mode="json"),
            "actor": row["actor"],
        }

    def review(
        self,
        publication_id: str,
        target: RevisionRef,
        *,
        matter_ref: str,
        container_ref: str,
        actor: str,
        request_key: str,
        disposition: str,
        rationale: str,
        expected_review_ref: str | None,
    ) -> dict[str, Any]:
        """Append a revision-pinned source-extraction review without changing the record.

        Inputs: authorized owner actor, exact target/request and expected previous
        review ID. Output: durable review receipt. Effects: append-only overlay;
        source_checked never becomes factual truth, action authority or evidence.
        """
        publication = self.read(publication_id, matter_ref=matter_ref, container_ref=container_ref)
        if target.model_dump() not in [
            {"item_id": x["item_id"], "revision_id": x["revision_id"]} for x in publication["bundle"]["records"]
        ]:
            raise ValueError("Review target is outside the exact publication")
        if (
            disposition not in {"source_checked", "rejected", "needs_review"}
            or not request_key
            or not rationale.strip()
            or not actor
        ):
            raise ValueError("Source review requires a valid disposition, trusted actor, request key and rationale")
        scope = {"matter_ref": matter_ref, "container_ref": container_ref}
        target_key = fingerprint({**scope, "target": target.model_dump()})
        review_id = "review_" + fingerprint({**scope, "actor": actor, "request_key": request_key})
        payload = {
            **scope,
            "review_id": review_id,
            "target_key": target_key,
            "target_ref": target.model_dump(),
            "publication_id": publication_id,
            "actor": actor,
            "disposition": disposition,
            "rationale": rationale,
            "supersedes": expected_review_ref,
            "factual_status": "not_assessed",
        }
        payload["digest"] = fingerprint(payload)
        payload["body_json"] = json.dumps(
            {key: value for key, value in payload.items() if key != "digest"},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        query = """RETURN {
            LET $old = SELECT * FROM ONLY $rid;
            IF $old != NONE {
                IF $old.digest != $review.digest { THROW 'Review request key reused'; };
                RETURN $old;
            };
            LET $last = SELECT * FROM intermediate_review WHERE target_key = $target_key ORDER BY sequence DESC LIMIT 1;
            LET $head = IF array::len($last) = 0 { '' } ELSE { $last[0].review_id };
            IF $head != $expected { THROW 'Review head changed; reopen the current review'; };
            LET $sequence = IF array::len($last) = 0 { 1 } ELSE { $last[0].sequence + 1 };
            CREATE $rid CONTENT object::extend($review, { sequence: $sequence });
            RETURN $review;
        };"""
        with self._write_lock():
            try:
                self.ws._query(
                    query,
                    {
                        "rid": self.ws._rid("intermediate_review", review_id),
                        "review": payload,
                        "target_key": target_key,
                        "expected": expected_review_ref or "",
                    },
                )
            except Exception as error:
                if any(
                    text in str(error)
                    for text in ("Review head changed", "Review request key reused", "review_sequence")
                ):
                    raise ValueError(
                        "Review head changed or request key reused; reopen the current source review"
                    ) from error
                raise
        found = self.ws._read("intermediate_review", review_id)
        if not found or found.get("digest") != payload["digest"]:
            raise ValueError("Source review readback did not match")
        return self._review_body(found)

    @staticmethod
    def _review_body(row: dict) -> dict:
        """Verify exact saved JSON, including nulls the SDK's native projection can omit."""
        payload = (
            json.loads(row["body_json"])
            if isinstance(row.get("body_json"), str)
            else {key: value for key, value in row.items() if key not in {"id", "sequence", "digest"}}
        )
        if fingerprint(payload) != row["digest"]:
            raise ValueError("Source review content changed")
        return {**payload, "sequence": row["sequence"], "digest": row["digest"]}

    def read_reviews(
        self, publication_id: str, target: RevisionRef, *, matter_ref: str, container_ref: str, after_sequence: int = 0
    ) -> dict[str, Any]:
        """Page immutable source reviews for an exact authorized published revision.

        Inputs: saved publication, exact target and sequence cursor. Output: up
        to 100 actor-bound reviews and the next cursor. Effects: reads only.
        Re-extraction cannot erase the target's old decisions or rewrite them
        into a factual/evidence status; every superseded review stays readable.
        """
        if after_sequence < 0:
            raise ValueError("Review cursor must be nonnegative")
        publication = self.read(publication_id, matter_ref=matter_ref, container_ref=container_ref)
        if target.model_dump() not in [
            {"item_id": x["item_id"], "revision_id": x["revision_id"]} for x in publication["bundle"]["records"]
        ]:
            raise ValueError("Review target is outside the exact publication")
        target_key = fingerprint(
            {"matter_ref": matter_ref, "container_ref": container_ref, "target": target.model_dump()}
        )
        rows = self.ws._query(
            "SELECT * FROM intermediate_review WHERE target_key = $target AND sequence > $after ORDER BY sequence LIMIT 101;",
            {"target": target_key, "after": after_sequence},
        )
        rows = [self._review_body(row) for row in rows]
        return {
            "target_ref": target.model_dump(),
            "reviews": rows[:100],
            "next_after_sequence": rows[99]["sequence"] if len(rows) > 100 else None,
            "factual_status": "not_assessed",
            "evidence_promoted": False,
        }
