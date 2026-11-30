"""Write the device time zone, its offset at each message, and discovered_at onto the selected thread's messages.

Byline: Claude Code · Opus 5.5 · 2026-11-30 (Stele TASK-21; owner 14:00 "Then fix it").

The zone is the P1 proposal's own rule (``modules/engine/packageprocess/sms_metadata.go``): compare each message's
native epoch date with the readable date the backup wrote; when every compared message matches Eastern time, the zone
is ``America/New_York``. The offset on each message is that zone's UTC offset at the message's own instant, in minutes.
``discovered_at`` is the P1 ``discovered_at`` range start: the earliest native message date of the backup.
Nothing is written when no message can be compared, or when the readable dates do not establish one zone.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

ZONE = "America/New_York"
_LAYOUTS = ("%B %d, %Y %I:%M:%S %p", "%b %d, %Y %I:%M:%S %p")

_RAW = (
    "SELECT message, date, readable_date FROM {table} WHERE device = $device AND conversation_key = $conversation "
    "AND message != NONE;"
)
_APPLY = """
BEGIN TRANSACTION;
UPDATE $source SET device_timezone = $zone, tz_source = $tz_source, discovered_at = $discovered RETURN NONE;
FOR $u IN $updates {
    UPDATE $u.id SET tz_offset_min = $u.offset, tz_source = $tz_source, discovered_at = $discovered RETURN NONE;
};
COMMIT TRANSACTION;
"""


def _eastern_check(date_ms: str | None, readable: str | None, zone: ZoneInfo) -> tuple[int, bool] | None:
    """(offset minutes at the instant, whether the readable date states Eastern time) or None when not comparable."""
    try:
        instant = datetime.fromtimestamp(int(str(date_ms).strip()) / 1000, tz=UTC)
    except (TypeError, ValueError, OverflowError, OSError):
        return None
    local = instant.astimezone(zone)
    offset = int(local.utcoffset().total_seconds() // 60)  # type: ignore[union-attr]
    text = (readable or "").strip()
    wall, label = (text.rsplit(" ", 1) + [""])[:2] if text else ("", "")
    for layout in _LAYOUTS:
        try:
            civil = datetime.strptime(wall, layout)
        except ValueError:
            continue
        stated = int((civil - instant.replace(tzinfo=None, microsecond=0)).total_seconds() // 60)
        return offset, bool(label) and stated == offset and label == local.tzname()
    return None


async def apply_time_zone(db: Any, selection: Any, source_digest: str) -> dict[str, Any]:
    """Fill tz_offset_min, tz_source and discovered_at on the thread's messages and the zone on its source file."""
    from server.temporal.package_selected_messages import _decision_params, analysis_query

    params = _decision_params(selection)
    variables = {"device": params["device"], "conversation": selection.conversation}
    zone = ZoneInfo(ZONE)
    offsets: dict[Any, int] = {}
    compared = matched = 0
    first: datetime | None = None
    for table in ("sms_backup_sms", "sms_backup_mms"):
        for row in (await analysis_query(db, _RAW.format(table=table), variables))[0] or []:
            checked = _eastern_check(row.get("date"), row.get("readable_date"), zone)
            if checked is None:
                continue
            compared += 1
            matched += checked[1]
            offsets[row["message"]] = checked[0]
            moment = datetime.fromtimestamp(int(row["date"]) / 1000, tz=UTC)
            first = moment if first is None or moment < first else first
    if not compared or matched != compared or first is None:
        return {"zone": None, "compared": compared, "matched": matched, "updated": 0}
    tz_source = (f"The visible dates match Eastern time on {matched} of {compared} dated messages compared "
                 f"(the readable date and the native epoch date agree with {ZONE}). "
                 "The XML does not name a device time-zone setting.")
    common = {"source": params_source(source_digest), "zone": ZONE, "tz_source": tz_source, "discovered": first}
    updates = [{"id": key, "offset": value} for key, value in offsets.items()]
    await analysis_query(db, _APPLY, common | {"updates": updates})
    return {"zone": ZONE, "compared": compared, "matched": matched, "updated": len(updates)}


def params_source(source_digest: str) -> Any:
    from surrealdb import RecordID  # type: ignore[import-not-found]

    return RecordID("source_file", source_digest)
