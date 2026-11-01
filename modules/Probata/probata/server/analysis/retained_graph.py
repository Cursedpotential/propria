"""Project pinned retained candidates without resolving identities or adjudicating claims.

Inputs: an already authorized immutable result and explicit lane mapping. Outputs:
bounded projection/read receipts. Effects: configured Neo4j only; never PG or
Surreal. Choose for broad retained context, not the older approval-gated writer.
The caller owns source authorization, collection membership and result opening.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from typing import Any

VERSION = "retained-graph/v3"
FAMILIES = ("people", "places", "organizations", "events", "statements", "relationships")
MAX_BYTES = 4 * 1024 * 1024
MAX_ROWS = 1000


class GraphConflict(ValueError):
    """An immutable graph identity already contains different material."""


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _key(value: Any) -> str:
    return hashlib.sha256(_json(value).encode()).hexdigest()


def _validate_revision(value: Any) -> None:
    """Require the canonical positive int64 decimal wire string; never coerce aliases.

    Input: collection revision. Output: None or ValueError. No I/O; used at pin
    construction and prepared-plan write boundaries, not as actor authorization.
    """
    if (
        not isinstance(value, str)
        or re.fullmatch(r"[1-9][0-9]{0,18}", value) is None
        or int(value) > 9223372036854775807
    ):
        raise ValueError("collection_revision must be a canonical positive int64 decimal string")


def wrap_driver(driver: Any) -> Any:
    """Wrap an owned Neo4j connection using the vendored Semantica implementation.

    Input: already configured driver. Output: Neo4jDriver. No connection or writes;
    choose this composition seam rather than generic CREATE-oriented store helpers.
    """
    from server.vendored.semantica.semantica.graph_store.neo4j_store import Neo4jDriver

    return Neo4jDriver(driver)


@dataclass(frozen=True)
class ResultPin:
    """Bind a result to its authorized collection; no I/O or inferred identities."""

    scope: str
    collection_id: str
    result_ref: str
    result_version: str
    result_sha256: str
    generation: str
    collection_revision: str

    def __post_init__(self) -> None:
        """Validate revision wire shape without inferring collection membership or authority."""
        _validate_revision(self.collection_revision)


@dataclass(frozen=True)
class LaneMapping:
    """Explicit deployment mapping; caller verifies ownership, database and revision."""

    lane: str
    database: str
    extractor: str
    extractor_version: str
    mapping_revision: str


def prepare(pin: ResultPin, raw: bytes, mapping: LaneMapping | None) -> dict:
    """Prepare exact candidate accounting from an immutable bounded result.

    Inputs: verified byte pin and explicit mapping, or None. Output: pure plan,
    including unsupported/unmapped rows. No effects. Pick before graph writing;
    array locators are identities only together with the full immutable pin.
    """
    for value in asdict(pin).values():
        if not isinstance(value, str) or not value or len(value) > 2048:
            raise ValueError("all result and collection pins must be explicit")
    if len(raw) > MAX_BYTES or hashlib.sha256(raw).hexdigest() != pin.result_sha256:
        raise ValueError("result bytes differ from the immutable pin or exceed the bound")
    body = json.loads(raw)
    if not isinstance(body, dict) or not body.get("extractor") or not body.get("extractor_version"):
        raise ValueError("retained extractor attribution missing")
    if mapping is not None:
        if (
            mapping.lane not in ("evidence", "sat-temporal")
            or any(not isinstance(v, str) or not v or len(v) > 300 for v in asdict(mapping).values())
            or mapping.extractor != body["extractor"]
            or mapping.extractor_version != body["extractor_version"]
        ):
            raise ValueError("explicit extractor/lane mapping differs")
    plan_pin = {**asdict(pin), "mapping": asdict(mapping) if mapping else None, "adapter": VERSION}
    batch_id = _key(plan_pin)
    rows = []
    for family in FAMILIES:
        candidates = body.get(family)
        if not isinstance(candidates, list):
            raise ValueError(f"missing candidate family: {family}")
        for ordinal, candidate in enumerate(candidates):
            locator = f"/{family}/{ordinal}"
            identity = _key([plan_pin, locator])
            status, reason = "ready", ""
            if not isinstance(candidate, dict):
                status, reason = "unsupported", "candidate is not an object"
            elif family in ("statements", "relationships"):
                expected = "ctx_statement" if family == "statements" else "ctx_relationship_assertion"
                if candidate.get("record_type") != expected or not candidate.get("source_spans"):
                    status, reason = "unsupported", "missing typed assertion or exact support"
                elif candidate.get("review_state") != "unreviewed":
                    status, reason = "unsupported", "reviewed result requires its owning correction adapter"
                elif family == "relationships" and any(
                    not isinstance(candidate.get(side), dict)
                    or candidate[side].get("record_type") not in ("ctx_entity_mention", "ctx_statement")
                    or not candidate[side].get("source_spans")
                    for side in ("subject", "object")
                ):
                    status, reason = "unsupported", "literal endpoint support missing"
            elif family == "events":
                status, reason = "unsupported", "event projection requires its temporal mapping"
            elif not candidate.get("mentions"):
                status, reason = "unsupported", "entity has no source mentions"
            if status == "ready" and mapping is None:
                status, reason = "unmapped", "no verified extractor-to-lane mapping"
            rows.append(
                {
                    "id": identity,
                    "locator": locator,
                    "family": family,
                    "status": status,
                    "reason": reason,
                    "candidate": candidate,
                }
            )
    if len(rows) > MAX_ROWS:
        raise ValueError("candidate count exceeds bounded projection")
    # Retain extraction coverage and vocabulary independently of projection coverage.
    metadata = {
        k: body[k]
        for k in (
            "extractor",
            "extractor_version",
            "model_id",
            "classification",
            "status",
            "reason",
            "attempts",
            "family_coverage",
            "predicate_vocabulary",
            "ungrounded",
            "outcomes",
        )
        if k in body
    }
    return {"id": batch_id, "pin": plan_pin, "metadata": metadata, "rows": rows}


class RetainedGraph:
    """Bounded Neo4j adapter using the actual vendored Semantica session wrapper.

    Input: Neo4jDriver and explicit LaneMapping. Output: scoped read/write methods.
    No connection, DDL or writes on construction. Deployment must provision the
    unique ContextProjection.id constraint; missing constraint fails before writes.
    """

    def __init__(self, driver: Any, mapping: LaneMapping):
        self.driver, self.mapping = driver, mapping

    def _read(self, query: str, args: dict) -> list[dict]:
        with self.driver.session(database=self.mapping.database) as session:
            return session.read_transaction(lambda tx: [dict(row) for row in tx.run(query, args)])

    def _check_constraint(self) -> None:
        rows = self._read(
            "SHOW CONSTRAINTS YIELD type, labelsOrTypes, properties RETURN type, labelsOrTypes, properties", {}
        )
        if not any(
            r["type"] in ("UNIQUENESS", "NODE_PROPERTY_UNIQUENESS")
            and r["labelsOrTypes"] == ["ContextProjection"]
            and r["properties"] == ["id"]
            for r in rows
        ):
            raise ValueError("ContextProjection.id uniqueness constraint is not provisioned")

    def project(self, plan: dict) -> dict:
        """Store one bounded plan atomically, reconciling retry before any rewrite.

        Inputs: prepare() plan matching this lane. Output: reference/count receipt.
        Effects: MERGE reified candidates and literal endpoints; no factual edges,
        deletes, schema changes or review gate. Unknown commit remains explicit if
        independent readback fails; retry first checks the exact persisted plan.
        """
        _validate_revision(plan["pin"].get("collection_revision"))
        if plan["pin"].get("adapter") != VERSION:
            raise ValueError("unsupported graph adapter version; no migration attempted")
        if plan["pin"]["mapping"] != asdict(self.mapping):
            raise ValueError("plan mapping differs from configured writer")
        if plan["id"] != _key(plan["pin"]) or any(r["id"] != _key([plan["pin"], r["locator"]]) for r in plan["rows"]):
            raise ValueError("projection identities differ from immutable pins")
        payload = _json(plan)
        if len(payload.encode()) > 2 * MAX_BYTES or len(plan["rows"]) > MAX_ROWS:
            raise ValueError("projection exceeds bounded transaction")
        self._check_constraint()
        args = {
            "id": plan["id"],
            "payload": payload,
            "scope": plan["pin"]["scope"],
            "collection": plan["pin"]["collection_id"],
            "lane": self.mapping.lane,
        }
        existing = self._read("MATCH (b:ContextProjection {id:$id}) RETURN b.payload AS payload", args)
        if existing:
            if existing != [{"payload": payload}]:
                raise GraphConflict("stored projection differs; no overwrite attempted")
            return self.verify(plan)

        def write(tx):
            record = tx.run(
                "MERGE (b:ContextProjection {id:$id}) ON CREATE SET b.payload=$payload, "
                "b.scope=$scope, b.collection=$collection, b.lane=$lane RETURN b.payload AS payload",
                args,
            ).single()
            if record["payload"] != payload:
                raise GraphConflict("concurrent immutable projection differs")
            for row in plan["rows"]:
                props = {
                    "id": row["id"],
                    "batch": plan["id"],
                    "family": row["family"],
                    "locator": row["locator"],
                    "status": row["status"],
                    "payload": _json(row),
                }
                tx.run(
                    "MATCH (b:ContextProjection {id:$batch}) "
                    "MERGE (b)-[:HAS_CANDIDATE]->(c:ContextCandidate {id:$id}) "
                    "ON CREATE SET c.family=$family, c.locator=$locator, c.status=$status, c.payload=$payload",
                    props,
                ).consume()
                if row["family"] == "relationships" and row["status"] == "ready":
                    for role in ("subject", "object"):
                        endpoint = row["candidate"][role]
                        tx.run(
                            "MATCH (b:ContextProjection {id:$batch})-[:HAS_CANDIDATE]->(c {id:$id}) "
                            "MERGE (c)-[:HAS_LITERAL_ENDPOINT {role:$role}]->(e:ContextLiteralEndpoint {id:$endpoint_id}) "
                            "ON CREATE SET e.payload=$endpoint, e.resolution='unresolved'",
                            {
                                **props,
                                "role": role,
                                "endpoint_id": _key([row["id"], role]),
                                "endpoint": _json(endpoint),
                            },
                        ).consume()

        try:
            with self.driver.session(database=self.mapping.database) as session:
                session.write_transaction(write)
        except GraphConflict:
            raise
        except Exception:
            # An ambiguous commit must not trigger a blind second write.
            try:
                return self.verify(plan)
            except Exception:
                return {"projection_id": plan["id"], "status": "unknown", "total": len(plan["rows"])}
        return self.verify(plan)

    def verify(self, plan: dict) -> dict:
        """Independently read exact candidates, endpoints and immutable plan.

        Input: prepared plan. Output: counts after exact readback. Effects: reads
        only. Pick after commit or unknown outcome; mismatches never get repaired
        silently and a successful transaction alone is never called verified.
        """
        args = {"id": plan["id"]}
        batches = self._read("MATCH (b:ContextProjection {id:$id}) RETURN b.payload AS payload", args)
        actual = self._read(
            "MATCH (b:ContextProjection {id:$id})-[:HAS_CANDIDATE]->(c) "
            "RETURN c.id AS id, c.locator AS locator, c.family AS family, c.status AS status, c.payload AS payload",
            args,
        )
        expected = [
            {"id": r["id"], "locator": r["locator"], "family": r["family"], "status": r["status"], "payload": _json(r)}
            for r in plan["rows"]
        ]
        if batches != [{"payload": _json(plan)}] or sorted(map(_json, actual)) != sorted(map(_json, expected)):
            raise GraphConflict("projection readback differs or is missing")
        endpoints = self._read(
            "MATCH (b:ContextProjection {id:$id})-[:HAS_CANDIDATE]->(c)-[r:HAS_LITERAL_ENDPOINT]->(e) "
            "RETURN c.id AS candidate, r.role AS role, e.id AS id, e.payload AS payload, e.resolution AS resolution",
            args,
        )
        expected_endpoints = [
            {
                "candidate": row["id"],
                "role": role,
                "id": _key([row["id"], role]),
                "payload": _json(row["candidate"][role]),
                "resolution": "unresolved",
            }
            for row in plan["rows"]
            if row["family"] == "relationships" and row["status"] == "ready"
            for role in ("subject", "object")
        ]
        if sorted(map(_json, endpoints)) != sorted(map(_json, expected_endpoints)):
            raise GraphConflict("literal endpoint readback differs")
        counts = {
            status: sum(r["status"] == status for r in plan["rows"]) for status in ("ready", "unsupported", "unmapped")
        }
        return {
            "projection_id": plan["id"],
            "status": "verified",
            "total": len(plan["rows"]),
            "projected": counts.pop("ready"),
            **counts,
            "lane": self.mapping.lane,
            "generation": plan["pin"]["generation"],
            "result_ref": plan["pin"]["result_ref"],
            **(
                {"collection_revision": plan["pin"]["collection_revision"]}
                if "collection_revision" in plan["pin"]
                else {}
            ),
            "extractor": self.mapping.extractor,
            "extractor_version": self.mapping.extractor_version,
            "mapping_revision": self.mapping.mapping_revision,
            "classification": plan["metadata"]["classification"],
        }

    def page(
        self, pin: ResultPin, projection_id: str, *, after: str = "", limit: int = 25, family: str | None = None
    ) -> dict:
        """Read a scoped keyset page without writes or implicit neighborhood expansion.

        Inputs: authorized result pin, projection and cursor; maximum 100 rows.
        Output: loaded/remaining counts and exact source-bearing candidates.
        Caller authorization precedes this adapter; scope is never browser input.
        """
        if type(limit) is not int or not 1 <= limit <= 100 or family not in (*FAMILIES, None):
            raise ValueError("invalid page bound or candidate family")
        args = {
            "id": projection_id,
            "scope": pin.scope,
            "collection": pin.collection_id,
            "lane": self.mapping.lane,
            "after": after,
            "limit": limit,
            "family": family,
        }
        batch = self._read(
            "MATCH (b:ContextProjection {id:$id, scope:$scope, collection:$collection, lane:$lane}) RETURN b.payload AS payload",
            args,
        )
        if len(batch) != 1 or json.loads(batch[0]["payload"])["pin"] != {
            **asdict(pin),
            "mapping": asdict(self.mapping),
            "adapter": VERSION,
        }:
            raise ValueError("projection does not match the authorized immutable selection")
        committed = json.loads(batch[0]["payload"])
        prefix = (
            "MATCH (b:ContextProjection {id:$id, scope:$scope, collection:$collection, lane:$lane})"
            "-[:HAS_CANDIDATE]->(c) WHERE ($family IS NULL OR c.family=$family) "
        )
        totals = self._read(
            prefix + "RETURN count(c) AS total, count(CASE WHEN c.locator>$after THEN 1 END) AS remaining", args
        )[0]
        rows = self._read(
            prefix + "AND c.locator>$after RETURN c.payload AS payload ORDER BY c.locator LIMIT $limit", args
        )
        items = [json.loads(r["payload"]) for r in rows]
        expected = sorted(
            (r for r in committed["rows"] if family is None or r["family"] == family), key=lambda row: row["locator"]
        )
        remaining = [r for r in expected if r["locator"] > after]
        if items != remaining[:limit] or totals != {"total": len(expected), "remaining": len(remaining)}:
            raise GraphConflict("candidate page differs from the immutable projection")
        return {
            "items": items,
            "total": totals["total"],
            "loaded": len(items),
            "remaining": totals["remaining"] - len(items),
            "next": items[-1]["locator"] if totals["remaining"] > len(items) else None,
            "metadata": committed["metadata"],
            "pin": committed["pin"],
        }

    def inspect(self, pin: ResultPin, projection_id: str, candidate_id: str) -> dict:
        """Read one exact assertion and its two literal endpoints without widening it.

        Inputs: authorized immutable pin and candidate ID. Output: candidate,
        disclosed endpoint closure and support already retained on each object.
        Effects: bounded reads only; no selection, resolution or Surreal materialization.
        """
        self.page(pin, projection_id, limit=1)
        args = {"batch": projection_id, "candidate": candidate_id}
        rows = self._read(
            "MATCH (b:ContextProjection {id:$batch})-[:HAS_CANDIDATE]->(c {id:$candidate}) "
            "RETURN c.payload AS payload, b.payload AS projection LIMIT 2",
            args,
        )
        if len(rows) != 1:
            raise ValueError("exact candidate is absent or ambiguous")
        candidate = json.loads(rows[0]["payload"])
        expected = [r for r in json.loads(rows[0]["projection"])["rows"] if r["id"] == candidate_id]
        if expected != [candidate]:
            raise GraphConflict("inspected candidate differs from immutable projection")
        endpoints = self._read(
            "MATCH (b:ContextProjection {id:$batch})-[:HAS_CANDIDATE]->(c {id:$candidate})"
            "-[r:HAS_LITERAL_ENDPOINT]->(e) RETURN r.role AS role, e.id AS id, "
            "e.payload AS payload, e.resolution AS resolution ORDER BY r.role LIMIT 3",
            args,
        )
        expected_endpoints = (
            [
                {
                    "role": role,
                    "id": _key([candidate_id, role]),
                    "payload": _json(candidate["candidate"][role]),
                    "resolution": "unresolved",
                }
                for role in ("object", "subject")
            ]
            if candidate["family"] == "relationships" and candidate["status"] == "ready"
            else []
        )
        if endpoints != expected_endpoints:
            raise GraphConflict("literal endpoint closure differs from immutable projection")
        return {
            "candidate": candidate,
            "endpoints": [{**e, "payload": json.loads(e["payload"])} for e in endpoints],
            "projection_id": projection_id,
            "lane": self.mapping.lane,
            "selection_state": "not_selected",
        }
