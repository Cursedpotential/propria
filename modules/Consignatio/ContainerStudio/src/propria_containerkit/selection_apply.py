"""Prepare whole-file Studio selections for the existing direct Apply call."""
from __future__ import annotations

from pathlib import PurePosixPath
from urllib.parse import quote, urlsplit

from .membership import (
    MembershipError,
    MembershipStore,
    fingerprint,
    relative_path,
    source_reference,
)
from .membership_enumeration import MembershipEnumeration
from .naming import safe_folder_name, segment
from .package_types import sniffed_format
from .pins import b2_key, is_pinned, pinned_source, primary_uri
from .storage_config import configured_source_roots
from .quality import CopyQualityUnavailable
from .selection import _common_folder, expand


def _member(row: dict) -> dict:
    """Expose the saved whole-file occurrence and version that the Apply endpoint accepts."""
    source = source_reference(row)
    uri = urlsplit(source["source_locator"] or "")
    kind = row.get("kind") or (row.get("payload") or {}).get("kind")
    if (kind != "file" or source["internal_locator"] or not is_pinned(source) or not b2_key(source)
            or uri.query or uri.fragment or type(source["size"]) is not int or source["size"] < 0):
        raise MembershipError("source_pin_unavailable", "The selected whole file has no saved exact B2 version and size",
                              path=row.get("path"))
    path = relative_path(row.get("path"))
    if path is None:
        raise MembershipError("source_path_unavailable", "The selected whole file has no saved relative path")
    return {"path": path, "size": source["size"], "occurrence_id": source["source_occurrence_id"],
            "shown_version_id": source["source_version_id"]}


def _manual(enumeration_id: str, items: list[dict], roots, resolver, hide, expected=None) -> tuple[dict, list[tuple[str, dict]]]:
    """Use the server's Filestash listing or expand a local selection, then pin every object."""
    if expected is None:
        selection = expand(roots, items, list_limit=None, hide=hide)
    else:
        root_id = items[0]["root_id"]
        if root_id not in roots or any(item["root_id"] != root_id for item in items):
            raise MembershipError("invalid_selection", "Select one linked storage location", 422)
        folder = _common_folder([item["path"] for item in items])
        gone, _ = hide(root_id, list(expected)) if hide else (set(), None)
        files = []
        for path, size in expected.items():
            if (relative_path(path) != path or path in gone or
                    not any(path == i["path"] or path.startswith(i["path"] + "/") for i in items)):
                raise MembershipError("selection_changed", "Refresh the storage selection.", 409)
            files.append({"path": PurePosixPath(path).relative_to(folder).as_posix(), "size": size})
        selection = {"root_id": root_id, "folder": folder, "files": files, "items": items}
    root_id, folder = selection["root_id"], selection["folder"]
    if not selection["files"]:
        raise MembershipError("empty_selection", "The selection contains no available whole files", 422)
    if expected is not None:
        actual = {(PurePosixPath(folder) / f["path"]).as_posix(): f["size"] for f in selection["files"]}
        if actual != expected:
            raise MembershipError("selection_changed", "Storage contents changed or include unavailable files. Refresh the selection.", 409)
    available = {(PurePosixPath(folder) / file["path"]).as_posix() for file in selection["files"]}
    covered = available | {parent.as_posix() for path in available for parent in PurePosixPath(path).parents}
    for item in selection["items"]:
        if item["path"] not in covered:
            raise MembershipError("selection_unavailable", "A selected path contains no available whole file",
                                  path=item["path"])

    base = roots[root_id] / folder
    remote = configured_source_roots().get(root_id) if expected is not None else None
    entries = []
    for file in selection["files"]:
        path = file["path"]
        metadata = {"root_id": root_id, "original_path": (PurePosixPath(folder) / path).as_posix(),
                    "apply_relative_path": path}
        uri = (primary_uri(remote.bucket, remote.key_prefix + metadata["original_path"], scheme=remote.scheme)
               if remote else (base / path).as_uri())
        entries.append(MembershipEnumeration.entry(enumeration_id, path, uri, "file",
                                                    file["size"], metadata=metadata))
    _pin_entries(entries, resolver)
    members = sorted((_member(row) for _, row in entries), key=lambda item: item["path"])
    label = PurePosixPath(selection["items"][0]["path"] if len(selection["items"]) == 1 else folder).name
    return {"name": safe_folder_name(label if segment(label) else "Package"),
            "package_format": None, "members": members}, entries


def _pin_entries(entries: list[tuple[str, dict]], resolver) -> None:
    """Head each exact selected key once and preserve any already observed provider version."""
    if not entries:
        return
    if resolver is None:
        raise MembershipError("source_resolver_unavailable", "This host cannot pin selected files to B2", 503)
    sources = [source_reference(row) for _, row in entries]
    try:
        pins = resolver(sources)
    except Exception as exc:
        raise MembershipError("source_resolver_unavailable", "Could not read the selected B2 objects", 502) from exc

    for (oid, row), observed in zip(entries, sources, strict=True):
        pin = (pins or {}).get(oid) or {}
        if ("error" in pin or not pin.get("bucket") or not pin.get("key")
                or not pin.get("object_version_id") or type(pin.get("size")) is not int):
            raise MembershipError("source_pin_unavailable", "Could not pin the selected file to an exact B2 version",
                                  path=row["path"], reason=pin.get("error"))
        if observed["provider_version"] and observed["provider_version"] != pin["object_version_id"]:
            raise MembershipError("source_changed", "The B2 version differs from the saved candidate version",
                                  path=row["path"])
        try:
            source = pinned_source(observed, pin)
        except ValueError as exc:
            raise MembershipError("source_changed", "The selected file size changed before preparation",
                                  path=row["path"]) from exc
        locator = source["source_locator"]
        row["uri"] = locator
        row["payload"].update(uri=locator, version_id=source["provider_version"])
        if source.get("observed_locator"):
            row["payload"]["metadata"]["observed_locator"] = source["observed_locator"]


def _candidate(store: MembershipStore, enumeration_id: str, candidate_id: str, revision: str, resolver,
               gate) -> tuple[dict, list[tuple[str, dict]]]:
    """Use the unabridged detector definition and preserve the original whole-file observations."""
    package = store.ws.get_package(candidate_id)
    if not package:
        raise MembershipError("package_not_found", "Unknown saved package candidate", 404)
    definition = package["payload"]
    if fingerprint(definition) != revision:
        raise MembershipError("stale_proposal", "Package candidate changed; review it again")
    if package.get("owner_container_id") or package.get("accepted_revision_id"):
        raise MembershipError("package_already_adopted", "This package has already been adopted")
    defined = definition.get("members") or []
    if not defined:
        raise MembershipError("empty_package", "Package candidate has no saved whole-file observations", 422)
    if any(member.get("record_pointer") for member in defined):
        raise MembershipError("whole_files_required", "Review a whole-file candidate before applying this Package")
    if gate is not None:
        try:
            kept, _ = gate().members(defined)
        except CopyQualityUnavailable as exc:
            raise MembershipError("copy_quality_unavailable", str(exc), 502) from None
        if len(kept) != len(defined):
            raise MembershipError("candidate_copy_excluded", "The candidate includes a file excluded by copy quality")

    physical = store._physical_pins(package["container_id"])
    chosen, entries = [], []
    for member in defined:
        matches = physical.get(member["uri"], [])
        if len(matches) != 1 or matches[0].get("path") != member.get("path"):
            raise MembershipError("candidate_observation_unavailable",
                                  "The candidate member needs one saved whole-file observation at its original path",
                                  path=member.get("path"))
        physical_row = matches[0]
        source = source_reference(physical_row)
        payload = physical_row.get("payload") or {}
        if (source["internal_locator"] or (physical_row.get("kind") or payload.get("kind")) != "file"
                or type(source["size"]) is not int or source["size"] < 0):
            raise MembershipError("candidate_observation_unavailable",
                                  "The candidate member has no saved whole-file size", path=member.get("path"))
        if is_pinned(source):
            chosen.append(physical_row)
            continue
        metadata = {"candidate_id": candidate_id, "proposal_revision": revision,
                    "observed_reference": source}
        source_id = payload.get("source_id") or (payload.get("metadata") or {}).get("source_id")
        if source_id:
            metadata["source_id"] = source_id
        entry = MembershipEnumeration.entry(enumeration_id, physical_row["path"], source["source_locator"], "file",
                                            source["size"], version=source["provider_version"], metadata=metadata)
        entries.append(entry)
        chosen.append(entry[1])

    _pin_entries(entries, resolver)
    members = [_member(row) for row in chosen]
    if len({member["occurrence_id"] for member in members}) != len(members):
        raise MembershipError("ambiguous_candidate_occurrences", "The candidate repeats a saved source occurrence")
    label = definition.get("group_key")
    return {"name": safe_folder_name(label if segment(label) else "Package"),
            "package_format": sniffed_format(definition), "members": members}, entries


def _native(enumeration_id, expected, pins):
    """Freeze verified, same-folder Seafile original occurrences without changing their paths."""
    if not pins or len(pins) != len(expected):
        raise MembershipError("source_pin_unavailable", "Native selection is not version pinned", 409)
    entries = []
    folders = set()
    for shown, size in expected.items():
        parts = shown.split("/")
        if len(parts) < 4:
            raise MembershipError("invalid_selection", "Select files inside an existing Package folder", 422)
        path = "/" + "/".join(parts[1:])
        pin = pins.get(path)
        folder = parts[2]
        relative = relative_path("/".join(parts[3:]))
        if (pin is None or pin["size"] != size or not pin["commit"] or not pin["file_id"] or not relative):
            raise MembershipError("source_pin_unavailable", "Native selection has changed", 409)
        folders.add((pin["library"], parts[1], folder))
        metadata = {"native_file_id": pin["file_id"], "apply_relative_path": relative}
        uri = f"seafile://{pin['library']}{quote(path, safe='/')}"
        entries.append(MembershipEnumeration.entry(enumeration_id, relative, uri, "file", size,
                                                   version=pin["commit"], metadata=metadata))
    if len(folders) != 1:
        raise MembershipError("invalid_selection", "Select one existing Cell Package folder", 422)
    _, _, folder = next(iter(folders))
    members = sorted((_member(row) for _, row in entries), key=lambda item: item["path"])
    return {"name": folder, "package_format": None, "members": members}, entries


def prepare_apply(ws, request: dict, *, actor: str, roots, resolver, hide, gate, expected=None,
                  native_pins=None) -> dict:
    store = MembershipEnumeration(ws)

    def prepare(enumeration_id: str):
        if "items" in request:
            if native_pins is not None:
                return _native(enumeration_id, expected, native_pins)
            return _manual(enumeration_id, request["items"], roots, resolver, hide, expected)
        return _candidate(store, enumeration_id, request["candidate_id"], request["proposal_revision"], resolver, gate)

    return store.prepare_apply(request, actor=actor, prepare=prepare)
