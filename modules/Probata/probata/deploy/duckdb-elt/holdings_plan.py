"""Preview reuse and conflicts for exact cataloged package members."""

import hashlib
import json
from pathlib import PurePosixPath

from holdings_http import SearchError


def _reference(row):
    return {
        "occurrence_id": row["occurrence_id"],
        "observation_id": row["observation_id"],
        "provider": row["provider"],
        "account": row["account"],
        "root": row["root"],
        "native_id": row["native_id"],
        "version": row["native_version"],
    }


def _members(package):
    result = {}
    for row in package["members"]:
        paths = [item["relative_path"] for item in row["memberships"] if item["package_id"] == package["package_id"]]
        if len(paths) != 1:
            raise SearchError("invalid_package")
        name = paths[0]
        path = PurePosixPath(name)
        if (
            not path.parts or str(path) != name or path.is_absolute()
            or ".." in path.parts or "\\" in name or "\0" in name or name in result
        ):
            raise SearchError("invalid_package")
        if not row["native_id"] or not row["native_version"] or type(row["size"]) is not int:
            raise SearchError("incomplete_index")
        result[name] = row
    if not result:
        raise SearchError("invalid_package")
    return result


def plan_migration(catalog, *, source, destination, roots):
    """Compare observed package members using exact catalog pins and stored duplicate proof."""
    source_package = catalog.package_members(source["occurrence_id"], observation_id=source["observation_id"], roots=roots)
    target_package = catalog.package_members(destination["occurrence_id"], observation_id=destination["observation_id"], roots=roots)
    if source_package["package_id"] == target_package["package_id"]:
        raise SearchError("invalid_package")
    source_rows = _members(source_package)
    target_rows = _members(target_package)

    actions = []
    for path, row in sorted(source_rows.items()):
        target = target_rows.get(path)
        status = "copy" if target is None else "conflict"
        evidence = []
        if target is not None:
            duplicates = catalog.duplicates(row["occurrence_id"], roots=roots)
            current = catalog.metadata(row["occurrence_id"], roots=roots)
            if current["observation_id"] != row["observation_id"]:
                raise SearchError("stale_version")
            for match in duplicates["verified"]:
                if match["occurrence"]["observation_id"] == target["observation_id"]:
                    status = "reuse"
                    evidence = [item for item in match["evidence"] if item["verified"]]
                    break
        actions.append({"relative_path": path, "action": status, "size": row["size"], "source": _reference(row),
                        "destination": _reference(target) if target is not None else None, "digest_evidence": evidence})

    plan = {"source_package": source_package["package_id"], "destination_package": target_package["package_id"],
            "source_anchor": source, "destination_anchor": destination, "members": actions,
            "destination_only_paths": sorted(target_rows.keys() - source_rows.keys()), "scope": "catalog_observed",
            "expected_members": len(actions), "expected_bytes": sum(action["size"] for action in actions)}
    fingerprint = json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return {"plan_id": hashlib.sha256(fingerprint).hexdigest(), "dry_run": True, **plan}
