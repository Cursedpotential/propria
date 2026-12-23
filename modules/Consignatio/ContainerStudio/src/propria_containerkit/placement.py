# Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired); B2 prefix consignatio/ -> archive/, Claude Code · Opus 5.5 · 2026-11-12
"""Freeze exact membership into placement (move) plans in the existing workspace.

Inputs are saved membership revisions and a reviewed container directory. Outputs
are immutable plans, durable reservations/publication receipts, the relocation of
package members to their new home and the record of each hidden source. Source
identity, membership revisions and processing generations remain unchanged; this
module touches no bytes (the Platform's delete-source step hides sources in B2).
2026-11-23: a placement is a move (Matt: "ITS A MOVE"), Claude Code · Opus 5.5.
"""
from __future__ import annotations

import copy
import json
import os
import re
from urllib.parse import quote, unquote, urlsplit

from .membership import MembershipError, MembershipStore, fingerprint, relative_path, serialized
from .workspace import digest_id, utcnow

from .locations import (
    accepted_storage_schemes,
    primary_storage_bucket,
    primary_storage_home_prefix,
    primary_storage_scheme,
    primary_storage_source_prefixes,
    primary_storage_volume_name,
    primary_storage_volume_root,
    upload_storage_bucket,
    upload_storage_scheme,
    upload_storage_volume_name,
)

CONTRACT = "container-studio.placement/v1"


def placement_storage(sources, env=None) -> dict | None:
    """Select the configured provider for this exact same-store placement."""
    env = os.environ if env is None else env
    sources = list(sources)
    if any(row.get("storage_scheme") == "gdrive" for row in sources):
        scheme = primary_storage_scheme(env)
        bucket = primary_storage_bucket(env)
        if scheme != "gdrive" or any(
            row.get("storage_scheme") != scheme or row["bucket"] != bucket for row in sources
        ):
            raise MembershipError("destination_changed", "Select exact files in the configured Google Drive", 409)
        return {
            "storage_scheme": scheme,
            "bucket": bucket,
            "volume_name": primary_storage_volume_name(env),
            "volume_root": f"gdrive://{bucket}/vault",
        }
    scheme = upload_storage_scheme(env)
    if not any(row.get("storage_scheme") == "linode" for row in sources):
        return None
    bucket = upload_storage_bucket(env)
    name = upload_storage_volume_name(env)
    if (scheme != "linode" or not name or
            any(row.get("storage_scheme") != scheme or row["bucket"] != bucket for row in sources)):
        raise MembershipError("destination_changed", "Select only exact files in the registered Linode upload volume", 409)
    return {"storage_scheme": scheme, "bucket": bucket, "volume_name": name, "volume_root": f"s3://{bucket}/vault"}


def package_folder_of(definition: dict) -> str:
    """The folder a package has in its container home: its stored ``folder``, else its label (``group_key``).

    Packages adopted since 2026-11-23 store the folder at adoption (``MembershipStore._home_folder``); an older package
    without one is named by its label made safe (``naming.safe_folder_name``; 422 ``invalid_name`` when nothing
    usable is left, so Matt renames it), under ``<service>/<account>/`` when it is an AI chat
    (``naming.chat_service_path``). Never derived from a file name. The result may hold ``/`` (an AI chat's service
    and account folders above its own). Pure.
    """
    from .naming import chat_service_path, safe_folder_name

    if definition.get("folder"):
        return definition["folder"]
    name = safe_folder_name(definition.get("group_key") or "")
    chat = chat_service_path(definition)
    return f"{chat['path']}/{name}" if chat else name


def in_package_folder(path: str, folder: str) -> str:
    """A packaged file's container-relative path under its package folder: unchanged when it is already there, else
    the folder prepended (a package adopted before 2026-11-23 landed at the top of the home). Pure."""
    return path if unquote(path).startswith(folder + "/") else f"{folder}/{path}"


def placement_members(home: str, associations: list[dict], definitions: dict,
                      resolved_sources: dict | None = None, *, storage: dict | None = None) -> list[dict]:
    """Resolve exact physical file destinations for both review and execution."""
    bucket = storage["bucket"] if storage else primary_storage_bucket()
    scheme = storage["storage_scheme"] if storage else primary_storage_scheme()
    schemes = (scheme,) if storage else accepted_storage_schemes()
    source_prefixes = primary_storage_source_prefixes()
    objects, destinations = {}, {}
    for association in associations:
        if association.get("decision") != "include":
            raise MembershipError("invalid_membership", "Execution manifest contains an exclusion", 409)
        original_source = association["source"]
        indexed = (resolved_sources or {}).get(original_source.get("observation_id"))
        source = (original_source | {"source_locator": f"{scheme}://{indexed['bucket']}/{quote(indexed['key'], safe='/')}",
                                     "provider_version": indexed["object_version_id"], "size": indexed["size"]}
                  if indexed else original_source)
        parsed = urlsplit(source.get("source_locator") or "")
        pin = source.get("provider_version")
        size = source.get("size")
        if (parsed.scheme not in schemes or parsed.netloc != bucket or parsed.query or parsed.fragment
                or not isinstance(pin, str) or not pin or pin == "null" or type(size) is not int or size < 0):
            raise MembershipError("source_unpinned", "Refresh source metadata: exact object version and size required",
                                  409, association_id=association["association_id"])
        key = indexed["key"] if indexed else parsed.path.lstrip("/")
        if not key or (not indexed and not key.startswith(source_prefixes)):
            raise MembershipError("source_outside_vault", "Source is outside the configured Case Vault", 422)
        path = relative_path(association.get("container_relative_path"))
        if not path:
            raise MembershipError("layout_required", "Set a safe relative path for every included object", 422)
        pid = association.get("package_id")
        folder = None
        if pid:
            if pid not in definitions:
                raise MembershipError("package_not_found", f"Package {pid} is not in this membership revision", 409)
            folder = package_folder_of(definitions[pid])
            path = in_package_folder(path, folder)
            relative_path(path)
        source_name = unquote(key).rsplit("/", 1)[-1]
        destination_name = unquote(path).rsplit("/", 1)[-1]
        if destination_name != source_name:
            basis = (definitions[pid].get("folder_basis") or {}) if pid else {}
            approved_destinations = basis.get("destinations") or {}
            known_original = (basis.get("kind") == "dated_backup"
                              and destination_name in {"Original.xml", "Original.zip"}
                              and any(unquote(old).rsplit("/", 1)[-1] == source_name
                                      and unquote(path) == f"{folder}/{new}"
                                      for old, new in approved_destinations.items()))
            if not known_original:
                raise MembershipError("file_rename_refused", f"A file keeps its own name: {source_name!r}; "
                                      f"its container path {path!r} would rename it", 422,
                                      association_id=association["association_id"])
        destination = home + path
        physical = (key, pin)
        old = objects.get(physical)
        if old and old["destination"] != destination:
            raise MembershipError("physical_layout_conflict", "Shared source object has conflicting destination paths")
        destination_key = unquote(destination).casefold()
        if destination_key in destinations and destinations[destination_key] != physical:
            raise MembershipError("destination_collision", "Distinct source objects have the same destination path")
        if old and old["size"] != size:
            raise MembershipError("source_size_conflict", "Shared source version has conflicting sizes")
        member = objects.setdefault(physical, {"bucket": bucket, "key": key, "b2_version": pin,
            "size": size, "path": path, "destination": destination, "package_id": pid, "package_folder": folder,
            "source_refs": [], "association_ids": []})
        member["source_refs"].append(original_source)
        if indexed:
            member["indexed_source"] = indexed
        member["association_ids"].append(association["association_id"])
        destinations[destination_key] = physical
    if not objects:
        raise MembershipError("empty_membership", "Adopt at least one package or supporting file before placement", 422)
    return sorted(objects.values(), key=lambda row: (row["destination"], row["key"], row["b2_version"]))


def build_plan(bundle: dict, directory: str, volume: dict, exclusions: list,
               resolved_sources: dict | None = None, package_ids: list[str] | None = None,
               *, storage: dict | None = None) -> dict:
    """Resolve accepted associations into explicit pinned objects and safe destinations.

    Inputs: server-read bundle/volume/exclusions and reviewed relative directory, and optionally ``package_ids``: only
    those packages' files are planned (the packages one approval adopted; another package's move in flight is left
    alone). Output: canonical immutable plan. No I/O; unresolved pins or layout fail here.

    Layout (Matt 2026-11-23 17:03-17:06): a packaged file lands at ``<home>/<package folder>/<original file or
    directory, original name>``; the package's ``.PACK/`` sits in that folder (``home.build_home``). Each member
    records ``package_id`` and ``package_folder``. A loose supporting file keeps its container path.
    """
    volume_name = storage["volume_name"] if storage else primary_storage_volume_name()
    volume_root = storage["volume_root"] if storage else primary_storage_volume_root()
    if (volume.get("full_name") != volume_name or volume.get("volume_type") != "EXTERNAL"
            or volume.get("storage_location", "").rstrip("/") != volume_root or not volume.get("volume_id")):
        raise MembershipError("destination_changed", "Registered Containers destination differs", 409)
    relative_path(directory)
    if not directory:
        raise MembershipError("invalid_directory", "Choose a container directory below Containers", 422)
    if bundle.get("contract") != "container-studio.membership/v1":
        raise MembershipError("invalid_membership", "Placement requires a committed membership revision", 422)
    source_digest = bundle.get("manifest_digest")
    if fingerprint({k: v for k, v in bundle.items() if k != "manifest_digest"}) != source_digest:
        raise MembershipError("manifest_changed", "Membership manifest digest differs", 409)
    home = primary_storage_home_prefix() + directory + "/"
    if storage and not home.startswith(urlsplit(volume_root).path.lstrip("/") + "/"):
        raise MembershipError("destination_changed", "The Cell home is outside the configured storage root", 409)
    definitions = {item["package_id"]: item.get("definition") or {} for item in bundle.get("packages") or []}
    scope = set(package_ids) if package_ids is not None else None
    if scope is not None and not scope <= set(definitions):
        raise MembershipError("package_not_found", "These packages are not in this membership revision", 404,
                              packages=sorted(scope - set(definitions)))
    associations = [item for item in bundle["included_associations"]
                    if scope is None or item.get("package_id") in scope]
    members = placement_members(home, associations, definitions, resolved_sources, storage=storage)
    result = {"contract": CONTRACT, "container_id": bundle["container_id"],
        "membership_revision": bundle["membership_revision"], "membership_revision_id": bundle["membership_revision_id"],
        "membership_digest": bundle["membership_digest"], "manifest_digest": source_digest,
        "volume": {k: volume[k] for k in ("full_name", "volume_id", "volume_type", "storage_location")},
        "container_directory": directory, "home": home, "members": members,
        "packages": bundle["packages"], "exclusions": exclusions, "exclusions_ref": bundle["exclusions_ref"],
        "package_ids": sorted(scope) if scope is not None else None,
        "counts": {"objects": len(members), "bytes": sum(m["size"] for m in members),
                   "associations": len(associations), "excluded": len(exclusions)},
        "source_removal": "removed_after_copy",
        "source_files_modified": False}
    if storage:
        result.update(storage_scheme=storage["storage_scheme"], source_removal="retained")
    return result | {"plan_digest": fingerprint(result)}


class PlacementStore:
    """Keep immutable plans and publication overlays in existing Studio record families."""

    def __init__(self, workspace):
        self.ws = workspace
        self.membership = MembershipStore(workspace)

    def saved(self, container_id: str, request: dict, *, actor: str) -> dict | None:
        """The plan this exact request already saved, or None. A request key naming another plan raises.

        The caller asks before resolving and checking sources, so asking again for a move that already ran (its
        source now hidden) returns that move's plan instead of failing the source check (2026-11-25).
        """
        key = request.get("request_key")
        if not key or not actor or len(key) > 256:
            raise MembershipError("invalid_request", "Request key and signed-in actor are required", 422)
        plan_id = "placement_" + digest_id(container_id, actor, key)
        old = self.ws._read("cs_meta", plan_id)
        if not old:
            return None
        if old["request_digest"] != fingerprint({"container_id": container_id, "request": request, "actor": actor}):
            raise MembershipError("idempotency_key_reused", "Request key already names another placement")
        return self.get(plan_id)

    @serialized
    def plan(self, container_id: str, request: dict, volume: dict, *, actor: str,
             resolved_sources: dict | None = None, storage: dict | None = None) -> dict:
        """Save a reviewed exact-revision plan; does not reserve destinations or copy bytes.

        Inputs: request key/revision/directory and trusted actor. Output: durable plan.
        Writes cs_meta only; exact request retries return the original stored plan (``saved``).
        """
        if (old := self.saved(container_id, request, actor=actor)) is not None:
            return old
        plan_id = "placement_" + digest_id(container_id, actor, request["request_key"])
        request_digest = fingerprint({"container_id": container_id, "request": request, "actor": actor})
        revision = request["membership_revision"]
        self.membership._check_expected(self.membership._head(container_id), revision)
        bundle = self.membership.bundle(container_id, revision)
        _, entries, _ = self.membership.snapshot(container_id, revision)
        plan = build_plan(bundle, request["container_directory"], volume,
                          [row for row in entries if row["decision"] == "exclude"], resolved_sources,
                          request.get("package_ids"), storage=storage)
        # Only recorded moves may supply an existing destination.
        # This allows a later revision to add members without recopying unchanged ones.
        previous, moved = {}, {}
        publications, removals = self.membership.placement_records(container_id)
        hidden = {(row["key"], row["source_version"]) for row in removals}
        for row in sorted(publications, key=lambda item: item["published_at"]):
            receipt = json.loads(row["receipt_json"])
            for member in receipt["members"]:
                physical = (member["key"], member["b2_version"], member["destination"], member["size"])
                previous[physical] = {"operation": receipt["plan_id"], "home": receipt["home"],
                                      "destination_version": member["destination_version"]}
                if (member["key"], member["b2_version"]) in hidden:
                    # A completed move: the file now lives at its destination (its old key is hidden).
                    moved[(member["destination"], member["destination_version"], member["size"])] = {
                        "operation": receipt["plan_id"], "home": receipt["home"],
                        "destination_version": member["destination_version"],
                        "moved_from": {"key": member["key"], "b2_version": member["b2_version"]}}
        for member in plan["members"]:
            prior = previous.get((member["key"], member["b2_version"], member["destination"], member["size"]))
            if not prior and member["key"] == member["destination"]:
                # A re-plan after a move pins the file at its home (key == destination: the copy step's
                # already_present path); its destination reservation passes from the plan that moved it.
                prior = moved.get((member["destination"], member["b2_version"], member["size"]))
            if prior:
                member["prior_placement"] = prior
        plan["plan_digest"] = fingerprint({k: v for k, v in plan.items() if k != "plan_digest"})
        record = {"unit_id": plan_id, "kind": "placement_plan", "plan_id": plan_id, "container_id": container_id,
                  "request_digest": request_digest, "plan_digest": plan["plan_digest"],
                  "actor": actor, "created_at": utcnow(), "plan_json": json.dumps(plan, ensure_ascii=False)}
        try:
            self.ws._query("CREATE $rid CONTENT $doc;", {"rid": self.ws._rid("cs_meta", plan_id), "doc": record})
        except Exception:
            old = self.ws._read("cs_meta", plan_id)
            if not old or old.get("request_digest") != request_digest:
                raise
        return self.get(plan_id)

    def publication(self, plan_id: str, digest: str | None = None) -> dict:
        """Validate the immutable plan and read its receipt without polling move progress."""
        row = self.ws._read("cs_meta", plan_id)
        if not row or row.get("kind") != "placement_plan":
            raise MembershipError("plan_not_found", "Unknown placement plan", 404)
        plan = json.loads(row["plan_json"])
        computed = fingerprint({k: v for k, v in plan.items() if k != "plan_digest"})
        if computed != row["plan_digest"] or plan["plan_digest"] != computed or (digest and digest != computed):
            raise MembershipError("plan_digest_mismatch", "Placement plan differs from the reviewed digest")
        published = self.ws._read("cs_audit", digest_id("placement-publication", plan_id))
        return plan | {"plan_id": plan_id, "publication_receipt_id": published["unit_id"] if published else None,
                       "publication": json.loads(published["receipt_json"]) if published else None}

    def get(self, plan_id: str, digest: str | None = None) -> dict:
        """Read and validate one immutable plan plus its separate mutable operation status."""
        plan = self.publication(plan_id, digest)
        receipt_id = plan.pop("publication_receipt_id")
        state = self.ws._read("cs_outbox", plan_id) or {"state": "planned"}
        if receipt_id is not None:
            state = state | {"state": "published", "publication_receipt_id": receipt_id,
                             **self.move_state(plan_id)}
        return plan | {"status": self.ws._strip(state)}

    def list_plans(self, container_id: str, limit: int = 50) -> list[dict]:
        """List one container's saved placement plans, newest first, as bounded summaries. Read-only.

        Input: container ID and ``limit`` (1-200). Output: ``[{plan_id, plan_digest, created_at, actor, status,
        counts, home, members}]``; ``members`` are ``{key, source_uri, destination, size, verified}`` and
        ``verified`` is True once the move recorded that member's destination version. Plans saved before ``container_id`` was a record field are found by their JSON.
        """
        needle = '"container_id": ' + json.dumps(container_id)
        rows = self.ws._query(
            "SELECT * FROM cs_meta WHERE kind = 'placement_plan' AND (container_id = $cid OR "
            "(container_id = NONE AND string::contains(plan_json, $needle))) ORDER BY created_at DESC LIMIT $limit;",
            {"cid": container_id, "needle": needle, "limit": limit}) or []
        plans = []
        for row in rows:
            row = self.ws._strip(row)
            plan = json.loads(row["plan_json"])
            if plan.get("container_id") != container_id:
                continue
            plan_id = row["plan_id"]
            state = self.ws._read("cs_outbox", plan_id) or {"state": "planned"}
            published = self.ws._read("cs_audit", digest_id("placement-publication", plan_id))
            removed: set[int] = set()
            if published:
                state = state | {"state": "published", **self.move_state(plan_id)}
                removed = {row["member_index"] for row in self.source_removals(plan_id)}
            proven = set()
            if published:
                for member in json.loads(published["receipt_json"]).get("members", []):
                    if member.get("destination_version"):
                        proven.add(member["destination"])
            plans.append({
                "plan_id": plan_id, "plan_digest": row["plan_digest"], "created_at": row.get("created_at"),
                "actor": row.get("actor"), "status": self.ws._strip(state), "counts": plan.get("counts"),
                "home": plan["home"], "container_directory": plan.get("container_directory"),
                "members": [{"key": m["key"],
                             "source_uri": f"{plan.get('storage_scheme', 'b2')}://{m['bucket']}/{m['key']}",
                             "destination": m["destination"], "size": m["size"],
                             "verified": m["destination"] in proven, "source_removed": index in removed}
                            for index, m in enumerate(plan["members"])]})
        return plans

    def relayout_plan(self, container_id: str) -> dict:
        """What would move to give an existing container the package-folder layout (read-only; Matt signs it off).

        Matt 2026-11-23 17:03-17:06: each package sits in ``<home>/<package name>/`` with ``.PACK/`` beside the
        original file or directory. Containers placed before that hold packaged files at the top of the home (or not
        moved at all). Input: a created container. Output: ``{container_id, home, membership_revision, count, bytes,
        objects: [{package_id, package_folder, source, destination, size, placed}], refused: [{package_id, reason}]}``,
        one row per object whose current location (its latest placement publication, else its adopted B2 source)
        differs from its package-folder destination. Effects: catalog reads only; nothing is planned or moved.
        Byline: Claude Code · Opus 5.5 · 2026-11-23.
        """
        from .listing import home_for
        from .pins import b2_key

        revision = self.membership._head(container_id)["membership_revision"]
        bundle = self.membership.bundle(container_id, revision)
        home = home_for(self.ws, container_id)["prefix"]
        publications, _ = self.membership.placement_records(container_id)
        placed: dict[str, dict] = {}
        for row in sorted(publications, key=lambda item: item["published_at"]):
            for member in json.loads(row["receipt_json"])["members"]:
                for association_id in member["association_ids"]:
                    placed[association_id] = member
        refused, folders = [], {}
        for item in bundle["packages"]:
            try:
                folder = package_folder_of(item.get("definition") or {})
                relative_path(folder)
                folders[item["package_id"]] = folder
            except MembershipError as exc:
                refused.append({"package_id": item["package_id"], "reason": str(exc)})
        objects, seen = [], set()
        for association in bundle["included_associations"]:
            pid = association.get("package_id")
            path = association.get("container_relative_path")
            if not pid or pid not in folders or not path:
                continue
            try:
                destination = home + relative_path(in_package_folder(path, folders[pid]))
            except MembershipError as exc:
                refused.append({"package_id": pid, "reason": str(exc)})
                continue
            member = placed.get(association["association_id"])
            current = member["destination"] if member else b2_key(association["source"])
            size = member["size"] if member else association["source"].get("size")
            if current == destination or (current, destination) in seen:
                continue
            seen.add((current, destination))
            objects.append({"package_id": pid, "package_folder": folders[pid], "source": current,
                            "destination": destination, "size": size, "placed": member is not None})
        return {"container_id": container_id, "home": home, "membership_revision": revision, "count": len(objects),
                "bytes": sum(row["size"] or 0 for row in objects), "objects": objects, "refused": refused}

    def relocation(self, plan_id: str) -> dict | None:
        """The plan's ``placement_relocation`` audit row (decoded ``members``), or None before relocate. Read-only."""
        row = self.ws._read("cs_audit", digest_id("placement-relocation", plan_id))
        return (self.ws._strip(row) | {"members": json.loads(row["members_json"])}) if row else None

    def source_removals(self, plan_id: str) -> list[dict]:
        """The plan's ``placement_source_removal`` audit rows, one per hidden source, by member index. Read-only."""
        rows = self.membership._rows("cs_audit", "kind = 'placement_source_removal' AND plan_id = $plan",
                                     {"plan": plan_id})
        return sorted((self.ws._strip(row) for row in rows), key=lambda row: row["member_index"])

    def move_state(self, plan_id: str) -> dict:
        """What the move did after publication: ``{relocated, relocation_receipt_id, sources_removed,
        source_retained}``. ``source_retained`` is False once any source of the plan was hidden. Read-only."""
        relocation = self.ws._read("cs_audit", digest_id("placement-relocation", plan_id))
        removed = len(self.source_removals(plan_id))
        return {"relocated": relocation is not None,
                "relocation_receipt_id": relocation["unit_id"] if relocation else None,
                "sources_removed": removed, "source_retained": removed == 0}

    @serialized
    def relocate(self, plan_id: str, digest: str) -> dict:
        """Point every moved file's package member at its new home; idempotent.

        Input: a published plan's ID and digest. Output: the ``placement_relocation`` audit row. Effects: one
        transaction that rewrites, for each package the plan's files belong to, ``members[].uri`` on the
        ``cs_package`` row and on the adopted ``package`` document to ``b2://<bucket>/<destination>`` with
        ``version_id`` (the destination version the move recorded) and ``moved_from`` (``original_uri`` as adopted, the
        moved-from ``uri``/``key``/``version`` and ``plan_id``), and records the audit row once. Committed membership
        revisions are not touched (history keeps the original locations; ``membership.keep_relocated`` carries the
        relocated members through later commits). A member already at its new home is left as it is. A packaged file
        that matches no member of its package is refused (409) naming the file, so its source is never hidden.
        Byline: Claude Code · Opus 5.5 · 2026-11-23 (Matt: "ITS A MOVE").
        """
        from .pins import primary_uri

        plan = self.get(plan_id, digest)
        receipt = plan.get("publication")
        if not receipt:
            raise MembershipError("not_published", "Relocate runs after the move is recorded", 409)
        bundle = self.membership.bundle(plan["container_id"], plan["membership_revision"])
        associations = {item["association_id"]: item for item in bundle["included_associations"]}
        wanted: dict[str, list] = {}  # package ID -> [(member index, old locations, new location)]
        moved = []
        for index, row in enumerate(receipt["members"]):
            scheme = row.get("storage_scheme")
            old, package_ids = {primary_uri(row["bucket"], row["key"], scheme=scheme)}, set()
            for association_id in row["association_ids"]:
                association = associations.get(association_id)
                if association is None:
                    raise MembershipError("relocation_unmatched",
                                          f"{row['path']}: its membership association is missing", 409)
                source = association["source"]
                occurrence = self.ws._read("cs_occurrence", source.get("observation_id") or "") or {}
                old |= {uri for uri in (occurrence.get("uri"), (occurrence.get("payload") or {}).get("uri"),
                                        source.get("source_locator"), source.get("observed_locator")) if uri}
                if association.get("package_id"):
                    package_ids.add(association["package_id"])
            new = {"uri": primary_uri(row["bucket"], row["destination"], scheme=scheme),
                   "version_id": row["destination_version"],
                   "moved_from": {"key": row["key"], "version": row["b2_version"], "plan_id": plan_id}}
            for package_id in package_ids:
                wanted.setdefault(package_id, []).append((index, old, new))
            moved.append({"member_index": index, "path": row["path"], "key": row["key"],
                          "source_version": row["b2_version"], "destination": row["destination"],
                          "destination_version": row["destination_version"], "uri": new["uri"],
                          "package_ids": sorted(package_ids),
                          **({"storage_scheme": scheme, "bucket": row["bucket"], "size": row["size"],
                              "sha256": row["destination_sha256"]} if scheme in ("gdrive", "linode") else {})})
        updates = []
        for package_id, items in sorted(wanted.items()):
            package = self.ws.get_package(package_id)
            if not package:
                raise MembershipError("relocation_unmatched", f"Package {package_id} is missing", 409)
            before = (package.get("payload") or {}).get("members") or []
            members = copy.deepcopy(before)
            for index, old, new in items:
                hit = False
                for member in members:
                    if member.get("uri") == new["uri"]:
                        hit = True  # already at its new home
                        continue
                    origin = (member.get("moved_from") or {}).get("original_uri")
                    if member.get("uri") in old or origin in old:
                        member["moved_from"] = new["moved_from"] | {"uri": member.get("uri"),
                                                                    "original_uri": origin or member.get("uri")}
                        member["uri"], member["version_id"] = new["uri"], new["version_id"]
                        hit = True
                if not hit:
                    raise MembershipError("relocation_unmatched", f"{receipt['members'][index]['path']}: no member of "
                                          f"package {package_id} names this file; its source is kept", 409)
            if members != before:
                updates.append({"rid": self.ws._rid("cs_package", package_id), "expected": before,
                                "members": members,
                                "doc_rid": self.ws._doc_rid("package", package_id) if self.ws.documents else None})
        audit_id = digest_id("placement-relocation", plan_id)
        doc = {"unit_id": audit_id, "kind": "placement_relocation", "plan_id": plan_id,
               "container_id": plan["container_id"], "package_ids": sorted(wanted),
               "members_json": json.dumps(moved, sort_keys=True), "relocated_at": utcnow()}
        try:
            self.ws._query("""BEGIN TRANSACTION;
                FOR $u IN $updates {
                    LET $old = SELECT * FROM ONLY $u.rid;
                    IF $old.payload.members != $u.expected { THROW 'relocation_conflict'; };
                    UPDATE $u.rid SET payload.members = $u.members;
                    IF $u.doc_rid { UPDATE $u.doc_rid SET members = $u.members; };
                };
                IF (SELECT * FROM ONLY $audit) = NONE { CREATE $audit CONTENT $doc; };
                COMMIT TRANSACTION;""", {"updates": updates, "audit": self.ws._rid("cs_audit", audit_id), "doc": doc})
        except Exception as exc:
            if "relocation_conflict" in str(exc) or "not executed" in str(exc).lower():
                raise MembershipError("relocation_conflict", "A package changed while relocating; retry", 503) from exc
            raise
        relocation = self.relocation(plan_id)
        if relocation is None:
            raise MembershipError("relocation_unconfirmed", "Relocation has no readback audit row", 503)
        return relocation

    def record_source_removal(self, plan_id: str, digest: str, member_index: int, removal: dict) -> dict:
        """Record one hidden source in the audit trail once; idempotent.

        Inputs: plan, member index and ``{delete_marker_version, state, destination_version}`` from the move
        (``container_move.move_file``). Output: the ``placement_source_removal`` row (``key``, ``source_version``,
        destination pins, marker, time). Effects: creates the ``cs_audit`` row when absent; B2 keeps the source version.
        """
        plan = self.get(plan_id, digest)
        member = plan["members"][member_index] | {"destination_version": removal.get("destination_version")}
        audit_id = digest_id("placement-source-removal", plan_id, str(member_index))
        doc = {"unit_id": audit_id, "kind": "placement_source_removal", "plan_id": plan_id,
               "container_id": plan["container_id"], "member_index": member_index, "path": member["path"],
               "bucket": member["bucket"], "key": member["key"], "source_version": member["b2_version"],
               "size": member["size"], "destination": member["destination"],
               "destination_version": member["destination_version"],
               "delete_marker_version": removal.get("delete_marker_version"), "hide_state": removal.get("state"),
               "removed_at": utcnow()}
        rid = self.ws._rid("cs_audit", audit_id)
        self.ws._query("IF (SELECT * FROM ONLY $rid) = NONE { CREATE $rid CONTENT $doc; };", {"rid": rid, "doc": doc})
        row = self.ws._read("cs_audit", audit_id)
        if not row:
            raise MembershipError("removal_unrecorded", "Source removal has no readback audit row", 503)
        return self.ws._strip(row)

    def source_removal(self, plan_id: str, member_index: int) -> dict | None:
        """One member's recorded source removal, or None. Read-only."""
        row = self.ws._read("cs_audit", digest_id("placement-source-removal", plan_id, str(member_index)))
        return self.ws._strip(row) if row else None

    @serialized
    def reserve(self, plan_id: str, digest: str, *, actor: str) -> dict:
        """Atomically bind the current membership revision and destination keys to one operation.

        Inputs: reviewed plan ID/digest and trusted actor. Output: durable operation.
        Writes reservations/outbox only. Retries retain the exact original operation.
        """
        plan = self.get(plan_id, digest)
        existing = self.ws._read("cs_outbox", plan_id)
        if existing:
            return plan
        # A destination held by an earlier published plan passes to this one when that plan placed the same source
        # there; after a move the earlier plan's source is the hidden original (``moved_from``), not this home key.
        reservations = [{"rid": self.ws._rid("cs_meta", digest_id("placement-destination", m["destination"])),
                         "previous": (m.get("prior_placement") or {}).get("operation", ""),
                         "expect_key": ((m.get("prior_placement") or {}).get("moved_from") or {}).get("key", m["key"]),
                         "expect_version": ((m.get("prior_placement") or {}).get("moved_from") or {}).get(
                             "b2_version", m["b2_version"]),
                         "doc": {"kind": "placement_destination", "plan_id": plan_id,
                                 "destination": m["destination"], "container_id": plan["container_id"],
                                 "source_key": m["key"], "source_version": m["b2_version"], "size": m["size"]}}
                        for m in plan["members"]]
        operation = {"unit_id": plan_id, "outbox_id": plan_id, "kind": "placement", "contract": CONTRACT,
                     "container_id": plan["container_id"], "plan_digest": digest, "state": "reserved",
                     "workflow_id": plan_id, "actor": actor, "created_at": utcnow()}
        try:
            self.ws._query("""BEGIN TRANSACTION;
                LET $head = SELECT * FROM ONLY $container;
                IF $head.membership_revision != $revision { THROW 'stale_membership_revision'; };
                LET $registry = SELECT * FROM ONLY $home_registry;
                UPSERT $home_registry SET revision = ($registry.revision ?? 0) + 1;
                LET $overlap = SELECT * FROM cs_meta WHERE kind = 'placement_home' AND container_id != $cid
                    AND (string::starts_with(home, $home) OR string::starts_with($home, home));
                IF array::len($overlap) > 0 { THROW 'placement_home_reserved'; };
                UPSERT $home_record CONTENT $home_doc;
                FOR $item IN $reservations {
                    LET $old = SELECT * FROM ONLY $item.rid;
                    IF $old != NONE AND $old.plan_id != $plan {
                        IF $old.plan_id != $item.previous OR $old.container_id != $item.doc.container_id OR
                           $old.source_key != $item.expect_key OR $old.source_version != $item.expect_version OR
                           $old.size != $item.doc.size { THROW 'placement_destination_reserved'; };
                        LET $previous = SELECT * FROM cs_outbox WHERE outbox_id = $item.previous;
                        IF $previous[0].state != 'published' { THROW 'placement_destination_reserved'; };
                    };
                    UPSERT $item.rid CONTENT $item.doc;
                };
                CREATE $outbox CONTENT $operation;
                COMMIT TRANSACTION;""", {"container": self.ws._rid("cs_container", plan["container_id"]),
                    "revision": plan["membership_revision"], "reservations": reservations, "plan": plan_id,
                    "home_registry": self.ws._rid("cs_meta", "placement_home_registry"),
                    "home_record": self.ws._rid("cs_meta", digest_id("placement-home", plan["home"])),
                    "home_doc": {"kind": "placement_home", "home": plan["home"], "container_id": plan["container_id"]},
                    "home": plan["home"], "cid": plan["container_id"],
                    "outbox": self.ws._rid("cs_outbox", plan_id), "operation": operation})
        except Exception as exc:
            if self.ws._read("cs_outbox", plan_id):
                return self.get(plan_id, digest)
            self.membership._check_expected(self.membership._head(plan["container_id"]), plan["membership_revision"])
            overlap = self.ws._query("SELECT * FROM cs_meta WHERE kind = 'placement_home' AND container_id != $cid "
                "AND (string::starts_with(home, $home) OR string::starts_with($home, home));",
                {"cid": plan["container_id"], "home": plan["home"]})
            if overlap:
                raise MembershipError("container_home_reserved", "Another container owns this directory or an ancestor") from exc
            for item in reservations:
                old = self.ws._read("cs_meta", digest_id("placement-destination", item["doc"]["destination"]))
                if old and old.get("plan_id") != plan_id:
                    raise MembershipError("destination_reserved", "Another placement owns a destination key") from exc
            raise
        return self.get(plan_id, digest)

    def progress(self, plan_id: str, digest: str, state: str, **fields) -> dict:
        """Record visible operation progress without modifying the frozen plan or membership."""
        self.get(plan_id, digest)
        if not self.ws._read("cs_outbox", plan_id):
            raise MembershipError("not_started", "Start the reviewed placement plan first")
        self.ws._query("UPDATE $rid MERGE $fields WHERE state != 'published';", {"rid": self.ws._rid("cs_outbox", plan_id),
                       "fields": fields | {"state": state, "updated_at": utcnow()}})
        return self.get(plan_id, digest)

    @serialized
    def publish(self, plan_id: str, digest: str, receipt: dict) -> dict:
        """Record where the plan's moved files now live, as an immutable revision-bound overlay.

        Input: the move's record (each member with its destination version). Output: stored catalog
        record. Atomically writes overlay/outbox; preserves membership and generations.
        """
        plan = self.get(plan_id, digest)
        if not self.ws._read("cs_outbox", plan_id):
            raise MembershipError("not_started", "Placement operation has not been reserved")
        receipt_id = digest_id("placement-publication", plan_id)
        old = self.ws._read("cs_audit", receipt_id)
        if old:
            if old.get("receipt_json") != json.dumps(receipt, sort_keys=True):
                raise MembershipError("publication_conflict", "A different placement receipt already exists")
            return self.get(plan_id, digest)
        if receipt.get("plan_digest") != digest or receipt.get("plan_id") != plan_id:
            raise MembershipError("receipt_mismatch", "Publication receipt does not match the frozen plan")
        validate_publication(plan, receipt)
        doc = {"unit_id": receipt_id, "kind": "placement_publication", "plan_id": plan_id,
               "container_id": plan["container_id"], "membership_revision_id": plan["membership_revision_id"],
               "receipt_json": json.dumps(receipt, sort_keys=True), "published_at": utcnow()}
        self.ws._query("""BEGIN TRANSACTION;
            CREATE $receipt_id CONTENT $doc;
            UPDATE $outbox MERGE {state: 'published', publication_receipt_id: $publication};
            COMMIT TRANSACTION;""", {"receipt_id": self.ws._rid("cs_audit", receipt_id), "doc": doc,
                "outbox": self.ws._rid("cs_outbox", plan_id), "publication": receipt_id})
        if not self.ws._read("cs_audit", receipt_id):
            raise MembershipError("publication_unconfirmed", "Catalog publication has no readback receipt", 503)
        return self.get(plan_id, digest)


def validate_publication(plan: dict, receipt: dict) -> None:
    """The record names this plan and gives every planned file, in order, the version now at its destination.

    Inputs: frozen plan and the move's record. Output: none. No I/O.
    """
    if any(receipt.get(key) != plan[key] for key in (
            "plan_id", "plan_digest", "container_id", "membership_revision_id", "membership_revision",
            "manifest_digest", "volume", "home", "exclusions", "exclusions_ref")):
        raise MembershipError("receipt_mismatch", "The move's record names a different plan")
    rows = receipt.get("members")
    if not isinstance(rows, list) or len(rows) != len(plan["members"]):
        raise MembershipError("receipt_mismatch", "The move's record does not cover every planned file")
    for member, row in zip(plan["members"], rows, strict=True):
        if any(row.get(key) != value for key, value in member.items()) or not row.get("destination_version"):
            raise MembershipError("receipt_mismatch", f"{member['path']}: the record differs from the plan")
        scheme = plan.get("storage_scheme")
        if scheme in ("gdrive", "linode") and (
                row.get("storage_scheme") != scheme or row["destination_version"] == "null" or
                not re.fullmatch(r"[0-9a-f]{64}", row.get("destination_sha256") or "")):
            raise MembershipError("receipt_mismatch", f"{member['path']}: provider version and SHA-256 are required")
