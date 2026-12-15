"""Source-linked user annotations. Recorded GPS rows and place assignments are never edited."""

from collections.abc import Awaitable, Callable
from typing import Any, Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

Reader = Callable[..., Awaitable[Any]]

# Use original IDs, never displayed coordinates or the transient list index. Resolve
# dates in the source database for navigation back to the record from another window.
CHECK = """
RETURN { rows: array::map($targets, |$t| {
    LET $key = IF $t.kind = 'point' THEN [$sha, $t.segment, $t.seq] ELSE [$sha, $t.segment] END;
    LET $r = type::record('geo_' + $t.kind, $key);
    LET $at = IF $t.kind = 'point' THEN $r.time_utc
              ELSE IF $t.kind = 'path' THEN (type::record('geo_path_d', $key).first_point_utc ?? $r.start_utc)
              ELSE $r.start_utc END;
    RETURN { valid: $r.source = type::record('geo_source', $sha), kind: $t.kind,
             id: $t.id, at: IF $at != NONE THEN fn::geo_et($at) END };
}) };
"""

# One review object for the whole set. The existing flagged relation accepts
# tracks, visits and trips only, so never substitute a track for an exact fix.
LIST = """
RETURN { rows: (SELECT detail.entry AS entry, detail.targets AS targets, detail.category AS category,
                detail.label AS label, detail.person AS person, detail.device AS device,
                detail.evidence AS evidence, note, raised_at FROM review_flag
                WHERE rule = rule:gps_annotation AND about = type::record('export', $sha)
                ORDER BY raised_at DESC) };
"""

SAVE = """
RETURN {
    LET $about = type::record('export', $sha);
    IF !record::exists($about) { RETURN { saved: false }; };
    IF !record::exists(rule:gps_annotation) {
        UPSERT rule:gps_annotation CONTENT {
            value: true, description: 'User note or flag on exact GPS source records.'
        };
    };
    LET $id = type::record('review_flag', ['gps_annotation', $sha, $entry]);
    IF !record::exists($id) {
        CREATE $id CONTENT {
            rule: rule:gps_annotation, about: $about, note: $note,
            detail: { entry: $entry, targets: $targets, category: $category, label: $label,
                      person: $person, device: $device, evidence: $evidence }
        };
    };
    RETURN { saved: $id.about = $about AND $id.detail.targets = $targets AND $id.note = $note
        AND $id.detail.person = $person AND $id.detail.device = $device AND $id.detail.evidence = $evidence
        AND $id.detail.category = $category AND $id.detail.label = $label, raised_at: $id.raised_at };
};
"""


class Annotation(BaseModel):
    """An idempotent user action on an explicit set of original records."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    entry: UUID
    ids: list[str] = Field(min_length=1, max_length=1000)
    category: Literal["Note", "Review", "Needs correction", "POI", "Anomaly", "Concerning place", "Concerning person"]
    person: str = Field(default="", max_length=160)
    device: Literal["", "Device 1", "Device 2"] = ""
    evidence: bool = False
    label: str = Field(default="", max_length=160)
    note: str = Field(default="", max_length=4000)


def register_annotation_routes(
    app: FastAPI, read: Reader, database: str, source_sha: Callable[[str], str], pattern: Any
) -> None:
    """Register export-scoped GPS annotations with the existing Workbench reader and graph."""

    @app.get("/api/geo/sources/{sha}/annotations", tags=["geo"])
    async def annotations(sha: str) -> Any:
        """Return saved notes and exact targets for this export, newest first, without modifying evidence."""
        return (await read(LIST, {"sha": source_sha(sha)}, database=database))["rows"]

    @app.post("/api/geo/sources/{sha}/annotations", tags=["geo"])
    async def annotate(sha: str, body: Annotation) -> Any:
        """Validate the entire selection against its export and create one review_flag in geo2."""
        sha = source_sha(sha)
        if body.category == "Note" and not (body.note or body.label or body.device or body.person or body.evidence):
            raise HTTPException(400, "Enter a label or note, or choose a flag.")
        targets = []
        for record in dict.fromkeys(body.ids):
            match = pattern.fullmatch(record) if len(record) < 256 else None
            if not match or match[2] != sha or (match[1] == "point") != (match[4] is not None):
                raise HTTPException(400, "Select points, paths, visits or activities from this export.")
            if body.device and match[1] != "point":
                raise HTTPException(400, "Select only individual GPS points for a device assignment.")
            targets.append(
                {
                    "id": record,
                    "kind": match[1],
                    "segment": int(match[3]),
                    "seq": int(match[4]) if match[4] is not None else None,
                }
            )
        rows = (await read(CHECK, {"sha": sha, "targets": targets}))["rows"]
        if len(rows) != len(targets) or not all(row.get("valid") and row.get("at") for row in rows):
            raise HTTPException(409, "One or more selected records are unavailable. Nothing was saved.")
        item = {
            "entry": str(body.entry),
            "targets": [{k: r[k] for k in ("id", "kind", "at")} for r in rows],
            "category": body.category,
            "label": body.label,
            "note": body.note,
            "person": body.person,
            "device": body.device,
            "evidence": body.evidence,
        }
        result = await read(SAVE, {"sha": sha, **item}, database=database)
        if not result.get("saved"):
            raise HTTPException(409, "Could not confirm this note in the graph. Reload saved notes and try again.")
        return {**item, "raised_at": result["raised_at"]}
