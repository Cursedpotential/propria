"""Pin adopted members to their real B2 location and exact version, from placement records and the Unity file index.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studioproc; Matt 10:30: "Fix the process that makes the listing")_

Why: the chatgpt container's member was adopted from a scan of the retired mount and saved as
``file:///mnt/b2-vault-v1/...`` with no version (``observed_unpinned``), although the file is in Unity
(``casevault.index.files``) and a placement had already copied it. A mount path is a last-seen hint, never a location.

What this module does (pure functions; the caller does the reads):

* ``placed_pins``: the B2 location each placement publication recorded for a source observation (the Unity row the
  placement resolved, frozen in ``cs_audit`` ``placement_publication`` receipts), by ``observation_id``.
* ``resolve_pins``: one result per source, from the placement record and/or the host's Unity resolver: the indexed
  row (bucket, key, version, size, hashes) or ``{"error": reason}``. A placement record is confirmed against Unity when
  the host has a resolver; without one it is used as recorded and the basis says so.
* ``pinned_source`` / ``unpinned_source``: the membership ``source`` with the real ``b2://`` locator and version
  (``version_state`` ``pinned``), or kept unpinned with ``unpinned_reason``. The source identity (``observation_id``,
  ``source_occurrence_id``) never changes; the old locator is kept as ``observed_locator``.
* ``plan_repair``: what a location repair would change in one committed revision (the dry run Matt reviews).

Resolver contract (the host supplies it; the Platform API's is ``server.studio.source_index.unity_source_resolver``):
``resolver(sources: list[dict]) -> {observation_id: row | {"error": str}}``. Each source carries ``observation_id``,
``source_locator``, ``source_occurrence_id``, ``size``, ``provider_version`` and ``catalog_path`` (the scan path).
A row has ``bucket``, ``key``, ``object_version_id``, ``size`` and may have ``sha1``, ``sha256``, ``file_id``,
``catalog``, ``catalog_version``, ``resolution_basis``.
"""
from __future__ import annotations

import json
from urllib.parse import quote, unquote, urlsplit

from .locations import (
    accepted_storage_schemes,
    primary_storage_bucket,
    primary_storage_scheme,
)  # the one storage declaration (TASK-263)

PINNED = "pinned"
#: ``resolution_basis`` of a pin to the verified destination of a completed move (the source is hidden).
PLACEMENT_MOVE = "placement_move"
#: Keys a pinned source gains; ``plan_repair`` reports them and ``unpinned_source`` clears them.
PIN_KEYS = ("catalog", "observed_locator", "unpinned_reason")


def primary_uri(bucket: str, key: str, *, scheme: str | None = None) -> str:
    """``<scheme>://<bucket>/<key>`` with the key percent-encoded except ``/``."""
    return f"{scheme or primary_storage_scheme()}://{bucket}/{quote(key, safe='/')}"


def b2_uri(bucket: str, key: str) -> str:
    """Primary object-store URI (uses configured PROPRIA_PRIMARY_STORAGE_SCHEME)."""
    return primary_uri(bucket, key)


def is_pinned(source: dict) -> bool:
    """True when a membership source names an exact pinned object version under an accepted storage scheme. Pure."""
    parsed = urlsplit(source.get("source_locator") or "")
    version = source.get("provider_version") or source.get("source_version_id")
    return (parsed.scheme in (*accepted_storage_schemes(), "seafile") and bool(parsed.netloc) and bool(version) and version != "null"
            and source.get("version_state") == PINNED)


def b2_key(source: dict) -> str | None:
    """The object key of a configured/``b2://``/``s3://`` source locator, decoded; None for any other locator. Pure."""
    parsed = urlsplit(source.get("source_locator") or "")
    return unquote(parsed.path).lstrip("/") if parsed.scheme in (*accepted_storage_schemes(), "seafile") else None


def placed_pins(publications: list[dict], removals: list[dict] | None = None) -> dict[str, dict]:
    """The B2 object each placement publication recorded, by source ``observation_id`` (newest wins). Pure.

    Input: ``cs_audit`` rows of kind ``placement_publication`` (``receipt_json``, ``published_at``) and, optionally,
    rows of kind ``placement_source_removal`` (``key``, ``source_version``). Output: ``{observation_id: row}`` where
    row is the Unity row the placement resolved (``indexed_source``; else the member's own
    ``bucket``/``key``/``b2_version``/``size``/hashes) plus ``placement`` (plan, destination key and version).
    A member whose source was hidden by the move (a removal row names its key and version) pins to its verified
    destination instead (``resolution_basis`` ``placement_move``): the file lives there now (Matt 2026-11-23,
    "ITS A MOVE"; Claude Code · Opus 5.5 · 2026-11-23).
    """
    removed = {(row.get("key"), row.get("source_version")) for row in removals or []}
    out: dict[str, dict] = {}
    for publication in sorted(publications, key=lambda r: r.get("published_at") or ""):
        receipt = json.loads(publication["receipt_json"]) if isinstance(publication.get("receipt_json"), str) \
            else publication.get("receipt") or {}
        for member in receipt.get("members") or []:
            indexed = dict(member.get("indexed_source") or {})
            row = {"bucket": indexed.get("bucket") or member.get("bucket"),
                   "storage_scheme": member.get("storage_scheme") or "b2",
                   "key": indexed.get("key") or member.get("key"),
                   "object_version_id": indexed.get("object_version_id") or member.get("b2_version"),
                   "size": indexed.get("size") if indexed.get("size") is not None else member.get("size"),
                   "sha1": indexed.get("sha1") or member.get("sha1"),
                   "sha256": indexed.get("sha256") or member.get("sha256"),
                   "file_id": indexed.get("file_id"), "catalog": indexed.get("catalog"),
                   "catalog_version": indexed.get("catalog_version"),
                   "resolution_basis": "placement_publication",
                   "placement": {"plan_id": receipt.get("plan_id"), "destination": member.get("destination"),
                                 "destination_version": member.get("destination_version"),
                                 "receipt_key": receipt.get("receipt_key")}}
            if (member.get("key"), member.get("b2_version")) in removed and member.get("destination_version"):
                # This plan hid the source: the file lives at this plan's destination (also when it moved again).
                row |= {"key": member["destination"], "object_version_id": member["destination_version"],
                        "size": member.get("size"), "file_id": None, "catalog": None, "catalog_version": None,
                        "resolution_basis": PLACEMENT_MOVE,
                        "moved_from": {"key": member.get("key"), "version": member.get("b2_version")}}
            elif indexed.get("resolution_basis") == PLACEMENT_MOVE:
                # A re-plan of an already moved file that stayed (key == destination): it stays pinned at its home.
                row["resolution_basis"], row["moved_from"] = PLACEMENT_MOVE, indexed.get("moved_from")
            for ref in member.get("source_refs") or []:
                if ref.get("observation_id"):
                    out[ref["observation_id"]] = row
    return out


def resolve_pins(sources: list[dict], *, placed: dict[str, dict] | None = None, resolver=None) -> dict[str, dict]:
    """One pin result per source: a placement record and/or the Unity resolver's row, or ``{"error": reason}``.

    Inputs: membership sources (each with ``observation_id``; ``catalog_path`` helps the resolver), the
    ``placed_pins`` map and the host resolver (or None). Output: ``{observation_id: row | {"error"}}``.
    Rules: a source with a placement record is sent to the resolver as that exact ``b2://`` key and version, so Unity
    confirms it is still indexed at that version; a source without one is sent as it is (the resolver finds it by its
    location, identity or unique indexed path). With no resolver, a placement record is used as recorded (basis
    ``placement_publication_unconfirmed``) and a source without one is an error. Resolver failures become per-source
    errors; this function never raises for one bad source. Pure apart from calling ``resolver``.
    """
    placed = placed or {}
    results: dict[str, dict] = {}
    # A moved file is pinned to its destination as the move recorded it (HEAD-checked right before its source was
    # hidden); the Unity index is refreshed by hand and may not list the new key yet, so it is not asked.
    for source in sources:
        row = placed.get(source["observation_id"])
        if row and row.get("resolution_basis") == PLACEMENT_MOVE:
            results[source["observation_id"]] = row
    sources = [source for source in sources if source["observation_id"] not in results]
    if not sources:
        return results
    queries = []
    for source in sources:
        oid = source["observation_id"]
        row = placed.get(oid)
        if row and row.get("key") and row.get("object_version_id"):
            queries.append(source | {"source_locator": primary_uri(row["bucket"] or primary_storage_bucket(), row["key"],
                                                                          scheme=row["storage_scheme"]),
                                     "provider_version": row["object_version_id"],
                                     "source_occurrence_id": row.get("file_id") or source.get("source_occurrence_id")})
        else:
            queries.append(source)
    if resolver is None:
        for source in sources:
            row = placed.get(source["observation_id"])
            results[source["observation_id"]] = (
                row | {"resolution_basis": "placement_publication_unconfirmed"} if row and row.get("object_version_id")
                else {"error": "No placement record and no Unity resolver in this host to find its B2 location"})
        return results
    try:
        found = resolver(queries) or {}
    except Exception as exc:  # the whole lookup failed: every source carries the reason
        reason = f"Unity file index lookup failed: {getattr(exc, 'detail', None) or exc}"
        return results | {s["observation_id"]: {"error": reason} for s in sources}
    for source in sources:
        oid = source["observation_id"]
        row = found.get(oid) or {"error": "Unity file index returned nothing for this source"}
        if "error" not in row and placed.get(oid):
            row = row | {"placement": placed[oid].get("placement"),
                         "resolution_basis": "placement_publication+" + (row.get("resolution_basis") or "unity")}
        results[oid] = row
    return results


def pinned_source(source: dict, row: dict) -> dict:
    """The membership source pinned to an indexed B2 object version; identity fields unchanged. Pure.

    Raises ValueError when the indexed size differs from the adopted size (the caller reports it as unpinned).
    """
    if source.get("size") is not None and row.get("size") is not None and source["size"] != row["size"]:
        raise ValueError(f"indexed size {row['size']} differs from the adopted size {source['size']}")
    old = source.get("source_locator")
    new = primary_uri(row.get("bucket") or primary_storage_bucket(), row["key"], scheme=row.get("storage_scheme"))
    out = {k: v for k, v in source.items() if k != "unpinned_reason"}
    out.update({"source_locator": new, "provider_version": row["object_version_id"],
                "source_version_id": row["object_version_id"], "version_state": PINNED,
                "size": row.get("size") if row.get("size") is not None else source.get("size"),
                "catalog": {k: row.get(k) for k in ("catalog", "catalog_version", "file_id", "sha1", "sha256",
                                                    "resolution_basis")}})
    if old and old != new:
        out["observed_locator"] = source.get("observed_locator") or old
    return out


def unpinned_source(source: dict, reason: str) -> dict:
    """The membership source left unpinned, with the reason processing will refuse it for. Pure."""
    return source | {"version_state": source.get("version_state") if source.get("version_state") != PINNED
                     else "observed_unpinned", "unpinned_reason": reason}


def apply_pin(source: dict, result: dict | None) -> dict:
    """Pin a source from one ``resolve_pins`` result, or keep it unpinned with the reason; None leaves it as it is."""
    if result is None or is_pinned(source):
        return source
    if "error" in result:
        return unpinned_source(source, result["error"])
    try:
        return pinned_source(source, result)
    except (KeyError, ValueError) as exc:
        return unpinned_source(source, f"Unity row cannot pin it: {exc}")


def plan_repair(entries: list[dict], pins: dict[str, dict]) -> list[dict]:
    """What a location repair changes in one revision's associations (the dry run). Pure.

    Inputs: the revision's associations (included and excluded) and ``resolve_pins`` results. Output: one row per
    association: ``{association_id, package_id, decision, observation_id, action, reason, before, after}`` where
    ``action`` is ``already_pinned``, ``pin`` (``after`` is the pinned source) or ``unresolved`` (``reason``).
    ``before``/``after`` show ``source_locator``, ``provider_version``, ``version_state``, ``size``.
    """
    view = ("source_locator", "provider_version", "version_state", "size")
    rows = []
    for entry in entries:
        source = entry["source"]
        base = {"association_id": entry["association_id"], "package_id": entry.get("package_id"),
                "decision": entry.get("decision"), "observation_id": source.get("observation_id"),
                "before": {k: source.get(k) for k in view}}
        if is_pinned(source):
            rows.append(base | {"action": "already_pinned", "reason": None, "after": base["before"]})
            continue
        after = apply_pin(source, pins.get(source.get("observation_id")) or {"error": "not resolved"})
        if is_pinned(after):
            rows.append(base | {"action": "pin", "reason": None, "after": {k: after.get(k) for k in view}
                                | {"catalog": after.get("catalog"), "observed_locator": after.get("observed_locator")},
                                "source": after})
        else:
            rows.append(base | {"action": "unresolved", "reason": after.get("unpinned_reason"),
                                "after": base["before"]})
    return rows
