"""Google on-device Timeline decoding shared by Code Mode and the operator CLI."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import re


KINDS = ("visit", "activity", "timelineMemory", "timelinePath")
FAMILIES = ("segments", "children", "points", "signals", "profiles", "other")
STATES = ("accepted", "rejected", "unsupported", "duplicate")
UTC_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
CLOCK = re.compile(
    r"(?P<base>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(?P<frac>\d{1,9}))?"
    r"(?P<offset>Z|[+-]\d{2}:\d{2})"
)
COORD = re.compile(r"(?:geo:\s*)?([+-]?\d+(?:\.\d+)?)\s*°?\s*,\s*([+-]?\d+(?:\.\d+)?)\s*°?")


def packed(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def hash_key(*parts):
    return sha256(packed(parts).encode()).hexdigest()


def reject_constant(_):
    raise ValueError("Non-JSON numeric constant")


def object_from_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Repeated JSON object key")
        result[key] = value
    return result


def decode_source(blob):
    document = json.loads(blob, object_pairs_hook=object_from_pairs, parse_constant=reject_constant)
    if not isinstance(document, (dict, list)):
        raise ValueError("Expected a Google Timeline JSON object or array")
    return document


def parse_time(value):
    if not isinstance(value, str):
        return None, "missing_time" if value is None else "invalid_time"
    match = CLOCK.fullmatch(value)
    if not match:
        return None, "invalid_or_unzoned_time"
    base, frac, offset = match.group("base", "frac", "offset")
    if offset == "-00:00":
        return None, "unknown_utc_offset"
    if offset != "Z" and (int(offset[1:3]) > 23 or int(offset[4:]) > 59):
        return None, "invalid_utc_offset"
    try:
        dt = datetime.fromisoformat(base + offset)
    except ValueError:
        return None, "invalid_time"
    try:
        utc = dt.astimezone(timezone.utc)
    except (OverflowError, ValueError):
        return None, "invalid_utc_instant"
    seconds = utc - UTC_EPOCH
    nanos = (seconds.days * 86400 + seconds.seconds) * 10**9 + int((frac or "").ljust(9, "0"))
    return {
        "epoch_ns": str(nanos), "offset": offset, "precision_digits": len(frac or ""),
        "utc": utc.replace(tzinfo=None).isoformat(timespec="seconds")
        + ("." + frac if frac else "") + "Z",
    }, None


def as_object(value):
    return value if isinstance(value, dict) else {}


def parse_position(value):
    if isinstance(value, dict):
        if "latLng" in value:
            return parse_position(value["latLng"])
        lat, lon = value.get("latitudeE7"), value.get("longitudeE7")
        if type(lat) is int and type(lon) is int:
            return parse_position([lon / 10**7, lat / 10**7])
    if isinstance(value, str):
        match = COORD.fullmatch(value.strip())
        if match:
            return parse_position([float(match.group(2)), float(match.group(1))])
    if isinstance(value, list) and len(value) == 2 and all(
        type(x) in (int, float) and math.isfinite(x) for x in value
    ):
        lon, lat = value
        if -180 <= lon <= 180 and -90 <= lat <= 90:
            return {"crs": "EPSG:4326", "order": "longitude_latitude", "coordinates": [lon, lat]}
    return None


def parse_bounds(obj):
    start, a = parse_time(obj.get("startTime"))
    end, b = parse_time(obj.get("endTime"))
    problems = [name + "_" + reason for name, reason in (("start", a), ("end", b)) if reason]
    if start and end and int(end["epoch_ns"]) < int(start["epoch_ns"]):
        problems.append("reversed_interval")
    return {"start": start, "end": end}, problems


def pointer(*parts):
    return "".join("/" + str(part).replace("~", "~0").replace("/", "~1") for part in parts)


def record(family, source, ordinal, address, raw, kind, normalized=None, problems=(), parent=None, status=None):
    return {
        "family": family,
        "source_id": source["source_id"],
        "source_locator": source["source_locator"],
        "source_sha256": source["source_sha256"],
        "ordinal": ordinal,
        "pointer": pointer(*address),
        "occurrence_id": hash_key(source["source_locator"], source["source_sha256"], pointer(*address)),
        "parent_occurrence_id": parent,
        "kind": kind,
        "status": status or ("rejected" if problems else "accepted"),
        "reasons": list(problems),
        "raw": raw,
        "normalized": normalized,
    }


def provider_fields(value, keys):
    return {key: value[key] for key in keys if key in value}


def semantic_children(source, address, segment, kind):
    parent = segment["occurrence_id"]
    obj = segment["raw"][kind]
    child_address = (*address, kind)
    if kind == "timelinePath":
        if not isinstance(obj, list) or not obj:
            yield record("children", source, 0, child_address, obj, kind,
                         problems=["empty_or_invalid_path"], parent=parent)
            return
        yield record("children", source, 0, child_address, obj, kind,
                     {**segment["normalized"], "point_count": len(obj)}, parent=parent)
        path_id = hash_key(source["source_locator"], source["source_sha256"], pointer(*child_address))
        for seq, raw_point in enumerate(obj):
            pt = as_object(raw_point)
            clock, error = parse_time(pt.get("time"))
            pos = parse_position(pt.get("point"))
            problems = ([] if not error else [error]) + ([] if pos else ["missing_or_invalid_position"])
            yield record("points", source, seq, (*child_address, seq), raw_point, "timeline_path_point",
                         {"time": clock, "position": pos}, problems, path_id)
        return
    if not isinstance(obj, dict):
        yield record("children", source, 0, child_address, obj, kind, problems=["invalid_object"], parent=parent)
        return
    candidate = as_object(obj.get("topCandidate"))
    if kind == "visit":
        position = parse_position(candidate.get("placeLocation"))
        normalized = {
            **segment["normalized"],
            "position": position,
            "provider": provider_fields(obj, ("hierarchyLevel", "probability")),
            "candidate": provider_fields(candidate, ("placeId", "semanticType", "probability")),
        }
        problems = [] if position else ["missing_or_invalid_visit_position"]
    elif kind == "activity":
        normalized = {
            **segment["normalized"],
            "start_position": parse_position(obj.get("start")),
            "end_position": parse_position(obj.get("end")),
            "provider": provider_fields(obj, ("distanceMeters",)),
            "candidate": provider_fields(candidate, ("type", "probability")),
        }
        problems = [
            "missing_or_invalid_" + edge + "_position"
            for edge in ("start", "end") if normalized[edge + "_position"] is None
        ]
    else:
        trip = obj.get("trip")
        normalized = {
            **segment["normalized"],
            "basis": "provider_derived",
            "trip": provider_fields(as_object(trip), ("distanceFromOriginKms", "destinations")),
        }
        problems = [] if isinstance(trip, dict) else ["missing_or_invalid_timeline_memory_trip"]
    yield record("children", source, 0, child_address, obj, kind, normalized, problems, parent)


def timeline_rows(document, source):
    # Modern Google exports place occurrences in semanticSegments. Other
    # shapes are inventoried without inferring provider semantics.
    if isinstance(document, list):
        for i, raw in enumerate(document):
            yield record("other", source, i, (i,), raw, "unversioned_array_item",
                         problems=["unrecognized_schema"], status="unsupported")
        return
    for key, value in document.items():
        if key == "semanticSegments" and isinstance(value, list):
            for i, raw in enumerate(value):
                obj = as_object(raw)
                matched = [kind for kind in KINDS if kind in obj]
                bounds, problems = parse_bounds(obj)
                if not matched:
                    problems.append("unrecognized_segment_kind")
                if len(matched) > 1:
                    problems.append("multiple_segment_kinds")
                kind = matched[0] if len(matched) == 1 else "unknown_segment"
                if kind == "timelinePath" and not isinstance(obj[kind], list):
                    problems.append("invalid_path")
                elif kind == "timelinePath" and not obj[kind]:
                    problems.append("empty_path")
                segment = record("segments", source, i, (key, i), raw, kind, bounds, problems)
                yield segment
                for matched_kind in matched:
                    yield from semantic_children(source, (key, i), segment, matched_kind)
        elif key == "rawSignals" and isinstance(value, list):
            for i, raw in enumerate(value):
                yield record("signals", source, i, (key, i), raw, "provider_signal",
                             problems=["provider_signal_preserved"], status="unsupported")
        elif key == "userLocationProfile":
            yield record("profiles", source, 0, (key,), value, "provider_profile",
                         {"basis": "provider_metadata", "field_count": len(value)} if isinstance(value, dict) else None,
                         problems=[] if isinstance(value, dict) else ["invalid_profile_object"])
        else:
            if key in ("semanticSegments", "rawSignals"):
                yield record("other", source, 0, (key,), value, "invalid_collection",
                             problems=["expected_array"])
            elif isinstance(value, list) and value:
                for i, raw in enumerate(value):
                    yield record("other", source, i, (key, i), raw, "unknown_collection_member",
                                 problems=["unrecognized_schema"], status="unsupported")
            else:
                yield record("other", source, 0, (key,), value, "unknown_root_field",
                             problems=["unrecognized_schema"], status="unsupported")
