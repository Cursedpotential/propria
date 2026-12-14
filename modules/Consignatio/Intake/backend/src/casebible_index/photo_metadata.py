"""Read image metadata and reconcile one selected Takeout occurrence."""

from __future__ import annotations

import json
from collections.abc import Collection
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath

from .image_facts import _exif
from .original_time import TimeCandidate, resolve_original_time


def takeout_json_candidates(image_path: str, member_paths: Collection[str]) -> tuple[str, ...]:
    """Find plausible names in the image's directory within the given Package.

    Preserve ambiguity when multiple names match. The caller owns the verified
    Package membership and must read the returned member at its own version.
    """
    path = PurePosixPath(image_path)
    # Google also emits truncated supplemental names. Those need an explicit
    # association, since two long image names may share the same prefix.
    expected = {
        path.parent / (path.name + ".json"),
        path.parent / (path.stem + ".json"),
        path.parent / (path.name + ".supplemental-metadata.json"),
    }
    return tuple(sorted(candidate.as_posix() for candidate in expected if candidate.as_posix() in member_paths))


def _time_range(value: str, precision: str) -> tuple[datetime, datetime]:
    start = datetime.fromisoformat(value)
    return start, start + (timedelta(days=1) if precision == "day" else timedelta(seconds=1))


def _agrees(left: TimeCandidate, right: TimeCandidate) -> bool:
    """Compare precision windows only where the clock relationship is known."""
    if left.timezone_known != right.timezone_known:
        return False
    a, b = _time_range(left.value, left.precision)
    c, d = _time_range(right.value, right.precision)
    if left.timezone_known:
        a, b, c, d = (value.astimezone(UTC) for value in (a, b, c, d))
    return a < d and c < b


def _coordinates(latitude: object, longitude: object) -> tuple[float, float] | None:
    if isinstance(latitude, bool) or isinstance(longitude, bool):
        return None
    try:
        lat, lon = float(str(latitude)), float(str(longitude))
    except ValueError:
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def _location(embedded: dict, sidecar: dict) -> dict:
    candidates = []
    embedded_coords = _coordinates(embedded.get("Composite:GPSLatitude"), embedded.get("Composite:GPSLongitude"))
    if embedded_coords is not None:
        candidates.append({"field": "Composite:GPSLatitude/GPSLongitude", "coordinates": list(embedded_coords)})
    for key in ("geoDataExif", "geoData"):
        fields = sidecar.get(key)
        if isinstance(fields, dict):
            coords = _coordinates(fields.get("latitude"), fields.get("longitude"))
            # Takeout uses a zero coordinate pair for absent location. The original
            # fields stay visible, including any zero pair with external context.
            if coords is not None and coords != (0.0, 0.0):
                candidates.append({"field": key, "coordinates": list(coords)})
    preferred = candidates[0] if candidates else None
    if preferred and any(item["coordinates"] != preferred["coordinates"] for item in candidates[1:]):
        return {"status": "unresolved", "preferred": None, "candidates": candidates}
    return {"status": "preferred" if preferred else "unknown", "preferred": preferred, "candidates": candidates}


def _reject_constant(value: str) -> None:
    raise ValueError(f"Invalid JSON constant: {value}")


def reconcile_photo_metadata(embedded: dict, image_name: str, sidecar: bytes | None) -> dict:
    """Keep native fields and separate capture candidates from upload time."""
    notes = []
    native_json = None
    usable_json = None
    if sidecar is not None:
        try:
            native_json = json.loads(sidecar, parse_constant=_reject_constant)
        except (ValueError, UnicodeError, RecursionError):
            notes.append("Takeout sidecar JSON could not be parsed")
        if isinstance(native_json, dict):
            title = native_json.get("title")
            if title != image_name:
                notes.append("Takeout sidecar title does not identify the selected image")
            else:
                usable_json = {key: native_json[key] for key in ("geoData", "geoDataExif") if key in native_json}
                for key in ("photoTakenTime", "creationTime"):
                    if key not in native_json:
                        continue
                    field = native_json[key]
                    value = field.get("timestamp") if isinstance(field, dict) else None
                    try:
                        if not (isinstance(value, (str, int)) and str(value).removeprefix("-").isdigit()):
                            raise ValueError
                        datetime.fromtimestamp(int(value), UTC)
                    except (ValueError, OverflowError, OSError):
                        notes.append(f"Takeout {key} has an invalid timestamp")
                        continue
                    usable_json[key] = field
        elif not notes:
            notes.append("Takeout sidecar is not a JSON object")

    encoded_sidecar = json.dumps(usable_json) if usable_json else None
    try:
        resolved = resolve_original_time(embedded, image_name, encoded_sidecar)
    except (ValueError, OverflowError):
        notes.append("Embedded timestamp could not be normalized")
        resolved = resolve_original_time({}, image_name, encoded_sidecar)
    captures = [item for item in resolved.candidates if item.source != "takeout_upload_time"]
    # Embedded capture tags and the Takeout capture field are independent
    # claims. Filename and other creation tags remain visible as fallbacks.
    primary = [item for item in captures if item.source in {"exif_capture_time", "takeout_photo_taken_time"}]
    observed = primary or captures
    if not observed:
        status, preferred = "unknown", None
    elif any(not _agrees(observed[0], item) for item in observed[1:]):
        status, preferred = "unresolved", None
    else:
        status, preferred = "preferred", observed[0].model_dump(mode="json")
    return {
        "embedded": embedded,
        "takeout": native_json,
        "capture_time": {
            "status": status,
            "preferred": preferred,
            "candidates": [item.model_dump(mode="json") for item in captures],
        },
        "upload_time": [
            item.model_dump(mode="json") for item in resolved.candidates if item.source == "takeout_upload_time"
        ],
        "location": _location(embedded, usable_json or {}),
        "notes": notes,
    }


def read_photo_metadata(image: Path, image_name: str, sidecar: bytes | None) -> dict:
    """Read a caller-staged exact original through the existing ExifTool reader."""
    embedded = _exif(image)
    if embedded is not None:
        embedded = None if "ExifTool:Error" in embedded else {
            key: value for key, value in embedded.items() if not key.startswith("System:")
        }
    result = reconcile_photo_metadata(embedded or {}, image_name, sidecar)
    if embedded is None:
        result["notes"].append("ExifTool unavailable or image metadata unreadable")
    return result
