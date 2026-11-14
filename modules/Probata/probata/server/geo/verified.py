"""Owner Verified location registry API; recorded source records and provider claims remain unchanged.

The canonical registry is analysis/geo2, the future consolidated Geo database. Preview is read-only;
commit and undo call one atomic stored function with an export revision and immutable history.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from collections.abc import Awaitable, Callable
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

Reader = Callable[..., Awaitable[Any]]
Point = tuple[float, float]
ID = re.compile(r"""^geo_(visit|activity|point):\[\s*['"]([0-9a-f]{64})['"]\s*,\s*(\d+)(?:\s*,\s*(\d+))?\s*\]$""")
PLACE_ID = re.compile(r"^verified_place:(vpl_[0-9a-f]{32})$")
CHANGE_ID = re.compile(r"^verified_location_change:(chg_[0-9a-f]{32})$")


class StrictModel(BaseModel):
    """Reject unexpected fields at the write boundary."""

    model_config = ConfigDict(extra="forbid")


class Attribution(StrictModel):
    """An explicitly supplied operator identity, never inferred to be the owner."""

    operator: str = Field(min_length=1, max_length=200)
    method: Literal["operator_supplied"] = "operator_supplied"

    @model_validator(mode="after")
    def nonempty(self) -> Attribution:
        """Keep typed attribution visible and reject whitespace-only values."""
        self.operator = self.operator.strip()
        if not self.operator:
            raise ValueError("operator attribution is required")
        return self


class Target(StrictModel):
    """One source occurrence and explicit location endpoint role."""

    kind: Literal["visit", "activity", "point"]
    id: str = Field(min_length=1, max_length=1024)
    role: Literal["location", "start", "end"]

    @model_validator(mode="after")
    def endpoint_role(self) -> Target:
        """Visits and fixes have one location; activities require an explicit start or end."""
        if self.kind in ("visit", "point") and self.role != "location":
            raise ValueError("visit and point roles must be location")
        if self.kind == "activity" and self.role not in ("start", "end"):
            raise ValueError("activity role must be start or end")
        return self


class RecordedOrigin(StrictModel):
    """An explicit real visit whose recorded identity should share a canonical grouping key."""

    source_sha: str
    kind: Literal["visit"]
    id: str


class PlaceChoice(StrictModel):
    """An existing owner place revision or a draft owner-created named place."""

    place_id: str | None = None
    place_revision: int | None = Field(default=None, ge=1)
    label: str | None = Field(default=None, max_length=500)
    address: str | None = Field(default=None, max_length=2000)
    point: Point | None = None
    recorded_origin: RecordedOrigin | None = None

    @model_validator(mode="after")
    def exact_choice(self) -> PlaceChoice:
        """Require a pinned existing place or a named WGS84 point; never infer a nearby identity."""
        if self.place_id:
            if not PLACE_ID.fullmatch(self.place_id) or self.place_revision is None:
                raise ValueError("existing place requires its actual place_id and place_revision")
            if self.label is not None or self.point is not None or self.address is not None:
                raise ValueError("an existing place uses its pinned revision; omit draft label/address/point")
        else:
            self.label = (self.label or "").strip()
            if not self.label or self.point is None:
                raise ValueError("a new owner place requires a name and explicit [longitude, latitude]")
        if self.point is not None:
            lng, lat = self.point
            if not all(math.isfinite(x) for x in self.point) or not -180 <= lng <= 180 or not -90 <= lat <= 90:
                raise ValueError("point must be finite WGS84 [longitude, latitude]")
        return self


class PreviewRequest(StrictModel):
    """Explicit assignments to preview before any write."""

    targets: list[Target] = Field(min_length=1, max_length=1000)
    place: PlaceChoice
    expected_revision: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=4000)
    attribution: Attribution


class UndoPreviewRequest(StrictModel):
    """Preview an append-only undo of one prior change."""

    change_id: str
    expected_revision: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=4000)
    attribution: Attribution


class CommitRequest(StrictModel):
    """Commit exactly the opaque command returned by preview, with optimistic concurrency."""

    preview_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_revision: int = Field(ge=0)
    command: dict[str, Any]


def command_hash(sha: str, expected: int, command: dict[str, Any]) -> str:
    """Hash the exact server-normalized source, revision and preview command."""
    body = {"source_sha": sha, "expected_revision": expected, "command": command}
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    ).hexdigest()


def target_parts(sha: str, target: Target) -> dict[str, Any]:
    """Parse a whitelisted actual original ID into the shared source-occurrence identity."""
    match = ID.fullmatch(target.id)
    if not match or match[1] != target.kind:
        raise HTTPException(400, "target id must be an actual geo record id matching its declared kind")
    if match[2] != sha:
        raise HTTPException(404, "target does not belong to the requested source")
    segment = int(match[3])
    sequence = int(match[4]) if match[4] else None
    if (target.kind == "point") != (sequence is not None):
        raise HTTPException(400, "point ids require a sequence; visits and activities require only a segment")
    key = f"{target.kind}:{segment}" + (f":{sequence}" if sequence is not None else "")
    return {**target.model_dump(), "segment": segment, "sequence": sequence, "occurrence_key": key}


async def load_location_context(
    reader: Reader, graph_db: str, exports: list[str], basis: str = "verified", expected_revision: int | None = None
) -> dict[str, Any]:
    """Load authoritative per-export assignment and exact-origin maps; Recorded never requires the registry.

    Inputs: existing graph reader, graph database, actual export shas, basis and optional expected revision.
    Output: the context consumed by both Geo read adapters. A missing Verified registry returns 503;
    a stale requested revision returns 409. No source occurrence is excluded or marked verified by fallback.
    """
    if basis not in ("recorded", "verified"):
        raise HTTPException(400, "location_basis must be recorded or verified")
    context: dict[str, Any] = {
        "location_basis": basis,
        "verification_revision": None,
        "verification_revisions": {},
        "verified_assignments": {},
        "verified_place_origins": {},
    }
    if basis == "recorded":
        return context
    try:
        result = await reader("RETURN fn::verified_context($xs);", {"xs": exports}, database=graph_db)
    except HTTPException as exc:
        raise HTTPException(
            503,
            "Verified location registry is unavailable; apply the reviewed 026_verified_locations schema to the configured Geo graph database. "
            + str(exc.detail),
        ) from exc
    context.update(result or {})
    # Read projections carry only interpretation fields, never repeated provenance/history payloads.
    place_fields = ("place_id", "place_revision", "label", "address", "point")
    assignment_fields = (*place_fields, "active", "assignment_id", "revision")
    for occurrences in context.get("verified_assignments", {}).values():
        for key, roles in occurrences.items():
            occurrences[key] = {
                role: {field: entry.get(field) for field in assignment_fields} for role, entry in roles.items()
            }
    for maps in context.get("verified_place_origins", {}).values():
        for name, origins in maps.items():
            if name == "occurrences":
                maps[name] = {
                    key: {role: {field: place.get(field) for field in place_fields} for role, place in roles.items()}
                    for key, roles in origins.items()
                }
            else:
                maps[name] = {
                    key: {field: place.get(field) for field in place_fields} for key, place in origins.items()
                }
    if len(exports) == 1:
        current = int(context["verification_revisions"].get(exports[0], 0))
        context["verification_revision"] = current
        if expected_revision is not None and expected_revision != current:
            raise HTTPException(
                409,
                f"Verified location revision changed: requested {expected_revision}, current {current}; reload the applied scope",
            )
    elif expected_revision is not None:
        raise HTTPException(400, "a numeric verification_revision requires one selected export")
    return context


def register_verified_routes(
    app: FastAPI, reader: Reader, detail_reader: Reader, graph_db: str, check_sha: Callable[[str], str]
) -> None:
    """Register owner place/assignment reads, read-only previews and atomic save/undo routes."""

    async def registry(sql: str, params: dict[str, Any]) -> Any:
        """Read or atomically commit through reviewed Geo registry functions, preserving actionable failures."""
        try:
            return await reader(sql, params, database=graph_db)
        except HTTPException as exc:
            message = str(exc.detail)
            if any(
                code in message
                for code in (
                    "verified_revision_conflict",
                    "verified_preview_conflict",
                    "verified_place_revision_conflict",
                    "verified_origin_conflict",
                    "verified_undo_superseded",
                )
            ):
                raise HTTPException(
                    409,
                    "Verified location changed concurrently or conflicts with an existing exact identity; reload and preview again. "
                    + message,
                ) from exc
            raise HTTPException(
                503,
                "Verified location registry is unavailable or rejected the operation; apply/check the reviewed 026_verified_locations schema. "
                + message,
            ) from exc

    async def normalize(sha: str, requested: list[Target]) -> list[dict[str, Any]]:
        """Verify explicit source membership and obtain literal recorded positions for distinct target roles."""
        parsed = list({(x["occurrence_key"], x["role"]): x for x in (target_parts(sha, t) for t in requested)}.values())
        rows = await detail_reader(
            """
            RETURN array::map($targets, |$t| {
                LET $key = IF $t.kind = 'point' THEN [$sha, $t.segment, $t.sequence] ELSE [$sha, $t.segment] END;
                LET $r = type::record('geo_' + $t.kind, $key);
                LET $d = type::record('geo_' + $t.kind + '_d', $key);
                LET $p = IF $t.kind = 'activity' THEN (IF $t.role = 'start' THEN $r.start_location ELSE $r.end_location END) ELSE $r.location END;
                RETURN { id: $r.id, valid: $r.source = type::record('geo_source', $sha),
                    recorded: { label: IF $t.kind = 'activity' THEN (IF $t.role = 'start' THEN $d.start_place_name ELSE $d.end_place_name END) ELSE $d.google_place_name ?? $d.place_name END,
                        address: IF $t.kind = 'activity' THEN (IF $t.role = 'start' THEN $d.start_address ELSE $d.end_address END) ELSE $d.address ?? $d.google_address END,
                        point: $p.coordinates },
                    loc_key: $d.loc_key, google_place_id: $r.place_id, graph_location_key: $d.cell4 };
            });
        """,
            {"sha": sha, "targets": parsed},
        )
        if not isinstance(rows, list) or len(rows) != len(parsed) or any(not r.get("valid") for r in rows):
            raise HTTPException(404, "every target must be an existing record of the requested source")
        return [
            {
                **target,
                "id": row["id"],
                "recorded": {key: row["recorded"].get(key) for key in ("label", "address", "point")},
                "recorded_loc_key": row.get("loc_key"),
                "google_place_id": row.get("google_place_id"),
                "graph_location_key": row.get("graph_location_key"),
            }
            for target, row in zip(parsed, rows)
        ]

    async def state(sha: str) -> dict[str, Any]:
        """Read active source maps and revision, failing explicitly if the registry is unavailable."""
        return await load_location_context(reader, graph_db, [sha])

    async def snapshots(sha: str, targets: list[dict[str, Any]]) -> list[Any]:
        """Read assignment pointers including inactive undo states without dropping target roles."""
        return await registry(
            "RETURN array::map($targets, |$t| type::record('verified_location_assignment', [$x, $t.occurrence_key, $t.role]).payload);",
            {"x": sha, "targets": targets},
        )

    async def preview(
        sha: str, body: PreviewRequest, change_key: str | None = None, place_key: str | None = None
    ) -> dict[str, Any]:
        """Build an immutable read-only command from current source records, exact identities and pinned places."""
        current = await state(sha)
        revision = current["verification_revision"]
        if revision != body.expected_revision:
            raise HTTPException(
                409,
                f"Verified location revision changed: expected {body.expected_revision}, current {revision}; reload and preview again",
            )
        targets = await normalize(sha, body.targets)
        before = await snapshots(sha, targets)
        places = await registry("RETURN fn::verified_places();", {}) or []
        choice = body.place
        place_write = None
        if choice.place_id:
            place = next((p for p in places if p["place_id"] == choice.place_id), None)
            if place is None:
                raise HTTPException(404, "owner-created canonical place does not exist")
            if place["place_revision"] != choice.place_revision:
                raise HTTPException(409, "canonical place revision changed; reload and preview again")
            place = dict(place)
            key = PLACE_ID.fullmatch(choice.place_id)[1]
        else:
            key = place_key or "vpl_" + uuid.uuid4().hex
            if not re.fullmatch(r"vpl_[0-9a-f]{32}", key):
                raise HTTPException(400, "invalid draft canonical place identity")
            place = {
                "place_id": "verified_place:" + key,
                "place_revision": 1,
                "label": choice.label,
                "address": choice.address,
                "point": list(choice.point),
                "recorded_origins": [],
                "provenance": {
                    "origin": "owner_created",
                    "attribution": body.attribution.model_dump(),
                    "reason": body.reason,
                },
            }
            place_write = {"place_key": key, "expected_place_revision": 0, "payload": place}
        origins = []
        origin = None
        if choice.recorded_origin:
            if choice.recorded_origin.source_sha != sha:
                raise HTTPException(
                    400, "bind an exact recorded origin explicitly within that origin's selected export"
                )
            origin_target = Target(kind="visit", id=choice.recorded_origin.id, role="location")
            origin = (await normalize(sha, [origin_target]))[0]
            binding = {
                "source_sha": sha,
                "kind": "visit",
                "id": origin["id"],
                "record_id": origin["id"],
                "recorded_loc_key": origin["recorded_loc_key"],
                "google_place_id": origin["google_place_id"],
                "graph_location_key": origin["graph_location_key"],
            }
            if binding not in place.get("recorded_origins", []):
                old_revision = place["place_revision"] if choice.place_id else 0
                place["place_revision"] = old_revision + 1
                place["recorded_origins"] = [*(place.get("recorded_origins") or []), binding]
                place_write = {"place_key": key, "expected_place_revision": old_revision, "payload": place}
            members = await detail_reader(
                """
                RETURN SELECT of.segment_index AS segment FROM geo_visit_d
                    WHERE source = type::record('geo_source', $sha) AND loc_key = $key;
            """,
                {"sha": sha, "key": binding["recorded_loc_key"]},
            )
            # A rounded graph cell or source Google id can span other recorded groups. Exact occurrence
            # membership is durable in geo2 and never absorbs an unselected neighbouring group.
            canonical_origin = {
                field: place.get(field) for field in ("place_id", "place_revision", "label", "address", "point")
            }
            bindings = [("loc_keys", binding["recorded_loc_key"], canonical_origin)]
            bindings.extend(
                ("occurrences", "visit:" + str(member["segment"]), {"location": canonical_origin}) for member in members
            )
            for map_name, origin_key, after in bindings:
                if not origin_key:
                    continue
                existing = current["verified_place_origins"].get(sha, {}).get(map_name, {}).get(origin_key)
                existing_place = existing.get("location") if existing and map_name == "occurrences" else existing
                if existing_place and existing_place["place_id"] != place["place_id"]:
                    raise HTTPException(
                        409,
                        "this exact recorded identity is already bound to another canonical place; no proximity or address merge is inferred",
                    )
                origins.append({"map_name": map_name, "origin_key": origin_key, "before": existing, "after": after})
        pinned = {k: place.get(k) for k in ("place_id", "place_revision", "label", "address", "point")}
        changes = [
            {"target": target, "before": old, "after": {"active": True, **pinned}}
            for target, old in zip(targets, before)
        ]
        affected = len({t["occurrence_key"] for t in targets})
        group_preview = None
        if any(t["kind"] == "visit" for t in targets) or origin:
            result = await detail_reader(
                """
                RETURN SELECT of AS id, level0, loc_key, of.segment_index AS segment,
                    of.place_id AS google_place_id, cell4 AS graph_location_key
                    FROM geo_visit_d WHERE source = type::record('geo_source', $sha);
            """,
                {"sha": sha},
            )
            # Preview the actual resulting overlay, including existing assignments away from the destination.
            assignments = dict(current["verified_assignments"].get(sha, {}))
            assignments = {key: dict(roles) for key, roles in assignments.items()}
            aliases = {name: dict(values) for name, values in current["verified_place_origins"].get(sha, {}).items()}
            for change in changes:
                target = change["target"]
                assignments.setdefault(target["occurrence_key"], {})[target["role"]] = change["after"]
            for alias in origins:
                aliases.setdefault(alias["map_name"], {})[alias["origin_key"]] = alias["after"]
            combined = verified_members = top_level = nested = 0
            for visit in result:
                assignment = assignments.get("visit:" + str(visit["segment"]), {}).get("location")
                is_verified = bool(assignment and assignment.get("active"))
                group = assignment.get("place_id") if is_verified else None
                if group is None:
                    candidates = [
                        aliases.get("occurrences", {}).get("visit:" + str(visit["segment"]), {}).get("location"),
                        aliases.get("loc_keys", {}).get(visit.get("loc_key")),
                    ]
                    matched_places = {candidate["place_id"] for candidate in candidates if candidate}
                    if len(matched_places) > 1:
                        raise HTTPException(
                            409,
                            "an occurrence matches conflicting explicit recorded origins; resolve that identity conflict before saving",
                        )
                    group = next(iter(matched_places), None) or visit.get("loc_key")
                if group == place["place_id"]:
                    combined += 1
                    verified_members += int(is_verified)
                    top_level += int(visit.get("level0") is True)
                    nested += int(visit.get("level0") is not True)
            group_preview = {
                "scope": "all_visit_occurrences",
                "recorded_destination_occurrences": combined - verified_members,
                "assignment_occurrences": verified_members,
                "combined_occurrences": combined,
                "top_level_visits": top_level,
                "nested_visits": nested,
                "proposed_visit_assignments": len({t["occurrence_key"] for t in targets if t["kind"] == "visit"}),
            }
        command = {
            "operation": "assign",
            "change_key": change_key or "chg_" + uuid.uuid4().hex,
            "source_sha": sha,
            "request": body.model_dump(mode="json"),
            "changes": changes,
            "origins": origins,
            "place_write": place_write,
            "affected_count": affected,
            "reason": body.reason,
            "attribution": body.attribution.model_dump(),
        }
        return {
            "preview_hash": command_hash(sha, revision, command),
            "expected_revision": revision,
            "affected_count": affected,
            "assignment_count": len(changes),
            "targets": targets,
            "place": place,
            "group_preview": group_preview,
            "command": command,
        }

    async def undo_preview(sha: str, body: UndoPreviewRequest, change_key: str | None = None) -> dict[str, Any]:
        """Read the exact prior before values and preview a new restoring change without deleting history."""
        match = CHANGE_ID.fullmatch(body.change_id)
        if not match:
            raise HTTPException(400, "change_id must be an actual verified location change")
        current = await state(sha)
        if current["verification_revision"] != body.expected_revision:
            raise HTTPException(409, "registry revision changed; reload and preview undo again")
        change = await registry("RETURN type::record('verified_location_change', $key).*;", {"key": match[1]})
        if not change or str(change.get("export")) != "export:" + sha:
            # SDK identifiers may quote a hex key; compare through the database instead of textual formatting.
            valid = await registry(
                "RETURN type::record('verified_location_change', $key).export = type::record('export', $x);",
                {"key": match[1], "x": sha},
            )
            if not valid:
                raise HTTPException(404, "change does not belong to the requested export")
        payload = change["payload"]
        changes = [{"target": c["target"], "before": c["after"], "after": c.get("before")} for c in payload["changes"]]
        origins = [
            {
                "map_name": o["map_name"],
                "origin_key": o["origin_key"],
                "before": o.get("after"),
                "after": o.get("before"),
            }
            for o in payload.get("origins") or []
        ]
        command = {
            "operation": "undo",
            "undo_of": body.change_id,
            "change_key": change_key or "chg_" + uuid.uuid4().hex,
            "source_sha": sha,
            "request": body.model_dump(mode="json"),
            "changes": changes,
            "origins": origins,
            "place_write": None,
            "affected_count": len({c["target"]["occurrence_key"] for c in changes}),
            "reason": body.reason,
            "attribution": body.attribution.model_dump(),
        }
        return {
            "preview_hash": command_hash(sha, body.expected_revision, command),
            "expected_revision": body.expected_revision,
            "affected_count": command["affected_count"],
            "assignment_count": len(changes),
            "targets": [c["target"] for c in changes],
            "place": None,
            "group_preview": None,
            "command": command,
        }

    @app.get("/api/geo/sources/{sha}/verified-locations/status", tags=["geo"])
    async def status(sha: str) -> Any:
        """Read the authoritative export registry revision for global basis cache keys.

        Inputs: selected source sha. Output: {revision}. Effects: one registry read, no writes.
        Pick on mount/focus or after a save; record reads also return their registry revision."""
        result = await registry(
            """RETURN {
                LET $ready = fn::verified_context([]);
                RETURN { ready: type::is_object($ready.verified_assignments)
                                  AND type::is_object($ready.verified_place_origins),
                         revision: type::record('verified_location_state', $x).revision ?? 0 };
            };""",
            {"x": check_sha(sha)},
        )
        if not result.get("ready"):
            raise HTTPException(503, "Verified location registry protocol is unavailable; apply the reviewed canonical schema")
        return {"revision": result["revision"]}

    @app.get("/api/geo/verified-places", tags=["geo"])
    async def places() -> Any:
        """List owner-created canonical named places and their current pinned revisions.

        Inputs: none. Output: {places}, including active exact origins and operator attribution.
        Effects: registry reads only. Pick for verified places; provider search stays separate."""
        return {"places": await registry("RETURN fn::verified_places();", {}) or []}

    @app.post("/api/geo/sources/{sha}/verified-locations/record", tags=["geo"])
    async def record(sha: str, target: Target) -> Any:
        """Read one actual occurrence's recorded position, assignment and retained history.

        Inputs: source sha and {kind,id,role}. Output: target, recorded location, assignment, revision and history.
        Effects: source/registry reads only. Pick for the selected-record editor before preview."""
        sha = check_sha(sha)
        resolved = (await normalize(sha, [target]))[0]
        result = await registry(
            "RETURN fn::verified_record($x, $key, $role);",
            {"x": sha, "key": resolved["occurrence_key"], "role": resolved["role"]},
        )
        return {**result, "assignment": result.get("assignment"), "target": resolved, "recorded": resolved["recorded"]}

    @app.post("/api/geo/sources/{sha}/verified-locations/preview", tags=["geo"])
    async def preview_route(sha: str, body: PreviewRequest) -> Any:
        """Preview explicit assignments, exact recorded identity binding and an optional draft place.

        Inputs: explicit targets, pinned/draft place, expected revision, reason and operator attribution.
        Output: normalized targets, resulting-group counts, preview hash and opaque commit command.
        Effects: reads only; creates no place or assignment. Pick before Save, including bulk changes."""
        return await preview(check_sha(sha), body)

    @app.post("/api/geo/sources/{sha}/verified-locations/undo-preview", tags=["geo"])
    async def undo_route(sha: str, body: UndoPreviewRequest) -> Any:
        """Preview a new change restoring previous assignments, including an unassigned state.

        Inputs: change id, expected source revision, reason and operator attribution.
        Output: the same preview envelope used by Save. Effects: reads only; every retained row remains.
        Pick for Undo; commit that exact preview to append the restoring history."""
        return await undo_preview(check_sha(sha), body)

    @app.post("/api/geo/sources/{sha}/verified-locations/commit", tags=["geo"])
    async def commit(sha: str, body: CommitRequest) -> Any:
        """Commit an exact preview and atomically append history under the export revision.

        Inputs: unchanged preview hash, expected revision and opaque server-normalized command.
        Output: change id, new revision and occurrence/role counts. Effects: canonical registry writes only.
        Recorded/provider records remain unchanged. Pick after preview; identical retries return their receipt."""
        sha = check_sha(sha)
        command = body.command
        if command.get("source_sha") != sha or not re.fullmatch(
            r"chg_[0-9a-f]{32}", str(command.get("change_key", ""))
        ):
            raise HTTPException(400, "preview command does not identify the requested export and server change")
        if command_hash(sha, body.expected_revision, command) != body.preview_hash:
            raise HTTPException(409, "preview command changed; preview again before saving")
        existing = await registry(
            """RETURN {
            LET $c = type::record('verified_location_change', $key);
            RETURN { exists: record::exists($c), source_matches: $c.export = type::record('export', $x),
                     hash_matches: $c.command_hash = $hash, receipt: $c.payload.receipt };
        };""",
            {"key": command["change_key"], "x": sha, "hash": body.preview_hash},
        )
        if existing.get("exists"):
            if existing.get("source_matches") and existing.get("hash_matches"):
                return existing["receipt"]
            raise HTTPException(409, "change identity already exists for a different source or command")
        if command.get("operation") == "assign":
            request = PreviewRequest.model_validate(command.get("request"))
            write = command.get("place_write") or {}
            fresh = await preview(sha, request, change_key=command["change_key"], place_key=write.get("place_key"))
        elif command.get("operation") == "undo":
            request = UndoPreviewRequest.model_validate(command.get("request"))
            fresh = await undo_preview(sha, request, change_key=command["change_key"])
        else:
            raise HTTPException(400, "unknown preview operation")
        if fresh["preview_hash"] != body.preview_hash:
            raise HTTPException(409, "source, identity, place or assignment changed after preview; preview again")
        return await registry(
            "RETURN fn::verified_commit($x, $command, $expected, $hash);",
            {"x": sha, "command": fresh["command"], "expected": body.expected_revision, "hash": body.preview_hash},
        )
