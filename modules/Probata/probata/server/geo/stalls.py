"""Review GPS gaps between consecutive recorded fixes within one path."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

Reader = Callable[..., Awaitable[Any]]
DEFAULT_MINUTES = 20
PAGE_SIZE = 200
MAX_MINUTES = 1440

LIST_FLAGS = """
RETURN {rows: (SELECT VALUE { after_id: <string> detail.after, before_id: <string> detail.before, note: note }
               FROM review_flag WHERE rule = rule:gps_stall AND record::id(about)[0] = $sha)};
"""

LIST_STALLS = """
RETURN { rows: (
    SELECT <string> id AS id, <string> track AS path, <string> derived.prev AS before_id,
           derived.prev.time_et AS before_et, derived.prev.point AS before_point,
           time_et AS after_et, point AS after_point, time AS after_utc, record::id(id)[2] AS segment, seq,
           derived.gap_prev_s AS gap_s, derived.step_m AS distance_m,
           derived.step_m > fn::place_radius_m() AS resumed_elsewhere
    FROM track_point:[$sha, <datetime> $start]..[$sha, <datetime> $end]
    WHERE track != NONE AND derived.prev.track = track AND derived.gap_prev_s > 0
        AND ($after_utc = NULL OR $after_utc = NONE OR time > <datetime> $after_utc
            OR (time = <datetime> $after_utc
                AND (record::id(id)[2] > $after_segment
                    OR (record::id(id)[2] = $after_segment AND seq > $after_seq))))
        AND (($saved = false AND derived.gap_prev_s >= $minimum)
            OR ($saved = true AND [<string> id, <string> derived.prev] INSIDE $flagged_pairs))
        AND ($elsewhere = false OR derived.step_m > fn::place_radius_m())
    ORDER BY after_utc, segment, seq LIMIT $limit
)};
"""

SAVE_STALL = """
LET $point = type::record('track_point', [$sha, <datetime> $after_utc, $segment, $seq]);
LET $before = $point.derived.prev;
IF $point.track = NONE OR $before.track != $point.track OR <string> $before != $before_id
   OR ($point.derived.gap_prev_s ?? 0) <= 0 {
    RETURN { saved: false };
};
IF !record::exists(rule:gps_stall) {
    UPSERT rule:gps_stall CONTENT {
        value: true, description: 'Owner-requested flag for a gap between two consecutive recorded fixes on one path.'
    };
};
LET $track = $point.track;
LET $flag = type::record('review_flag', ['gps_stall', $point, $before]);
UPSERT $flag MERGE {
    rule: rule:gps_stall, about: $track, note: $note,
    detail: { before: $before, after: $point }
};
IF array::len(SELECT VALUE id FROM flagged WHERE in = $track AND out = $flag) = 0 {
    RELATE $track->flagged->$flag;
};
RETURN { saved: true, note: $flag.note };
"""


class StallFlag(BaseModel):
    """The identity of the two recorded fixes and the operator's annotation."""

    model_config = ConfigDict(extra="forbid")

    after_utc: datetime
    segment: int = Field(ge=0)
    seq: int = Field(ge=0)
    before_id: str = Field(min_length=1, max_length=512)
    note: str = Field(default="", max_length=400)


def register_stall_routes(
    app: FastAPI,
    graph: Reader,
    database: str,
    source_sha: Callable[[str], str],
) -> None:
    """Mount the recorded GPS-gap reader and its existing graph review flags."""

    @app.get("/api/geo/sources/{sha}/stalls", tags=["geo"])
    async def list_stalls(
        sha: str,
        start: datetime = Query(alias="from"),
        end: datetime = Query(alias="to"),
        minutes: int = Query(DEFAULT_MINUTES, ge=1, le=MAX_MINUTES),
        elsewhere: bool = False,
        saved: bool = False,
        after_utc: datetime | None = None,
        after_segment: int | None = Query(None, ge=0),
        after_seq: int | None = Query(None, ge=0),
    ) -> Any:
        """List same-path gaps by resumption time with the raw endpoints and any saved flag."""
        if start.tzinfo is None or end.tzinfo is None or end <= start:
            raise HTTPException(400, "Supply a valid date range with offsets")
        cursor = (after_utc, after_segment, after_seq)
        if any(value is None for value in cursor) and any(value is not None for value in cursor):
            raise HTTPException(400, "Supply all three cursor fields")
        if after_utc is not None and after_utc.tzinfo is None:
            raise HTTPException(400, "Cursor time must include an offset")
        sha = source_sha(sha)
        flags = (await graph(LIST_FLAGS, {"sha": sha}, database))["rows"]
        notes = {(flag["after_id"], flag["before_id"]): flag["note"] for flag in flags}
        result = await graph(
            LIST_STALLS,
            {
                "sha": sha,
                "start": start.astimezone(UTC).isoformat(),
                "end": end.astimezone(UTC).isoformat(),
                "minimum": minutes * 60,
                "elsewhere": elsewhere,
                "saved": saved,
                "after_utc": after_utc.isoformat() if after_utc else None,
                "after_segment": after_segment,
                "after_seq": after_seq,
                "limit": PAGE_SIZE + 1,
                "flagged_pairs": [list(pair) for pair in notes],
            },
            database,
        )
        rows = result["rows"]
        page = rows[:PAGE_SIZE]
        last = page[-1] if len(rows) > PAGE_SIZE else None
        for row in page:
            before_id = row.pop("before_id")
            before_lng, before_lat = row.pop("before_point")["coordinates"]
            after_lng, after_lat = row.pop("after_point")["coordinates"]
            row["before"] = {"id": before_id, "time_et": row.pop("before_et"), "lng": before_lng, "lat": before_lat}
            row["after"] = {"id": row["id"], "time_et": row.pop("after_et"), "lng": after_lng, "lat": after_lat}
            row["note"] = notes.get((row["id"], before_id))
        return {
            "rows": page,
            "next": {key: last[key] for key in ("after_utc", "segment", "seq")} if last else None,
        }

    @app.post("/api/geo/sources/{sha}/stalls/flag", tags=["geo"])
    async def save_stall_flag(sha: str, body: StallFlag) -> Any:
        """Save or update one review flag after rechecking the exact recorded pair."""
        if body.after_utc.tzinfo is None:
            raise HTTPException(400, "GPS time must include an offset")
        result = await graph(
            SAVE_STALL,
            {"sha": source_sha(sha), **body.model_dump(mode="json"), "note": body.note.strip()},
            database,
        )
        if isinstance(result, list):
            result = result[-1]
        if not result.get("saved"):
            raise HTTPException(409, "This GPS gap has changed. Reload the list before saving.")
        return result
